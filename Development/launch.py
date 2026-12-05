#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Start or reuse the local 64U Manager server."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

from settings import config_path, read_settings, user_directory

ROOT = Path(__file__).resolve().parent
OPENER = build_opener(ProxyHandler({}))


def url_for(port):
    return f'http://127.0.0.1:{port}/'


def running(port):
    request = Request(url_for(port) + 'api/local-settings', data=b'{}',
                      headers={'X-C64UE-Request': '1', 'Content-Type': 'application/json'})
    try:
        with OPENER.open(request, timeout=0.5) as response:
            payload = json.load(response)
            return isinstance(payload, dict) and payload.get('application') == 'c64ue-pc-edition'
    except (OSError, URLError, ValueError):
        return False


def desktop_file():
    def exec_argument(path):
        value = str(path).replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$').replace('`', '\\`')
        return '"' + value.replace('\\', '\\\\').replace('%', '%%') + '"'

    template = (ROOT.parent / '64u-manager.desktop.in').read_text(encoding='utf-8')
    return template.format(exec_command=f'{exec_argument(sys.executable)} {exec_argument(ROOT / "launch.py")}',
                           icon_path=ROOT / 'icons' / '64u-manager-logo.png')


def install():
    applications = user_directory('XDG_DATA_HOME', '.local/share') / 'applications'
    applications.mkdir(parents=True, exist_ok=True)
    shortcut = applications / 'c64ue-pc-edition.desktop'
    shortcut.write_text(desktop_file(), encoding='utf-8')
    print(shortcut)


def start():
    # Linux desktop launches share the startup lock. The listening socket also
    # prevents a duplicate server if processes have different state directories.
    from fcntl import LOCK_EX, flock

    state = user_directory('XDG_STATE_HOME', '.local/state') / 'c64ue'
    state.mkdir(parents=True, exist_ok=True)
    log = state / 'server.log'
    with (state / 'launcher.lock').open('a') as lock:
        flock(lock, LOCK_EX)
        _, port = read_settings(config_path())
        if running(port):
            return url_for(port)
        with log.open('ab') as output:
            server = subprocess.Popen([sys.executable, str(ROOT / 'server.py')], cwd=ROOT,
                                      stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                      start_new_session=True)
        deadline = monotonic() + 5
        while monotonic() < deadline:
            _, port = read_settings(config_path())
            if running(port):
                return url_for(port)
            if server.poll() is not None:
                break
            sleep(0.1)
        raise SystemExit(f'64U Manager could not start on port {port}. See {log}.')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='Install the desktop launcher for the current Linux user')
    args = parser.parse_args()
    if args.install:
        install()
        return
    url = start()
    if not webbrowser.open(url):
        raise SystemExit(f'64U Manager is running at {url}, but the default browser could not be opened.')


if __name__ == '__main__':
    main()
