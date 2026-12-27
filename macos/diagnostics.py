# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline installation preflight. Never import Manager, connect or read user logs."""
from datetime import datetime, timezone
from importlib.util import find_spec
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile


def architecture():
    machine = platform.machine()
    if machine == 'arm64':
        return 'Apple silicon (native)'
    if machine == 'x86_64':
        try:
            r = subprocess.run(['/usr/sbin/sysctl','-in','sysctl.proc_translated'],
                               text=True,capture_output=True,timeout=3,check=True)
            return {'1':'Apple silicon (translated Intel process)',
                    '0':'Intel (native)', '':'Intel (native)'}.get(r.stdout.strip(),'Intel process, host unknown')
        except (OSError,subprocess.SubprocessError):
            return 'Intel process, host unknown'
    return 'Unknown'


def report():
    if sys.platform != 'darwin':
        raise RuntimeError('This preflight requires macOS.')
    version=platform.mac_ver()[0]
    lines=['64U Manager 1.1.2 / Mac volunteer preview 01',
           'Offline preflight only. No hardware or connection test.',
           'UTC '+datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M'),
           'macOS '+(version if re.fullmatch(r'[0-9.]{1,20}',version) else 'unknown'),
           'Architecture '+architecture(),
           'Installer Python '+'.'.join(map(str,sys.version_info[:3]))]
    for module in ('tkinter','_tkinter','ssl','venv','wave'):
        lines.append(module+(' present' if find_spec(module) else ' missing'))
    for tool in ('osacompile','codesign'):
        lines.append(tool+(' present' if os.access('/usr/bin/'+tool,os.X_OK) else ' missing'))
    prefix='/opt/homebrew' if platform.machine()=='arm64' else '/usr/local'
    lines.append('FLAC executable '+('found' if any(os.access(p+'/bin/flac',os.X_OK)
                 for p in (prefix,'/opt/local')) else 'not found'))
    lines.extend(['','Test ID and result (pass, fail, blocked or untested) — ',
                  'Browser and version — ','C64U firmware if applicable — ',
                  'Steps and expected result — ','What happened instead — ',
                  'Recovery confirmed or still blocked — ',
                  'Remove private information before sharing.'])
    return '\n'.join(lines)+'\n'


def save(directory):
    content=report()
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',prefix='64UM-Report-',
                                     suffix='.txt',dir=directory,delete=False) as f:
        f.write(content)
        return Path(f.name)


if __name__=='__main__':
    try:
        path=save(Path(__file__).resolve().parent)
    except OSError:
        print('Could not write beside the diagnostic tool. Copy only the report below.')
        print(report())
    else:
        print('Review the report in the macos folder before sharing:',path.name)
