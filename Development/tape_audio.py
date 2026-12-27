# SPDX-License-Identifier: GPL-2.0-or-later
"""File-only C64 data pulse conversion. No playback or hardware access."""
import os
from pathlib import Path
import re
import subprocess
import sys
import platform
import wave
from struct import pack, iter_unpack
import tape_images

CLOCK = {'pal':985248,'ntsc':1022727}
RATES = (44100,48000,96000,192000)
MAX_AUDIO = 1024**3
MAX_TAP = 8*1024**2
def flac_binary():
    if os.name == 'nt':
        return Path(os.environ.get('ProgramFiles','C:/Program Files'))/'FLAC'/'flac.exe'
    if sys.platform == 'darwin':
        # Finder does not inherit a shell's Homebrew PATH.
        prefix = '/opt/homebrew' if platform.machine() == 'arm64' else '/usr/local'
        paths = [Path(p)/'bin/flac' for p in (prefix, '/opt/local')]
        return next((p for p in paths if p.is_file() and os.access(p,os.X_OK)),paths[0])
    return Path('/usr/bin/flac')


FLAC = flac_binary()


def cycles(raw):
    i=20
    while i<len(raw):
        value=raw[i]
        i+=1
        if value or raw[12]==0:
            yield (value or 256)*8
        else:
            yield int.from_bytes(raw[i:i+3],'little')
            i+=3


def timing(raw,mode):
    if mode=='auto':
        mode={0:'pal',1:'ntsc',2:'ntsc'}.get(raw[14])
    if mode not in CLOCK:
        raise ValueError('Choose PAL or NTSC. Timing could not be determined.')
    return mode


def inspect(raw,kind,mode):
    from disk_images import petscii_label
    roles = []
    if kind=='t64':
        files,note=tape_images.read(kind,raw)
        summary='T64 directory checked. Duration unavailable because T64 stores files without pulse timings.'
    elif kind=='tap':
        info=tape_images.validate_capture(raw)
        system=timing(raw,mode)
        seconds=sum(cycles(raw))/CLOCK[system]
        summary=f"TAP v{info['version']} · {system.upper()} · {info['pulses']:,} pulses · {seconds:.3f} seconds. Pulse structure checked."
        if raw[12]==0 and 0 in raw[20:]:
            summary+=' Long pauses are approximate.'
        try:
            files,note,roles,_=tape_images.analyze_tap(raw)
        except ValueError as error:
            files,note=[],str(error)
    else:
        raise ValueError('Choose TAP or T64.')
    return dict(summary=summary,size=len(raw),note=note,entries=[
        dict(name=petscii_label(name),role=roles[i] if roles else '',size=len(data)-2,address=f'${int.from_bytes(data[:2],"little"):04X}')
        for i,(name,data) in enumerate(files)])


def flac_pcm(source,pcm):
    """Decode to private, temporary signed PCM. Never invoke a shell."""
    if not FLAC.is_file():
        raise ValueError('FLAC support needs the Xiph FLAC tool. Choose an existing PCM WAV instead.')
    with source.open('rb') as stream:
        head=stream.read(42)
    if len(head)!=42 or head[:4]!=b'fLaC' or head[4]&127 or head[5:8]!=b'\0\0"':
        raise ValueError('Choose a native FLAC file with stream information.')
    spec=int.from_bytes(head[18:26],'big')
    frames=spec&((1<<36)-1)
    channels=((spec>>41)&7)+1
    depth=((spec>>36)&31)+1
    rate=spec>>44
    width=depth//8
    expected=frames*channels*width
    if not frames or rate not in RATES or channels>2 or depth not in (8,16,24,32) or expected>MAX_AUDIO:
        raise ValueError('Check the FLAC sample rate, channel count and decoded size (up to 1 GiB).')
    command=[str(FLAC),'--decode','--silent','--force-raw-format','--endian=little',
             '--sign=signed','--stdout',str(source)]
    with subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as job:
        from threading import Timer
        timer=Timer(300,job.kill)
        timer.start()
        try:
            with pcm.open('wb') as dest:
                total=0
                while block:=job.stdout.read(262144):
                    total+=len(block)
                    if total>expected:
                        raise ValueError('FLAC data exceeds its declared length.')
                    dest.write(block)
            if job.wait() or total!=expected:
                raise ValueError('FLAC decoding failed. Check that the recording is complete.')
        finally:
            timer.cancel()
            if job.poll() is None:
                job.kill()
    return rate,channels,width,frames


