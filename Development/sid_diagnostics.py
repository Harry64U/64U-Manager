# SPDX-License-Identifier: GPL-2.0-or-later
"""SID diagnostics. All hardware destinations are derived from readback."""
from contextlib import contextmanager
from functools import partial
from http.client import HTTPException
import logging
from datetime import datetime, timezone
import sid_filter
import sid_response
from math import log10, sqrt
from pathlib import Path
import re
from statistics import median
from threading import Lock
from time import monotonic, sleep
from urllib.parse import parse_qs, quote, urlsplit

from basic_workshop import TransientReadError
from configurations import VOLUME_FIELDS
from paddle_test import BASE, SIZE, NativeTest, StorageError, validate_cia, check_owner, memory, ready, write_memory
from vic_audio import BATCH_HEADER, StereoMeter

input_log = logging.getLogger('sid.input')
input_log.setLevel(logging.INFO)

CODE = Path(__file__).with_name('sid-diagnostic.bin').read_bytes()
VOICES = ('triangle', 'sawtooth', 'pulse', 'noise', 'sweep', 'pwm', 'attack', 'decay', 'sustain', 'release')
FILTERS = ('low', 'band', 'high', 'resonance', 'filter-sweep')
EXTENDED_PLAN = tuple((test, voice) for test in VOICES for voice in (1, 2, 3)) + tuple(
    (test, 1) for test in FILTERS)
# Each listening pass plays all three voices, then returns to BASIC.
LISTEN = ('cbm-saw', 'cbm-triangle', 'cbm-pulse', 'cbm-noise')
EXTRA = ('octaves', 'volume')
OCTAVES = (55,110,220,440,880,1760,3520)
FULL_PLAN = (tuple((test,1) for test in LISTEN) + EXTENDED_PLAN +
             tuple((test,v) for test in EXTRA for v in (1,2,3)))
MIX = 'Audio Mixer'
# Four stereo batches per window (~32 ms), over six cycles at 220 Hz.
WINDOW = 1536
SETTLE = 1152  # discard the first ~24 ms after confirming a new stage
BUFFER = 32768
MAX_RETRIES = 2
POLL_INTERVAL = .055


READY_WAIT = 8.0
CARTRIDGE = 'C64 and Cartridge Settings'
# 90 ticks of 256 raster lines give about 1.46 s on the faster standard.
# Reserve time for the next poll, a read retry and the watchdog PUT.
HEARTBEAT = .25
READ_BUDGET = .65
IO_TIMEOUT = .30


class LeaseExpired(StorageError):
    """Native sampler muted itself after losing its heartbeat."""


class MailboxConnectTimeout(StorageError):
    """TCP did not connect. No mailbox request was sent."""


def sid_transport(device):
    """Limit SID reads independently of the timeout used by other tools."""
    def request(method, path, service, *, budget=1.2, **kwargs):
        if method != 'GET':
            if service in ('BASIC keyboard input', 'sampler stop', 'SID watchdog'):
                kwargs['timeout'] = IO_TIMEOUT
            return device(method, path, service, **kwargs)
        deadline = monotonic() + budget
        timeout = IO_TIMEOUT if budget <= READ_BUDGET else .55
        last_failure = None
        # A failed TCP handshake sends no HTTP request. A final fresh
        # connection is safe only within the original full poll budget.
        connect_only = budget == READ_BUDGET and path == f'/v1/machine:readmem?address={BASE:04x}&length={SIZE}'
        for attempt in range(1, 5):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise StorageError(f'{service} read deadline expired.') from last_failure
            try:
                reply = device(method, path, service, timeout=min(timeout, remaining), **kwargs)
                # Per-socket timeouts do not bound the sum of the connect,
                # header and body phases. Never renew from a stale receipt.
                if monotonic() >= deadline:
                    raise TimeoutError(f'{service} response arrived after the read deadline.')
                if path.startswith('/v1/machine:readmem?') and len(reply) != int(parse_qs(urlsplit(path).query)['length'][0]):
                    raise TransientReadError('Incomplete memory read.')
                return reply
            except (StorageError, HTTPException, OSError) as error:
                cause = error.__cause__ or error
                if not isinstance(cause, (TransientReadError, HTTPException, OSError)):
                    raise
                logging.warning('%s SID %s %s attempt=%d remaining_ms=%.1f %s: %s',
                                datetime.now(timezone.utc).isoformat(), service, path, attempt,
                                (deadline-monotonic())*1000, type(cause).__name__, cause)
                connect_only = connect_only and isinstance(error, MailboxConnectTimeout)
                if attempt == 3 and connect_only and deadline - monotonic() > .04:
                    last_failure = cause
                    continue
                if attempt >= 3 or deadline - monotonic() <= .04:
                    raise StorageError(f'{service} failed after {attempt} read attempt(s). '
                                       f'{type(cause).__name__}: {cause}') from cause
                last_failure = cause
                sleep(.025)
    return request


def check_cia(request):
    """Only qualify the all-columns KERNAL scan during SID BASIC checks."""
    start = monotonic()
    initial = memory(request, 0xdc00, 4)
    if initial != bytes.fromhex('00ffff00'):
        return validate_cia(initial)

    # Port A is configured for output. The keyboard scan briefly drives all
    # columns low. Never accept that snapshot itself as evidence of idle input.
    samples = [initial.hex()]
    result = 'interrupted'
    try:
        for delay in (.004, .021):
            sleep(delay)
            ports = memory(request, 0xdc00, 4)
            samples.append(ports.hex())
            validate_cia(ports)
            if ports != bytes.fromhex('7fffff00'):
                raise StorageError('Cannot confirm normal keyboard scanning. Release controls and check BASIC.')
            keys = memory(request, 0xc5, 7)
            # Last key, buffered character count, current key. Never log key codes.
            if (keys[0], keys[1], keys[6]) != (64, 0, 64):
                raise StorageError('Keyboard input detected. Release controls and check BASIC.')
        result = 'idle confirmed'
    finally:
        input_log.info('%s SID CIA scan ports=%s result=%s elapsedMs=%.1f',
                     datetime.now(timezone.utc).isoformat(), samples, result, (monotonic()-start)*1000)


def memory_state(request):
    program = ready(request)
    return program, memory(request, 0xdc02, 2), memory(request, 0x314, 6), memory(request, BASE, SIZE)


def cartridge_setting(request):
    # The configured cartridge does not identify a temporary running cartridge.
    return group(request, CARTRIDGE).get('Cartridge')


def verify_recovery(request, snapshots):
    failures = []
    for label, read, before in snapshots:
        try:
            if read(request) != before:
                failures.append(f'{label} changed')
            elif before is None:
                logging.warning('SID %s unavailable for verification', label)
            else:
                logging.info('SID %s verified', label)
        except (StorageError, OSError, HTTPException) as error:
            failures.append(f'{label} unverified: {error}')
    return failures


def group(request, name):
    # A category GET returns current values without the much larger option
    # lists. Always read afresh, including both sides of a restoration check.
    reply = request('GET', '/v1/configs/' + quote(name, safe=''), 'SID configuration', allow_missing=True)
    if reply is None:
        return {}
    items = reply.get(name) if isinstance(reply, dict) else None
    if not isinstance(items, dict) or reply.get('errors'):
        raise StorageError(f'Cannot verify {name} values.')
    result = {}
    for key, value in items.items():
        # Retain compatibility with providers returning detailed entries.
        if isinstance(value, dict):
            value = value.get('current')
        if type(value) not in (int, str, bool, float):
            raise StorageError(f'Incomplete {name} readback.')
        result[key] = value
    return result


def model_family(model):
    # Only documented filter curves identify a comparison family.
    return {'6581':'6581','6581 Alt':'6581','8580':'8580',
            '8580 Lo':'8580','8580 Hi':'8580'}.get(str(model))


