# SPDX-License-Identifier: GPL-2.0-or-later
"""Recover interrupted Manager network edits without guessing a new address."""
import json
import re
import time

from configuration_safety import RecoveryError, same_state
from configurations import manage_configurations
from live_fs import StorageError
from settings import save_json_settings


def identity(request):
    info = request('GET', '/v1/info', 'verify C64U identity', timeout=2)
    mac = str((info or {}).get('ethernet_mac') or (info or {}).get('wifi_mac') or '').lower()
    if not re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', mac) or mac in (
            '00:00:00:00:00:00', 'ff:ff:ff:ff:ff:ff'):
        raise StorageError('Manager cannot identify this C64U safely. No network change was made.')
    return mac


def verify_device(request, expected):
    if identity(request) != expected:
        raise StorageError('This is a different C64U. Reconnect to the original device.')


def restore(request, path):
    if not path.exists():
        raise StorageError('No network recovery is pending.')
    record = json.loads(path.read_text())
    original, target = record['before'], record['target']
    # A new request opens a new HTTP connection. Retry only read-only checks.
    for delay in (0, .5, 1, 2):
        if delay:
            time.sleep(delay)
        try:
            found = identity(request)
            break
        except (OSError, StorageError):
            continue
    else:
        raise StorageError('Reconnect to the original C64U in Connection Settings, then restore network settings.')
    if found != record['device']:
        raise StorageError('Reconnect to the original C64U before restoring network settings.')

    def checked(method, *args, **kwargs):
        if method != 'GET':
            verify_device(request, found)
        return request(method, *args, **kwargs)

    result = manage_configurations(checked, {'group':'network'})
    live = {k:f['current'] for k,f in result['fields'].items()}
    if any(k not in live or live[k] not in (old, target[k]) for k,old in original.items()):
        raise StorageError('Another change was detected. Check the network settings on the C64U.')
    undo = {k:v for k,v in original.items() if live[k] != v}
    if undo:
        try:
            result = manage_configurations(checked, dict(group='network', sessionOnly=True,
                expected={k:live[k] for k in undo}, values=undo), save=True)
        except (StorageError, OSError):
            # The device may have applied the rollback before the reply was lost.
            # Re-read once without reissuing the change.
            verify_device(request, found)
            result = manage_configurations(checked, {'group':'network'})
    verify_device(request, found)
    if not same_state({k:result['fields'][k]['current'] for k in original if k in result['fields']}, original):
        raise StorageError('Manager could not verify the original network settings.')
    path.unlink()
    return result


def apply(request, path, args):
    if path.exists():
        raise StorageError('Restore the interrupted network change before editing again.')
    if args.get('group') != 'network' or 'confirmFlash' in args:
        raise StorageError('Choose a temporary network change.')
    device = identity(request)
    attempted = []

    def tracked(method, *params, **kwargs):
        if method != 'GET':
            verify_device(request, device)
            if not attempted:
                # Validation has completed. Record only the fields this edit owns.
                keys = [k for k,v in args['values'].items() if args['expected'][k] != v]
                save_json_settings(path, dict(device=device,
                    before={k:args['expected'][k] for k in keys},
                    target={k:args['values'][k] for k in keys}))
                attempted.extend(keys)
        return request(method, *params, **kwargs)

    try:
        result = manage_configurations(tracked, dict(args, sessionOnly=True), save=True)
        verify_device(request, device)
    except (StorageError, OSError) as failure:
        if not attempted:
            raise
        try:
            restore(request, path)
        except (StorageError, OSError) as error:
            raise RecoveryError(failure, 'unverified', attempted,
                'Reconnect to the original C64U, refresh Network Settings and choose Restore Network Settings.') from error
        raise RecoveryError(failure, 'verified', attempted,
                            'Manager reconnected and verified your original settings.') from failure
    if attempted:
        path.unlink()
    return result