def mixed_signs(data,width,unsigned,inverted):
    # Mix signed PCM before edge detection. Keep half-sample precision and
    # avoid overflow by doing the sum in Python integers.
    if width==3:
        pairs=((int.from_bytes(left,'little',signed=True),int.from_bytes(right,'little',signed=True))
               for left,right in iter_unpack('<3s3s',data))
    else:
        pairs=iter_unpack({1:'<BB' if unsigned else '<bb',2:'<hh',4:'<ii'}[width],data)
    offset=256 if unsigned else 0
    return bytes(((left+right-offset)/2 < 0) ^ inverted for left,right in pairs)


def pulse_stream(read,rate,channels,width,frames,mode,polarity,channel,unsigned=False):
    if rate not in RATES or channels not in (1,2) or width not in (1,2,3,4):
        raise ValueError('Use mono or stereo integer PCM at 44.1, 48, 96 or 192 kHz.')
    if channels==1 and channel!='mono':
        raise ValueError('This recording has one channel. Choose Mono.')
    raw=bytearray(b'C64-TAPE-RAW'+bytes((1,0,int(mode=='ntsc'),0))+bytes(4))
    # Sign bit of the selected channel. Keep the previous sign across chunks.
    table=bytes(int((i>=128) ^ (polarity=='invert') ^ unsigned) for i in range(256))
    step=width*channels
    prev=b'\1'
    first=None
    position=last=0
    while data:=read(262144):
        if len(data)%step:
            raise ValueError('The final audio frame is incomplete.')
        if channels==2 and channel=='mono':
            signs=prev+mixed_signs(data,width,unsigned,polarity=='invert')
        else:
            index=1 if channel=='right' else 0
            signs=prev+data[width*(index+1)-1::step].translate(table)
        for match in re.finditer(b'\0\1',signs):
            edge=position+match.start()
            if first is None:
                first=edge
                continue
            # Round cumulative time so fractional cycles do not drift.
            total=((edge-first)*CLOCK[mode]+rate//2)//rate
            duration=total-last
            if not 0<duration<=0xffffff:
                raise ValueError('A gap is too long for a TAP pulse. Split or trim the recording first.')
            if duration<=2040 and duration%8==0:
                raw.append(duration//8)
            else:
                raw.extend(pack('<I',duration<<8))
            if len(raw)>MAX_TAP:
                raise ValueError('Recovered data exceeds 8 MiB. Try a shorter or cleaner recording.')
            last=total
        position+=len(signs)-1
        prev=signs[-1:]
    if position!=frames:
        raise ValueError('The recording ended early.')
    if len(raw)==20:
        raise ValueError('No complete pulses found. Check the recording. On stereo recordings, try Left or Right in case the channels cancel each other.')
    raw[16:20]=pack('<I',len(raw)-20)
    tape_images.validate_capture(raw)
    return bytes(raw)


def recover(source,kind,mode,polarity,channel):
    if mode not in CLOCK or polarity not in ('normal','invert') or channel not in ('mono','left','right'):
        raise ValueError('Check the timing, polarity and input channel.')
    if kind=='flac':
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix='manager-pcm-') as folder:
            pcm=Path(folder)/'samples.raw'
            rate,channels,width,frames=flac_pcm(source,pcm)
            with pcm.open('rb') as f:
                return pulse_stream(lambda n:f.read(n*width*channels),rate,channels,width,frames,mode,polarity,channel)
    if kind!='wav':
        raise ValueError('Choose a PCM WAV or FLAC cassette recording.')
    try:
        with wave.open(str(source),'rb') as f:
            return pulse_stream(f.readframes,f.getframerate(),f.getnchannels(),f.getsampwidth(),
                                f.getnframes(),mode,polarity,channel,f.getsampwidth()==1)
    except (EOFError,wave.Error) as exc:
        raise ValueError('Choose a complete, uncompressed integer PCM WAV recording.') from exc


def serve(handler,url):
    from tempfile import TemporaryDirectory
    from urllib.parse import parse_qs
    params=parse_qs(url.query)
    if set(params)!={'kind','mode','channel','polarity'}:
        raise ValueError('Choose a recording, timing, channel and polarity.')
    token=getattr(handler,'headers',{}).get('X-64U-Audio-File')
    if token:
        kind=params['kind'][0]
        path,_=handler.server.audio_files.resolve('open',token,kind)
        raw=recover(path,kind,params['mode'][0],params['polarity'][0],params['channel'][0])
        handler.bytes_response(raw,'application/octet-stream')
        return
    length=handler.length(MAX_AUDIO)
    with TemporaryDirectory(prefix='manager-tape-') as folder:
        source=Path(folder)/'input.bin'
        with source.open('wb') as stream:
            while length:
                chunk=handler.rfile.read(min(length,262144))
                if not chunk:
                    raise ValueError('The input file did not arrive completely.')
                stream.write(chunk)
                length-=len(chunk)
        raw=recover(source,params['kind'][0],params['mode'][0],
                    params['polarity'][0],params['channel'][0])
    handler.bytes_response(raw,'application/octet-stream')


def render_wav(raw, output, mode, rate, polarity):
    """Place falling edges on the nearest PCM frame to cumulative C64 time."""
    tape_images.validate_capture(raw)
    mode = timing(raw,mode)
    if rate not in (44100,48000,96000) or polarity not in ('normal','invert'):
        raise ValueError('Select a supported sample rate and polarity.')
    clock = CLOCK[mode]
    high,low = pack('<h',16384),pack('<h',-16384)
    if polarity == 'invert':
        high,low = low,high
    frames = elapsed = 0
    pcm = bytearray(high * (rate//100))
    with wave.open(output,'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE','not compressed'))
        for ticks in cycles(raw):
            elapsed += ticks
            end = (elapsed*rate+clock//2)//clock
            width = end-frames
            if width<2:
                raise ValueError('A pulse is too short for this sample rate. Try a higher rate.')
            if (end+rate//50)*2>MAX_AUDIO:
                raise ValueError('This recording would exceed the 1 GiB uncompressed audio limit.')
            pcm.extend(low*(width//2))
            pcm.extend(high*(width-width//2))
            frames=end
            if len(pcm)>=262144:
                wav.writeframesraw(pcm)
                pcm.clear()
        # The closing edge terminates the last interval without adding a pulse.
        pcm.extend(low*(rate//100))
        wav.writeframesraw(pcm)


def encode_flac(wav, target):
    # Seekable output lets Xiph FLAC finalize the sample count and MD5.
    if not FLAC.is_file():
        raise ValueError('Install Xiph FLAC to save FLAC recordings, or choose WAV.')
    wav.seek(0)
    try:
        subprocess.run([str(FLAC),'--silent','--verify','--output-name='+str(target),'-'],
                       stdin=wav, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       check=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('FLAC encoding or verification failed. Check free space or choose WAV.') from exc


def serve_wav(handler,url):
    from tempfile import TemporaryFile, TemporaryDirectory
    from shutil import copyfileobj
    from urllib.parse import parse_qs
    params=parse_qs(url.query)
    formats=params.pop('format',['wav'])
    if formats not in (['wav'],['flac']):
        raise ValueError('Choose WAV or FLAC.')
    if set(params)!={'mode','rate','polarity'}:
        raise ValueError('Choose timing, sample rate and polarity.')
    length=handler.length(MAX_TAP)
    raw=handler.rfile.read(length)
    if len(raw)!=length:
        raise ValueError('The tape image did not arrive completely.')
    def deliver(stream,size):
        token=getattr(handler,'headers',{}).get('X-64U-Audio-File')
        if token:
            handler.server.audio_files.save(token,formats[0],stream,
                                            replace=handler.headers.get('X-64U-Replace')=='yes')
            handler.json_response({'saved':True})
        else:
            handler.header('audio/'+formats[0],size)
            copyfileobj(stream,handler.wfile,262144)

    with TemporaryFile() as output:
        render_wav(raw,output,params['mode'][0],int(params['rate'][0]),params['polarity'][0])
        if formats==['flac']:
            with TemporaryDirectory() as directory:
                target=Path(directory)/'recording.flac'
                encode_flac(output,target)
                with target.open('rb') as encoded:
                    deliver(encoded,target.stat().st_size)
            return
        size=output.tell()
        output.seek(0)
        deliver(output,size)


def desktop_audio_dialog(folder, name, fmt):
    """Return a path chosen on the Manager desktop, never supplied by HTTP."""
    title = f'Save {fmt.upper()} File' if fmt else 'Open Audio File'
    try:
        if sys.platform != 'darwin' and os.name == 'posix' and Path('/usr/bin/zenity').is_file():
            env = os.environ.copy()
            # The Devuan login service can start before the desktop session.
            if not env.get('DISPLAY') and not env.get('WAYLAND_DISPLAY'):
                displays = list(Path('/tmp/.X11-unix').glob('X[0-9]*'))
                if len(displays) != 1:
                    raise ValueError('Open Manager from your desktop to select a local file.')
                env['DISPLAY'] = ':'+displays[0].name[1:]
            pattern = f'*.{fmt} *.{fmt.upper()}' if fmt else '*.wav *.WAV *.flac *.FLAC'
            command = ['/usr/bin/zenity','--file-selection','--title='+title,
                       '--filename='+str(folder)+os.sep+name,'--file-filter=Audio | '+pattern]
            if fmt:
                command.append('--save')
            result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
            if result.returncode == 1 and b'cannot open display' not in result.stderr.lower():
                return None
            result.check_returncode()
            return Path(os.fsdecode(result.stdout.removesuffix(b'\n')))
        # Keep Tk on a separate main thread in its own interpreter.
        picker = """import tkinter as tk, sys
from tkinter import filedialog
title,folder,name,fmt=sys.argv[1:]
root=tk.Tk()
root.withdraw()
if sys.platform=='darwin':
    root.lift()
    root.update()
opts=dict(title=title,initialdir=folder,filetypes=[('Audio','*.'+fmt if fmt else '*.wav *.flac')])
path=(filedialog.asksaveasfilename(**opts,initialfile=name,defaultextension='.'+fmt,confirmoverwrite=True)
      if fmt else filedialog.askopenfilename(**opts))
sys.stdout.buffer.write(path.encode('utf-8'))
"""
        if getattr(sys,'frozen',False):
            raise ValueError('This build needs a desktop file chooser. Use the desktop Python installation.')
        result = subprocess.run([sys.executable,'-I','-c',picker,title,str(folder),name,fmt],
                                capture_output=True,check=True,timeout=600)
        return Path(result.stdout.decode()) if result.stdout else None
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError('Could not open the local file chooser. Check your desktop session and try again.') from exc


def audio_stamp(path):
    import stat
    try:
        info=path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Choose a regular audio file, not a link or device.')
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns


class LocalAudioFiles:
    """One current input and one single-use output per local Manager instance."""
    def __init__(self):
        from threading import Lock
        self.lock=Lock()
        self.paths={}
        self.folders={}

    def pick(self, args):
        from secrets import token_urlsafe
        fmt=args.get('format','')
        name=args.get('name','')
        if (fmt not in ('','wav','flac') or not isinstance(name,str) or
                re.search(r'[\\/:*?"<>|\x00-\x1f]',name) or len(name)>255 or
                (fmt and not name.lower().endswith('.'+fmt)) or (not fmt and name)):
            raise ValueError('Choose a valid WAV or FLAC filename.')
        role='save' if fmt else 'open'
        if not self.lock.acquire(False):
            raise ValueError('Finish the open file dialog first.')
        try:
            folder=self.folders.get(role,Path.home())
            path=desktop_audio_dialog(folder,name,fmt)
            if path is None:
                return None
            if not path.is_absolute() or not path.name:
                raise ValueError('Choose a file on the local PC.')
            if fmt and path.suffix.lower()!='.'+fmt:
                path=path.with_suffix('.'+fmt) if path.suffix.lower() in ('.wav','.flac') else Path(str(path)+'.'+fmt)
                if path.exists():
                    raise ValueError('The corrected filename already exists. Select it explicitly to confirm replacement.')
            kind=path.suffix[1:].lower()
            stamp=audio_stamp(path)
            answer={'path':str(path),'name':path.name,'kind':kind}
            if not fmt:
                if kind not in ('wav','flac') or not stamp or not 0<stamp[2]<=MAX_AUDIO:
                    raise ValueError('Choose a WAV or FLAC recording up to 1 GiB.')
                if kind=='wav':
                    try:
                        with wave.open(str(path),'rb') as f:
                            channels=f.getnchannels()
                    except (wave.Error,EOFError) as exc:
                        raise ValueError('Choose an uncompressed PCM WAV recording.') from exc
                else:
                    with path.open('rb') as f:
                        header=f.read(42)
                    if len(header)!=42 or header[:4]!=b'fLaC' or header[4]&127 or header[5:8]!=b'\0\0"':
                        raise ValueError('Choose a complete FLAC recording.')
                    channels=1+((header[20]>>1)&7)
                if channels not in (1,2):
                    raise ValueError('Choose a mono or stereo recording.')
                answer['channels']=channels
            token=token_urlsafe(32)
            self.folders[role]=path.parent
            self.paths[role]=(token,path,stamp)
            return dict(answer,token=token,exists=stamp is not None)
        except OSError as exc:
            raise ValueError('Cannot access that file. Check the folder and permissions.') from exc
        finally:
            self.lock.release()

    def resolve(self,role,token,kind):
        with self.lock:
            grant=self.paths.get(role)
            if not grant or grant[0]!=token or grant[1].suffix.lower()!='.'+kind:
                raise ValueError('Choose the local file again before converting.')
            if role=='save':
                del self.paths[role]
        _,path,stamp=grant
        if audio_stamp(path)!=stamp:
            raise ValueError('The selected file changed. Choose it again.')
        return path,stamp

    def save(self,token,kind,stream,*,replace=False):
        from tempfile import NamedTemporaryFile
        from shutil import copyfileobj
        path,stamp=self.resolve('save',token,kind)
        if stamp and not replace:
            raise ValueError('Confirm replacement or choose a different filename.')
        temp=None
        try:
            with NamedTemporaryFile(dir=path.parent,delete=False) as f:
                temp=Path(f.name)
                copyfileobj(stream,f,262144)
                f.flush()
                os.fsync(f.fileno())
            if stamp is None:
                os.link(temp,path)
            elif audio_stamp(path)==stamp:
                os.replace(temp,path)
            else:
                raise ValueError('The selected file changed. Choose it again.')
        except OSError as exc:
            raise ValueError('Could not save the recording. Check free space or select another local folder.') from exc
        finally:
            if temp:
                temp.unlink(missing_ok=True)
