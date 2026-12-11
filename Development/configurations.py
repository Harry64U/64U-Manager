# SPDX-License-Identifier: CC0-1.0
"""Read and apply the configuration groups qualified for the Manager editor."""
from ipaddress import IPv4Address
import re
from urllib.parse import quote, urlencode

from live_fs import StorageError
from rom_switch import KERNAL_CATEGORY, FAST_RESET_VALUES, change_fast_reset, fast_reset_state, kernal_image

VOLUME_SOURCES = ('UltiSid 1', 'UltiSid 2', 'Socket 1', 'Socket 2', 'Sampler L', 'Sampler R',
                  'Drive 1', 'Drive 2', 'Tape Read', 'Tape Write')
VOLUME_FIELDS = tuple('Vol ' + name for name in VOLUME_SOURCES)
PAN_FIELDS = tuple('Pan ' + name.replace('UltiSid', 'UltiSID') for name in VOLUME_SOURCES)
LIGHT_FIELDS = ('LedStrip Mode', 'LedStrip Auto SID Mode', 'LedStrip Pattern', 'LedStrip SID Select',
                'Strip Intensity', 'Fixed Color', 'Color tint')
JOYSTICK_CATEGORY = 'U64 Specific Settings'
JOYSTICK_SETTING = 'Joystick Swapper'
JOYSTICK_MODES = ('Normal', 'Swapped', 'WASD Port 2', 'WASD Port 1')

GROUPS = {
    'audio': ('Audio Mixer', ('Vol Master', *VOLUME_FIELDS, *PAN_FIELDS)),
    'speaker': ('Speaker Mixer', ('Speaker Enable', *VOLUME_FIELDS)),
    'input': (JOYSTICK_CATEGORY, ('Mouse Mode', 'Mouse Sensitivity', 'Mouse Acceleration',
              'Mouse Wheel Sensitivity', 'Mouse Wheel Direction', 'Menu Mouse Navigation')),
    'led': ('LED Strip Settings', LIGHT_FIELDS),
    'keyboard': ('Keyboard Lighting', LIGHT_FIELDS),
}
NUMBER_FIELDS = {'Mouse Sensitivity', 'Mouse Wheel Sensitivity', 'Strip Intensity'}

