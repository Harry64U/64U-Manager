# SPDX-License-Identifier: GPL-2.0-or-later
"""Read and apply the configuration groups qualified for the Manager editor."""
from ipaddress import IPv4Address
import re
from urllib.parse import quote, unquote, urlencode

from configuration_safety import recover, same_state
from live_fs import StorageError
from sid_profiles import recommendations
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


def unavailable_field(item):
    return (item.get('readOnly') or item.get('readonly') or item.get('writable') is False
            or item.get('enabled') is False or item.get('disabled'))


def native_field(group, name, item):
    """Normalize shared REST metadata without inferring write access from a value."""
    if not isinstance(item, dict):
        return None
    current = item.get('current')
    if type(current) not in (int, str):
        return None
    if unavailable_field(item):
        return {'current': current, 'readOnly': True}
    if 'values' in item:
        choices = item['values']
        if (isinstance(choices, list) and choices and all(isinstance(v, str) for v in choices)
                and current in choices):
            return {'current': current, 'values': list(dict.fromkeys(choices))}
        return None
    if 'min' in item or 'max' in item:
        low, high = item.get('min'), item.get('max')
        if type(current) is type(low) is type(high) is int and low <= current <= high:
            return {'current': current, 'min': low, 'max': high}
        return None
    limit = TEXT_LIMITS.get(group, {}).get(name)
    if limit and isinstance(current, str):
        reported = item.get('maxLength', limit)
        if type(reported) is not int or reported < 1:
            return None
        field = {'current': current, 'maxLength': min(limit, reported)}
        if name == 'Host Name':
            field['minLength'] = 3
        if name == 'Unique ID' and isinstance(item.get('presets'), list):
            field['presets'] = item['presets']
        return field
    return {'current': current, 'readOnly': True}


SID_SOCKET_DEFAULTS = {'6581': ('470 pF', 'On'), '8580': ('22 nF', 'Off')}


def socket_model(fields, slot):
    detection = fields.get(f'SID Detected Socket {slot}')
    model = detection.get('current') if isinstance(detection, dict) else None
    return model if isinstance(model, str) and model in SID_SOCKET_DEFAULTS else None


def sid_defaults(fields, slot):
    model = socket_model(fields, slot)
    pair = SID_SOCKET_DEFAULTS.get(model)
    if not pair:
        return None
    keys = [f'SID Socket {slot} {suffix}' for suffix in ('Capacitors', '1K Ohm Resistor')]
    wanted = dict(zip(keys, pair))
    current = {key: fields.get(key, {}).get('current') for key in keys}
    return dict(slot=slot, model=model, wanted=wanted, current=current,
                different=current != wanted, writable=all(
                    key in fields and permitted_value('sid-sockets', key, fields[key], wanted[key])
                    for key in keys))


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
        if group == 'sid':
            state['sidDefaults'] = {i: sid_defaults(fields, i) for i in (1, 2)}
        else:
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
        if name == JOYSTICK_SETTING and not unavailable_field(item):
            state = joystick_status(item)
            if state:
                controls[name] = state
            continue
        current = item.get('current')
        qualified = additional[name][1] if name in additional else QUALIFIED_REVIEW_FIELDS.get(group, {}).get(name)
        field = native_field(group, name, item)
        if field and (field.get('readOnly') or
                      'maxLength' in field and (name in QUALIFIED_TEXT_FIELDS.get(group, {}) or name == 'Unique ID')):
            controls[name] = field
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
        if field and ('min' in field or 'values' in field):
            controls[name] = field
            if group in COMBINED_GROUPS['sid'] and item.get('default') in field.get('values', ()):
                field['default'] = item['default']
    # Native save-to-flash writes the entire category. Never save a shared,
    # extended or only partially understood category to flash.
    persistent = (not review and group != 'input'
                  and set(controls).intersection(fields) == set(reported) == set(fields)
                  and all(not controls[k].get('readOnly') for k in fields))
    flash_routes = (routes[category],) if persistent else ()
    state = {'fields': controls, 'persistent': persistent, 'mixedPersistence': persistent and bool(additional)}
    if group == 'sid-sockets':
        state['sidDefaults'] = {i: sid_defaults(controls, i) for i in (1, 2)}
    if group == 'network':
        # Keep each interface's identically named fields in its own native namespace.
        state['interfaces'] = {interface: read_group(request, interface)[2]['fields']
                               for interface in ('ethernet', 'wifi')}
    return {name: routes[source] for name, source in native.items()}, flash_routes, state


