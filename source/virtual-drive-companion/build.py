# SPDX-License-Identifier: CC0-1.0
"""Rebuild the desktop mapping companion from the qualified C64UE source tree."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from subprocess import check_output, run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DEFAULT_SOURCE = HERE.parents[2] / 'Virtual-Hard-Drive-Review' / 'Candidate' / 'Development'


def linker_config():
    target_root = Path(check_output(['cl65', '--print-target-path'], text=True).strip())
    config = (target_root.parent / 'cfg' / 'c64.cfg').read_text()
    # Screen-only code uses spare RAM above the mailbox. The original
    # service, stack, and mailbox keep their existing addresses and limits.
    config = config.replace('MAIN:     file = %O,', 'MAIN:     file = %O, fill = yes,', 1)
    config = config.replace('    BSS:      file = "",', '''    SCREEN_PAD: file = %O, start = $4000, size = $8000, fill = yes;
    SCREEN_RAM: file = %O, start = $C000, size = $1000;
    BSS:      file = "",''', 1)
    return config.replace('    BSS:      load = BSS,', '''    SERVICE_SCREEN: load = SCREEN_RAM, type = ro;
    SERVICE_SCREEN_DATA: load = SCREEN_RAM, type = ro;
    BSS:      load = BSS,''', 1)


def build(source, output):
    with TemporaryDirectory(prefix='64u-companion-build-') as directory:
        work = Path(directory)
        for name in ('graphical-native', 'mailbox-reu'):
            (work / name).mkdir()
        for name in ('Makefile', 'service.c'):
            copyfile(source / 'graphical-native' / name, work / 'graphical-native' / name)
        for name in ('uci.c', 'uci.h', 'fast.s'):
            copyfile(source / 'mailbox-reu' / name, work / 'mailbox-reu' / name)
        native = work / 'graphical-native'
        for name in ('screen.c', 'screen.h'):
            copyfile(HERE / name, native / name)
        objects = [str(Path('build/32768-262144') / name) for name in ('service.o', 'uci.o', 'fast.o')]
        (native / 'screen.cfg').write_text(linker_config())
        run(['patch', '--batch', '--input', str(HERE / 'screen.patch')], cwd=native, check=True)
        run(['make', *objects], cwd=native, check=True)
        run(['cl65', '-t', 'c64', '-Os', '-c', 'screen.c'], cwd=native, check=True)
        run(['cl65', '-t', 'c64', '-C', 'screen.cfg', '-Wl', '-D,__HIMEM__=16384,-D,__STACKSIZE__=600',
             '-o', 'companion.prg', *objects, 'screen.o'], cwd=native, check=True)
        copyfile(native / 'companion.prg', output)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--output', type=Path, default=HERE.parent / 'virtual-drive-companion.prg')
    options = parser.parse_args()
    build(options.source, options.output)
