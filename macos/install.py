# SPDX-License-Identifier: GPL-2.0-or-later
"""Private Mac desktop build. Only install reviewed files, never user data."""
from pathlib import Path
import os
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from release_payload import approved_payload


def native_arch():
    if sys.platform != 'darwin' or platform.machine() not in ('arm64','x86_64'):
        raise RuntimeError('Run this installer on an Intel or Apple silicon Mac.')
    if platform.machine() == 'x86_64':
        probe = subprocess.run(['/usr/sbin/sysctl','-in','sysctl.proc_translated'],
                               capture_output=True, text=True, check=True)
        if probe.stdout.strip() == '1':
            raise RuntimeError('Open Terminal without Rosetta and run the installer again.')
    return platform.machine()


def copy_runtime(destination):
    files = approved_payload(ROOT)
    for src in files:
        rel = src.relative_to(ROOT)
        if rel.parts[0] != 'Development' and rel.as_posix() not in (
                'VERSION','LICENSE','ATTRIBUTION.md','WITHDRAWALS.md'):
            continue
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)


def launcher(runtime):
    # The launcher never passes browser-supplied input to a shell.
    command = shlex.join([str(runtime/'env/bin/python'),'-E','-s','-B',
                          str(runtime/'Development/launch.py')])
    if any(ch in command for ch in '\r\n'):
        raise ValueError('Choose a home directory without line breaks.')
    escaped = command.replace('\\','\\\\').replace('"','\\"')
    return f'''on run
    try
        do shell script "{escaped}"
    on error reason
        display alert "64U Manager could not start" message reason
    end try
end run
'''


def install():
    arch = native_arch()
    if os.geteuid() == 0:
        raise RuntimeError('Install as your normal desktop user.')
    import tkinter as tk
    from tkinter import filedialog, messagebox
    root = tk.Tk()
    root.withdraw()
    default = Path.home()/'Applications'
    default.mkdir(exist_ok=True)
    directory = filedialog.askdirectory(title='Choose a folder for 64U Manager',
                                        initialdir=str(default), mustexist=True)
    if not directory:
        return
    app = Path(directory)/'64U Manager.app'
    if app.exists() or app.is_symlink():
        raise RuntimeError('An application already exists here. Choose another folder or move the old launcher first.')
    base = Path.home()/'Library/Application Support/64U Manager/Builds'
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    runtime = Path(tempfile.mkdtemp(prefix=arch+'-',dir=base))
    try:
        copy_runtime(runtime)
        venv.EnvBuilder(with_pip=True).create(runtime/'env')
        python = str(runtime/'env/bin/python')
        if messagebox.askyesno('Remote Locations',
                'Install the existing SFTP and encrypted vault dependencies from PyPI? This requires internet access. Choose No for an offline installation without these options.'):
            subprocess.run([python,'-I','-m','pip','--isolated','install','--only-binary=:all:',
                            'paramiko>=3.5,<6','cryptography>=44'],check=True)
            subprocess.run([python,'-I','-c','import paramiko, cryptography.fernet'],check=True)
        subprocess.run([python,'-I','-c','import tkinter, ssl, wave'],check=True)
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            temp = Path(staging)/app.name
            script = Path(staging)/'Launcher.applescript'
            script.write_text(launcher(runtime), encoding='utf-8')
            subprocess.run(['/usr/bin/osacompile','-o',str(temp),str(script)],check=True)
            info = temp/'Contents/Info.plist'
            metadata = plistlib.loads(info.read_bytes())
            metadata.update(CFBundleIdentifier='org.64umanager.desktop',
                            CFBundleShortVersionString=(runtime/'VERSION').read_text().strip(),
                            NSLocalNetworkUsageDescription='Find and connect to your Commodore 64 Ultimate and receive its audio and video.')
            info.write_bytes(plistlib.dumps(metadata))
            # Local ad hoc signature only. Distribute source, never this generated launcher.
            subprocess.run(['/usr/bin/codesign','--force','--sign','-',str(temp)],check=True)
            subprocess.run(['/usr/bin/codesign','--verify','--strict',str(temp)],check=True)
            if app.exists() or app.is_symlink():
                raise FileExistsError(app)
            temp.rename(app)
    except BaseException:
        shutil.rmtree(runtime,ignore_errors=True)
        raise
    print('Installed',app,'using',runtime)
    messagebox.showinfo('64U Manager',f'Open {app} to start Manager in your browser.')


if __name__ == '__main__':
    try:
        install()
    except (OSError,RuntimeError,ValueError,subprocess.CalledProcessError) as exc:
        sys.exit(f'Installation stopped. {exc}')