def sources(request):
    mapping = group(request, 'SID Addressing')
    sockets = group(request, 'SID Sockets Configuration')
    virtual = group(request, 'UltiSID Configuration')
    mixer = group(request, MIX)
    result = []
    for physical in (False, True):
        for n in (1, 2):
            label = f'SID Socket {n}' if physical else f'UltiSID {n}'
            bus = f'Socket {n}' if physical else f'UltiSid {n}'
            model = sockets.get(f'SID Detected Socket {n}') if physical else virtual.get(label+' Filter Curve')
            raw = mapping.get(label+' Address')
            status = 'Ready'
            if physical and model is not None and str(model).strip().lower() in ('none','empty','not detected','absent'):
                status = 'Empty'
            elif (physical and sockets.get(label) == 'Disabled') or raw == 'Unmapped':
                status = 'Disabled'
            elif physical and (not model or model in ('Unknown','Disabled') or sockets.get(label) != 'Enabled'):
                status = 'Unavailable'
            elif not re.fullmatch(r'\$D[4-7][02468ACE]0', str(raw), re.I):
                status = 'Expansion I/O excluded' if re.fullmatch(r'\$D[EF]..', str(raw), re.I) else 'Unavailable'
            split = mapping.get('Ext DualSID Range Split' if physical else 'UltiSID Range Split')
            offsets = [0]
            if status == 'Ready' and split != 'Off':
                allowed = ('A5','A6','A7','A8','A9') if physical else (
                    '1/2 (A5)','1/2 (A6)','1/2 (A7)','1/2 (A8)',
                    '1/4 (A5,A6)','1/4 (A5,A8)','1/4 (A7,A8)')
                if split not in allowed:
                    status = 'Unknown split'
                else:
                    for bit in re.findall(r'A(\d)', split):
                        offsets += [v | (1 << int(bit)) for v in offsets]
            if physical and model not in ('ARM2SID','FPGASID','FPGASID Dukestah','SIDKick Pico','SIDKick (Teensy)'):
                offsets = offsets[:1]
            volume = mixer.get('Vol '+bus)
            pan = mixer.get('Pan '+bus.replace('UltiSid','UltiSID'))
            if status == 'Ready' and (not volume or not pan):
                status = 'Mixer unavailable'
            for i, offset in enumerate(offsets):
                address = raw
                if status == 'Ready':
                    address = f'${(int(raw[1:],16) & ~max(offsets)) | offset:04X}'
                result.append(dict(id=f'{int(physical)}-{n}-{i}', physical=physical,
                                   pair=[sockets.get(label+' Capacitors'), sockets.get(label+' 1K Ohm Resistor')] if physical else None,
                                   mapping=mapping, deviceSettings={k[len(label)+1:]:v for k,v in
                                       (sockets if physical else virtual).items() if k.startswith(label+' ')},
                                   name=('Physical ' if physical else 'Virtual ')+label+(
                                       f' · Split {i+1}' if len(offsets)>1 else ''),
                                   address=address, status=status, model=model, bus=bus,
                                   volume=volume, pan=pan, shared=len(offsets)>1))
    return result


@contextmanager
def isolate(request, source):
    before = group(request, MIX)
    key = 'Vol '+source['bus']
    expected = set(VOLUME_FIELDS)
    reported = {k for k in before if k.startswith('Vol ') and k != 'Vol Master'}
    if (reported != expected or not all(isinstance(before[k], str) for k in expected)
            or before.get('Vol Master') in (None, 'OFF')):
        raise StorageError('Inconclusive · Check master volume and mixer inputs.')
    target = {k: '-12 dB' if k == key else 'OFF' for k in expected}
    edits = {k:v for k,v in target.items() if before[k] != v}
    saved = {k:before[k] for k in edits}

    def verify():
        actual = group(request, MIX)
        if any(actual.get(k) != v for k,v in target.items()):
            raise StorageError('Inconclusive · Mixer isolation unverified.')

    try:
        if edits:
            request('POST','/v1/configs','SID isolation',json_body={MIX: edits})
        verify()
        yield verify
    finally:
        if saved:
            # Retry lost replies and partial updates. Never save these edits to flash.
            for delay in (0, .25, 1, 2):
                sleep(delay)
                try:
                    request('POST','/v1/configs','SID mixer recovery',json_body={MIX: saved})
                    actual = group(request, MIX)
                    if all(actual.get(k) == v for k,v in saved.items()):
                        break
                except (StorageError, OSError):
                    continue
            else:
                raise StorageError('Mixer recovery unconfirmed. Restore Audio Mixer values: '+
                                   ', '.join(f'{k} {v}' for k,v in saved.items()))


# Pitch words verified in both archived ROMs. The six-note pattern uses
# four pitches per voice, ascending and then retracing the middle two.
PHRASES = ((0x1125,0x159a,0x19b1,0x224b), (0x224b,0x2b34,0x3361,0x4495),
           (0x4495,0x5669,0x66c2,0x892b))


def listening_program(address, test):
    if not 0xd400 <= address <= 0xd7e0 or address % 32 or test not in LISTEN:
        raise StorageError('Unsafe listening test destination or invalid sound.')
    noise = test == 'cbm-noise'
    file = 'sid-bursts.bin' if noise else 'sid-listen.bin'
    code = bytearray(Path(__file__).with_name(file).read_bytes())
    # Relocate only the assembled absolute STA SID+offset,Y instructions,
    # before inserting any pitch data. No firmware or ROM code is loaded.
    for i in range(9 if noise else 39, len(code)-2):
        if code[i] == 0x99 and code[i+2] == 0xd4 and code[i+1] in (0,1,3,4,5,6):
            code[i+1:i+3] = (address + code[i+1]).to_bytes(2,'little')
    if noise:
        params = bytes([0x81,0,0xc4,116,0x1f,0x1f,0x1f,7,40,0xaf])
        words = [0x0900]*3
    else:
        control = {'cbm-saw':0x25,'cbm-triangle':0x11,'cbm-pulse':0x45}[test]
        params = bytes([control,8 if control == 0x45 else 0,0xca,13,0x14,0x18,0x1f,0,0,0])
        words = [phrase[k] for phrase in PHRASES for k in (0,1,2,3,2,1)]
    code[3:3+2*len(words)] = b''.join(w.to_bytes(2,'little') for w in words)
    return bytes(code), params


def program(address, voice, test, clock):
    if not 0xd400 <= address <= 0xd7e0 or address % 32 or voice not in (1,2,3):
        raise StorageError('Unsafe SID destination.')
    code = bytearray(CODE)
    code[3:5] = address.to_bytes(2, 'little')
    reg = (voice-1)*7
    ctrl = reg+4
    waveform = {'triangle':16,'pulse':64,'pwm':64,'noise':128}.get(test,32)
    def pitch(hz):
        word = round(hz*16777216/clock)
        return [reg, word & 255, reg+1, word >> 8]
    # First stage is a saw reference on this voice. Let it release before
    # starting the requested waveform. Each stage lasts about 420 ms.
    initial = bytearray(25)
    initial[reg:reg+7] = bytes([*pitch(440)[1::2],0,8,0,0x02,0xf0])
    initial[22:25] = bytes([12, 0, 8])
    sr = {'decay':0x30,'sustain':0x60}.get(test,0xf0)
    ad = {'attack':0xc2,'decay':0x0b}.get(test,0x02)
    stages = [[ctrl,33,24,8], [ctrl,32,reg+6,sr], [reg+5,ad,ctrl,waveform+1]]
    for i in range(4):
        if test == 'sweep':
            pair = pitch((220,330,660,880)[i])
        elif test == 'pwm':
            pair = [reg+3,(2,5,9,12)[i],reg+2,0]
        elif test == 'release' and i == 0:
            # Keep the reference's fast release through stages 1–2. Set
            # the slow rate immediately BEFORE clearing the test gate.
            pair = [reg+6,0xfb,ctrl,32]
        elif test in FILTERS:
            mode = {'low':16,'band':32,'high':64,'resonance':32,'filter-sweep':16}[test]
            cutoff = (12,48,112,224)[i] if test != 'resonance' else 24
            pair = [22,cutoff,24,mode+8] if test != 'resonance' else [23,1+i*80,24,mode+8]
            if test == 'resonance':
                initial[22] = cutoff
            elif i == 0:
                pair = [23,0x21,24,mode+8]
        else:
            pair = [24,8,24,8]
        stages.append(pair)
    # Leave the release tail undisturbed through stage 8 until native mute.
    stages.append([24,8,24,8] if test == 'release' else [reg+6,0xf0,ctrl,waveform])
    if test in EXTRA:
        # A sustained, unfiltered saw isolates frequency or volume as the only variable.
        initial[reg:reg+2] = bytes(pitch(55 if test=='octaves' else 440)[1::2])
        stages = [[ctrl,33,24,8 if test=='octaves' else 4]]
        if test == 'octaves':
            stages.extend(pitch(hz) for hz in OCTAVES[1:])
        else:
            stages.extend([24,v,24,v] for v in (4,8,8,15,15,15))
        stages.append([ctrl,32,reg+6,0xf0])
    code[5:30] = initial
    code[30:62] = bytes(v for stage in stages for v in stage)
    return bytes(code)


