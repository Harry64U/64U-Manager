# SPDX-License-Identifier: GPL-2.0-or-later
"""Session-only selection of two saved ROM sets on the C64 Ultimate."""
from hashlib import sha256
from io import BytesIO
from ftplib import error_perm
from time import monotonic, sleep
from urllib.parse import quote, urlencode
import re

from live_fs import StorageError, segment
from settings import read_json_settings, save_json_settings

KERNAL_CATEGORY = 'C64 and Cartridge Settings'
KERNAL_FIELD = 'Kernal ROM'
BASIC_ROM = 'Basic ROM'
CHAR_ROM = 'Char ROM'
SYSTEM_ROM_FIELDS = {'kernal': KERNAL_FIELD, 'basic': BASIC_ROM, 'character': CHAR_ROM}
SYSTEM_ROMS = {KERNAL_FIELD: 8192, BASIC_ROM: 8192, CHAR_ROM: 4096}
BASIC_HASH = '89878cea0a268734696de11c4bae593eaaa506465d2029d619c0e0cbccdfa62d'
# Hash the two identification fields together to retain modified BASIC support.
BASIC_SIGNATURE = '6677054640db32d81681fa0a78f872e8d2fbefe2fe9f0ec66bb337ad975b5767'
DRIVE_CATEGORIES = {'a': 'Drive A Settings', 'b': 'Drive B Settings'}
STANDARD = {'1541': '1541.rom', '1571': '1571.rom', '1581': '1581.rom'}
JIFFYDOS = {'1541': 'JD-1541-II.rom', '1571': 'JD-1571.rom', '1581': 'JD-1581.rom'}
JIFFY_KERNAL = 'JD-Kernal-LtGray-Blue.rom'
STANDARD_HASH = '83c60d47047d7beab8e5b7bf6f67f80daa088b7a6a27de0d7e016f6484042721'
JIFFY_HASH = 'ec353062d32b74bec84257b4e8602c1f907e886fb3d13543f4d8fb4a37b7dd3a'

# Fast Reset replaces the start of the KERNAL RAM test at $FD6C.
FAST_RESET_OFFSET = 0x1D6C
FAST_RESET_LENGTH = 47
FAST_RESET_CHANGED = 22
RESET_SIGNATURES = {
    '5494abcc2acced0b82e22eaefdc939dbf1647bcf9c37f021fad6c376229ae008': 'Disabled',
    '12656b30aceb2ad94b5de3c5e86ebd59822fefe4dccbcd52588e0cdd11383a93': 'Enabled',
}
STANDARD_FAST_HASH = 'f445dc14a8d5c217afde70bebba86c107a5a234bec375efed8b065e981cb6db3'
FAST_RESET_VALUES = ('Disabled', 'Enabled')


def drive_field(model):
    return f'ROM for {model} mode'


DEFAULT_ALTERNATE = {'name': 'ROM Set 2', 'basic': '', 'character': '', 'kernal': JIFFY_KERNAL, 'drives': JIFFYDOS, 'kernalHash': JIFFY_HASH}
DEFAULT_STANDARD = {'name': 'ROM Set 1', 'basic': '', 'character': '', 'kernal': '', 'drives': STANDARD, 'kernalHash': STANDARD_HASH}
ROM_SETS = {'standard': DEFAULT_STANDARD, 'alternate': DEFAULT_ALTERNATE}


def rom_values(selection=None):
    selection = selection or DEFAULT_STANDARD
    return {KERNAL_CATEGORY: {field: selection.get(slot, '') for slot, field in SYSTEM_ROM_FIELDS.items()},
            **{category: {drive_field(model): name for model, name in selection['drives'].items()}
               for category in DRIVE_CATEGORIES.values()}}


def selection_fields(value, mode):
    if not isinstance(value, dict):
        raise StorageError('Invalid ROM selection.')
    drives = value.get('drives')
    system = {slot: value.get(slot, '') for slot in SYSTEM_ROM_FIELDS}
    if 'kernal' not in value or any(not isinstance(name, str) for name in system.values()):
        raise StorageError('Choose a compatible system ROM for each slot.')
    for name in filter(None, system.values()):
        segment(name)
    if not isinstance(drives, dict) or set(drives) != STANDARD.keys():
        raise StorageError('Choose a compatible ROM for each drive model.')
    for rom in drives.values():
        segment(rom)
    return {'name': ROM_SETS[mode]['name'], **system, 'drives': drives}

