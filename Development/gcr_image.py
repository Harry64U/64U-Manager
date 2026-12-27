# SPDX-License-Identifier: CC0-1.0
"""Read standard Commodore DOS sectors directly from circular G64/G71 tracks."""
from functools import reduce
from operator import xor
import re
from struct import unpack_from

from disk_images import SIDE_1541, SectorReader, sector_directory
from live_fs import StorageError

# Container layout: VICE manual, G64/G71. Disk encoding: Inside Commodore DOS.
SIGNATURES = {'g64': b'GCR-1541', 'g71': b'GCR-1571'}
SIDE_SLOTS = 84
MAX_TRACK = 8192
MAX_IMAGE = 12 + 2 * SIDE_SLOTS * (8 + 2 + MAX_TRACK + MAX_TRACK // 4)
NIBBLES = {symbol: value for value, symbol in enumerate((
    10, 11, 18, 19, 14, 15, 22, 23, 9, 25, 26, 27, 13, 29, 30, 21))}
# Only 256 of the 1024 possible symbol pairs are valid.
BYTE = {f'{a:05b}{b:05b}': hi * 16 + lo for a, hi in NIBBLES.items() for b, lo in NIBBLES.items()}


def decode(bits, size):
    if len(bits) < size * 10:
        raise StorageError('Truncated GCR block.')
    try:
        return bytes(BYTE[bits[i:i+10]] for i in range(0, size * 10, 10))
    except KeyError:
        raise StorageError('Invalid GCR symbol.') from None


def blocks(raw):
    # Cut at a zero so even a sync run split across the file boundary stays intact.
    bits = ''.join(f'{byte:08b}' for byte in raw)
    cut = bits.find('0')
    if cut < 0:
        return []
    bits = bits[cut:] + bits[:cut]
    sync = list(re.finditer('1{10,}', bits))
    if not sync:
        return []
    ring = bits + bits
    limits = [m.start() for m in sync[1:]] + [sync[0].start() + len(bits)]
    return [ring[m.end():limit] for m, limit in zip(sync, limits)]


def scan_track(raw, track, count):
    parts = blocks(raw)
    if not parts:
        raise StorageError('No GCR synchronization found.')
    found = {}
    faults = {}
    for i, part in enumerate(parts):
        if BYTE.get(part[:10]) != 8:
            continue
        try:
            header = decode(part, 8)
        except StorageError:
            continue  # No trustworthy sector number to associate with this block.
        number = header[2]
        if number >= count:
            continue
        try:
            if header[1] != reduce(xor, header[2:6]):
                raise StorageError('Invalid GCR header checksum.')
            if header[3] != track:
                raise StorageError('GCR track identity mismatch.')
            if header[6:] != b'\x0f\x0f':
                raise StorageError('Unsupported GCR sector header.')
            following = parts[(i + 1) % len(parts)]
            if BYTE.get(following[:10]) != 7:
                raise StorageError('Missing GCR data block.')
            data = decode(following, 260)
            payload = data[1:257]
            if reduce(xor, payload) != data[257]:
                raise StorageError('Invalid GCR data checksum.')
            record = (header[4:6][::-1], payload)
            if number in found and found[number] != record:
                raise StorageError('Conflicting copies of the same GCR sector.')
            found[number] = record
        except StorageError as error:
            faults[number] = str(error)
    for number in faults:
        found.pop(number, None)
    return found, faults


class GcrImage(SectorReader):
    def __init__(self, kind, raw):
        if kind not in SIGNATURES or len(raw) < 12 or raw[:8] != SIGNATURES[kind]:
            raise StorageError('Missing or incorrect GCR image signature.')
        version, slots, maximum = unpack_from('<BBH', raw, 8)
        self.double = kind == 'g71'
        if version or not 1 <= maximum <= MAX_TRACK or len(raw) > MAX_IMAGE:
            raise StorageError('Unsupported GCR version or image dimensions.')
        valid_slots = slots == 2 * SIDE_SLOTS if self.double else 1 <= slots <= SIDE_SLOTS
        if not valid_slots:
            raise StorageError('Unsupported GCR half-track table layout.')
        table_end = 12 + slots * 8
        if len(raw) < table_end:
            raise StorageError('Truncated GCR track or speed table.')
        self.raw = raw
        self.locations = {}
        self.problems = {}
        self.cache = {}
        self.warning = ''
        ranges = []
        for index in range(slots):
            offset, = unpack_from('<I', raw, 12 + index * 4)
            if not offset:
                continue
            if offset < table_end or offset + 2 > len(raw):
                self.problems[index] = 'Invalid track offset.'
                continue
            word, = unpack_from('<H', raw, offset)
            size = word & 0x7fff
            end = offset + 2 + size
            if not size or size > maximum or end > len(raw):
                self.problems[index] = 'Truncated or oversized track.'
                continue
            ranges.append((offset, end, index))
            if word & 0x8000:
                self.problems[index] = 'MFM track browsing is unsupported.'
                continue
            speed, = unpack_from('<I', raw, 12 + (slots + index) * 4)
            if speed > 3:
                # One two-bit speed code per track byte. No timing emulation needed.
                limit = speed + (size + 3) // 4
                if speed < table_end or limit > len(raw):
                    self.problems[index] = 'Invalid speed table offset.'
                    continue
                ranges.append((speed, limit, index))
            self.locations[index] = (offset + 2, end)
        last_end, last_index = 0, None
        for start, end, index in sorted(ranges):
            if start < last_end:
                self.problems[index] = self.problems[last_index] = 'Overlapping GCR records.'
            if end > last_end:
                last_end, last_index = end, index

        self.tracks = SIDE_1541
        self.disk_id = None
        bam = self.sector(18, 0)
        if bam[:3] != b'\x12\x01A':
            raise StorageError('Unsupported Commodore DOS directory header.')
        if self.double and bam[3] == 0x80:
            self.tracks = SIDE_1541 * 2
        elif self.double and bam[3] != 0:
            raise StorageError('Unsupported G71 side flag.')

    def sector(self, track, index):
        self.offset(track, index)
        slot = 2 * (track - 1) if track <= 35 else SIDE_SLOTS + 2 * (track - 36)
        where = f'Track {track}, sector {index}'
        if slot not in self.cache and slot not in self.problems:
            if slot not in self.locations:
                self.problems[slot] = 'Track absent.'
            else:
                start, end = self.locations[slot]
                try:
                    self.cache[slot] = scan_track(self.raw[start:end], track, self.tracks[track - 1])
                except StorageError as error:
                    self.problems[slot] = str(error)
        if slot in self.problems:
            raise StorageError(f'{where} — {self.problems[slot]}')
        records, errors = self.cache[slot]
        if index not in records:
            reason = errors.get(index, 'No valid GCR sector header found.')
            raise StorageError(f'{where} — {reason}')
        identity, payload = records[index]
        if self.disk_id is None:
            self.disk_id = payload[162:164]
        if identity != self.disk_id:
            raise StorageError(f'{where} — disk ID mismatch.')
        return payload

    def allocation(self, kind, header):
        try:
            return super().allocation(kind, header)
        except StorageError as error:
            # Loss of the secondary BAM need not hide a valid directory.
            self.warning = f'Free space unavailable. {error}'
            return None, None

    def directory_record(self, slot):
        # Slots are logical DOS offsets, never offsets in the GCR container.
        number, position = divmod(slot - self.offset(18, 0), 256)
        if not 1 <= number < self.tracks[17] or position % 32:
            raise StorageError('Invalid GCR directory slot.')
        block = self.sector(18, number)
        return block[position + 2:position + 32]

    def listing(self):
        kind = 'd71' if len(self.tracks) == 70 else 'd64'
        result = sector_directory(kind, self, validate_programs=True, include_slots=True)
        result['editError'] = self.warning or 'GCR images are read-only in View Directory.'
        return result
