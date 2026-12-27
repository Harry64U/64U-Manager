# SPDX-License-Identifier: GPL-2.0-or-later
"""Manager-only connections. No C64U discovery, preferences or menu calls."""
import base64
import ftplib
import hashlib
import hmac
import json
import os
import re
import socket
import ssl
import stat
import threading
import uuid
import sys
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryFile
from live_fs import Storage, StorageError, Entry, segment

PREFIX = 'remote:'
TIMEOUT = 15


def remote(location):
    return isinstance(location, dict) and str(location.get('volume')).startswith(PREFIX)


def validate(raw, old=None):
    if not isinstance(raw, dict):
        raise StorageError('Choose a connection.')
    fields = ('name', 'host', 'protocol', 'user', 'password', 'folder', 'fingerprint')
    item = {key: raw.get(key, '') for key in fields}
    if any(not isinstance(v, str) or len(v)>2048 or re.search(r'[\x00-\x1f\x7f]', v) for v in item.values()):
        raise StorageError('Check the connection fields for invalid characters.')
    for key in fields:
        if key != 'password':
            item[key] = item[key].strip()
    item['port'] = raw.get('port')
    if type(item['port']) is not int or not 1 <= item['port'] <= 65535:
        raise StorageError('Enter a port between 1 and 65535.')
    if not item['name'] or not re.fullmatch(r'[a-zA-Z0-9_.:\-]+', item['host']) or not item['user']:
        raise StorageError('Enter a name, a host without a URL or path, and a username.')
    if item['protocol'] not in ('ftp','ftps','sftp'):
        raise StorageError('Choose FTP, explicit FTPS or SFTP.')
    if item['protocol']=='sftp' and not re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}',item['fingerprint']):
        raise StorageError('Ask the server owner for the SSH host key fingerprint starting with SHA256:.')
    if not item['folder'].startswith('/'):
        raise StorageError('Use an absolute starting folder such as /games or /.')
    item['folder'] = '/' + '/'.join(segment(p) for p in item['folder'].split('/') if p)
    if old and not item['password'] and not raw.get('clearPassword'):
        if any(item[k]!=old[k] for k in ('protocol','host','port','user','fingerprint')):
            raise StorageError('Enter the password again for the changed server or username.')
        item['password'] = old['password']
    return item


# Optional desktop facilities only. No fallback to a file-based password store.
def desktop_secret(action, account, password=''):
    if sys.platform == 'darwin':
        raise StorageError('System password storage is unavailable on this Mac. Choose Ask when connecting or use an encrypted vault.')
    try:
        if os.name == 'nt':
            return windows_secret(action, account, password)
        # Use the desktop's Secret Service in an isolated process. A locked
        # collection must not leave a backend worker waiting indefinitely.
        import subprocess
        script = """
import sys, gi
gi.require_version('Secret', '1')
from gi.repository import Secret
action, account = sys.argv[1:]
schema = Secret.Schema.new('org.64umanager.Remote', Secret.SchemaFlags.NONE,
                           {'account': Secret.SchemaAttributeType.STRING})
attrs = {'account': account}
if action == 'save':
    ok = Secret.password_store_sync(schema, attrs, Secret.COLLECTION_DEFAULT,
        '64U Manager remote connection', sys.stdin.read(), None)
elif action == 'remove':
    ok = Secret.password_clear_sync(schema, attrs, None)
else:
    secret = Secret.password_lookup_sync(schema, attrs, None)
    ok = secret is not None
    if ok:
        sys.stdout.write(secret)
sys.exit(0 if ok else 1)
"""
        result = subprocess.run(['/usr/bin/python3','-I','-c',script,action,account],
                                input=password.encode(), stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=30, check=True)
        return result.stdout.decode()
    except Exception:
        raise StorageError('Cannot access the system password store. Unlock it or choose Ask when connecting. You can also use an encrypted vault.') from None


