# SPDX-License-Identifier: GPL-2.0-or-later
"""Edit native per-title CFG files and apply supported launch settings."""
from contextlib import contextmanager
from dataclasses import asdict
from ftplib import error_perm
from hashlib import sha256
from io import BytesIO
from time import monotonic, sleep
from urllib.parse import quote
import re

from configurations import (ACIA_EXPANSION_CONFLICTS, ACIA_MAPPING, ACIA_MAPPINGS,
                            NATIVE_GROUPS, REVIEW_GROUPS, SID_ADDRESSES, TEXT_LIMITS,
                            manage_configurations, native_field, permitted_value, read_group)
from printer import FIELDS as PRINTER_FIELDS, output_location
from disk_images import MOUNT_FORMATS, image_format
from live_fs import StorageError, segment
from rom_switch import (BASIC_HASH, BASIC_ROM, CHAR_ROM, DRIVE_CATEGORIES, KERNAL_CATEGORY, KERNAL_FIELD,
                        STANDARD, STANDARD_HASH, SYSTEM_ROMS, basic_hash, compatible_drive_file, drive_field,
                        drive_status, kernal_hash, system_rom_choices)

MAX_CFG_SIZE = 64 * 1024
VIDEO_MODES = ('NTSC', 'PAL-60', 'PAL-60/L', 'PAL', 'NTSC-50', 'NTSC-50/L')
SOURCE_FORMATS = sorted({'prg', 'crt', *MOUNT_FORMATS})
MAP_ULTIMATE_AUDIO = ACIA_EXPANSION_CONFLICTS['DF80'][0]
CFG_SID_ADDRESSES = tuple(value for value in SID_ADDRESSES if not value.startswith(('$DE', '$DF')))
ULTISID_ADDRESS_FIELDS = ('UltiSID 1 Address', 'UltiSID 2 Address')
MODEM, MODEM_KEYS = REVIEW_GROUPS['modem']
# Firmware 1.2.1 exposes these as fixed identities, not writable controls.
MODEM_IDENTITIES = {'Modem Interface': 'ACIA / SwiftLink', 'Hardware Mode': 'SwiftLink'}
FIELDS = {
    MODEM: {key: key for key in MODEM_KEYS},
    'U64 Specific Settings': {'System Mode': 'Video Mode', 'Joystick Swapper': 'Joystick Input'},
    KERNAL_CATEGORY: {KERNAL_FIELD: 'KERNAL ROM', BASIC_ROM: 'BASIC ROM', CHAR_ROM: 'Character ROM', 'RAM Expansion Unit': 'REU Status', 'REU Size': 'REU Size',
                      MAP_ULTIMATE_AUDIO: 'Map Ultimate Audio'},
    **{category: {'Drive': 'Drive Status', 'Drive Type': 'Drive Type', 'Drive Bus ID': 'Drive Number',
                   **{drive_field(model): f'{model} ROM' for model in STANDARD}}
       for category in DRIVE_CATEGORIES.values()},
    'SoftIEC Drive Settings': {'IEC Drive': 'Software IEC', 'Soft Drive Bus ID': 'Drive Number'},
    'Printer Settings': {'IEC printer': 'Printer Status'},
}
PROGRAM_GROUPS = dict(NATIVE_GROUPS)
for category in DRIVE_CATEGORIES.values():
    for key in REVIEW_GROUPS['drive-a-options'][1]:
        PROGRAM_GROUPS[category, key] = category
for key in PRINTER_FIELDS.values():
    PROGRAM_GROUPS['Printer Settings', key] = 'Printer Settings'
PROGRAM_GROUPS[KERNAL_CATEGORY, 'DMA Load Mimics ID:'] = 'system'
PROGRAM_GROUPS['Tape Settings', 'Tape Playback Rate'] = 'Tape Settings'
for key in ('LED Select Top', 'LED Select Bot'):
    PROGRAM_GROUPS['U64 Specific Settings', key] = 'power-leds'
for category, key in PROGRAM_GROUPS:
    FIELDS.setdefault(category, {}).setdefault(key, key)
READ_ONLY = {('U64 Specific Settings', 'C64U Model'): 'Product identity',
             **{('SID Sockets Configuration', f'SID Detected Socket {n}'): 'Hardware detection result'
                for n in (1, 2)}}
METADATA = re.compile(br'^;[ \t]*(Title|Description):[ \t]*(.*)$', re.I)


