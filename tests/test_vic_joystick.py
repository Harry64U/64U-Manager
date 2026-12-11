# SPDX-License-Identifier: CC0-1.0
from unittest import TestCase
from unittest.mock import Mock

from live_fs import StorageError
from vic_joystick import VicJoystick


class VicJoystickTest(TestCase):
    def setUp(self):
        self.native = Mock()
        self.joystick = VicJoystick()
        self.joystick.schedule = Mock()
        self.change('open', 1)

    def change(self, action, sequence, port=1, keys=(), host='c64u'):
        with self.joystick.lock:
            self.joystick.apply(self.native, action, 'viewer', sequence, host, port, set(keys))

    def test_diagonal_fire_port_transfer_and_close(self):
        self.change('state', 2, keys=('up', 'right', 'fire'))
        self.change('state', 3, keys=('up', 'right', 'fire'))
        self.change('state', 4, port=2, keys=('left',))
        self.change('close', 5, port=2)
        events = [call.kwargs['json_body']['events'] for call in self.native.call_args_list]
        self.assertEqual(events, [
            [dict(kind='joystick', port=1, inputs=['fire', 'right', 'up'], transition='press')],
            [dict(kind='joystick', port=1, inputs=['fire', 'right', 'up'], transition='release')],
            [dict(kind='joystick', port=2, inputs=['left'], transition='press')],
            [dict(kind='joystick', port=2, inputs=['left'], transition='release')],
        ])
        with self.assertRaises(StorageError):
            self.change('state', 6, port=2, keys=('fire',))

    def test_expired_window_and_device_change_release_the_original_port(self):
        self.change('state', 2, keys=('fire',))
        self.joystick.deadline = 0
        self.joystick.expire(self.native)
        self.assertFalse(self.joystick.held)
        self.change('state', 3, port=2, keys=('down',))
        with self.assertRaises(StorageError):
            self.change('state', 4, port=1, keys=('fire',), host='other')
        self.assertEqual(self.native.call_args.args[0], 'c64u')
        self.assertEqual(self.native.call_args.kwargs['json_body']['events'], [
            dict(kind='joystick', port=2, inputs=['down'], transition='release')
        ])
