#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Build the portable Windows x64 distribution ZIP."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copy2, copytree
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
NAME = '64U-Manager-V1.0.1-Windows-x64'


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--zig', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT)
    args = parser.parse_args()
    output = args.output.resolve()
    archive = output / (NAME + '.zip')
    checksum = output / (archive.name + '.sha256')
    if archive.exists() or checksum.exists():
        parser.error('Choose an output directory without an existing Windows ZIP or checksum.')
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        tree = Path(temporary) / NAME
        tree.mkdir()
        copytree(ROOT / 'Development', tree / 'Development',
                 ignore=lambda _, names: {name for name in names if name == '__pycache__' or name.endswith('.pyc')})
        for name in ('LICENSE', 'README.md', 'INSTALL.md', 'ATTRIBUTION.md', 'CHANGELOG.md',
                     'KNOWN-LIMITATIONS.md', 'USER-GUIDE.md', '64u-manager.desktop.in'):
            copy2(ROOT / name, tree / name)
        copytree(ROOT / 'screenshots', tree / 'screenshots')
        source = tree / 'windows'
        source.mkdir()
        for name in ('launcher.c', 'setup-runtime.ps1', 'build.py', 'BUILD.md', 'WINDOWS-PORTABLE.md', 'THIRD-PARTY-NOTICES.md'):
            copy2(ROOT / 'windows' / name, source / name)
        copytree(ROOT / 'windows' / 'licenses', source / 'licenses')
        for name, flags in (('64U Manager.exe', []), ('Stop 64U Manager.exe', ['-DSTOP_LAUNCHER'])):
            run([str(args.zig.resolve()), 'cc', '-target', 'x86_64-windows-gnu',
                 '-Os', '-s', '-Wl,--subsystem,windows', *flags, str(ROOT / 'windows/launcher.c'),
                 '-lkernel32', '-luser32', '-o', str(tree / name)], check=True)
        for executable in (tree / '64U Manager.exe', tree / 'Stop 64U Manager.exe'):
            image = executable.read_bytes()
            header, = unpack_from('<I', image, 0x3C)
            machine, = unpack_from('<H', image, header + 4)
            subsystem, = unpack_from('<H', image, header + 24 + 68)
            if image[header:header + 4] != b'PE\0\0' or (machine, subsystem) != (0x8664, 2):
                raise ValueError(f'Expected a console-free Windows x64 executable: {executable.name}')
        draft = Path(temporary) / archive.name
        with ZipFile(draft, 'w', compression=ZIP_DEFLATED, compresslevel=9, strict_timestamps=False) as package:
            for path in sorted(tree.rglob('*')):
                if path.is_file():
                    package.write(path, path.relative_to(tree.parent).as_posix())
        with ZipFile(draft) as package:
            assert package.testzip() is None
            assert set(package.namelist()) == {
                path.relative_to(tree.parent).as_posix() for path in tree.rglob('*') if path.is_file()
            }
            for name in package.namelist():
                relative = Path(name).relative_to(NAME)
                if 'runtime' in relative.parts or relative.suffix.lower() in ('.dll', '.pyd') or (
                    relative.suffix.lower() == '.exe' and relative.name not in ('64U Manager.exe', 'Stop 64U Manager.exe')
                ):
                    raise ValueError(f'Unexpected executable or runtime file: {relative}')
                assert package.read(name) == (tree.parent / name).read_bytes()
        copy2(draft, archive)
    checksum.write_text(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n', encoding='ascii')
    print(archive)
    print(checksum.read_text(encoding='ascii').strip())


if __name__ == '__main__':
    main()