def windows_secret(action, account, password):
    import ctypes as c
    from ctypes import wintypes as w

    class Credential(c.Structure):
        _fields_ = [('Flags',w.DWORD),('Type',w.DWORD),('TargetName',w.LPWSTR),
                    ('Comment',w.LPWSTR),('LastWritten',w.FILETIME),('Size',w.DWORD),
                    ('Blob',c.c_void_p),('Persist',w.DWORD),('Count',w.DWORD),
                    ('Attributes',c.c_void_p),('Alias',w.LPWSTR),('User',w.LPWSTR)]

    api = c.WinDLL('advapi32', use_last_error=True)
    target = '64U Manager/' + account
    if action == 'save':
        data = c.create_string_buffer(password.encode('utf-16-le'))
        entry = Credential(Type=1,TargetName=target,Size=len(data)-1,
                           Blob=c.cast(data,c.c_void_p),Persist=2,User='64U Manager')
        if api.CredWriteW(c.byref(entry),0):
            return
    elif action == 'remove':
        if api.CredDeleteW(target,1,0) or c.get_last_error()==1168:
            return
    else:
        ptr = c.POINTER(Credential)()
        if api.CredReadW(target,1,0,c.byref(ptr)):
            try:
                return c.string_at(ptr.contents.Blob,ptr.contents.Size).decode('utf-16-le')
            finally:
                api.CredFree(ptr)
    raise OSError()


def anonymous(item):
    return item['protocol'] in ('ftp','ftps') and item['user'].lower() == 'anonymous'


def account_id(key, item):
    # Bind the secret to the actual login destination, including protocol and SSH pin.
    identity = [key] + [item[k] for k in ('protocol','host','port','user','fingerprint')]
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


