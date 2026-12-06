# SPDX-License-Identifier: CC0-1.0
from dataclasses import asdict
import re
from urllib.parse import quote, urlencode

from live_fs import StorageError, segment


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
    if verified['current'] != value:
        raise StorageError(f'The C64U did not confirm the printer setting “{FIELDS[key]}”.')
    return verified


def change_setting(request, key, value):
    if key not in FIELDS or key == 'output':
        raise StorageError('Choose a supported printer setting.')
    setting = read_setting(request, key)
    values = setting.get('values')
    if isinstance(values, list):
        valid = value in values
    else:
        valid = type(value) is int and setting['min'] <= value <= setting['max']
    if not valid:
        raise StorageError('The requested printer value is unavailable.')
    return setting if value == setting['current'] else write_setting(request, key, value)


def output_location(storage, output):
    if not isinstance(output, str) or not output.startswith('/'):
        raise StorageError('Choose a printer output directory on SD or USB storage.')
    volume, *parts = output[1:].split('/')
    if not parts:
        raise StorageError('Choose a printer output directory on SD or USB storage.')
    prefix = segment(parts.pop())
    actual_volume = next((name for name in storage.volumes if name.casefold() == volume.casefold()), None)
    if not actual_volume or not storage.writable(actual_volume):
        raise StorageError('The printer output volume is unavailable or read-only.')
    directory = '/' + actual_volume
    path = []
    for part in parts:
        segment(part)
        entry = next((item for item in storage.listing(directory)
                      if item.directory and item.name.casefold() == part.casefold()), None)
        if entry is None:
            raise StorageError(f'Printer output folder “{part}” does not exist.')
        path.append(entry.name)
        directory += '/' + entry.name
    return {'volume': actual_volume, 'path': path}, directory, prefix


def set_output(request, storage, args):
    previous = read_setting(request, 'output')['current']
    prefix = segment(args.get('prefix'))
    location = args.get('location')
    if location is None:
        if not isinstance(previous, str) or '/' not in previous:
            raise StorageError('Choose a printer output directory first.')
        directory = previous.rsplit('/', 1)[0]
        _, path, _ = output_location(storage, directory + '/' + prefix)
    else:
        path = storage.directory(location, write=True)
        directory = path
    storage.listing(path)
    output = f'{directory}/{prefix}'
    if len(output.encode('utf-8')) > 31:
        raise StorageError('The C64U supports up to 31 bytes for the directory and filename prefix together.')
    if output != previous:
        enabled = read_setting(request, 'enabled')['current'] == 'Enabled'
        try:
            if enabled:
                write_setting(request, 'enabled', 'Disabled')
            write_setting(request, 'output', output)
            if enabled:
                write_setting(request, 'enabled', 'Enabled')
        except StorageError as error:
            try:
                if read_setting(request, 'output')['current'] != previous:
                    write_setting(request, 'output', previous)
                if enabled and read_setting(request, 'enabled')['current'] != 'Enabled':
                    write_setting(request, 'enabled', 'Enabled')
            except StorageError as recovery:
                raise StorageError(f'{error} Previous printer settings could not be restored: {recovery}') from recovery
            raise
    return read_setting(request, 'output')


def list_jobs(request, storage):
    output = read_setting(request, 'output')['current']
    location, directory, prefix = output_location(storage, output)
    name = re.escape(prefix)
    pattern = re.compile(rf'{name}(?:-[0-9]{{3,}}\.png|\.txt)?', re.IGNORECASE)
    files = [asdict(entry) for entry in storage.listing(directory)
             if not entry.directory and pattern.fullmatch(entry.name)]
    return {'location': location, 'output': output, 'files': files}