def load_selections(path):
    saved = read_json_settings(path)
    selections = {}
    for mode, default in ROM_SETS.items():
        value = saved.get(mode)
        if value is None:
            selections[mode] = default
            continue
        fields = selection_fields(value, mode)
        digest = value.get('kernalHash')
        if not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            raise StorageError('A saved ROM selection has an invalid KERNAL checksum.')
        source_hashes = value.get('sourceHashes', {})
        if (not isinstance(source_hashes, dict) or not source_hashes.keys() <= (STANDARD.keys() | SYSTEM_ROM_FIELDS.keys())
                or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item)
                       for item in source_hashes.values())):
            raise StorageError('The saved ROM source checksums are invalid.')
        selections[mode] = {**fields, 'kernalHash': digest}
        if source_hashes:
            selections[mode]['sourceHashes'] = source_hashes
    return selections


def preset_names(request, category, field):
    route = '/v1/configs/' + quote(category) + '/' + quote(field)
    setting = request('GET', route, 'ROM presets').get(category, {}).get(field, {})
    presets = setting.get('presets')
    if not isinstance(presets, list) or any(not isinstance(name, str) for name in presets):
        raise StorageError('The C64U did not report the available ROM presets.')
    return set(presets)


def compatible_drive_file(model, name, size):
    if size not in ((16384, 32768) if model == '1541' else (32768,)):
        return False
    # The stock firmware presents the same file list for every model. Reject a
    # ROM explicitly named for another model, including the qualified defaults.
    identified = re.findall(r'(?<![0-9])(?:1541|1571|1581)(?![0-9])', name)
    return not identified or all(item == model for item in identified)


def system_rom_choices(storage, field, presets, files, basic_candidates):
    def is_basic(name):
        if name not in basic_candidates:
            try:
                data = BytesIO()
                storage.retrieve('/Flash/roms/' + segment(name), 8192, data)
                image = data.getvalue()
                basic_candidates[name] = (len(image) == 8192 and
                                          sha256(image[4:12] + image[0x9e:0xb0]).hexdigest() == BASIC_SIGNATURE)
            except (StorageError, OSError, error_perm):
                basic_candidates[name] = None
        return bool(basic_candidates[name])

    # The firmware uses the same size-only list for KERNAL and BASIC.
    return ['', *(name for name in presets if files.get(name) == SYSTEM_ROMS[field]
                  and (field == CHAR_ROM or is_basic(name) == (field == BASIC_ROM)))]


def available_roms(request, storage, *, observe=None):
    entries = [entry for entry in storage.listing('/Flash/roms') if not entry.directory]
    files = {entry.name: entry.size for entry in entries}
    basic_candidates = {}
    system = {slot: system_rom_choices(storage, field, sorted(preset_names(request, KERNAL_CATEGORY, field)),
                                       files, basic_candidates)
              for slot, field in SYSTEM_ROM_FIELDS.items()}
    drives = {}
    for model in STANDARD:
        presets = set.intersection(*(preset_names(request, category, drive_field(model))
                                     for category in DRIVE_CATEGORIES.values()))
        drives[model] = sorted(name for name in presets if compatible_drive_file(model, name, files.get(name)))
    if observe:
        observe(entries, basic_candidates)
    return {**system, 'drives': drives}


def save_selection(path, storage, mode, value, available):
    if mode not in ROM_SETS:
        raise StorageError('Choose ROM Set 1 or ROM Set 2.')
    selection = selection_fields(value, mode)
    if (any(selection[slot] not in available[slot] for slot in SYSTEM_ROM_FIELDS)
            or any(name not in available['drives'][model] for model, name in selection['drives'].items())):
        raise StorageError('The connected C64U does not expose all of those compatible ROM selections.')
    selections = load_selections(path)
    other = selections['standard' if mode == 'alternate' else 'alternate']
    if rom_values(selection) == rom_values(other):
        raise StorageError('Choose at least one ROM that differs from the other set.')
    selection['kernalHash'] = check_rom_files(storage, rom_values(selection))
    previous = selections[mode]
    for slot, digest in previous.get('sourceHashes', {}).items():
        if selection_file(selection, slot) == selection_file(previous, slot):
            selection.setdefault('sourceHashes', {})[slot] = digest
    for slot in ('basic', 'character'):
        if selection[slot]:
            selection.setdefault('sourceHashes', {})[slot] = storage.digest(
                '/Flash/roms/' + selection[slot], SYSTEM_ROMS[SYSTEM_ROM_FIELDS[slot]]).hex()
    selections[mode] = selection
    save_json_settings(path, selections)
    return selections


