# SPDX-License-Identifier: GPL-2.0-or-later
"""Bounded physical serial transfers via the C64 KERNAL at BASIC READY."""
from hashlib import sha256
from threading import Event, Lock
from contextlib import contextmanager
from pathlib import Path
import re
from secrets import token_bytes
from time import monotonic, sleep

from basic_workshop import START, at_prompt, basic_memory, memory, submit_basic_command, write_memory
from disk_images import petscii_label
from live_fs import StorageError

BASE = 0xc000
SIZE = 0x800
WINDOW = 0x400
SECTOR_CODE = Path(__file__).with_name('physical-sector.bin').read_bytes()
CODE = Path(__file__).with_name('physical-iec.bin').read_bytes()
MODELS = ('Commodore 1541', 'Commodore 1541-II', 'Commodore 1571', 'Commodore 1581')


def ready(request):
    system, program = basic_memory(request)
    if (program is None or system[0x288] != 4 or system[0x314:0x316] != b'\x31\xea'
            or system[0x318:0x31a] != b'\x47\xfe' or system[0x98] or not at_prompt(request, system)):
        raise StorageError('Use standard BASIC at READY with an empty input line and no open files.')
    return program, system[0x314:0x334]


PHASES = ('launch', 'setup', 'open', 'select', 'read', 'buffer', 'untalk',
          'unlisten', 'close', 'verify')
TRACE = 0x3e0
# Host limits include polling overhead. The 6510 enforces the shorter
# per-call limits even when REST or the host process disappears.
LIMIT = (3, 3, 6, 5, 8, 6, 3, 3, 4, 2)


class ReadControl:
    """One active cancellable read. Never signal the next transfer by mistake."""
    def __init__(self):
        self._lock = Lock()
        self._active = None

    @contextmanager
    def register(self, token):
        if not token:
            yield None
            return
        if not isinstance(token, str) or not re.fullmatch('[a-f0-9]{32}', token):
            raise StorageError('Invalid read identifier.')
        event = Event()
        with self._lock:
            if self._active:
                raise StorageError('Another read is active.')
            self._active = (token, event)
        try:
            yield event.is_set
        finally:
            with self._lock:
                self._active = None

    def cancel(self, token):
        with self._lock:
            if not self._active or self._active[0] != token:
                return False
            self._active[1].set()
            return True


def lock_path():
    from settings import config_path
    return config_path().with_name('iec-recovery.lock')


def recovery_status():
    """Local only. Do not expose marker contents or infer a safe bus from READY."""
    marker = lock_path()
    try:
        with marker.open('rb') as stream:
            record = stream.read(512).decode('ascii', errors='replace')
    except FileNotFoundError:
        return {'locked': False} if not marker.is_symlink() else {'locked': True}
    except OSError:
        return {'locked': True}
    status = {'locked': True}
    match = re.match(r'IEC (8|9|1[0-5]), secondary (?:0|2|15),', record)
    if match:
        status['device'] = int(match[1])
    detail = re.search(r'^state=[345] phase=([0-9]) fault=([0-9]) ', record, re.M)
    if detail:
        status['phase'] = PHASES[int(detail[2]) or int(detail[1])]
    return status


def unlocked():
    if recovery_status()['locked']:
        raise StorageError('IEC locked. Previous transfer or channel recovery unverified. Do not retry.')


def idle(request, *, before=False):
    port, _, direction = memory(request, 0xdd00, 3)
    if direction != 0x3f:
        raise StorageError('Unexpected CIA2 port direction.')
    if not port & 0x80:
        raise StorageError('IEC DATA low.')
    if port & 0x08:
        raise StorageError('IEC ATN asserted by host.')
    # At cold READY, KERNAL itself may hold CLOCK low. Never accept
    # that exception after a transfer, or for an externally held CLOCK.
    if port & 0xf8 not in ((0xc0, 0x90) if before else (0xc0,)):
        raise StorageError('IEC CLOCK or DATA output busy.')
    return port


