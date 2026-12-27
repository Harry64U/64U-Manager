# SPDX-License-Identifier: GPL-2.0-or-later
"""FTP storage adapter for the C64U. Flash is always read-only."""
from dataclasses import asdict, dataclass
from ftplib import FTP, Error as FTPError, error_perm
from hashlib import sha256
import re
from pathlib import PurePosixPath
from socket import SHUT_RDWR
from tempfile import TemporaryFile
from threading import Event, Lock
from uuid import uuid4
from zipfile import ZipFile, ZIP_STORED


class StorageError(Exception):
    pass


class DownloadCancelled(Exception):
    pass


class DownloadFTP(FTP):
    """Allow another request to interrupt this download's FTP sockets."""

    def __init__(self):
        super().__init__(timeout=15, encoding='utf-8')
        self.data_socket = None
        self.cancelled = Event()
        self.done = Event()
        self.lock = Lock()

    def check(self):
        if self.cancelled.is_set():
            raise DownloadCancelled()

    def cancel(self):
        with self.lock:
            self.cancelled.set()
            for sock in (self.sock, self.data_socket):
                if sock is not None:
                    try:
                        sock.shutdown(SHUT_RDWR)
                    except OSError:
                        pass

    def ntransfercmd(self, cmd, rest=None):
        self.check()
        sock, size = super().ntransfercmd(cmd, rest)
        with self.lock:
            if self.cancelled.is_set():
                sock.close()
                raise DownloadCancelled()
            self.data_socket = sock
        return sock, size


def segment(value):
    if (not isinstance(value, str) or not value.strip() or value in ('.', '..')
            or len(value.encode('utf-8', errors='surrogatepass')) > 255
            or any(c in '/\\:' or ord(c) < 32 or 127 <= ord(c) < 160
                   or 0xd800 <= ord(c) <= 0xdfff for c in value)):
        raise StorageError('Invalid file or folder name.')
    return value


VIRTUAL_DRIVE = 'virtual-hard-drive'
DNP_FILE_TYPES = {'prg', 'seq', 'usr'}


def dnp_name(name, directory=False, *, binary=False):
    segment(name)
    stem, dot, suffix = (name, '', '') if directory else name.rpartition('.')
    if binary and not directory and suffix.lower() not in DNP_FILE_TYPES:
        stem, dot, suffix = name, '.', 'usr'
        if len(stem) > 16:
            raise StorageError('The complete filename is too long for a DNP USR file. Use a name of at most 16 characters.')
    if (not re.fullmatch(r'[A-Za-z0-9_. -]{1,16}', stem) or stem.startswith(('.', ' ')) or stem.endswith((' ', '.'))
            or (not directory and suffix.lower() not in DNP_FILE_TYPES)):
        raise StorageError('DNP names require 1–16 Commodore filename characters. Use .prg, .seq or .usr for files.')
    return stem.upper() + dot + suffix.lower()


@dataclass(frozen=True)
class Entry:
    name: str
    directory: bool
    size: int | None
    modified: str | None = None