def selection_file(selection, slot):
    return selection[slot] if slot in SYSTEM_ROM_FIELDS else selection['drives'][slot]


def public_selections(selections):
    return {mode: {key: value[key] for key in ('name', *SYSTEM_ROM_FIELDS, 'drives')}
            for mode, value in selections.items()}


def current_values(request):
    fields = rom_values()
    values = {}
    for category, items in fields.items():
        payload = request('GET', '/v1/configs/' + quote(category), 'ROM configuration').get(category, {})
        if any(not isinstance(payload.get(item), str) for item in items):
            raise StorageError('The C64U did not report the required ROM settings.')
        values[category] = {item: payload[item] for item in items}
    return values


def kernal_image(request):
    data = request('GET', '/v1/machine:readmem?address=E000&length=8192', 'KERNAL readback', raw=True)
    if len(data) != 8192:
        raise StorageError('The C64U returned incomplete KERNAL bytes.')
    return data


def fast_reset_state(image):
    if len(image) != 8192:
        return None
    region = image[FAST_RESET_OFFSET:FAST_RESET_OFFSET + FAST_RESET_LENGTH]
    return RESET_SIGNATURES.get(sha256(region).hexdigest())


def reset_reference(storage, preferred):
    """Read only a verified original window from a registered user ROM, never persist it."""
    names = [preferred] if preferred else []
    try:
        for attempt in range(2):
            if attempt:
                names = [e.name for e in storage.listing('/Flash/roms')
                         if not e.directory and e.size == 8192 and e.name != preferred]
            for name in names:
                data = BytesIO()
                storage.retrieve('/Flash/roms/' + segment(name), 8192, data)
                original = data.getvalue()
                if fast_reset_state(original) == 'Disabled':
                    return original[FAST_RESET_OFFSET:FAST_RESET_OFFSET + FAST_RESET_LENGTH]
    except (OSError, error_perm) as error:
        raise StorageError('Could not read the original KERNAL. Check the C64U connection.') from error
    raise StorageError('A matching unmodified KERNAL file is needed in /Flash/roms to verify Fast Reset.')


def image_hash(image, reference=None):
    digest = sha256(image).hexdigest()
    if fast_reset_state(image) != 'Enabled':
        return digest
    if digest == STANDARD_FAST_HASH:
        return STANDARD_HASH
    if reference is None:
        raise StorageError('The active KERNAL needs an original ROM for verification.')
    region = reference()
    if len(region) != FAST_RESET_LENGTH or RESET_SIGNATURES.get(sha256(region).hexdigest()) != 'Disabled':
        raise StorageError('The original KERNAL could not be verified.')
    offset = FAST_RESET_OFFSET
    return sha256(image[:offset] + region + image[offset + FAST_RESET_LENGTH:]).hexdigest()


def kernal_hash(request, storage=None, name=''):
    return image_hash(kernal_image(request), (lambda: reset_reference(storage, name)) if storage else None)


def basic_hash(request):
    image = request('GET', '/v1/machine:readmem?address=A000&length=8192', 'BASIC ROM readback', raw=True)
    if len(image) != 8192:
        raise StorageError('The C64U returned incomplete BASIC ROM bytes.')
    return sha256(image).hexdigest()


def drive_status(request, *, require_empty=False):
    response = request('GET', '/v1/drives', 'ROM drive status')
    groups = response.get('drives', [])
    drives = {drive: item[drive] for item in groups for drive in DRIVE_CATEGORIES if drive in item}
    if set(drives) != DRIVE_CATEGORIES.keys():
        raise StorageError('Both virtual floppy drives must be available for ROM switching.')
    for item in drives.values():
        if (item.get('type') not in STANDARD or type(item.get('enabled')) is not bool
                or any(not isinstance(item.get(key), str) for key in ('rom', 'image_file', 'image_path'))):
            raise StorageError('The C64U returned incomplete virtual drive status.')
        if require_empty and (item['image_file'] or item['image_path']):
            raise StorageError('Eject all virtual floppy disks and let pending writes finish before switching ROMs.')
    return drives


