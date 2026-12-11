# SPDX-License-Identifier: CC0-1.0
"""Validate the reviewed file list shared by the Linux and Windows builders."""
from hashlib import sha256
import json
from pathlib import PurePosixPath


MANIFEST = 'release-files.json'
PAYLOAD_DIRECTORIES = ('Development', 'linux', 'windows', 'screenshots')
REPOSITORY_ONLY_FILES = {'screenshots/64U-Manager-v1.1.0.gif'}
REQUIRED_ASSETS = {
    'Development/favicon.ico',
    'Development/fonts/Bescii-Mono.woff2',
    'Development/fonts/BESCII-LICENCE.txt',
    'Development/licenses/cc65-COPYRIGHT.txt',
    'Development/virtual-drive-companion.prg',
    'windows/64u-manager.ico',
    'windows/licenses/MinGW-w64-COPYING.txt',
    'windows/licenses/MinGW-w64-DISCLAIMER.PD',
    'windows/licenses/NSIS-COPYRIGHT.txt',
    'windows/licenses/Zig-LICENSE.txt',
}
REQUIRED_FILES = REQUIRED_ASSETS | {
    'ATTRIBUTION.md', 'LICENSE', 'VERSION', 'windows/THIRD-PARTY-NOTICES.md',
    MANIFEST, 'release_payload.py',
}
ARTWORK_SUFFIXES = {'.png', '.svg', '.woff2'}
TEXT_SUFFIXES = {'.css', '.html', '.js', '.py', '.md', '.nsi', '.ps1', '.c',
                 '.sh', '.service', '.init', '.in'}


def approved_payload(root, *, include_linux=True):
    """Return regular, reviewed files. Unknown files fail before packaging."""
    if (root / MANIFEST).is_symlink():
        raise ValueError('The release manifest cannot be a symlink.')
    entries = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    if REPOSITORY_ONLY_FILES.intersection(entries):
        raise ValueError('Repository-only artwork cannot be included in installers.')
    if not REQUIRED_FILES.issubset(entries):
        raise ValueError('The release manifest is missing a required file or notice.')
    directories = PAYLOAD_DIRECTORIES if include_linux else tuple(
        folder for folder in PAYLOAD_DIRECTORIES if folder != 'linux')
    for folder in directories:
        directory = root / folder
        if directory.is_symlink():
            raise ValueError(f'Release payload contains symlink: {folder}')
        for path in directory.rglob('*'):
            rel = path.relative_to(root)
            if path.is_symlink():
                raise ValueError(f'Release payload contains symlink: {rel}')
            if path.is_dir() or '__pycache__' in rel.parts or path.suffix in {'.pyc', '.pyo'}:
                continue
            if rel.as_posix() in REPOSITORY_ONLY_FILES and path.is_file():
                continue
            if rel.as_posix() not in entries:
                raise ValueError(f'Unapproved release file: {rel}')
    verified = []
    for name, digest in entries.items():
        rel = PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or str(rel) != name:
            raise ValueError(f'Invalid release path: {name}')
        if not include_linux and rel.parts[0] == 'linux':
            continue
        path = root / rel
        if any(parent.is_symlink() for parent in (*path.parents, path) if parent.is_relative_to(root)):
            raise ValueError(f'Release payload contains symlink: {name}')
        if not path.is_file():
            raise ValueError(f'Release file missing or not a regular file: {name}')
        data = path.read_bytes()
        if digest is not None:
            if name not in REQUIRED_ASSETS and path.suffix not in ARTWORK_SUFFIXES:
                raise ValueError(f'Unsupported release asset type: {name}')
            if sha256(data).hexdigest() != digest:
                raise ValueError(f'Release asset differs from its approved SHA-256: {name}')
        else:
            if name in REQUIRED_ASSETS or (path.suffix not in TEXT_SUFFIXES
                                           and name not in {'LICENSE', 'VERSION', MANIFEST}):
                raise ValueError(f'Release asset requires an approved SHA-256: {name}')
            if data.startswith((b'%PDF-', b'{\\rtf', b'PK\x03\x04')):
                raise ValueError(f'Release source contains a document or archive payload: {name}')
            try:
                content = data.decode('utf-8')
            except UnicodeDecodeError:
                raise ValueError(f'Release source is not UTF-8 text: {name}') from None
            if any(ord(character) < 32 and character not in '\t\n\r' for character in content):
                raise ValueError(f'Release source contains binary control bytes: {name}')
        verified.append(path)
    return verified
