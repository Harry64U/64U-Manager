# SPDX-License-Identifier: CC0-1.0
from io import BytesIO
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from live_fs import StorageError
from vic_keyboard import VicKeyboard


class VicKeyboardTest(TestCase):
    def setUp(self):
        self.native = Mock()
        self.keyboard = VicKeyboard()
        self.keyboard.open('viewer', 'c64u', self.native)

    def tearDown(self):
        if self.keyboard.timer:
            self.keyboard.timer.cancel()

    def send(self, sequence, keys, *, token='viewer', restore=False):
        body = json.dumps(dict(sequence=sequence, keys=keys, token=token, restore=restore)).encode()
        handler = SimpleNamespace(rfile=BytesIO(body), length=lambda limit: len(body),
                                  server=SimpleNamespace(target=('c64u',)), json_response=Mock())
        self.keyboard.serve(handler, self.native)
        return handler.json_response.call_args.args

    def test_stale_press_cannot_reactivate_released_key(self):
        self.send(1, ['left_shift', 'a'])
        self.send(3, [])
        self.send(2, ['a'])
        self.assertEqual(self.native.call_count, 2)
        self.assertEqual(self.native.call_args.kwargs['json_body']['events'], [
            dict(kind='keyboard', inputs=['a', 'left_shift'], transition='release')
        ])

    def test_close_cleans_up_even_if_press_response_was_lost(self):
        self.native.side_effect = StorageError('timeout')
        self.assertEqual(self.send(1, ['a'])[1], 502)
        self.native.side_effect = None
        self.keyboard.close(self.native)
        self.assertEqual(self.native.call_args.kwargs['json_body']['events'], [
            dict(kind='keyboard', inputs=['a'], transition='release')
        ])
        self.assertEqual(self.send(2, ['a'])[1], 409)

    def test_wrong_session_and_nonkeyboard_input_cannot_reach_hardware(self):
        self.assertEqual(self.send(1, ['a'], token='other')[1], 409)
        self.assertEqual(self.send(1, ['fire'])[1], 400)
        self.native.assert_not_called()

    def test_expired_hold_releases_keys_lost_on_window_close(self):
        self.send(1, ['cursor_left_right'])
        self.keyboard.timer.cancel()
        self.keyboard.deadline = 0
        self.keyboard.expire(self.native)
        self.assertEqual(self.native.call_args.kwargs['json_body']['events'], [
            dict(kind='keyboard', inputs=['cursor_left_right'], transition='release')
        ])
