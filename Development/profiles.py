# SPDX-License-Identifier: GPL-2.0-or-later
"""SD-backed configuration profiles and verified session-only restoration."""
from copy import deepcopy
from dataclasses import asdict
from ftplib import Error as FTPError
from io import BytesIO
from hashlib import sha256
import json
import re
from uuid import uuid4
from time import monotonic
from urllib.parse import quote

from configurations import (ACIA_MAPPING, ACIA_MAPPINGS, ADDITIONAL_FIELDS, DRIVE_QUALIFICATION,
                            GROUPS, REVIEW_GROUPS)
import drive_reservations as reservations
from settings_catalogue import describe
from live_fs import StorageError, segment
from rom_switch import (DRIVE_CATEGORIES, KERNAL_CATEGORY, STANDARD,
                        drive_field, drive_roms_match, drive_status)
from printer import CATEGORY as PRINTER, FIELDS as PRINTER_FIELDS
from title_config import (BASIC_ROM, CHAR_ROM, KERNAL_FIELD, MAP_ULTIMATE_AUDIO, active_rom_hash, apply_settings,
                          discovered_fields, reboot_into_roms, rom_digest, FIELDS as CFG_FIELDS)

SCHEMA = '64u-manager.profile/1'
CPU = 'U64 Specific Settings'
SID = 'SID Addressing'
TURBO = 'Turbo Control'
REU = 'RAM Expansion Unit'
SYSTEM_KEYS = (KERNAL_FIELD, BASIC_ROM, CHAR_ROM)
DRIVE_ROMS = tuple(drive_field(model) for model in STANDARD)
ROM_FIELDS = {KERNAL_CATEGORY: SYSTEM_KEYS, **dict.fromkeys(DRIVE_CATEGORIES.values(), DRIVE_ROMS)}
POWER_LEDS = tuple(ADDITIONAL_FIELDS['led'])
DRIVE_IDENTITY = ('Drive', 'Drive Type', 'Drive Bus ID')
PRINTER_KEYS = tuple(key for name, key in PRINTER_FIELDS.items() if name != 'output')
NUMBERS = {'Mouse Sensitivity', 'Mouse Wheel Sensitivity', 'Strip Intensity', 'Disk swap delay',
           'Track Twist', 'Drive Bus ID', 'DMA Load Mimics ID:', *(PRINTER_FIELDS[name] for name in ('device', 'height', 'margin'))}
FIELDS = {
    CPU: ('Joystick Swapper', *GROUPS['input'][1], *REVIEW_GROUPS['cpu'][1], 'System Mode',
          'HDMI Scan Resolution', 'Digital Video Mode', 'HDMI Scan lines', *POWER_LEDS,
          *REVIEW_GROUPS['sid-player'][1], 'UserPort Power Enable'),
    KERNAL_CATEGORY: (REU, 'REU Size', *SYSTEM_KEYS, MAP_ULTIMATE_AUDIO, 'DMA Load Mimics ID:'),
    **dict(GROUPS[group] for group in ('audio', 'speaker', 'led', 'keyboard')),
    **dict([REVIEW_GROUPS['ultisid']]),
    SID: ('UltiSID 1 Address', 'UltiSID 2 Address', 'UltiSID Range Split', 'Auto Address Mirroring', 'Paddle Override'),
    'Tape Settings': ('Tape Playback Rate',),
    'User Interface Settings': ('Interface Type', 'Navigation Style', 'Color Scheme',
                                'Ulticopy Uses disk name', 'Filename overflow squeeze', 'Temp Subfolders'),
    PRINTER: PRINTER_KEYS,
    'SoftIEC Drive Settings': ('Log Every Operation',),
    **dict.fromkeys(DRIVE_CATEGORIES.values(), (*DRIVE_IDENTITY, *DRIVE_QUALIFICATION, *DRIVE_ROMS)),
}
# Profile-only controls share the CFG field renderer without extending what a CFG can change.
EDITOR_GROUPS = {
    **{(CPU, key): ('power-leds', f'Power LED Output {i}') for i, key in enumerate(POWER_LEDS, 1)},
    **{(CPU, key): ('sid-player', label) for key, label in zip(REVIEW_GROUPS['sid-player'][1],
                                                           ('SID Player Autoconfig', 'Allow UltiSID Autoconfig'))},
    **{(CPU, key): ('video-output', label) for key, label in (
        ('HDMI Scan Resolution', 'HDMI Scan Resolution'), ('Digital Video Mode', 'Digital Video Mode'),
        ('HDMI Scan lines', 'HDMI Scan Lines'))},
    (CPU, 'UserPort Power Enable'): ('hardware', 'UserPort Power Enable'),
    ('SoftIEC Drive Settings', 'Log Every Operation'): ('iec-diagnostics', 'Log Every Operation'),
    (CPU, 'Menu Mouse Navigation'): ('input', 'Menu Mouse Navigation'),
    (SID, 'Paddle Override'): ('input', 'Paddle Override'),
    **{('User Interface Settings', key): ('native-menu', label) for key, label in zip(FIELDS['User Interface Settings'],
        ('Interface Type', 'Navigation Style', 'Color Scheme', 'Ulticopy Uses Disk Name',
         'Filename Overflow Squeeze', 'Temp Subfolders'))},
    **{(PRINTER, PRINTER_FIELDS[name]): ('Printer Settings', label) for name, label in (
        ('device', 'Printer Device Number'), ('format', 'Output Type'), ('density', 'Ink Density'),
        ('height', 'Page Height'), ('margin', 'Page Top Margin'), ('commodore', 'Commodore Charset'),
        ('epson', 'Epson Charset'), ('ibm', 'IBM Table 2'))},
    **{(category, key): (category, label) for category in DRIVE_CATEGORIES.values() for key, label in (
        ('Resets when C64 resets', 'Resets When C64 Resets'), ('Freezes in menu', 'Freezes in Menu'),
        ('GCR Save Align Tracks', 'GCR Save Align Tracks'), ('Leave Menu on Mount', 'Leave Menu on Mount'))},
}