REVIEW_GROUPS = {
    'sid-sockets': ('SID Sockets Configuration', ('SID Socket 1', 'SID Socket 2', 'SID Detected Socket 1', 'SID Detected Socket 2',
        'SID Socket 1 1K Ohm Resistor', 'SID Socket 2 1K Ohm Resistor', 'SID Socket 1 Capacitors',
        'SID Socket 2 Capacitors')),
    'ultisid': ('UltiSID Configuration', ('UltiSID 1 Filter Curve', 'UltiSID 2 Filter Curve', 'UltiSID 1 Filter Resonance',
        'UltiSID 2 Filter Resonance', 'UltiSID 1 Combined Waveforms', 'UltiSID 2 Combined Waveforms',
        'UltiSID 1 Digis Level', 'UltiSID 2 Digis Level')),
    'sid-addressing': ('SID Addressing', ('SID Socket 1 Address', 'SID Socket 2 Address', 'Ext DualSID Range Split', 'UltiSID 1 Address',
        'UltiSID 2 Address', 'UltiSID Range Split', 'Auto Address Mirroring')),
    'sid-player': ('U64 Specific Settings', ('SID Player Autoconfig', 'Allow Autoconfig uses UltiSid')),
    'video-output': ('U64 Specific Settings', ('HDMI Scan Resolution', 'Palette Definition', 'Adjust Color Clock', 'Analog Video Mode',
        'Digital Video Mode', 'HDMI Scan lines')),
    'cpu': ('U64 Specific Settings', ('Turbo Control', 'CPU Speed', 'Badline Timing', 'SuperCPU Detect (D0BC)')),
    'hardware': ('U64 Specific Settings', ('UserPort Power Enable',
        'Power On After Power Loss', 'Wake On Wi-Fi')),
    'system-bus': ('U64 Specific Settings', ('Serial Bus Mode', 'SpeedDOS Parallel Cable', 'Burst Mode Patch')),
    'cartridge': ('C64 and Cartridge Settings', ('Cartridge', 'Cartridge Preference', 'Bus Operation Mode', 'Bus Sharing - ROMs',
        'Bus Sharing - I/O1', 'Bus Sharing - I/O2', 'Bus Sharing - Interrupts', 'Map Ultimate Audio $DF20-DFFF')),
    'rom-extras': ('C64 and Cartridge Settings', ('Basic ROM', 'Char ROM')),
    'reu-preload': ('C64 and Cartridge Settings', ('REU Preload', 'REU Preload Image', 'REU Preload Offset')),
    'drive-a-options': ('Drive A Settings', ('Extra RAM', 'Disk swap delay', 'Resets when C64 resets', 'Freezes in menu',
        'GCR Save Align Tracks', 'Leave Menu on Mount', 'D64 Geos Copy Protection', 'Track Twist')),
    'drive-b-options': ('Drive B Settings', ('Extra RAM', 'Disk swap delay', 'Resets when C64 resets', 'Freezes in menu',
        'GCR Save Align Tracks', 'Leave Menu on Mount', 'D64 Geos Copy Protection', 'Track Twist')),
    'iec-diagnostics': ('SoftIEC Drive Settings', ('Log Every Operation',)),
    'network': ('Network Settings', ('Host Name', 'Unique ID', 'Ultimate Ident Service', 'Ultimate DMA Service',
        'Telnet Remote Menu Service', 'FTP File Service', 'Web Remote Control Service',
        'SNTP Enable', 'TimeZone', 'Time Server 1', 'Time Server 2',
        'Time Server 3')),
    'ethernet': ('Ethernet Settings', ('Use DHCP', 'Static IP', 'Static Netmask', 'Static Gateway', 'Static DNS')),
    'wifi': ('WiFi settings', ('Use DHCP', 'Static IP', 'Static Netmask', 'Static Gateway', 'Static DNS')),
    'streams': ('Data Streams', ('Stream VIC to', 'Stream Audio to', 'Stream Debug to', 'Debug Stream Mode')),
    'modem': ('Modem Settings', ('Modem Interface', 'ACIA (6551) Mapping', 'Hardware Mode', 'Listening Port',
        'Do RING sequence (incoming)', 'Drop connection on DTR low', 'RTS Handshake (Rx)', 'CTS Behavior',
        'DCD Behavior', 'DSR Behavior', 'Automatic Rx Pushback', 'Modem Offline Text',
        'Modem Connect Text', 'Modem Busy Text', 'Set Socket Opt TCP_NODELAY', 'Loop Delay')),
    'native-menu': ('User Interface Settings', ('Interface Type', 'Navigation Style', 'Color Scheme', 'Auto Save Config',
        'Ulticopy Uses disk name', 'Filename overflow squeeze', 'Temp Auto Cleanup', 'Temp Subfolders')),
}
# Editable values or bounds observed during physical write/read/restore qualification.
DRIVE_QUALIFICATION = {
    'Extra RAM': ('Disabled', 'Enabled'),
    'Disk swap delay': (1, 10),
    'Resets when C64 resets': ('No', 'Yes'),
    'Freezes in menu': ('No', 'Yes'),
    'GCR Save Align Tracks': ('No', 'Yes'),
    'Leave Menu on Mount': ('No', 'Yes'),
    'D64 Geos Copy Protection': ('none', 'Gaps', 'Track 36', 'Both'),
    'Track Twist': (0, 40),
}
LED_ROUTE_CHOICES = (
    'On', 'Off', 'Drive A Pwr', 'DrvAPwr + DrvBPwr', 'Drive A Act', 'DrvAAct + DrvBAct',
    'DrvAPwr ^ DrvAAct', 'USB Activity', 'Any Activity', '!(DrvAAct)', '!(DrvAAct+DrvBAct)',
    '!(USB Act)', '!(Any Act)', 'IRQ Line', '!(IRQ Line)', 'Drive B Act',
)
TIME_ZONE_CHOICES = ('US Baker Island', 'America Samoa', 'Hawaii', 'French Polynesia', 'Aleutian Islands',
    'Marquesas Islands', 'Alaska', 'Gambier Islands', 'Los Angeles', 'Pitcairn Islands',
    'Denver, Colorado', 'Phoenix, Arizona', 'Chicago, Illinois', 'Mexico, C. America',
    'Easter Island', 'New York', 'Colombia, Peru', 'Cuba', 'Venezuela, Caribbean',
    'Atlantic Canada', 'Chile', 'Newfoundland', 'Argentina', 'St Pierre, Miquelon', 'Greenland',
    'Fernando de Noronha', 'Cabo Verde', 'Azores', 'Iceland', 'UK', 'Ireland, Portugal',
    'Western Europe', 'West Africa', 'Greece', 'South Africa', 'Eastern Europe', 'Egypt',
    'Israel', 'Lebanon', 'Palestine', 'Moscow, Istanbul', 'Iran', 'Azerbaijan', 'Afghanistan',
    'Pakistan', 'India', 'Nepal', 'Bangladesh', 'Myanmar', 'Indonesia', 'China',
    'Western Australia', 'Eucla, Australia', 'Japan', 'Central Australia', 'Northern Territory',
    'Eastern Australia', 'Queensland', 'Lord Howe Island', 'Solomon Islands', 'Norfolk Island',
    'New Zealand', 'Fiji', 'Chatham Islands', 'Tonga', 'Christmas Island')
