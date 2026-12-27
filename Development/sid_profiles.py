# SPDX-License-Identifier: CC0-1.0
"""Read-only SID layout proposals. Never submits configuration writes."""
import re


def expand(base, split):
    if base == 'Unmapped':
        return []
    if not re.fullmatch(r'\$D[4567EF][02468ACE]0', base or ''):
        return []
    bits = [1 << int(bit) for bit in re.findall(r'A(\d)', split)]
    offsets = [0]
    for bit in bits:
        offsets += [v | bit for v in offsets]
    return [f'${(int(base[1:],16) & ~sum(bits)) | v:04X}' for v in offsets]


def recommendations(fields, defaults, mixer, keys):
    """Use only options qualified by read_group. Counts are candidate capacity."""
    slots = (1, 2)
    sockets = [f'SID Socket {i}' for i in slots]
    banks = [f'UltiSID {i}' for i in slots]
    current = {k: fields.get(k, {}).get('current') for k in keys}
    models = [current[f'SID Detected Socket {i}'] for i in slots]
    physical = [s for i,s in enumerate(sockets,1) if defaults[i]]
    unknown = [s for s,m in zip(sockets,models) if m not in ('None','6581','8580')]
    split = 'UltiSID Range Split'
    choices = fields.get(split, {}).get('values', [])
    widest = next((v for v in ('1/4 (A7,A8)','1/4 (A5,A6)','1/2 (A6)','1/2 (A5)','Off')
                   if v in choices), None)
    virtual = [b for b in banks if '$D400' in fields.get(b+' Address',{}).get('values',[])]
    capacity = len(virtual)*len(expand('$D400',widest)) if widest else 0
    detected = [f'SID Detected Socket {i}' for i in slots]
    # Electrical choices are never part of an address or emulation plan.
    electrical = {k for k in keys if any(k == s or k.startswith(s+' ') and not k.endswith(' Address')
                                         for s in sockets)}
    factory = {k:fields[k]['default'] for k in keys if 'default' in fields.get(k,{}) and k not in detected}
    complete = all(k in factory or k in detected for k in keys)
    plans = []

    def make(title, description, active, *, need='', maximum=False, reset=False):
        wanted, reasons = {}, {}
        def set_value(key, value, why):
            wanted[key], reasons[key] = value, why

        if reset:
            for k,v in factory.items():
                set_value(k,v,'Default reported by firmware')
            if not complete:
                need = 'Complete factory metadata unavailable'
            if any(s not in physical and factory.get(s)=='Enabled' for s in sockets):
                need = 'Factory values would enable an unverified socket'
        else:
            if any(current[s] != 'Enabled' for s in physical if s in active):
                need = 'Review and enable the detected socket separately first'
            for name in sockets+banks:
                if name in active:
                    index = active.index(name)
                    address = f'${0xd400+32*index:04X}'
                    set_value(name+' Address',address,'Primary SID' if not index else 'Separate register block')
                else:
                    set_value(name+' Address','Unmapped','Avoid duplicate writes')
            set_value('Ext DualSID Range Split','Off','One chip per physical socket')
            set_value(split,widest if maximum else 'Off',
                      'Expand both FPGA banks' if maximum else 'One SID per mapped bank')
            set_value('Auto Address Mirroring','Disabled' if maximum else 'Enabled',
                      'Avoid additional aliases' if maximum else 'Support mirrored access')
            set_value('SID Player Autoconfig','Enabled','Allow player layout selection')
            set_value('Allow Autoconfig uses UltiSid','Yes','Allow player use of FPGA SIDs')
            if maximum:
                # Socket addresses occupy $D400/$D420. A7/A8 leave A5/A6 free.
                if widest != '1/4 (A7,A8)' and physical:
                    need = 'Combined layout requires the verified A7/A8 option'
                if not virtual or not widest:
                    need = 'Missing FPGA bank or range split information'
        for key in electrical:
            wanted.pop(key, None)
            reasons[key] = 'Socket control · kept'
        if unknown:
            need = 'Check unidentified or unsupported socket hardware'
        for key,value in wanted.items():
            field = fields.get(key,{})
            if value != current[key] and (field.get('readOnly') or value not in field.get('values',[])):
                need = need or 'Firmware cannot apply '+key
        if None in current.values():
            need = 'Incomplete SID metadata'
        plans.append(dict(title=title, description=description, blocked=need,
                          values=wanted, reasons=reasons, factory=reset))

    make('Recommended Automatic','Prefer detected chips in socket order. Use the first FPGA bank when neither socket is populated.',
         physical or virtual[:1],need='' if physical or virtual else 'No qualified source')
    make('Standard Compatibility','One SID at $D400 with mirroring for ordinary C64 programs.',
         (physical+virtual)[:1],need='' if physical or virtual else 'No qualified source')
    make('Physical SID Only','Use one real chip and leave the FPGA banks unmapped.',physical[:1],
         need='' if physical else 'Requires a physical SID')
    make('Virtual SID Only','Use one FPGA SID without physical playback.',virtual[:1],
         need='' if virtual else 'Requires a virtual bank')
    make('Dual Physical SID','Two detected chips at $D400 and $D420, including mixed models.',physical,
         need='' if len(physical)==2 else 'Requires two physical SIDs')
    make('Dual Virtual SID','Use separate FPGA banks at $D400 and $D420.',virtual,
         need='' if len(virtual)==2 else 'Requires both virtual banks')
    make('Physical + Virtual Stereo','Pair the first physical chip with one FPGA bank. Check stereo pan in Audio Mixer.',
         physical[:1]+virtual[:1],need='' if physical and virtual else 'Requires physical and virtual SIDs')
    make('Maximum Voices','Experimental address plan. Simultaneous C64U playback is unverified. Use software targeting the displayed addresses.',
         physical+virtual,maximum=True)
    make('Firmware Factory Defaults','Only routing and sound defaults from firmware. Physical socket settings are preserved.',[],reset=True)
    return dict(current=current, plans=plans, physical=len(physical), virtual=capacity,
                unsupported=unknown, mixer=mixer)