class Locations:
    """Password-free catalog and optional separate encrypted vault. Never send saved secrets back to the UI."""
    def __init__(self, path):
        self.path = Path(path)
        self.catalog = self.path.with_suffix('.json')
        self.lock = threading.RLock()
        self.jobs = {}
        self.io = threading.Lock()
        self.forget()

    def forget(self):
        self.box = None
        self.records = {}
        self.unreadable = False
        try:
            if self.catalog.exists():
                for key,item in json.loads(self.catalog.read_bytes()).items():
                    if not re.fullmatch('remote:[0-9a-f]{32}',key):
                        raise ValueError()
                    self.records[key]=dict(validate({**item,'password':''}),system=item.get('system') is True)
        except (ValueError, TypeError, AttributeError, StorageError, OSError):
            self.records={}
            self.unreadable=True

    def unlock(self, phrase):
        from cryptography.fernet import Fernet, InvalidToken
        if not isinstance(phrase,str) or len(phrase)<12:
            raise StorageError('Use at least 12 characters for the connection passphrase.')
        with self.lock:
            data = self.path.read_bytes() if self.path.exists() else None
            salt = data[:16] if data is not None else os.urandom(16)
            key = hashlib.scrypt(phrase.encode(),salt=salt,n=2**16,r=8,p=1,dklen=32,maxmem=128*1024**2)
            box = Fernet(base64.urlsafe_b64encode(key))
            try:
                records = json.loads(box.decrypt(data[16:])) if data is not None else {}
            except InvalidToken:
                raise StorageError('Cannot unlock connections. Check your passphrase.') from None
            if data is None:
                self.write(salt,box,records)
            self.salt,self.box,self.records = salt,box,records

    def write(self,salt,box,records):
        self.replace(self.path,salt+box.encrypt(json.dumps(records).encode()))

    @staticmethod
    def replace(path,data):
        path.parent.mkdir(parents=True,exist_ok=True)
        with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
                tmp.close()
                os.replace(tmp.name,path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)

    def snapshot(self):
        return dict(locked=not self.box,exists=self.path.exists(),items=[
            dict(id=k,identity=account_id(k,v),ready=bool(v['password'] or anonymous(v) or self.box),
                 **{a:b for a,b in v.items() if a!='password'})
            for k,v in self.records.items()])

    def profile(self,op,args):
        with self.lock:
            if op not in ('profiles','test') and self.jobs:
                raise StorageError('Wait for the transfer to finish before changing saved connections.')
            if op=='unlock':
                self.unlock(args.get('phrase'))
            elif op=='lock':
                self.forget()
            elif op!='profiles':
                if self.unreadable and not self.box:
                    raise StorageError('The saved locations list cannot be read. Restore it from a backup before saving.')
                if 'vault' in args and args['vault'] != bool(self.box):
                    raise StorageError('The connection list changed. Reopen Remote Locations.')
                key = args.get('id')
                old = self.records.get(key)
                if key and not old:
                    raise StorageError('Refresh the list and select a saved location.')
                if op=='sign-in':
                    if not old or self.box or anonymous(old):
                        raise StorageError('Select a saved connection first.')
                    if args.get('identity') != account_id(key,old):
                        raise StorageError('The server details changed. Reopen Remote Locations before signing in.')
                    password = (desktop_secret('load',account_id(key,old)) if old.get('system')
                                else args.get('password'))
                    if not isinstance(password,str) or not password:
                        raise StorageError('Enter your password to connect.')
                    old['password'] = validate({**old,'password':password})['password']
                    return self.snapshot()
                updated = self.records.copy()
                remove_secret = old and old.get('system')
                if op=='remove-profile':
                    if not old:
                        raise StorageError('Select a saved location.')
                    del updated[key]
                else:
                    raw = args['profile']
                    record = validate(raw,old if self.box else None)
                    if anonymous(record):
                        record['password']=''
                    if op=='test':
                        if old and old.get('system') and raw.get('system') and not record['password'] and account_id(key,old)==account_id(key,record):
                            record['password']=desktop_secret('load',account_id(key,old))
                        return record
                    key = key or PREFIX+uuid.uuid4().hex
                    if not self.box:
                        record['system'] = raw.get('system') is True and not anonymous(record)
                        if record['system']:
                            account = account_id(key,record)
                            if remove_secret and account==account_id(key,old):
                                remove_secret=False
                            elif not record['password']:
                                raise StorageError('Enter your password to save it securely.')
                            if record['password']:
                                desktop_secret('save',account,record['password'])
                        record['password']=''
                    # A display-name edit keeps the active folder and any session
                    # password. Never carry credentials across a connection change.
                    same = bool(old and not raw.get('password') and not raw.get('clearPassword')
                                and dict(record,name=old['name'],password=old['password']) == old)
                    if same:
                        record['password'] = old['password']
                    updated[key] = record
                if self.box:
                    self.write(self.salt,self.box,updated)
                else:
                    if remove_secret:
                        desktop_secret('remove',account_id(key,old))
                    public = {k:{a:b for a,b in v.items() if a!='password'} for k,v in updated.items()}
                    self.replace(self.catalog,json.dumps(public).encode())
                self.records = updated
                if op=='save':
                    return dict(self.snapshot(),sameConnection=same)
            return self.snapshot()

    def connection(self,key):
        with self.lock:
            record=self.records.get(key)
            if not record or not (self.box or anonymous(record) or record['password']):
                raise StorageError('Open Remote Locations and choose Connect to sign in.')
            return record.copy()

    @contextmanager
    def job(self,token):
        if not isinstance(token,str) or not re.fullmatch('[a-f0-9-]{32,36}',token):
            raise StorageError('Start a new transfer.')
        job = Progress()
        with self.lock:
            if token in self.jobs or not self.io.acquire(False):
                raise StorageError('Wait for the current remote operation to finish.')
            self.jobs[token] = job
        try:
            yield job
        finally:
            with self.lock:
                del self.jobs[token]
                self.io.release()

    def status(self,token,cancel=False):
        with self.lock:
            job = self.jobs.get(token)
            if job and cancel:
                job.cancelled.set()
            return job.value if job else None


