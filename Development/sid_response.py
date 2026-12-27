# SPDX-License-Identifier: CC0-1.0
"""Independent SID measurements. Signal processing runs after native scratch recovery."""
from cmath import exp
from functools import lru_cache
import json
from math import cos, pi, sqrt
from statistics import median

from sid_filter import db, batches

METHODS = ('loading-focus','loading','switching','adaptive','frequency','spectrum','waveforms','voices','levels','repeat','combined','control')
TONE_HZ = (55,110,220,440,880,1760,2640,3520)
COMPARE = ('Null','LP','BP','HP','Notch')
BANDS = (63,125,250,500,1000,2000,4000,8000,16000)
RATE = 47960  # nominal C64U PCM rate, also used by the legacy pitch estimator
N = 4096
HANN = tuple(.5-.5*cos(2*pi*i/N) for i in range(N))
ENERGY = N*sum(v*v for v in HANN)


def plan(method,model,fc,hz,run):
    """All frequency/voice/drive changes start a fresh matched reference batch."""
    def compare(code, freq=hz, wave='Triangle', voice=1, level=15, cycle=1, modes=COMPARE):
        label = f'{method} · {wave} V{voice} S{level} #{cycle}'
        return run(freq,modes[0],[(code,2)]*len(modes),label,
                   modes=modes,wave=wave,voice=voice,level=level,cycle=cycle)

    if method in ('loading','loading-focus'):
        for cycle,(level,volume) in enumerate(((s,v) for s in (4,8,15) for v in (4,8,15)),1):
            for mode in ('LP','BP','HP','Notch','LP+BP','BP+HP','All'):
                # Same batch and cycle numbers as the full run. Compare LP at
                # all levels and the other outputs at the original S15/V8.
                if method=='loading-focus' and (level,volume) != (15,8) and mode!='LP':
                    continue
                run(hz,mode,[(fc,2)]*5,f'Loading S{level} V{volume} {mode}',
                    modes=[mode]*4+['Dry'],wave='Triangle',level=level,
                    volume=volume,cycle=cycle,switch='loading')
    elif method=='switching':
        for cycle,(name,order,series) in enumerate((
                ('HP first','normal','HP Notch HP Notch HP'),
                ('HP+LP first','normal','Notch HP Notch HP Notch'),
                ('Bypass first','normal','Dry LP Dry LP Dry'),
                ('BP first','normal','BP LP BP LP BP'),
                ('LP hold','hold','LP LP LP LP LP'),
                ('Mode before route','reverse','Dry LP Dry LP Dry'),
                ('Unfiltered','dry','LP HP Notch BP All'),
                ('Unfiltered reverse','dry','All BP Notch HP LP')),1):
            modes=series.split()
            run(hz,modes[0],[(fc,2)]*5,name,modes=modes,wave='Triangle',cycle=cycle,switch=order)
    elif method=='frequency':
        for cycle in (1,2):
            for freq in TONE_HZ if cycle==1 else reversed(TONE_HZ):
                compare(fc,freq,cycle=cycle)
    elif method=='spectrum':
        for cycle in (1,2):
            compare(fc,0,'Noise',cycle=cycle)
    elif method=='combined':
        compare(fc)
        compare(fc,modes=('LP+BP','BP+HP','All','Notch','LP'))
    elif method=='waveforms':
        for wave in ('Triangle','Saw','Pulse'):
            compare(fc,wave=wave)
    elif method=='voices':
        for voice in (1,2,3):
            compare(fc,voice=voice)
    elif method=='levels':
        for level in (4,8,15):
            compare(fc,level=level)
    elif method=='repeat':
        for cycle in (1,2,3):
            compare(fc,cycle=cycle)
    else:
        # Sampling density reflects typical curve shape, never a target amplitude.
        # Include both sides of the 6581 DAC discontinuity and both endpoints.
        codes = ((0,256,512,768,1023,1024,1280,1536,1792,1920,1984,2047)
                 if model=='6581' else tuple(range(0,2048,256))+(2047,))
        pilot=[]
        for code in codes:
            pilot.extend(compare(code))
        bp = [r for r in pilot if r['mode']=='BP' and r['confidence']=='Resolved']
        center=max(bp,key=lambda r:r['gainDb'])['cutoff'] if bp else 1024
        for code in sorted({max(0,min(2047,center+i)) for i in (-128,-64,-16,16,64,128)}-set(codes)):
            pilot.extend(compare(code))
        bp = [r for r in pilot if r['mode']=='BP' and r['confidence']=='Resolved']
        if bp:
            center=max(bp,key=lambda r:r['gainDb'])['cutoff']
        # An endpoint maximum is a sampling anchor, never a measured center.
        for code in sorted({0,center,1024,2047}):
            for points in batches([(code,r) for r in (0,2,4,6,8,10,12,14,15)]):
                run(hz,'BP',points,'Resonance' if bp else 'Resonance (fallback)',wave='Triangle')
        for code in sorted({0,center,2047}):
            for cycle in (1,2):
                for freq in (TONE_HZ if cycle==1 else reversed(TONE_HZ)):
                    # Use the pilot reading for cycle one at the pilot frequency.
                    if cycle!=1 or freq!=hz:
                        compare(code,freq,cycle=cycle)
        if method=='adaptive':
            for voice in (2,3):
                for freq in (110,440):
                    compare(2047,freq,voice=voice)