def profile_name(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 80 or not value.isprintable():
        raise StorageError('Enter a profile name with 1 to 80 printable characters.')
    return value.strip()


def validate_values(values):
    if not isinstance(values, dict) or not values.keys() <= FIELDS.keys():
        raise StorageError('The profile contains unsupported configuration categories.')
    for category, items in values.items():
        if not isinstance(items, dict) or not items.keys() <= set(FIELDS[category]):
            raise StorageError(f'The profile contains unsupported settings in {category}.')
        for key, value in items.items():
            if key in NUMBERS:
                valid = type(value) is int and 0 <= value <= 255
            else:
                valid = isinstance(value, str) and len(value) <= 80 and (value == '' or value.isprintable())
            if not valid:
                raise StorageError(f'Invalid profile value for {category} / {key}.')
            if key in ROM_FIELDS.get(category, ()) and (value or category != KERNAL_CATEGORY):
                segment(value)
    return values


def rom_entries(values):
    return ((category, key, values[category][key])
            for category, fields in ROM_FIELDS.items() for key in fields if values.get(category, {}).get(key))


def validate_document(document):
    if (not isinstance(document, dict) or set(document) != {'schema', 'name', 'values', 'romHashes'}
            or document['schema'] != SCHEMA):
        raise StorageError('Unsupported configuration profile format.')
    name = profile_name(document['name'])
    values = validate_values(document['values'])
    hashes = document['romHashes']
    expected = {category: {key for key, value in values.get(category, {}).items()
                           if key in keys and value} for category, keys in ROM_FIELDS.items()}
    expected = {category: keys for category, keys in expected.items() if keys}
    if not isinstance(hashes, dict) or set(hashes) != set(expected):
        raise StorageError('Profile ROM checksums must cover every registered ROM selection.')
    for category, keys in expected.items():
        if (not isinstance(hashes[category], dict) or set(hashes[category]) != keys
                or any(not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value)
                       for value in hashes[category].values())):
            raise StorageError('Invalid profile ROM checksums.')
    return {'schema': SCHEMA, 'name': name, 'values': values, 'romHashes': hashes}


PROFILE_LOCATION = {'volume': 'SD', 'path': ['64U-Manager', 'Profiles']}
PROFILE_DIRECTORY = '/SD/64U-Manager/Profiles'
PROFILE_FILENAME = 'profiles.json'


def decode_profiles(raw):
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError) as error:
        raise StorageError('Configuration profile storage is unreadable.') from error
    if not isinstance(data, dict):
        raise StorageError('Configuration profile storage is unreadable.')
    for identifier, item in data.items():
        if (not re.fullmatch('[0-9a-f]{32}', identifier) or not isinstance(item, dict)
                or set(item) != {'document', 'locked'} or type(item['locked']) is not bool):
            raise StorageError('Configuration profile storage is unreadable.')
        validate_document(item['document'])
    return data