def modem_fields(request, selected):
    _, _, state = read_group(request, 'modem')
    for key in selected:
        item = state['fields'].get(key)
        if not item:
            continue
        if key in MODEM_IDENTITIES:
            if item['current'] != MODEM_IDENTITIES[key]:
                continue
            choices = [item['current']]
        elif item.get('readOnly'):
            continue
        elif 'min' in item:
            choices = [str(n) for n in range(item['min'], item['max'] + 1)]
        else:
            choices = item.get('values', [])
        yield (MODEM, key), {**item, 'category': MODEM, 'key': key, 'label': key,
                             'group': 'modem', 'values': choices}


def discovered_fields(request, storage, selection=None, *, extra_fields=None, max_numeric_span=64,
                      roms=None, basic_candidates=None):
    if roms is None and (selection is None or any(
            key in SYSTEM_ROMS or key.startswith('ROM for ') for _, key in selection)):
        try:
            roms = {entry.name: entry.size for entry in storage.listing('/Flash/roms') if not entry.directory}
        except (StorageError, error_perm):
            pass
    roms = roms or {}
    if basic_candidates is None:
        basic_candidates = {}
    fields = {}
    categories = {**FIELDS, **(extra_fields or {})}
    for category, names in categories.items():
        selected = [key for key in names if selection is None or (category, key) in selection]
        if not selected:
            continue
        if category == MODEM:
            fields.update(modem_fields(request, selected))
            continue
        route = '/v1/configs/' + quote(category)
        payload = request('GET', route + '/*', 'CFG setting discovery', allow_missing=True)
        if not payload or not payload.get(category):
            payload = request('GET', route, 'CFG setting discovery', allow_missing=True)
        reported = (payload or {}).get(category, {})
        for key in selected:
            if key not in reported:
                continue
            setting = reported[key]
            if not isinstance(setting, dict):
                payload = request('GET', route + '/' + quote(key, safe=''), 'CFG setting discovery', allow_missing=True)
                setting = (payload or {}).get(category, {}).get(key)
            if not isinstance(setting, dict):
                continue
            group = PROGRAM_GROUPS.get((category, key))
            if ((category, key) in READ_ONLY or setting.get('readOnly') or setting.get('readonly')
                    or setting.get('writable') is False):
                continue
            choices = setting.get('values')
            native = native_field(group, key, setting)
            if native and 'maxLength' in native:
                fields[category, key] = {**native, 'category': category, 'key': key,
                                         'label': names[key], 'group': group, 'values': []}
                continue
            if key in SYSTEM_ROMS:
                choices = system_rom_choices(storage, key, setting.get('presets', []), roms, basic_candidates)
            elif key.startswith('ROM for '):
                model = key.split()[2]
                choices = [name for name in setting.get('presets', []) if compatible_drive_file(model, name, roms.get(name))]
            elif key in ('Cartridge', 'Palette Definition'):
                choices = ['', *setting.get('presets', [])]
            elif native and 'min' in native:
                low, high = native['min'], native['max']
                if extra_fields and high - low > max_numeric_span:
                    continue
                if high - low > 256:
                    fields[category, key] = {**native, 'category': category, 'key': key, 'label': names[key],
                                             'group': group or category, 'values': [], 'numeric': True}
                    continue
                choices = list(range(low, high + 1))
            elif native and 'values' in native:
                choices = native['values']
            elif not extra_fields:
                continue
            elif not isinstance(choices, list):
                # Profile editor metadata deliberately omits current values.
                low, high = setting.get('min'), setting.get('max')
                choices = list(range(low, high + 1)) if type(low) is type(high) is int and 0 <= high - low <= max_numeric_span else []
            values = list(dict.fromkeys(str(value) for value in choices
                                         if type(value) in (str, int) and not re.search(r'[\x00-\x1f\x7f]', str(value))))
            if key == 'System Mode':
                values = [mode for mode in VIDEO_MODES if mode in values]
            if key in (*ULTISID_ADDRESS_FIELDS, 'SID Socket 1 Address', 'SID Socket 2 Address'):
                values = [value for value in values if value in CFG_SID_ADDRESSES]
            if key in (MAP_ULTIMATE_AUDIO, 'Command Interface'):
                values = [value for value in ('Enabled', 'Disabled') if value in values]
            if values:
                fields[category, key] = {'category': category, 'key': key, 'label': names[key],
                                         'values': values, 'current': setting.get('current')}
                if (category, key) in PROGRAM_GROUPS:
                    fields[category, key]['group'] = PROGRAM_GROUPS[category, key]
    return fields


