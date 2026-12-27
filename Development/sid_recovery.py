# SPDX-License-Identifier: GPL-2.0-or-later
"""Durable, machine-bound SID recovery. Only the owner of the test lease may write."""
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import configuration_backups as backups
from live_fs import StorageError
from paddle_test import check_owner, put_page
import sid_diagnostics as sid


def store(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = json.dumps(value, sort_keys=True).encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            if path.read_bytes() != data:
                raise StorageError('Could not verify saved SID recovery data.')
        finally:
            tmp.unlink(missing_ok=True)


def capture(read):
    info = backups.machine(read)
    if not info['machine']:
        raise StorageError('Cannot identify this C64U for safe recovery.')
    program, cia, vectors, scratch = sid.memory_state(read)
    sid.check_cia(read)
    mixer = sid.group(read, sid.MIX)
    groups = {name: sid.group(read, name) for name in
              ('SID Addressing', 'SID Sockets Configuration', 'UltiSID Configuration')}
    if info.get('firmware') == '1.2.1':
        # A pair of identically truncated reads must never certify recovery.
        for name, values in [(sid.MIX, mixer), *groups.items()]:
            if not backups.FIELDS[name].keys() <= values.keys():
                raise StorageError(f'Incomplete {name} recovery readback.')
    cart = sid.cartridge_setting(read)
    if not all(groups.values()) or cart is None or not set(sid.VOLUME_FIELDS) <= mixer.keys():
        raise StorageError('Cannot verify SID routing or cartridge configuration.')
    return dict(machine=info, program=program.hex(), cia=cia.hex(), vectors=vectors.hex(),
                scratch=scratch.hex(), mixer=mixer, groups=groups, cartridge=cart,
                clock=sid.memory(read, 0x2a6, 1).hex())


def journal(directory, host):
    return directory / ('recovery-' + sid.checkpoint_path(directory, host).name)


def pending(directory, host):
    path = journal(directory, host)
    if not path.exists():
        return None
    obj = json.loads(path.read_bytes())
    if obj['digest'] != backups.digest(obj['record']) or obj['record']['host'] != host:
        raise StorageError('SID recovery record cannot be verified.')
    return obj['record'] if obj['record']['active'] else None


def persist(directory, record):
    store(journal(directory, record['host']), dict(record=record, digest=backups.digest(record)))


def begin(test, read, saved, before_boot=False):
    directory, host = test.recovery_target
    if pending(directory, host):
        raise StorageError('Use Recover SID Diagnostics before testing.')
    state = capture(read)
    if saved is not None and [state[k] for k in ('program','cia','vectors','scratch')] != [v.hex() for v in saved]:
        raise StorageError('The C64 changed during preflight.')
    record = dict(host=host, active=True, baseline=state, source=test.selection,
                  method=test.method, address=test.selection_address, model=test.expected_model,
                  started=datetime.now(timezone.utc).isoformat(), sampler=None)
    if before_boot:
        record['beforeBoot'] = state
    persist(directory, record)
    if pending(directory, host) != record:
        raise StorageError('SID recovery record could not be read back.')
    return record


def after_boot(test, read, saved, record):
    state = capture(read)
    if (any(state[k] != record['beforeBoot'][k] for k in ('machine','groups','mixer','clock','cartridge'))
            or [state[k] for k in ('program','cia','vectors','scratch')] != [v.hex() for v in saved]):
        raise StorageError('C64 configuration changed during startup. No sampler started.')
    record['baseline'] = state
    persist(test.recovery_target[0],record)
    return record


def tracked(test, request, record):
    def guarded(method, path, service, **kwargs):
        if method == 'POST' and service == 'hardware test scratch RAM':
            data = kwargs['body'].hex()
            if data != record['baseline']['scratch']:
                if sid.memory(request, sid.BASE, sid.SIZE).hex() != record['baseline']['scratch']:
                    raise StorageError('Scratch memory changed before sampler upload.')
                record['sampler'] = data
                persist(test.recovery_target[0], record)
        return request(method, path, service, **kwargs)
    return guarded


def finish(directory, record, result):
    persist(directory, dict(record, active=False, result=result,
                            finished=datetime.now(timezone.utc).isoformat()))


def recover(directory, host, read, reset):
    record = pending(directory, host)
    checkpoint = sid.checkpoint_path(directory, host)
    saved = json.loads(checkpoint.read_bytes()) if checkpoint.exists() else {}
    blocked = saved.get('status') in ('active','blocked')
    if not record and not blocked:
        raise StorageError('No interrupted SID test needs recovery.')
    if saved and saved.get('host') != host:
        raise StorageError('The interrupted test belongs to another C64U.')
    now = capture(read)
    time.sleep(.3)
    if capture(read) != now:
        raise StorageError('The C64 is still changing. Wait for BASIC READY.')
    if record:
        original = record['baseline']
        if any(now[k] != original[k] for k in ('machine','groups','clock','cartridge')):
            raise StorageError('The C64U configuration changed. Check SID routing before restoring.')
        if now['scratch'] != original['scratch']:
            if not record['sampler']:
                raise StorageError('Unknown scratch memory. No RAM was written.')
            page = bytes.fromhex(now['scratch'])
            check_owner(page, bytes.fromhex(record['sampler']))
            if page[8] not in (2,3,4):
                raise StorageError('The sampler has not confirmed it stopped.')
        changes = {k:v for k,v in original['mixer'].items() if now['mixer'].get(k) != v}
        if any(k not in sid.VOLUME_FIELDS or now['mixer'].get(k) not in ('OFF','-12 dB') for k in changes):
            raise StorageError('Unexpected mixer changes. Check the mixer before proceeding.')
    else:
        mix = now['mixer']
        identity = backups.digest([now['machine'],mix.get('Vol Master'),
                                   {k:v for k,v in mix.items() if k.startswith('Pan ')},None])
        if identity != (saved.get('calibration') or {}).get('machine'):
            raise StorageError('Cannot match this machine and mixer to the interrupted session.')
        if not reset:
            raise StorageError('The earlier test has no memory snapshot. A fresh C64 reset requires confirmation.')
        # For older sessions require an independent, pre-test mixer backup.
        from csv import DictReader
        name = saved['file']
        if Path(name).name != name:
            raise StorageError('Invalid SID log path.')
        with (directory/name).open() as f:
            started = next(DictReader(f))['utc']
        candidates = []
        for file in (directory.parent/'configuration-backups').glob('*.json'):
            doc = json.loads(file.read_bytes())
            b = doc['backup']
            if (backups.digest(b) == doc['sha256'] and b['machine'] == now['machine']['machine']
                    and b['firmware'] == now['machine']['firmware'] and b['created'] < started):
                candidates.append(b)
        if not candidates or max(candidates,key=lambda b:b['created'])['settings'].get(sid.MIX) != mix:
            raise StorageError('The pre-test mixer backup does not match. No reset attempted.')
        original, changes = now, {}
    if not reset and any(now[k] != original[k] for k in ('program','cia','vectors')):
        raise StorageError('BASIC changed. No automatic memory repair is safe.')
    # Preserve the original evidence before any repair, even if verification fails.
    store(directory/f'recovery-history-{time.time_ns()}.json',
          dict(checkpoint=saved, record=record, before=now, reset=reset))
    if reset:
        ticks = lambda: int.from_bytes(sid.memory(read, 0xa0, 3), 'big')
        start = ticks()
        if start < 900:
            raise StorageError('Wait until the C64 has been running for at least 15 seconds.')
        read('PUT','/v1/machine:reset','SID recovery reset')
        time.sleep(1)
        end = time.monotonic()+12
        while True:
            try:
                clean = capture(read)
                tick = ticks()
                if (0 < tick < start and tick < 900 and clean['program']=='01080000'
                        and clean['vectors']=='31ea66fe47fe' and clean['cia']=='ff00'):
                    break
            except StorageError:
                pass
            if time.monotonic() >= end:
                raise StorageError('Reset was sent once. A fresh BASIC state could not be verified.')
            time.sleep(.35)
        if any(clean[k] != original[k] for k in ('machine','groups','clock','cartridge')):
            raise StorageError('Configuration changed after reset. Access remains blocked.')
        if record and record['sampler'] and clean['scratch'][:16] == record['sampler'][:16]:
            raise StorageError('Sampler remains in memory after reset.')
        original = dict(original, **{k:clean[k] for k in ('program','cia','vectors','scratch')})
    elif now['scratch'] != original['scratch']:
        if capture(read) != now:
            raise StorageError('The sampler state changed. No memory was written.')
        put_page(read, bytes.fromhex(original['scratch']))
    if changes:
        read('POST','/v1/configs','SID mixer recovery',json_body={sid.MIX:changes})
    for _ in range(2):
        time.sleep(.3)
        if capture(read) != original or (reset and ticks() <= tick):
            raise StorageError('Independent SID recovery checks failed. Access remains blocked.')
    result = 'Fresh C64 state verified after reset' if reset else 'Saved readable SID state restored and verified'
    if blocked:
        store(checkpoint, dict(saved,status='finished' if reset else 'paused',recovery=result))
    if record:
        finish(directory, record, result)
    return result