class Capture(StereoMeter):
    """Bounded raw PCM tap using the existing multicast receiver."""
    def __init__(self):
        self.lock = Lock()
        self.last = 0
        self.samples = []
        self.sequence = None
        self.gaps = 0

    def add(self, batch):
        count, seq, _ = BATCH_HEADER.unpack_from(batch)
        frames = list(self.pair.iter_unpack(memoryview(batch)[BATCH_HEADER.size:]))
        with self.lock:
            if self.sequence is not None and seq != self.sequence:
                self.samples.clear()
                self.gaps += 1
            self.sequence = (seq + count) & 65535
            self.samples.extend(frames)
            if len(self.samples) > BUFFER:
                del self.samples[:-BUFFER]
                self.gaps += 1
            self.last = monotonic()

    def take(self):
        with self.lock:
            data, self.samples = self.samples, []
        return data


def measure(frames):
    # Use the louder channel to accommodate hard pans without cancellation.
    def ac(samples):
        mean = sum(samples)/len(samples)
        centered = [(v-mean)/32768 for v in samples]
        return sqrt(sum(v*v for v in centered)/len(samples)), centered
    rms, signal = max(map(ac, zip(*frames)), key=lambda item:item[0])
    peak = max(map(abs,signal))
    crossings = []
    armed = False
    for i, v in enumerate(signal):
        if v < -peak*.25:
            armed = True
        elif armed and v > peak*.25:
            crossings.append(i)
            armed = False
    hz = None
    if rms > .0001 and len(crossings) >= 5:
        periods = [b-a for a,b in zip(crossings,crossings[1:])]
        period = median(periods)
        if sum(abs(v-period) for v in periods) < .09*period*len(periods):
            # Mixer samples at approximately 48 kHz in both video standards.
            hz = round(47960*len(periods)/sum(periods),1)
    start = next((i for i in crossings if i+480 <= len(signal)),0)
    return dict(rms=rms, hz=hz, db=round(20*log10(rms),1) if rms else None,
                trace=[round(v,6) for v in signal[start:start+480:2]], peak=peak)


def missing_windows(windows):
    return [f'{i} ({len(w)}/2)' for i,w in windows.items() if len(w)<2]


def verdict(test, windows, floor, trusted):
    unknown = 'Inconclusive'
    if not trusted:
        return unknown, 'Isolation or stream continuity unverified'
    missing = missing_windows(windows)
    if missing and test == 'octaves':
        return unknown, 'Insufficient frequency windows at stage ' + ', '.join(missing)
    if missing:
        return unknown, 'Insufficient 32 ms windows at stage ' + ', '.join(missing)
    def level(i):
        return median(w['rms'] for w in windows[i])
    def pitch(i):
        values = [w['hz'] for w in windows[i] if w['hz']]
        return median(values) if len(values)*2 >= len(windows[i]) else None
    if test in LISTEN:
        levels = [level(i) for i in (1,2,3)]
        detail = ', '.join(f'V{i} {20*log10(v):.1f} dBFS' if v else f'V{i} silent'
                           for i,v in enumerate(levels,1))
        noise = test == 'cbm-noise'
        normalized = [v/g for v,g in zip(levels, (15,15,15) if noise else (4,8,15))]
        if min(levels) < max(.00035,floor*5) or min(normalized) < max(normalized)*.12:
            return 'Suspect', 'Weak or missing voice. '+detail
        if noise:
            if any(pitch(i) for i in (1,2,3)):
                return 'Suspect', 'Periodic output during noise. '+detail
        elif not levels[0] < levels[1] < levels[2]:
            return 'Suspect', 'Check voice balance and volume progression. '+detail
        return 'Pass',detail
    if test in EXTRA:
        levels = [level(i) for i in range(1,8)]
        if min(levels) < max(.00035,floor*5,max(levels)*.06):
            return 'Suspect', 'Weak or missing output at stage '+str(levels.index(min(levels))+1)
        if level(8) > max(floor*4,max(levels)*.24):
            return 'Suspect', 'Signal persists after gate off'
        targets = OCTAVES if test == 'octaves' else (440,)*7
        for i, target in enumerate(targets,1):
            actual = pitch(i)
            if not actual or abs(actual-target) > target*.07:
                return 'Suspect', f'Expected {target} Hz at step {i}, measured {actual or "unstable"}'
        if test == 'volume':
            groups = [median(levels[:2]),median(levels[2:4]),median(levels[4:])]
            detail = '4 / 8 / 15: '+' / '.join(f'{20*log10(v):.1f}' for v in groups)+' dBFS'
            if not groups[0]*1.12 < groups[1] or not groups[1]*1.12 < groups[2]:
                return 'Suspect', 'No clear volume progression. '+detail
            return 'Pass',detail
        return 'Pass', 'Measured Hz: '+', '.join(str(round(pitch(i),1)) for i in range(1,8))
    ref = level(1)
    if ref < max(.00035, floor*5):
        return 'Suspect', 'Weak or silent reference. Check routing'
    if level(2) > max(floor*4,ref*.24):
        return 'Suspect', 'Reference continued after gate off'
    if not pitch(1) or abs(pitch(1)-440)>30:
        return 'Suspect', 'Reference pitch unstable or incorrect'
    levels = [level(i) for i in range(3,8)]
    if test not in FILTERS and test not in ('decay','attack','release'):
        if all(w['peak'] == 0 for i in range(3,8) for w in windows[i]):
            return 'Fail', 'Digital silence throughout test after audible reference'
    if max(levels) < max(3*floor, ref*.06):
        return 'Suspect', 'Weak or missing waveform'
    if level(8) > max(floor*4,ref*.24) and test != 'release':
        return 'Suspect', 'Signal persists after gate off'
    if test in FILTERS:
        if max(levels[1:])-min(levels[1:]) < .05*ref:
            return 'Suspect', 'Filter RMS span below 5% of reference amplitude'
        return 'Pass', 'Filter response changed'
    if test == 'noise':
        if any(pitch(i) for i in (4,5,6,7)):
            return 'Suspect', 'Periodic noise output'
    elif test == 'sweep':
        for i, target in enumerate((220,330,660,880),4):
            if not pitch(i) or abs(pitch(i)-target) > target*.07:
                return 'Suspect', 'Sweep pitch mismatch'
    elif test == 'release':
        # Stage 3 is gated sustain. Only 4–8 are after the falling edge.
        sustain = level(3)
        early, late = level(4), level(8)
        detail = f'Gate on {sustain:.5f}, early release {early:.5f}, late {late:.5f} RMS'
        if sustain < max(3*floor, ref*.06) or not pitch(3) or abs(pitch(3)-440) > 30:
            return 'Suspect', 'Missing or unstable sustain before release. ' + detail
        if early < max(3*floor, sustain*.06):
            return 'Suspect', 'No measurable release tail. ' + detail
        if max(level(7), late) > .85 * min(early, sustain):
            return 'Suspect', 'No clear fall after gate off. ' + detail
        return 'Pass', detail
    elif test in ('attack','decay','sustain'):
        if test == 'attack' and levels[-1] < levels[0]*1.25:
            return 'Suspect', 'No clear attack rise'
        if test == 'decay' and levels[-1] > levels[0]*.85:
            return 'Suspect', 'No clear envelope fall'
        if test == 'sustain' and not .12 < levels[-1]/ref < .85:
            return 'Suspect', 'Sustain level outside expected range'
    elif test == 'pwm':
        if max(levels)-min(levels) < .12*ref:
            return 'Suspect', 'Little pulse width response'
    elif not pitch(5) or abs(pitch(5)-440)>30:
        return 'Suspect', 'Pitch unstable or incorrect'
    if test in ('triangle','sawtooth','pulse'):
        # A saw has an abrupt reset, a triangle has two gradual slopes,
        # and a half-duty pulse spends most of the cycle on two plateaus.
        traces = [w['trace'] for w in windows[5]]
        edges = median(max(abs(b-a) for a,b in zip(t,t[1:]))/(max(t)-min(t)+1e-9) for t in traces)
        crest = median(w['peak']/max(w['rms'],1e-9) for w in windows[5])
        if ((test == 'triangle' and edges > .35) or
                (test == 'sawtooth' and edges < .12) or
                (test == 'pulse' and crest > 1.55)):
            return 'Suspect', 'Unexpected waveform shape. Compare by ear'
    return 'Pass', 'Measured response present'