class ProfileStore:
    def __init__(self, storage):
        self.storage = storage

    def directory_available(self, create=False):
        location = {'volume': PROFILE_LOCATION['volume'], 'path': []}
        for folder in PROFILE_LOCATION['path']:
            parent = '/' + '/'.join([location['volume'], *location['path']])
            entry = next((item for item in self.storage.listing(parent)
                          if item.name.casefold() == folder.casefold()), None)
            if entry is None:
                if not create:
                    return False
                self.storage.mkdir(location, folder)
            elif not entry.directory:
                raise StorageError(f'{parent}/{folder} must be a folder to store profiles.')
            location['path'].append(folder)
        return True

    def read_bytes(self, entry):
        contents = BytesIO()
        self.storage.retrieve(f'{PROFILE_DIRECTORY}/{entry.name}', entry.size, contents)
        return contents.getvalue()

    def snapshot(self):
        try:
            entries = self.storage.listing(PROFILE_DIRECTORY)
        except FTPError as error:
            # Ultimate FTP may return 451 as well as 550 for a missing path.
            if str(error)[:3] not in ('451', '550') or self.directory_available():
                raise
            return {}, None, None
        entry = next((item for item in entries if item.name.casefold() == PROFILE_FILENAME), None)
        if not entry:
            return {}, None, None
        if entry.directory or entry.name != PROFILE_FILENAME:
            raise StorageError(f'{PROFILE_DIRECTORY}/{PROFILE_FILENAME} must be a file with that exact name.')
        raw = self.read_bytes(entry)
        return decode_profiles(raw), entry, raw

    def write(self, profiles, entry, previous):
        if entry is None:
            self.directory_available(create=True)
        data = (json.dumps(profiles, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

        def check_previous(_):
            if self.read_bytes(entry) != previous:
                raise StorageError('Configuration profiles changed on the SD card. Reopen Profiles before saving.')

        self.storage.upload(PROFILE_LOCATION, PROFILE_FILENAME, BytesIO(data), len(data),
                            approved=asdict(entry) if entry else None,
                            before_replace=check_previous if entry else None)

    def migrate(self, legacy_path):
        try:
            original = legacy_path.read_bytes()
        except FileNotFoundError:
            return
        legacy = decode_profiles(original)
        saved, entry, previous = self.snapshot()
        merged = saved.copy()
        for identifier, profile in legacy.items():
            if identifier in saved:
                if saved[identifier] != profile:
                    raise StorageError('A host profile conflicts with an SD profile. The host profiles were preserved.')
                continue
            try:
                self.require_unique(merged, profile['document']['name'], None)
            except StorageError as error:
                raise StorageError('A host profile name conflicts with an SD profile. The host profiles were preserved.') from error
            merged[identifier] = profile
        if merged != saved or entry is None:
            self.write(merged, entry, previous)
        verified, _, _ = self.snapshot()
        if verified != merged or legacy_path.read_bytes() != original:
            raise StorageError('Profile migration could not be verified. The host profiles were preserved.')
        legacy_path.unlink()

    def command(self, action, args, capture=None, edit=None):
        profiles, entry, previous = self.snapshot()
        if action == 'list':
            return [self.public(identifier, profile) for identifier, profile in profiles.items()]
        identifier = args.get('id')
        profile = profiles.get(identifier) if isinstance(identifier, str) else None
        if action not in ('create', 'import') and profile is None:
            raise StorageError('Choose an existing configuration profile.')
        if action == 'export':
            return deepcopy(profile['document'])
        if action == 'get':
            return self.public(identifier, profile)
        if action in ('edit', 'rename', 'delete') and profile['locked']:
            raise StorageError('Unlock the configuration profile before changing or deleting it.')
        if action == 'delete':
            del profiles[identifier]
            self.write(profiles, entry, previous)
            return None
        if action in ('lock', 'unlock'):
            profile['locked'] = action == 'lock'
        elif action in ('create', 'import', 'duplicate', 'edit', 'rename'):
            if action == 'create':
                name = profile_name(args.get('name'))
                document = capture(name)
            elif action in ('import', 'edit'):
                document = validate_document(edit(profile['document']) if action == 'edit' and edit else args.get('profile'))
                if action == 'edit' and document['name'] != profile['document']['name']:
                    raise StorageError('Use Rename to change a profile name.')
            else:
                document = {**profile['document'], 'name': profile_name(args.get('name'))}
            self.require_unique(profiles, document['name'], identifier if action in ('edit', 'rename') else None)
            if action in ('create', 'import', 'duplicate'):
                identifier = uuid4().hex
                profile = profiles[identifier] = {'document': document, 'locked': False}
            else:
                profile['document'] = document
        else:
            raise StorageError('Unknown configuration profile operation.')
        self.write(profiles, entry, previous)
        return self.public(identifier, profile)

    @staticmethod
    def require_unique(profiles, name, skip):
        if any(identifier != skip and item['document']['name'].casefold() == name.casefold()
               for identifier, item in profiles.items()):
            raise StorageError('A configuration profile already has that name.')

    @staticmethod
    def public(identifier, profile):
        return {'id': identifier, 'locked': profile['locked'], **deepcopy(profile['document'])}


def profile_fields(request, storage, **discovery):
    selection = {(category, key) for category, keys in FIELDS.items() for key in keys}
    names = {category: {**CFG_FIELDS.get(category, {}), **{
        key: EDITOR_GROUPS.get((category, key), ('', key))[1] for key in keys
        if key not in CFG_FIELDS.get(category, {})
    }} for category, keys in FIELDS.items()}
    fields = discovered_fields(request, storage, selection, extra_fields=names, max_numeric_span=80, **discovery)
    for pair, (group, label) in EDITOR_GROUPS.items():
        if pair in fields:
            fields[pair].update(label=label, group=group)
    if set(fields) != selection:
        category, key = min(selection - fields.keys())
        raise StorageError(f'The C64U does not expose profile setting {category} / {key}.')
    for (category, key), field in fields.items():
        field['restoreLimit'] = describe(category, key, FIELDS)['limitation']
    return fields


class ProfileEditorCatalog:
    """Cache editor choices only. Capture and restoration use native reads."""

    max_age = 300

    def __init__(self):
        self.device = None
        self.reports = {}
        self.inventory = None
        self.basic_candidates = {}
        self.rom_checked_at = 0

    def identify(self, target, info):
        identity = (target, *(info.get(key) for key in
                              ('product', 'firmware_version', 'git_commit_hash', 'unique_id', 'ethernet_mac', 'wifi_mac')))
        if self.device != identity:
            self.__init__()
            self.device = identity

    def observe(self, target, request):
        def read(method, route, *args, **kwargs):
            payload = request(method, route, *args, **kwargs)
            if method == 'GET' and route.endswith('/*') and self.device and self.device[0] == target:
                metadata = {category: {
                    key: {name: value for name, value in item.items() if name != 'current'}
                    for key, item in items.items() if isinstance(item, dict)
                } for category, items in (payload or {}).items() if category in FIELDS and isinstance(items, dict)}
                if metadata and all(set(FIELDS[category]) <= items.keys() for category, items in metadata.items()):
                    self.reports[route] = (monotonic(), metadata)
            return payload
        return read

    def update_inventory(self, entries, now):
        inventory = {entry.name: (entry.size, entry.modified) for entry in entries}
        if inventory != self.inventory or now - self.rom_checked_at >= self.max_age:
            for category in ROM_FIELDS:
                self.reports.pop(config_route(category) + '/*', None)
            self.inventory = inventory
            self.basic_candidates.clear()
            self.rom_checked_at = now

    def observe_roms(self, target, entries, candidates):
        if self.device and self.device[0] == target:
            self.update_inventory(entries, monotonic())
            self.basic_candidates.update({name: result for name, result in candidates.items() if result is not None})

    def fields(self, target, request, storage):
        entries = [entry for entry in storage.listing('/Flash/roms') if not entry.directory]
        now = monotonic()
        self.update_inventory(entries, now)
        observe = self.observe(target, request)

        def read(method, route, *args, **kwargs):
            cached = self.reports.get(route)
            if cached and now - cached[0] < self.max_age:
                return cached[1]
            return observe(method, route, *args, **kwargs)

        candidates = self.basic_candidates.copy()
        fields = profile_fields(read, storage, roms={entry.name: entry.size for entry in entries},
                                basic_candidates=candidates)
        self.basic_candidates.update({name: result for name, result in candidates.items() if result is not None})
        for field in fields.values():
            field.pop('current', None)
        return fields


def read_values(request):
    values = {}
    for category, keys in FIELDS.items():
        reported = request('GET', config_route(category), 'profile readback').get(category, {})
        if not set(keys) <= reported.keys():
            raise StorageError(f'The C64U did not report all profile settings in {category}.')
        values[category] = {key: reported[key]['current'] if isinstance(reported[key], dict) else reported[key]
                            for key in keys}
    return values


def config_route(category):
    return '/v1/configs/' + quote(category, safe='')


def check_choices(fields, values):
    validate_values(values)
    for category, items in values.items():
        for name, value in items.items():
            if str(value) not in fields[category, name]['values']:
                raise StorageError(f'Unsupported setting or missing ROM in {category} / {name}.')
    if values.get(KERNAL_CATEGORY, {}).get(REU, 'Disabled') not in ('Enabled', 'Disabled'):
        raise StorageError('Profiles support REU Enabled or Disabled only.')


def rom_hashes(storage, values, digest_cache):
    entries = list(rom_entries(values))
    if not entries:
        return {}
    files = {entry.name: entry.size for entry in storage.listing('/Flash/roms') if not entry.directory}
    hashes = {}
    for category, key, name in entries:
        if name not in files:
            raise StorageError(f'The registered ROM for {category} / {key} is missing.')
        identifier = (category, key, name)
        if identifier not in digest_cache:
            digest_cache[identifier] = (rom_digest(storage, key, name) if category == KERNAL_CATEGORY
                                  else storage.digest('/Flash/roms/' + segment(name), files[name]).hex())
        hashes.setdefault(category, {})[key] = digest_cache[identifier]
    return hashes


def capture_profile(request, storage, name):
    fields = profile_fields(request, storage)
    values = {category: {key: fields[category, key]['current'] for key in keys} for category, keys in FIELDS.items()}
    check_choices(fields, values)
    hashes = rom_hashes(storage, values, {})
    if read_values(request) != values:
        raise StorageError('The configuration changed during capture. Try again.')
    return validate_document({'schema': SCHEMA, 'name': name, 'values': values, 'romHashes': hashes})


def profile_revision(profile):
    return sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()


def profile_edit_options(request, storage, profile, *, fields=None):
    if fields is None:
        fields = profile_fields(request, storage)
    result = []
    for (category, key), field in fields.items():
        selected = profile['values'].get(category, {}).get(key)
        choices = [value for value in field['values'] if key != REU or value in ('Enabled', 'Disabled')]
        result.append({**{name: value for name, value in field.items() if name != 'current'},
                       'values': choices, 'selected': None if selected is None else str(selected)})
    document = {key: profile[key] for key in ('schema', 'name', 'values', 'romHashes')}
    return {'profileName': profile['name'], 'revision': profile_revision(document), 'fields': result}


def edit_profile_values(request, storage, profile, args):
    if args.get('revision') != profile_revision(profile):
        raise StorageError('The profile changed while it was being edited. Reopen it before saving.')
    changes = args.get('changes')
    if not isinstance(changes, list) or not changes or len(changes) > sum(map(len, FIELDS.values())):
        raise StorageError('Choose supported profile settings to save.')
    values = deepcopy(profile['values'])
    fields = profile_fields(request, storage)
    seen = set()
    for change in changes:
        if not isinstance(change, dict) or change.keys() != {'category', 'key', 'value'}:
            raise StorageError('Invalid profile setting.')
        category, key, value = (change.get(name) for name in ('category', 'key', 'value'))
        if not isinstance(category, str) or not isinstance(key, str) or (value is not None and not isinstance(value, str)):
            raise StorageError('Invalid profile setting.')
        pair = (category, key)
        if pair in seen or pair not in fields or (value is not None and value not in fields[pair]['values']):
            raise StorageError(f'Unsupported or duplicate profile setting in {category} / {key}.')
        seen.add(pair)
        if value is None:
            values.get(category, {}).pop(key, None)
        else:
            values.setdefault(category, {})[key] = int(value) if key in NUMBERS else value
    values = {category: items for category, items in values.items() if items}
    check_choices(fields, values)
    hashes = rom_hashes(storage, values, {})
    for category, key, name in rom_entries(values):
        if name == profile['values'].get(category, {}).get(key) and hashes[category][key] != profile['romHashes'][category][key]:
            raise StorageError('A registered ROM changed since this profile was saved. Choose a different ROM.')
    return {**profile, 'values': values, 'romHashes': hashes}


def differences(before, after):
    return {category: changed for category, items in after.items()
            if (changed := {key: value for key, value in items.items() if before[category][key] != value})}


def rom_targets(values, hashes, keys):
    return {key: (name, None if key == CHAR_ROM else
                  hashes[KERNAL_CATEGORY][key] if name else rom_digest(None, key, ''))
            for key in keys for name in (values[KERNAL_CATEGORY][key],)}


def session_guard(request):
    ui = 'User Interface Settings'
    auto = request('GET', config_route(ui), 'profile Auto Save check').get(ui, {}).get('Auto Save Config')
    if auto not in ('No', 'Ask'):
        raise StorageError('Set native Auto Save Config to No or Ask before restoring a profile.')
    if request('GET', '/v1/machine:menu_screen', 'profile native menu check', raw=True, allow_missing=True) is not None:
        raise StorageError('Close the native C64U menu before restoring a profile.')


def check_drive_addresses(request, before, desired):
    changed = differences(before, desired)
    if not any(set(DRIVE_IDENTITY) & changed.get(category, {}).keys() for category in DRIVE_CATEGORIES.values()):
        return
    rows = request('GET', '/v1/drives', 'profile IEC address check').get('drives', [])
    occupied = {item['bus_id'] for row in rows for drive, item in row.items()
                if drive not in DRIVE_CATEGORIES and (item.get('enabled') or drive in ('IEC Drive', 'softiec'))
                and type(item.get('bus_id')) is int}
    for drive, category in DRIVE_CATEGORIES.items():
        updates = changed.get(category, {})
        if 'Drive Bus ID' not in updates and updates.get('Drive') != 'Enabled':
            continue
        number = desired[category]['Drive Bus ID']
        reservations.require_free(reservations.read(), number)
        unavailable = occupied | {state['Drive Bus ID'] for name in DRIVE_CATEGORIES.values() if name != category
                                  for state in (before[name], desired[name])}
        if number in unavailable:
            raise StorageError(f'Drive {number} is in use. Assign a free drive number before restoring Drive {drive.upper()}.')


def check_dependencies(request, before, desired):
    changes = differences(before, desired)
    check_drive_addresses(request, before, desired)
    if changes.get(SID, {}).keys() - {'Paddle Override'}:
        sockets = 'SID Sockets Configuration'
        detected = request('GET', config_route(sockets), 'profile SID hardware check').get(sockets, {})
        if any(detected.get(f'SID Detected Socket {slot}') != 'None' for slot in (1, 2)):
            raise StorageError('Profile SID address changes are qualified only with empty physical SID sockets.')
    old_reu, new_reu = before[KERNAL_CATEGORY], desired[KERNAL_CATEGORY]
    enabling_reu = new_reu[REU] == 'Enabled' and (old_reu[REU] != 'Enabled' or old_reu['REU Size'] != new_reu['REU Size'])
    enabling_audio = (MAP_ULTIMATE_AUDIO in changes.get(KERNAL_CATEGORY, {})
                      and new_reu[MAP_ULTIMATE_AUDIO] == 'Enabled')
    if enabling_reu:
        pre = request('GET', config_route(KERNAL_CATEGORY), 'profile REU preload check').get(KERNAL_CATEGORY, {})
        if pre.get('REU Preload') != 'Disabled':
            raise StorageError('Disable native REU preload before restoring REU settings.')
    if enabling_reu or enabling_audio:
        modem = 'Modem Settings'
        mapping = request('GET', config_route(modem), 'profile modem compatibility check').get(modem, {}).get(ACIA_MAPPING)
        if mapping not in ACIA_MAPPINGS:
            raise StorageError('Cannot verify the ACIA mapping before restoring expansion settings.')
        if enabling_reu and mapping.startswith('DF00/'):
            raise StorageError('Cannot enable REU with the current ACIA mapping.')
        if enabling_audio and mapping.startswith('DF80/'):
            raise StorageError('Cannot enable Ultimate Audio with the current ACIA mapping at $DF80.')


def restore_steps(before, desired):
    changed = differences(before, desired)
    cpu = changed.get(CPU, {})
    # Establish an enabled target mode before tuning. When turning Off, set the
    # pending tuning first and disable Turbo last.
    if cpu.get(TURBO) not in (None, 'Off'):
        yield {CPU: {TURBO: cpu.pop(TURBO)}}
    turbo_off = cpu.pop(TURBO, None)
    cartridge = changed.get(KERNAL_CATEGORY, {})
    target_reu = cartridge.pop(REU, None)
    if 'REU Size' in cartridge:
        if before[KERNAL_CATEGORY][REU] == 'Enabled':
            yield {KERNAL_CATEGORY: {REU: 'Disabled'}}
        yield {KERNAL_CATEGORY: {'REU Size': cartridge.pop('REU Size')}}
        if desired[KERNAL_CATEGORY][REU] == 'Enabled':
            target_reu = 'Enabled'
        else:
            target_reu = None
    if target_reu is not None:
        yield {KERNAL_CATEGORY: {REU: target_reu}}
    for category, items in changed.items():
        if items:
            yield {category: items}
    if turbo_off is not None:
        yield {CPU: {TURBO: turbo_off}}


def apply_ordered(request, before, desired):
    for change in restore_steps(before, desired):
        session_guard(request)
        if set(change) & set(DRIVE_CATEGORIES.values()):
            active = drive_status(request)
            if any(active[drive]['image_file'] or active[drive]['image_path']
                   for drive, category in DRIVE_CATEGORIES.items() if category in change):
                raise StorageError('A floppy disk was mounted during profile restoration.')
        apply_settings(request, change)


def build_restore_plan(request, storage, document, device_key):
    profile = validate_document(document)
    overrides = profile['values']
    fields = profile_fields(request, storage)
    check_choices(fields, overrides)
    before = {category: {key: fields[category, key]['current'] for key in keys}
              for category, keys in FIELDS.items()}
    desired = {category: {**items, **overrides.get(category, {})} for category, items in before.items()}
    changed = differences(before, desired)
    if ('REU Size' in changed.get(KERNAL_CATEGORY, {}) and before[KERNAL_CATEGORY][REU] == 'Enabled'
            and REU not in overrides.get(KERNAL_CATEGORY, {})):
        raise StorageError('Include REU Status in the profile to change REU Size while the REU is enabled.')
    digest_cache = {}
    if rom_hashes(storage, overrides, digest_cache) != profile['romHashes']:
        raise StorageError('A registered ROM no longer matches the profile checksum.')
    reboot = any(key in changed.get(KERNAL_CATEGORY, {}) for key in SYSTEM_KEYS)
    drives = drive_status(request)
    affected = list(DRIVE_CATEGORIES) if reboot else [drive for drive, category in DRIVE_CATEGORIES.items()
                                                       if category in changed]
    if not drive_roms_match(before, {drive: drives[drive] for drive in affected}):
        raise StorageError('An active floppy ROM cannot be restored from its configured selector.')
    active = {key: active_rom_hash(request, key, storage, before[KERNAL_CATEGORY][key]) for key in (KERNAL_FIELD, BASIC_ROM)}
    system_scope = SYSTEM_KEYS if reboot else overrides.get(KERNAL_CATEGORY, {}).keys() & set(SYSTEM_KEYS)
    rollback_selectors = {category: {key: before[category][key] for key in keys
                                     if key in changed.get(category, {})}
                          for category, keys in ROM_FIELDS.items()}
    rollback_selectors[KERNAL_CATEGORY] = {key: before[KERNAL_CATEGORY][key] for key in system_scope}
    before_hashes = rom_hashes(storage, rollback_selectors, digest_cache)
    before_roms = rom_targets(before, before_hashes, system_scope)
    if any(active[key] != before_roms[key][1] for key in before_roms if key in active):
        raise StorageError('The active KERNAL or BASIC differs from its configured selection. Resolve it before restoring.')
    target_roms = rom_targets(desired, {KERNAL_CATEGORY: {
        **before_hashes.get(KERNAL_CATEGORY, {}), **profile['romHashes'].get(KERNAL_CATEGORY, {})
    }}, system_scope)
    # Verify excluded active ROMs against their actual pre-restore bytes.
    for key, digest in active.items():
        if key not in system_scope:
            before_roms[key] = target_roms[key] = (before[KERNAL_CATEGORY][key], digest)
    eject = {drive: {key: drives[drive][key] for key in ('image_file', 'image_path', 'type', 'rom', 'enabled', 'bus_id')}
             for drive in affected if drives[drive]['image_file'] or drives[drive]['image_path']}
    if changed:
        session_guard(request)
        check_dependencies(request, before, desired)
    if read_values(request) != before:
        raise StorageError('The configuration changed during profile preflight. Try again.')
    stamp = json.dumps([device_key, profile, before, before_hashes, active, reboot, eject], sort_keys=True).encode()
    confirmation = sha256(stamp).hexdigest() if reboot or eject else None
    return {'before': before, 'desired': desired, 'changed': changed, 'reboot': reboot, 'eject': eject,
            'confirmation': confirmation, 'beforeRoms': before_roms, 'targetRoms': target_roms,
            'affectedDrives': affected}


def verify_restoration(request, storage, values, targets, affected):
    actual = read_values(request)
    mismatch = differences(actual, values)
    if mismatch:
        category, keys = next(iter(mismatch.items()))
        raise StorageError(f'The C64U did not confirm {category} / {next(iter(keys))}.')
    drives = drive_status(request)
    if not drive_roms_match(values, {drive: drives[drive] for drive in affected}):
        raise StorageError('An enabled drive did not report the expected active ROM name.')
    for drive in affected:
        status = drives[drive]
        expected = values[DRIVE_CATEGORIES[drive]]
        if (status['enabled'], status['type'], status.get('bus_id')) != (
                expected['Drive'] == 'Enabled', expected['Drive Type'], expected['Drive Bus ID']):
            raise StorageError(f'Drive {drive.upper()} did not report the expected state, type and drive number.')
    if any(active_rom_hash(request, key, storage, targets[key][0]) != targets[key][1] for key in (KERNAL_FIELD, BASIC_ROM)):
        raise StorageError('The C64U did not confirm the active KERNAL and BASIC ROM bytes.')
    return {
        'configured': {category: {key: values[category][key] for key in keys}
                       for category, keys in ROM_FIELDS.items()},
        'active': {KERNAL_FIELD: 'sha256-verified', BASIC_ROM: 'sha256-verified', CHAR_ROM: 'configured-only',
                   'floppy': {drive: {'mode': status['type'], 'name': status['rom'], 'verification': 'reported-name'}
                              for drive, status in drives.items() if status['enabled'] and drive in affected}},
    }


def restore_profile(request, storage, document, *, device_key, preview=False, confirmation=None, eject_disk=None):
    plan = build_restore_plan(request, storage, document, device_key)
    expected = plan['confirmation']
    result = {'changes': plan['changed'], 'requiresReboot': plan['reboot'],
              'ejectDrives': list(plan['eject']), 'confirmation': expected}
    if preview or expected and confirmation is None:
        return result
    if confirmation != expected:
        raise StorageError('The profile, device or mounted disks changed. Review the restore again.')
    before, desired = plan['before'], plan['desired']
    if not plan['changed']:
        return {**result, 'applied': True, 'roms': verify_restoration(request, storage, before, plan['beforeRoms'], plan['affectedDrives'])}
    if plan['eject'] and eject_disk is None:
        raise StorageError('Disk ejection is unavailable.')

    attempted = reboot_attempted = ejection_attempted = False
    try:
        for drive, expected_drive in plan['eject'].items():
            session_guard(request)
            live = drive_status(request)[drive]
            if any(live.get(key) != value for key, value in expected_drive.items()):
                raise StorageError(f'The disk or drive state changed on Drive {drive.upper()}.')
            ejection_attempted = True
            eject_disk(drive, live)
        if read_values(request) != before:
            raise StorageError('The configuration changed before profile application.')
        attempted = True
        apply_ordered(request, before, desired)
        if plan['reboot']:
            session_guard(request)
            drive_status(request, require_empty=True)
            reboot_attempted = True
            reboot_into_roms(request, plan['targetRoms'], storage)
        roms = verify_restoration(request, storage, desired, plan['targetRoms'], plan['affectedDrives'])
    except (StorageError, OSError) as failure:
        media = ' Ejected disks were not remounted.' if ejection_attempted else ''
        if not attempted:
            raise StorageError(f'{failure} No profile settings were written.{media}') from failure
        try:
            live = read_values(request)
            # Do not undo unrelated changes made on the device while a restore was in progress.
            affected = deepcopy(live)
            for category, keys in plan['changed'].items():
                for key in keys:
                    if live[category][key] not in (before[category][key], desired[category][key]):
                        raise StorageError('A profile field changed independently. Refresh and review it manually.')
                    affected[category][key] = before[category][key]
            if 'REU Size' in plan['changed'].get(KERNAL_CATEGORY, {}):
                affected[KERNAL_CATEGORY][REU] = before[KERNAL_CATEGORY][REU]
            check_dependencies(request, live, affected)
            apply_ordered(request, live, affected)
            if reboot_attempted:
                session_guard(request)
                drive_status(request, require_empty=True)
                reboot_into_roms(request, plan['beforeRoms'], storage)
            verify_restoration(request, storage, before, plan['beforeRoms'], plan['affectedDrives'])
        except (StorageError, OSError) as rollback:
            raise StorageError(f'{failure} Could not verify rollback: {rollback}{media}') from failure
        raise StorageError(f'{failure} Previous settings were restored and verified.{media}') from failure
    return {**result, 'applied': True, 'roms': roms}
