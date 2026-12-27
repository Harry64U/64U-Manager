#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Restart the local 64U Manager server."""
from argparse import ArgumentParser
import json
import os
from secrets import token_hex
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

from lifecycle import backend_record, backend_stopped, instance_lock, state_directory, wait_for_exit
from settings import config_path, read_settings, user_directory

ROOT = Path(__file__).resolve().parent
OPENER = build_opener(ProxyHandler({}))


def url_for(port):
    return f'http://127.0.0.1:{port}/'


def local_request(port, route, token=None):
    headers = {'X-C64UE-Request': '1', 'Content-Type': 'application/json'}
    if token is not None:
        headers['X-64U-Instance'] = token
    request = Request(url_for(port) + 'api/' + route, data=b'{}', headers=headers)
    with OPENER.open(request, timeout=2) as response:
        return json.load(response)


def running(port):
    try:
        payload = local_request(port, 'local-settings')
        return payload if payload.get('application') == 'c64ue-pc-edition' else None
    except (OSError, URLError, ValueError, AttributeError):
        return None


def stop_backend():
    # The backend lock distinguishes a stale record from a server that is still
    # draining work, including the gaps between two configured listening ports.
    if backend_stopped():
        return False

    deadline = monotonic() + 5
    while monotonic() < deadline:
        record = backend_record()
        if isinstance(record, dict):
            port, pid, token = (record.get(key) for key in ('port', 'pid', 'token'))
            if type(port) is int and type(pid) is int and pid > 0 and isinstance(token, str):
                live = running(port)
                if live and live.get('pid') == pid:
                    def stop_request():
                        response = local_request(port, 'backend-shutdown', token)
                        if response.get('pid') != pid:
                            raise RuntimeError('The previous 64U Manager did not confirm shutdown.')
                    if not wait_for_exit(pid, record.get('namespace'), stop_request):
                        raise RuntimeError('The previous 64U Manager is finishing active work. Wait and launch again.')
                    return True
        if backend_stopped():
            return True
        sleep(0.1)
    raise RuntimeError('Could not verify the previous 64U Manager. Wait for active work to finish and close it before retrying.')


def desktop_file():
    def exec_argument(path):
        value = str(path).replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$').replace('`', '\\`')
        return '"' + value.replace('\\', '\\\\').replace('%', '%%') + '"'

    template = (ROOT.parent / '64u-manager.desktop.in').read_text(encoding='utf-8')
    return template.format(exec_command=f'{exec_argument(sys.executable)} {exec_argument(ROOT / "launch.py")}',
                           icon_path=ROOT / 'icons' / '64u-manager-desktop.png')


def install():
    applications = user_directory('XDG_DATA_HOME', '.local/share') / 'applications'
    applications.mkdir(parents=True, exist_ok=True)
    shortcut = applications / 'c64ue-pc-edition.desktop'
    shortcut.write_text(desktop_file(), encoding='utf-8')
    print(shortcut)


def start(prepare=None):
    with instance_lock('launcher.lock', timeout=45):
        if prepare:
            prepare()
        if sys.platform == 'darwin' and not backend_stopped():
            # A second Finder launch must not interrupt an active operation.
            record = backend_record()
            if isinstance(record, dict):
                port, pid = record.get('port'), record.get('pid')
                if type(port) is int and 1024 <= port <= 65535 and type(pid) is int and pid > 0:
                    live = running(port)
                    if live and live.get('pid') == pid:
                        return url_for(port)
            raise RuntimeError('Manager is already starting or busy. Wait and open it again.')
        if sys.platform != 'darwin':
            stop_backend()
        _, port = read_settings(config_path())
        if running(port):
            raise RuntimeError(f'An older 64U Manager is running on port {port}. Close it normally after any active work, then try again.')
        log = state_directory() / 'server.log'
        windows = os.name == 'nt'
        with open(os.devnull if windows else log, 'ab') as output:
            server = subprocess.Popen([sys.executable, str(ROOT / 'server.py')], cwd=ROOT,
                                      stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                      start_new_session=not windows,
                                      creationflags=subprocess.CREATE_NO_WINDOW if windows else 0)
        deadline = monotonic() + 7
        while monotonic() < deadline and server.poll() is None:
            live = running(port)
            if live and live.get('pid') == server.pid:
                return url_for(port) + '?launch=' + token_hex(8)
            sleep(0.1)
        detail = f' See {log}.' if not windows else ''
        raise RuntimeError(f'64U Manager could not start on port {port}. Check that the port is available.{detail}')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='Install the desktop launcher for the current Linux user')
    args = parser.parse_args()
    if args.install:
        install()
        return
    try:
        url = start()
    except (OSError, RuntimeError) as error:
        parser.exit(1, f'{error}\n')
    if not webbrowser.open(url):
        raise SystemExit(f'64U Manager is running at {url}, but the default browser could not be opened.')


if __name__ == '__main__':
    main()