class Progress:
    def __init__(self):
        self.cancelled = threading.Event()
        self.value = None
        self.committing = False

    def check(self):
        if not self.committing and self.cancelled.is_set():
            raise StorageError('Transfer stopped. Refresh both folders before trying again.')

    def report(self,done,total,unit):
        self.check()
        self.value = [done,total,unit]


class Protocol:
    """Adapt binary transfers to Storage and count bytes on the network."""
    def __init__(self,client,job,ssh=False):
        self.client,self.job,self.ssh = client,job,ssh

    def __getattr__(self,key):
        return getattr(self.client,key)

    def rename(self,old,new):
        # Final rename, verification and rollback must finish as a single unit.
        self.job.check()
        self.job.committing=True
        return self.client.rename(old,new)

    def delete(self,path):
        return self.client.remove(path) if self.ssh else self.client.delete(path)

    def rmd(self,path):
        return self.client.rmdir(path) if self.ssh else self.client.rmd(path)

    def mkd(self,path):
        return self.client.mkdir(path) if self.ssh else self.client.mkd(path)

    def retrbinary(self,cmd,callback):
        self.job.check()
        def checked(chunk):
            self.job.check()
            callback(chunk)
        if self.ssh:
            with self.client.open(cmd[5:],'rb') as f:
                while block:=f.read(65536):
                    checked(block)
        else:
            self.client.retrbinary(cmd,checked,65536)

    def storbinary(self,cmd,source):
        size=source.seek(0,2)
        source.seek(0)
        done=0
        def tick(block):
            nonlocal done
            done+=len(block)
            self.job.report(done,size,'bytes sent')
        self.job.check()
        if self.ssh:
            with self.client.open(cmd[5:],'wx') as f:
                while block:=source.read(65536):
                    f.write(block)
                    tick(block)
        else:
            self.client.storbinary(cmd,source,65536,tick)


# Only Manager's remote browser uses these parsers. Native C64U listings keep
# their stricter validation and never fall back to a different protocol.
_UNIX_ROW = re.compile(
    r'([-d])[rwxSsTt-]{9}[+@.]?\s+\d+\s+\S+\s+(?:\S+\s+)?'
    r'(\d+)\s+([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4}|\d{1,2}:\d{2}) (.+)')
_DOS_ROW = re.compile(
    r'(\d{1,2})[-/](\d{1,2})[-/](\d{2}|\d{4})\s+(\d{1,2}):(\d{2})\s*'
    r'(AM|PM)?\s+(<DIR>|\d+)\s+(.+)', re.I)
_MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def list_fields(line):
    unix = _UNIX_ROW.fullmatch(line)
    if unix:
        kind, size, month, day, stamp, name = unix.groups()
        # LIST often omits the year. Never manufacture a modification time.
        modified = None
        if ':' not in stamp and month.lower() in _MONTHS:
            modified = f'{stamp}{_MONTHS.index(month.lower())+1:02}{int(day):02}000000'
        return name, kind=='d', size, modified
    dos = _DOS_ROW.fullmatch(line)
    if dos:
        month, day, year, hour, minute, period, size, name = dos.groups()
        if len(year)==2:
            year = ('19' if int(year)>=70 else '20') + year
        h = int(hour)
        if period:
            h = h%12 + (12 if period.upper()=='PM' else 0)
        return name, size.upper()=='<DIR>', size, f'{year}{int(month):02}{int(day):02}{h:02}{minute}00'
    raise ValueError()


def mlsd_fields(line):
    raw, sep, name = line.partition(' ')
    facts = {}
    for field in raw.rstrip(';').split(';'):
        key, equal, value = field.partition('=')
        key = key.lower()
        if not equal or key in facts:
            raise ValueError()
        facts[key] = value
    kind = facts.get('type','').lower()
    if kind in ('cdir','pdir'):
        return None
    # Includes OS.unix=symlink and OS.unix=slink. Do not follow links
    # outside the configured root or recurse into directory cycles.
    if not sep or kind not in ('dir','file'):
        raise ValueError()
    return name, kind=='dir', facts.get('size',''), facts.get('modify')