def modem_port(value):
    return int(value) if isinstance(value, str) and re.fullmatch(r'[0-9]{1,5}', value) and 1 <= int(value) <= 65535 else None


def valid_modem_text(name, value, limit):
    if name == MODEM_PORT:
        return modem_port(value) is not None
    return (name in MODEM_FILES and isinstance(value, str) and (not value or value.startswith('/'))
            and all(character.isprintable() for character in value) and len(value.encode('utf-8')) <= limit)


# Native names are qualified by category: Ethernet and Wi-Fi share key names.
NATIVE_GROUPS = {(category, key): group for group, (category, keys) in
                 {**GROUPS, **REVIEW_GROUPS}.items() for key in keys}
NATIVE_GROUPS.update({(category, key): group for group, items in ADDITIONAL_FIELDS.items()
                      for key, (category, _) in items.items()})
NATIVE_GROUPS.update({('Network Settings', key): 'network'
                      for key in ('Network Password', 'Log to Syslog Server')})
NATIVE_GROUPS['U64 Specific Settings', 'C64U Model'] = 'hardware'
NATIVE_GROUPS[KERNAL_CATEGORY, 'Command Interface'] = 'cartridge'
NATIVE_GROUPS[JOYSTICK_CATEGORY, JOYSTICK_SETTING] = 'input'

# REST omits the byte limits for native strings. Keep those with the Settings
# definitions, and prefer a smaller firmware limit when one is reported.
TEXT_LIMITS = {**QUALIFIED_TEXT_FIELDS,
               'network': {**QUALIFIED_TEXT_FIELDS['network'], 'Unique ID': 16,
                           'Network Password': 31, 'Log to Syslog Server': 31},
               'reu-preload': {'REU Preload Image': 31},
               'Printer Settings': {'Output file': 31},
               **{group: dict.fromkeys(REVIEW_GROUPS[group][1][1:], 16) for group in ('ethernet', 'wifi')}}


