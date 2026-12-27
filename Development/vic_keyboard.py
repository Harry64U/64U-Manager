# SPDX-License-Identifier: CC0-1.0
"""Keyboard state owned by a single experimental VIC viewer."""
import json
import re
from threading import Lock, Timer
from time import monotonic, sleep

from live_fs import StorageError

HOLD_LEASE = 1.5
KEYS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789') | set(
    'inst_del return cursor_left_right f7 f1 f3 f5 cursor_up_down left_shift right_shift '
    'plus minus period colon at comma pound star semicolon clr_home equals arrow_up slash '
    'arrow_left ctrl space commodore run_stop'.split()
)


class VicKeyboard:
    def __init__(self):
        self.lock = Lock()
        self.token = ''
        self.sequence = 0
        self.held = set()
        self.pressed_at = {}
        self.timer = None
        self.deadline = 0

    def open(self, token, host, request):
        with self.lock:
            self.update(request, set())
            self.token = token
            self.host = host
            self.sequence = 0

    def serve(self, handler, request):
        try:
            data = json.loads(handler.rfile.read(handler.length(2048)))
            token, sequence, keys, restore = (data[k] for k in ('token', 'sequence', 'keys', 'restore'))
            if (not isinstance(token, str) or type(sequence) is not int or sequence < 1 or
                    not isinstance(keys, list) or len(keys) > len(KEYS) or
                    any(not isinstance(key, str) or key not in KEYS for key in keys) or
                    type(restore) is not bool):
                raise ValueError
        except (ValueError, KeyError, TypeError, StorageError):
            handler.json_response({'error': 'Invalid VIC keyboard state.'}, 400)
            return

        actual_host = handler.server.target[0]
        try:
            with self.lock:
                if not self.token or token != self.token or self.host != actual_host:
                    handler.json_response({'error': 'The VIC keyboard session has ended.'}, 409)
                    return
                if sequence > self.sequence:
                    self.sequence = sequence
                    try:
                        self.update(request, set(keys), restore)
                    finally:
                        if self.held:
                            self.deadline = monotonic() + HOLD_LEASE
                            if self.timer is None:
                                self.schedule_release(request, HOLD_LEASE)
        except StorageError as error:
            handler.json_response({'error': str(error)}, 502)
            return
        handler.json_response({})

    def update(self, request, keys, restore=False):
        released, pressed = self.held - keys, keys - self.held
        if released:
            # Allow a quick physical tap to span at least one PAL or NTSC scan.
            remaining = max(self.pressed_at.get(key, 0) for key in released) + .04 - monotonic()
            if remaining > 0:
                sleep(remaining)
        events = []
        for transition, difference in (('release', released), ('press', pressed)):
            inputs = sorted(difference)
            events.extend({'kind': 'keyboard', 'inputs': inputs[i:i + 8], 'transition': transition}
                          for i in range(0, len(inputs), 8))
        if restore:
            events.append({'kind': 'keyboard', 'inputs': ['restore'], 'transition': 'tap'})
        if events:
            # Include possibly applied presses in cleanup if the native response is lost.
            self.held.update(keys)
            request(self.host, 'POST', '/v1/machine:input', 'VIC keyboard input', json_body={'events': events})
            self.held = keys
            now = monotonic()
            self.pressed_at = {key: now if key in pressed else self.pressed_at.get(key, now) for key in keys}

    def schedule_release(self, request, delay):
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
                self.schedule_release(request, remaining)
                return
            try:
                self.update(request, set())
            except StorageError:
                self.schedule_release(request, HOLD_LEASE)

    def close(self, request):
        with self.lock:
            self.token = ''
            self.update(request, set())


def valid_token(token):
    return re.fullmatch('[0-9a-f]{32}', token) is not None