class RemoteStorage(Storage):
    device_root = False

    def __init__(self,protocol,root):
        super().__init__(protocol,discover_volumes=False)
        self.root=root.rstrip('/')
        self.use_mlsd=True
        self.require_complete=False

    def check_space(self,path,required):
        pass  # AVBL is a C64U extension.

    def directory(self,location,write=False):
        if not remote(location) or not isinstance(location.get('path'),list):
            raise StorageError('Choose a remote folder.')
        path=self.root
        for part in location['path']:
            segment(part)
            if not any(entry.name==part and entry.directory for entry in self.listing(path)):
                raise StorageError('The folder is missing or is a link. Open its original folder instead.')
            path+='/'+part
        self.require_complete=write
        return path

    def ftp_lines(self,path):
        data = bytearray()
        def receive(block):
            self.ftp.job.check()
            data.extend(block)
        # Decode individual rows so a damaged filename cannot discard the
        # entire listing. Never replace invalid bytes in operation paths.
        if self.use_mlsd:
            try:
                self.ftp.retrbinary('MLSD '+path,receive)
            except ftplib.error_perm as error:
                if data or str(error)[:3] not in ('500','501','502','504'):
                    raise
                self.use_mlsd=False
        if not self.use_mlsd:
            try:
                self.ftp.retrbinary('LIST '+path,receive)
            except ftplib.error_perm as error:
                if str(error)[:3] in ('500','501','502','504'):
                    raise StorageError('Connected, but this server does not support the folder listing commands Manager uses.') from None
                raise
        for line in data.split(b'\n'):
            line=line.removesuffix(b'\r')
            if not line or (not self.use_mlsd and re.fullmatch(rb'total\s+\d+',line)):
                continue
            yield line

    def listing(self,path):
        self.ftp.job.check()
        result={}
        skipped=False
        seen=set()
        root=path or '/'
        try:
            ssh=self.ftp.ssh
            rows=self.ftp.client.listdir_attr(root) if ssh else self.ftp_lines(root)
            for row in rows:
                self.ftp.job.check()
                try:
                    if ssh:
                        if not (stat.S_ISDIR(row.st_mode) or stat.S_ISREG(row.st_mode)):
                            raise ValueError()
                        name,directory,size=row.filename,stat.S_ISDIR(row.st_mode),row.st_size
                        date=datetime.fromtimestamp(row.st_mtime,timezone.utc).strftime('%Y%m%d%H%M%S') if row.st_mtime else None
                    else:
                        line=row.decode('utf-8')
                        fields=mlsd_fields(line) if self.use_mlsd else list_fields(line)
                        if fields is None:
                            continue
                        name,directory,size,date=fields
                    if name in ('.','..'):
                        continue
                    segment(name)
                    if name in seen:
                        result.pop(name,None)
                        raise ValueError()
                    seen.add(name)
                    if not directory and not re.fullmatch(r'[0-9]{1,20}',str(size)):
                        raise ValueError()
                    result[name]=Entry(name,directory,None if directory else int(size),date)
                except (StorageError, ValueError, TypeError, OverflowError):
                    skipped=True
        except ftplib.error_perm as error:
            if str(error).startswith('530'):
                raise
            raise StorageError('Connected, but the server refused the folder listing. Check the starting folder and your permission to browse it.') from None
        except (ftplib.Error, OSError, EOFError):
            raise StorageError('Connected, but the folder listing was interrupted. Refresh the folder and check the server connection.') from None
        if skipped and self.require_complete:
            raise StorageError('This folder contains links or entries Manager cannot check. Choose individual files or a different folder to avoid incomplete changes.')
        if skipped and not result:
            raise StorageError('Connected, but no entries could be read safely. This folder may contain only links or use an unsupported listing format.')
        return list(result.values())

    def tree(self,parent,entry):
        # A partial recursive delete or ZIP would lose or omit data.
        self.require_complete=True
        return super().tree(parent,entry)

    def retrieve(self,path,expected,output,checksum=None):
        done=0
        job=self.ftp.job
        class Sink:
            def write(self,block):
                nonlocal done
                done+=len(block)
                job.report(done,expected,'bytes received' if checksum is None else 'bytes verified')
                output.write(block)
        return super().retrieve(path,expected,Sink(),checksum)