TURBO_CONTROL = 'Turbo Control'
TURBO_TUNING_MODES = ('Manual', 'C64U Turbo Registers', 'TurboEnable Bit')

SID_ADDRESSES = ('Unmapped', *(f'${address:04X}' for address in range(0xD400, 0xD800, 0x20)),
                 *(f'${address:04X}' for address in range(0xDE00, 0xE000, 0x20)))

MODEM_PORT = 'Listening Port'
ACIA_MAPPING = 'ACIA (6551) Mapping'
ACIA_MAPPINGS = ('Off', *(f'{address}/{interrupt}' for address in ('DE00', 'DF00', 'DF80')
                          for interrupt in ('IRQ', 'NMI')))
ACIA_EXPANSION_CONFLICTS = {
    'DF00': ('RAM Expansion Unit', 'REU'),
    'DF80': ('Map Ultimate Audio $DF20-DFFF', 'Ultimate Audio mapping'),
}
MODEM_FILES = ('Modem Offline Text', 'Modem Connect Text', 'Modem Busy Text')
MODEM_BINARY = ('Do RING sequence (incoming)', 'Drop connection on DTR low', 'RTS Handshake (Rx)',
                'Automatic Rx Pushback', 'Set Socket Opt TCP_NODELAY')
MODEM_SIGNALS = ('Active (Low)', 'Active when connected', 'Inactive when connected', 'Inactive (High)',
                 'Act. when connecting', 'Inact. when connecting')