class Storage:
    device_root = True
    device_name = re.compile(r'(?:sd|flash|temp|usb[0-9]+)', re.I | re.ASCII)

    def __init__(self, ftp, *, temp_only=False, mounted_guard=None, partitions=None, discover_volumes=True):
        self.ftp = ftp
        self.temp_only = temp_only
        self.mounted_guard = mounted_guard
        self._volumes = self.discover_volumes() if discover_volumes else None
        self.space_unsupported = False
        self.partitions = partitions or {}
        self.dnp_roots = set()

    def discover_volumes(self):
        return dict.fromkeys(entry.name for entry in self.listing('/')
                             if entry.directory and self.device_name.fullmatch(entry.name))

    @property
    def volumes(self):
        if self._volumes is None:
            self._volumes = self.discover_volumes()
        return self._volumes

    def in_dnp(self, directory):
        return any(directory.casefold() == root or directory.casefold().startswith(root + '/') for root in self.dnp_roots)

    def stored_size(self, path, length):
        return max(254, (length + 253) // 254 * 254) if self.in_dnp(path.rsplit('/', 1)[0]) else length

    def writable(self, volume):
        if self.temp_only:
            return volume.casefold() == 'temp'
        return volume.casefold() in ('temp', 'sd') or bool(re.fullmatch(r'usb[0-9]+', volume, re.I))

    def check_space(self, path, required):
        if not required or self.space_unsupported:
            return
        try:
            response = self.ftp.sendcmd('AVBL ' + path)
        except error_perm as error:
            if str(error)[:3] not in ('500', '501', '502', '504', '550'):
                raise
            self.space_unsupported = True
            return
        match = re.fullmatch(r'213 ([0-9]+)', response)
        if match and int(match[1]) < required:
            raise StorageError(f'The destination has insufficient free space for {required:,} bytes.')

    def listing(self, path):
        entries = []
        # The server advertises MLSD. Read its default facts without sending OPTS.
        lines = []
        self.ftp.retrlines('MLSD ' + path, lines.append)
        for line in lines:
            raw_facts, sep, name = line.partition(' ')
            facts = dict(item.split('=', 1) for item in raw_facts.rstrip(';').split(';') if '=' in item)
            kind = facts.get('type', '').lower()
            if not sep:
                raise StorageError('The C64U returned a malformed folder listing.')
            if kind in ('cdir', 'pdir'):
                continue
            # Filter top-level services before validating local filenames. A
            # remote identifier can contain characters illegal on the C64U.
            if path == '/' and self.device_root and not self.device_name.fullmatch(name):
                continue
            if kind not in ('dir', 'file'):
                raise StorageError('The C64U returned an unsupported entry type.')
            segment(name)
            try:
                size = None if kind == 'dir' else int(facts['size'])
                if size is not None and size < 0:
                    raise ValueError()
            except (KeyError, ValueError) as error:
                raise StorageError('The C64U returned an invalid file size.') from error
            entries.append(Entry(name, kind == 'dir', size, facts.get('modify')))
        return entries

    def directory(self, location, write=False):
        if not isinstance(location, dict) or not isinstance(location.get('path'), list):
            raise StorageError('Invalid storage location.')
        volume = segment(location.get('volume'))
        parts = location['path']
        if volume == VIRTUAL_DRIVE:
            if not parts or not isinstance(parts[0], str) or parts[0] not in self.partitions:
                raise StorageError('Open an available Virtual Hard Drive partition first.')
            path = self.partitions[parts[0]]
            volume = path.split('/')[1]
            if path.lower().endswith('.dnp'):
                folder, name = path.rsplit('/', 1)
                entry, = self.selected(folder, [name])
                if not entry.directory:
                    self.dnp_roots.add(path.casefold())
            parts = parts[1:]
        else:
            path = '/' + volume
        if write and not self.writable(volume):
            raise StorageError('This storage volume is read-only.')
        if volume not in self.volumes:
            raise StorageError('The storage volume is unavailable.')
        for name in parts:
            segment(name)
            browse_image = location['volume'] == VIRTUAL_DRIVE and not self.in_dnp(path) and name.lower().endswith('.dnp')
            entry = next((item for item in self.listing(path) if item.name == name and (item.directory or browse_image)), None)
            if not entry:
                raise StorageError(f'Folder “{name}” no longer exists.')
            path += '/' + name
            if not entry.directory:
                self.dnp_roots.add(path.casefold())
        return path

    def search_folders(self, location):
        """Yield one batch per directory using the same FTP session for the full walk."""
        if location == {'volume': VIRTUAL_DRIVE, 'path': []}:
            roots = [{'volume': VIRTUAL_DRIVE, 'path': [name]} for name in self.partitions]
        else:
            roots = [location]
        for root in roots:
            pending = [(self.directory(root), root['path'])]
            while pending:
                directory, path = pending.pop()
                files = []
                for entry in self.listing(directory):
                    if entry.directory:
                        pending.append((directory + '/' + entry.name, [*path, entry.name]))
                    else:
                        item = asdict(entry)
                        if root['volume'] == VIRTUAL_DRIVE and not self.in_dnp(directory) and entry.name.lower().endswith('.dnp'):
                            item['browseDnp'] = True
                        files.append(item)
                yield path, files

    def selected(self, directory, names):
        if not isinstance(names, list) or not names:
            raise StorageError('Select at least one item.')
        entries = {entry.name: entry for entry in self.listing(directory)}
        seen = set()
        result = []
        for name in names:
            segment(name)
            if name in seen or name not in entries:
                raise StorageError(f'“{name}” is missing or appears twice in the selection.')
            seen.add(name)
            result.append(entries[name])
        return result

    @staticmethod
    def destination(entries, name, approved=None, directory=False):
        segment(name)
        if name.startswith('.'):
            raise StorageError('Names beginning with a dot are hidden by the C64U FTP listing.')
        if name.endswith((' ', '.')):
            raise StorageError('Names ending with a space or dot are not supported on C64U storage.')
        current = next((entry for entry in entries if entry.name.casefold() == name.casefold()), None)
        if approved is not None:
            if (current is None or asdict(current) != approved or current.directory
                    or directory or current.name != name):
                raise StorageError(f'“{name}” changed or cannot be replaced. Refresh and confirm again.')
        elif current:
            raise StorageError(f'“{name}” already exists in the destination. Replacement requires confirmation.')
        return current

    def protect(self, paths):
        if paths and self.mounted_guard is not None:
            self.mounted_guard(paths)

    def mkdir(self, location, name):
        path = self.directory(location, write=True)
        if self.in_dnp(path):
            name = dnp_name(name, directory=True)
        self.destination(self.listing(path), name)
        self.ftp.mkd(path + '/' + name)

    def rename(self, location, old, new, approved=None):
        path = self.directory(location, write=True)
        entry = self.selected(path, [old])[0]
        if self.in_dnp(path):
            new = dnp_name(new, entry.directory)
        if old == new:
            return
        existing = self.destination(self.listing(path), new, approved, entry.directory)
        self.protect([path + '/' + old] + ([path + '/' + existing.name] if existing else []))
        if existing is None:
            self.ftp.rename(path + '/' + old, path + '/' + new)
        else:
            self.move_verified(path, entry, path, new, approved)

    def tree(self, parent, entry):
        # Get the complete worklist before committing a recursive mutation.
        result = [(parent, entry)]
        if entry.directory:
            for child in self.listing(parent + '/' + entry.name):
                result.extend(self.tree(parent + '/' + entry.name, child))
        return result

    def remove(self, location, names, report):
        path = self.directory(location, write=True)
        selected = self.selected(path, names)
        self.protect([path + '/' + entry.name for entry in selected])
        plan = [item for entry in selected for item in reversed(self.tree(path, entry))]
        for index, (parent, entry) in enumerate(plan, 1):
            try:
                action = self.ftp.rmd if entry.directory else self.ftp.delete
                action(parent + '/' + entry.name)
            except (FTPError, OSError, EOFError) as error:
                if index > 1:
                    raise StorageError(f'Delete stopped after {index-1} of {len(plan)} entries: {error}') from error
                raise
            report(index, len(plan), 'items')

    def unique(self, parent, role, target=None, directory=False):
        token = uuid4().hex
        if target is not None and self.in_dnp(parent):
            name = 'C64UE-' + token[:10].upper()
            if not directory:
                name += '.' + target.rsplit('.', 1)[1]
        else:
            name = f'C64UE-{role}-' + token
        self.destination(self.listing(parent), name)
        return parent + '/' + name

    def staged(self, parent, name, write, verify, approved=None, directory=False, *, suffix='', before_replace=None):
        temporary = self.unique(parent, 'staging', name, directory)
        if suffix:
            temporary += suffix
            self.destination(self.listing(parent), temporary.rsplit('/', 1)[1])
        target = parent + '/' + name
        created = []
        backup = None
        publishing = False
        published = False
        verified = False
        try:
            if directory:
                self.ftp.mkd(temporary)
                created.append((temporary, True))
            manifest = write(temporary, created)
            existing = self.destination(self.listing(parent), name, approved, directory)
            if existing:
                backup_name = self.unique(parent, 'original', name)
                if before_replace:
                    before_replace(target)
                self.protect([target])
                backup = backup_name
                self.ftp.rename(target, backup)
            publishing = True
            self.ftp.rename(temporary, target)
            published = True
            verify(target, manifest)
            verified = True
            if backup:
                self.ftp.delete(backup)
            return manifest
        except Exception as error:
            if backup or publishing:
                # An interrupted rename may have succeeded. Preserve all candidates.
                # Restore only if the original is present under the backup name
                # and the final name is demonstrably free.
                restored = False
                if not verified:
                    try:
                        if published:
                            stage_name = temporary.rsplit('/', 1)[1]
                            self.destination(self.listing(parent), stage_name)
                            self.ftp.rename(target, temporary)
                        if backup:
                            entries = self.listing(parent)
                            if any(entry.name == backup.rsplit('/', 1)[1] for entry in entries):
                                self.destination(entries, name)
                                self.ftp.rename(backup, target)
                                restored = True
                    except (FTPError, OSError, EOFError, StorageError):
                        pass
                detail = f' Original restored to {target}.' if restored else (
                    f' Original backup may be at {backup}.' if backup else '')
                raise StorageError(f'{error} Check {target} and staging path {temporary} before retrying.{detail}') from error
            failures = []
            for path, is_directory in reversed(created):
                try:
                    (self.ftp.rmd if is_directory else self.ftp.delete)(path)
                except (FTPError, OSError, EOFError):
                    failures.append(path)
            if failures:
                raise StorageError(f'{error} Staging cleanup could not be confirmed at {temporary}.') from error
            raise

    def digest(self, path, size):
        checksum = sha256()

        class Sink:
            def write(self, chunk):
                checksum.update(chunk)

        self.retrieve(path, size, Sink())
        return checksum.digest()

    def upload(self, location, name, source, length, approved=None, *, before_replace=None):
        path = self.directory(location, write=True)
        if self.in_dnp(path):
            name = dnp_name(name)
        existing = self.destination(self.listing(path), name, approved)
        if existing:
            self.protect([path + '/' + existing.name])
        self.check_space(path, length)

        def write(temporary, created):
            checksum = sha256()
            while chunk := source.read(128 * 1024):
                checksum.update(chunk)
            source.seek(0)
            created.append((temporary, False))
            self.ftp.storbinary('STOR ' + temporary, source)
            expected = {'': (length, checksum.digest())}
            self.verify_tree(temporary, expected)
            return expected

        self.staged(path, name, write, self.verify_tree, approved, before_replace=before_replace)

    def verify_tree(self, path, manifest):
        parent, name = path.rsplit('/', 1)
        entry = self.selected(parent, [name])[0]
        actual = {}
        for ancestor, item in self.tree(parent, entry):
            absolute = ancestor + '/' + item.name
            relative = absolute[len(path):]
            if item.directory:
                actual[relative] = None
            elif relative in manifest and manifest[relative] and item.size == self.stored_size(absolute, manifest[relative][0]):
                actual[relative] = (manifest[relative][0], self.digest(absolute, item.size))
            else:
                raise StorageError(f'File size or tree changed while verifying {path}.')
        if actual != manifest:
            raise StorageError(f'SHA-256 or directory verification failed for {path}.')

    def duplicate(self, location, names, report):
        parent = self.directory(location, write=True)
        selected = self.selected(parent, names)
        if any(entry.directory for entry in selected):
            raise StorageError('Select files to duplicate.')
        for index, entry in enumerate(selected, 1):
            existing = {item.name.casefold() for item in self.listing(parent)}
            stem, extension = entry.name.rsplit('.', 1) if self.in_dnp(parent) else (entry.name, '')
            suffix = 0
            while True:
                backup = '.BAK' if extension else '.bak'
                backup += f'.{suffix}' if suffix else ''
                name = stem[:16 - len(backup)] + backup + '.' + extension if extension else stem + backup
                if name.casefold() not in existing:
                    break
                suffix += 1
            try:
                segment(name)
                self.copy(parent, entry, parent, name, None)
            except (FTPError, OSError, EOFError, StorageError) as error:
                raise StorageError(f'Duplicated {index - 1} of {len(selected)} files. {error}') from error
            report(index, len(selected), 'items')

    def transfer(self, source, names, destination, move, report, replacements=None):
        to = self.directory(destination, write=True)
        parent = self.directory(source, write=move)
        if to.casefold() == parent.casefold():
            raise StorageError('Choose a different destination folder.')
        selected = self.selected(parent, names)
        replacements = {} if replacements is None else replacements
        if not isinstance(replacements, dict):
            raise StorageError('Invalid replacement approval.')
        existing = self.listing(to)
        targets = {entry.name: dnp_name(entry.name, entry.directory, binary=True) if self.in_dnp(to) else entry.name for entry in selected}
        if len({name.casefold() for name in targets.values()}) != len(selected):
            raise StorageError('Selected names resolve to the same destination filename.')
        changes = []
        for entry in selected:
            origin = parent + '/' + entry.name
            if to.casefold() == origin.casefold() or to.casefold().startswith(origin.casefold() + '/'):
                raise StorageError('A folder cannot go inside itself.')
            match = self.destination(existing, targets[entry.name], replacements.get(entry.name), entry.directory)
            if move:
                changes.append(origin)
            if match:
                changes.append(to + '/' + match.name)
        self.protect(changes)
        for index, entry in enumerate(selected, 1):
            origin = parent + '/' + entry.name
            approval = replacements.get(entry.name)
            try:
                name = targets[entry.name]
                if move and source['volume'] == destination['volume'] and approval is None and not (self.in_dnp(parent) or self.in_dnp(to)):
                    self.destination(self.listing(to), name)
                    self.ftp.rename(origin, to + '/' + name)
                elif move:
                    self.move_verified(parent, entry, to, name, approval)
                else:
                    self.copy(parent, entry, to, name, approval)
            except (FTPError, OSError, EOFError, StorageError) as error:
                raise StorageError(f'Transfer stopped after {index-1} of {len(selected)} completed selections. {error}') from error
            report(index, len(selected), 'items')

    def move_verified(self, parent, entry, destination, name, approval):
        source = parent + '/' + entry.name
        target = destination + '/' + name
        manifest = self.copy(parent, entry, destination, name, approval)
        removed = 0
        try:
            self.verify_tree(source, manifest)
            self.protect([source])
            for relative in reversed(manifest):
                action = self.ftp.rmd if manifest[relative] is None else self.ftp.delete
                action(source + relative)
                removed += 1
        except (FTPError, OSError, EOFError, StorageError) as error:
            raise StorageError(f'Verified destination kept at {target}. Source cleanup confirmed for '
                               f'{removed} of {len(manifest)} entries. Refresh before retrying. {error}') from error

    def copy(self, parent, entry, destination, name, approval):
        source = parent + '/' + entry.name
        plan = self.tree(parent, entry)
        if entry.directory and self.in_dnp(destination) and any(
                item.name != dnp_name(item.name, item.directory) for ancestor, item in plan if ancestor != parent):
            raise StorageError('Copy files individually when a folder contains names that must change on DNP storage.')
        self.check_space(destination, sum(item.size or 0 for _, item in plan))

        def write(temporary, created):
            manifest = {}
            for ancestor, item in plan:
                original = ancestor + '/' + item.name
                relative = original[len(source):]
                target = temporary + relative
                if item.directory:
                    if relative:
                        self.ftp.mkd(target)
                        created.append((target, True))
                    manifest[relative] = None
                    continue
                with TemporaryFile() as data:
                    checksum = sha256()
                    length = self.retrieve(original, item.size, data, checksum)
                    data.seek(0)
                    created.append((target, False))
                    self.ftp.storbinary('STOR ' + target, data)
                    manifest[relative] = (length, checksum.digest())
            self.verify_tree(temporary, manifest)
            return manifest

        return self.staged(destination, name, write, self.verify_tree, approval, entry.directory)

    def retrieve(self, path, expected, output, checksum=None):
        count = 0

        def write(chunk):
            nonlocal count
            count += len(chunk)
            if count <= expected:
                output.write(chunk)
                if checksum is not None:
                    checksum.update(chunk)

        self.ftp.retrbinary('RETR ' + path, write)
        if self.stored_size(path, count) != expected:
            raise StorageError('The source file changed or the download was incomplete.')
        return count

    def download(self, location, names, output, check=lambda: None):
        parent = self.directory(location)
        selected = self.selected(parent, names)
        if len(selected) == 1 and not selected[0].directory:
            entry = selected[0]
            self.retrieve(parent + '/' + entry.name, entry.size, output)
            return entry.name, 'application/octet-stream'
        name = selected[0].name + '.zip' if len(selected) == 1 else '64U Manager selection.zip'
        class ArchiveOutput:
            def __getattr__(self, name):
                return getattr(output, name)

            def write(self, data):
                check()
                return output.write(data)

        with ZipFile(ArchiveOutput(), 'w', compression=ZIP_STORED) as archive:
            for entry in selected:
                for ancestor, item in self.tree(parent, entry):
                    check()
                    source = ancestor + '/' + item.name
                    relative = PurePosixPath(source).relative_to(parent).as_posix()
                    if item.directory:
                        archive.writestr(relative + '/', b'')
                    else:
                        with archive.open(relative, 'w', force_zip64=item.size >= 2**31) as data:
                            self.retrieve(source, item.size, data)
        return name, 'application/zip'


def connect(host, port, *, download=None):
    ftp = download if download is not None else FTP(timeout=15, encoding='utf-8')
    try:
        if download is not None:
            download.check()
        ftp.connect(host, port)
        if download is not None:
            download.check()
        ftp.login()
        ftp.set_pasv(True)
        return ftp
    except BaseException:
        ftp.close()
        raise