# Only strip trailing annotations on single-choice and numeric controls.
# Text and file names can legitimately contain spaces followed by # or ;.
LITERAL_KEYS = {name.casefold() for limits in TEXT_LIMITS.values() for name in limits}
LITERAL_KEYS.update(key.casefold() for names in FIELDS.values() for key in names
                    if key in SYSTEM_ROMS or key.startswith('ROM for ') or key in ('Cartridge', 'Palette Definition'))


def value_body(key, raw):
    body = raw.rstrip('\r\n')
    if key.strip().casefold() in LITERAL_KEYS:
        return body
    return re.split(r'[ \t]+[;#]', body, maxsplit=1)[0]


def parse_cfg(data):
    text = data.decode('utf-8-sig', errors='surrogateescape')
    lines = re.findall(r'[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$', text)
    category, settings, metadata = '', {}, {}
    for index, line in enumerate(lines):
        clean = line.rstrip('\r\n')
        if not category:
            match = METADATA.fullmatch(clean.encode('utf-8', errors='surrogateescape'))
            if match:
                key, value = match.groups()
                metadata.setdefault(key.decode('ascii').lower(), (index, value.decode('utf-8', 'replace')))
        clean = clean.lstrip()
        if clean.startswith('[') and ']' in clean:
            category = clean[1:clean.index(']')].strip()
        elif not clean.startswith((';', '#')) and '=' in clean:
            key, value = clean.split('=', 1)
            settings.setdefault((category.casefold(), key.strip().casefold()), []).append((index, value_body(key, value).strip()))
    return lines, settings, metadata


def update_cfg(data, title, description, changes):
    if data and title is None and description is None and not changes:
        return data
    lines, settings, metadata = parse_cfg(data)
    ending = re.search(br'\r\n|\r|\n', data)
    newline = ending.group().decode() if ending else '\n'
    prefix, additions = [], {}
    for key, value in [('title', title), ('description', description)]:
        if value is None or key in metadata and metadata[key][1] == value:
            continue
        line = f'; {key.title()}: {value}{newline}' if value else ''
        if key in metadata:
            index = metadata[key][0]
            original = lines[index]
            prefix_end = original.index(':') + 1
            while prefix_end < len(original) and original[prefix_end] in ' \t':
                prefix_end += 1
            lines[index] = (original[:prefix_end] + value + original[len(original.rstrip('\r\n')):]
                            if value else '')
        elif line:
            prefix.append(line)
    for (category, key), value in changes.items():
        entries = settings.get((category.casefold(), key.casefold()), [])
        if entries:
            if value is None:
                for index, _ in entries:
                    lines[index] = ''
            else:
                # Only the last occurrence is effective. Retain its spelling,
                # whitespace and terminator, and leave earlier occurrences alone.
                index = entries[-1][0]
                left, right = lines[index].split('=', 1)
                body = value_body(key, right)
                start = len(body) - len(body.lstrip())
                end = max(start, len(body.rstrip()))
                lines[index] = left + '=' + body[:start] + value + right[end:]
        elif value is not None:
            additions.setdefault(category, []).append(f'{key}={value}{newline}')

    # Insert new fields in the last matching section, leaving unrelated lines as-is.
    headers = [(index, line.split('[', 1)[1].split(']', 1)[0].strip().casefold())
               for index, line in enumerate(lines) if line.lstrip().startswith('[') and ']' in line]
    ends = {category: end for (_, category), end in zip(headers, [index for index, _ in headers[1:]] + [len(lines)])}
    insertions = []
    for category in list(additions):
        if category.casefold() in ends:
            insertions.append((ends[category.casefold()], additions.pop(category)))
    appending = bool(additions) or any(index == len(lines) for index, _ in insertions)
    for index, entries in sorted(insertions, reverse=True):
        if lines[index - 1] and not lines[index - 1].endswith(('\n', '\r')):
            entries.insert(0, newline)
        lines[index:index] = entries

    text = ''.join(prefix + lines)
    for category, entries in additions.items():
        if text and not text.endswith(('\n', '\r')):
            text += newline
        text += (newline if text else '') + f'[{category}]{newline}' + ''.join(entries)
    if appending and data and not data.endswith((b'\n', b'\r')):
        text = text.removesuffix(newline)
    encoding = 'utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8'
    return text.encode(encoding, errors='surrogateescape')


def read_sidecar(storage, folder, source):
    name = segment(source.rsplit('.', 1)[0] + '.cfg')
    matches = [entry for entry in storage.listing(folder) if entry.name.casefold() == name.casefold()]
    if len(matches) > 1 or matches and matches[0].directory:
        raise StorageError('The matching CFG filename conflicts with an existing item.')
    entry = matches[0] if matches else None
    return (entry.name, entry, read_cfg(storage, folder, entry)) if entry else (name, None, b'')


