# SPDX-License-Identifier: CC0-1.0
"""Verified edits on staged Commodore disk images using the C64U FTP filesystem."""
from dataclasses import asdict
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
import re
from uuid import uuid4

from disk_images import EDITOR_FORMATS, SectorImage, dnp_directory, geometry, image_format, petscii_label, read_directory
from gcr_image import GcrImage, MAX_IMAGE as MAX_GCR_IMAGE, SIGNATURES as GCR_FORMATS
from live_fs import StorageError, dnp_name

IMAGE_TYPES = {'SEQ': 1, 'PRG': 2, 'USR': 3}
MAX_FLOPPY_FILE = 3160 * 254
MAX_DNP_FILE = 255 * 256 * 254
WRAPPER = b'C64File\0'


class MountedImageError(StorageError):
    def __init__(self, message, advisory):
        super().__init__(message)
        self.advisory = advisory


def read_bytes(storage, path, size):
    data = BytesIO()
    storage.retrieve(path, size, data)
    return data.getvalue()


def native_name(text):
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._+&!'()$#@-]{0,15}", text) or text.endswith(' '):
        raise StorageError('Enter a Commodore name of 1–16 supported letters, numbers or punctuation marks.')
    return text.upper().encode('ascii').ljust(16, b'\xa0')


def name_key(name):
    return petscii_label(name).casefold()


def raw_entry(data, slot):
    return data[slot + 2:slot + 32]


def chain_contents(image, raw, sectors=None):
    track, sector = raw[1:3]
    seen = set()
    data = bytearray()
    while track:
        pointer = (track, sector)
        if pointer in seen:
            raise StorageError('A selected file has an invalid block chain.')
        seen.add(pointer)
        block = image.sector(*pointer)
        track, sector = block[:2]
        if not track and not sector:
            raise StorageError('A selected file has an invalid final block.')
        data.extend(block[2:256 if track else sector + 1])
    if not seen or len(seen) != int.from_bytes(raw[28:30], 'little'):
        raise StorageError('A selected file has an inconsistent block count.')
    if sectors is not None:
        sectors.update(seen)
    return bytes(data)


