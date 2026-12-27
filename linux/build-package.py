#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Build the Linux installation archive and its SHA-256 checksum."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from sys import path as module_path
from tarfile import open as open_archive

ROOT = Path(__file__).resolve().parents[1]
module_path.insert(0, str(ROOT / 'Development'))
module_path.insert(0, str(ROOT))
from release_payload import approved_payload
from version import read_version


def archive_permissions(entry):
    # Do not propagate local ownership, executable bits or a private umask.
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = 'root'
    entry.mode = 0o755 if entry.name.endswith(('.sh', '.init')) else 0o644
    return entry


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    package = f'64U-Manager-V{read_version()}'
    archive = options.output / f'{package}-Linux.tar.gz'
    checksum = archive.with_name(archive.name + '.sha256')
    if checksum.exists() or archive.exists():
        parser.error('Choose an output directory without an existing archive or checksum.')
    try:
        files = approved_payload(ROOT)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with open_archive(archive, 'x:gz') as tar:
        for path in files:
            tar.add(path, arcname=f'{package}/{path.relative_to(ROOT).as_posix()}', recursive=False, filter=archive_permissions)
    checksum.write_text(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n', encoding='ascii')
    print(archive)


if __name__ == '__main__':
    main()