def read_cfg(storage, folder, entry):
    if entry.size is None or entry.size > MAX_CFG_SIZE:
        raise StorageError('The matching CFG exceeds the 64 KiB limit.')
    stream = BytesIO()
    storage.retrieve(folder + '/' + entry.name, entry.size, stream)
    return stream.getvalue()


def selected_cfg(storage, folder, name):
    entry, = storage.selected(folder, [name])
    if entry.directory or image_format(entry.name) != 'cfg':
        raise StorageError('Select a CFG file.')
    return entry


def cfg_warnings(lines, settings, fields):
    exposed = {(category.casefold(), key.casefold()) for category, key in fields}
    warnings = []
    section = 'no section'
    sections = {}
    for index, line in enumerate(lines):
        if line.lstrip().startswith('[') and ']' in line:
            section = line.split('[', 1)[1].split(']', 1)[0].strip()
        sections[index] = section
    for (category, key), entries in settings.items():
        if (category, key) in exposed:
            continue
        for index, _ in entries:
            name = lines[index].split('=', 1)[0].strip()
            warnings.append((index, f'Line {index + 1} [{sections[index]}] {name}'))
    return [text for _, text in sorted(warnings)]


def valid_override(field, value):
    if field['key'] in MODEM_IDENTITIES:
        return value == field['current']
    if 'min' in field:
        if not isinstance(value, str) or not re.fullmatch(r'-?[0-9]{1,12}', value):
            return False
        value = int(value)
    return permitted_value(field.get('group'), field['key'], field, value)


def title_config(request, storage, args, *, save=False):
    location = args['location']
    folder = storage.directory(location, write=True)
    if storage.in_dnp(folder):
        raise StorageError('CFG editing requires a writable folder outside a DNP image.')
    source, = storage.selected(folder, [args['name']])
    format_name = image_format(source.name)
    if source.directory or not (format_name == 'cfg' or format_name in SOURCE_FORMATS or re.fullmatch(r'p[0-9]{2}', format_name)):
        raise StorageError('Select a CFG file, supported program, floppy image, or CRT cartridge.')
    if format_name == 'cfg':
        name, entry, data = source.name, source, read_cfg(storage, folder, source)
    else:
        name, entry, data = read_sidecar(storage, folder, source.name)
    revision = sha256(data).hexdigest() if entry else None
    if save and args['revision'] != revision:
        raise StorageError('The CFG changed on storage. Reopen it before saving.')
    fields = discovered_fields(request, storage)
    if not save:
        lines, settings, metadata = parse_cfg(data)
        for (category, key), field in fields.items():
            entries = settings.get((category.casefold(), key.casefold()))
            selected = entries[-1][1] if entries else None
            field['selected'] = next((choice for choice in field['values']
                                      if choice.strip().casefold() == selected.casefold()), selected) if entries else None
        return {'filename': name, 'revision': revision,
                'fields': [{k: v for k, v in field.items() if k != 'current'} for field in fields.values()],
                'warnings': cfg_warnings(lines, settings, fields),
                **{key: metadata.get(key, (None, ''))[1] for key in ('title', 'description')}}
    title, description = (args.get(key) for key in ('title', 'description'))
    for key in ('title', 'description'):
        if key not in args:
            continue
        value = args[key]
        if not isinstance(value, str) or len(value.encode('utf-8')) > 240 or re.search(r'[\x00-\x1f\x7f]', value):
            raise StorageError('Title and description must each be a single line of up to 240 UTF-8 bytes.')
    changes = {}
    for change in args['changes']:
        category, key, value = (change[name] for name in ('category', 'key', 'value'))
        field = fields.get((category, key))
        if not field or (value is not None and not valid_override(field, value)) or (category, key) in changes:
            raise StorageError(f'Invalid or unavailable CFG setting [{category}] {key}.')
        changes[category, key] = value
    output = update_cfg(data, title, description, changes)
    if len(output) > MAX_CFG_SIZE:
        raise StorageError('The resulting CFG exceeds the 64 KiB editor limit.')

    def verify_original(path):
        current = BytesIO()
        storage.retrieve(path, len(data), current)
        if sha256(current.getvalue()).hexdigest() != revision:
            raise StorageError('The CFG changed on storage. Reopen it before saving.')

    storage.upload(location, name, BytesIO(output), len(output), asdict(entry) if entry else None,
                   before_replace=verify_original if entry else None)
    return name