def resume_access(request, *, verify=None):
    """Read-only checks under the server operation and storage locks.

    A supported independent verifier must attest to the affected transaction,
    remote lines, channel closure and restoration of the original machine
    state. Never accept proof from the HTTP caller. Stock 1.2.1 does not
    expose all of these observations, so an unresolved pause must survive.
    """
    status = recovery_status()
    if not status['locked']:
        return dict(locked=False, reason='already-safe')
    def paused(reason, detail):
        return dict(status, reason=reason, detail=detail)
    marker = lock_path()
    if marker.is_symlink() or not marker.is_file() or not status.get('device'):
        return paused('unsupported','Cannot identify the interrupted operation.')
    original = marker.stat()
    record = marker.read_bytes()
    channel = re.match(rb'IEC (?:8|9|1[0-5]), secondary (0|2|15),',record)
    if not channel or len(record)>512:
        return paused('unsupported','Incomplete recovery record.')
    def local_checks():
        current = ready(request)
        system = memory(request,0x94,7)
        if system[0]&0x80 or system[4:7]!=bytes((0,0,3)):
            raise StorageError('KERNAL channel state not idle.')
        if any(t not in (0,8) for t in memory(request,0xdd0e,2)):
            raise StorageError('CIA2 timers are in use.')
        for _ in range(3):
            idle(request)
            sleep(.05)
        return current
    try:
        before = local_checks()
    except (StorageError,OSError) as exc:
        return paused('not-ready',str(exc))
    if verify is None:
        return paused('unsupported','External ATN, device channels and original machine state cannot be independently verified.')
    proof = verify(status['device'],int(channel[1]),record)
    required = ('same_transaction','atn_released','channels_closed','machine_restored','transfer_idle')
    if not isinstance(proof,dict) or not all(proof.get(k) is True for k in required):
        return paused('unconfirmed','Independent recovery verification incomplete.')
    if local_checks()!=before or marker.is_symlink():
        return paused('changed','Machine or recovery state changed.')
    current=marker.stat()
    if ((current.st_dev,current.st_ino,current.st_mtime_ns)!=(original.st_dev,original.st_ino,original.st_mtime_ns)
            or marker.read_bytes()!=record):
        return paused('changed','The recorded operation changed.')
    marker.unlink()
    return recovery_status()


