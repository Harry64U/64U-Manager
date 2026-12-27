# SPDX-License-Identifier: GPL-2.0-or-later
from dataclasses import asdict
from io import BytesIO
from time import monotonic, sleep
import re
from urllib.parse import quote, urlencode

from basic_workshop import memory
from configuration_safety import recover, same_state
from live_fs import StorageError, segment
from printer_test import PNG_FORMATS, SCREEN_COLOR_REGISTERS, test_data, test_program


CATEGORY = 'Printer Settings'
FIELDS = {
    'enabled': 'IEC printer',
    'device': 'Bus ID',
    'emulation': 'Emulation',
    'format': 'Output type',
    'density': 'Ink density',
    'height': 'Page height (default is 60)',
    'margin': 'Page top margin (default is 5)',
    'commodore': 'Commodore charset',
    'epson': 'Epson charset',
    'ibm': 'IBM table 2',
    'output': 'Output file',
}

class MissingOutputDirectory(StorageError):
    def __init__(self, volume, parent, name):
        self.parent = {'volume': volume, 'path': parent}
        self.name = name
        self.path = '/' + '/'.join((volume, *parent, name))
        super().__init__(f'Printer output folder “{self.path}” does not exist.')


def read_setting(request, key):
    field = FIELDS[key]
    route = f'/v1/configs/{quote(CATEGORY)}/{quote(field)}'
    setting = request('GET', route, 'printer settings').get(CATEGORY, {}).get(field)
    if not isinstance(setting, dict) or 'current' not in setting:
        raise StorageError(f'The C64U did not report the printer setting “{field}”.')
    return setting


def write_setting(request, key, value):
    query = urlencode({'value': value}, quote_via=quote)
    request('PUT', f'/v1/configs/{quote(CATEGORY)}/{quote(FIELDS[key])}?{query}', 'printer setting change')
    verified = read_setting(request, key)
    if type(verified['current']) is not type(value) or verified['current'] != value:
        raise StorageError(f'The C64U did not confirm the printer setting “{FIELDS[key]}”.')
    return verified


def writable(item):
    return not (item.get('readOnly') or item.get('readonly') or item.get('writable') is False
                or item.get('disabled') or item.get('enabled') is False)


def change_setting(request, key, value, expected):
    if key not in FIELDS or key == 'output':
        raise StorageError('Choose a supported printer setting.')
    setting = read_setting(request, key)
    if type(expected) is not type(setting['current']) or expected != setting['current'] or not writable(setting):
        raise StorageError('Printer settings changed or are read-only. Refresh before saving.')
    values = setting.get('values')
    if isinstance(values, list):
        valid = value in values
    else:
        valid = type(value) is int and setting['min'] <= value <= setting['max']
    if not valid:
        raise StorageError('The requested printer value is unavailable.')
    if value == expected:
        return setting
    try:
        return write_setting(request, key, value)
    except (StorageError, OSError) as error:
        recover(error, {key:expected}, {key:value}, [key],
                lambda: {key:read_setting(request,key)['current']},
                lambda k,v: write_setting(request,k,v))


def matching_name(requested, reported):
    if requested in reported:
        return requested
    matches = [name for name in reported if name.casefold() == requested.casefold()]
    if len(matches) > 1:
        raise StorageError(f'“{requested}” matches multiple names. Choose the exact name in the folder picker.')
    return matches[0] if matches else None


def resolve_directory(storage, volume, parts):
    actual_volume = matching_name(segment(volume), storage.volumes)
    if actual_volume is None or not storage.writable(actual_volume):
        raise StorageError('The printer output volume is unavailable or read-only.')
    directory = '/' + actual_volume
    path = []
    for part in parts:
        actual = matching_name(segment(part), [entry.name for entry in storage.listing(directory) if entry.directory])
        if actual is None:
            raise MissingOutputDirectory(actual_volume, path, part)
        path.append(actual)
        directory += '/' + actual
    return {'volume': actual_volume, 'path': path}, directory


def output_location(storage, output):
    if not isinstance(output, str) or not output.startswith('/'):
        raise StorageError('Choose a printer output directory on SD or USB storage.')
    volume, *parts = output[1:].split('/')
    if not parts:
        raise StorageError('Choose a printer output directory on SD or USB storage.')
    prefix = segment(parts.pop())
    location, directory = resolve_directory(storage, volume, parts)
    return location, directory, prefix