def launch_settings(request, storage, data, *, explicit_roms=None, warnings=None):
    lines, settings, _ = parse_cfg(data)
    indexes = {index for entries in settings.values() for index, _ in entries}
    for index, line in enumerate(lines):
        if (index not in indexes and line.strip() and not line.lstrip().startswith((';', '#'))
                and not re.fullmatch(r'\[[^\]\r\n]+\][ \t]*', line.strip())):
            raise StorageError(f'Invalid CFG syntax on line {index + 1}.')
    allowed = {(category.casefold(), key.casefold()): (category, key)
               for category, keys in FIELDS.items() for key in keys}
    fields = discovered_fields(request, storage, {allowed[key] for key in settings if key in allowed})
    skipped = cfg_warnings(lines, settings, fields)
    if warnings is not None:
        warnings.extend(skipped)
    changes, original = {}, {}
    for key, entries in settings.items():
        if key not in allowed or allowed[key] not in fields:
            continue
        category, item = allowed[key]
        field = fields[category, item]
        if type(field['current']) not in (str, int):
            raise StorageError(f'The C64U does not expose {category} / {item}.')
        choices = {value.strip().casefold(): value for value in field['values']}
        for index, value in entries:
            if 'maxLength' in field or field.get('numeric'):
                choice = value if valid_override(field, value) else None
            else:
                choice = choices.get(value.casefold())
            if type(field['current']) is int and choice is not None:
                choice = int(choice)
            if choice is None:
                if item in ULTISID_ADDRESS_FIELDS and value.upper() in SID_ADDRESSES and value.upper() not in CFG_SID_ADDRESSES:
                    raise StorageError(f'{item} on CFG line {index + 1} overlaps cartridge I/O space. '
                                       'Choose a SID address from $D400 through $D7E0 or Unmapped.')
                raise StorageError(f'Invalid value for {item} on CFG line {index + 1}.')
        if item in SYSTEM_ROMS and explicit_roms is not None:
            explicit_roms[item] = (field['current'], choice)
        if str(field['current']) != str(choice):
            changes.setdefault(category, {})[item] = choice
            original.setdefault(category, {})[item] = field['current']
    if warnings is None and skipped:
        raise ConfigReviewRequired(cfg_review('CFG', data, skipped, changes))
    check_expansion(request, changes)
    preflight(request, storage, changes)
    return changes, original


def check_expansion(request, changes):
    cartridge = changes.get(KERNAL_CATEGORY, {})
    mapping = changes.get(MODEM, {}).get(ACIA_MAPPING)
    for address, (key, label) in ACIA_EXPANSION_CONFLICTS.items():
        if mapping and mapping.startswith(address + '/'):
            route = f"/v1/configs/{quote(KERNAL_CATEGORY)}/{quote(key, safe='')}"
            state = request('GET', route, 'ACIA conflict check').get(KERNAL_CATEGORY, {}).get(key, {})
            if state.get('current') != 'Disabled' or cartridge.get(key, 'Disabled') != 'Disabled':
                raise StorageError(f'Disable {label} before mapping the ACIA at ${address}.')
        if cartridge.get(key) in (None, 'Disabled'):
            continue
        # Even if this file moves the modem, never create a transient overlap.
        route = f"/v1/configs/{quote(MODEM)}/{quote(ACIA_MAPPING, safe='')}"
        payload = request('GET', route, 'CFG expansion compatibility check', allow_missing=True) or {}
        current = payload.get(MODEM, {}).get(ACIA_MAPPING, {}).get('current')
        if current not in ACIA_MAPPINGS:
            raise StorageError(f'Could not verify the ACIA mapping before enabling {label}.')
        if current.startswith(address + '/'):
            raise StorageError(f'{label} conflicts with the ACIA mapping at ${address}.')


NETWORK = 'Network Settings'
SID_SOCKETS = 'SID Sockets Configuration'
LINK_SETTINGS = {'Ethernet Settings', 'WiFi settings'}
LINK_KEYS = {'FTP File Service', 'Web Remote Control Service', 'Network Password'}


def link_change(changes):
    return bool(LINK_SETTINGS.intersection(changes) or LINK_KEYS.intersection(changes.get(NETWORK, {})))


