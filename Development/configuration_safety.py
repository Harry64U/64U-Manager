# SPDX-License-Identifier: GPL-2.0-or-later
"""Admission and recovery for a single Manager backend."""
from contextlib import contextmanager
from threading import Lock
from live_fs import StorageError
from video_confirmation import VideoConfirmation


def same_state(actual, expected):
    # Python equality alone treats a boolean as the integer 0 or 1.
    return (isinstance(actual, dict) and actual.keys() == expected.keys()
            and all(type(actual[k]) is type(v) and actual[k] == v for k, v in expected.items()))


class OperationBusy(StorageError):
    pass


class OperationGate:
    """Do not queue stale hardware commands. Existing stream observers may share video."""
    def __init__(self):
        self.lock = Lock()
        self.owner = None
        self.remote = {}
        self.picture = VideoConfirmation()

    @contextmanager
    def claim(self, command, inputs=()):
        remote = command.startswith('vic-')
        with self.lock:
            if self.owner:
                raise OperationBusy(f'{self.owner} is active. Wait for completion and refresh before retrying.')
            if remote:
                self.remote[command] = self.remote.get(command, 0) + 1
            else:
                shared = command in ('keyboard-test', 'restore-test')
                allowed = {'vic-video', 'vic-observe'} if shared else set()
                if command in ('video-change', 'video-output-preview'):
                    allowed = {'vic-observe'}
                if self.remote.keys() - allowed:
                    raise OperationBusy('Close remote streams and release remote controls before this operation.')
                for device in inputs:
                    with device.lock:
                        if device.held:
                            raise OperationBusy('Release remote keyboard and joystick inputs first.')
                self.owner = command
        try:
            yield
        finally:
            with self.lock:
                if remote:
                    self.remote[command] -= 1
                    if not self.remote[command]:
                        del self.remote[command]
                else:
                    self.owner = None


class RecoveryError(StorageError):
    def __init__(self, cause, status, fields, detail):
        self.recovery = dict(status=status, fields=list(fields), guidance=detail)
        super().__init__(f'{cause} {detail}')


def recover(cause, before, desired, attempted, read, write, *, irreversible=False):
    """Recover only owned, reversible changes. A lost response can follow a successful PUT."""
    if irreversible:
        raise RecoveryError(cause, 'uncertain', attempted,
                            'Persistence or device state is uncertain. Refresh and compare with the original '
                            'settings before retrying. No automatic reversal was attempted.') from cause
    try:
        live = read()
        def matches(a, b):
            return type(a) is type(b) and a == b
        for key in reversed(attempted):
            if any(live.get(k) != v for k,v in before.items() if k.startswith('SID Detected Socket ')):
                raise StorageError('Socket identity changed.')
            if key not in live:
                raise StorageError('Missing field.')
            if matches(live[key], before[key]):
                continue
            if not matches(live[key], desired[key]):
                raise StorageError('Concurrent change.')
            write(key, before[key])
            live = read()
            if not matches(live.get(key), before[key]):
                raise StorageError('Restore failed.')
        if live.keys() != before.keys() or any(not matches(live[k], v) for k,v in before.items()):
            raise StorageError('Baseline mismatch.')
    except (StorageError, OSError, KeyError, TypeError, ValueError) as error:
        raise RecoveryError(cause, 'unverified', attempted,
                            'Could not verify recovery. Refresh and review the original settings manually. '
                            'Do not retry automatically.') from error
    raise RecoveryError(cause, 'verified', attempted, 'Previous settings verified by readback.') from cause