def change_fast_reset(request, storage, route, current, value):
    drive_status(request, require_empty=True)
    image = kernal_image(request)
    previous = current['Fast Reset']
    if fast_reset_state(image) != previous:
        raise StorageError('The active KERNAL does not match the Fast Reset configuration.')
    name = current[KERNAL_FIELD]
    expected_hash = storage.digest('/Flash/roms/' + segment(name), 8192).hex() if name else STANDARD_HASH
    if image_hash(image, lambda: reset_reference(storage, name)) != expected_hash:
        raise StorageError('The active KERNAL does not match the configured ROM. Activate that ROM before changing Fast Reset.')

    # Firmware performs the change. Verify its entire signature and every other byte.
    def matches(actual, setting):
        if setting == previous:
            return actual == image
        start = FAST_RESET_OFFSET
        end = start + FAST_RESET_CHANGED
        return (fast_reset_state(actual) == setting and actual[:start] == image[:start]
                and actual[end:] == image[end:])

    def apply(setting):
        request('PUT', route + '/Fast%20Reset?' + urlencode({'value': setting}), 'Fast Reset configuration')
        request('PUT', '/v1/machine:reboot', 'Fast Reset activation reboot')
        deadline = monotonic() + 8
        while True:
            try:
                actual = request('GET', route, 'ROM options readback').get(KERNAL_CATEGORY, {})
                if actual == {**current, 'Fast Reset': setting} and matches(kernal_image(request), setting):
                    return
            except StorageError:
                if monotonic() >= deadline:
                    raise
            if monotonic() >= deadline:
                raise StorageError('The C64U did not confirm the requested Fast Reset setting and active KERNAL.')
            sleep(.25)

    snapshot = request('GET', route, 'ROM options readback').get(KERNAL_CATEGORY, {})
    if snapshot != current:
        raise StorageError('The C64U configuration changed. Refresh before saving.')
    drive_status(request, require_empty=True)
    try:
        apply(value)
    except StorageError as failure:
        try:
            apply(previous)
        except StorageError as rollback:
            raise StorageError(f'{failure} Could not verify restoration: {rollback}') from rollback
        raise StorageError(f'{failure} The original Fast Reset setting and active KERNAL were restored.') from failure


def drive_roms_match(values, drives):
    return all(not item['enabled'] or item['rom'] == values[DRIVE_CATEGORIES[drive]][drive_field(item['type'])]
               for drive, item in drives.items())


def rom_status(request, selections, reference=None):
    values = current_values(request)
    for mode, selection in selections.items():
        if values != rom_values(selection):
            continue
        image = kernal_image(request)
        if (image_hash(image, (lambda: reference(selection['kernal'])) if reference else None) == selection['kernalHash']
                and basic_hash(request) == selection.get('sourceHashes', {}).get('basic', BASIC_HASH)
                and drive_roms_match(values, drive_status(request))):
            return {'mode': mode, 'name': selection['name'], 'fastReset': fast_reset_state(image)}
    return {'mode': 'custom', 'name': 'Custom'}


def check_rom_files(storage, values):
    entries = {entry.name: entry for entry in storage.listing('/Flash/roms') if not entry.directory}
    kernal = values[KERNAL_CATEGORY][KERNAL_FIELD]
    for category in DRIVE_CATEGORIES.values():
        for model in STANDARD:
            name = segment(values[category][drive_field(model)])
            if name not in entries or not compatible_drive_file(model, name, entries[name].size):
                raise StorageError(f'The required {model} ROM file “{name}” is missing or has an unexpected size.')
    if not kernal:
        return STANDARD_HASH
    name = segment(kernal)
    if name not in entries or entries[name].size != 8192:
        raise StorageError(f'The selected KERNAL file “{name}” is missing or has an unexpected size.')
    return storage.digest('/Flash/roms/' + name, 8192).hex()


def verify_activation(request, values, digest, expected_basic, storage):
    deadline = monotonic() + 8
    while True:
        try:
            if (kernal_hash(request, storage, values[KERNAL_CATEGORY][KERNAL_FIELD]) == digest and basic_hash(request) == expected_basic
                    and drive_roms_match(values, drive_status(request))):
                return
        except StorageError:
            if monotonic() >= deadline:
                raise
        if monotonic() >= deadline:
            raise StorageError('The selected KERNAL and drive ROMs could not be verified.')
        sleep(.25)