class SidTest(NativeTest):
    check_inputs = staticmethod(check_cia)
    commit = 9
    initial_lease = 90

    def __init__(self, token, args):
        super().__init__(token)
        self.continue_id = args.get('continueId')
        self.expected_pair = args.get('pair')
        self.expected_model = args.get('model')
        self.selection = args.get('source')
        self.virtual = str(self.selection).startswith('0-')
        self.selection_address = args.get('address')
        test, voice = args.get('test'), args.get('voice')
        if test == 'characterize-subset' or 'loadingBatches' in args:
            raise StorageError('Select a supported characterization method.')
        elif test=='characterize-probe' and args.get('method') in sid_response.METHODS:
            if 'resume' in args:
                raise StorageError('Use Resume for a saved sweep.')
            test='characterize'
        elif test == 'characterize-resume':
            if not args.get('resume'):
                raise StorageError('Missing SID checkpoint.')
            test = 'characterize'
        elif 'resume' in args:
            raise StorageError('Use Resume for a saved sweep.')
        if (args.get('idleSid') is not True or type(voice) is not int or voice not in range(4)
                or test not in VOICES + EXTRA + FILTERS + ('full','characterize')
                or (test in FILTERS and voice != 1) or (test == 'full' and voice != 0)):
            raise StorageError('Invalid SID diagnostic or missing confirmation.')
        self.characterizing = test == 'characterize'
        if self.characterizing:
            # NativeTest already set cancel to $900b. Do not move that flag.
            # Browser renewals arrive every second, independently of PCM
            # batches. Allow scheduler jitter without extending the C64 lease.
            self.browser_timeout = 8
            self.deadline = monotonic() + self.browser_timeout
            self.lease = sid_filter.LEASE
        self.frequency = args.get('hz', 440)
        self.dense = args.get('dense') is True
        if self.characterizing and (voice != 1 or type(self.frequency) is not int
                                    or self.dense or self.frequency not in sid_filter.FREQUENCIES):
            raise StorageError('Invalid filter characterization settings.')
        self.method = args.get('method','standard')
        self.fixed = args.get('fixed',2047)
        self.advanced = self.method!='standard'
        if self.advanced and (not self.characterizing or self.method not in sid_response.METHODS
                or self.dense or not self.frequency or type(self.fixed) is not int or not 0<=self.fixed<=2047
                or not isinstance(self.expected_model,str) or (self.method!='control'
                and not model_family(self.expected_model))):
            raise StorageError('Choose a supported model, single frequency and cutoff code 0–2047.')
        self.resume = args.get('resume')
        self.identity = ''
        if 'resume' in args:
            if (not self.characterizing or args.get('rebootConfirmed') is not False
                    or not isinstance(self.resume,dict) or (not self.expected_pair and not self.virtual) or not self.expected_model
                    or self.resume.get('clock') not in (985248,1022727)
                    or not isinstance(self.resume.get('mapping'),dict)):
                raise StorageError('Resume requires the same SID and no reboot.')
            sid_filter.resume_plan(self.frequency,self.dense,self.resume.get('points'),planner=self.sweep_plan)
        self.test = test
        self.voice = voice
        self.full = test == 'full'
        self.plan = FULL_PLAN if self.full else [(test, n) for n in ([voice] if voice else (1,2,3))]

    def running(self):
        # Only interactive tests depend on the viewer. Managed jobs still
        # enforce native heartbeat, PCM, stage, transport and batch deadlines.
        if self.stop.is_set() or (not getattr(self,'managed',False) and not super().running()):
            return False
        # Browser and transport health never substitute for a measured batch.
        if hasattr(self,'operation_deadline') and monotonic() > self.operation_deadline:
            raise StorageError('Filter measurement stalled during '+self.operation_phase+'.')
        deadline = getattr(self, 'filter_deadline', None)
        if deadline is not None and monotonic() > deadline:
            raise StorageError('Filter measurement stalled. No completed batch before the deadline.')
        return True

    def sweep_plan(self,frequency,run,dense):
        if not self.advanced:
            return sid_filter.plan(frequency,run,dense)
        return sid_response.plan(self.method,model_family(self.expected_model),self.fixed,frequency,run)

    def wait_ready(self, request):
        deadline = monotonic() + READY_WAIT
        reason = 'BASIC initialization incomplete.'

        def probe(method, path, service, **kwargs):
            remaining = deadline - monotonic()
            if method != 'GET' or remaining <= 0 or not self.running():
                raise StorageError(reason)
            return request(method, path, service, budget=min(remaining, 1.2), **kwargs)

        while self.running() and monotonic() < deadline:
            try:
                snapshot = memory_state(probe)
                check_cia(probe)
                if monotonic() <= deadline and self.running():
                    return snapshot
            except StorageError as error:
                reason = str(error)
            if self.stop.wait(max(0, min(.35, deadline - monotonic()))):
                return None
        if not self.running():
            return None
        hint = ''
        if reason.startswith(('BASIC start', 'BASIC variable', 'BASIC V2', 'Screen base', 'IRQ vector', 'READY. missing')):
            hint = (' If this follows SID playback, save your work and choose Reboot C64 → Reboot Only. '
                    'Wait for READY, then Detect SIDs again.')
        raise StorageError(f'SID startup timed out after {READY_WAIT:g}s. {reason}{hint}')

    def run_session(self, device, open_monitor, publish, reboot=None):
        request = sid_transport(device)
        record = None
        # One confirmed command under the session lock, outside all retry loops.
        if (self.resume or self.advanced) and reboot is not None:
            raise StorageError('Resume and advanced probes cannot reboot the machine.')
        if reboot is not None:
            publish({'phase': 'boot', 'status': 'Rebooting C64…'})
            if not self.running():
                return
            if hasattr(self,'recovery_target'):
                import sid_recovery
                record = sid_recovery.begin(self, request, None, before_boot=True)
            reboot()
            publish({'phase': 'boot', 'status': 'Waiting for BASIC after reboot…', 'rebooted': True})
            # Allow the old READY screen to clear before observing startup.
            if self.stop.wait(1):
                return
        publish({'phase': 'ready', 'status': 'Waiting for BASIC READY…'})
        saved = self.wait_ready(request)
        if saved is None:
            return
        if self.characterizing:
            publish({'phase': 'routing', 'status': 'Checking machine and mixer settings…'})
            import configuration_backups as backups
            device_info = backups.machine(request)
            self.firmware = device_info.get('firmware')
            mix = group(request,MIX)
            self.master = mix.get('Vol Master')
            if device_info['machine']:
                self.identity = backups.digest([device_info,mix.get('Vol Master'),
                    {k:v for k,v in mix.items() if k.startswith('Pan ')},
                    group(request,'UltiSID Configuration') if self.virtual else None])
            if self.resume and self.resume.get('identity') != self.identity:
                if self.resume.get('identity') or self.resume.get('legacyConfirmed') is not True:
                    raise StorageError('Different machine, firmware or mixer. No sweep started.')
        snapshots = [('BASIC, CIA directions, vectors and scratch RAM', memory_state, saved),
                     ('Audio Mixer', partial(group, name=MIX), group(request, MIX)),
                     ('cartridge setting', cartridge_setting, cartridge_setting(request))]
        if not self.running():
            return
        publish({'phase': 'routing', 'status': 'Checking audio and SID routing…'})
        if hasattr(self,'recovery_target'):
            import sid_recovery
            record = (sid_recovery.after_boot(self, request, saved, record) if record
                      else sid_recovery.begin(self, request, saved))
            request = sid_recovery.tracked(self, request, record)
        failure = None
        self.recovered = False
        self.recovery_required = True
        try:
            with open_monitor() as meter:
                self.run_meter(request, meter, publish)
        except (StorageError, OSError, HTTPException) as error:
            failure = error
            raise
        finally:
            self.operation_deadline = float('inf')
            issues = verify_recovery(request, snapshots)
            if failure and any(text in str(failure).lower() for text in (
                    'recovery not confirmed', 'recovery unconfirmed')):
                issues.append('Sampler or mixer recovery not verified')
            if record and not issues:
                if sid_recovery.capture(request) != record['baseline']:
                    issues.append('SID configuration did not match the recovery snapshot')
                else:
                    sid_recovery.finish(self.recovery_target[0],record,'Verified saved readable state')
            self.recovered = not issues and all(before is not None for _,_,before in snapshots)
            if self.characterizing and not self.recovered and not issues and getattr(self,'target_host',None):
                issues.append('Missing original settings for verification')
            if issues:
                detail = f'{failure} ' if failure else ''
                raise StorageError(detail + 'SID recovery: ' + '; '.join(issues)) from failure

    def run_meter(self, request, meter, publish):
        self.capture = meter
        source = next((s for s in sources(request) if s['id'] == self.selection), None)
        if not source or source['status'] != 'Ready' or source['address'] != self.selection_address:
            raise StorageError('SID configuration changed. Detect SIDs again.')
        if ((self.expected_pair is not None and source.get('pair') != self.expected_pair)
                or (self.expected_model is not None and source['model'] != self.expected_model)):
            raise StorageError('Socket settings changed since confirmation. Detect SIDs again.')
        ready(request)
        clock = 985248 if memory(request,0x2a6,1)[0] else 1022727
        if self.characterizing:
            if not isinstance(source.get('mapping'),dict):
                raise StorageError('SID address mapping unavailable.')
            calibration = dict(machine=self.identity,clock=clock,mapping=source['mapping'])
            if getattr(self,'calibration',None) and self.calibration!=calibration:
                raise StorageError('Machine, mixer, clock or SID mapping changed. No measurement started.')
            self.calibration = calibration
        if self.resume and (self.resume['clock'] != clock or self.resume['mapping'] != source['mapping']):
            raise StorageError('Clock or SID mapping changed. Keep the original export and check settings.')
        deadline = monotonic()+4
        while not meter.last and monotonic()<deadline and self.running():
            self.stop.wait(.05)
        if not self.running():
            return
        if not meter.last:
            raise StorageError('Inconclusive · No mixer stream.')
        if source['physical'] == self.virtual or (self.method=='control' and source['physical']):
            raise StorageError('SID type changed. Detect SIDs again.')
        if self.virtual and self.characterizing:
            if not source['model']:
                raise StorageError('Cannot confirm the configured UltiSID curve.')
            for other in sources(request):
                if other['physical'] and other['status'] not in ('Disabled','Empty') and (
                        other['status']!='Ready' or other['address']==source['address'] or
                        source['mapping'].get('Auto Address Mirroring')!='Disabled'):
                    raise StorageError('Use an independent virtual SID address. Check address mirroring and physical sockets.')
        if self.method=='control' and (source['mapping'].get('Auto Address Mirroring')!='Disabled'
                or any(s['physical'] and s['status'] not in ('Disabled','Empty') and
                       (s['status']!='Ready' or s['address']==source['address']) for s in sources(request))):
            raise StorageError('Choose an already independent virtual address with mirroring disabled for the control.')
        if source['physical'] or self.characterizing:
            publish(dict(activeMapping=source['mapping']))
        with isolate(request,source) as verify:
            if self.characterizing:
                return self.characterize(request, publish, verify, clock, source)
            for index, (self.test, self.voice) in enumerate(self.plan, 1):
                if not self.running():
                    return
                if self.full:
                    publish(dict(begin=True, index=index, total=len(self.plan), test=self.test,
                                 voice=self.voice, model=source['model']))
                retries = []
                while self.running():
                    if retries or (self.full and index > 1):
                        current = next((s for s in sources(request) if s['id'] == self.selection), None)
                        if not current or any(current.get(k) != source.get(k) for k in
                                              ('status','address','model','bus','shared','pan','pair','mapping','deviceSettings')):
                            raise StorageError('SID configuration changed. Detect SIDs again.')
                    verify()
                    outcome = self.attempt(request, meter, publish, verify, clock, source)
                    if outcome is None or not self.running():
                        return
                    measurement, insufficient = outcome
                    if (measurement['result'] != 'Inconclusive' or not insufficient
                            or len(retries) >= MAX_RETRIES):
                        publish(dict(voice=self.voice, retries=retries, **measurement))
                        break
                    retries.append(measurement['reason'])
                    publish(dict(voice=self.voice, retry=len(retries), limit=MAX_RETRIES,
                                 reason=measurement['reason']))

    def characterize(self, request, publish, verify, clock, source):
        evidence = list(getattr(self,'saved_rows',[]))
        class Stopped(Exception):
            pass

        def batch(hz, mode, points, phase, retry='', **config):
            if not self.running():
                raise Stopped
            current = next((s for s in sources(request) if s['id'] == self.selection), None)
            if not current or any(current.get(k) != source.get(k) for k in
                                  ('status','address','model','bus','shared','pan','pair','mapping','deviceSettings')):
                raise StorageError('SID configuration changed. Detect SIDs again.')
            verify()
            label = f'{phase} · {str(hz)+" Hz" if hz else "Noise"} · {mode} · FC {points[0][0]}–{points[-1][0]}'
            publish(dict(phase="batch", filterBatch=dict(mode=mode,hz=hz,cutoff=points[0][0]),
                         status=('Retry after confirmed sampler recovery · ' if retry else '')+label))
            self.code = sid_filter.image(CODE, int(source['address'][1:],16), clock, hz, mode, points, **config)
            self.first_frames = {i:[] for i in range(1,9)}
            self.pcm = {i:[] for i in range(1,9)}
            self.early = {i:[] for i in range(1,9)}
            self.windows = {i:[] for i in range(1,9)}
            import json
            self.telemetry = dict(deviceType='Virtual' if self.virtual else 'Physical',
                                  deviceName=source['name'], firmware=getattr(self,'firmware',None),
                                  filterSettings=json.dumps(source.get('deviceSettings',{}),sort_keys=True),
                                  audioBus=source['bus'], pan=source['pan'], originalVolume=source['volume'],
                                  master=getattr(self,'master',None), testVolume='-12 dB',
                                  clockHz=clock, identity=self.identity, recovery=retry, maxWriteMs=0,
                                  maxRenewIntervalMs=0, minLease=90, sinceRenewMs=0,
                                  lastWriteMs=0, missingAcks=0, ackError='', renewalRecovery='')
            self.longest_poll = 0
            try:
                NativeTest.run(self, request, lambda event: None)
            except (StorageError, OSError, HTTPException) as error:
                detail = (f'{label} · {error} · Stage {self.telemetry.get("stage","?")} · '
                          f'State {self.telemetry.get("state","?")} · Lease {self.telemetry.get("lease","?")} · Last renewal '
                          f'{self.telemetry["sinceRenewMs"]} ms ago · Longest read '
                          f'{self.longest_poll*1000:.0f} ms · Last write {self.telemetry["lastWriteMs"]} ms · Longest write {self.telemetry["maxWriteMs"]} ms')
                # NativeTest wraps failed scratch recovery in a different exception.
                # Never replay an ambiguous launch or retry after failed recovery.
                if isinstance(error, LeaseExpired) and not retry and self.running():
                    logging.warning('%s', detail)
                    return batch(hz, mode, points, phase, detail, **config)
                raise StorageError(detail) from error
            if not self.running():
                raise Stopped
            verify()
            self.telemetry['maxReadMs'] = round(self.longest_poll*1000)
            rows = list(sid_filter.readings(self.windows, points, hz, mode, phase,
                                             self.capture_gaps, self.telemetry,
                                             voice=config.get('voice',1),modes=config.get('modes')))
            if self.advanced:
                sid_response.enrich(rows,self.pcm,self.early,self.windows,hz,clock,config)
                if self.method in ('switching','loading','loading-focus'):
                    sid_response.switch_metrics(rows,self.first_frames,self.pcm,self.code,config['switch'])
                if self.method in ('loading','loading-focus'):
                    sid_response.loading_metrics(rows,self.first_frames,self.pcm,self.windows,self.code,config['volume'])
                evidence.extend(rows)
            for row in rows:
                row['validMeasurement'] = row['confidence']=='Resolved'
            publish(dict(phase="review", filterRows=rows))
            if rows and all(r['confidence']=='Weak bypass' for r in rows):
                raise StorageError('Inconclusive · No reliable SID signal. Check the selected SID and mixer routing.')
            return rows

        try:
            if self.resume:
                sid_filter.resume_plan(self.frequency,self.dense,self.resume['points'],batch,planner=self.sweep_plan)
            else:
                replay_batches(self.sweep_plan,self.frequency,self.dense,
                               getattr(self,'saved_rows',[]),batch)
            if self.advanced:
                result = sid_response.assessment(evidence,model_family(self.expected_model),self.method,
                                                 complete=not self.resume)
                if self.virtual and self.method!='control':
                    result.update(family='Virtual '+str(self.expected_model), classification='Inconclusive',
                                  reason='Emulated response. Use matched traces for comparison, not a physical chip rating.')
                publish(dict(filterAssessment=result))
        except Stopped:
            return

    def attempt(self, request, meter, publish, verify, clock, source):
        # A retry never combines windows or baseline samples from different runs.
        if self.stop.wait(.08):
            return
        meter.take()
        gaps = meter.gaps
        if self.stop.wait(.22):
            return
        frames = meter.take()
        if len(frames) < 2048:
            reason = f'Baseline has {len(frames)}/2048 required stereo frames.'
            if monotonic()-meter.last > .65:
                raise StorageError('Inconclusive · Audio stream lost. ' + reason)
            verify()
            return dict(result='Inconclusive', reason=reason, sample=None), True
        self.floor_gaps = meter.gaps - gaps
        floor = measure(frames)['rms']
        if not self.running():
            return
        address = int(source['address'][1:],16)
        self.initial_wave = b''
        if self.test in LISTEN:
            self.code,self.initial_wave = listening_program(address,self.test)
        else:
            self.code = program(address,self.voice,self.test,clock)
        self.windows = {i:[] for i in range(1,4 if self.test in LISTEN else 9)}
        super().run(request, publish)
        if not self.running():
            return
        verify()
        trusted = not self.capture_gaps and not self.floor_gaps and floor < .003
        if not trusted:
            result = 'Inconclusive'
            reason = (f'Audio gaps: baseline {self.floor_gaps}, test {self.capture_gaps}. '
                      f'Baseline RMS {floor:.5f} (must be below 0.003).')
        else:
            result, reason = verdict(self.test,self.windows,floor,True)
        if result == 'Pass' and not any(
                w.get('rms',0) > max(.00035, 5*floor) for window in self.windows.values() for w in window):
            result, reason = 'Inconclusive', 'No clear signal above the background noise.'
        counts = [len(w) for w in self.windows.values()]
        if result != 'Pass':
            logging.warning('SID %s voice %s %s windows=%s longest poll=%.3fs %s %s',
                            source['name'],self.voice,self.test,counts,self.longest_poll,result,reason)
        if result == 'Inconclusive':
            reason += f' Longest poll {self.longest_poll*1000:.0f} ms.'
        if self.test in LISTEN:
            stages = range(1,4)
        elif self.test in EXTRA:
            stages = range(1,8)
        elif self.test == 'release':
            stages = range(4,9)
        else:
            stages = range(4 if self.test in FILTERS else 3,8)
        active = [w for i in stages for w in self.windows[i]]
        # Keep the trace representative of the strongest active window.
        # For reports, summarize actual stage medians, excluding the reference.
        readings = []
        for i in stages:
            windows = self.windows[i]
            if not windows:
                continue
            hz = [w['hz'] for w in windows if w['hz'] is not None]
            rms = median(w['rms'] for w in windows)
            readings.append(dict(hz=round(median(hz),1) if len(hz)*2 >= len(windows) else None,
                                 db=round(20*log10(rms),1) if rms else None))
        insufficient = trusted and bool(missing_windows(self.windows))
        packet = dict(result=result, reason=reason, readings=readings,
                      sample=max(active,key=lambda w:w['rms'],default=None))
        if self.test in LISTEN:
            packet['traces'] = [max(w,key=lambda sample:sample['rms'],default=None)
                                for w in self.windows.values()]
        return packet, insufficient

    def collect(self,request,image,publish):
        characterizing = getattr(self, 'characterizing', False)
        # Filter stages take 46 (characterization) or 26 sets of 256 raster
        # lines. Allow two read budgets and a heartbeat write per stage.
        # Listening and voice programs retain their separate seven-second limit.
        filter_test = characterizing or self.test in FILTERS
        deadline = monotonic() + (3.5 if filter_test else 7)
        last_stage = 0
        stage_budget = filter_stage_budget(sid_filter.SETTLE_TICKS if characterizing else 26)
        renewed = None
        uncertain = None
        receipt_reads = 0
        sequence = 0
        heartbeat = stage = skip = 0
        pending = []
        early = []
        self.longest_poll = 0
        gaps = self.capture.gaps

        def read(method, path, service, **kwargs):
            budget = READ_BUDGET
            if uncertain:
                # All receipt probes share one read budget. Reserve time to
                # stop safely before the last observed native lease expires.
                budget = min(budget, receipt_until - monotonic())
                if budget <= 0:
                    raise StorageError(f'SID renewal {sequence} receipt window closed.')
            return request(method, path, service, budget=budget, **kwargs)

        while self.running():
            # Bracket each PCM interval with two observations of the same
            # native stage. Discard intervals that straddle a transition.
            frames = self.capture.take()
            started = monotonic()
            try:
                page = memory(read, BASE, SIZE)
            except (StorageError, OSError, HTTPException) as error:
                if uncertain:
                    raise StorageError(f'Watchdog acknowledgement lost and readback failed. {error}') from error
                raise
            finally:
                now = monotonic()
                self.longest_poll = max(self.longest_poll, now-started)
                if characterizing and renewed is not None:
                    self.telemetry['sinceRenewMs'] = round((now-renewed)*1000)
            check_owner(page,image)
            if characterizing:
                self.telemetry.update(stage=page[9], lease=page[self.lease], state=page[8])
                self.telemetry['minLease'] = min(self.telemetry['minLease'], page[self.lease])
            if page[8] != 3 and now > deadline:
                phase = (f'stage {last_stage}' if last_stage else 'SYS startup') if filter_test else 'sampler'
                raise StorageError(f'Inconclusive · SID {phase} timed out. Lease {page[self.lease]}.')
            if page[8] == 2:
                # The native code mutes before publishing state 2. A stop also
                # sets state 2, so require the final stage and no stop request.
                if characterizing and (page[9] != 8 or page[self.cancel]):
                    raise StorageError('Sampler ended before verified stage 8 completion.')
                if uncertain:
                    self.telemetry['renewalRecovery'] = 'Completed during missing acknowledgement'
                self.capture_gaps = self.capture.gaps - gaps
                return
            if page[8] == 3:
                reason = 'watchdog expired' if not page[self.lease] else (
                    'native failure during uncertain renewal' if uncertain else 'raster wait timed out')
                failure = LeaseExpired if characterizing and not page[self.lease] else StorageError
                raise failure(f'Inconclusive · SID {reason} at stage {page[9]}. '
                              f'Longest poll {self.longest_poll:.3f}s.')
            if page[8] not in (0,1) or page[9]>len(self.windows):
                raise StorageError(f'Inconclusive · SID watchdog or timeout. State {page[8]}, stage {page[9]}, lease {page[self.lease]}.')
            if filter_test and page[9] > last_stage:
                last_stage = page[9]
                deadline = now + stage_budget
                if characterizing and hasattr(self,'operation_deadline'):
                    self.operation_deadline = now + (9-last_stage)*stage_budget + 20
                    self.filter_deadline = max(self.filter_deadline,self.operation_deadline)
            if now-self.capture.last > .65:
                raise StorageError('Inconclusive · Audio stream lost.')
            if characterizing and (page[9] < stage or page[self.cancel] or (stage and page[8] == 0)):
                raise StorageError('Unexpected sampler regression or stop request.')
            if uncertain:
                previous, sent, detail, prior_receipt = uncertain
                receipt_reads += 1
                remaining, receipt = page[self.lease:self.lease+2]
                self.telemetry.update(receiptReads=receipt_reads, observedReceipt=receipt)
                valid = page[8] == 1 and 0 < remaining <= self.initial_lease
                if valid and receipt == sequence:
                    self.telemetry['renewalRecovery'] = (
                        f'Receipt {sequence} verified on read {receipt_reads}, lease {previous} → {remaining}')
                    uncertain = None
                    if renewed is not None:
                        self.telemetry['maxRenewIntervalMs'] = max(self.telemetry['maxRenewIntervalMs'],
                                                                   round((now-renewed)*1000))
                    renewed = sent
                    heartbeat = now + HEARTBEAT if remaining >= 45 else now
                else:
                    # A separate GET can observe the previous receipt before
                    # a slow PUT commits. Only poll while the same live owner
                    # counts down normally. No new PUT or deadline extension.
                    receipt_until = min(receipt_until, deadline,
                                        now + remaining*256/16000 - IO_TIMEOUT - POLL_INTERVAL)
                    if not (valid and receipt == prior_receipt == sequence-1
                            and remaining < previous and receipt_reads < 4
                            and now + POLL_INTERVAL < receipt_until):
                        raise StorageError(f'Watchdog write unconfirmed ({detail}). Renewal {sequence}, '
                                           f'receipt {receipt} after {receipt_reads} reads. Lease '
                                           f'{previous} → {remaining}. No write replayed.')
                    logging.warning('SID renewal %d pending: receipt %d, stage %d, lease %d, read %d',
                                    sequence,receipt,page[9],remaining,receipt_reads)
            if characterizing and page[8] == 1 and heartbeat == 0 and page[self.lease] >= 80:
                # The upload already supplied a full lease. Avoid a redundant
                # first write and make room for the first stage observation.
                heartbeat = now + HEARTBEAT
                renewed = now
            if not uncertain and page[8] == 1 and now >= heartbeat and self.running():
                # Renewals are serialized with ownership reads. Never blindly
                # retry a PUT whose response was lost. Probe the page immediately.
                sequence += 1
                payload = bytes([self.initial_lease,sequence] if characterizing else [self.initial_lease])
                try:
                    write_memory(request, BASE+self.lease, payload, 'SID watchdog')
                except (StorageError, OSError, HTTPException) as error:
                    cause = error.__cause__ or error
                    if not characterizing or not (isinstance(cause,(OSError,HTTPException))
                                                  or 'did not confirm completion' in str(error)):
                        raise
                    receipt_reads = 0
                    receipt_until = min(deadline, monotonic()+READ_BUDGET,
                                        now + page[self.lease]*256/16000 - IO_TIMEOUT)
                    uncertain = (page[self.lease], now, type(cause).__name__, page[self.lease+1])
                    self.telemetry['expectedReceipt'] = sequence
                    self.telemetry['ackError'] = type(cause).__name__
                    logging.warning('SID renewal %d lost acknowledgement (%s), verifying owned page at stage %d',
                                    sequence,type(cause).__name__,page[9])
                    self.telemetry['missingAcks'] = self.telemetry.get('missingAcks',0)+1
                    # Preserve same-stage PCM, but never bridge a stage change.
                    if page[9] == stage and stage:
                        pending.extend(frames[skip:])
                        skip = max(0,skip-len(frames))
                    continue
                finally:
                    if characterizing:
                        finished = monotonic()
                        data = self.telemetry
                        data['maxWriteMs'] = max(data['maxWriteMs'],round((finished-now)*1000))
                        data['lastWriteMs'] = round((finished-now)*1000)
                        if renewed is not None:
                            data['sinceRenewMs'] = round((finished-renewed)*1000)
                if characterizing:
                    if renewed is not None:
                        data['maxRenewIntervalMs'] = max(data['maxRenewIntervalMs'], round((finished-renewed)*1000))
                    renewed = finished
                heartbeat = now + HEARTBEAT
            if page[9] != stage:
                if not stage:
                    gaps = self.capture.gaps
                stage = page[9]
                pending.clear()
                early.clear()
                self.capture.take()
                skip = 9600 if characterizing else SETTLE
            elif stage:
                if self.advanced and skip:
                    if self.method in ('switching','loading','loading-focus'):
                        self.first_frames[stage].extend(frames[:skip])
                    early.extend(frames[:skip])
                    while len(early)>=WINDOW:
                        self.early[stage].append(measure(early[:WINDOW]))
                        del early[:WINDOW]
                pending.extend(frames[skip:])
                skip = max(0, skip-len(frames))
                sample = None
                # At least five cycles for the zero-crossing estimator.
                size = WINDOW
                if self.test == 'octaves' and stage in (1,2):
                    size *= 3 if stage == 1 else 2
                while len(pending) >= size:
                    if self.advanced:
                        self.pcm[stage].extend(pending[:size])
                    sample = measure(pending[:size])
                    del pending[:size]
                    self.windows[stage].append(sample)
                if sample:
                    publish(dict(voice=stage if self.test in LISTEN else self.voice,stage=stage,sample=sample))
            # Keep the target cadence even when REST reads or lease writes are slow.
            # Long filter stages last >= 730 ms. Avoid opening a fresh TCP
            # connection every 55 ms while the native lease is healthy.
            cadence = POLL_INTERVAL
            if characterizing and not uncertain and page[8] == 1 and page[self.lease] >= 65:
                cadence = min(.09, max(POLL_INTERVAL, heartbeat - monotonic()))
            self.stop.wait(max(0, cadence - (monotonic() - started)))


