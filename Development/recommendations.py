# SPDX-License-Identifier: CC0-1.0
"""Evidence-based setting reviews. Only the Phase 3 transaction can write a result."""
from copy import deepcopy
import hmac
from urllib.parse import quote

import configuration_backups as backup
from configuration_backups import BOARD, CART, SOCKETS, UI
from configurations import ACIA_EXPANSION_CONFLICTS, sid_defaults
from guided_setup import assess
from live_fs import StorageError
from setting_guidance import NOTES
from settings_catalogue import LABELS, GUIDE, STATUS
from sid_profiles import expand

USAGES = {
    'everyday':'Everyday compatibility', 'games':'Classic joystick games',
    'disk':'Load from Drive A', 'music':'SID music on main output',
    'speaker':'SID music on built-in speaker', 'virtual':'Match virtual SID models',
    'mouse':'Mouse applications', 'tape':'Tape playback',
    'reu':'Software requiring a 512 KB REU', 'network':'Manager on a trusted local network',
    'print':'Standard printer page', 'development':'Development and debugging'
}
ADDRESS = 'SID Addressing'
VIRTUAL = 'UltiSID Configuration'
NETWORK = 'Network Settings'
AUDIO = 'Audio Mixer'
SPEAKER = 'Speaker Mixer'
PRINTER = 'Printer Settings'
SOFT = 'SoftIEC Drive Settings'
NETWORK_FIELDS = {
    NETWORK: ('FTP File Service','Web Remote Control Service','Telnet Remote Menu Service',
              'Ultimate DMA Service','Ultimate Ident Service','SNTP Enable'),
    'Ethernet Settings': ('Use DHCP',), 'WiFi settings': ('Use DHCP',),
    'Data Streams': ('Debug Stream Mode',)
}
# Advice only. These additional readings must never enter the backup or restore payload.
def network_state(request):
    result = {}
    for category, keys in NETWORK_FIELDS.items():
        for key in keys:
            path = '/v1/configs/'+quote(category,safe='')+'/'+quote(key,safe='')
            try:
                item = request('GET',path,'service availability',allow_missing=True,timeout=3)
                field = (item or {}).get(category,{}).get(key,{})
                raw = field.get('current')
                if backup.valid(category,key,raw):
                    result[category,key] = raw
            except (StorageError,OSError,AttributeError):
                continue
    return result


def sid_routes(settings):
    """Do not unmute a shared, ambiguous or unrecognized source."""
    routes = settings[ADDRESS]
    sockets = settings[SOCKETS]
    owners = {}
    unknown = routes['Ext DualSID Range Split'] != 'Off'
    for i in (1,2):
        socket = f'SID Socket {i}'
        chip = sockets[f'SID Detected Socket {i}']
        if sockets[socket] == 'Enabled':
            if chip not in ('6581','8580'):
                unknown = True
            base = routes[socket+' Address']
            if not base:
                unknown = True
            for address in expand(base,'Off'):
                owners.setdefault(address,[]).append('Socket '+str(i))
        elif sockets[socket] != 'Disabled':
            unknown = True
        base = routes[f'UltiSID {i} Address']
        split = routes['UltiSID Range Split']
        if not base or not split:
            unknown = True
            continue
        for address in expand(base,split):
            owners.setdefault(address,[]).append('UltiSid '+str(i))
    return owners, unknown


STORAGE = {'disk': ('a','Drive A Settings','Virtual Drive A'),
           'disk-b': ('b','Drive B Settings','Virtual Drive B'),
           'hard': ('softiec',SOFT,'Virtual Hard Drive')}


