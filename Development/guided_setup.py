# SPDX-License-Identifier: GPL-2.0-or-later
"""Read-only, section-scoped checks. No general-purpose routes or client-selected fields."""
from ftplib import Error as FTPError
from urllib.parse import quote

from configurations import ACIA_EXPANSION_CONFLICTS, ACIA_MAPPINGS, QUALIFIED_REVIEW_FIELDS, sid_defaults
from live_fs import StorageError
from settings_catalogue import API_VERSION, FIRMWARE_VERSION
from sid_profiles import expand

BOARD = 'U64 Specific Settings'
CART = 'C64 and Cartridge Settings'
SOCKETS = 'SID Sockets Configuration'
ADDRESS = 'SID Addressing'
NETWORK = 'Network Settings'
AVAILABLE_ERRORS = (StorageError, FTPError, OSError, EOFError)


def clean(value):
    if type(value) is int or (isinstance(value, str) and value.strip() and value.isprintable() and len(value) <= 120):
        return value
    return None


def assess(step, host, request, volumes):
    if type(step) is not int or not 1 <= step <= 9:
        raise StorageError('Choose a Guided Setup section.')
    rows = []
    result = {'step': step, 'host': host, 'rows': rows}

    def add(level, title, finding, action):
        rows.append(dict(level=level, title=title, finding=finding, action=action))

    def get(path):
        try:
            report = request('GET', path, 'Guided Setup', timeout=3)
            return report if isinstance(report, dict) else {}
        except AVAILABLE_ERRORS:
            return {}

    def config(category, key=None):
        report = get('/v1/configs/' + quote(category, safe='') + '/' + (quote(key, safe='') if key else '*'))
        data = report.get(category)
        if not isinstance(data, dict):
            return {}
        values = {}
        for name, field in data.items():
            if not isinstance(field, dict):
                continue
            value = clean(field.get('current'))
            choices = field.get('values')
            if choices is not None and (not isinstance(choices, list) or value not in choices):
                continue
            values[name] = value
        return values

    def show(value):
        return str(value) if value is not None else 'unknown'

    def configured(title, pairs, advice, review=False):
        detail = ' · '.join(f'{label} {show(value)}' for label,value in pairs)
        level = 'attention' if review else 'unknown' if any(v is None for _,v in pairs) else 'ready'
        add(level, title, detail, advice)

    if not host:
        add('unknown', 'Connection', 'No target address is configured.',
            'Open 64U Manager Settings and check the C64U IP address.')
    elif step == 1:
        info = get('/v1/info')
        product = clean(info.get('product'))
        model = config(BOARD, 'C64U Model').get('C64U Model')
        firmware = clean(info.get('firmware_version'))
        api = clean(get('/v1/version').get('version'))
        identified = product or model
        add('ready' if identified else 'unknown', 'Detected machine',
            f'{host} · {show(product)} · Model {show(model)}',
            'Compare this identity with About.' if identified else
            'Check the IP address, local network and Web Remote Control Service on the machine.')
        reference = firmware == FIRMWARE_VERSION and api == API_VERSION
        configured('Firmware identification', [('Firmware',firmware),('API',api)],
                   f'Matches the {FIRMWARE_VERSION} settings catalogue. Confirm the board model separately.' if reference else
                   f'The catalogue covers firmware {FIRMWARE_VERSION} with API {API_VERSION}. Check the manual for your version.',
                   bool(firmware and api and not reference))
    elif step == 2:
        try:
            names = [v for v in volumes() if isinstance(v,str) and clean(v)]
        except AVAILABLE_ERRORS:
            names = None
        if not names:
            add('unknown', 'Available volumes', 'The storage list is unavailable or empty.',
                'Check the FTP File Service and storage in the native menu. Media may still be connected.')
        else:
            add('ready', 'Detected volumes', ' · '.join(names),
                'The root listing succeeded. Check the intended folder in File Manager. Write access was not tested.')
            sd = any(n.casefold() == 'sd' for n in names)
            add('ready' if sd else 'unknown', 'Profile storage',
                'The SD volume is listed.' if sd else 'Manager could not identify the SD volume.',
                'Profiles use /SD/64U-Manager/Profiles/. Keep independent copies of important files.')
    elif step == 3:
        drives = {}
        groups = get('/v1/drives').get('drives')
        for group in groups if isinstance(groups,list) else []:
            if isinstance(group,dict):
                drives.update({k:v for k,v in group.items() if isinstance(v,dict)})
        active = {}
        result["assignedIds"] = []
        for key,title in [('a','Drive A'), ('b','Drive B'), ('softiec','Virtual hard drive')]:
            item = drives.get(key, drives.get('IEC Drive', {}) if key == 'softiec' else {})
            number, enabled = item.get('bus_id'), item.get('enabled')
            if type(number) is not int or not 0 <= number <= 30 or type(enabled) is not bool:
                add('unknown',title,'Drive status was not reported completely.',
                    'Open Drives and refresh before assigning a device number.')
                continue
            result["assignedIds"].append(number)
            if enabled:
                active.setdefault(number,[]).append(title)
            description = clean(item.get('type')) or ('SoftIEC' if key == 'softiec' else 'Virtual floppy')
            add('ready',title,f'{description} · Drive {number} · {"Enabled" if enabled else "Disabled"}',
                'Use the number expected by your program. Check mounted media in Drives.' if enabled else
                'Leave disabled if this drive is unused.')
        printer = config('Printer Settings')
        if printer.get('IEC printer') == 'Enabled' and type(printer.get('Bus ID')) is int and 0 <= printer['Bus ID'] <= 30:
            active.setdefault(printer['Bus ID'],[]).append('Printer')
        result['activeIds'] = list(active)
        for number, names in active.items():
            if len(names) > 1:
                add('problem','Device number conflict',f'Drive {number} is enabled for '+' and '.join(names)+'.',
                    'Assign different numbers in Drives or Print Manager after checking physical devices.')
    elif step == 4:
        board = config(BOARD)
        configured('Configured display', [('System',board.get('System Mode')),('Output',board.get('Digital Video Mode')),
                   ('Resolution',board.get('HDMI Scan Resolution'))],
                   'Match the monitor and program. Keep a working cable and the previous video mode available.')
        dvi = str(board.get('Digital Video Mode')).startswith('DVI')
        configured('Picture and sound', [('Scan lines',board.get('HDMI Scan lines')),('Digital mode',board.get('Digital Video Mode'))],
                   'DVI can suppress HDMI sound. Use HDMI for monitor audio if supported.' if dvi else
                   'Check the actual image and speakers separately. Scan lines are a visual preference.',dvi)
    elif step == 5:
        audio(config, add, configured, show)
    elif step == 6:
        board = config(BOARD)
        configured('Joystick and mouse', [('Port mapping',board.get('Joystick Swapper')),('Mouse mode',board.get('Mouse Mode')),
                   ('Sensitivity',board.get('Mouse Sensitivity'))],
                   'Check the game’s expected port before changing swap or sensitivity.')
        configured('Paddles and menu', [('Paddle override',config(ADDRESS).get('Paddle Override')),
                   ('Menu mouse',board.get('Menu Mouse Navigation'))],
                   'Match the input mode to the attached controller and the program.')
        add('unknown','Physical controls','Keyboard contacts, joysticks, mouse and paddles have no functional evidence here.',
            'Check the physical connections. Hardware Tests is separate and starts only by user action.')
    elif step == 7:
        cart = config(CART)
        configured('Expansion memory', [('REU',cart.get('RAM Expansion Unit')),('Size',cart.get('REU Size')),
                   ('Preload',cart.get('REU Preload'))],
                   'Enable only for software that uses extra memory. Back up REU contents before changing size or preload.')
        mapping = config('Modem Settings','ACIA (6551) Mapping').get('ACIA (6551) Mapping')
        configured('Expansion interfaces', [('Command interface',cart.get('Command Interface')),
                   ('Ultimate Audio',cart.get('Map Ultimate Audio $DF20-DFFF')),('Modem',mapping)],
                   'Check cartridge address requirements before enabling another interface.')
        for address,(key,label) in ACIA_EXPANSION_CONFLICTS.items():
            if mapping in ACIA_MAPPINGS and mapping.startswith(address+'/') and cart.get(key) == 'Enabled':
                add('problem','Expansion address conflict',f'{label} and the modem both use ${address}.',
                    'Review Modem Settings and the expansion mapping. Move or disable an unused function.')
        add('unknown','External hardware','Settings cannot identify every cartridge or user-port accessory.',
            'Check labels and power requirements locally before changing bus or power settings.')
    elif step == 8:
        board,cart = config(BOARD),config(CART)
        turbo = board.get('Turbo Control')
        speed = board.get('CPU Speed')
        if str(speed).strip().isdigit():
            speed = str(speed).strip() + ' MHz'
        configured('Processor timing', [('Turbo',turbo),('CPU speed option',speed)],
                   'Keep Turbo off for timing-sensitive games. Use acceleration only with compatible software.',
                   turbo not in (None,'Off'))
        configured('Loading and reset', [('DMA drive number',cart.get('DMA Load Mimics ID:')),
                   ('Fast Reset',cart.get('Fast Reset')),('Burst patch',board.get('Burst Mode Patch'))],
                   'Match the drive expected by the loader. Check ROM compatibility before using reset or speed patches.',
                   cart.get('Fast Reset') == 'Enabled' or board.get('Burst Mode Patch') not in (None,'Off'))
        configured('Configuration persistence',[('Auto Save Config',config('User Interface Settings').get('Auto Save Config'))],
                   'Review the native save policy before trying temporary changes. Keep a separate record of custom values.')
    else:
        for key, purpose in [('Web Remote Control Service','Manager needs the web API to read settings.'),
                             ('FTP File Service','File Manager uses FTP to list storage.'),
                             ('Telnet Remote Menu Service','Keep remote menu access off unless you need it.')]:
            value = config(NETWORK,key).get(key)
            telnet = key.startswith('Telnet')
            level = 'unknown' if value not in ('Enabled','Disabled') else (
                'attention' if value == ('Enabled' if telnet else 'Disabled') else 'ready')
            hint = ' Leave it disabled if unused.' if key == 'FTP File Service' and value == 'Disabled' else ''
            add(level,key,'Configured '+show(value),purpose+hint+' Review services in the native menu on a trusted network.')
        configured('Network addressing',[(label,config(category,'Use DHCP').get('Use DHCP'))
                   for label,category in [('Ethernet DHCP','Ethernet Settings'),('Wi-Fi DHCP','WiFi settings')]],
                   'The address policy does not identify the active link. Keep a working local route before making changes.')
    return result