QUALIFIED_REVIEW_FIELDS = {
    'hardware': {
        'UserPort Power Enable': ('Enabled', 'Disabled'),
        'Power On After Power Loss': ('Off', 'On', 'Last State'),
        'Wake On Wi-Fi': ('Disabled', 'Enabled'),
    },
    'cartridge': {'Map Ultimate Audio $DF20-DFFF': ('Disabled', 'Enabled')},
    'sid-sockets': {
        'SID Socket 1': ('Disabled', 'Enabled'),
        'SID Socket 2': ('Disabled', 'Enabled'),
        'SID Socket 1 1K Ohm Resistor': ('Off', 'On'),
        'SID Socket 2 1K Ohm Resistor': ('Off', 'On'),
        'SID Socket 1 Capacitors': ('470 pF', '22 nF'),
        'SID Socket 2 Capacitors': ('470 pF', '22 nF'),
    },
    'ultisid': {
        'UltiSID 1 Filter Curve': ('8580 Lo', '8580 Hi', '6581', '6581 Alt', 'U2 Low', 'U2 Mid', 'U2 High'),
        'UltiSID 2 Filter Curve': ('8580 Lo', '8580 Hi', '6581', '6581 Alt', 'U2 Low', 'U2 Mid', 'U2 High'),
        'UltiSID 1 Combined Waveforms': ('6581', '8580'),
        'UltiSID 2 Combined Waveforms': ('6581', '8580'),
        'UltiSID 1 Digis Level': ('Off', 'Low', 'Medium', 'High'),
        'UltiSID 2 Digis Level': ('Off', 'Low', 'Medium', 'High'),
        'UltiSID 1 Filter Resonance': ('Low', 'High'),
        'UltiSID 2 Filter Resonance': ('Low', 'High'),
    },
    'sid-addressing': {
        'SID Socket 1 Address': SID_ADDRESSES,
        'SID Socket 2 Address': SID_ADDRESSES,
        'Ext DualSID Range Split': ('Off', 'A5', 'A6', 'A7', 'A8', 'A9'),
        'UltiSID 1 Address': SID_ADDRESSES,
        'UltiSID 2 Address': SID_ADDRESSES,
        'UltiSID Range Split': ('Off', '1/2 (A5)', '1/2 (A6)', '1/2 (A7)', '1/2 (A8)',
                                '1/4 (A5,A6)', '1/4 (A5,A8)', '1/4 (A7,A8)'),
        'Auto Address Mirroring': ('Disabled', 'Enabled'),
    },
    'sid-player': {
        'SID Player Autoconfig': ('Disabled', 'Enabled'),
        'Allow Autoconfig uses UltiSid': ('No', 'Yes'),
    },
    'video-output': {
        'HDMI Scan Resolution': ('SD (480p/576p)', 'HD (720p)', 'FullHD (1080p)',
                                 'PC 800 x 600', 'PC 1024 x 768', 'PC 1280 x 1024'),
        'Digital Video Mode': ('Auto', 'HDMI', 'DVI'),
        'HDMI Scan lines': ('Disabled', 'Enabled'),
    },

    'iec-diagnostics': {
        'Log Every Operation': ('Disabled', 'Enabled'),
    },

    'native-menu': {
        'Interface Type': ('Freeze', 'Overlay on HDMI'),
        'Navigation Style': ('Quick Search', 'WASD Cursors'),
        'Color Scheme': ('Commodore Blue', 'Ultimate Black', 'Commodore 1', 'Commodore 2', 'Commodore 3',
            'C128 Style'),
        'Auto Save Config': ('No', 'Ask', 'Yes'),
        'Ulticopy Uses disk name': ('Disabled', 'Enabled'),
        'Filename overflow squeeze': ('None', 'Beginning', 'Middle', 'End'),
        'Temp Auto Cleanup': ('Disabled', 'Enabled'),
        'Temp Subfolders': ('Disabled', 'Enabled'),
    },
    'cpu': {
        TURBO_CONTROL: ('Off', *TURBO_TUNING_MODES),
        'CPU Speed': (' 1', ' 2', ' 3', ' 4', ' 6', ' 8', '10', '12', '14', '16', '20', '24', '32', '40', '48', '64'),
        'Badline Timing': ('Disabled', 'Enabled'),
        'SuperCPU Detect (D0BC)': ('Disabled', 'Enabled'),
    },
    'modem': {
        ACIA_MAPPING: ACIA_MAPPINGS,
        **dict.fromkeys(('CTS Behavior', 'DCD Behavior', 'DSR Behavior'), MODEM_SIGNALS),
        **dict.fromkeys(MODEM_BINARY, ('Disabled', 'Enabled')),
        'Loop Delay': (1, 20),
    },
    'network': {
        'Ultimate Ident Service': ('Disabled', 'Enabled'),
        'Ultimate DMA Service': ('Disabled', 'Enabled'),
        'Telnet Remote Menu Service': ('Disabled', 'Enabled'),
        'SNTP Enable': ('Disabled', 'Enabled'),
        'TimeZone': TIME_ZONE_CHOICES,
    },
    'streams': {'Debug Stream Mode': ('6510 Only', 'VIC Only', '6510 & VIC', '1541 Only', '6510 & 1541', '6510 w/IEC', '6510 & VIC w/IEC')},
    'drive-a-options': DRIVE_QUALIFICATION,
    'drive-b-options': DRIVE_QUALIFICATION,
}
# Additional fields retain their original native category and qualification.
ADDITIONAL_FIELDS = {
    'input': {'Paddle Override': ('SID Addressing', ('Disabled', 'Enabled'))},
    'led': {'LED Select Top': ('U64 Specific Settings', LED_ROUTE_CHOICES),
            'LED Select Bot': ('U64 Specific Settings', LED_ROUTE_CHOICES)},
    'system-bus': {'Tape Playback Rate': ('Tape Settings', ('0.98 MHz (PAL)', '1.02 MHz (NTSC)')),
                   'DMA Load Mimics ID:': ('C64 and Cartridge Settings', (8, 31)),
                   'Fast Reset': (KERNAL_CATEGORY, FAST_RESET_VALUES)},
}
DRIVE_OPTIONS = {'drive-a-options': 'a', 'drive-b-options': 'b'}
QUALIFIED_TEXT_FIELDS = {
    'modem': {MODEM_PORT: 5, **dict.fromkeys(MODEM_FILES, 30)},
    'network': {name: 31 for name in ('Host Name', 'Time Server 1', 'Time Server 2', 'Time Server 3')},
    'streams': {name: 36 for name in ('Stream VIC to', 'Stream Audio to', 'Stream Debug to')},
}


