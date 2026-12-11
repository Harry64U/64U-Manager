# SPDX-License-Identifier: CC0-1.0
"""Edit native per-title CFG files and apply supported launch settings."""
from contextlib import contextmanager
from dataclasses import asdict
from ftplib import error_perm
from hashlib import sha256
from io import BytesIO
from time import monotonic, sleep
from urllib.parse import quote
import re

from configurations import ACIA_EXPANSION_CONFLICTS, ACIA_MAPPING, ACIA_MAPPINGS, GROUPS, SID_ADDRESSES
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
FIELDS = {
    'U64 Specific Settings': {'System Mode': 'Video Mode', 'Joystick Swapper': 'Joystick Input'},
    KERNAL_CATEGORY: {KERNAL_FIELD: 'KERNAL ROM', BASIC_ROM: 'BASIC ROM', CHAR_ROM: 'Character ROM', 'RAM Expansion Unit': 'REU Status', 'REU Size': 'REU Size',
                      MAP_ULTIMATE_AUDIO: 'Map Ultimate Audio'},
    **{category: {'Drive': 'Drive Status', 'Drive Type': 'Drive Type', 'Drive Bus ID': 'Drive Number',
                   **{drive_field(model): f'{model} ROM' for model in STANDARD}}
       for category in DRIVE_CATEGORIES.values()},
    'SoftIEC Drive Settings': {'IEC Drive': 'Software IEC', 'Soft Drive Bus ID': 'Drive Number'},
    'Printer Settings': {'IEC printer': 'Printer Status'},
}
PROGRAM_GROUPS = {
    (category, key): group
    for group, (category, names) in GROUPS.items()
    for key in names
    if key != 'Menu Mouse Navigation'
}
PROGRAM_GROUPS.update({
    ('U64 Specific Settings', key): 'cpu'
    for key in ('Turbo Control', 'CPU Speed', 'Badline Timing', 'SuperCPU Detect (D0BC)')
})
PROGRAM_GROUPS.update({
    ('UltiSID Configuration', f'UltiSID {sid} {key}'): 'ultisid'
    for key in ('Filter Curve', 'Filter Resonance', 'Combined Waveforms', 'Digis Level')
    for sid in (1, 2)
})
PROGRAM_GROUPS.update({
    (category, key): category
    for category in DRIVE_CATEGORIES.values()
    for key in ('Extra RAM', 'Disk swap delay', 'D64 Geos Copy Protection', 'Track Twist')
})
PROGRAM_GROUPS.update({
    ('Printer Settings', key): 'Printer Settings'
    for key in ('Emulation', 'Commodore charset', 'Epson charset', 'IBM table 2')
})
PROGRAM_GROUPS.update({
    ('SID Addressing', key): 'sid-addressing'
    for key in (*ULTISID_ADDRESS_FIELDS, 'UltiSID Range Split', 'Auto Address Mirroring')
})
PROGRAM_GROUPS['Tape Settings', 'Tape Playback Rate'] = 'Tape Settings'
PROGRAM_GROUPS[KERNAL_CATEGORY, 'DMA Load Mimics ID:'] = 'system'
PROGRAM_GROUPS[KERNAL_CATEGORY, MAP_ULTIMATE_AUDIO] = 'cartridge'
for category, key in PROGRAM_GROUPS:
    FIELDS.setdefault(category, {}).setdefault(key, key)
METADATA = re.compile(br'^;[ \t]*(Title|Description):[ \t]*(.*)$', re.I)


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
            choices = setting.get('values')
            if key in SYSTEM_ROMS:
                choices = system_rom_choices(storage, key, setting.get('presets', []), roms, basic_candidates)
            elif key.startswith('ROM for '):
                model = key.split()[2]
                choices = [name for name in setting.get('presets', []) if compatible_drive_file(model, name, roms.get(name))]
            elif not isinstance(choices, list):
                low, high = setting.get('min'), setting.get('max')
                choices = list(range(low, high + 1)) if type(low) is type(high) is int and 0 <= high - low <= max_numeric_span else []
            values = list(dict.fromkeys(str(value) for value in choices
                                         if type(value) in (str, int) and not re.search(r'[\x00-\x1f\x7f]', str(value))))
            if key == 'System Mode':
                values = [mode for mode in VIDEO_MODES if mode in values]
            if key in ULTISID_ADDRESS_FIELDS:
                values = [value for value in values if value in CFG_SID_ADDRESSES]
            if key == MAP_ULTIMATE_AUDIO:
                values = [value for value in ('Enabled', 'Disabled') if value in values]
            if values:
                fields[category, key] = {'category': category, 'key': key, 'label': names[key],
                                         'values': values, 'current': setting.get('current')}
                if (category, key) in PROGRAM_GROUPS:
                    fields[category, key]['group'] = PROGRAM_GROUPS[category, key]
    return fields