def filter_work(test):
    """Count planned points, including padded sampler batches and reference stages.

    Adaptive refinements depend on the measured peak. The initial count uses
    the planner's no-peak branch and is an estimate until the method finishes.
    """
    points = batches = 0

    def count(hz, mode, items, phase, **kwargs):
        nonlocal points, batches
        batches += 1
        points += len(items)
        return []

    test.sweep_plan(test.frequency, count, test.dense)
    return points, batches


def checkpoint_path(directory, host):
    import hashlib
    return directory / ('last-filter-'+hashlib.sha256(host.encode()).hexdigest()[:16]+'.json')


def filter_checkpoint(directory, host):
    """Only a cleanly unwound session on this target can be continued."""
    import json
    import re
    if host is None:
        return None
    file = checkpoint_path(directory,host)
    if not file.exists():
        return None
    state = json.loads(file.read_text(encoding='utf-8'))
    if state['host'] != host or state['status'] == 'finished':
        return None
    if state['status'] != 'paused':
        return dict(blocked=True, reason=state.get('reason') or
                    'The session ended before Manager confirmed recovery.')
    if not re.fullmatch(r'filter-[0-9]{8}-[0-9]{6}-[a-f0-9]{10}\.csv',state['file']):
        raise StorageError('Invalid filter checkpoint filename.')
    return state