def permitted_value(group, name, field, value):
    if field.get('readOnly'):
        return False
    if 'min' in field:
        return type(value) is int and field['min'] <= value <= field['max']
    if 'maxLength' not in field:
        return isinstance(value, str) and value in field['values']
    limit = field['maxLength']
    if not isinstance(value, str) or (value and not value.isprintable()) or len(value.encode('utf-8')) > limit:
        return False
    if group == 'modem':
        return valid_modem_text(name, value, limit)
    if group in ('ethernet', 'wifi'):
        try:
            address = IPv4Address(value)
        except ValueError:
            return False
        if name == 'Static Netmask':
            inverse = int(address) ^ 0xffffffff
            return not (inverse & (inverse + 1))
        return True
    if name in ('Output file', 'REU Preload Image'):
        return (not value and name == 'REU Preload Image') or (value.startswith('/') and
                all(part not in ('', '.', '..') for part in value[1:].split('/')))
    if name == 'Host Name':
        return bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*[A-Za-z0-9]', value))
    if name == 'Unique ID':
        return True
    if name == 'Network Password':
        return not value or len(value) >= 3
    return valid_destination(value, limit, allow_port=group == 'streams')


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
        if group == 'sid' and args.get('previewSid') is True:
            keys = [key for part in COMBINED_GROUPS['sid'] for key in REVIEW_GROUPS[part][1]]
            report = request('GET', '/v1/configs/Audio%20Mixer/*', 'SID mixer preview', allow_missing=True)
            mixer = {k:v.get('current') for k,v in (report or {}).get('Audio Mixer',{}).items()
                     if isinstance(v,dict) and (k == 'Vol Master' or 'Socket' in k or 'ultisid' in k.lower())}
            state['recommendations'] = recommendations(state['fields'], state['sidDefaults'], mixer, keys)
        return state
    # Session-only edits still use the normal validation, readback and rollback.
    # Do not let a contradictory request silently opt back into flash writes.
    if 'sessionOnly' in args:
        if args['sessionOnly'] is not True or 'confirmFlash' in args:
            raise StorageError('Apply and Save to Flash must be separate operations.')
        flash_routes = ()
    fields = state['fields']
    if group in ('sid', 'sid-sockets') and 'sidSnapshot' in args:
        if args['sidSnapshot'] != {k:v['current'] for k,v in fields.items()}:
            raise StorageError('SID hardware or settings changed. Refresh and preview again.')
    values, expected = args.get('values'), args.get('expected')
    if 'restoreSid' in args:
        slot = args['restoreSid']
        if group != 'sid-sockets' or type(slot) is not int or slot not in (1, 2):
            raise StorageError('Invalid SID socket.')
        defaults = sid_defaults(fields, slot)
        if (not defaults or not defaults['writable'] or args.get('model') != defaults['model']
                or expected != defaults['current'] or args.get('confirmed') is not True):
            raise StorageError('SID settings unavailable or changed. Refresh before restoring.')
        values = defaults['wanted']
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
        valid = permitted_value(group, name, field, value)
        if not valid:
            raise StorageError(f'Choose a permitted value for {name}.')
    if group in ('sid', 'sid-sockets'):
        electrical = {k for k in values if k in REVIEW_GROUPS['sid-sockets'][1] and values[k] != expected[k]}
        if electrical and 'restoreSid' not in args:
            if args.get('confirmElectrical') is not True or electrical != values.keys():
                raise StorageError('Confirm socket changes separately from SID addressing and sound preferences.')
            if 'sidSnapshot' not in args:
                raise StorageError('Refresh the SID hardware before changing socket settings.')
        for slot in (1,2):
            socket = f'SID Socket {slot}'
            if (any(k.startswith(socket) and not (k == socket and values[k] == 'Disabled') for k in electrical)
                    and not sid_defaults(fields,slot)):
                raise StorageError('Cannot enable an empty or unrecognized socket.')
    if group == 'modem':
        if args.get('confirmed') is not True:
            raise StorageError('Confirm that all modem calls have ended.')
        return apply_modem(request, values, expected, fields, modem_probe)
    if args.get('confirmFlash') and not flash_routes:
        raise StorageError('Flash eligibility changed. Refresh before saving.')
    if 'Fast Reset' in values and values['Fast Reset'] != expected['Fast Reset']:
        if len(values) != 1:
            raise StorageError('Apply Fast Reset separately because it reboots the machine.')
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
    before = {key: field['current'] for key,field in fields.items()}
    changed_routes = {routes[k] for k in values if values[k] != before[k]}
    saves = [route for route in flash_routes if route in changed_routes]
    if args.get('confirmFlash') and not saves:
        raise StorageError('Flash eligibility changed. Refresh before saving.')
    if saves and (args.get('confirmFlash') is not True or not same_state(args.get('baseline'), before)):
        raise StorageError('Refresh and confirm the whole category before saving to flash.')
    attempted = []
    irreversible = 'Fast Reset' in values or group in ('network', 'ethernet', 'wifi', 'hardware')
    def write(name, value):
        query = urlencode({'value': value}, quote_via=quote)
        native = name.split(':', 1)[1] if group in ('mixers', 'lighting') else name
        request('PUT', routes[name] + '/' + quote(native, safe='') + '?' + query, 'configuration change')

    def read():
        live = read_group(request, group)[2]['fields']
        for key in attempted:
            if key not in live or (live[key]['current'] != before[key]
                                   and not permitted_value(group, key, live[key], before[key])):
                raise StorageError('Original value is no longer writable.')
        return {k: v['current'] for k,v in live.items()}

    try:
        ordered = ([TURBO_CONTROL, *(name for name in values if name != TURBO_CONTROL)]
                   if group == 'cpu' and TURBO_CONTROL in values else values)
        turbo_dependents = values.keys() - {TURBO_CONTROL} if group == 'cpu' else set()
        for name in ordered:
            value = values[name]
            if name != 'Fast Reset' and value != fields[name]['current']:
                attempted.append(name)
                if name in ('SID Socket 1', 'SID Socket 2'):
                    irreversible = True
                write(name, value)
                if name == TURBO_CONTROL and turbo_dependents:
                    _, _, active = read_group(request, group)
                    active_fields = active['fields']
                    if (active_fields.get(TURBO_CONTROL, {}).get('current') != value
                            or any(active_fields.get(key, {}).get('current') != expected[key]
                                   or active_fields.get(key, {}).get('readOnly')
                                   or values[key] not in active_fields[key].get('values', ())
                                   for key in turbo_dependents)):
                        raise StorageError('The C64U did not confirm the selected Turbo Control mode and dependent settings.')
        wanted = {**before, **values}

        def verify():
            _, eligible, result = read_group(request, group)
            observed = {k:f['current'] for k,f in result['fields'].items()}
            if not same_state(observed, wanted):
                raise StorageError('The C64U did not confirm the expected configuration.')
            if not set(saves) <= set(eligible):
                raise StorageError('Flash eligibility changed. Review the category.')
            return result

        confirmed = verify()
        for route in saves:
            irreversible = True
            request('PUT', route + ':save_to_flash', 'configuration save to flash')
            confirmed = verify()
    except (StorageError, OSError) as error:
        recover(error, before, values, attempted, read, write, irreversible=irreversible)
    return {**confirmed, 'savedToFlash': bool(saves), 'verifiedFields': list(attempted),
            'flashCategoriesSaved': [unquote(route.rsplit('/', 1)[-1]) for route in saves]}