class Disk:
    def __init__(self, storage, descriptor, write=False):
        self.location = descriptor['location']
        self.parent = storage.directory(descriptor['location'], write=write)
        self.entry, = storage.selected(self.parent, [descriptor['name']])
        self.path = self.parent + '/' + self.entry.name
        self.kind = image_format(self.entry.name)
        gcr = self.kind in GCR_FORMATS
        if self.entry.directory or (not gcr and self.kind not in EDITOR_FORMATS):
            raise StorageError('Choose a D64, D71, D81, DNP, G64 or G71 disk image.')
        self.folders = descriptor.get('folders', [])
        if (not isinstance(self.folders, list) or any(type(slot) is not int for slot in self.folders)
                or self.folders and self.kind != 'dnp'):
            raise StorageError('Invalid disk folder.')
        self.gcr = None
        self.selected_revision = descriptor.get('revision')
        if gcr:
            if write:
                raise StorageError('G64 and G71 images cannot be edited.')
            if not 12 <= self.entry.size <= MAX_GCR_IMAGE:
                raise StorageError('Unsupported GCR image size.')
            if 'revision' in descriptor and (not isinstance(self.selected_revision, str)
                                             or not re.fullmatch('[0-9a-f]{64}', self.selected_revision)):
                raise StorageError('Invalid image revision. Refresh the directory.')
        else:
            self.tracks = geometry(self.kind, self.entry.size)
        if write:
            storage.protect([self.path])
        self.data = read_bytes(storage, self.path, self.entry.size)
        self.revision = sha256(self.data).hexdigest()
        if 'revision' in descriptor and descriptor['revision'] != self.revision:
            raise StorageError('This disk image changed. Refresh its directory and select the files again.')
        if gcr:
            self.gcr = GcrImage(self.kind, self.data)
            self.tracks = self.gcr.tracks
        self.directory, self.directory_offsets = self.read_listing(self.data)
        self.inner_path = ''
        if self.folders:
            try:
                self.inner_path = '/' + '/'.join(dnp_name(name, directory=True) for name in self.directory['folders'])
            except StorageError:
                self.inner_path = None
        self.entries = {entry['slot']: entry for entry in self.directory['entries']}
        self.readonly = (
            gcr or len(self.data) != sum(self.tracks) * 256
            or self.kind == 'd64' and len(self.tracks) != 35
            or self.directory['free'] is None
            or self.inner_path is None
            or storage.in_dnp(self.parent)
            or not storage.writable(self.path.split('/')[1])
        )
        if write and self.readonly:
            raise StorageError('This image layout or storage location is read-only in Explore Disk.')

    def read_listing(self, data):
        if self.gcr:
            return self.gcr.listing(), set()
        if self.kind != 'dnp':
            return read_directory(self.kind, data, include_slots=True, validate_programs=True), set()
        image = SectorImage(data, self.tracks)
        header, start, entries, names = dnp_directory(image, self.folders, validate_programs=True)
        free, total = image.allocation('dnp', header)
        directory = {'name': petscii_label(header[4:20]), 'id': petscii_label(header[22:24]),
                     'free': free, 'total': total, 'entries': entries, 'folders': names}
        return directory, {offset for offset, _ in image.directory_sectors(start, None)}

    def listing(self, storage):
        reason = 'This image layout or storage location is read-only in Explore Disk.' if self.readonly else ''
        reason = self.directory.get('editError', reason)
        advisory = ''
        try:
            storage.protect([self.path])
        except MountedImageError as error:
            if not self.gcr:
                reason = str(error)
            advisory = error.advisory
        except StorageError as error:
            reason = str(error)
        for entry in self.entries.values():
            entry['canCopy'] = entry['closed'] and entry['type'] in IMAGE_TYPES and not entry.get('fileError')
            entry['canChange'] = entry['canCopy'] and not self.gcr and not (self.data[entry['slot'] + 2] & 0x40)
        return {**self.directory, 'revision': self.revision, 'editError': reason, 'mountAdvisory': advisory}

    def selected(self, slots, modify=False):
        if not isinstance(slots, list) or not slots or any(type(slot) is not int for slot in slots):
            raise StorageError('Select at least one disk file.')
        if len(set(slots)) != len(slots):
            raise StorageError('The selection contains duplicates.')
        for slot in slots:
            entry = self.entries.get(slot)
            if not entry or not entry['closed'] or entry['type'] not in IMAGE_TYPES:
                raise StorageError('Select closed PRG, SEQ or USR files.')
            if entry.get('fileError'):
                raise StorageError(f'“{entry["name"]}” — {entry["fileError"]}')
            if self.gcr and (modify or self.selected_revision != self.revision):
                raise StorageError('Refresh the read-only GCR directory before selecting files.')
            raw = self.gcr.directory_record(slot) if self.gcr else raw_entry(self.data, slot)
            if modify and raw[0] & 0x40:
                raise StorageError(f'“{entry["name"]}” is locked.')
            yield slot, raw, entry['type']

    def program(self, slots):
        if not isinstance(slots, list) or len(slots) != 1 or type(slots[0]) is not int:
            raise StorageError('Select one PRG file.')
        entry = self.entries.get(slots[0], {})
        problem = entry.get('fileError') or entry.get('programError')
        if problem:
            raise StorageError(f'Cannot load “{entry["name"]}” — {problem}')
        if not entry.get('validProgram'):
            raise StorageError('Select a closed PRG with a valid sector chain and load address.')
        # Keep the original two-byte load address. Host filename wrappers are for downloads only.
        _, _, _, data = next(self.files(slots))
        return data

    def files(self, slots):
        image = self.gcr or SectorImage(self.data, self.tracks)
        for slot, raw, kind in self.selected(slots):
            data = chain_contents(image, raw)
            if len(data) != self.entries[slot].get('byteSize'):
                raise StorageError('Extracted length differs from the validated file size.')
            yield raw[3:19], kind, raw[0], data


def from_host(name, data, chosen_name=None, chosen_type=None):
    if not isinstance(name, str) or not name:
        raise StorageError('This file has no valid name.')
    stem, sep, suffix = name.rpartition('.')
    kind = {'p00': 'PRG', 's00': 'SEQ', 'u00': 'USR'}.get(suffix.lower())
    if sep and kind:
        if len(data) < 26 or not data.startswith(WRAPPER) or data[24:26] != b'\0\0':
            raise StorageError('Invalid Commodore transfer file header.')
        raw = data[8:24]
        if not raw.rstrip(b'\0\xa0'):
            raise StorageError('The Commodore transfer file has no filename.')
        return (native_name(chosen_name) if chosen_name else raw, chosen_type or kind,
                0x80 | IMAGE_TYPES[chosen_type or kind], data[26:])
    kind = chosen_type or (suffix.upper() if sep and suffix.upper() in IMAGE_TYPES else 'USR')
    if kind not in IMAGE_TYPES:
        raise StorageError('Choose PRG, SEQ or USR.')
    return native_name(chosen_name or (stem if sep and suffix.upper() in IMAGE_TYPES else name)), kind, 0x80 | IMAGE_TYPES[kind], data