def saved_batches(state, path):
    import csv
    import json
    import hashlib
    with path.open('rb') as file:
        header = file.readline()
        file.seek(state['offset'])
        data = file.read()
    if len(data)+state['offset'] != state['size'] or hashlib.sha256(data).hexdigest()!=state['digest']:
        raise StorageError('The saved filter log changed. Keep the original file.')
    import io
    rows = [json.loads(r['measurementJSON']) for r in
            csv.DictReader(io.StringIO((header+data).decode('utf-8')))]
    if len(rows)!=state['count']:
        raise StorageError('Incomplete filter checkpoint.')
    return rows


def replay_batches(planner, frequency, dense, rows, acquire):
    """Rebuild adaptive decisions from recorded evidence, never replay hardware."""
    index = 0
    def batch(hz, mode, points, phase, **config):
        nonlocal index
        if index == len(rows):
            return acquire(hz, mode, points, phase, **config)
        prior = rows[index:index+len(points)]
        modes = config.get('modes') or [mode]*len(points)
        if len(prior)!=len(points) or any(
                (r['stimulus'],r['phase'],r['mode'],r['cutoff'],r['resonance']) !=
                (hz or 'Noise $0900',phase,modes[i],fc,res)
                for i,((fc,res),r) in enumerate(zip(points,prior))):
            raise StorageError('The saved measurements do not match this filter plan.')
        index += len(points)
        return prior
    planner(frequency,batch,dense)
    if index != len(rows):
        raise StorageError('Unexpected extra saved measurements.')


