#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Build the Windows x64 Setup.exe with a Linux-hosted Zig and NSIS toolchain."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--zig', type=Path, required=True)
    parser.add_argument('--makensis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    installer = output / '64U-Manager-V1.0.4-Windows-x64-Setup.exe'
    checksum = output / (installer.name + '.sha256')
    if installer.exists() or checksum.exists():
        parser.error('Choose an output directory without an existing Setup.exe or checksum.')

    with TemporaryDirectory() as temporary:
        payload = Path(temporary) / 'payload'
        payload.mkdir()
        copytree(ROOT / 'Development', payload / 'Development',
                 ignore=ignore_patterns('__pycache__', '*.pyc'))
        for name in ('LICENSE', 'ATTRIBUTION.md', 'INSTALL.md', 'USER-GUIDE.md',
                     'KNOWN-LIMITATIONS.md', 'README.md', 'CHANGELOG.md', 'RELEASE-NOTES.md',
                     '64u-manager.desktop.in'):
            copy2(ROOT / name, payload / name)
        copytree(ROOT / 'screenshots', payload / 'screenshots')
        windows = payload / 'windows'
        windows.mkdir()
        for name in ('service.c', 'setup.nsi', 'build-setup.py', 'install-service.ps1',
                     'setup-runtime.ps1', 'THIRD-PARTY-NOTICES.md', 'BUILD-SERVICE.md'):
            copy2(ROOT / 'windows' / name, windows / name)
        copytree(ROOT / 'windows' / 'licenses', windows / 'licenses')
        service = payload / '64UManagerService.exe'
        run([str(options.zig.resolve()), 'cc', '-target', 'x86_64-windows-gnu', '-Os', '-s',
             '-Wl,--subsystem,windows', str(ROOT / 'windows/service.c'), '-ladvapi32',
             '-o', str(service)], check=True)
        data = service.read_bytes()
        header, = unpack_from('<I', data, 60)
        assert data[header:header + 4] == b'PE\0\0'
        assert unpack_from('<H', data, header + 4)[0] == 0x8664
        assert unpack_from('<H', data, header + 92)[0] == 2
        assert not any(path.suffix.lower() in {'.dll', '.pyd'} for path in payload.rglob('*'))
        draft = Path(temporary) / installer.name
        run([str(options.makensis.resolve()), '-V2', f'-DOUTPUT={draft}', f'-DPAYLOAD={payload}',
             str(ROOT / 'windows/setup.nsi')], check=True)
        copy2(draft, installer)
    checksum.write_text(f'{sha256(installer.read_bytes()).hexdigest()}  {installer.name}\n', encoding='ascii')
    print(installer)


if __name__ == '__main__':
    main()