def preflight(request, storage, changes):
    cart = changes.get(KERNAL_CATEGORY, {})
    if 'Fast Reset' in cart and sum(map(len, changes.values())) > 1:
        raise StorageError('Apply Fast Reset separately. It requires a verified KERNAL and a reboot.')
    if link_change(changes) and (len(changes) > 1 or
            'Network Password' in changes.get(NETWORK, {}) and len(changes[NETWORK]) > 1):
        raise StorageError('Apply connection changes in a separate CFG category and password changes alone.')
    if 'Output file' in changes.get('Printer Settings', {}):
        _, folder, _ = output_location(storage, changes['Printer Settings']['Output file'])
        storage.listing(folder)
    if (cart.get('REU Preload') == 'Enabled' or 'REU Preload Image' in cart or 'REU Preload Offset' in cart
            or cart.get('RAM Expansion Unit') == 'Enabled' or 'REU Size' in cart):
        active = request('GET', '/v1/configs/' + quote(KERNAL_CATEGORY), 'REU preload check')[KERNAL_CATEGORY]
        target = {**active, **cart}
        if target.get('REU Preload') != 'Disabled':
            if cart.get('REU Preload') != 'Enabled' and ('REU Size' in cart or 'RAM Expansion Unit' in cart):
                raise StorageError('Review REU Preload explicitly before changing the active REU.')

            image = target.get('REU Preload Image', '')
            if not image.startswith('/') or '..' in image.split('/'):
                raise StorageError('Choose a valid REU preload image.')
            folder, name = image.rsplit('/', 1)
            entry, = storage.selected(folder, [segment(name)])
            if entry.directory or not entry.size:
                raise StorageError('Choose a nonempty REU preload image.')
    if SID_SOCKETS in changes:
        if len(changes) != 1:
            raise StorageError('Apply physical SID socket settings separately from other CFG changes.')
        state = request('GET', '/v1/configs/' + quote(SID_SOCKETS), 'SID socket check')[SID_SOCKETS]
        for key, value in changes[SID_SOCKETS].items():
            if value != 'Disabled' and state.get('SID Detected Socket ' + key.split()[2]) not in ('6581', '8580'):
                raise StorageError('Check the installed SID before changing its socket settings.')


class ConfigReviewRequired(Exception):
    def __init__(self, review):
        self.review = review


def cfg_review(name, data, warnings, changes, *, sidecar=False, previous=None):
    risks = []
    cart = changes.get(KERNAL_CATEGORY, {})
    reset = 'Fast Reset' in cart
    if sidecar and (reset or link_change(changes)):
        raise StorageError('Use Load Config separately for reboot or connection changes before launching.')
    if reset:
        risks.append('Fast Reset reboots the C64. Save your work first.')
    if link_change(changes):
        risks.append('Network changes can disconnect Manager and prevent verification or rollback. '
                     'Make sure you have local access to the C64U menu.')
    if NETWORK in changes:
        risks.append('Review network access and service settings before applying.')
    if MODEM in changes:
        risks.append('Modem settings restart the listener. Confirm all modem calls have ended.')
    if SID_SOCKETS in changes:
        risks.append('Check the physical SID and electrical settings for compatibility.')
    if any(key.startswith('REU Preload') and value != 'Disabled' for key, value in cart.items()):
        risks.append('Preload can overwrite REU memory. Back it up first.')
    if 'REU Size' in cart or 'RAM Expansion Unit' in cart:
        risks.append('Changing REU size or mode can discard its contents. Back up the REU first.')
    if cart.keys() - {'REU Size', 'RAM Expansion Unit', 'REU Preload', MAP_ULTIMATE_AUDIO,
                      'DMA Load Mimics ID:', *SYSTEM_ROMS}:
        risks.append('Cartridge or command interface changes can affect running programs and bus access.')
    if changes.get('U64 Specific Settings', {}).keys() - set(REVIEW_GROUPS['cpu'][1]) - {'Joystick Swapper', 'System Mode'}:
        risks.append('Review video, power and hardware changes. Output or device operation may be affected.')
    if {'User Interface Settings', 'Data Streams', 'SID Addressing', 'Printer Settings'} & changes.keys():
        risks.append('Review peripheral and system changes before continuing.')
    if not warnings and not risks:
        return None
    token = sha256(data + repr((name, warnings, changes, risks, previous)).encode()).hexdigest()
    return {'filename': name, 'warnings': warnings, 'risks': risks, 'token': token,
            'changes': [f'[{category}] {key} = ' + ('••••' if key == 'Network Password' else str(value))
                        for category, items in changes.items() for key, value in items.items()]}


def require_review(review, confirmation):
    if review and confirmation is None:
        raise ConfigReviewRequired(review)
    if confirmation != (review and review['token']):
        raise StorageError('The CFG or available settings changed. Review the configuration again.')