def validate_filter_run(options):
    if (not isinstance(options, dict) or options.get('mode', 'once') != 'once'
            or type(options.get('full', False)) is not bool
            or type(options.get('limit', 1)) is not int or options.get('limit', 1) != 1):
        raise StorageError('Choose one sweep or one full diagnostic cycle.')


def filter_sessions(test, device, monitor, publish, directory, options, reboot=None):
    import json
    from datetime import datetime, timezone
    from uuid import uuid4
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    host = getattr(test,'target_host','')
    previous = filter_checkpoint(directory,host)
    if previous and previous.get('blocked'):
        raise StorageError('Previous SID recovery is unconfirmed. Check the machine and mixer before further testing.')
    config = dict(source=test.selection,address=test.selection_address,model=test.expected_model,
                  pair=test.expected_pair,method=test.method,hz=test.frequency,dense=test.dense,
                  fixed=test.fixed,options=options)
    key = getattr(test,'continue_id',None)
    if key is not None:
        if not previous or previous['id']!=key or previous['config']!=config or reboot or test.resume:
            raise StorageError('The saved SID test or selected settings changed. Detect SIDs again.')
        state = previous
        if not state['calibration'].get('machine'):
            raise StorageError('The original machine identity could not be verified.')
        test.saved_rows = saved_batches(state,directory/state['file'])
    else:
        state = dict(host=host,config=config,id=uuid4().hex,elapsed=0,done=0,resolved=0,
                     completed=0,index=0,count=0,batches=0,calibration=None,
                     file=f'filter-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid4().hex[:10]}.csv')
        test.saved_rows = []
    file = checkpoint_path(directory,host)
    def save():
        tmp = file.with_suffix('.tmp')
        tmp.write_text(json.dumps(state),encoding='utf-8')
        tmp.replace(file)
    started = monotonic()-state['elapsed']
    test.recovered = bool(key)
    test.recovery_required = bool(reboot)
    test.calibration = state['calibration']
    state.update(status='active',reason='',startedHere=False)
    try:
        _filter_sessions(test,device,monitor,publish,directory,options,reboot,state,save,started)
    except Exception as exc:
        state['reason'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        if 'offset' in state and state.get('startedHere'):
            reason = state['reason'] or getattr(test,'stop_reason','') or ('Stop Test' if test.stop.is_set() else '')
            state.update(elapsed=monotonic()-started,reason=reason,calibration=test.calibration)
            if reason and not state['completed']:
                state['status'] = 'paused' if test.recovered else 'blocked'
            else:
                state['status'] = 'finished'
            if test.recovered and (test.resume or not (test.calibration or {}).get('machine')):
                state['status']='finished'
            if not test.recovery_required and not test.calibration:
                # No hardware change was attempted (e.g. BASIC was not ready).
                state['status']='finished'
            if test.recovery_required and not test.recovered:
                state['status']='blocked'
                reason=state['reason']=reason or 'SID recovery was not verified.'
            save()
            if reason:
                with (directory/'filter-interruptions.jsonl').open('a',encoding='utf-8') as audit:
                    audit.write(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),
                        file=state['file'],reason=reason,status=state['status'],method=test.method,
                        completed=state['completed'],measurements=state['done']))+'\n')