def valid_destination(value, limit, *, allow_port):
    if not isinstance(value, str) or len(value) > limit:
        return False
    if value == '':
        return True
    host, colon, port = value.partition(':')
    if colon and (not allow_port or not re.fullmatch(r'[0-9]{1,5}', port) or not 1 <= int(port) <= 65535):
        return False
    if re.fullmatch(r'[0-9.]+', host):
        try:
            IPv4Address(host)
        except ValueError:
            return False
        return True
    return all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?', label)
               for label in host.removesuffix('.').split('.'))


def matches_qualification(item, expected):
    if not expected:
        return False
    if type(expected[0]) is int:
        return (item.get('min'), item.get('max')) == expected
    values = item.get('values')
    return (isinstance(values, list) and all(isinstance(value, str) for value in values)
            and set(values) == set(expected))


def joystick_status(item):
    values, current = item.get('values'), item.get('current')
    if isinstance(values, list) and current in JOYSTICK_MODES and current in values:
        return {'current': current, 'values': [mode for mode in JOYSTICK_MODES if mode in values]}
    return None


COMBINED_GROUPS = {
    'sid': ('sid-sockets', 'ultisid', 'sid-addressing', 'sid-player'),
    'mixers': ('audio', 'speaker'),
    'lighting': ('led', 'keyboard'),
}