def settings_index(request, *, explorer=False, matched=True):
    """Include firmware extensions without granting arbitrary configuration writes."""
    from http.client import HTTPException
    import re
    root = request('GET','/v1/configs','settings index')
    names = root.get('categories')
    if not isinstance(names,list) or not all(isinstance(n,str) and n for n in names):
        raise StorageError('Invalid settings category index.')
    parents = {child: parent for parent, children in COMBINED_GROUPS.items() for child in children}
    parents.update({'wifi':'network','ethernet':'network','reu-preload':'reu','rom-extras':'rom'})
    destinations = {
        ('U64 Specific Settings','System Mode'): 'video-mode',
        ('C64 and Cartridge Settings','Kernal ROM'): 'rom',
        ('C64 and Cartridge Settings','RAM Expansion Unit'): 'reu',
        ('C64 and Cartridge Settings','REU Size'): 'reu',
    }
    pages = {'Drive A Settings':'drive-a-options','Drive B Settings':'drive-b-options',
             'SoftIEC Drive Settings':'iec-diagnostics','Printer Settings':'printer'}
    rows, reports = [], {}
    for category in dict.fromkeys(names):
        try:
            fields = request('GET','/v1/configs/'+quote(category,safe='')+'/*','settings index')[category]
            if not isinstance(fields,dict):
                raise ValueError()
        except (ValueError, KeyError, TypeError, StorageError, OSError, HTTPException):
            rows.append([category,'','Unavailable',None])
            continue
        reports[category] = fields
        if not fields:
            rows.append([category,'','No fields',None])
        for key, item in fields.items():
            group = NATIVE_GROUPS.get((category,key)) or destinations.get((category,key),pages.get(category))
            value = item.get('current') if isinstance(item,dict) else item
            if re.search(r'pass|secret|token|credential|auth|key\b|psk|pin\b',key,re.I):
                value = 'Hidden'
            elif not isinstance(value,(str,int,float)):
                value = '—'
            rows.append([category,key,str(value),parents.get(group,group)])
    if not explorer or not rows:
        return rows
    if matched is None:
        try:
            info = request('GET','/v1/info','menu version')
        except (ValueError, StorageError, OSError, HTTPException):
            info = {}
        from settings_explorer import matching_firmware
        matched = matching_firmware(info)
    from settings_explorer import hierarchy
    from title_config import VIDEO_MODES
    from settings_catalogue import STATUS
    from printer import FIELDS as printer_fields
    from rom_switch import SYSTEM_ROM_FIELDS, DRIVE_CATEGORIES, STANDARD, drive_field
    # Both virtual drives share one selection for each model in a ROM set.
    rom_slots = {(KERNAL_CATEGORY, name): slot for slot, name in SYSTEM_ROM_FIELDS.items()}
    rom_slots.update({(category, drive_field(model)): model
                      for category in DRIVE_CATEGORIES.values() for model in STANDARD})
    # Apply the same qualification rules as each editor, using only metadata
    # already collected. Never read memory or activate a setting while browsing.
    def cached(method,path,*args,**kwargs):
        if method != 'GET' or not path.startswith('/v1/configs/'):
            raise StorageError('Not available in this settings snapshot.')
        category = unquote(path.split('/')[3])
        return {category:reports.get(category,{})}
    editors = {}
    for row in rows:
        category,key,value,group = row
        item = reports.get(category,{}).get(key)
        native = NATIVE_GROUPS.get((category,key))
        focus = key
        access = 'device'
        stage_only = False
        if (not isinstance(item,dict) or value in ('—','Hidden') or (category,key) in STATUS
                or unavailable_field(item)):
            access = 'unavailable'
        elif native == 'sid-sockets' and (socket := re.fullmatch(r'SID Socket ([12])(?: 1K Ohm Resistor| Capacitors)?', key)):
            # A supported control can be staged even if the electrical guard
            # cannot authorize Apply. Never infer the chip from socket power.
            slot = socket[1]
            if matches_qualification(item, QUALIFIED_REVIEW_FIELDS[native].get(key)) and value in item['values']:
                can_disable = key == 'SID Socket '+slot and value == 'Enabled'
                stage_only = not (can_disable or socket_model(reports[category],slot))
                access = 'unavailable' if stage_only else 'manager'
        elif (category,key) in rom_slots:
            row[3] = 'rom'
            focus = rom_slots[category,key]
            access = 'manager'
        elif native in ('wifi','ethernet'):
            access = 'device'
        elif group == 'video-mode':
            # The shared quick control must recognize both the starting mode
            # and at least one alternative before it can safely change modes.
            choices = item.get('values')
            modes = [mode for mode in VIDEO_MODES if isinstance(choices, list) and mode in choices]
            if value in modes and len(modes) > 1:
                access = 'manager'
        elif group in ('reu','rom') and not native or key == 'Command Interface':
            access = 'manager'
        elif group == 'printer' and key in printer_fields.values():
            access = 'manager'
        elif group in ('drive-a-options','drive-b-options','iec-diagnostics') and key in (
                'Drive','Drive Type','Drive Bus ID','IEC Drive','Soft Drive Bus ID'):
            access = 'manager'
        elif native:
            if native not in editors:
                editors[native] = read_group(cached,native)[2]['fields']
            field = editors[native].get(key,{})
            if not field.get('readOnly') and (len(field.get('values',[]))>1 or 'maxLength' in field
                                              or field.get('min',0)<field.get('max',0)):
                access = 'manager'
            if group in ('mixers','lighting'):
                focus = native+':'+key
        constraints = {k:item[k] for k in ("values","presets","min","max","format","maxLength")
                       if isinstance(item,dict) and value != "Hidden" and k in item}
        if stage_only:
            constraints['stageOnly'] = True
        if (category,key)==(KERNAL_CATEGORY,'Fast Reset') and access=='device' and matches_qualification(item, FAST_RESET_VALUES):
            constraints['requiresKernalCheck'] = True
        # Read-only or missing REST metadata says nothing about menu availability.
        if isinstance(item,dict) and (item.get('enabled') is False or item.get('disabled') is True):
            constraints['confirmedUnavailable'] = True
        row.append(dict(access=access,focus=focus,**constraints))
    return hierarchy(rows, matched)