def storage_profiles(settings, drives, reserved, locked=False):
    """Use the existing snapshot only. An assignment is not evidence of power."""
    result = {}
    printer = settings[PRINTER]
    def describe(key, title, number, state, category=None):
        conflict = any(bus == number and (enabled or device in ('a','b','softiec'))
                       for device,(bus,enabled) in drives.items() if device != key)
        if key and str(number) in reserved:
            conflict = True
        if printer['IEC printer']=='Enabled' and printer['Bus ID']==number:
            conflict = True
        if conflict:
            state = 'Drive number conflict'
        elif state=='Enabled' and (not {'a','b','softiec'} <= drives.keys() or
                (printer['IEC printer']!='Disabled' and
                 (printer['IEC printer']!='Enabled' or type(printer['Bus ID']) is not int))):
            state = 'Other device numbers unconfirmed'
        label = title + (f' · Drive {number}' if type(number) is int else '')
        return dict(label=label+' · '+state, state=state, number=number, category=category,
                    ready=state=='Enabled', conflict=conflict)

    for intent,(key,category,title) in STORAGE.items():
        fields=settings[category]
        mode=fields['IEC Drive' if key=='softiec' else 'Drive']
        number=fields['Soft Drive Bus ID' if key=='softiec' else 'Drive Bus ID']
        if fields.get('Drive Type'):
            title+=' · '+fields['Drive Type']
        if type(number) is not int:
            state='Assignment unavailable'
        elif number not in range(8,16):
            state='Unassigned in Drives'
        elif mode in ('Disabled','UCI Only'):
            state=mode
        elif mode!='Enabled' or drives.get(key)!=(number,True):
            state='Drive Not Available'
        else:
            state='Enabled'
        result[intent]=describe(key,title,number,state,category)
    for n,drive in sorted(reserved.items(),key=lambda item:int(item[0])):
        model=drive['model']
        if model=='Other':
            continue
        title= model if model=='Physical Hard Drive' else 'Physical '+model
        if drive.get('name'):
            title+=' · '+drive['name']
        state='Access restricted' if locked else 'Assigned, connection unverified'
        result['physical-'+n]=describe(None,title,int(n),state)
    result['general-storage']=dict(label='General Compatibility',state='Review all drive assignments',ready=True)
    return result


