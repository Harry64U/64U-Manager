# SPDX-License-Identifier: GPL-2.0-or-later
"""Unscored physical filter measurements using the eight-stage SID sampler."""
from math import log10
from statistics import median

SETTLE_TICKS = 46
FREQUENCIES = (110, 220, 440, 880, 1760)
MODES = {'LP': 16, 'BP': 32, 'HP': 64}
OUTPUTS = {**MODES, 'Null':0, 'Dry':0, 'Notch':80, 'LP+BP':48, 'BP+HP':96, 'All':112}
CODES = sorted(set(range(0, 2048, 64)) | set(range(8)) | set(range(2040, 2048))
               | {327, 1023, 1025})
NOISE = (0, 327, 1024, 1792, 2047)


# See the CHARACTERIZE build of source/sid-diagnostic.s. The byte after
# this lease is host-only and never overlaps the native stop flag or timer.
LEASE = 14


def batches(points):
    for start in range(0, len(points), 5):
        yield points[start:start+5]


def image(template, address, clock, hz, mode, points, *, modes=None, wave='Saw', voice=1, level=15, cycle=1, switch=None, volume=None):
    """Stages 1/2 and 8 bracket five measurements with silence and bypass."""
    code = bytearray(template)
    # Check and relocate DEC lease in the private image only. The 90-tick
    # watchdog and its raster tick rate are identical to the standard sampler.
    decrement = bytes.fromhex('ce 0a 90')
    if code.count(decrement) != 1:
        raise ValueError('Unexpected SID watchdog instruction')
    code[code.index(decrement)+1] = LEASE
    timer = bytes.fromhex('a9 1a 8d 0c 90')
    if code.count(timer) != 1:
        raise ValueError('Unexpected SID sampler timer')
    code[code.index(timer)+1] = SETTLE_TICKS
    code[3:5] = address.to_bytes(2, 'little')
    noise = not hz
    word = round(hz*16777216/clock) if hz else 0x0900
    if switch=='loading':
        if volume not in (4,8,15) or level not in (4,8,15) or voice!=1 or wave!='Triangle' or noise:
            raise ValueError('Invalid mixer loading parameters')
    else:
        volume = 15 if noise else 8
    initial = bytearray(25)
    base = 7*(voice-1)
    route = 1<<(voice-1)
    control = 0x81 if noise else {'Saw':0x21,'Triangle':0x11,'Pulse':0x41}[wave]
    initial[base:base+2] = word.to_bytes(2,'little')
    if wave=='Pulse':
        initial[base+3] = 8  # 50% duty cycle
    # Keep the same sustain level through both bypass references.
    initial[base+5:base+7] = bytes([2, level<<4])
    fc, resonance = points[0]
    initial[21:25] = bytes([fc & 7, fc >> 3, 0, volume])
    code[5:30] = initial
    output = OUTPUTS[mode] | volume
    steps = [24, volume, 24, volume, base+4, control, 24, volume,
             23, resonance*16+route, 24, output]
    for value, res in points[1:] + [points[-1]]*(5-len(points)):
        if modes:
            if (value,res)!=(fc,resonance):
                raise ValueError('Mode comparison needs fixed cutoff and resonance')
            index = min((len(steps)-12)//4+1,len(modes)-1)
            steps.extend([23,res*16+route,24,OUTPUTS[modes[index]] | volume])
        elif res != resonance:
            if value != fc:
                raise ValueError('Change one filter parameter per stage')
            steps.extend([23, res*16+route, 24, output])
        else:
            steps.extend([21, value & 7, 22, value >> 3])
        resonance = res
    steps.extend([23, 0, 24, volume])
    if switch=='loading':
        # Same output bits during silence, both bypass references and routing.
        # No mode, volume or routing writes during the extended observation.
        off = points[0][1] << 4
        code[28:30] = bytes([off,output])
        idle = [2,0,2,0]  # pulse width unused by triangle
        steps = (idle + [4,control,2,0] + [23,off|1,2,0] + idle*3 +
                 [23,off,24,volume] + [24,output,2,0])
    elif switch:
        # Sustain voice 1 throughout. Keep resonance constant even in bypass.
        if switch not in ('normal','reverse','hold','dry') or voice!=1 or wave!='Triangle' or len(modes)!=5:
            raise ValueError('Invalid switching sequence')
        route_off = points[0][1] << 4
        code[5+23] = route_off
        # Rewriting unused triangle pulse width is inert. No $D417/$D418
        # writes during the remaining four intervals of an extended hold.
        for j,selected in enumerate((*modes,'Dry')):
            routed = selected!='Dry' and switch!='dry'
            routing = [23,route_off | int(routed)]
            output = [24,OUTPUTS[selected] | volume]
            pair = output+routing if switch=='reverse' else routing+output
            if switch=='hold' and 0<j<5:
                pair = [2,0,2,0]
            steps[8+4*j:12+4*j] = pair
    code[30:62] = bytes(steps)
    return bytes(code)


def db(value):
    return round(20*log10(value), 3) if value else None


def readings(windows, points, hz, mode, phase, gaps, telemetry, *, voice=1, modes=None):
    def level(i):
        return median(w['rms'] for w in windows[i]) if windows[i] else None

    floor, before, after = map(level, (1, 2, 8))
    bypass = (before+after)/2 if before and after else None
    for i, (fc, res) in enumerate(points, 3):
        if modes:
            mode=modes[i-3]
        measured = level(i)
        stages = (1, 2, i, 8)
        values = [w['rms'] for w in windows[i]]
        spread = db(max(values)/min(values)) if values and min(values) else None
        gain = db(measured/bypass) if measured and bypass else None
        margin = db(measured/floor) if floor and measured else None
        if gaps or any(len(windows[j]) < 8 for j in stages):
            confidence = 'Incomplete capture'
            gain = None
        elif any(w['peak'] >= .999 for j in stages for w in windows[j]):
            confidence = 'Clipping'
        elif not bypass or min(before, after) < max(5*floor, .00035):
            confidence = 'Weak bypass'
        elif abs(db(before/after)) > 2:
            confidence = 'Bypass drift'
        elif not measured or measured < max(3*floor, 1/32768):
            confidence = 'Near floor'
        elif spread is None or spread > 4:
            confidence = 'Variable'
        else:
            confidence = 'Resolved'
        yield dict(phase=phase, mode=mode, stimulus=hz or 'Noise $0900', cutoff=fc,
                   fcLo=fc & 7, fcHi=fc >> 3, resonance=res, routing=res*16+(1<<(voice-1)),
                   modeVol=OUTPUTS[mode] | (8 if hz else 15), rms=measured, floorRms=floor,
                   bypassRms=bypass, floorDb=db(floor), beforeDb=db(before), afterDb=db(after),
                   filteredDb=db(measured), gainDb=gain, aboveFloorDb=margin,
                   windows=len(values), spreadDb=spread, gaps=gaps, confidence=confidence, **telemetry)


def plan(frequency, run, dense=False):
    """Use only resolved BP samples for adaptive refinement and resonance."""
    if dense or frequency not in FREQUENCIES:
        from live_fs import StorageError
        raise StorageError('Choose one frequency for a sampled filter sweep.')
    hz, codes = frequency, CODES
    rows = []
    for mode in MODES:
        for points in batches([(fc, 2) for fc in codes]):
            rows.extend(run(hz, mode, points, 'Sweep'))
    valid = [r for r in rows if r['mode'] == 'BP' and r['confidence'] == 'Resolved']
    center = max(valid, key=lambda r:r['gainDb'])['cutoff'] if valid else 1024
    fine = sorted(set(range(max(0, center-64), min(2047, center+64)+1, 8)) - set(codes))
    for points in batches([(fc, 2) for fc in fine]):
        valid.extend(r for r in run(hz, 'BP', points, 'Detail') if r['confidence'] == 'Resolved')
    if valid:
        center = max(valid, key=lambda r:r['gainDb'])['cutoff']
    for fc in sorted({max(0, center-32), center, min(2047, center+32)}):
        for points in batches([(fc, r) for r in (0,2,4,6,8,10,12,14,15)]):
            run(hz, 'BP', points, 'Resonance' if valid else 'Resonance (fallback)')
    run(0, 'LP', [(fc, 10) for fc in NOISE], 'Noise')


def resume_plan(frequency, dense, completed, run=None, planner=plan):
    """Replay only the planner, supplying saved BP evidence to its adaptive steps.

    A batch is indivisible because its trailing reference is needed for every row.
    With no callback this is a dry validation, before any sampler or mixer write.
    """
    from live_fs import StorageError

    class Boundary(Exception):
        pass

    if not isinstance(completed,list) or not 1 <= len(completed) <= 31000:
        raise StorageError('Choose a partial SID sweep with completed batches.')
    position = 0

    def batch(hz,mode,points,phase,**options):
        nonlocal position
        if position == len(completed):
            if run is None:
                raise Boundary
            return run(hz,mode,points,phase,**options)
        prior = []
        for offset,(fc,res) in enumerate(points):
            if 'modes' in options:
                mode=options['modes'][offset]
            if position == len(completed):
                raise StorageError('Incomplete saved batch. Use the original export.')
            row = completed[position]
            if (not isinstance(row,list) or len(row)!=6 or
                    any(type(row[i]) is not int for i in (0,3,4)) or
                    row[:5]!=[hz,mode,phase,fc,res] or
                    (row[5] is not None and (type(row[5]) not in (int,float) or not -200 <= row[5] <= 100))):
                raise StorageError(f'Saved point {position+1} does not match this sweep. Check frequency and density.')
            prior.append(dict(cutoff=fc,mode=mode,gainDb=row[5],
                              confidence='Resolved' if row[5] is not None else 'Unresolved'))
            position += 1
        return prior

    try:
        planner(frequency,batch,dense)
    except Boundary:
        return
    if run is None:
        raise StorageError('Sweep already complete or contains extra points. No test started.')