def parse_cfg(data):
    text = data.decode('utf-8', errors='surrogateescape')
    parts = text.split('\n')
    lines = [line + '\n' for line in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    category, settings, metadata = '', {}, {}
    for index, line in enumerate(lines):
        clean = line.rstrip('\r\n')
        if not category:
            match = METADATA.fullmatch(clean.encode('utf-8', errors='surrogateescape'))
            if match:
                key, value = match.groups()
                metadata.setdefault(key.decode('ascii').lower(), (index, value.decode('utf-8', 'replace')))
        if clean.startswith('[') and ']' in clean:
            category = clean[1:clean.index(']')]
        elif category and not clean.startswith((';', '#')) and '=' in clean:
            key, value = clean.split('=', 1)
            settings.setdefault((category.casefold(), key.strip().casefold()), []).append((index, value.strip()))
    return lines, settings, metadata


def update_cfg(data, title, description, changes):
    if data and title is None and description is None and not changes:
        return data
    lines, settings, metadata = parse_cfg(data)
    newline = '\r\n' if b'\r\n' in data else '\n'
    prefix, additions = [], {}
    for key, value in [('title', title), ('description', description)]:
        if value is None or key in metadata and metadata[key][1] == value:
            continue
        line = f'; {key.title()}: {value}{newline}' if value else ''
        if key in metadata:
            lines[metadata[key][0]] = line
        elif line:
            prefix.append(line)
    for (category, key), value in changes.items():
        entries = settings.get((category.casefold(), key.casefold()), [])
        if entries:
            for index, _ in entries:
                lines[index] = ''
            if value is not None:
                lines[entries[-1][0]] = f'{key}={value}{newline}'
        elif value is not None:
            additions.setdefault(category, []).append(f'{key}={value}{newline}')

    # Insert new fields in the last matching section, leaving unrelated lines as-is.
    headers = [(index, line[1:line.index(']')].casefold()) for index, line in enumerate(lines)
               if line.startswith('[') and ']' in line]
    ends = {category: end for (_, category), end in zip(headers, [index for index, _ in headers[1:]] + [len(lines)])}
    insertions = []
    for category in list(additions):
        if category.casefold() in ends:
            insertions.append((ends[category.casefold()], additions.pop(category)))
    for index, entries in sorted(insertions, reverse=True):
        if lines[index - 1] and not lines[index - 1].endswith('\n'):
            entries.insert(0, newline)
        lines[index:index] = entries

    text = ''.join(prefix + lines)
    for category, entries in additions.items():
        if text and not text.endswith('\n'):
            text += newline
        text += (newline if text else '') + f'[{category}]{newline}' + ''.join(entries)
    return (text if text.endswith('\n') else text + newline).encode('utf-8', errors='surrogateescape')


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
        _, settings, metadata = parse_cfg(data)
        for (category, key), field in fields.items():
            entries = settings.get((category.casefold(), key.casefold()))
            selected = entries[-1][1] if entries else None
            field['selected'] = next((choice for choice in field['values']
                                      if choice.strip().casefold() == selected.casefold()), selected) if entries else None
        return {'filename': name, 'revision': revision, 'fields': list(fields.values()),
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
        if not field or value is not None and value not in field['values'] or (category, key) in changes:
            raise StorageError('A selected CFG setting or value is unavailable.')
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


def launch_settings(request, storage, data, *, explicit_roms=None):
    lines, settings, _ = parse_cfg(data)
    indexes = {index for entries in settings.values() for index, _ in entries}
    if data and not data.endswith(b'\n'):
        raise StorageError('End the CFG with a newline.')
    for index, line in enumerate(lines):
        if (index not in indexes and line.strip() and not line.startswith((';', '#'))
                and not re.fullmatch(r'\[[^\]\r\n]+\][ \t]*', line.rstrip('\r\n'))):
            raise StorageError(f'Invalid CFG syntax on line {index + 1}.')
    allowed = {(category.casefold(), key.casefold()): (category, key)
               for category, keys in FIELDS.items() for key in keys}
    for key, entries in settings.items():
        if key not in allowed:
            raise StorageError(f'The setting on CFG line {entries[0][0] + 1} is not supported by 64U Manager.')
    fields = discovered_fields(request, storage, {allowed[key] for key in settings})
    changes, original = {}, {}
    for key, entries in settings.items():
        category, item = allowed[key]
        field = fields.get((category, item))
        if not field or type(field['current']) not in (str, int):
            raise StorageError(f'The C64U does not expose {category} / {item}.')
        choices = {value.strip().casefold(): value for value in field['values']}
        for index, value in entries:
            choice = choices.get(value.casefold())
            if choice is None:
                if item in ULTISID_ADDRESS_FIELDS and value.upper() in SID_ADDRESSES and value.upper() not in CFG_SID_ADDRESSES:
                    raise StorageError(f'{item} on CFG line {index + 1} overlaps cartridge I/O space. '
                                       'Choose a SID address from $D400 through $D7E0 or Unmapped.')
                raise StorageError(f'Invalid value for {item} on CFG line {index + 1}.')
        if item == MAP_ULTIMATE_AUDIO and choice == 'Enabled':
            modem = 'Modem Settings'
            route = f"/v1/configs/{quote(modem)}/{quote(ACIA_MAPPING, safe='')}"
            payload = request('GET', route, 'CFG expansion compatibility check', allow_missing=True) or {}
            mapping = payload.get(modem, {}).get(ACIA_MAPPING, {}).get('current')
            if mapping not in ACIA_MAPPINGS:
                raise StorageError('Could not verify the ACIA mapping before enabling Ultimate Audio.')
            if mapping.startswith('DF80/'):
                raise StorageError('Map Ultimate Audio conflicts with the ACIA mapping at $DF80.')
        if item in SYSTEM_ROMS and explicit_roms is not None:
            explicit_roms[item] = (field['current'], choice)
        if str(field['current']) != choice:
            changes.setdefault(category, {})[item] = choice
            original.setdefault(category, {})[item] = field['current']
    return changes, original


def apply_settings(request, values):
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
def launch_configuration(request, storage, folder, source, check):
    """Apply supported sidecar settings and restore them on pre-launch failure."""
    name, entry, data = read_sidecar(storage, folder, source)
    if not entry:
        yield False
        return
    with applied_configuration(request, storage, name, data, check) as changes:
        yield bool(changes)


def rom_digest(storage, key, name):
    if name:
        return storage.digest('/Flash/roms/' + segment(name), SYSTEM_ROMS[key]).hex()
    return {KERNAL_FIELD: STANDARD_HASH, BASIC_ROM: BASIC_HASH}[key]


def active_rom_hash(request, key):
    if key == KERNAL_FIELD:
        return kernal_hash(request)
    return basic_hash(request)


def reboot_into_roms(request, expected):
    request('PUT', '/v1/machine:reboot', 'CFG system ROM activation reboot')
    deadline = monotonic() + 8
    while True:
        try:
            current = request('GET', '/v1/configs/' + quote(KERNAL_CATEGORY), 'system ROM readback')[KERNAL_CATEGORY]
            if all((current[key].get('current') if isinstance(current.get(key), dict) else current.get(key)) == name
                   and (digest is None or active_rom_hash(request, key) == digest)
                   for key, (name, digest) in expected.items()):
                return
        except StorageError:
            if monotonic() >= deadline:
                raise
        if monotonic() >= deadline:
            raise StorageError('The C64U did not activate the requested system ROMs.')
        sleep(.25)


def load_config(request, storage, args, check):
    folder = storage.directory(args['location'])
    entry = selected_cfg(storage, folder, args['name'])
    data = read_cfg(storage, folder, entry)
    explicit_roms = {}
    try:
        changes, previous = launch_settings(request, storage, data, explicit_roms=explicit_roms)
        check(changes)
        active, expected, restore_names = {}, {}, {}
        reboot = None
        for key, (configured, selected) in explicit_roms.items():
            if key == CHAR_ROM:
                # Ordinary REST reads see I/O in the character ROM window.
                if configured != selected:
                    active[key], expected[key] = (configured, None), (selected, None)
            else:
                active[key] = (configured, active_rom_hash(request, key))
                expected[key] = (selected, rom_digest(storage, key, selected))
        if any(digest is None or digest != expected[key][1] for key, (_, digest) in active.items()):
            drive_status(request, require_empty=True)
            reboot = sha256(data + repr((active, expected)).encode()).hexdigest()
        if args.get('preview') is True:
            return {'rebootConfirmation': reboot}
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
    reboot_attempted = False

    def restore_roms():
        if not reboot_attempted:
            return
        try:
            if restore_names:
                apply_settings(request, {KERNAL_CATEGORY: restore_names})
            reboot_into_roms(request, {key: (restore_names.get(key, configured), digest)
                                       for key, (configured, digest) in active.items()})
        finally:
            if restore_names:
                apply_settings(request, {KERNAL_CATEGORY: {key: active[key][0] for key in restore_names}})

    with apply_configuration(request, entry.name, changes, previous, restore=restore_roms):
        if reboot:
            reboot_attempted = True
            reboot_into_roms(request, expected)
    return {category: list(items) for category, items in changes.items()}


@contextmanager
def applied_configuration(request, storage, name, data, check):
    try:
        changes, previous = launch_settings(request, storage, data)
        check(changes)
    except (StorageError, OSError, error_perm) as error:
        raise StorageError(f'{name}: {error}') from error
    with apply_configuration(request, name, changes, previous):
        yield changes


@contextmanager
def apply_configuration(request, name, changes, previous, *, restore=None):
    try:
        if changes:
            apply_settings(request, changes)
        yield
    except (StorageError, OSError, error_perm) as error:
        try:
            if previous:
                apply_settings(request, previous)
            if restore:
                restore()
        except (StorageError, OSError) as rollback:
            raise StorageError(f'{name}: {error} Could not confirm restoration of the previous settings. {rollback}') from error
        raise StorageError(f'{name}: {error}') from error