def read_group(request, group):
    subgroups = COMBINED_GROUPS.get(group) if isinstance(group, str) else None
    if subgroups:
        routes, fields, flash, flash_categories = {}, {}, [], []
        for subgroup in subgroups:
            subgroup_routes, subgroup_flash, state = read_group(request, subgroup)
            for name, field in state['fields'].items():
                key = name if group == 'sid' else f'{subgroup}:{name}'
                routes[key] = subgroup_routes[name]
                fields[key] = field
            flash.extend(subgroup_flash)
            if subgroup_flash:
                flash_categories.append(GROUPS[subgroup][0])
        state = {'fields': fields, 'persistent': bool(flash), 'mixedPersistence': len(flash) == 1}
        if group != 'sid':
            state['flashCategories'] = flash_categories
        return routes, tuple(flash), state
    if not isinstance(group, str) or group not in GROUPS and group not in REVIEW_GROUPS:
        raise StorageError('Choose a supported configuration category.')
    review = group in REVIEW_GROUPS
    category, fields = REVIEW_GROUPS[group] if review else GROUPS[group]
    additional = ADDITIONAL_FIELDS.get(group, {})
    native = {name: category for name in fields}
    if group == 'input':
        native = {JOYSTICK_SETTING: JOYSTICK_CATEGORY, **native}
    native.update({name: source for name, (source, _) in additional.items()})
    routes = {source: '/v1/configs/' + quote(source, safe='') for source in dict.fromkeys(native.values())}
    reports = {source: (request('GET', route + '/*', 'configuration readback', allow_missing=True)
                        or {}).get(source, {}) for source, route in routes.items()}
    reported = reports[category]
    controls = {}
    for name, source in native.items():
        item = reports[source].get(name)
        if not isinstance(item, dict):
            continue
        if name == JOYSTICK_SETTING:
            state = joystick_status(item)
            if state:
                controls[name] = state
            continue
        current = item.get('current')
        qualified = additional[name][1] if name in additional else QUALIFIED_REVIEW_FIELDS.get(group, {}).get(name)
        limit = QUALIFIED_TEXT_FIELDS.get(group, {}).get(name)
        if group == 'network' and name == 'Unique ID':
            presets = item.get('presets')
            if isinstance(current, str) and isinstance(presets, list) and all(isinstance(value, str) for value in presets):
                controls[name] = {'current': current, 'maxLength': 16, 'presets': presets}
                continue
        if limit and isinstance(current, str) and not {'values', 'presets', 'min'} & item.keys():
            controls[name] = {'current': current, 'maxLength': limit}
            if name == 'Host Name':
                controls[name]['minLength'] = 3
            continue
        if (review or name in additional) and not matches_qualification(item, qualified):
            if type(current) in (str, int):
                controls[name] = {'current': current, 'readOnly': True}
            continue
        if name == 'Fast Reset':
            try:
                active = fast_reset_state(kernal_image(request))
            except StorageError:
                active = None
            if active is None or active != current:
                controls[name] = {'current': current, 'readOnly': True,
                                  'reason': 'Requires a compatible active KERNAL matching the configured Fast Reset state.'}
                continue
        if name in NUMBER_FIELDS or qualified and type(qualified[0]) is int:
            low, high = item.get('min'), item.get('max')
            if type(current) is type(low) is type(high) is int and low <= current <= high:
                controls[name] = {'current': current, 'min': low, 'max': high}
        else:
            choices = item.get('values')
            if (isinstance(choices, list) and choices and all(isinstance(value, str) for value in choices)
                    and isinstance(current, str) and current in choices):
                controls[name] = {'current': current, 'values': list(dict.fromkeys(choices))}
    # Native save-to-flash writes the entire category. Never save a shared,
    # extended or only partially understood category to flash.
    persistent = not review and group != 'input' and set(controls).intersection(fields) == set(reported) == set(fields)
    flash_routes = (routes[category],) if persistent else ()
    state = {'fields': controls, 'persistent': persistent, 'mixedPersistence': persistent and bool(additional)}
    if group == 'network':
        # Keep each interface's identically named fields in its own native namespace.
        state['interfaces'] = {interface: read_group(request, interface)[2]['fields']
                               for interface in ('ethernet', 'wifi')}
    return {name: routes[source] for name, source in native.items()}, flash_routes, state


def modem_port(value):
    return int(value) if isinstance(value, str) and re.fullmatch(r'[0-9]{1,5}', value) and 1 <= int(value) <= 65535 else None