def transfer(request, device, name, *, command=False, cancelled=None, observe=None, sectors=None):
    """observe returns independent (ATN released, channel closed) evidence."""
    if type(device) is not int or device not in range(8, 16) or len(name)>32:
        raise StorageError('Invalid IEC request.')
    unlocked()
    before = ready(request)
    idle(request, before=True)
    timer = memory(request, 0xdd0e, 2)
    if any(value not in (0, 8) for value in timer):
        raise StorageError('CIA2 timers unavailable. No command sent.')
    saved = memory(request, BASE, SIZE)
    block_mode = sectors is not None
    if block_mode and (name != b'#' or command):
        raise StorageError('Invalid direct-access channel.')
    image = bytearray(SIZE if block_mode else WINDOW)
    image[:8] = token_bytes(8)
    image[12:15] = bytes((device, 2 if block_mode else 15 if command else 0, len(name)))
    image[16:16+len(name)] = name
    code = SECTOR_CODE if block_mode else CODE
    image[48:48+len(code)] = code
    data = bytearray()
    marker = lock_path()
    marker.parent.mkdir(parents=True, exist_ok=True)
    if cancelled and cancelled():
        raise StorageError('IEC cancelled before launch.')
    try:
        with marker.open('x') as log:
            log.write(f'IEC {device}, secondary {image[13]}, verification pending\n')
    except FileExistsError:
        raise StorageError('IEC locked. Transfer pending or recovery unverified.') from None

    def header():
        page = memory(request, BASE, WINDOW)
        if page[:8] != image[:8] or page[12:15] != image[12:15] or page[16:TRACE] != image[16:TRACE]:
            raise StorageError('IEC scratch ownership lost.')
        return page

    started = False
    unchanged = False
    stop = None
    phase = None
    try:
        request('POST', '/v1/machine:writemem?address=c000', 'IEC reader', body=bytes(image))
        if memory(request, BASE, len(image)) != image or ready(request) != before:
            raise StorageError('Machine changed before launch.')
        idle(request, before=True)
        if cancelled and cancelled():
            raise StorageError('IEC cancelled before launch.')
        # A launched DOS format must finish before cancellation can take effect.
        # Keep its independent communication watchdog active.
        if command and name:
            cancelled = None
        started = True
        submit_basic_command(request, b'SYS49200\r')
        deadline = monotonic() + LIMIT[0]
        phase = 0
        sleep(.35)
        while True:
            page = header()
            state = page[8]
            current = page[TRACE]
            if current >= len(PHASES) or state > 5:
                raise StorageError('Invalid IEC state.')
            if state in (3, 4, 5):
                break
            now = monotonic()
            if current != phase and stop is None:
                phase = current
                deadline = now + (150 if phase == 3 and command and name else LIMIT[phase])
            if stop is None and ((cancelled and cancelled()) or now >= deadline):
                stop = 'timed out' if now >= deadline else 'cancelled'
                if current < 6 or (block_mode and current in (6,7)):
                    write_memory(request, BASE+15, b'\x01', 'IEC stop')
                deadline = now + 10
            if stop and now >= deadline:
                raise StorageError('No terminal cleanup evidence.')
            if state == 2 and not stop and block_mode:
                if current != 5:
                    raise StorageError('Unexpected sector handoff.')
                completed = int.from_bytes(page[9:11], 'little')
                packet = sectors.next_packet(request, completed)
                if header()[:16] != page[:16]:
                    raise StorageError('Sector ownership changed.')
                if cancelled and cancelled():
                    stop = 'cancelled'
                    write_memory(request, BASE+15, b'\x01', 'IEC stop')
                    deadline = monotonic()+10
                    continue
                request('POST', '/v1/machine:writemem?address=c6e0', 'IEC sector packet', body=packet)
                if memory(request, 0xc6e0, len(packet)) != packet or header()[:16] != page[:16]:
                    raise StorageError('Sector staging failed.')
                write_memory(request, BASE+8, b'\x01', 'IEC sector acknowledgement')
                deadline = monotonic()+LIMIT[5]
                continue
            if state == 2 and not stop:
                if current != 5 or page[9:11] != b'\x00\x04' or len(data)+1024 > 65538:
                    raise StorageError('Invalid IEC buffer.')
                data.extend(memory(request, BASE+WINDOW, 1024))
                if header()[:16] != page[:16]:
                    raise StorageError('IEC buffer changed.')
                write_memory(request, BASE+8, b'\x01', 'IEC read acknowledgement')
                deadline = monotonic() + LIMIT[4]
            else:
                sleep(.09)

        phase, fault, closed, port, files = page[TRACE:TRACE+5]
        with marker.open('a') as log:
            log.write(f'state={state} phase={phase} fault={fault} error={page[11]} '
                      f'closed={closed} port={port:02x} files={files}\n')
        if (state == 5 or phase != 9 or fault >= len(PHASES) or files or port & 0xf8 != 0xc0
                or closed != (0 if fault == 1 else 1) or (state == 3 and (fault or page[11]))):
            raise StorageError('IEC cleanup incomplete.')
        if state == 3 and block_mode:
            if not sectors.finished or int.from_bytes(page[9:11], 'little') != len(sectors.layout):
                raise StorageError('Sector count mismatch.')
            data = sectors.data
        elif state == 3:
            count = int.from_bytes(page[9:11], 'little')
            if not 0 < count <= 1024 or len(data)+count > 65538:
                raise StorageError('Invalid final IEC block.')
            data.extend(memory(request, BASE+WINDOW, count))

        end = monotonic()+3
        while True:
            system, program = basic_memory(request)
            if at_prompt(request, system):
                break
            if monotonic() >= end:
                raise StorageError('Reader did not return normally.')
            sleep(.08)
        if (before != (program, system[0x314:0x334]) or system[0x98:0x9b] != bytes((0,0,3))
                or system[0x94] & 0x80 or memory(request, 0xdd0e, 2) != timer):
            raise StorageError('BASIC, timer or channel state changed.')
        for _ in range(3):
            idle(request)
            sleep(.05)
        if header()[:16] != page[:16]:
            raise StorageError('IEC completion changed.')
        request('POST', '/v1/machine:writemem?address=c000', 'IEC recovery', body=saved)
        if memory(request, BASE, SIZE) != saved or ready(request) != before:
            raise StorageError('Scratch restoration failed.')
        # CIA2 has no input for ATN. Never infer remote channel closure
        # from the C64 file count, its ATN output or the prompt.
        if observe is not None:
            atn, released = observe(device, image[13])
            if atn is not True or released is not True:
                raise StorageError('Peer ATN or channel check failed.')
        elif state != 3 or stop:
            why = stop or {254:'timed out', 255:'cancelled'}.get(page[11], f'error {page[11]}')
            if block_mode and page[11] == 253:
                why = 'drive status ' + page[TRACE+15:TRACE+17].decode('ascii','replace')
            raise StorageError(f'Request {why} during {PHASES[fault or phase]}. '
                               'External ATN and drive channel closure are unverified.')
        marker.unlink()
    except Exception as exc:
        if not started:
            try:
                unchanged = memory(request, BASE, len(image)) == image and ready(request) == before
            except Exception as check:
                raise StorageError('IEC locked. Unable to verify staging memory.') from check
        if not started and unchanged:
            request('POST', '/v1/machine:writemem?address=c000', 'IEC recovery', body=saved)
            if memory(request, BASE, SIZE) == saved:
                marker.unlink()
                raise
        label = PHASES[phase] if phase is not None and phase < len(PHASES) else 'launch'
        raise StorageError(f'IEC locked during {label}. {exc} Do not retry.') from exc
    if state == 4 or stop:
        why = stop or {254:'timed out', 255:'cancelled'}.get(page[11], f'error {page[11]}')
        raise StorageError(f'IEC {device} {why} during {PHASES[fault or phase]}.')
    return bytes(data)


