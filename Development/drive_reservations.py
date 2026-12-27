# SPDX-License-Identifier: GPL-2.0-or-later
"""Manager-local physical drive assignments. No hardware probing or writes."""
import json
from urllib.parse import parse_qs, unquote, urlsplit

from live_fs import StorageError
from settings import config_path, save_json_settings

SLOTS = range(8, 16)
SLOT_KEYS = frozenset(map(str, SLOTS))
MODELS = ('Commodore 1541', 'Commodore 1541-II', 'Commodore 1571', 'Commodore 1581',
          'SD2IEC', 'Physical Hard Drive', 'Other')
BUSES = {'Drive A Settings': ('Drive Bus ID', 'Drive'),
         'Drive B Settings': ('Drive Bus ID', 'Drive'),
         'SoftIEC Drive Settings': ('Soft Drive Bus ID', 'IEC Drive')}


def path():
    return config_path().with_name('physical-drives.json')


def validate(entries):
    if not isinstance(entries, dict):
        raise StorageError('Expected a list of physical drive assignments.')
    for key, entry in entries.items():
        if (key not in SLOT_KEYS or not isinstance(entry, dict)
                or set(entry) != {'model', 'name'} or entry['model'] not in MODELS
                or not isinstance(entry['name'], str)):
            raise StorageError('Invalid physical drive assignment. Check physical-drives.json.')
    return entries


def read():
    try:
        return validate(json.loads(path().read_text(encoding='utf-8')))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise StorageError('Cannot verify physical-drives.json. Check the Manager settings folder.') from error


def require_free(entries, number):
    if str(number) in entries:
        raise StorageError(f'Drive {number} is reserved for {entries[str(number)]["model"]}. '
                           'Use Drives to resolve the conflict.')


def update(args, devices):
    """Called under the service storage lock. Compare before moving or releasing."""
    entries = read()
    if not args:
        return entries
    if 'legacy' in args:
        # Import existing v1.1.1 labels even if a virtual device masks one.
        for key, item in validate(args['legacy']).items():
            # Keep differing labels in the browser for explicit resolution.
            entries.setdefault(key, item)
    else:
        source, dest = args.get('source'), args.get('destination')
        if (type(source) is not int or source not in SLOTS or type(dest) is not int or dest not in SLOTS
                or 'expected' not in args or entries.get(str(source)) != args['expected']
                or 'assignment' not in args):
            raise StorageError('Drive assignments changed. Refresh Drives and try again.')
        if dest != source:
            if str(source) not in entries:
                raise StorageError('Select an assigned drive to move.')
            require_free(entries, dest)
            if args['assignment'] != entries[str(source)]:
                raise StorageError('Move one existing device at a time.')
        item = args['assignment']
        if item is not None:
            validate({str(dest): item})
            # Disabled virtual drives still own their configured numbers.
            if dest in devices():
                raise StorageError(f'Drive {dest} is in use. Choose a free drive number.')
        entries.pop(str(source), None)
        if item is not None:
            entries[str(dest)] = item
    save_json_settings(path(), entries)
    return entries


def guard_config(method, url, body, current):
    """Cover direct setting writes, profile/CFG loads, recommendations and restores."""
    if method not in ('PUT', 'POST') or not url.startswith('/v1/configs'):
        return
    route = urlsplit(url)
    changes = body or {}
    if method == 'PUT':
        parts = route.path.split('/')
        if len(parts) != 5:
            return
        changes = {unquote(parts[3]): {unquote(parts[4]): parse_qs(route.query).get('value', [''])[0]}}
    for category, (bus, power) in BUSES.items():
        edits = changes.get(category, {})
        if bus in edits:
            require_free(read(), int(edits[bus]))
        elif edits.get(power) == 'Enabled':
            entries = read()
            if entries:
                require_free(entries, current(category, bus))