@lru_cache(maxsize=1)
def fft_steps():
    reverse = [int(f'{i:012b}'[::-1],2) for i in range(N)]
    steps = [tuple(exp(-1j*pi*j/(1<<bit)) for j in range(1<<bit)) for bit in range(12)]
    return reverse,steps


def spectrum(samples):
    """Average Hann periodograms, then integrate octave bands as RMS."""
    reverse,steps=fft_steps()
    powers=[0.]*(N//2+1)
    count=len(samples)//N
    if not count:
        return {}
    for start in range(0,count*N,N):
        buf=samples[start:start+N]
        mean=sum(buf)/N
        data=[(buf[i]-mean)*HANN[i] for i in reverse]
        for roots in steps:
            half=len(roots)
            for i in range(0,N,2*half):
                for j,root in enumerate(roots,i):
                    a,b=data[j],root*data[j+half]
                    data[j],data[j+half]=a+b,a-b
        for i in range(1,N//2):
            powers[i]+=abs(data[i])**2
    edges=[BANDS[0]/sqrt(2)]+[sqrt(a*b) for a,b in zip(BANDS,BANDS[1:])]+[BANDS[-1]*sqrt(2)]
    return {f:sqrt(2*sum(p for i,p in enumerate(powers) if lo<=i*RATE/N<hi)/(count*ENERGY))
            for f,lo,hi in zip(BANDS,edges,edges[1:])}


def fundamental(samples,hz):
    """Windowed single-frequency projection. Use the actual SID tuning word."""
    # Limit phase drift from small stream-clock errors at high frequencies.
    if len(samples)>8192:
        chunks=[samples[i:i+4096] for i in range(0,len(samples)-4095,4096)]
        return sqrt(sum(fundamental(chunk,hz)**2 for chunk in chunks)/len(chunks))
    n=len(samples)
    if not n or not hz:
        return 0.
    mean=sum(samples)/n
    c=2*cos(2*pi*hz/RATE)
    a=b=0.
    for i,v in enumerate(samples):
        a,b=(v-mean)*(.5-.5*cos(2*pi*i/n))+c*a-b,a
    return 2*sqrt(2)*sqrt(max(0,a*a+b*b-c*a*b))/n


def enrich(rows,pcm,early,windows,hz,clock,config):
    # Choose one channel from the bypass pair and hold it for every FFT.
    channel=max((0,1),key=lambda j:sum(v[j]**2 for k in (2,8) for v in pcm[k]))
    data={k:[v[channel]/32768 for v in samples] for k,samples in pcm.items()}
    actual=round(hz*16777216/clock)*clock/16777216
    bands={k:spectrum(v) for k,v in data.items()}
    tone={k:fundamental(v,actual) for k,v in data.items()}
    for i,row in enumerate(rows,3):
        # Only form quantitative ratios if references, floor and capture pass.
        def ratio(vals):
            ref=(vals[2]+vals[8])/2
            if (not ref or min(vals[2],vals[8]) < max(5*vals[1],1/32768)
                    or abs(db(vals[2]/vals[8]))>2 or vals[i]<max(3*vals[1],1/32768)
                    or row['confidence']!='Resolved'):
                return None
            return db(vals[i]/ref)
        curve=[]
        for f in BANDS:
            vals={k:bands[k][f] for k in (1,2,i,8) if f in bands[k]}
            if len(vals)==4:
                curve.append([f,db(vals[1]),db(vals[2]),db(vals[i]),db(vals[8]),ratio(vals)])
        # Time origin is first retained PCM after a confirmed stage transition.
        initial=[w['rms'] for w in early[i]]
        late=[w['rms'] for w in windows[i]]
        stable=None
        if len(late)>=8 and row['confidence']=='Resolved':
            target=median(late)
            seq=initial+late
            # Report the start of a sustained plateau, not just one crossing.
            for j in range(len(seq)-3):
                if all(v and abs(db(v/target))<=2 for v in seq[j:]):
                    stable=round(1000*j*1536/RATE,1)
                    break
        row.update(wave=config.get('wave','Triangle'),voice=config.get('voice',1),
                   sustain=config.get('level',15),cycle=config.get('cycle',1),
                   toneHz=round(actual,4),toneGainDb=ratio(tone) if hz else None,
                   toneFloorDb=db(tone[1]),toneBeforeDb=db(tone[2]),toneFilteredDb=db(tone[i]),
                   toneAfterDb=db(tone[8]),channel='LR'[channel],settledMs=stable,
                   earlyDb=json.dumps([db(v) for v in initial]),spectrum=json.dumps(curve,separators=(',',':')))


def switch_metrics(rows,initial,pcm,code,order):
    """Retain individual AC windows and harmonics after native recovery.

    Offsets count frames after observing each new stage, excluding intervals
    that straddled a transition. They are not register-write timestamps.
    """
    channel='LR'.index(rows[0]['channel'])
    hz=rows[0]['toneHz']
    route=code[28]
    for stage,row in enumerate(rows,3):
        writes=code[26+4*stage:30+4*stage]
        for reg,value in zip(writes[::2],writes[1::2]):
            if reg==23:
                route=value
        row.update(step=stage-2,routing=route,writeOrder=order,registerWrites=writes.hex(' '))
        trace=[]
        for offset,frames in ((0,initial[stage]),(9600,pcm[stage])):
            for j in range(0,len(frames)-1535,1536):
                signal=[v[channel]/32768 for v in frames[j:j+1536]]
                mean=sum(signal)/len(signal)
                rms=sqrt(sum((v-mean)**2 for v in signal)/len(signal))
                trace.append([round((offset+j)*1000/RATE,2),db(rms),
                              *(db(fundamental(signal,hz*k)) for k in (1,2,3,5))])
        row['trajectory']=json.dumps(trace,separators=(',',':'))


def loading_metrics(rows,initial,pcm,windows,code,volume):
    """Export all reference windows as well as the routed plateau.

    Dry is the no-output control. Its toneGainDb has the opposite sign
    to the matched-output insertion gain reported in selectionDb.
    """
    channel='LR'.index(rows[0]['channel'])
    hz=rows[0]['toneHz']
    def harmonics(frames):
        signal=[v[channel]/32768 for v in frames]
        return [db(fundamental(signal,hz*k)) for k in range(1,6)]
    refs={k:harmonics(pcm[k]) for k in (1,2,8)}
    traces={}
    for k in (1,2,8):
        trace=[]
        for start,frames in ((0,initial[k]),(9600,pcm[k])):
            for j in range(0,len(frames)-1535,1536):
                part=frames[j:j+1536]
                values=[v[channel]/32768 for v in part]
                mean=sum(values)/1536
                ac=sqrt(sum((x-mean)**2 for x in values)/1536)
                trace.append([round(1000*(start+j)/RATE,2),db(ac),*harmonics(part)])
        traces[k]=json.dumps(trace,separators=(',',':'))
    dry=rows[-1]['toneGainDb']
    for k,r in enumerate(rows,3):
        r.update(volume=volume,selection=rows[0]['mode'],modeVol=volume if k==7 else code[29],
                 selectionDb=None if dry is None else -dry,
                 referenceWindows=json.dumps([len(windows[i]) for i in (1,2,8)]),
                 harmonics=json.dumps([refs[1],refs[2],harmonics(pcm[k]),refs[8]]),
                 floorTrace=traces[1],beforeTrace=traces[2],afterTrace=traces[8])


def assessment(rows,model,method,*,complete):
    """Screen within one device. No emulator comparisons, no manufacturing limits.

    Descriptive guard bands below are analysis rules, not the 45 diagnostic scores.
    A confirmed malfunction requires independent localization, outside this sampler.
    """
    from collections import defaultdict
    from math import log2
    control=method=='control'
    family='UltiSID control' if control else model
    out=dict(family=family,classification='Inconclusive',brackets=[],repeatPairs=0,
             longestRepeatDeltaDb=None,resonance=[],cutoffSpanHz=None)
    def finish(reason,label='Inconclusive'):
        out.update(reason=reason,classification=label)
        return out

    if not complete:
        return finish('Partial or resumed run. Review all segments together. No automatic verdict across sessions.')
    if not control and model not in ('6581','8580'):
        return finish('No verified physical model.')
    if not rows:
        return finish('No measurements.')
    if method in ('loading','loading-focus','switching'):
        return finish('Compare matched references per condition. Changing the output or volume changes the reference.')
    # Compare fundamentals only under the same input conditions.
    resolved=set()
    readings=defaultdict(list)
    muted=set()
    missing_lp=set()
    resonance=defaultdict(dict)
    for r in rows:
        if (r['wave']!='Triangle' or r['sustain']!=15 or not r['toneHz']):
            continue
        voice,code,hz,mode=r['voice'],r['cutoff'],r['stimulus'],r['mode']
        key=voice,code,hz
        if r['phase'].startswith('Resonance'):
            if r['toneGainDb'] is not None and r['settledMs'] is not None:
                resonance[code][r['resonance']]=r['toneGainDb']
            continue
        if r['confidence']=='Near floor':
            if mode=='Null':
                muted.add((*key,r['cycle']))
            if mode=='LP':
                missing_lp.add((*key,r['cycle']))
        elif r['confidence']=='Resolved' and r['toneGainDb'] is not None and r['settledMs'] is not None:
            resolved.add((*key,r['cycle'],mode))
            readings[(*key,mode)].append(r['toneGainDb'])
    for code,rr in sorted(resonance.items()):
        if 0 in rr and 15 in rr:
            out['resonance'].append(dict(cutoff=code,deltaDb=round(rr[15]-rr[0],2),
                                         spanDb=round(max(rr.values())-min(rr.values()),2)))
    repeats={k:max(v)-min(v) for k,v in readings.items() if len(v)>1 and k[-1] in ('LP','BP','HP')}
    out['repeatPairs']=len(repeats)
    if repeats:
        out['longestRepeatDeltaDb']=round(max(repeats.values()),2)
    # A plateau needs two neighboring resolved samples. Do not extrapolate
    # across a missing octave or infer a corner from a boundary maximum.
    selective=set()
    codes=sorted({k[1] for k in repeats})
    for code in codes:
        for mode in ('LP','HP'):
            response={hz:median(readings[k]) for k in repeats for v,c,hz,m in [k]
                      if (v,c,m)==(1,code,mode) and repeats[k]<=2}
            order=sorted(response,reverse=mode=='HP')
            if len(order)<3 or order[0]!=(55 if mode=='LP' else 3520):
                continue
            if abs(response[order[0]]-response[order[1]])>2 or abs(log2(order[0]/order[1]))>1.01:
                continue
            edge=median([response[order[0]],response[order[1]]])
            if edge-min(response.values())>=6:
                selective.add((code,mode))
            for a,b in zip(order,order[1:]):
                if abs(log2(a/b))>1.01:
                    break
                if response[a]>=edge-3>response[b]:
                    out['brackets'].append(dict(cutoff=code,mode=mode,lowHz=min(a,b),highHz=max(a,b)))
                    break
    lp=[b for b in out['brackets'] if b['mode']=='LP']
    if len(lp)>=2:
        out['cutoffSpanHz']=[min(b['lowHz'] for b in lp),max(b['highHz'] for b in lp)]
    if method not in ('adaptive','control'):
        return finish('Targeted measurements only. Inspect the curves and confidence before a full assessment.')
    if not repeats or max(repeats.values())>2:
        return finish('Insufficient repeats or more than 2 dB variation between matched tones.')
    if any(r['confidence'] not in ('Resolved','Near floor') for r in rows):
        return finish('Unstable, clipped or incomplete acquisition. Review the flagged batches.')
    if not muted or any(r['mode']=='Null' and r['confidence']!='Near floor' for r in rows) or any(
            k[:-1] not in muted for k in resolved):
        return finish('Check leakage with the routed, no-output control.')
    # Conservative path anomaly: no resolved LP response anywhere, repeated
    # null-level LP on two low tones at maximum FC, corroborated on other voices.
    witnesses={(v,h,n) for v,c,h,n in missing_lp & muted
               if c==2047 and h in (110,440) and (v,c,h,n,'HP') in resolved and (v,c,h,n,'BP') in resolved}
    if (not control and out['resonance'] and not any(r['mode']=='LP' and r['confidence']=='Resolved' for r in rows)
            and all((1,h,n) in witnesses for h in (110,440) for n in (1,2))
            and all((v,h,1) in witnesses for v in (2,3) for h in (110,440))):
        return finish('LP remains at the routed null across voices while BP and HP are observable. Isolate the chip and board independently.',
                      'Suspected malfunction')
    paired={c for c,m in selective if (c,'LP') in selective and (c,'HP') in selective}
    if not paired or not any(k[-1]=='BP' and k[1] in paired for k in repeats):
        return finish('No repeatable complementary tone selectivity and band-pass evidence in the measured range.')
    moving=any(max(values)-min(values)>=3 for h in TONE_HZ for m in ('LP','BP','HP')
               for values in [[median(v) for (voice,c,f,mode),v in readings.items()
                               if (voice,f,mode)==(1,h,m) and (voice,c,f,mode) in repeats]] if len(values)>=2)
    if not moving or not any(item['spanDb']>=3 for item in out['resonance']):
        return finish('Selective response observed. Cutoff movement or resonance change is not sufficiently resolved.')
    if control:
        # Digital control checks reproducibility at both programmed extremes.
        for code in (0,2047):
            if any(not any(k[1]==code and k[-1]==mode for k in repeats) for mode in ('BP','HP')):
                return finish('Control lacks reproducible BP and HP at both endpoints. Check acquisition and mapping.')
        return finish('Repeatable digital control response. Use to check acquisition only.','Functional')
    if model=='8580':
        if len(lp)<2:
            return finish('8580 trend requires two resolved cutoff brackets at different codes.')
        if any(a['lowHz']>b['highHz'] for a,b in zip(lp,lp[1:])):
            return finish('Repeatable selectivity with a reversed 8580 cutoff trend. Verify independently.','Atypical but functional')
    elif len(lp)<2:
        return finish('6581 selectivity and control response observed. A second cutoff bracket is unresolved.')
    # No straight-line transfer assumption for the 6581. Only describe a
    # broad end-to-end reversal, never penalize local DAC steps.
    if lp[0]['lowHz']>lp[-1]['highHz']:
        return finish('Repeatable selectivity with reversed endpoint response. Check the capacitor path.','Atypical but functional')
    return finish('Repeatable selectivity, cutoff movement and resonance response observed. No factory tolerance inferred.','Functional')