def suggestions(settings, usage, drives, profiles=None):
    """A missing target means preserve the current choice. Never derive a write from prose."""
    board, cart, routes = settings[BOARD],settings[CART],settings[ADDRESS]
    picks = {}

    def offer(category,key,value,reason,benefit,kind='Recommended'):
        if not backup.valid(category,key,value):
            raise StorageError('An advice rule does not match the settings catalogue.')
        picks[category,key] = (value,reason,benefit,kind)

    profiles = profiles if profiles is not None else storage_profiles(settings,drives,{})
    profile = profiles.get(usage)
    if profile and not profile['ready']:
        return picks
    if profile or usage in ('everyday','games','tape','music','speaker'):
        offer(BOARD,'Turbo Control','Off','Programs that rely on original machine timing can run incorrectly at higher speeds.',
              'Keep game, music and loading timing predictable.')
    if usage == 'reu':
        offer(CART,'RAM Expansion Unit','Enabled','The chosen program needs a Commodore RAM expansion. Check cartridge and modem mappings first.',
              'Expose REU memory to compatible programs. Save existing expansion data before switching modes.','Hardware dependent')
        if cart['REU Size'] in ('128 KB','256 KB','512 KB'):
            offer(CART,'REU Size','512 KB','The chosen program needs 512 KB. Check any preloaded image and back up memory first.',
                  'Provide the requested capacity without selecting maximum memory.','Hardware dependent')
    if usage == 'games':
        offer(BOARD,'Joystick Swapper','Normal','Use the original port order for standard joystick games.',
              'The physical ports match the game instructions.')
        offer(ADDRESS,'Paddle Override','Disabled','A standard joystick game does not need a forced paddle input.',
              'Avoid overriding the expected input path.')
    if usage == 'mouse':
        offer(BOARD,'Mouse Mode','Mouse','The selected application expects a mouse rather than cursor keys.',
              'Send mouse movement without extra cursor input.')
        offer(BOARD,'Mouse Acceleration','Off','Start with a constant movement rate for precise pointing.',
              'Small movements are more predictable.','Personal preference')
    if usage == 'tape' and board['System Mode'] in ('PAL','NTSC'):
        mode = board['System Mode']
        offer('Tape Settings','Tape Playback Rate',{'PAL':'0.98 MHz (PAL)','NTSC':'1.02 MHz (NTSC)'}[mode],
              'Match the reported machine timing for tapes made for this video region.',
              'Reduce loading errors due to mismatched playback timing.','Hardware dependent')
    if usage in ('everyday','hard') and settings[SOFT]['IEC Drive']=='Enabled':
        offer(SOFT,'Log Every Operation','Disabled','Continuous drive logging is useful for debugging.',
              'Reduce logging during normal use. Keep it on when troubleshooting.')
    if profile:
        if usage in STORAGE:
            number = profile['number']
            title = STORAGE[usage][2]
            offer(CART,'DMA Load Mimics ID:',number,
                  f'{title} is active as Drive {number}. Use this only for programs that load additional files from that drive after a DMA load.',
                  f'Follow-up loads can find Drive {number}. This changes the default for all DMA loads. Review it again before loading from a different drive.',
                  'Hardware dependent')
            if usage in ('disk','disk-b'):
                offer(profile['category'],'Leave Menu on Mount','No','Stay in the menu to check the selected image.',
                      'Review the disk before returning to the program. You must close the menu yourself.','Personal preference')
        return picks
    if usage=='music' and board['Digital Video Mode']=='DVI':
        offer(BOARD,'Digital Video Mode','HDMI','DVI can suppress sound through a monitor. Check that your display accepts HDMI.',
              'Carry sound over a compatible HDMI connection.','Hardware dependent')

    for i in (1,2):
        socket = f'SID Socket {i}'
        fields = {k:dict(current=v,readOnly=True) for k,v in settings[SOCKETS].items()}
        defaults = sid_defaults(fields,i)
        if defaults:
            for key,value in defaults['wanted'].items():
                offer(SOCKETS,key,value,'The firmware reports a '+defaults['model']+' in this socket. Review the physical components separately.',
                      'Use the model-specific analogue filter configuration.','Hardware dependent')
        bank = f'UltiSID {i}'
        curve = settings[VIRTUAL][bank+' Filter Curve']
        if (usage=='virtual' and curve and curve[:4] in ('6581','8580')
                and routes[bank+' Address'] not in (None,'Unmapped')):
            offer(VIRTUAL,bank+' Combined Waveforms',curve[:4],'The mapped bank uses the '+curve+' filter curve.',
                  'Keep combined waveforms in the same emulated family. Preserve a deliberate custom mix if preferred.','Hardware dependent')
    owners, uncertain = sid_routes(settings)
    primary = owners.get('$D400',[])
    if usage in ('music','speaker') and not uncertain and not owners:
        candidates = [i for i in (1,2) if settings[SOCKETS][f'SID Socket {i}']=='Enabled']
        if len(candidates)==1 and routes[f'SID Socket {candidates[0]} Address']=='Unmapped':
            offer(ADDRESS,f'SID Socket {candidates[0]} Address','$D400',
                  'One identified physical chip is enabled but unmapped. No other reported source uses the common SID address.',
                  'Review the SID Settings address map for music software. Preserve intentional custom routing.','Hardware dependent')
    if usage in ('music','speaker') and not uncertain and len(primary)==1:
        category = AUDIO if usage=='music' else SPEAKER
        source = primary[0]
        output = settings[category]
        if usage=='speaker' and output['Speaker Enable']=='Disabled':
            offer(SPEAKER,'Speaker Enable','Enabled','The chosen listening path is disabled. Check all speaker levels before enabling it.',
                  'Route sound to the built-in speaker.','Hardware dependent')
        if usage=='speaker' or board['Digital Video Mode'] in ('Auto','HDMI'):
            keys = ['Vol '+source] + (['Vol Master'] if usage=='music' else [])
            for key in keys:
                if output[key] == 'OFF':
                    offer(category,key,'-24 dB',source+' is the only identified source mapped at $D400. This output is muted.',
                          'Start at a reduced level. Review the other buses and listening volume before unmuting.','Hardware dependent')
            if usage=='music' and len(owners)==1 and source.startswith('Socket'):
                offer(AUDIO,'Pan '+source,'Center','One physical chip supplies the primary sound.',
                      'Hear the primary chip on both sides for mono listening.','Personal preference')
    if usage=='print' and settings[PRINTER]['IEC printer']=='Enabled':
        for (category,key),value in LABELS.items():
            offer(category,key,value,'You selected standard printer pagination. This value appears in the firmware field label.',
                  'Return to a known page layout. Check the printer driver and finish active jobs first.','Verified factory default')
    if usage=='development':
        offer(UI,'Filename overflow squeeze','Middle','Long source files often differ by their extension or prefix.',
              'Keep both ends of long filenames visible in the native menu.','Personal preference')
    if usage=='everyday' and not uncertain and len(owners)==1 and len(primary)==1:
        offer(ADDRESS,'Auto Address Mirroring','Enabled','There is one mapped source at $D400. Older programs can write to aliases.',
              'Support programs that use alternate addresses for the same SID.','Hardware dependent')
    if usage in ('everyday','development') and settings[UI]['Auto Save Config']=='Yes':
        offer(UI,'Auto Save Config','Ask','Automatic persistence can retain temporary experiments.',
              'Review native saves before they become permanent.','Hardware dependent')
    for key in ('Web Remote Control Service','FTP File Service') if usage=='network' else ():
        offer(NETWORK,key,'Enabled','Manager uses this service on a trusted local network.',
              'Keep '+('settings accessible.' if key.startswith('Web') else 'file transfer available.'),'Hardware dependent')
    offer(NETWORK,'Telnet Remote Menu Service','Disabled','Remote text-menu access is optional. Confirm nobody relies on it before disabling.',
          'Reduce unnecessary remote access.','Hardware dependent')
    if settings['Modem Settings']['ACIA (6551) Mapping'] in ('DF00/IRQ','DF00/NMI','DF80/IRQ','DF80/NMI'):
        address = settings['Modem Settings']['ACIA (6551) Mapping'][:4]
        key, label = ACIA_EXPANSION_CONFLICTS[address]
        if cart[key]=='Enabled':
            offer('Modem Settings','ACIA (6551) Mapping','Off',label+' is mapped over the modem at $'+address+'. End calls before changing it.',
                  'Prevent two devices responding to the same address.','Hardware dependent')
    return picks