def apply_modem(request, values, expected, fields, probe):
    if probe is None:
        raise StorageError('The modem listener cannot be verified.')
    original_port = modem_port(fields.get(MODEM_PORT, {}).get('current'))
    target_port = modem_port(values.get(MODEM_PORT, fields.get(MODEM_PORT, {}).get('current')))
    if original_port is None or target_port is None:
        raise StorageError('Set a valid modem listening port on the C64U before applying changes.')
    changes = {name: value for name, value in values.items() if value != expected[name]}
    mapping = changes.get(ACIA_MAPPING, '').partition('/')[0]
    if mapping in ACIA_EXPANSION_CONFLICTS:
        setting, label = ACIA_EXPANSION_CONFLICTS[mapping]
        category = 'C64 and Cartridge Settings'
        route = f'/v1/configs/{quote(category, safe="")}/{quote(setting, safe="")}'
        report = request('GET', route, 'ACIA expansion conflict check')
        current = report.get(category, {}).get(setting, {}).get('current')
        if current == 'Enabled':
            raise StorageError(f'${mapping} overlaps the enabled {label}. Choose a different ACIA address.')
        if current != 'Disabled':
            raise StorageError(f'Confirm that {label} is disabled before selecting ${mapping}.')
    if target_port != original_port and probe(target_port):
        raise StorageError('The selected modem port is already in use.')
    category = REVIEW_GROUPS['modem'][0]

    def apply(edits):
        request('POST', '/v1/configs', 'modem configuration change', json_body={category: edits})
        _, _, result = read_group(request, 'modem')
        if any(result['fields'].get(name, {}).get('current') != value for name, value in edits.items()):
            raise StorageError('The C64U did not confirm the modem configuration.')
        return result

    try:
        result = apply(changes or {MODEM_PORT: fields[MODEM_PORT]['current']})
        if not probe(target_port):
            raise StorageError('The modem listener did not reopen.')
    except StorageError as error:
        try:
            apply({name: expected[name] for name in changes} or {MODEM_PORT: fields[MODEM_PORT]['current']})
        except StorageError as rollback:
            raise StorageError('Modem settings could not be restored. Refresh and check the C64U.') from rollback
        if not probe(original_port):
            raise StorageError(f'{error} Previous settings restored. Wait at least 130 seconds after the last call, then Refresh and use Reapply.') from error
        raise StorageError(f'{error} Previous settings and listener restored.') from error
    return {**result, 'savedToFlash': False}