def audio(config, add, configured, show):
    sockets, routes, mixer = config(SOCKETS), config(ADDRESS), config('Audio Mixer')
    virtual = config('UltiSID Configuration')
    speaker = config('Speaker Mixer').get('Speaker Enable')
    master = mixer.get('Vol Master')
    configured('Output mixer',[('Master',master),('Speaker',speaker),('Mirroring',routes.get('Auto Address Mirroring'))],
               'Review Audio & Speaker Mixer if sound is missing. The built-in speaker uses a separate mix.',master == 'OFF')
    used = set()
    for physical in (True, False):
        for index in (1,2):
            name = ('SID Socket ' if physical else 'UltiSID ')+str(index)
            addr = routes.get(name+' Address')
            volume = mixer.get('Vol '+name.replace('SID Socket','Socket').replace('UltiSID','UltiSid'))
            enabled = sockets.get(name) if physical else 'Enabled'
            model = sockets.get('SID Detected Socket '+str(index)) if physical else 'FPGA bank'
            split_key = 'Ext DualSID Range Split' if physical else 'UltiSID Range Split'
            split = routes.get(split_key)
            curve = virtual.get(name+' Filter Curve')
            detail = (f'Detected {show(model)} · {show(enabled)} · {show(addr)} · Volume {show(volume)}' if physical else
                      f'Configured {show(addr)} · Split {show(split)} · Filter {show(curve)} · Volume {show(volume)}')
            if physical and model not in ('6581','8580'):
                identity = 'No chip identified' if model in (None, 'None') else f'Reported {model} · No validated preset'
                add('unknown',name,f'{identity} · {show(enabled)} · {show(addr)}',
                    'Check the installed chip locally. Leave socket power and components unchanged.')
                continue
            notes = []
            unknown = (enabled not in ('Disabled','Enabled') or volume is None or
                       split not in QUALIFIED_REVIEW_FIELDS['sid-addressing'][split_key] or
                       addr not in QUALIFIED_REVIEW_FIELDS['sid-addressing'][name+' Address'])
            if physical:
                fields = {k:{'current':v,'readOnly':True} for k,v in sockets.items()}
                defaults = sid_defaults(fields,index)
                caps, resistor = defaults['current'].values()
                detail += f' · {show(caps)} · 1K {show(resistor)}'
                unknown |= None in defaults['current'].values()
                if None not in defaults['current'].values() and defaults['different']:
                    caps, resistor = defaults['wanted'].values()
                    notes.append(f'Review the custom values. The {model} recommendation is {caps} and 1K {resistor}.')
            elif not curve:
                unknown = True
            if enabled == 'Enabled' and addr and addr != 'Unmapped':
                blocks = set(expand(addr,split)) if isinstance(addr,str) and isinstance(split,str) else set()
                if used & blocks:
                    notes.append('Shared addresses can be intentional. Check routing for independent playback.')
                used.update(blocks)
                if volume == 'OFF':
                    notes.append('The main mix mutes this source. Check its volume before listening.')
                if physical and split != 'Off':
                    unknown = True
                    notes.append('Check the external split against the installed hardware.')
            elif physical and enabled == 'Enabled' and addr == 'Unmapped':
                notes.append('This enabled chip has no base address. Review the intended layout.')
            level = 'attention' if notes else 'unknown' if unknown else 'ready'
            add(level,name,detail,' '.join(notes) or ('Review missing details in SID Settings.' if unknown else
                'Review the intended addresses in SID Settings. Playback remains unverified.'))
