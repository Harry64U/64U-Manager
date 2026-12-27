# SPDX-License-Identifier: GPL-2.0-or-later
"""Build an experimental macOS source package without including local data or credentials."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from release_payload import approved_payload


def prepare(destination):
    files = approved_payload(ROOT)
    for name in ('macos/START-HERE.txt','macos/Diagnostic.command','macos/diagnostics.py',
                 'macos/Install.command','macos/install.py',
                 'macos/prepare_preview.py'):
        file=ROOT/name
        if file.is_symlink() or not file.is_file() or file.resolve() != file:
            raise ValueError(name)
        files.append(file)
    with ZipFile(destination,'x',ZIP_DEFLATED) as bundle:
        for file in files:
            name=file.relative_to(ROOT).as_posix()
            bundle.write(file,'64U-Manager-Mac-Preview/'+name)
            if name=='macos/START-HERE.txt':
                bundle.write(file,'64U-Manager-Mac-Preview/START-HERE.txt')
    with ZipFile(destination) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('Archive check failed')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