def read_drives(request):
    try:
        groups = request('GET','/v1/drives','drive availability').get('drives',[])
        return {('softiec' if k=='IEC Drive' else k):(v['bus_id'],v['enabled'])
                for group in groups for k,v in group.items()
                if type(v.get('bus_id')) is int and type(v.get('enabled')) is bool}
    except (StorageError,OSError,AttributeError,TypeError):
        return {}


def default_evidence(c,k,field,qualified):
    if (c,k) in STATUS:
        return 'Fixed or detected value. No reset applies.'
    value = field.get('default')
    if qualified and backup.valid(c,k,value):
        return f'Firmware-reported default · {value}'
    if (c,k) in LABELS and qualified:
        return f'Verified factory default · {LABELS[c,k]} (firmware label)'
    if (c,k) in GUIDE:
        value,page = GUIDE[c,k]
        return f'64C guide p{page} lists {value}. Not verified for this board.'
    return 'Factory default unverified.'


def advice(request, version, usage, *, compare=False, reserved=None, locked=False):
    if not isinstance(usage,str):
        raise StorageError('Choose a supported use for the machine.')
    live, metadata = backup.inventory(request,version,'Before change')
    # One drive report for both the rules and the Phase 3 mounted-media check.
    # The write transaction still uses the original transport for all fresh checks.
    try:
        report = request('GET','/v1/drives','drive availability')
    except (StorageError,OSError):
        report = {}

    def observed(method,path,*args,**kwargs):
        if method != 'GET' or path != '/v1/drives':
            raise StorageError('Unexpected comparison read.')
        return report if isinstance(report,dict) else {}

    drives = read_drives(observed)
    profiles = storage_profiles(live['settings'],drives,reserved or {},locked)
    usages = {**USAGES, **{k:v['label'] for k,v in profiles.items()}}
    if usage not in usages:
        raise StorageError('This drive assignment is no longer available. Refresh Drives and choose a profile.')
    public = network_state(request)
    def evaluate(intent):
        return build_plan(live,metadata,drives,public,observed,intent,profiles)

    plan = evaluate(usage)
    plan.update(usages=usages,storageProfiles=profiles)
    if compare:
        # Comparisons carry no tokens or write permissions. Indexes refer to catalogue order.
        plan['alternatives'] = {}
        for intent in usages:
            if intent == usage:
                continue
            other = evaluate(intent)
            plan['alternatives'][intent] = {
                index: {key: row[key] for key in ('proposed','outcome','why','benefit')}
                for index,row in enumerate(other['rows'])
                if row['proposed'] is not None or plan['rows'][index]['proposed'] is not None
            }
    return live,plan