def apply_settings(request, values):
    if 'Output file' in values.get('Printer Settings', {}):
        category = 'Printer Settings'
        state = request('GET', '/v1/configs/' + quote(category), 'printer status')[category]
        if state.get('IEC printer') == 'Enabled':
            apply_settings(request, {category: {'IEC printer': 'Disabled'}})
            try:
                apply_settings_batch(request, values)
            finally:
                if 'IEC printer' not in values[category]:
                    apply_settings(request, {category: {'IEC printer': 'Enabled'}})
            return
    apply_settings_batch(request, values)


def apply_settings_batch(request, values):
    request('POST', '/v1/configs', 'session CFG update', json_body=values)
    for category, items in values.items():
        current = request('GET', '/v1/configs/' + quote(category), 'CFG readback').get(category, {})
        for key, expected in items.items():
            actual = current.get(key)
            if isinstance(actual, dict):
                actual = actual.get('current')
            if str(actual) != str(expected):
                raise StorageError(f'The C64U did not confirm {category} / {key}.')


@contextmanager
def launch_configuration(request, storage, folder, source, check, *, confirmation=None, modem_probe=None):
    """Apply supported sidecar settings and restore them on pre-launch failure."""
    name, entry, data = read_sidecar(storage, folder, source)
    if not entry:
        require_review(None, confirmation)
        yield False
        return
    with applied_configuration(request, storage, name, data, check, confirmation=confirmation,
                               modem_probe=modem_probe) as changes:
        yield bool(changes)


def rom_digest(storage, key, name):
    if name:
        return storage.digest('/Flash/roms/' + segment(name), SYSTEM_ROMS[key]).hex()
    return {KERNAL_FIELD: STANDARD_HASH, BASIC_ROM: BASIC_HASH}[key]


def active_rom_hash(request, key, storage, name):
    if key == KERNAL_FIELD:
        return kernal_hash(request, storage, name)
    return basic_hash(request)


def reboot_into_roms(request, expected, storage):
    request('PUT', '/v1/machine:reboot', 'CFG system ROM activation reboot')
    deadline = monotonic() + 8
    while True:
        try:
            current = request('GET', '/v1/configs/' + quote(KERNAL_CATEGORY), 'system ROM readback')[KERNAL_CATEGORY]
            if all((current[key].get('current') if isinstance(current.get(key), dict) else current.get(key)) == name
                   and (digest is None or active_rom_hash(request, key, storage, name) == digest)
                   for key, (name, digest) in expected.items()):
                return
        except StorageError:
            if monotonic() >= deadline:
                raise
        if monotonic() >= deadline:
            raise StorageError('The C64U did not activate the requested system ROMs.')
        sleep(.25)


