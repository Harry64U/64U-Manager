# SPDX-License-Identifier: GPL-2.0-or-later
"""Stage hash-locked wheels, then exercise the installed runtime without a device."""
from pathlib import Path
import hashlib
import io
import json
import os
import sys
import tempfile
import urllib.request
from urllib.parse import urlsplit
import zipfile

BASE = Path(__file__).resolve().parent


def fetch(entry):
    url = urlsplit(entry['url'])
    if url.scheme != 'https' or url.netloc != 'files.pythonhosted.org' or url.path.split('/')[-1] != entry['file']:
        raise ValueError('Untrusted package URL')
    with urllib.request.urlopen(entry['url'],timeout=30) as response:
        if response.geturl() != entry['url']:
            raise ValueError('Unexpected package redirect')
        return response.read(entry['size']+1)


def install(target, download=fetch):
    # Only called in a new, ACL-protected staging tree. Never modify a live runtime.
    target.mkdir()
    for entry in json.loads((BASE/'dependencies.json').read_text(encoding='utf-8')):
        data = download(entry)
        if len(data)!=entry['size'] or hashlib.sha256(data).hexdigest()!=entry['sha256']:
            raise ValueError('Package verification failed for '+entry['file'])
        with zipfile.ZipFile(io.BytesIO(data)) as wheel:
            for notice in entry['notices']:
                expected=BASE/'licenses/python'/entry['file'].split('-')[0]/Path(notice).name
                if wheel.read(notice)!=expected.read_bytes():
                    raise ValueError('Upstream notice mismatch')
            for f in wheel.infolist():
                if f.is_dir():
                    continue
                if ('\\' in f.filename or ':' in f.filename or
                    any(part in ('','.','..') or part.endswith('.data') for part in f.filename.split('/')) or
                    f.filename.endswith('.pth') or (f.external_attr>>16)&0o170000==0o120000):
                    raise ValueError('Unexpected wheel layout')
                dest = target/f.filename
                dest.parent.mkdir(parents=True,exist_ok=True)
                with dest.open('xb') as out:
                    out.write(wheel.read(f))


def verify():
    import ssl
    import importlib.metadata
    import paramiko
    import bcrypt
    import nacl.bindings
    import remote_files as rf
    from cryptography.fernet import Fernet
    for entry in json.loads((BASE/'dependencies.json').read_text(encoding='utf-8')):
        package,version=entry['file'].split('-')[:2]
        if importlib.metadata.version(package)!=version:
            raise RuntimeError('Incorrect dependency version for '+package)
    if ssl.create_default_context().verify_mode!=ssl.CERT_REQUIRED:
        raise RuntimeError('TLS trust checks unavailable')
    # Exercise the real vault serialization and password-based key derivation.
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'probe'
        phrase=os.urandom(24).hex()
        vault=rf.Locations(path)
        vault.unlock(phrase)
        secret=os.urandom(16).hex()
        profile=dict(protocol='ftp',host='example.invalid',name='Probe',port=21,
                     user='test',password=secret,folder='/')
        key=vault.profile('save',dict(profile=profile))['items'][0]['id']
        reopened=rf.Locations(path)
        reopened.unlock(phrase)
        if secret.encode() in path.read_bytes() or reopened.records[key]['password']!=secret:
            raise RuntimeError('Vault verification failed')
    print('Pinned dependencies, SSH imports and encrypted vault verified.')


if __name__=='__main__':
    if sys.argv[1:]==['--install']:
        install(BASE.parent/'runtime/vendor')
    elif sys.argv[1:]==['--verify']:
        verify()
    else:
        raise SystemExit('Expected --install or --verify')
