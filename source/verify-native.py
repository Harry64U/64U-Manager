# SPDX-License-Identifier: GPL-2.0-or-later
"""Check all native outputs without writing to Development or accessing hardware."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

root = Path(__file__).resolve().parents[1]
app = root / 'Development'
targets = {n: (n, []) for n in ('audio-sampler', 'display-palette', 'display-test',
           'joystick-sampler', 'keyboard-sampler', 'paddle-sampler', 'physical-iec',
           'sid-diagnostic', 'sid-listen')}
targets.update({'physical-sector': ('physical-iec', ['-DSECTOR']),
                'restore-nmi': ('restore-nmi/observer', []),
                'sid-bursts': ('sid-listen', ['-DBURSTS'])})
for kind in ('1351', 'joystick'):
    for port in (1, 2):
        flags = (['-DDIGITAL'] if kind == 'joystick' else []) + (['-DPORT1'] if port == 1 else [])
        targets[f'mouse-{kind}-{port}'] = ('mouse-sampler', flags)

with TemporaryDirectory() as scratch:
    out = Path(scratch)
    for name, (src, flags) in targets.items():
        run(['xa', *flags, '-o', out / (name + '.bin'), 'source/' + src + '.s'], cwd=root, check=True)
    run([sys.executable, '-B', 'source/build-display-patterns.py', out/'display-patterns.bin'], cwd=root, check=True)
    run([sys.executable, '-B', 'source/virtual-drive-companion/build.py', '--source',
         root/'source/companion-source', '--output', out/'virtual-drive-companion.prg'], cwd=root, check=True)
    expected = {p.name for p in app.rglob('*') if p.suffix in ('.prg', '.bin')}
    built = {p.name for p in out.iterdir()}
    if built != expected:
        raise SystemExit(f'Native inventory differs: {built ^ expected}')
    for name in sorted(built):
        if (app/name).read_bytes() != (out/name).read_bytes():
            raise SystemExit(f'Rebuild differs: {name}')
    print(f'{len(built)} native files match byte for byte.')