def manage_configurations(request, args, *, save=False, storage=None, modem_probe=None):
    group = args.get('group')
    routes, flash_routes, state = read_group(request, group)
    if not save:
        return state
    fields = state['fields']
    values, expected = args.get('values'), args.get('expected')
    if (not isinstance(values, dict) or (not values and group != 'modem')
            or not isinstance(expected, dict) or values.keys() != expected.keys()):
        raise StorageError('Choose supported settings to save.')
    writable = {name for name, field in fields.items() if not field.get('readOnly')}
    if not values.keys() <= writable:
        raise StorageError('Choose supported settings to save.')
    for name, value in values.items():
        field = fields[name]
        if type(expected[name]) is not type(field['current']) or expected[name] != field['current']:
            raise StorageError('The C64U configuration changed. Refresh before saving.')
        if 'values' in field:
            valid = isinstance(value, str) and value in field['values']
        elif 'min' in field:
            valid = type(value) is int and field['min'] <= value <= field['max']
        elif group == 'modem' and name == MODEM_PORT:
            valid = modem_port(value) is not None
        elif group == 'modem' and name in MODEM_FILES:
            valid = (isinstance(value, str) and (not value or value.startswith('/'))
                     and len(value.encode('utf-8')) <= field['maxLength']
                     and all(character.isprintable() for character in value))
        elif name == 'Host Name':
            valid = (isinstance(value, str) and field['minLength'] <= len(value) <= field['maxLength']
                     and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*[A-Za-z0-9]', value))
        elif name == 'Unique ID':
            valid = (isinstance(value, str) and (value == '' or value.isprintable())
                     and len(value.encode('utf-8')) <= field['maxLength'])
        else:
            valid = valid_destination(value, field['maxLength'], allow_port=group == 'streams')
        if not valid:
            raise StorageError(f'Choose a permitted value for {name}.')
    if group == 'modem':
        if args.get('confirmed') is not True:
            raise StorageError('Confirm that all modem calls have ended.')
        return apply_modem(request, values, expected, fields, modem_probe)
    if 'Fast Reset' in values and values['Fast Reset'] != expected['Fast Reset']:
        if args.get('confirmed') is not True or storage is None:
            raise StorageError('Confirm the C64 reboot before applying Fast Reset.')
        route = routes['Fast Reset']
        current = request('GET', route, 'Fast Reset readback').get(KERNAL_CATEGORY, {})
        if current.get('Fast Reset') != expected['Fast Reset']:
            raise StorageError('The C64U configuration changed. Refresh before saving.')
        change_fast_reset(request, storage, route, current, values['Fast Reset'])
    if group in DRIVE_OPTIONS and any(value != fields[name]['current'] for name, value in values.items()):
        active = request('GET', '/v1/drives', 'configuration drive check').get('drives', [])
        key = DRIVE_OPTIONS[group]
        drive = next((row[key] for row in active if key in row), None)
        if not isinstance(drive, dict) or not all(isinstance(drive.get(field), str)
                                                 for field in ('image_file', 'image_path')):
            raise StorageError(f'The C64U did not confirm the state of Drive {key.upper()}.')
        if drive['image_file'] or drive['image_path']:
            raise StorageError(f'Eject the disk in Drive {key.upper()} before changing its options.')
    try:
        ordered = ([TURBO_CONTROL, *(name for name in values if name != TURBO_CONTROL)]
                   if group == 'cpu' and TURBO_CONTROL in values else values)
        turbo_dependents = values.keys() - {TURBO_CONTROL} if group == 'cpu' else set()
        for name in ordered:
            value = values[name]
            if name != 'Fast Reset' and value != fields[name]['current']:
                query = urlencode({'value': value}, quote_via=quote)
                native_name = name.split(':', 1)[1] if group in ('mixers', 'lighting') else name
                request('PUT', routes[name] + '/' + quote(native_name, safe='') + '?' + query, 'configuration change')
                if name == TURBO_CONTROL and turbo_dependents:
                    _, _, active = read_group(request, group)
                    active_fields = active['fields']
                    if (active_fields.get(TURBO_CONTROL, {}).get('current') != value
                            or any(active_fields.get(key, {}).get('current') != expected[key]
                                   or active_fields.get(key, {}).get('readOnly')
                                   or values[key] not in active_fields[key].get('values', ())
                                   for key in turbo_dependents)):
                        raise StorageError('The C64U did not confirm the selected Turbo Control mode and dependent settings.')
        wanted = {name: values.get(name, field['current']) for name, field in fields.items()}
        _, confirmed_flash, confirmed = read_group(request, group)
        if {name: field['current'] for name, field in confirmed['fields'].items()} != wanted:
            raise StorageError('The C64U did not confirm the expected configuration.')
        changed_routes = {routes[name] for name in values if values[name] != fields[name]['current']}
        save_routes = [route for route in flash_routes if route in changed_routes]
        if not set(save_routes) <= set(confirmed_flash):
            raise StorageError('The category changed before it could be saved to flash.')
        for route in save_routes:
            request('PUT', route + ':save_to_flash', 'configuration save to flash')
        if save_routes:
            _, _, confirmed = read_group(request, group)
            if {name: field['current'] for name, field in confirmed['fields'].items()} != wanted:
                raise StorageError('The C64U configuration changed after saving to flash.')
    except StorageError as error:
        raise StorageError(f'{error} Some changes may already be active. Refresh before retrying.') from error
    return {**confirmed, 'savedToFlash': bool(save_routes)}
