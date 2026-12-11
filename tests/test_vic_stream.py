# SPDX-License-Identifier: CC0-1.0
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Development'))
from vic_stream import CHUNK_BYTES, FRAME_HEADER, VIC_HEADER, VIDEO_PORT, VicFrames, VicVideo


def packet(frame, line, last=False, width=384, encoding=0):
    return (VIC_HEADER.pack(line // 4, frame, line | (0x8000 if last else 0), width, 4, 4, encoding)
            + bytes((line % 256,)) * CHUNK_BYTES)


class VicFramesTest(unittest.TestCase):
    def test_pal_and_ntsc_with_last_packet_arriving_early(self):
        receiver = VicFrames()
        for frame, height in ((65535, 272), (0, 240)):
            self.assertIsNone(receiver.push(packet(frame, height - 4, last=True), 1))
            for line in range(0, height - 8, 4):
                self.assertIsNone(receiver.push(packet(frame, line), 2))
            record = receiver.push(packet(frame, height - 8), 3)
            self.assertEqual(FRAME_HEADER.unpack_from(record), (height, 1))
            expected = b''.join(bytes((line % 256,)) * CHUNK_BYTES for line in range(0, height, 4))
            self.assertEqual(record[FRAME_HEADER.size:], expected)
            self.assertIsNone(receiver.push(packet(frame, height - 4, last=True), 4))

    def test_incomplete_stale_and_invalid_packets(self):
        receiver = VicFrames()
        self.assertIsNone(receiver.push(packet(4, 3), 0))
        self.assertIsNone(receiver.push(packet(4, 0, width=320), 0))
        self.assertIsNone(receiver.push(packet(4, 0, encoding=1), 0))
        self.assertIsNone(receiver.push(packet(4, 268, last=True)[:-1], 0))
        self.assertIsNone(receiver.frame)
        self.assertIsNone(receiver.push(packet(4, 268, last=True), 1))
        self.assertIsNone(receiver.push(packet(5, 0), 2))
        self.assertIsNone(receiver.push(packet(4, 0), 3))
        self.assertEqual(receiver.frame, 5)
        self.assertEqual(list(receiver.rows), [0])

    def test_relay_publishes_only_the_latest_complete_frame_in_a_burst(self):
        source = ('192.0.2.5', VIDEO_PORT)
        packets = [(packet(frame, line, line == height - 4), source)
                   for frame, height in ((1, 272), (2, 240))
                   for line in range(0, height, 4)]
        packets.append((packet(3, 0), source))
        receiver = Mock()
        receiver.recvfrom.side_effect = [*packets, BlockingIOError()]
        stopping = Event()
        writer = Mock(side_effect=lambda _: stopping.set())
        server = SimpleNamespace(stopping=stopping, target=('c64u',), replacement=None)
        handler = SimpleNamespace(server=server, wfile=SimpleNamespace(write=writer))
        with (patch('vic_stream.select', return_value=([receiver], [], [])),
              patch('vic_stream.monotonic', return_value=1),
              patch('vic_stream.time', side_effect=range(len(packets)))):
            VicVideo.relay(handler, receiver, 'c64u')
        writer.assert_called_once()
        self.assertEqual(FRAME_HEADER.unpack_from(writer.call_args.args[0]), (240, 68))


if __name__ == '__main__':
    unittest.main()
