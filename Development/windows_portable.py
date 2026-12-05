# SPDX-License-Identifier: CC0-1.0
"""Windows portable host. The file manager and HTTP backend are shared with Linux."""
from contextlib import ExitStack
from ctypes import WinDLL, WinError, get_last_error
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPCWSTR, LPVOID, HWND, UINT
from hashlib import sha256
from os import devnull, startfile
from pathlib import Path
import sys
from threading import Thread

from launch import running, url_for
from server import LocalServer
from settings import config_path, read_settings

kernel = WinDLL('kernel32', use_last_error=True)
user = WinDLL('user32', use_last_error=True)


def win_function(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


create_mutex = win_function(kernel, 'CreateMutexW', HANDLE, LPVOID, BOOL, LPCWSTR)
open_mutex = win_function(kernel, 'OpenMutexW', HANDLE, DWORD, BOOL, LPCWSTR)
release_mutex = win_function(kernel, 'ReleaseMutex', BOOL, HANDLE)
create_event = win_function(kernel, 'CreateEventW', HANDLE, LPVOID, BOOL, BOOL, LPCWSTR)
open_event = win_function(kernel, 'OpenEventW', HANDLE, DWORD, BOOL, LPCWSTR)
set_event = win_function(kernel, 'SetEvent', BOOL, HANDLE)
reset_event = win_function(kernel, 'ResetEvent', BOOL, HANDLE)
wait_handle = win_function(kernel, 'WaitForSingleObject', DWORD, HANDLE, DWORD)
close_handle = win_function(kernel, 'CloseHandle', BOOL, HANDLE)
message_box = win_function(user, 'MessageBoxW', int, HWND, LPCWSTR, LPCWSTR, UINT)

ALREADY_EXISTS = 183
NOT_FOUND = 2
WAIT_ABANDONED = 0x80
WAIT_TIMEOUT = 0x102
SYNCHRONIZE = 0x100000
MODIFY_EVENT = 2
MODIFY_MUTEX = 1
START_TIMEOUT = 5000
STOP_TIMEOUT = 30000
identity = str(Path(__file__).resolve().parent).casefold().encode('utf-8')
prefix = 'Local\\64UManager-' + sha256(identity).hexdigest()
mutex_name, ready_name, stop_name = (prefix + suffix for suffix in ('-instance', '-ready', '-stop'))


def keep(stack, handle):
    if not handle:
        raise WinError(get_last_error())
    stack.callback(close_handle, handle)
    return handle


def wait(handle, milliseconds):
    result = wait_handle(handle, milliseconds)
    if result in (0, WAIT_ABANDONED):
        return True
    if result == WAIT_TIMEOUT:
        return False
    raise WinError(get_last_error())


def open_browser(port):
    startfile(url_for(port))


def reuse(ready):
    if not wait(ready, START_TIMEOUT):
        raise RuntimeError('64U Manager is still starting or stopping. Try again shortly.')
    _, port = read_settings(config_path())
    if not running(port):
        raise RuntimeError('64U Manager is changing ports or stopping. Try again shortly.')
    open_browser(port)


def serve(port, address, ready, stop):
    listener = LocalServer(port, address, 21)
    first = True
    while listener:
        with listener:
            # Close only after the handlers have finished using files and FTP.
            listener.daemon_threads = False
            worker = Thread(target=listener.serve_forever)
            worker.start()
            try:
                set_event(ready)
                if first:
                    try:
                        open_browser(port)
                    except OSError:
                        message_box(None, f'Open {url_for(port)} in your browser.', '64U Manager', 0x40)
                    first = False
                while worker.is_alive():
                    if wait(stop, 100):
                        reset_event(ready)
                        listener.shutdown()
                        break
            finally:
                if worker.is_alive():
                    listener.shutdown()
                worker.join()
        listener = listener.replacement
        if wait(stop, 0):
            if listener is not None:
                listener.server_close()
            break


def run():
    with ExitStack() as stack:
        mutex = create_mutex(None, True, mutex_name)
        exists = get_last_error() == ALREADY_EXISTS
        keep(stack, mutex)
        if not exists:
            stack.callback(release_mutex, mutex)
        ready = keep(stack, create_event(None, True, False, ready_name))
        if exists:
            reuse(ready)
            return
        stop = keep(stack, create_event(None, True, False, stop_name))
        address, port = read_settings(config_path())
        try:
            serve(port, address, ready, stop)
        except OSError as error:
            raise RuntimeError(f'Could not start the local server on port {port}. {error}') from error


def stop():
    with ExitStack() as stack:
        signal = open_event(MODIFY_EVENT, False, stop_name)
        if not signal and get_last_error() == NOT_FOUND:
            message_box(None, 'No running server was found for this copy of 64U Manager.', '64U Manager', 0x40)
            return
        keep(stack, signal)
        mutex = keep(stack, open_mutex(SYNCHRONIZE | MODIFY_MUTEX, False, mutex_name))
        if not set_event(signal):
            raise WinError(get_last_error())
        if not wait(mutex, STOP_TIMEOUT):
            raise RuntimeError('64U Manager is still finishing an operation. Leave the USB stick connected and try Stop again.')
        release_mutex(mutex)
    message_box(None, 'The 64U Manager server has stopped.', '64U Manager', 0x40)


if __name__ == '__main__':
    # pythonw leaves standard streams unset, but HTTP handlers write to stderr.
    with open(devnull, 'w', encoding='utf-8') as sink:
        if sys.stderr is None:
            sys.stderr = sink
        if sys.stdout is None:
            sys.stdout = sink
        try:
            stop() if sys.argv[1:] == ['--stop'] else run()
        except Exception as error:
            message_box(None, str(error), '64U Manager', 0x10)
