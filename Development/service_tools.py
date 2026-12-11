# SPDX-License-Identifier: CC0-1.0
"""Port and readiness checks shared by the service installers."""
from argparse import ArgumentParser
from time import monotonic, sleep

from launch import running
from server import LocalServer
from settings import config_path, read_settings, service_state
from version import read_version


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check', 'ready'))
    parser.add_argument('--timeout', type=int, default=20)
    options = parser.parse_args()
    if service_state() is None:
        parser.error('Set an absolute C64U_MANAGER_SERVICE_STATE directory.')
    _, port = read_settings(config_path())
    version = read_version()
    if options.operation == 'check':
        # Attempt the same loopback bind the real server uses. The service itself
        # binds again on startup, so a concurrent claimant still fails safely.
        try:
            with LocalServer(port, None, 21):
                return
        except OSError as error:
            parser.exit(1, f'Cannot use localhost:{port}: {error}\n')
    deadline = monotonic() + options.timeout
    while monotonic() < deadline:
        status = running(port)
        if status and status.get('service') is True and status.get('version') == version:
            print(f'http://localhost:{port}/')
            return
        sleep(0.2)
    parser.exit(1, f'64U Manager service did not become ready on localhost:{port}.\n')


if __name__ == '__main__':
    main()
