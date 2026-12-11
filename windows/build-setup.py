#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Build the Windows x64 Setup.exe with a Linux-hosted Zig and NSIS toolchain."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copy2
from struct import unpack_from
from subprocess import run
from sys import path as module_path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
module_path.insert(0, str(ROOT / 'Development'))
module_path.insert(0, str(ROOT))
from release_payload import approved_payload
from version import read_version


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--zig', type=Path, required=True)
    parser.add_argument('--makensis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    version = read_version()
    installer = output / f'64U-Manager-V{version}-Windows-x64-Setup.exe'
    checksum = output / (installer.name + '.sha256')
    if installer.exists() or checksum.exists():
        parser.error('Choose an output directory without an existing Setup.exe or checksum.')

    try:
        files = approved_payload(ROOT, include_linux=False)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with TemporaryDirectory() as temporary:
        payload = Path(temporary) / 'payload'
        for path in files:
            relative = path.relative_to(ROOT)
            target = payload / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            copy2(path, target)
        service = payload / '64UManagerService.exe'
        resource_script = payload / 'windows' / 'branding.rc'
        resource_script.write_text('1 ICON "64u-manager.ico"\n', encoding='ascii')
        resource = Path(temporary) / 'branding.res'
        run([str(options.zig.resolve()), 'rc', '/fo', str(resource), resource_script.name],
            cwd=resource_script.parent, check=True)
        resource_script.unlink()
        run([str(options.zig.resolve()), 'cc', '-target', 'x86_64-windows-gnu', '-Os', '-s',
             '-Wl,--subsystem,windows', str(ROOT / 'windows/service.c'), str(resource), '-ladvapi32',
             '-o', str(service)], check=True)
        data = service.read_bytes()
        header, = unpack_from('<I', data, 60)
        assert data[header:header + 4] == b'PE\0\0'
        assert unpack_from('<H', data, header + 4)[0] == 0x8664
        assert unpack_from('<H', data, header + 92)[0] == 2
        assert not any(path.suffix.lower() in {'.dll', '.pyd'} for path in payload.rglob('*'))
        draft = Path(temporary) / installer.name
        run([str(options.makensis.resolve()), '-V2', f'-DOUTPUT={draft}', f'-DPAYLOAD={payload}',
             f'-DAPP_VERSION={version}',
             str(ROOT / 'windows/setup.nsi')], check=True)
        copy2(draft, installer)
    checksum.write_text(f'{sha256(installer.read_bytes()).hexdigest()}  {installer.name}\n', encoding='ascii')
    print(installer)


if __name__ == '__main__':
    main()
