# SPDX-License-Identifier: CC0-1.0
"""Session-only selection of two saved ROM sets on the C64 Ultimate."""
from hashlib import sha256
from time import monotonic, sleep
from urllib.parse import quote
import re

from live_fs import StorageError, segment
from settings import read_json_settings, save_json_settings

KERNAL_CATEGORY = 'C64 and Cartridge Settings'
KERNAL_FIELD = 'Kernal ROM'
DRIVE_CATEGORIES = {'a': 'Drive A Settings', 'b': 'Drive B Settings'}
STANDARD = {'1541': '1541.rom', '1571': '1571.rom', '1581': '1581.rom'}
JIFFYDOS = {'1541': 'JD-1541-II.rom', '1571': 'JD-1571.rom', '1581': 'JD-1581.rom'}
JIFFY_KERNAL = 'JD-Kernal-LtGray-Blue.rom'
STANDARD_HASH = '83c60d47047d7beab8e5b7bf6f67f80daa088b7a6a27de0d7e016f6484042721'
JIFFY_HASH = 'ec353062d32b74bec84257b4e8602c1f907e886fb3d13543f4d8fb4a37b7dd3a'


def drive_field(model):
    return f'ROM for {model} mode'


DEFAULT_ALTERNATE = {'name': 'Alternate', 'kernal': JIFFY_KERNAL, 'drives': JIFFYDOS, 'kernalHash': JIFFY_HASH}
DEFAULT_STANDARD = {'name': 'Standard', 'kernal': '', 'drives': STANDARD, 'kernalHash': STANDARD_HASH}
ROM_SETS = {'standard': DEFAULT_STANDARD, 'alternate': DEFAULT_ALTERNATE}


def rom_values(selection=None):
    kernal, models = (selection['kernal'], selection['drives']) if selection else ('', STANDARD)
    return {KERNAL_CATEGORY: {KERNAL_FIELD: kernal},
            **{category: {drive_field(model): name for model, name in models.items()}
               for category in DRIVE_CATEGORIES.values()}}


def selection_fields(value, mode):
    if not isinstance(value, dict):
        raise StorageError('Invalid ROM selection.')
    kernal, drives = value.get('kernal'), value.get('drives')
    if not isinstance(kernal, str):
        raise StorageError('Choose a C64 KERNAL ROM.')
    if kernal:
        segment(kernal)
    if not isinstance(drives, dict) or set(drives) != STANDARD.keys():
        raise StorageError('Choose a compatible ROM for each drive model.')
    for rom in drives.values():
        segment(rom)
    return {'name': ROM_SETS[mode]['name'], 'kernal': kernal, 'drives': drives}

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
        if (not isinstance(source_hashes, dict) or not source_hashes.keys() <= (STANDARD.keys() | {'kernal'})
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


def available_roms(request, storage):
    files = {entry.name: entry.size for entry in storage.listing('/Flash/roms') if not entry.directory}
    kernals = preset_names(request, KERNAL_CATEGORY, KERNAL_FIELD)
    drives = {}
    for model in STANDARD:
        presets = set.intersection(*(preset_names(request, category, drive_field(model))
                                     for category in DRIVE_CATEGORIES.values()))
        drives[model] = sorted(name for name in presets if compatible_drive_file(model, name, files.get(name)))
    return {'kernal': ['', *sorted(name for name in kernals if files.get(name) == 8192)], 'drives': drives}


def save_selection(path, storage, mode, value, available):
    if mode not in ROM_SETS:
        raise StorageError('Choose Standard or Alternate ROM Selection.')
    selection = selection_fields(value, mode)
    if (selection['kernal'] not in available['kernal']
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
    selections[mode] = selection
    save_json_settings(path, selections)
    return selections


def selection_file(selection, slot):
    return selection['kernal'] if slot == 'kernal' else selection['drives'][slot]


def public_selections(selections):
    return {mode: {key: value[key] for key in ('name', 'kernal', 'drives')}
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


def kernal_hash(request):
    data = request('GET', '/v1/machine:readmem?address=E000&length=8192', 'KERNAL readback', raw=True)
    if len(data) != 8192:
        raise StorageError('The C64U returned incomplete KERNAL bytes.')
    return sha256(data).hexdigest()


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


def drive_roms_match(values, drives):
    return all(not item['enabled'] or item['rom'] == values[DRIVE_CATEGORIES[drive]][drive_field(item['type'])]
               for drive, item in drives.items())


def rom_status(request, selections):
    values = current_values(request)
    for mode, selection in selections.items():
        if (values == rom_values(selection) and kernal_hash(request) == selection['kernalHash']
                and drive_roms_match(values, drive_status(request))):
            return {'mode': mode, 'name': selection['name']}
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


def verify_activation(request, values, digest):
    deadline = monotonic() + 8
    while True:
        try:
            if kernal_hash(request) == digest and drive_roms_match(values, drive_status(request)):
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
    active_before = kernal_hash(request)
    selection = selections[mode]
    if args.get('selection') != public_selections(selections)[mode]:
        raise StorageError('The saved ROM selection changed. Review it before switching.')
    requested = rom_values(selection)
    expected = selection['kernalHash']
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
    try:
        request('POST', '/v1/configs', 'ROM configuration update', json_body=requested)
        if current_values(request) != requested:
            raise StorageError('The C64U did not confirm all seven ROM selections.')
        drive_status(request, require_empty=True)
        request('PUT', '/v1/machine:reboot', 'ROM activation reboot')
        verify_activation(request, requested, expected)
        if current_values(request) != requested:
            raise StorageError('The ROM selections changed during activation.')
    except StorageError as failure:
        try:
            drive_status(request, require_empty=True)
            request('POST', '/v1/configs', 'ROM configuration restoration', json_body=previous)
            if current_values(request) != previous:
                raise StorageError('The C64U did not confirm the original ROM selections.')
            try:
                unchanged = kernal_hash(request) == active_before
            except StorageError:
                unchanged = False
            restored_hash = active_before
            if not unchanged:
                restored_hash = restore_active_kernal(request, storage, previous, active_before)
            verify_activation(request, previous, restored_hash)
            if current_values(request) != previous:
                raise StorageError('The C64U did not retain the original ROM selections.')
        except StorageError as rollback:
            raise StorageError(f'{failure} Could not verify restoration: {rollback}') from rollback
        recovery = ('The previous ROM selections were restored.' if restored_hash == active_before else
                    'The previous ROM selections were restored, but the formerly active KERNAL could not be recovered. '
                    'The configured KERNAL is now active.')
        raise StorageError(f'{failure} {recovery}') from failure
    return {'mode': mode, 'name': selection['name']}
