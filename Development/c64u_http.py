# SPDX-License-Identifier: GPL-2.0-or-later
"""One source-port policy for the backend's outbound IPv4 C64U REST calls."""
from collections import deque
from contextlib import ExitStack
from http.client import HTTPConnection
import socket
from threading import Lock
from time import monotonic

from live_fs import StorageError

# C64U 1.2.1: same tuple still stale at 120 s, successful at 121 s.
# Add margin for firmware timer granularity and delayed connection teardown.
COOLDOWN = 150
MAX_CANDIDATES = 16


class PortHistory:
    """Keep active tuples reserved and expire closed ones in release order."""
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.in_use = set()
        self.closed = deque()
        self.lock = Lock()

    def claim(self, key):
        with self.lock:
            now = self.clock()
            while self.closed and self.closed[0][0] <= now:
                self.in_use.remove(self.closed.popleft()[1])
            if key in self.in_use:
                return False
            self.in_use.add(key)
            return True

    def release(self, key):
        with self.lock:
            self.closed.append((self.clock() + COOLDOWN, key))


_history = PortHistory()


class DeviceHTTPConnection(HTTPConnection):
    """One transaction. Call release_port after closing the response body."""
    key = None
    skipped = 0
    connect_ms = None

    def connect(self):
        if self.key is not None:
            raise StorageError('Unexpected second connection in a C64U request.')
        start = monotonic()
        with ExitStack() as rejected:
            for _ in range(MAX_CANDIDATES):
                # Bind port zero so platform ranges, exclusions and occupied
                # ports are honored. Rejected candidates never send a SYN.
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                except OSError:
                    raise StorageError('Cannot allocate a C64U socket. Wait and try again.') from None
                try:
                    sock.bind(('', 0))
                    key = (self.host, self.port, sock.getsockname()[1])
                except OSError:
                    sock.close()
                    raise StorageError('No local port available for the C64U. Wait and try again.') from None
                if not _history.claim(key):
                    rejected.callback(sock.close)
                    self.skipped += 1
                    continue
                self.key = key
                self.sock = sock
                break
            else:
                raise StorageError('Local C64U connections are busy. Wait and try again.')
        remaining = self.timeout - (monotonic() - start)
        if remaining <= 0:
            raise TimeoutError('C64U connection budget expired before connect.')
        sock.settimeout(remaining)
        try:
            sock.connect((self.host, self.port))
        finally:
            self.connect_ms = round(1000 * (monotonic() - start), 3)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def release_port(self):
        # http.client can close its socket while a response still owns the
        # stream. Start the cooldown at transaction cleanup, including errors.
        if self.key is not None:
            _history.release(self.key)
            self.key = None