def set_output(request, storage, args):
    def snapshot():
        report = request('GET', f'/v1/configs/{quote(CATEGORY)}/*', 'printer category check').get(CATEGORY, {})
        if set(report) != set(FIELDS.values()) or any(not isinstance(v,dict) or 'current' not in v
                                                     or not writable(v) for v in report.values()):
            raise StorageError('Cannot verify the entire Printer Settings category. Flash save blocked.')
        return {k:report[name]['current'] for k,name in FIELDS.items()}
    before = snapshot()
    if before.get('enabled') not in ('Enabled', 'Disabled'):
        raise StorageError('Unsupported printer enable state.')
    temporary = args.get('sessionOnly') is True
    if 'sessionOnly' in args and (not temporary or 'confirmFlash' in args):
        raise StorageError('Apply and Save to Flash must be separate operations.')
    if (not temporary and args.get('confirmFlash') is not True) or not same_state(args.get('expected'), before):
        raise StorageError('Refresh printer settings and confirm the entire category before saving.')
    previous = before['output']
    prefix = segment(args.get('prefix'))
    location = args.get('location')
    if location is None:
        if not isinstance(previous, str) or '/' not in previous:
            raise StorageError('Choose a printer output directory first.')
        configured_directory = previous.rsplit('/', 1)[0]
        _, directory, _ = output_location(storage, f'{configured_directory}/{prefix}')
    else:
        if not isinstance(location, dict) or not isinstance(location.get('path'), list):
            raise StorageError('Invalid storage location.')
        _, directory = resolve_directory(storage, location.get('volume'), location['path'])
        previous_volume = previous.split('/', 2)[1] if isinstance(previous, str) and previous.startswith('/') else ''
        volume, *parts = directory[1:].split('/')
        if previous_volume.casefold() == volume.casefold():
            volume = previous_volume
        configured_directory = '/' + '/'.join((volume, *parts))
    storage.listing(directory)
    output = f'{configured_directory}/{prefix}'
    if len(output.encode('utf-8')) > 31:
        raise StorageError('The C64U supports up to 31 bytes for the directory and filename prefix together.')
    wanted = {**before, 'output':output}
    attempted = []
    flashing = False
    try:
        if output != previous:
            enabled = before['enabled'] == 'Enabled'
            if enabled:
                attempted.append('enabled')
                write_setting(request, 'enabled', 'Disabled')
            attempted.append('output')
            write_setting(request, 'output', output)
            if enabled:
                write_setting(request, 'enabled', 'Enabled')
        if not same_state(snapshot(), wanted):
            raise StorageError('Printer settings changed. Refresh and check the current values.')
        if not temporary:
            flashing = True
            request('PUT', f'/v1/configs/{quote(CATEGORY)}:save_to_flash', 'save printer settings to flash')
        verified = read_setting(request, 'output')
        if verified['current'] != output or not same_state(snapshot(), wanted):
            raise StorageError('The C64U did not confirm the saved printer settings.')
        return verified
    except (StorageError, OSError) as error:
        def restore(key, value):
            if key == 'output' and read_setting(request, 'enabled')['current'] != 'Disabled':
                raise StorageError('Review the live printer before restoring its path.')
            write_setting(request, key, value)
        recover(error, before, {**wanted, 'enabled':'Disabled'}, attempted, snapshot,
                restore, irreversible=flashing)


def create_output_directory(request, storage, args):
    output = read_setting(request, 'output')['current']
    if output != args.get('expected'):
        raise StorageError('The printer output path changed. Refresh and try again.')
    try:
        output_location(storage, output)
    except MissingOutputDirectory as missing:
        if missing.path != args.get('path'):
            raise StorageError('The missing printer folder changed. Refresh and try again.') from missing
        storage.mkdir(missing.parent, missing.name)
    return list_jobs(request, storage)


def list_jobs(request, storage):
    output = read_setting(request, 'output')['current']
    try:
        location, directory, prefix = output_location(storage, output)
    except MissingOutputDirectory as missing:
        return {'location': missing.parent, 'output': output, 'files': [],
                'missingDirectory': missing.path, 'error': str(missing)}
    name = re.escape(prefix)
    pattern = re.compile(rf'{name}(?:-[0-9]{{3,}}\.png|\.txt)?', re.IGNORECASE)
    files = [asdict(entry) for entry in storage.listing(directory)
             if not entry.directory and pattern.fullmatch(entry.name)]
    return {'location': location, 'output': output, 'files': files}


def print_test(request, storage, args):
    if args.get('confirmed') is not True:
        raise StorageError('Confirm before running the printer test program on the C64.')
    settings = request('GET', f'/v1/configs/{quote(CATEGORY)}', 'printer settings').get(CATEGORY, {})
    enabled, device, emulation, output, target = (
        settings.get(FIELDS[key]) for key in ('enabled', 'device', 'emulation', 'format', 'output')
    )
    if enabled != 'Enabled':
        raise StorageError('Enable the IEC printer before running Print Test.')
    if args.get('format') != output or args.get('output') != target:
        raise StorageError('The printer output settings changed. Refresh and try again.')
    _, directory, prefix = output_location(storage, target)
    image_output = output in PNG_FORMATS
    pattern = re.compile(rf'{re.escape(prefix)}-[0-9]{{3,}}\.png', re.IGNORECASE)
    text_name = prefix + ('.txt' if output == 'ASCII' else '')
    before = {entry.name.casefold(): entry.size for entry in storage.listing(directory) if not entry.directory}
    expected = (before.get(text_name.casefold()) or 0) + len(test_data(emulation, output)) if not image_output else None

    screen_colors = tuple(memory(request, address, 1)[0] & 0x0f for address in SCREEN_COLOR_REGISTERS)
    lowercase = bool(memory(request, 0xd018, 1)[0] & 0x02)
    program = test_program(device, emulation, output, screen_colors, lowercase)
    request('POST', '/v1/runners:run_prg', 'printer test program', body=program)
    deadline = monotonic() + max(40, len(program) / 100 + 10)
    while monotonic() < deadline:
        for entry in storage.listing(directory):
            if entry.directory or not entry.size:
                continue
            name = entry.name.casefold()
            if not image_output and name == text_name.casefold() and entry.size == expected:
                return entry.name
            if image_output and name not in before and pattern.fullmatch(entry.name):
                page = BytesIO()
                try:
                    storage.retrieve(f'{directory}/{entry.name}', entry.size, page)
                except StorageError:
                    continue
                if page.getvalue().startswith(b'\x89PNG\r\n\x1a\n') and page.getvalue().endswith(b'IEND\xaeB\x60\x82'):
                    return entry.name
        sleep(.25)
    raise StorageError('The C64U did not produce a complete test job in the configured printer output folder.')