def build_plan(live,metadata,drives,public,request,usage,profiles=None):
    readings = live['settings']
    picks = suggestions(readings,usage,drives,profiles)
    proposed = deepcopy(live)
    for (c,k),(value,*_) in picks.items():
        if readings[c][k] is not None:
            proposed['settings'][c][k] = value
    comparison = backup.comparison(proposed,live,metadata,request)
    current = comparison['current']
    qualified = (current['product'],current['firmware'],current['api']) == (
        'C64 Ultimate',backup.FIRMWARE_VERSION,backup.API_VERSION)
    owners, uncertain = sid_routes(readings)
    rows = comparison['rows']
    for row in rows:
        c,k = row['category'],row['key']
        purpose, tip, needs, conflicts = NOTES[c,k]
        pair = (c,k)
        row['current'] = value = public.get(pair,row['current'])
        choice = picks.get(pair)
        preference = (c in (AUDIO,SPEAKER,VIRTUAL,UI,'LED Strip Settings','Keyboard Lighting')
                      or k in ('HDMI Scan lines','Mouse Sensitivity','Mouse Wheel Direction','TimeZone'))
        kind = 'Personal preference' if preference else 'Hardware dependent'
        target = None
        benefit = 'Preserve your existing preference.' if preference else 'Avoid changing a working setup without confirming its requirements.'
        reason = tip
        if choice and qualified:
            target, reason, benefit, kind = choice
        field = metadata.get(pair,{})
        if (target is not None and target!=value and
                (isinstance(field.get('values'),list) and target not in field['values']
                 or type(target) is int and type(field.get('min')) is int and type(field.get('max')) is int
                 and not field['min'] <= target <= field['max'])):
            kind = 'Unknown or unsupported'
            reason = 'This firmware does not offer the proposed choice. Keep your current setting.'
            benefit = 'Avoid using a value outside the reported options.'
            target = None
        if value is None:
            kind = 'Unknown or unsupported'
            target = None
            reason = ('This value is private or outside backup coverage. ' if row['status']=='Excluded'
                      else 'No supported reading was returned. ')+tip
        elif not qualified:
            kind = 'Unknown or unsupported'
            reason = 'The reported board or firmware is outside the verified catalogue. '+tip
        elif pair in STATUS:
            reason = 'This is a status reading. '+tip
        if c==ADDRESS and k.endswith(' Address') and value and any(
                len(v)>1 and k.removesuffix(' Address').replace('SID Socket','Socket').replace('UltiSID','UltiSid') in v
                for v in owners.values()):
            conflicts = 'Shared address. Multiple chips can receive the same writes. This may be intentional. '+conflicts
        if c in (SPEAKER,AUDIO) and k.startswith('Vol ') and value=='OFF' and (uncertain or len(owners.get('$D400',[]))!=1):
            conflicts = 'Confirm a unique, active sound source before unmuting. '+conflicts
            if usage in ('music','speaker') and qualified:
                reason = 'Review the address map under SID Settings. The main SID address ($D400) has no single confirmed source.'
        if c==CART and k=='REU Size' and readings[CART]['RAM Expansion Unit']=='Disabled':
            needs = 'The memory expansion is disabled. Changing size alone will not activate it. '+needs
        if c in backup.DRIVES and k=='Drive Bus ID' and sum(v==(value,True) for v in drives.values())>1:
            conflicts = 'Enabled devices share this number. Review assignments in Drives. '+conflicts
        if usage in (profiles or {}):
            target_profile=profiles[usage]
            if c==CART and k in ('Kernal ROM','Cartridge','Cartridge Preference'):
                needs='Check which KERNAL and cartridge your program or fast loader requires. '
                reason='Manager cannot infer the required ROM or cartridge from the drive number.'
                benefit='Keep your working configuration. Changing these can affect other programs and may require a reset.'
            if c==CART and k=='DMA Load Mimics ID:':
                needs='Check the actual drive number and keep the program files together on the selected drive. '+needs
                if target_profile.get('conflict'):
                    conflicts='Resolve the shared drive number in Drives first. Physical assignments stay reserved even while disconnected.'
                if not target_profile['ready']:
                    reason=target_profile['state']+'. Check power, connections and the drive number before using this device.'
        row['eligible'] = bool(row['eligible'] and target is not None and qualified)
        matched = target is not None and target==value
        outcome = ('Unknown' if kind=='Unknown or unsupported' else 'Already correct' if matched else
                   'Suggested change' if row['eligible'] else 'Manual review' if target is not None else
                   'Reported only' if pair in STATUS else 'Keep current')
        scope = ('Temporary session change. No flash save or reboot.' if row['eligible'] else
                 'No write here. Review persistence in the dedicated controls.' if outcome=='Manual review'
                 else 'No change. Existing save policy continues.')
        row.update(proposed=target,kind=kind,outcome=outcome,purpose=purpose,why=reason,benefit=benefit,
                   needs=needs,conflicts=conflicts,scope=scope,
                   factory=default_evidence(c,k,metadata.get(pair,{}),qualified))
    # The timestamp changes on every read. Bind stable evidence, intent and available choices instead.
    blocked = comparison['blocked']
    context = [usage, {k:current[k] for k in ('model','product','machine','api','firmware','sids')},drives,rows,profiles if usage in (profiles or {}) else None]
    token = None if blocked else hmac.digest(backup.SECRET,backup.digest(context).encode(),'sha256').hex()
    return dict(rows=rows,token=token,blocked=blocked,usage=usage,device=current,usages=USAGES)