def _filter_sessions(test, device, monitor, publish, directory, options, reboot, state, save, started):
    """Run the native planner under one exclusive diagnostic job. Restore between methods."""
    import csv
    import json
    from datetime import datetime, timezone

    if not isinstance(options, dict) or not test.characterizing:
        raise StorageError('Choose a filter run.')
    mode = options.get('mode', 'once')
    full = options.get('full', False)
    validate_filter_run(options)
    if full and (test.resume or reboot):
        raise StorageError('Full diagnostics cannot reboot or resume from a CSV.')
    methods = [test.method]
    if full and (test.method != 'control' or test.virtual):
        if not model_family(test.expected_model):
            raise StorageError('Select a detected 6581 or 8580 or its matching UltiSID curve.')
        methods = ['standard','adaptive','frequency'] + [
            name for name in sid_response.METHODS if name not in ('adaptive','frequency','control')]
    frequency, dense = test.frequency, test.dense

    def select(name):
        test.method = name
        test.advanced = name != 'standard'
        test.frequency = (frequency or 440) if test.advanced else frequency
        test.dense = dense and not test.advanced

    plans = []
    for name in methods:
        select(name)
        plans.append(filter_work(test))
    import hashlib
    path = directory/state['file']
    continuing = 'offset' in state
    plans = state.get('plans',plans)
    done,resolved,completed = state['done'],state['resolved'],state['completed']
    columns = ['utc','elapsedSeconds','source','address','model','pass','method','phase',
               'mode','stimulus','cutoff','resonance','gainDb','rms','confidence','measurementJSON']
    typed = not continuing
    if continuing:
        with path.open(encoding='utf-8') as header:
            typed = 'deviceType' in header.readline().strip().split(',')
    if typed:
        columns.append('deviceType')
    with path.open('a' if continuing else 'x',newline='',encoding='utf-8') as log:
        writer = csv.DictWriter(log,fieldnames=columns)
        if not continuing:
            writer.writeheader()
            log.flush()
        digest = hashlib.sha256()
        if continuing:
            with path.open('rb') as old:
                old.seek(state['offset'])
                digest.update(old.read())
        if not completed and test.running():
            for index in range(state['index'],len(methods)):
                name = methods[index]
                if not test.running():
                    return
                select(name)
                points, batches = plans[index]
                count,batch_count = state['count'],state['batches']
                if not count:
                    digest = hashlib.sha256()
                    state.update(offset=log.tell(),size=log.tell(),digest=digest.hexdigest())
                state.update(index=index,completed=completed,plans=plans,startedHere=True)
                save()
                test.operation_phase='setup'
                test.operation_deadline=monotonic()+90
                # Set each method deadline from its planned measurement batches.
                # Allow setup and audio routing separately from measurement.
                window = filter_batch_budget()
                test.filter_deadline = monotonic() + 90 + max(1,batches-batch_count)*window
                previous = len(test.resume['points']) if test.resume else 0
                publish(dict(phase='ready', filterPlan=dict(
                    log=str(path), mode=mode, restored=monotonic()-started, sessionId=state['id'],
                    savedTotals=dict(done=done,resolved=resolved,count=count,elapsed=state['elapsed']),
                    savedMapping=(test.calibration or {}).get('mapping'), savedRows=test.saved_rows, cycles=1, seconds=0,
                    completed=completed, method=name, index=index, methods=len(methods),
                    frequency=test.frequency, dense=test.dense, points=points, previous=previous,
                    batches=batches, cyclePoints=sum(p for p,b in plans),
                    preceding=sum(p for p,b in plans[:index]), fixed=test.fixed,
                    budgetMs=round(filter_batch_budget()*1000))))

                def relay(event):
                    nonlocal count, done, resolved, batch_count
                    if event.get('filterBatch') and test.operation_phase!='batch':
                        test.operation_phase='batch'
                        test.operation_deadline=monotonic()+window
                    rows = event.get('filterRows')
                    if rows:
                        utc = datetime.now(timezone.utc).isoformat()
                        elapsed = round(monotonic()-started,3)
                        for row in rows:
                            record = {key:row.get(key) for key in columns}
                            record.update(utc=utc,elapsedSeconds=elapsed,source=test.selection,
                                          address=test.selection_address,model=test.expected_model,
                                          method=name,measurementJSON=json.dumps(row,default=str))
                            record['pass'] = completed+1
                            writer.writerow(record)
                        log.flush()
                        with path.open('rb') as chunk:
                            chunk.seek(state['size'])
                            digest.update(chunk.read())
                        batch_count += 1
                        test.operation_phase='between batches'
                        test.operation_deadline=monotonic()+window
                        # Recompute the remaining work only after recording real
                        # measurements. Extra adaptive batches get one window each.
                        test.filter_deadline = monotonic() + max(1,batches-batch_count)*window
                        count += len(rows)
                        done += len(rows)
                        resolved += sum(row.get('confidence')=='Resolved' for row in rows)
                        state.update(count=count,batches=batch_count,done=done,resolved=resolved,
                                     size=log.tell(),digest=digest.hexdigest(),calibration=test.calibration,
                                     elapsed=elapsed)
                        save()
                        event = dict(event, filterTotals=dict(count=count, done=done, resolved=resolved,
                                                              elapsed=elapsed))
                    publish(event)

                try:
                    test.run_session(device, monitor, relay, reboot)
                    publish(dict(recoveryVerified=getattr(test,'recovered',False)))
                finally:
                    test.operation_deadline = test.filter_deadline = float('inf')
                if not test.running():
                    return
                if not count:
                    raise StorageError('No filter measurements received. Session stopped.')
                plans[index] = (count+previous,batch_count)
                test.saved_rows=[]
                next_index=(index+1)%len(methods)
                state.update(index=next_index,completed=completed+int(not next_index),count=0,batches=0,
                             offset=log.tell(),digest=hashlib.sha256().hexdigest(),elapsed=monotonic()-started)
                save()
                publish(dict(phase='recovery',filterVerified=True,cycleFinished=index+1==len(methods)))


def filter_batch_budget():
    # One SYS startup, eight sampler stages and bounded host setup/recovery.
    return 3.5 + 8*filter_stage_budget(sid_filter.SETTLE_TICKS) + 20


def filter_stage_budget(ticks):
    return ticks*256/15000 + 2*READ_BUDGET + IO_TIMEOUT