def load_config(request, storage, args, check, *, modem_probe=None):
    folder = storage.directory(args['location'])
    entry = selected_cfg(storage, folder, args['name'])
    data = read_cfg(storage, folder, entry)
    explicit_roms = {}
    try:
        warnings = []
        changes, previous = launch_settings(request, storage, data, explicit_roms=explicit_roms, warnings=warnings)
        review = cfg_review(entry.name, data, warnings, changes, previous=previous)
        check(changes)
        active, expected, restore_names = {}, {}, {}
        reboot = None
        for key, (configured, selected) in explicit_roms.items():
            if key == CHAR_ROM:
                # Ordinary REST reads see I/O in the character ROM window.
                if configured != selected:
                    active[key], expected[key] = (configured, None), (selected, None)
            else:
                active[key] = (configured, active_rom_hash(request, key, storage, configured))
                expected[key] = (selected, rom_digest(storage, key, selected))
        if any(digest is None or digest != expected[key][1] for key, (_, digest) in active.items()):
            drive_status(request, require_empty=True)
            reboot = sha256(data + repr((active, expected)).encode()).hexdigest()
        if reboot and (link_change(changes) or 'Fast Reset' in changes.get(KERNAL_CATEGORY, {})):
            raise StorageError('Activate the system ROM separately before changing connectivity or Fast Reset.')
        if args.get('preview') is True:
            return {'rebootConfirmation': reboot, 'cfgReview': review}
        require_review(review, args.get('cfgConfirmation'))
        if args.get('rebootConfirmation') != reboot:
            raise StorageError('Review and confirm the system ROM reboot before loading this CFG.')
        if reboot:
            for key, (configured, digest) in active.items():
                if digest is not None and rom_digest(storage, key, configured) != digest:
                    candidates = discovered_fields(request, storage, {(KERNAL_CATEGORY, key)})[
                        KERNAL_CATEGORY, key]['values']
                    match = next((name for name in candidates if rom_digest(storage, key, name) == digest), None)
                    if match is None:
                        raise StorageError(f'The active {FIELDS[KERNAL_CATEGORY][key]} is not registered '
                                           'and could not be restored after a failed reboot.')
                    restore_names[key] = match
    except (StorageError, OSError, error_perm) as error:
        raise StorageError(f'{entry.name}: {error}') from error
    cart = changes.get(KERNAL_CATEGORY, {})
    if 'Fast Reset' in cart:
        manage_configurations(request, {'group': 'system-bus', 'values': cart,
                                        'expected': previous[KERNAL_CATEGORY], 'confirmed': True},
                              save=True, storage=storage)
        return {KERNAL_CATEGORY: ['Fast Reset']}
    if link_change(changes):
        # Never replay a write or send credentials to a potentially readdressed device.
        try:
            apply_settings(request, changes)
        except (StorageError, OSError) as error:
            raise StorageError('Connection change unconfirmed. Verify the C64U locally before reconnecting.') from error
        return {category: list(items) for category, items in changes.items()}
    reboot_attempted = False

    def restore_roms():
        if not reboot_attempted:
            return
        try:
            if restore_names:
                apply_settings(request, {KERNAL_CATEGORY: restore_names})
            reboot_into_roms(request, {key: (restore_names.get(key, configured), digest)
                                       for key, (configured, digest) in active.items()}, storage)
        finally:
            if restore_names:
                apply_settings(request, {KERNAL_CATEGORY: {key: active[key][0] for key in restore_names}})

    with apply_configuration(request, entry.name, changes, previous, restore=restore_roms, modem_probe=modem_probe):
        if reboot:
            reboot_attempted = True
            reboot_into_roms(request, expected, storage)
    return {category: list(items) for category, items in changes.items()}


@contextmanager
def applied_configuration(request, storage, name, data, check, *, confirmation=None, modem_probe=None):
    try:
        warnings = []
        changes, previous = launch_settings(request, storage, data, warnings=warnings)
        check(changes)
        require_review(cfg_review(name, data, warnings, changes, sidecar=True, previous=previous), confirmation)
    except (StorageError, OSError, error_perm) as error:
        raise StorageError(f'{name}: {error}') from error
    with apply_configuration(request, name, changes, previous, modem_probe=modem_probe):
        yield changes


@contextmanager
def apply_configuration(request, name, changes, previous, *, restore=None, modem_probe=None):
    def modem_update(target, expected):
        manage_configurations(request, {'group': 'modem', 'values': target[MODEM],
                                        'expected': expected[MODEM], 'confirmed': True},
                              save=True, modem_probe=modem_probe)

    ordinary = {key: value for key, value in changes.items() if key != MODEM}
    rollback = {key: value for key, value in previous.items() if key != MODEM}
    modem_changed = False
    try:
        if ordinary:
            apply_settings(request, ordinary)
        if MODEM in changes:
            modem_update(changes, previous)
            modem_changed = True
        yield
    except (StorageError, OSError, error_perm) as error:
        failures = []
        # Undo the modem first so a restored expansion does not overlap it.
        if modem_changed:
            try:
                modem_update(previous, changes)
            except (StorageError, OSError) as failure:
                failures.append(str(failure))
        try:
            if rollback:
                pending = {}
                for category, items in rollback.items():
                    live = request('GET', '/v1/configs/' + quote(category), 'CFG recovery check').get(category, {})
                    for key, original in items.items():
                        actual = live.get(key)
                        if isinstance(actual, dict):
                            actual = actual.get('current')
                        if actual == original:
                            continue
                        if actual != ordinary[category][key]:
                            raise StorageError('A CFG field changed independently. Refresh before recovery.')
                        if category == SID_SOCKETS or key == 'UserPort Power Enable':
                            raise StorageError('Review physical settings locally. Power changes are never replayed.')
                        pending.setdefault(category, {})[key] = original
                if pending:
                    apply_settings(request, pending)
            if restore:
                restore()
        except (StorageError, OSError) as failure:
            failures.append(str(failure))
        if failures:
            raise StorageError(f'{name}: {error} Could not confirm restoration of the previous settings. '
                               + ' '.join(failures)) from error
        note = ' Previous CFG settings verified.' if rollback else ''
        raise StorageError(f'{name}: {error}{note}') from error
