# SPDX-License-Identifier: CC0-1.0
"""Read directory sectors from Commodore sector images without modifying them."""
from dataclasses import dataclass
from pathlib import PurePosixPath

from live_fs import StorageError

DIRECTORY_FORMATS = frozenset(('d64', 'd71', 'd81'))
EDITOR_FORMATS = DIRECTORY_FORMATS | {'dnp'}
REVERSE_BITS = bytes(int(f'{value:08b}'[::-1], 2) for value in range(256))
MOUNT_FORMATS = {'d64': '1541', 'g64': '1541', 'd71': '1571', 'g71': '1571', 'd81': '1581'}
# Sector counts indexed by physical track, beginning with track 1.
SIDE_1541 = (21,) * 17 + (19,) * 7 + (18,) * 6 + (17,) * 5
GEOMETRIES = {
    'd64': (SIDE_1541, SIDE_1541 + (17,) * 5, SIDE_1541 + (17,) * 7),
    'd71': (SIDE_1541 * 2,),
    'd81': ((40,) * 80,),
}
FILE_TYPES = ('DEL', 'SEQ', 'PRG', 'USR', 'REL', 'CBM')


def image_format(name):
    return PurePosixPath(name).suffix.lower().removeprefix('.')


def geometry(kind, length):
    if kind == 'dnp' and length % 65536 == 0 and 1 <= length // 65536 <= 255:
        return (256,) * (length // 65536)
    for tracks in GEOMETRIES.get(kind, ()):
        sectors = sum(tracks)
        if length in (256 * sectors, 257 * sectors):
            return tracks
    raise StorageError('The disk image size does not match a supported sector layout.')


# Commodore 64 uppercase/graphics character set. The C0–DF range repeats
# 60–7F, E0–FE repeats A0–BE, and FF is another pi.
PETSCII_GRAPHICS = (
    0x2500, 0x2660, 0x1FB72, 0x1FB78, 0x1FB77, 0x1FB76, 0x1FB7A, 0x1FB71,
    0x1FB74, 0x256E, 0x2570, 0x256F, 0x1FB7C, 0x2572, 0x2571, 0x1FB7D,
    0x1FB7E, 0x2022, 0x1FB7B, 0x2665, 0x1FB70, 0x256D, 0x2573, 0x25CB,
    0x2663, 0x1FB75, 0x2666, 0x253C, 0x1FB8C, 0x2502, 0x03C0, 0x25E5,
)
PETSCII_BLOCKS = (
    0x00A0, 0x258C, 0x2584, 0x2594, 0x2581, 0x258F, 0x2592, 0x2595,
    0x1FB8F, 0x25E4, 0x1FB87, 0x251C, 0x2597, 0x2514, 0x2510, 0x2582,
    0x250C, 0x2534, 0x252C, 0x2524, 0x258E, 0x258D, 0x1FB88, 0x1FB82,
    0x1FB83, 0x2583, 0x1FB7F, 0x2596, 0x259D, 0x2518, 0x2598, 0x259A,
)
PETSCII_PUNCTUATION = {0x5c: '£', 0x5e: '↑', 0x5f: '←'}


def petscii_label(raw):
    result = []
    for byte in raw.rstrip(b'\xa0\x00'):
        if byte == 0xff:
            byte = 0x7e
        elif 0xc0 <= byte <= 0xdf:
            byte -= 0x60
        elif 0xe0 <= byte <= 0xfe:
            byte -= 0x40

        if 0x20 <= byte < 0x60:
            glyph = PETSCII_PUNCTUATION.get(byte, chr(byte))
        elif 0x60 <= byte <= 0x7f:
            glyph = chr(PETSCII_GRAPHICS[byte - 0x60])
        elif 0xa0 <= byte <= 0xbf:
            glyph = chr(PETSCII_BLOCKS[byte - 0xa0])
        else:
            glyph = '�'
        result.append(glyph)
    return ''.join(result)


class SectorReader:
    """Logical offsets identify directory slots regardless of the storage format."""
    errors = b''

    def offset(self, track, index):
        if not 1 <= track <= len(self.tracks) or not 0 <= index < self.tracks[track - 1]:
            raise StorageError('The disk directory refers to an invalid sector.')
        return (sum(self.tracks[:track - 1]) + index) * 256

    def inspect_files(self, entries, starts, native=False):
        """Index sector ownership once, including shared tails and sibling DNP folders."""
        owners = {}
        errors = self.errors
        visible = {entry['slot']: entry for entry in entries}
        measurements = {}
        files = list(entries)
        if native:
            # Walk other reachable folders without recursion or revisiting directory sectors.
            pending = [(1, 1)]
            visited = set()
            while pending:
                header = pending.pop()
                try:
                    block = self.sector(*header)
                    if block[2] != 0x48:
                        continue
                    pointer = tuple(block[:2])
                    while pointer[0] and pointer not in visited:
                        visited.add(pointer)
                        offset = self.offset(*pointer)
                        for slot in range(offset, offset + 256, 32):
                            flags = self.data[slot + 2]
                            if flags & 15 == 6:
                                pending.append(tuple(self.data[slot + 3:slot + 5]))
                            elif flags & 15 in (1, 2, 3, 4) and slot not in visible:
                                starts[slot] = tuple(self.data[slot + 3:slot + 5])
                                files.append({'slot': slot, 'name': petscii_label(self.data[slot+5:slot+21])})
                        pointer = tuple(self.data[offset:offset+2])
                except StorageError:
                    # A broken sibling must not prevent browsing this directory.
                    continue

        for entry in files:
            slot = entry['slot']
            if slot not in starts:
                continue
            pointer = starts[slot]
            count = length = 0
            address = None
            if errors and errors[slot // 256] != 1:
                entry['fileError'] = f'Directory sector reports disk error {errors[slot // 256]}.'
            while pointer[0]:
                try:
                    offset = self.offset(*pointer)
                except StorageError:
                    entry['fileError'] = f'Invalid track {pointer[0]}, sector {pointer[1]}.'
                    break
                where = f'track {pointer[0]}, sector {pointer[1]}'
                owner = owners.get(offset)
                if owner is entry:
                    entry['fileError'] = f'File chain loops at {where}.'
                    break
                if owner is not None:
                    for current, other in ((entry, owner), (owner, entry)):
                        current['fileError'] = f'Cross-linked with “{other["name"]}” at {where}.'
                    # The rest of this chain has already been indexed.
                    break
                owners[offset] = entry
                if errors and errors[offset // 256] != 1:
                    entry.setdefault('fileError', f'Disk error {errors[offset // 256]} at {where}.')
                try:
                    block = self.sector(*pointer)
                except StorageError as error:
                    entry['fileError'] = str(error)
                    break
                pointer = tuple(block[:2])
                used = 254 if pointer[0] else pointer[1] - 1
                if used < 0:
                    entry['fileError'] = 'Invalid final block length.'
                    break
                if not count and used >= 2:
                    address = int.from_bytes(block[2:4], 'little')
                length += used
                count += 1
            if slot not in visible:
                continue
            measurements[slot] = length, address
            if not count or count != entry['blocks']:
                entry.setdefault('fileError', 'Missing data or inconsistent directory block count.')
            if entry['type'] == 'PRG':
                if not entry['closed']:
                    entry['programError'] = 'The PRG was not closed.'
                elif address is None or length <= 2:
                    entry['programError'] = 'Missing PRG load address or program data.'
                elif address + length - 2 > 65536:
                    entry['programError'] = 'The program extends beyond C64 address $FFFF.'

        # A later entry can implicate an earlier, otherwise valid program.
        for entry in entries:
            if entry['type'] == 'PRG':
                entry['validProgram'] = False
            if not entry['closed'] or entry.get('fileError') or entry['slot'] not in measurements:
                continue
            length, address = measurements[entry['slot']]
            entry['byteSize'] = length
            if entry['type'] == 'PRG' and not entry.get('programError'):
                payload = length - 2
                entry.update(validProgram=True, loadAddress=address, endAddress=address + payload - 1,
                             programSize=payload)

    def directory_sectors(self, start, track):
        seen = set()
        while start[0]:
            if start in seen or (track is not None and start[0] != track):
                raise StorageError('The disk directory has an invalid sector chain.')
            seen.add(start)
            offset = self.offset(*start)
            sector = self.sector(*start)
            yield offset, sector
            start = tuple(sector[:2])

    def directory(self, start, track, validate_programs):
        entries = []
        starts = {}
        for offset, sector in self.directory_sectors(start, track):
            for slot in range(0, 256, 32):
                flags = sector[slot + 2]
                if not flags:
                    continue
                code = flags & 15
                filename = sector[slot + 5:slot + 21]
                entry = {
                    'name': petscii_label(filename),
                    'filenameBytes': filename.hex(),
                    'type': ('DIR' if track is None and code == 6 else
                             FILE_TYPES[code] if code < len(FILE_TYPES) else 'Unknown'),
                    'blocks': int.from_bytes(sector[slot + 30:slot + 32], 'little'),
                    'closed': bool(flags & 0x80),
                    'slot': offset + slot,
                }
                if validate_programs and code in (1, 2, 3, 4):
                    starts[offset + slot] = tuple(sector[slot + 3:slot + 5])
                entries.append(entry)
        if validate_programs:
            self.inspect_files(entries, starts, native=track is None)
        return entries

    def allocation_rows(self, kind, header):
        if kind == 'dnp':
            # CMD Native BAM starts at track 1, sector 2, byte 32. Each track
            # has 32 bytes with sector zero at the first byte's high bit.
            if self.sector(1, 2)[2:4] != b'H\xb7' or self.sector(1, 2)[8] != len(self.tracks):
                raise StorageError('The DNP allocation header does not match the image.')
            start = self.offset(1, 2) + 32
            for track in range(1, len(self.tracks) + 1):
                row = self.data[start + (track - 1) * 32:start + track * 32]
                bitmap = int.from_bytes(row.translate(REVERSE_BITS), 'little')
                yield track, 256, bitmap.bit_count(), bitmap
            return
        second = self.sector(53, 0) if kind == 'd71' else None
        bam = (self.sector(40, 1), self.sector(40, 2)) if kind == 'd81' else None
        for track, sectors in enumerate(self.tracks, 1):
            if track in ((40,) if kind == 'd81' else (18, 53)):
                continue
            if bam:
                offset = 16 + ((track - 1) % 40) * 6
                row = bam[(track - 1) // 40][offset:offset + 6]
                count, bitmap = row[0], row[1:]
            elif track <= 35:
                offset = track * 4
                count, bitmap = header[offset], header[offset + 1:offset + 4]
            else:
                offset = (track - 36) * 3
                count, bitmap = header[0xdd + track - 36], second[offset:offset + 3]
            mask = (1 << sectors) - 1
            yield track, sectors, count, int.from_bytes(bitmap, 'little') & mask

    def allocation(self, kind, header):
        if kind == 'd64' and len(self.tracks) != 35:
            # Extra tracks have several incompatible BAM conventions.
            return None, None
        rows = list(self.allocation_rows(kind, header))
        total = sum(sectors for _, sectors, _, _ in rows)
        if any(count != bitmap.bit_count() for _, _, count, bitmap in rows):
            return None, total
        return sum(count for _, _, count, _ in rows), total


@dataclass(frozen=True)
class SectorImage(SectorReader):
    data: bytes
    tracks: tuple

    @property
    def errors(self):
        return memoryview(self.data)[sum(self.tracks) * 256:]

    def sector(self, track, index):
        start = self.offset(track, index)
        return self.data[start:start + 256]


def read_directory(kind, data, *, validate_programs=False, include_slots=False):
    image = SectorImage(data, geometry(kind, len(data)))
    return sector_directory(kind, image, validate_programs=validate_programs, include_slots=include_slots)


def sector_directory(kind, image, *, validate_programs, include_slots):
    track, first, name_offset = (40, 3, 4) if kind == 'd81' else (18, 1, 0x90)
    header = image.sector(track, 0)
    if header[2] != (0x44 if kind == 'd81' else 0x41):
        raise StorageError('The disk image has an unsupported directory header.')
    free, total = image.allocation(kind, header)
    entries = image.directory((track, first), track, validate_programs)
    if not include_slots:
        for entry in entries:
            del entry['slot']
    return {
        'name': petscii_label(header[name_offset:name_offset + 16]),
        'id': petscii_label(header[name_offset + 18:name_offset + 20]),
        'free': free,
        'total': total,
        'entries': entries,
    }


def dnp_directory(image, folders, *, validate_programs=False):
    """Resolve a path of directory slots against the image, including nested DIR headers."""
    pointer = (1, 1)
    names = []
    seen = {pointer}
    for slot in [*folders, None]:
        header = image.sector(*pointer)
        if header[2] != 0x48 or not header[0]:
            raise StorageError('The DNP directory header is unsupported.')
        start = tuple(header[:2])
        entries = image.directory(start, None, validate_programs and slot is None)
        if slot is None:
            return header, start, entries, names
        entry = next((entry for entry in entries if entry['slot'] == slot and entry['type'] == 'DIR'
                      and entry['closed']), None)
        if entry is None:
            raise StorageError('The DNP folder changed. Reopen the image.')
        names.append(entry['name'])
        pointer = tuple(image.data[slot + 3:slot + 5])
        if pointer in seen:
            raise StorageError('The DNP folder hierarchy contains a loop.')
        seen.add(pointer)
