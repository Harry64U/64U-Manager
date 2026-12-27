# SPDX-License-Identifier: GPL-2.0-or-later
"""A single server-owned preview shared across replacement listeners."""
import secrets
import threading
import time
from live_fs import StorageError


class VideoConfirmation:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = 'idle'
        self.token = None
        self.result = None

    def guard(self):
        with self.lock:
            if self.state in ('pending', 'failed'):
                raise StorageError('Confirm or restore the video picture before making other changes.')

    def begin(self, restore):
        with self.lock:
            self.token = secrets.token_urlsafe(24)
            self.restore = restore
            self.result = None
            self.state = 'pending'
            self.deadline = time.monotonic() + 15
            self.timer = threading.Timer(15, self.expire, (self.token,))
            self.timer.daemon = True
            try:
                self.timer.start()
            except RuntimeError:
                self.rollback()
                raise StorageError('The picture check could not start. Check the video settings.')
            return {'token': self.token}

    def expire(self, token):
        with self.lock:
            if token == self.token and self.state == 'pending':
                self.rollback()

    def rollback(self):
        self.timer.cancel()
        try:
            self.result = self.restore()
        except Exception:
            self.state = 'failed'
            return
        self.state = 'reverted'
        self.restore = None

    def decide(self, args):
        with self.lock:
            if not isinstance(args, dict) or not self.token or args.get('token') != self.token:
                raise StorageError('This picture check has ended. Refresh the video settings.')
            action = args.get('action')
            remaining = self.deadline - time.monotonic()
            if self.state == 'pending':
                if remaining <= 0 or action == 'revert':
                    self.rollback()
                elif action == 'keep':
                    self.timer.cancel()
                    self.restore = None
                    self.state = 'kept'
            elif self.state == 'failed' and action == 'revert':
                self.rollback()
            return dict(state=self.state, remainingMs=max(0, int(remaining*1000)), result=self.result)