def directory(data):
    """Decode the BASIC-style directory stream, never LOAD it over BASIC."""
    def fail():
        raise StorageError('Incomplete IEC directory. Check the disk and refresh.')

    lines = []
    pos = 2
    while pos+2 <= len(data) and data[pos:pos+2] != b'\0\0':
        end = data.find(b'\0', pos+4)
        if end < 0 or end-pos > 96 or len(lines)>1024:
            fail()
        lines.append((int.from_bytes(data[pos+2:pos+4], 'little'), data[pos+4:end]))
        pos = end + 1
    if len(lines)<2 or data[pos:pos+2] != b'\0\0' or b'BLOCKS FREE' not in lines[-1][1]:
        fail()
    header = lines[0][1].split(b'"', 2)
    if len(header)!=3 or len(header[2])<3:
        fail()
    entries = []
    names = []
    for blocks, line in lines[1:-1]:
        fields = line.split(b'"', 2)
        if len(fields)!=3:
            fail()
        raw = fields[1]
        kind = fields[2].strip().split(b' ')[0].decode('ascii', 'replace')
        valid = (kind.rstrip('<')=='PRG' and 0<len(raw)<=16 and
                 all(c>=32 and c not in b'*,?:@=$' for c in raw))
        entries.append(dict(name=petscii_label(raw), type=kind, blocks=blocks, program=valid))
        names.append(raw)
    return dict(name=petscii_label(header[1]).rstrip(), id=petscii_label(header[2][1:3]),
                free=lines[-1][0], entries=entries, revision=sha256(data).hexdigest()), names


def operate(request, args, assignment, *, cancelled=None):
    device = args.get('number')
    action = args.get('action')
    if (type(device) is not int or device not in range(8,16) or not assignment
            or assignment.get('model') not in MODELS or assignment != args.get('expected')
            or action not in ('directory','load','run','format')):
        raise StorageError('Refresh Drives and select an assigned physical floppy.')
    unlocked()
    groups = request('GET', '/v1/drives', 'physical drive conflict check')['drives']
    for group in groups:
        for key, item in group.items():
            if (key in ('a','b','softiec','IEC Drive') or item.get('enabled')) and item['bus_id']==device:
                raise StorageError(f'Drive {device} conflicts with another device. Review Drives.')
    if action == 'format':
        name, disk_id = args.get('name'), args.get('id')
        if (args.get('confirmed') is not True or not isinstance(name,str) or name != name.strip()
                or not re.fullmatch(r'[A-Z0-9 ._-]{1,16}',name) or not isinstance(disk_id,str)
                or not re.fullmatch('[A-Z0-9]{2}',disk_id)):
            raise StorageError('Confirm erasure with a disk name (1–16 characters) and two-character ID.')
        # Full DOS NEW, never a quick clear. Never replay a lost command.
        status = transfer(request,device,f'N0:{name},{disk_id}'.encode('ascii'),command=True,cancelled=cancelled)
        if not status.startswith(b'00,'):
            raise StorageError('Format not confirmed. Drive status '+petscii_label(status[:48].rstrip(b'\r')))
    view, names = directory(transfer(request, device, b'$', cancelled=cancelled))
    if cancelled and cancelled():
        raise StorageError('Directory request cancelled.')
    if action == 'format':
        if view['entries'] or view['name']!=name or view['id']!=disk_id or not view['free']:
            raise StorageError('Format verification failed. Check the disk with Directory.')
        return view
    if action == 'directory':
        return view
    index = args.get('index')
    if (args.get('revision')!=view['revision'] or type(index) is not int or not 0<=index<len(names)
            or not view['entries'][index]['program'] or names.count(names[index])!=1):
        raise StorageError('Select a closed, uniquely named PRG from a fresh directory.')
    program = transfer(request, device, b'0:'+names[index]+b',P,R', cancelled=cancelled)
    if cancelled and cancelled():
        raise StorageError('Read cancelled before program transfer.')
    start = int.from_bytes(program[:2],'little')
    if len(program)<3 or start<START or start+len(program)-2>65536:
        raise StorageError('Unsupported PRG size or load address. No program loaded.')
    request('POST', '/v1/runners:'+action+'_prg', 'physical disk program '+action, body=program)
    return dict(bytes=len(program)-2, address=start)
