# SPDX-License-Identifier: CC0-1.0
"""Viewer-owned digital joystick inputs for either Remote Control mode."""
import json
from threading import Lock, Timer
from time import monotonic

from live_fs import StorageError
from vic_keyboard import HOLD_LEASE, valid_token

DIRECTIONS = frozenset(('up', 'down', 'left', 'right', 'fire'))


class VicJoystick:
    def __init__(self):
        self.lock = Lock()
        self.token = None
        self.host = None
        self.port = 1
        self.sequence = 0
        self.held = set()
        self.deadline = 0
        self.timer = None

    def serve(self, handler, request):
        try:
            data = json.loads(handler.rfile.read(handler.length(2048)))
            action, token = data['action'], data['token']
            sequence, port, keys = data['sequence'], data['port'], data['keys']
            if (action not in ('open', 'state', 'close') or
                    not isinstance(token, str) or not valid_token(token) or
                    type(sequence) is not int or sequence < 1 or
                    type(port) is not int or port not in (1, 2) or
                    not isinstance(keys, list) or len(keys) > len(DIRECTIONS) or
                    any(not isinstance(key, str) or key not in DIRECTIONS for key in keys) or
                    (keys and action != 'state')):
                raise ValueError
        except (ValueError, KeyError, TypeError, StorageError):
            handler.json_response({'error': 'Invalid USB joystick state.'}, 400)
            return
        host = handler.server.target[0]
        try:
            with self.lock:
                self.apply(request, action, token, sequence, host, port, set(keys))
        except StorageError as error:
            handler.json_response({'error': str(error)}, 409)
            return
        handler.json_response({})

    def apply(self, request, action, token, sequence, host, port, keys):
        if action == 'open':
            if not host:
                raise StorageError('Connect to the C64U before enabling the USB joystick.')
            if self.held:
                raise StorageError('Another viewer has active joystick inputs. Release them before enabling this viewer.')
            self.token, self.host, self.port, self.sequence = token, host, port, sequence
            return
        if token != self.token or sequence <= self.sequence:
            if action == 'close':
                return
            raise StorageError('The USB joystick session has ended. Enable it again to continue.')
        self.sequence = sequence
        try:
            if action == 'close' or host != self.host:
                self.token = None
                self.update(request, self.port, set())
                if action != 'close':
                    raise StorageError('The C64U connection changed. Enable the USB joystick again.')
            else:
                self.update(request, port, keys)
        finally:
            if self.held:
                self.deadline = monotonic() + HOLD_LEASE
                if self.timer is None:
                    self.schedule(request, HOLD_LEASE)

    def update(self, request, port, keys):
        def event(transition, inputs):
            return {'kind': 'joystick', 'port': port, 'inputs': sorted(inputs), 'transition': transition}

        if port != self.port:
            self.update(request, self.port, set())
            self.port = port
        events = []
        if released := self.held - keys:
            events.append(event('release', released))
        if pressed := keys - self.held:
            events.append(event('press', pressed))
        if events:
            # Include unconfirmed presses in cleanup if the device response is lost.
            self.held.update(keys)
            request(self.host, 'POST', '/v1/machine:input', 'USB joystick input', json_body={'events': events})
            self.held = keys

    def schedule(self, request, delay):
        self.timer = Timer(delay, self.expire, args=(request,))
        self.timer.daemon = True
        self.timer.start()

    def expire(self, request):
        with self.lock:
            self.timer = None
            if not self.held:
                return
            remaining = self.deadline - monotonic()
            if remaining > 0:
                self.schedule(request, remaining)
                return
            try:
                self.update(request, self.port, set())
            except StorageError:
                self.schedule(request, HOLD_LEASE)