def to_host(item):
    name, kind, _, data = item
    native = name.rstrip(b'\xa0')
    if re.fullmatch(rb"[A-Z0-9][A-Z0-9 ._+&!'()$#@-]*", native) and not native.endswith((b'.', b' ')):
        stem = native.decode('ascii')
        if not re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', stem):
            return stem + '.' + kind.lower(), data
    stem = re.sub(r'[^A-Za-z0-9_-]+', '_', petscii_label(name)).strip('_')
    return 'C64-' + (stem or 'FILE') + '.' + kind[0].lower() + '00', WRAPPER + name + b'\0\0' + data


def alias(occupied):
    while True:
        name = '64U' + uuid4().hex[:10].upper()
        if name.casefold() not in occupied:
            occupied.add(name.casefold())
            return name


def edit_image(storage, disk, *, additions=(), removal=(), rename=None, mkdir=None):
    expected_names = {name_key(bytes.fromhex(entry['filenameBytes']))
                      for slot, entry in disk.entries.items() if slot not in removal}
    occupied = set(expected_names)
    occupied.update(name_key(bytes.fromhex(disk.entries[slot]['filenameBytes'])) for slot in removal)
    for name, _, _, _ in additions:
        key = name_key(name)
        if key in expected_names:
            raise StorageError(f'“{petscii_label(name)}” already exists. No files were replaced.')
        expected_names.add(key)
        occupied.add(key)
    if mkdir and mkdir.casefold() in occupied:
        raise StorageError(f'“{mkdir}” already exists.')
    if rename:
        slot, name = rename
        old = name_key(disk.data[slot + 5:slot + 21])
        if name_key(name) != old and name_key(name) in occupied:
            raise StorageError(f'“{petscii_label(name)}” already exists.')
    blocks = sum(max(1, (len(data) + 253) // 254) for _, _, _, data in additions)
    requested = blocks + (2 if mkdir else 0)
    freed = sum(disk.entries[slot]['blocks'] for slot in removal)
    available = disk.directory['free'] + freed
    if requested > available:
        raise StorageError(f'The disk needs {requested} blocks, but only {available} are available.')
    if any(not payload and kind == 'PRG' for _, kind, _, payload in additions):
        raise StorageError('An empty PRG cannot be copied.')

    old_image = SectorImage(disk.data, disk.tracks)
    released_sectors = set()
    for slot in removal:
        chain_contents(old_image, raw_entry(disk.data, slot), released_sectors)
    header = (old_image.sector(1, 1) if disk.kind == 'dnp'
              else old_image.sector(40 if disk.kind == 'd81' else 18, 0))
    unchanged = {slot: raw_entry(disk.data, slot) for slot in disk.entries if slot not in removal}
    if rename:
        slot, filename = rename
        raw = unchanged[slot]
        unchanged[slot] = raw[:3] + filename + raw[19:]
    storage.check_space(disk.parent, len(disk.data) * 2)

    def write(temporary, created):
        staged = bytearray(disk.data)
        deletes = []
        aliases = {}
        directory_path = temporary + disk.inner_path
        if rename:
            slot, filename = rename
            staged[slot + 5:slot + 21] = filename
        for slot in removal:
            entry = disk.entries[slot]
            tag = alias(occupied)
            staged[slot + 5:slot + 21] = native_name(tag)
            deletes.append(f'{directory_path}/{tag}.{entry["type"].lower()}')
        created.append((temporary, False))
        storage.ftp.storbinary('STOR ' + temporary, BytesIO(staged))
        for path in deletes:
            storage.ftp.delete(path)
        if mkdir:
            storage.ftp.mkd(f'{directory_path}/{mkdir}')
        for name, kind, flags, payload in additions:
            tag = alias(occupied)
            aliases[tag] = (name, kind, flags, payload)
            storage.ftp.storbinary(f'STOR {directory_path}/{tag}.{kind.lower()}', BytesIO(payload))
        staged = bytearray(read_bytes(storage, temporary, len(disk.data)))
        directory, current_offsets = disk.read_listing(staged)
        added_slots = {}
        for entry in directory['entries']:
            tag = entry['name']
            if mkdir and tag == mkdir and entry['type'] == 'DIR':
                slot = entry['slot']
                raw = raw_entry(staged, slot)
                child, start, children, _ = dnp_directory(SectorImage(staged, disk.tracks), [*disk.folders, slot])
                if children or entry['blocks'] != 2 or petscii_label(child[4:20]) != mkdir:
                    raise StorageError('The created DNP folder failed verification.')
                added_slots[slot] = raw
            elif tag in aliases:
                slot = entry['slot']
                filename, kind, flags, payload = aliases[tag]
                raw = raw_entry(staged, slot)
                if entry['type'] != kind or chain_contents(SectorImage(staged, disk.tracks), raw) != payload:
                    raise StorageError('The native FTP disk write did not preserve the file contents or type.')
                staged[slot + 2] = flags
                staged[slot + 5:slot + 21] = filename
                added_slots[slot] = raw_entry(staged, slot)
        if len(added_slots) != len(additions) + bool(mkdir):
            raise StorageError('The C64U did not register every copied disk file.')
        final, _ = disk.read_listing(staged)
        slots = {entry['slot']: raw_entry(staged, entry['slot']) for entry in final['entries']}
        directory_growth = len(current_offsets - disk.directory_offsets)
        if (slots != (unchanged | added_slots) or final['free'] != disk.directory['free'] + freed - requested - directory_growth
                or (final['name'], final['id']) != (disk.directory['name'], disk.directory['id'])):
            raise StorageError('The edited disk failed directory or allocation verification.')
        candidate = SectorImage(staged, disk.tracks)
        new_bitmaps = {}
        if disk.kind == 'dnp':
            new_bitmaps = {track: bitmap for track, _, _, bitmap in candidate.allocation_rows('dnp', header)}
        for track, sectors, _, bitmap in old_image.allocation_rows(disk.kind, header):
            for number in range(sectors):
                pointer = (track, number)
                offset = old_image.offset(*pointer)
                if disk.kind == 'dnp' and not bitmap & (1 << number) and pointer not in released_sectors:
                    if new_bitmaps[track] & (1 << number):
                        raise StorageError('A previously allocated DNP block was marked free unexpectedly.')
                if disk.kind == 'dnp' and (offset < 34 * 256 or offset in disk.directory_offsets):
                    continue
                if not (bitmap & (1 << number)) and pointer not in released_sectors:
                    if candidate.sector(*pointer) != old_image.sector(*pointer):
                        raise StorageError('A previously allocated disk sector changed unexpectedly.')
        for slot, raw in unchanged.items():
            entry = disk.entries[slot]
            if entry['closed'] and entry['type'] in IMAGE_TYPES:
                if chain_contents(candidate, raw) != chain_contents(old_image, raw_entry(disk.data, slot)):
                    raise StorageError('An existing file changed during the staged disk edit.')
        manifest = {'': (len(staged), sha256(staged).digest())}
        if additions:
            storage.ftp.storbinary('STOR ' + temporary, BytesIO(staged))
            storage.verify_tree(temporary, manifest)
        return manifest

    def before_replace(path):
        if storage.digest(path, len(disk.data)).hex() != disk.revision:
            raise StorageError('The original disk image changed during editing. Refresh before retrying.')

    storage.staged(disk.parent, disk.entry.name, write, storage.verify_tree, asdict(disk.entry),
                   suffix='.' + disk.kind, before_replace=before_replace)
    return Disk(storage, {'location': disk.location, 'name': disk.entry.name, 'folders': disk.folders}).listing(storage)


def import_files(storage, disk, additions, approval):
    targets = {}
    for entry in disk.entries.values():
        targets.setdefault(name_key(bytes.fromhex(entry['filenameBytes'])), []).append(entry)
    conflicts = []
    names = set()
    for index, (name, _, _, _) in enumerate(additions):
        key = name_key(name)
        if key in names:
            raise StorageError(f'The input contains more than one file named “{petscii_label(name)}”.')
        names.add(key)
        existing = targets.get(key, [])
        if existing:
            entry = existing[0]
            slot = entry['slot']
            replaceable = (len(existing) == 1 and entry['closed'] and entry['type'] in IMAGE_TYPES
                           and not raw_entry(disk.data, slot)[0] & 0x40)
            conflicts.append({'index': index, 'name': entry['name'], 'slot': slot, 'replaceable': replaceable})
    if not conflicts:
        if approval is not None:
            raise StorageError('The file conflicts changed. Review them before trying again.')
        return edit_image(storage, disk, additions=additions)

    fingerprint = sha256(repr((disk.path, disk.folders, disk.revision)).encode())
    for name, kind, flags, payload in additions:
        fingerprint.update(name + kind.encode() + bytes([flags]) + sha256(payload).digest())
    token = fingerprint.hexdigest()
    if approval is None:
        return {'conflicts': conflicts, 'count': len(additions), 'token': token}
    if not isinstance(approval, dict):
        raise StorageError('Invalid file conflict approval.')
    decisions = approval.get('decisions')
    if (approval.get('token') != token or not isinstance(decisions, list) or len(decisions) != len(conflicts)
            or any(choice not in ('replace', 'skip') for choice in decisions)):
        raise StorageError('The file conflicts changed or were not approved. Review them before trying again.')

    skipped, removal = set(), set()
    for conflict, decision in zip(conflicts, decisions):
        if decision == 'skip':
            skipped.add(conflict['index'])
        else:
            if not conflict['replaceable']:
                raise StorageError(f'“{conflict["name"]}” cannot be safely replaced.')
            removal.add(conflict['slot'])
    if len(skipped) == len(additions):
        return disk.listing(storage)
    return edit_image(storage, disk, additions=[item for i, item in enumerate(additions) if i not in skipped],
                      removal=removal)


def disk_editor(storage, args):
    action = args['action']
    if action == 'folder-paste':
        origin = Disk(storage, args['source'])
        files = [to_host(item) for item in origin.files(args['source']['slots'])]
        parent = storage.directory(args['destination'], write=True)
        if storage.in_dnp(parent):
            files = [(dnp_name(name), data) for name, data in files]
        existing = storage.listing(parent)
        planned = set()
        for name, _ in files:
            if name.casefold() in planned:
                raise StorageError('The selected files produce duplicate destination names.')
            planned.add(name.casefold())
            storage.destination(existing, name)
        for index, (name, data) in enumerate(files):
            try:
                storage.upload(args['destination'], name, BytesIO(data), len(data))
            except Exception as error:
                if index:
                    raise StorageError(f'Copied {index} of {len(files)} files before stopping: {error}') from error
                raise
        return None
    disk = Disk(storage, args, write=action not in ('open', 'download'))
    if action == 'open':
        return disk.listing(storage)
    if action == 'download':
        files = list(disk.files(args['slots']))
        if len(files) != 1:
            raise StorageError('Select one disk file to download.')
        name, data = to_host(files[0])
        return {'name': name, 'data': b64encode(data).decode('ascii')}
    if 'revision' not in args:
        raise StorageError('Refresh the disk directory before editing.')
    if action == 'mkdir':
        if disk.kind != 'dnp':
            raise StorageError('Subdirectories are available only in DNP images.')
        name = dnp_name(args['newName'], directory=True)
        return edit_image(storage, disk, mkdir=name)
    if action == 'delete':
        if args.get('confirmed') is not True:
            raise StorageError('Confirm before deleting disk files.')
        slots = {slot for slot, _, _ in disk.selected(args['slots'], modify=True)}
        return edit_image(storage, disk, removal=slots)
    if action == 'rename':
        selected = list(disk.selected(args['slots'], modify=True))
        if len(selected) != 1:
            raise StorageError('Select one disk file to rename.')
        return edit_image(storage, disk, rename=(selected[0][0], native_name(args['newName'])))
    max_file = MAX_DNP_FILE if disk.kind == 'dnp' else MAX_FLOPPY_FILE
    if action == 'upload':
        kind = args.get('fileType')
        if kind is not None and kind not in IMAGE_TYPES:
            raise StorageError('Choose PRG, SEQ or USR.')
        data = b64decode(args['content'], validate=True)
        additions = [from_host(args['filename'], data, args.get('newName'), kind)]
    elif action == 'paste':
        source = args['source']
        if 'slots' in source:
            origin = Disk(storage, source)
            if origin.path.casefold() == disk.path.casefold() and origin.folders == disk.folders:
                raise StorageError('Choose a different destination image or folder.')
            additions = list(origin.files(source['slots']))
        else:
            parent = storage.directory(source['location'])
            entries = storage.selected(parent, source['names'])
            if any(entry.directory or entry.size > max_file + 26 for entry in entries):
                raise StorageError('Select files that fit in the destination disk image.')
            minimum = sum(max(1, (entry.size - 26 + 253) // 254) for entry in entries)
            possible_space = disk.directory['free'] + sum(entry['blocks'] for entry in disk.entries.values()
                                                        if entry['closed'] and entry['type'] in IMAGE_TYPES)
            if minimum > possible_space:
                raise StorageError('The selected files exceed the available disk image space.')
            additions = [from_host(entry.name, read_bytes(storage, parent + '/' + entry.name, entry.size))
                         for entry in entries]
    else:
        raise StorageError('Unknown Explore Disk operation.')
    if any(len(item[3]) > max_file for item in additions):
        raise StorageError('A file is too large for the destination disk image.')
    return import_files(storage, disk, additions, args.get('approval'))