def restore_active_kernal(request, storage, previous, active_before):
    configured_hash = check_rom_files(storage, previous)
    drive_status(request, require_empty=True)
    if configured_hash == active_before:
        request('PUT', '/v1/machine:reboot', 'ROM restoration reboot')
        return configured_hash

    # A temporary KERNAL can be recovered if its bytes match a registered ROM.
    # Reboot into that image, then restore the original selector without rebooting.
    files = {entry.name for entry in storage.listing('/Flash/roms') if not entry.directory and entry.size == 8192}
    candidates = sorted(files & preset_names(request, KERNAL_CATEGORY, KERNAL_FIELD))
    match = '' if active_before == STANDARD_HASH else next(
        (name for name in candidates if storage.digest('/Flash/roms/' + name, 8192).hex() == active_before), None)
    if match is None:
        request('PUT', '/v1/machine:reboot', 'ROM restoration reboot')
        return configured_hash
    try:
        request('POST', '/v1/configs', 'temporary KERNAL restoration',
                json_body={KERNAL_CATEGORY: {KERNAL_FIELD: match}})
        request('PUT', '/v1/machine:reboot', 'ROM restoration reboot')
    finally:
        request('POST', '/v1/configs', 'original KERNAL selector restoration',
                json_body={KERNAL_CATEGORY: previous[KERNAL_CATEGORY]})
    return active_before


def switch_roms(request, storage, args, selections):
    mode = args.get('mode')
    if args.get('confirmed') is not True or mode not in ('standard', 'alternate'):
        raise StorageError('Confirm a ROM set before restarting the C64.')
    drive_status(request, require_empty=True)
    previous = current_values(request)
    active_before = kernal_hash(request, storage, previous[KERNAL_CATEGORY][KERNAL_FIELD])
    basic_before = basic_hash(request)
    selection = selections[mode]
    if args.get('selection') != public_selections(selections)[mode]:
        raise StorageError('The saved ROM selection changed. Review it before switching.')
    requested = rom_values(selection)
    expected = selection['kernalHash']
    expected_basic = selection.get('sourceHashes', {}).get('basic', BASIC_HASH)
    if any(selection[slot] and slot not in selection.get('sourceHashes', {}) for slot in ('basic', 'character')):
        raise StorageError('Save the ROM set before activating its BASIC and Character ROM selections.')
    if check_rom_files(storage, requested) != expected:
        raise StorageError('The selected KERNAL file does not match the qualified ROM.')
    if selection.get('sourceHashes'):
        sizes = {entry.name: entry.size for entry in storage.listing('/Flash/roms') if not entry.directory}
        for slot, digest in selection['sourceHashes'].items():
            name = selection_file(selection, slot)
            if name not in sizes or storage.digest('/Flash/roms/' + name, sizes[name]).hex() != digest:
                raise StorageError('A firmware ROM no longer matches its saved checksum. Review the saved selection.')
    if current_values(request) != previous:
        raise StorageError('The ROM configuration changed during preflight. Check it before trying again.')
    drive_status(request, require_empty=True)
    reboot_attempted = False
    try:
        request('POST', '/v1/configs', 'ROM configuration update', json_body=requested)
        if current_values(request) != requested:
            raise StorageError('The C64U did not confirm all ROM selections.')
        drive_status(request, require_empty=True)
        reboot_attempted = True
        request('PUT', '/v1/machine:reboot', 'ROM activation reboot')
        verify_activation(request, requested, expected, expected_basic, storage)
        if current_values(request) != requested:
            raise StorageError('The ROM selections changed during activation.')
    except StorageError as failure:
        try:
            drive_status(request, require_empty=True)
            request('POST', '/v1/configs', 'ROM configuration restoration', json_body=previous)
            if current_values(request) != previous:
                raise StorageError('The C64U did not confirm the original ROM selections.')
            try:
                unchanged = kernal_hash(request, storage, previous[KERNAL_CATEGORY][KERNAL_FIELD]) == active_before
            except StorageError:
                unchanged = False
            restored_hash = active_before
            if reboot_attempted or not unchanged:
                restored_hash = restore_active_kernal(request, storage, previous, active_before)
            verify_activation(request, previous, restored_hash, basic_before, storage)
            if current_values(request) != previous:
                raise StorageError('The C64U did not retain the original ROM selections.')
        except StorageError as rollback:
            raise StorageError(f'{failure} Could not verify restoration: {rollback}') from rollback
        recovery = ('The previous ROM selections were restored.' if restored_hash == active_before else
                    'The previous ROM selections were restored, but the formerly active KERNAL could not be recovered. '
                    'The configured KERNAL is now active.')
        raise StorageError(f'{failure} {recovery}') from failure
    return {'mode': mode, 'name': selection['name']}
