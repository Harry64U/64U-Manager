# SPDX-License-Identifier: CC0-1.0
from struct import pack
from unittest import TestCase

from vic_audio import AudioPackets, BATCH_HEADER, SOURCE_PORT


class AudioPacketTest(TestCase):
    source = ('192.0.2.10', SOURCE_PORT)
    stereo = pack('<hh', -12345, 5678) * 192

    def packet(self, sequence):
        return pack('<H', sequence) + self.stereo

    def test_batches_stereo_payload_without_reordering_or_resampling(self):
        packets = AudioPackets()
        self.assertEqual(list(packets.push(self.packet(65535), self.source, 10)), [])
        batch, = packets.push(self.packet(0), self.source, 10.004)
        self.assertEqual(BATCH_HEADER.unpack_from(batch), (2, 65535, 10))
        self.assertEqual(batch[BATCH_HEADER.size:], self.stereo * 2)

    def test_loss_breaks_batch_and_duplicate_or_wrong_source_is_ignored(self):
        packets = AudioPackets()
        self.assertEqual(list(packets.push(self.packet(1), self.source, 10)), [])
        self.assertEqual(list(packets.push(self.packet(2), ('192.0.2.11', SOURCE_PORT), 11)), [])
        before_gap, = packets.push(self.packet(3), self.source, 12)
        self.assertEqual(BATCH_HEADER.unpack_from(before_gap), (1, 1, 10))
        self.assertEqual(list(packets.push(self.packet(3), self.source, 13)), [])
        self.assertEqual(list(packets.push(self.packet(2), self.source, 13)), [])
        self.assertEqual(list(packets.push(b'truncated', self.source, 13)), [])
        self.assertEqual(BATCH_HEADER.unpack_from(packets.flush()), (1, 3, 12))
