# SPDX-License-Identifier: CC0-1.0
"""Local startup coordination for the Linux and Windows launchers."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import gettempdir
from time import monotonic, sleep

from settings import service_state, user_directory


def state_directory():
    service = service_state()
    if service is not None:
        return service
    if os.name == 'nt':
        return Path(gettempdir()) / '64u-manager'
    return user_directory('XDG_STATE_HOME', '.local/state') / 'c64ue'


@contextmanager
def instance_lock(filename, timeout=0):
    directory = state_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / filename).open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            def acquire():
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            from fcntl import LOCK_EX, LOCK_NB, flock
            def acquire():
                flock(lock, LOCK_EX | LOCK_NB)
        deadline = monotonic() + timeout
        while True:
            try:
                acquire()
                break
            except OSError as error:
                if monotonic() >= deadline:
                    raise TimeoutError('Another 64U Manager instance is starting or stopping.') from error
                sleep(0.1)
        yield


def instance_record():
    return state_directory() / 'backend.json'


def backend_record():
    try:
        return json.loads(instance_record().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def pid_namespace():
    if os.name == 'nt':
        return None
    try:
        return os.readlink('/proc/self/ns/pid')
    except OSError:
        return None


def backend_stopped():
    try:
        with instance_lock('backend.lock'):
            return True
    except TimeoutError:
        return False


def publish_backend(port, token):
    record = instance_record()
    temporary = record.with_suffix('.tmp')
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as output:
        json.dump({'port': port, 'pid': os.getpid(), 'token': token, 'namespace': pid_namespace()}, output)
    os.replace(temporary, record)


def wait_for_exit(pid, namespace, request_stop, timeout=30):
    """Acquire a stable process reference before requesting a cooperative stop."""
    if os.name == 'nt':
        from ctypes import WinDLL, WinError
        from ctypes.wintypes import BOOL, DWORD, HANDLE
        kernel = WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = (DWORD, BOOL, DWORD)
        kernel.OpenProcess.restype = HANDLE
        kernel.WaitForSingleObject.argtypes = (HANDLE, DWORD)
        kernel.WaitForSingleObject.restype = DWORD
        kernel.CloseHandle.argtypes = (HANDLE,)
        handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE only
        if not handle:
            raise WinError()
        try:
            request_stop()
            return kernel.WaitForSingleObject(handle, timeout * 1000) == 0
        finally:
            kernel.CloseHandle(handle)

    from select import poll, POLLIN
    same_namespace = namespace is not None and namespace == pid_namespace()
    if same_namespace and hasattr(os, 'pidfd_open'):
        try:
            handle = os.pidfd_open(pid)
        except OSError:
            handle = None
        if handle is not None:
            try:
                watcher = poll()
                watcher.register(handle, POLLIN)
                request_stop()
                return bool(watcher.poll(timeout * 1000))
            finally:
                os.close(handle)

    request_stop()
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if not same_namespace:
            if backend_stopped():
                return True
        else:
            try:
                os.kill(pid, 0)  # Liveness check only.
            except ProcessLookupError:
                return True
        sleep(0.1)
    return False