@contextmanager
def session(record,job):
    with ExitStack() as stack:
        ssh=record['protocol']=='sftp'
        host,port=record['host'],record['port']
        if ssh:
            import paramiko
            sock=stack.enter_context(socket.create_connection((host,port),TIMEOUT))
            transport=paramiko.Transport(sock)
            stack.callback(transport.close)
            transport.banner_timeout=transport.auth_timeout=transport.channel_timeout=TIMEOUT
            transport.start_client(timeout=TIMEOUT)
            digest=hashlib.sha256(transport.get_remote_server_key().asbytes()).digest()
            if not hmac.compare_digest(record['fingerprint'],'SHA256:'+base64.b64encode(digest).decode().rstrip('=')):
                raise StorageError('Server identity changed. Verify its SSH fingerprint with the owner before reconnecting.')
            transport.auth_password(record['user'],record['password'],fallback=False)
            channel=transport.open_session(timeout=TIMEOUT)
            channel.settimeout(TIMEOUT)
            deadline=threading.Timer(TIMEOUT, transport.close)
            deadline.daemon=True
            deadline.start()
            try:
                channel.invoke_subsystem('sftp')
            finally:
                deadline.cancel()
            client=paramiko.SFTPClient(channel)
        else:
            tls=record['protocol']=='ftps'
            client=ftplib.FTP_TLS(context=ssl.create_default_context()) if tls else ftplib.FTP()
            stack.callback(client.close)
            client.connect(host,port,timeout=TIMEOUT)
            client.login(record['user'],record['password'])
            if tls:
                client.prot_p()
        yield RemoteStorage(Protocol(client,job,ssh),record['folder'])


def copy_files(source,dest,args,job):
    origin,target=args['location'],args['destination']
    if args.get('move') or origin==target:
        raise StorageError('Choose Copy and a different destination folder.')
    parent=source.directory(origin)
    entries=source.selected(parent,args['names'])
    if any(e.directory for e in entries):
        raise StorageError('Open the folder and select files to copy. Download to PC can save a folder as a ZIP.')
    for i,entry in enumerate(entries):
        job.check()
        with TemporaryFile() as data:
            size=source.retrieve(parent+'/'+entry.name,entry.size,data)
            data.seek(0)
            job.check()
            dest.upload(target,entry.name,data,size,(args.get('replacements') or {}).get(entry.name))
        job.committing=False
        job.value=[i+1,len(entries),'files']


def explanation(error):
    # Remote replies can echo sensitive input. Never return raw exception strings.
    if isinstance(error,ssl.SSLError):
        return 'The secure connection failed. Check the FTPS certificate, hostname and port.'
    if isinstance(error,ImportError):
        return 'The secure connection library is missing. Install the remote file dependencies for Manager.'
    if isinstance(error,TimeoutError):
        return 'The server took too long. Refresh to reconnect and check the folder before retrying.'
    if isinstance(error,ftplib.error_perm):
        if str(error).startswith('530'):
            return 'Sign-in failed. Edit the username and password, then test again.'
        if str(error).startswith(('500','502','504')):
            return 'The FTP server does not support this operation. Check which file actions it allows.'
        return 'The server refused the operation. Check the starting folder and your access permissions.'
    if type(error).__name__=='AuthenticationException':
        return 'SFTP sign-in failed. Check the username and password.'
    if isinstance(error,StorageError):
        return str(error).split(' Check /')[0] if error.__cause__ is None else 'The transfer could not be verified. Refresh both folders and check for temporary files before retrying.'
    return 'Cannot reach the remote location. Check the server address, protocol and port, then refresh to reconnect.'