def command(action, args, request, archive, version, volumes, *, reserved=None, locked=False):
    apply = action == 'recommendations-apply'
    keys = {'usage','selected','confirmed','token'} if apply else {'usage'}
    if not isinstance(args,dict) or set(args)!=keys or action not in ('recommendations-review','recommendations-apply'):
        raise StorageError('Invalid recommendation request.')
    if apply and args['confirmed'] is not True:
        raise StorageError('Confirm the selected settings first.')
    before, plan = advice(request,version,args['usage'],compare=not apply,reserved=reserved,locked=locked)
    if not apply:
        plan['storage'] = assess(2,'selected',request,volumes)['rows']
        return plan
    if not plan['token'] or args['token']!=plan['token']:
        raise StorageError(plan['blocked'] or 'Configuration or intended use changed. Refresh the recommendations.')
    selection = args['selected']
    if (not isinstance(selection,list) or not selection or len(selection)>len(plan['rows'])
            or any(not isinstance(i,list) or len(i)!=2 or not all(isinstance(s,str) for s in i) for i in selection)):
        raise StorageError('Select eligible recommendations.')
    selected = {tuple(i) for i in selection}
    rows = [row for row in plan['rows'] if row['eligible'] and (row['category'],row['key']) in selected]
    if len(rows)!=len(selection):
        raise StorageError('Selection contains duplicate or ineligible settings. Refresh and review.')
    plan['rows'] = rows
    return backup.restore(request,archive,before,plan,dict(confirmed=True,token=args['token'],
                         categories=list(dict.fromkeys(row['category'] for row in rows))))
