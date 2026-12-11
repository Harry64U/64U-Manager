# SPDX-License-Identifier: CC0-1.0
"""Serve 64U Manager and its local HTTP-to-FTP adapter on IPv4 loopback."""
from argparse import ArgumentParser, SUPPRESS
from contextlib import contextmanager
from dataclasses import asdict
from errno import EADDRINUSE
from ftplib import Error as FTPError
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from functools import partial
import re
from secrets import compare_digest, token_hex
import os
import sys
import socket
from struct import pack
import signal
from tempfile import TemporaryFile
from threading import Event, Lock, Thread
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from disk_editor import MAX_DNP_FILE, disk_editor
from cartridge import CARTRIDGES, build_crt, cartridge_profile
from disk_boot import IEC_ADDRESSES, boot_program
from disk_images import DIRECTORY_FORMATS, GEOMETRIES, MOUNT_FORMATS, geometry, image_format, read_directory
from lifecycle import instance_lock, instance_record, publish_backend
from live_fs import DownloadCancelled, DownloadFTP, VIRTUAL_DRIVE, Storage, StorageError, connect, segment
from printer import (FIELDS as PRINTER_FIELDS, change_setting as change_printer_setting, create_output_directory,
                     list_jobs as printer_jobs, print_test as print_test_job, read_setting as read_printer_setting,
                     set_output as set_printer_output)
from rom_switch import (available_roms, load_selections, public_selections, rom_status, save_selection, switch_roms)
from settings import config_path, device_address, read_json_settings, read_settings, save_json_settings, save_settings, server_port, service_state
from title_config import SOURCE_FORMATS, VIDEO_MODES, launch_configuration, load_config, title_config
from version import read_version
from vic_stream import VicVideo
from vic_joystick import VicJoystick
from basic_workshop import machine_command as basic_machine_command, program_bytes as basic_program_bytes
from configurations import JOYSTICK_CATEGORY, JOYSTICK_SETTING, joystick_status, manage_configurations
from partition_persistence import save_partitions
from profiles import (ProfileEditorCatalog, ProfileStore, capture_profile, edit_profile_values,
                      profile_edit_options, restore_profile)
from virtual_drive import CARTRIDGE, Mailbox, change_setting, configuration, map_storage

ROOT = Path(__file__).resolve().parent
CHUNK = 128 * 1024
LIVE_RUNTIME = b'export const liveMode = true;\nexport const reuManagement = true;\nexport const connectionSettings = true;\n'
STORAGE_LABELS = {
    'usb2': 'Internal USB',
    'usb0': 'External USB0',
    'usb1': 'External USB1',
    'sd': 'Internal SD',
    'temp': 'Temp',
    'flash': 'Flash',
}
DISK_COMMANDS = {'disk-directory', 'disk-drives', 'disk-mount', 'disk-mount-readonly', 'disk-mount-run'}
BLANK_DISK_BLOCKS = {'d64': 664, 'd71': 1328, 'd81': 3160}
DRIVE_COMMANDS = {'drive-status', 'drive-change', 'drive-mount', 'drive-create-dnp'}
DRIVE_SLOTS = range(8, 16)
REU_COMMANDS = {'reu-status', 'reu-change'}
PRINTER_COMMANDS = {'printer-status', 'printer-change', 'printer-output', 'printer-jobs', 'printer-create-output', 'printer-test'}
JOYSTICK_COMMANDS = {'joystick-status', 'joystick-change'}
VIDEO_COMMANDS = {'video-status', 'video-change'}
COMMAND_INTERFACE_COMMANDS = {'command-interface-status', 'command-interface-change'}
REU_CATEGORY = 'C64 and Cartridge Settings'
REU_SETTINGS = {'mode': 'RAM Expansion Unit', 'size': 'REU Size'}
RUNNERS = {
    'run-prg': ('run_prg', r'\.(?:prg|p[0-9]{2})'),
    'run-cartridge': ('run_crt', r'\.crt'),
    'play-sid': ('sidplay', r'\.sid'),
}


def modem_listener_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=1) as connection:
            # Abort the probe instead of creating a normally closed modem call.
            linger = pack('HH' if sys.platform == 'win32' else 'ii', 1, 0)
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
        return True
    except OSError:
        return False


def rest_request(host, method, path, service, body=None, *, raw=False, json_body=None, allow_missing=False):
    connection = HTTPConnection(host, timeout=10)
    try:
        headers = {'Content-Type': 'application/octet-stream'} if body is not None else {}
        if json_body is not None:
            body = json.dumps(json_body).encode()
            headers = {'Content-Type': 'application/json'}
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        status = response.status
        data = response.read(64 * 1024)
    except (OSError, HTTPException) as error:
        raise StorageError(f'The C64U {service} did not confirm completion. Check the C64U before retrying.') from error
    finally:
        connection.close()

    if allow_missing and status == 404:
        return None
    if raw and 200 <= status < 300:
        return data
    try:
        payload = json.loads(data)
    except (UnicodeError, ValueError):
        payload = None
    errors = payload.get('errors') if isinstance(payload, dict) else None
    if isinstance(errors, list) and errors:
        detail = '; '.join(str(error) for error in errors)
        raise StorageError(f'The C64U {service} rejected the request: {detail}')
    if not 200 <= status < 300:
        raise StorageError(f'The C64U {service} returned HTTP {status}.')
    if errors != []:
        raise StorageError(f'The C64U {service} did not confirm completion.')
    return payload


def run_file(host, storage, command, args):
    directory = storage.directory(args['location'])
    entry, = storage.selected(directory, [args['name']])
    route, extension = RUNNERS[command]
    if entry.directory or not re.fullmatch(extension, Path(entry.name).suffix.lower()):
        raise StorageError('Select a compatible file for this action.')
    query = urlencode({'file': directory + '/' + entry.name}, quote_via=quote)
    if command == 'run-cartridge':
        request = partial(rest_request, host)
        with launch_configuration(request, storage, directory, entry.name, partial(protect_cfg_drives, host)):
            request('PUT', f'/v1/runners:{route}?{query}', 'program runner')
    else:
        rest_request(host, 'PUT', f'/v1/runners:{route}?{query}', 'program runner')


def convert_cartridge(storage, args):
    location, source, name = (args[key] for key in ('location', 'source', 'name'))
    folder = storage.directory(location, write=True)
    if storage.in_dnp(folder):
        raise StorageError('Choose a writable folder on C64U storage outside a DNP image.')
    entry, = storage.selected(folder, [source])
    if entry.directory or image_format(entry.name) not in ('bin', 'rom'):
        raise StorageError('Choose a BIN or ROM file.')
    segment(name)
    if image_format(name) != 'crt' or name.casefold() == entry.name.casefold():
        raise StorageError('Choose a separate output filename ending in .crt.')
    kind = args['type']
    if not isinstance(kind, str):
        raise StorageError('Choose a supported cartridge type.')
    cartridge_profile(kind, entry.size)
    if entry.size != args['size']:
        raise StorageError('The source ROM size changed. Refresh the file list and try again.')
    raw = BytesIO()
    storage.retrieve(folder + '/' + entry.name, entry.size, raw)
    image = build_crt(raw.getvalue(), kind)
    storage.upload(location, name, BytesIO(image), len(image), args.get('replacement'))
    return name


def supports_drive_type(host, drive, model):
    if drive['type'] == model:
        return True
    _, models = drive_setting(host, drive['id'], 'Drive Type')
    return model in models.get('values', [])


def floppy_type_selection(selections, id):
    selected = selections.get(id)
    return selected if selected in MOUNT_FORMATS.values() else 'Auto'


def can_mount_image(host, drive, model, selection):
    if not drive['enabled']:
        return False
    if selection == 'Auto':
        return supports_drive_type(host, drive, model)
    return drive['type'] == selection == model


def disk_drives(host, payload=None):
    if payload is None:
        payload = rest_request(host, 'GET', '/v1/drives', 'drive status')
    drives = []
    groups = payload.get('drives')
    if not isinstance(groups, list):
        raise StorageError('The C64U returned an invalid drive list.')
    for group in groups:
        if not isinstance(group, dict):
            raise StorageError('The C64U returned an invalid drive entry.')
        for key, item in group.items():
            if not re.fullmatch('[a-z]', key):
                continue
            if not isinstance(item, dict):
                raise StorageError('The C64U returned an invalid floppy drive.')
            image, directory = item.get('image_file'), item.get('image_path')
            if (not isinstance(image, str) or not isinstance(directory, str) or
                    type(item.get('enabled')) is not bool or type(item.get('bus_id')) is not int or
                    not isinstance(item.get('type'), str)):
                raise StorageError('The C64U returned incomplete floppy drive status.')
            if image and not image.startswith('/'):
                if not directory.startswith('/'):
                    raise StorageError('The C64U did not report the mounted image’s absolute path.')
                image = directory.rstrip('/') + '/' + image
            drives.append({'id': key, 'number': item['bus_id'], 'type': item['type'],
                           'enabled': item['enabled'], 'image': image})
    return drives


def protect_cfg_drives(host, changes):
    categories = {'a': 'Drive A Settings', 'b': 'Drive B Settings'}
    if not changes.keys() & categories.values():
        return
    for drive in disk_drives(host):
        if drive['image'] and categories.get(drive['id']) in changes:
            raise StorageError(f'Eject the disk in IEC {drive["number"]} before applying its drive settings.')


def protect_mounted(host, paths):
    candidates = [path.casefold() for path in paths]
    payload = rest_request(host, 'GET', '/v1/drives', 'drive status')
    for drive in disk_drives(host, payload):
        image = drive['image'].casefold()
        if any(image == path or image.startswith(path + '/') for path in candidates):
            raise StorageError(f'The image mounted on drive {drive["number"]} is protected. Remove it on the C64U before changing it.')
    for part in (software_drive(payload) or {}).get('partitions', []):
        mapped = part['path'].rstrip('/').casefold()
        if any(mapped == path or mapped.startswith(path + '/') for path in candidates):
            raise StorageError('This path contains a Virtual Hard Drive mapping. Remove the mapping on the C64U before changing it.')


def partition_volumes(host, storage):
    payload = rest_request(host, 'GET', '/v1/drives', 'Virtual Hard Drive mappings')
    drive = software_drive(payload) or {}
    partitions = {}
    for part in drive.get('partitions', []):
        path = part['path'].rstrip('/')
        if not path.startswith('/'):
            continue
        pieces = path[1:].split('/')
        try:
            for piece in pieces:
                segment(piece)
        except StorageError:
            continue
        volume = next((name for name in storage.volumes if name.casefold() == pieces[0].casefold()), None)
        if volume is None:
            continue
        path = '/' + '/'.join([volume, *pieces[1:]])
        name = 'Partition ' + str(part['id'])
        partitions[name] = path
    return partitions


def partition_entries(storage):
    entries = []
    for name, path in storage.partitions.items():
        volume, *folders = path[1:].split('/')
        label = STORAGE_LABELS.get(volume.casefold(), volume)
        display = ' · '.join((name, ' / '.join([label, *folders])))
        entries.append({'name': name, 'directory': True, 'size': None, 'displayName': display,
                        'writable': storage.writable(volume), 'dnp': path.lower().endswith('.dnp')})
    return entries


def eject_floppy(host, drive, mount_modes):
    id = drive['id']
    rest_request(host, 'PUT', f'/v1/drives/{id}:remove', f'disk ejection on drive {drive["number"]}')
    drives = disk_drives(host)
    if {**drive, 'image': ''} not in drives:
        raise StorageError(f'The C64U did not confirm ejection on drive {drive["number"]}.')
    mount_modes.pop(id, None)
    return drives


def eject_virtual_floppies(host, mount_modes):
    drives = disk_drives(host)
    for id in ('a', 'b'):
        target = next((drive for drive in drives if drive['id'] == id), None)
        if target and target['image']:
            drives = eject_floppy(host, target, mount_modes)
    return not any(drive['id'] in ('a', 'b') and drive['image'] for drive in drives)


def reboot_machine(host, args, mount_modes):
    if args.get('confirmed') is not True:
        raise StorageError('Confirm before rebooting the C64.')
    if args.get('ejectFloppies') is True and not eject_virtual_floppies(host, mount_modes):
        raise StorageError('A virtual floppy disk is still mounted. The C64 was not rebooted.')
    rest_request(host, 'PUT', '/v1/machine:reboot', 'reboot')


def disk_command(host, storage, command, args, mount_modes, type_selections=None):
    type_selections = type_selections or {}
    location = args['location']
    parent = storage.directory(location)
    entry, = storage.selected(parent, [args['name']])
    kind = image_format(entry.name)
    path = parent + '/' + entry.name
    if entry.directory:
        raise StorageError('Select a supported disk image file.')
    if command == 'disk-directory':
        if kind not in DIRECTORY_FORMATS:
            raise StorageError('This disk format does not support directory viewing.')
        geometry(kind, entry.size)
        data = BytesIO()
        storage.retrieve(path, entry.size, data)
        return read_directory(kind, data.getvalue())

    required_type = MOUNT_FORMATS.get(kind)
    if not required_type:
        raise StorageError('Mounting is unavailable for this disk format.')
    run = command == 'disk-mount-run'
    read_only = command == 'disk-mount-readonly' or (run and not storage.writable(location['volume']))
    mode = 'readonly' if read_only else args.get('mountMode', 'readwrite')
    if mode not in ('readwrite', 'readonly', 'unlinked'):
        raise StorageError('Invalid disk access mode.')
    duplicate_choice = args.get('duplicateMount')
    if duplicate_choice not in (None, 'readonly', 'accept'):
        raise StorageError('Invalid duplicate mount choice.')
    if duplicate_choice == 'readonly':
        mode = 'readonly'

    drives = [drive for drive in disk_drives(host) if drive['id'] in ('a', 'b')]
    if command == 'disk-drives':
        for drive in drives:
            selection = floppy_type_selection(type_selections, drive['id'])
            drive['compatible'] = can_mount_image(host, drive, required_type, selection)
        return drives
    target = next((drive for drive in drives if drive['id'] == args.get('drive')), None)
    selection = floppy_type_selection(type_selections, target['id']) if target else 'Auto'
    if target and selection != 'Auto' and not can_mount_image(host, target, required_type, selection):
        raise StorageError(f'Drive {target["id"].upper()} is set to {selection}. An enabled drive in {required_type} mode is required. Select Auto or set the drive type manually.')
    if not target or not can_mount_image(host, target, required_type, selection):
        raise StorageError(f'Select an enabled drive that supports the {required_type} mode.')
    if run and (target['number'] not in IEC_ADDRESSES or target['number'] != args.get('expectedNumber')):
        raise StorageError('The selected IEC address changed or is unsupported. Choose the drive again.')
    if target['image'] != args.get('expectedImage'):
        raise StorageError('The mounted image changed. Open the drive selection again.')
    if command == 'drive-mount' and target['type'] != args['expectedType']:
        raise StorageError('The drive type changed. Choose the disk again.')
    duplicate = any(drive['id'] != target['id'] and drive['image'].casefold() == path.casefold()
                    for drive in drives)
    if duplicate and (duplicate_choice is None or mode != 'readonly'):
        # Firmware read-only opens cannot write the shared image. Keep
        # duplicate writable and temporary-write mounts disabled.
        return {'duplicateMount': {'allowOriginal': mode == 'readonly'}}
    if mode != 'readonly' and not storage.writable(location['volume']):
        raise StorageError('This storage volume requires a read-only mount.')
    if run:
        def check_config(changes):
            protect_cfg_drives(host, changes)
            category = f'Drive {target["id"].upper()} Settings'
            configured = changes.get(category, {}).get('Drive Type')
            if configured is not None and configured != required_type:
                raise StorageError(f'The CFG selects {configured}, but this disk requires {required_type} mode.')

        with launch_configuration(partial(rest_request, host), storage, parent, entry.name, check_config) as changed:
            if changed:
                updated = disk_drives(host)
                selected = next((drive for drive in updated if drive['id'] == target['id']), None)
                if (not selected or not can_mount_image(host, selected, required_type, selection)
                        or selected['image'] != target['image'] or selected['number'] not in IEC_ADDRESSES
                        or any(drive['id'] != selected['id'] and (
                            (mode != 'readonly' and drive['image'].casefold() == path.casefold())
                            or (drive['enabled'] and drive['number'] == selected['number'])) for drive in updated)):
                    raise StorageError('The CFG leaves the selected drive incompatible or unavailable for Load and Run.')
                target = selected
            mount_floppy(host, target, path, kind, mode, mount_modes, selection)
    else:
        mount_floppy(host, target, path, kind, mode, mount_modes, selection)
    if run:
        try:
            rest_request(host, 'POST', '/v1/runners:run_prg', 'disk startup',
                         body=boot_program(target['number']))
        except StorageError as error:
            raise StorageError(f'The disk is mounted on IEC {target["number"]}, but startup could not be confirmed. {error}') from error
    return None


def set_floppy_type(host, drive, model, mount_modes):
    if drive['type'] == model:
        return drive
    if drive['image']:
        raise StorageError('Eject the disk before changing the drive settings.')
    id = drive['id']
    query = urlencode({'mode': model})
    rest_request(host, 'PUT', f'/v1/drives/{id}:set_mode?{query}', 'drive change')
    mount_modes.pop(id, None)
    after = next((item for item in disk_drives(host) if item['id'] == id), None)
    if after != {**drive, 'type': model}:
        raise StorageError(f'The C64U did not confirm {model} mode on drive {drive["number"]}.')
    return after


def mount_floppy(host, drive, path, kind, mode, mount_modes, selection):
    if drive['image']:
        updated = eject_floppy(host, drive, mount_modes)
        drive = next(item for item in updated if item['id'] == drive['id'])
    target = set_floppy_type(host, drive, MOUNT_FORMATS[kind], mount_modes) if selection == 'Auto' else drive
    query = urlencode({'image': path, 'type': kind, 'mode': mode}, quote_via=quote)
    rest_request(host, 'PUT', f'/v1/drives/{target["id"]}:mount?{query}', 'drive mount')
    try:
        confirmed = next((item for item in disk_drives(host) if item['id'] == target['id']), None)
    except StorageError as error:
        raise StorageError(f'The mount request succeeded, but drive {target["number"]} could not be verified: {error}') from None
    if not confirmed or (confirmed['number'], confirmed['type'], confirmed['enabled'], confirmed['image'].casefold()) != (
            target['number'], target['type'], True, path.casefold()):
        raise StorageError(f'The C64U did not confirm the expected drive type and image on drive {target["number"]}.')
    mount_modes[target['id']] = (confirmed['image'].casefold(), mode)


def command_interface_management(request, command, arguments):
    field = 'Command Interface'
    _, setting = configuration(request, CARTRIDGE, field)
    current = setting.get(field, {}).get('current')
    if current not in ('Enabled', 'Disabled'):
        raise StorageError('The C64U did not report a supported Command Interface setting.')
    if command == 'command-interface-change':
        value = arguments.get('value')
        if value not in ('Enabled', 'Disabled'):
            raise StorageError('Select a supported Command Interface setting.')
        if arguments.get('expected') != current:
            raise StorageError('The Command Interface setting changed. Refresh and try again.')
        if value != current:
            change_setting(request, CARTRIDGE, field, value)
        return value
    return current


def drive_setting(host, drive, name):
    category = 'SoftIEC Drive Settings' if drive == 'softiec' else f'Drive {drive.upper()} Settings'
    route = f'/v1/configs/{quote(category)}/{quote(name)}'
    payload = rest_request(host, 'GET', route, 'drive setting')
    return route, payload.get(category, {}).get(name, {})


def software_drive(payload):
    for group in payload['drives']:
        item = group.get('IEC Drive', group.get('softiec'))
        if isinstance(item, dict) and type(item.get('bus_id')) is int and type(item.get('enabled')) is bool:
            return {'id': 'softiec', 'number': item['bus_id'], 'enabled': item['enabled'],
                    'type': 'DOS emulation', 'image': '',
                    'partitions': [{'id': part['id'], 'path': part['path']} for part in item.get('partitions', [])
                                   if isinstance(part, dict) and type(part.get('id')) is int
                                   and isinstance(part.get('path'), str)]}
    return None


def create_blank_disk(host, storage, args):
    parent = storage.directory(args['location'], write=True)
    if storage.in_dnp(parent):
        raise StorageError('Blank floppy disk images cannot be created inside a DNP partition.')
    kind, name, label, disk_id = (args[key] for key in ('format', 'name', 'label', 'diskId'))
    if not isinstance(kind, str) or kind not in BLANK_DISK_BLOCKS:
        raise StorageError('Select D64, D71 or D81.')
    segment(name)
    if image_format(name) in DIRECTORY_FORMATS:
        name = name.rsplit('.', 1)[0]
    segment(name)
    name += '.' + kind
    if not isinstance(label, str) or not re.fullmatch(r'[A-Za-z0-9 ._-]{1,16}', label) or not label.strip():
        raise StorageError('Enter a disk label of 1–16 letters, digits, spaces, periods, underscores or hyphens.')
    if not isinstance(disk_id, str) or not re.fullmatch(r'[A-Za-z0-9]{2}', disk_id):
        raise StorageError('Enter a two-character disk ID using letters or digits.')
    label, disk_id = label.strip().upper(), disk_id.upper()
    storage.destination(storage.listing(parent), name)
    tracks = GEOMETRIES[kind][0]
    size = sum(tracks) * 256
    storage.check_space(parent, size)

    def write(temporary, created):
        query = urlencode({'diskname': label})
        reply = rest_request(host, 'PUT', '/v1/files/' + quote(temporary, safe='') +
                             ':create_' + kind + '?' + query, 'disk image creation')
        created.append((temporary, False))
        if reply.get('bytes_written') != size:
            raise StorageError('The C64U did not create the expected disk image size.')
        data = BytesIO()
        storage.retrieve(temporary, size, data)
        image = bytearray(data.getvalue())
        # The REST formatter accepts a label only. Set the requested ID in the
        # directory header and, for D81, in both allocation-map ID fields.
        header = sum(tracks[:39 if kind == 'd81' else 17]) * 256
        offsets = (header + 22, header + 260, header + 516) if kind == 'd81' else (header + 0xa2,)
        for offset in offsets:
            image[offset:offset + 2] = disk_id.encode('ascii')
        blocks = BLANK_DISK_BLOCKS[kind]
        expected = {'name': label, 'id': disk_id, 'free': blocks, 'total': blocks, 'entries': []}
        if read_directory(kind, image) != expected:
            raise StorageError('The C64U did not create the expected blank disk directory.')
        storage.ftp.storbinary('STOR ' + temporary, BytesIO(image))
        manifest = {'': (size, sha256(image).digest())}
        storage.verify_tree(temporary, manifest)
        return manifest

    storage.staged(parent, name, write, storage.verify_tree)


def create_dnp(host, storage, args):
    parent = storage.directory(args['location'], write=True)
    name, tracks = args['name'], args['tracks']
    if not name.lower().endswith('.dnp') or type(tracks) is not int or not 1 <= tracks <= 255:
        raise StorageError('Select a DNP filename and a capacity of 1–255 tracks.')
    storage.destination(storage.listing(parent), name)
    size = tracks * 65536
    storage.check_space(parent, size)
    diskname = re.sub(r'[^ -~]', '-', name[:-4].upper())[:16]

    def verify(path, expected):
        folder, filename = path.rsplit('/', 1)
        entry, = storage.selected(folder, [filename])
        if entry.directory or entry.size != expected:
            raise StorageError('The C64U did not create the expected DNP image size.')

    def write(temporary, created):
        query = urlencode({'tracks': tracks, 'diskname': diskname})
        rest_request(host, 'PUT', '/v1/files/' + quote(temporary, safe='') + ':create_dnp?' + query, 'DNP creation')
        created.append((temporary, False))
        verify(temporary, size)
        return size

    storage.staged(parent, name, write, verify)


def drive_management(host, command, args, mount_modes, type_path):
    type_selections = read_json_settings(type_path) if command == 'drive-status' or args.get('action') == 'type' else {}
    payload = rest_request(host, 'GET', '/v1/drives', 'drive status')
    drives = [drive for drive in disk_drives(host, payload) if drive['id'] in ('a', 'b')]
    software = software_drive(payload)
    other = [item for group in payload['drives'] for key, item in group.items()
             if key not in ('a', 'b', 'IEC Drive', 'softiec')]
    if software:
        drives.append(software)

    def available(id, number):
        return (not any(item['id'] != id and item['number'] == number for item in drives)
                and not any(item.get('enabled') and item.get('bus_id') == number for item in other))

    def bus_setting(id):
        return drive_setting(host, id, 'Soft Drive Bus ID' if id == 'softiec' else 'Drive Bus ID')

    if command == 'drive-status':
        for drive in drives:
            id = drive['id']
            if id != 'softiec':
                image, mode = mount_modes.get(id, ('', None))
                if not drive['image'] or drive['image'].casefold() != image:
                    mount_modes.pop(id, None)
                    mode = None
                drive['mountMode'] = mode
                drive['typeSelection'] = floppy_type_selection(type_selections, id)
                _, models = drive_setting(host, id, 'Drive Type')
                drive['types'] = list(dict.fromkeys(kind for kind in MOUNT_FORMATS.values()
                                                    if kind in models.get('values', [])))
            if id == 'softiec':
                _, mode = drive_setting(host, id, 'IEC Drive')
                drive['mode'] = mode.get('current')
            _, bus = bus_setting(id)
            drive['numbers'] = [number for number in DRIVE_SLOTS if bus.get('min', 30) <= number <= bus.get('max', 0)
                                and available(id, number)]
        return drives

    expected = args['expected']
    drive = next((item for item in drives if item['id'] == expected['id']), None)
    if not drive or any(drive[key] != expected[key] for key in ('number', 'type', 'enabled', 'image')):
        raise StorageError('The drive changed. Refresh and try again.')
    id = drive['id']
    route = f'/v1/drives/{id}:'
    action = args['action']
    value = args.get('value')
    if id == 'softiec' and action == 'mode':
        endpoint, mode = drive_setting(host, id, 'IEC Drive')
        if mode.get('current') != expected.get('mode'):
            raise StorageError('The storage drive mode changed. Refresh and try again.')
        if value not in ('Enabled', 'UCI Only', 'Disabled') or value not in mode.get('values', []):
            raise StorageError('Select a supported storage drive mode.')
        if value == 'Enabled' and not available(id, drive['number']):
            raise StorageError('That IEC address is already in use.')
        if value != mode['current']:
            rest_request(host, 'PUT', endpoint + '?' + urlencode({'value': value}), 'storage drive mode change')
            _, confirmed = drive_setting(host, id, 'IEC Drive')
            if confirmed.get('current') != value:
                raise StorageError('The C64U did not confirm the storage drive mode change.')
        return
    if id == 'softiec' and action not in ('enabled', 'number'):
        raise StorageError('This action only applies to an emulated floppy drive.')
    if action == 'type':
        if value != 'Auto':
            if value not in MOUNT_FORMATS.values() or not supports_drive_type(host, drive, value):
                raise StorageError('Select a supported drive type.')
            set_floppy_type(host, drive, value, mount_modes)
        type_selections[id] = value
        save_json_settings(type_path, type_selections)
        return
    if action == 'eject':
        if not drive['image']:
            return
        endpoint, query, key, wanted = route + 'remove', {}, 'image', ''
    elif drive['image']:
        raise StorageError('Eject the disk before changing the drive settings.')
    elif action == 'enabled' and type(value) is bool:
        if value and (any(item['enabled'] and item['id'] != id and item['number'] == drive['number'] for item in drives)
                      or any(item.get('enabled') and item.get('bus_id') == drive['number'] for item in other)):
            raise StorageError('That IEC address is already in use.')
        endpoint, query, key, wanted = route + ('on' if value else 'off'), {}, 'enabled', value
    elif action == 'number':
        endpoint, bus = bus_setting(id)
        if type(value) is not int or value not in DRIVE_SLOTS or not bus.get('min', 30) <= value <= bus.get('max', 0):
            raise StorageError('Select a supported IEC address.')
        if not available(id, value):
            raise StorageError('That IEC address is already in use.')
        query, key, wanted = {'value': value}, 'number', value
    else:
        raise StorageError('Invalid drive action.')
    if drive[key] == wanted:
        return
    if query:
        endpoint += '?' + urlencode(query)
    rest_request(host, 'PUT', endpoint, 'drive change')
    mount_modes.pop(id, None)
    if id == 'softiec':
        after = software_drive(rest_request(host, 'GET', '/v1/drives', 'drive status'))
    else:
        after = next((item for item in disk_drives(host) if item['id'] == id), None)
    if not after or after[key] != wanted:
        raise StorageError('The C64U did not confirm the drive change.')


def reu_setting(host, field):
    label = REU_SETTINGS[field]
    route = f'/v1/configs/{quote(REU_CATEGORY)}/{quote(label)}'
    payload = rest_request(host, 'GET', route, 'REU status')
    setting = payload.get(REU_CATEGORY, {}).get(label, {})
    values, current = setting.get('values'), setting.get('current')
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values) or current not in values:
        raise StorageError('The C64U did not report a supported REU setting.')
    return route, {'current': current, 'values': values}


def reu_management(host, command, args):
    mode = reu_setting(host, 'mode')[1]
    size = reu_setting(host, 'size')[1]
    if command == 'reu-change':
        field, value, expected = args['field'], args['value'], args['expected']
        if expected != {'mode': mode['current'], 'size': size['current']}:
            raise StorageError('The REU settings changed. Refresh and try again.')
        if mode['current'] not in ('Enabled', 'Disabled'):
            raise StorageError('Use the native C64U menu to change GeoRAM mode.')
        allowed = ('Enabled', 'Disabled') if field == 'mode' else size['values'] if field == 'size' else ()
        setting = mode if field == 'mode' else size
        if value not in allowed or value not in setting['values']:
            raise StorageError('The requested REU setting is unavailable.')
        if value != setting['current']:
            route = f'/v1/configs/{quote(REU_CATEGORY)}/{quote(REU_SETTINGS[field])}'
            rest_request(host, 'PUT', route + '?' + urlencode({'value': value}), 'REU change')
            mode = reu_setting(host, 'mode')[1]
            size = reu_setting(host, 'size')[1]
            if (mode if field == 'mode' else size)['current'] != value:
                raise StorageError('The C64U did not confirm the REU change.')
    return {'mode': mode, 'size': size}


def joystick_management(host, command, args):
    route = f'/v1/configs/{quote(JOYSTICK_CATEGORY)}/{quote(JOYSTICK_SETTING)}'

    def read():
        payload = rest_request(host, 'GET', route, 'joystick status')
        setting = payload.get(JOYSTICK_CATEGORY, {}).get(JOYSTICK_SETTING, {})
        state = joystick_status(setting)
        if state is None:
            raise StorageError('The C64U did not report a supported joystick mode.')
        return state

    state = read()
    if command == 'joystick-change':
        value = args.get('value')
        if value not in state['values']:
            raise StorageError('The requested joystick mode is unavailable.')
        if value != state['current']:
            query = urlencode({'value': value}, quote_via=quote)
            rest_request(host, 'PUT', f'{route}?{query}', 'joystick mode change')
            state = read()
            if state['current'] != value:
                raise StorageError('The C64U did not confirm the requested joystick mode. Refresh to check the current mode.')
    return state


def video_management(host, command, args):
    category, setting = 'U64 Specific Settings', 'System Mode'
    route = f'/v1/configs/{quote(category)}/{quote(setting)}'

    def read():
        payload = rest_request(host, 'GET', route, 'video mode', allow_missing=True)
        mode = (payload or {}).get(category, {}).get(setting)
        if mode is None:
            return None
        if not isinstance(mode, dict) or not isinstance(mode.get('values'), list):
            raise StorageError('The device did not report valid video modes.')
        values = [value for value in VIDEO_MODES if value in mode['values']]
        return {'current': mode.get('current'), 'values': values} if values else None

    state = read()
    if command == 'video-change':
        value = args.get('value')
        if state is None or value not in state['values']:
            raise StorageError('The requested video mode is unavailable.')
        if state['current'] != value:
            query = urlencode({'value': value}, quote_via=quote)
            rest_request(host, 'PUT', f'{route}?{query}', 'video mode change')
            state = read()
            if state is None or state['current'] != value:
                raise StorageError('The device did not confirm the requested video mode. Refresh to check the current mode.')
    return state


def system_info(host):
    fields = {'ip_address': host}
    unavailable = []
    for route, name in (('/v1/info', 'device information'), ('/v1/version', 'API version')):
        try:
            payload = rest_request(host, 'GET', route, name)
        except StorageError:
            unavailable.append(name)
            continue
        if route == '/v1/version':
            fields['api_version'] = payload.get('version')
        else:
            for key in ('product', 'hostname', 'firmware_version', 'git_commit_hash',
                        'fpga_version', 'core_version', 'unique_id', 'ethernet_mac', 'wifi_mac'):
                fields[key] = payload.get(key)
    category, item = 'U64 Specific Settings', 'C64U Model'
    try:
        payload = rest_request(host, 'GET', '/v1/configs/' + quote(category) + '/' + quote(item), 'C64U model')
        value = payload.get(category, {}).get(item, {}).get('current')
        if isinstance(value, (str, int)):
            fields['c64u_model'] = str(value)
        else:
            unavailable.append('C64U model')
    except StorageError:
        unavailable.append('C64U model')
    return {'fields': fields, 'unavailable': unavailable}


class LocalServer(ThreadingHTTPServer):
    daemon_threads = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            # Winsock SO_REUSEADDR can permit a second bind to an occupied port.
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, port, host, ftp_port, *, temp_only=False):
        self.version = read_version()
        types = [{'id': key, 'label': profile.label, 'sizes': profile.sizes} for key, profile in CARTRIDGES.items()]
        self.runtime_js = LIVE_RUNTIME + (f'export const version = {json.dumps(self.version)};\n'
                                          f'export const cartridgeTypes = {json.dumps(types)};\n'
                                          f'export const configFormats = {json.dumps(SOURCE_FORMATS)};\n').encode('ascii')
        super().__init__(('127.0.0.1', port), Handler)
        self.target = (host, ftp_port)
        self.temp_only = temp_only
        self.storage_lock = Lock()
        self.profile_catalog = ProfileEditorCatalog()
        self.mount_modes = {}
        self.vic_video = VicVideo()
        self.vic_joystick = VicJoystick()
        self.settings_path = config_path()
        self.replacement = None
        self.lifecycle_lock = Lock()
        self.stopping = Event()
        self.instance_token = None
        self.downloads = {}
        self.downloads_lock = Lock()


    @contextmanager
    def storage_access(self, download):
        if download is None:
            with self.storage_lock:
                yield
            return
        while not self.storage_lock.acquire(timeout=0.1):
            download.check()
        try:
            download.check()
            yield
        finally:
            self.storage_lock.release()

    def update_connection(self, args):
        address = device_address(args['address'])
        port = server_port(args.get('port', self.server_port))
        with self.storage_lock, self.lifecycle_lock:
            if self.stopping.is_set():
                raise ValueError('64U Manager is shutting down.')
            if self.replacement:
                raise ValueError('The server is already switching ports.')
            replacement = None
            if port != self.server_port:
                try:
                    replacement = LocalServer(port, address, self.target[1], temp_only=self.temp_only)
                except OSError as error:
                    if error.errno in (EADDRINUSE, 10048) or getattr(error, 'winerror', None) in (10013, 10048):
                        raise ValueError(f'Port {port} is already in use. Your current settings were kept.') from None
                    raise
                replacement.settings_path = self.settings_path
                replacement.storage_lock = self.storage_lock
                replacement.lifecycle_lock = self.lifecycle_lock
                replacement.stopping = self.stopping
                replacement.instance_token = self.instance_token
            try:
                save_settings(self.settings_path, address, port)
            except OSError:
                if replacement:
                    replacement.server_close()
                raise
            if replacement:
                if self.target[0] == address:
                    replacement.mount_modes = self.mount_modes
                self.replacement = replacement
            elif self.target[0] != address:
                self.target = (address, self.target[1])
                self.mount_modes.clear()
                self.profile_catalog = ProfileEditorCatalog()
        return address, port, replacement


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".woff2": "font/woff2"}
    def version_string(self):
        return f'64U-Manager/{self.server.version}'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get('Host') in (f'127.0.0.1:{port}', f'localhost:{port}')

    def log_message(self, format, *args):
        if sys.stderr is not None:
            super().log_message(format, *args)

    def send_head(self):
        # Always serve the current copy even if a browser retained an older timestamp.
        del self.headers['If-Modified-Since']
        return super().send_head()

    def static(self):
        if not self.valid_host():
            self.send_error(403)
            return False
        path = urlsplit(self.path).path
        allowed = {'/', '/index.html', '/favicon.ico', '/style.css', '/theme.css', '/icons/64u-manager-logo.png', '/icons/64u-manager-favicon.png', '/icons/64u-manager-favicon-16.png'}
        allowed.update(('/vic-viewer.html', '/vic-viewer.css', '/fonts/Bescii-Mono.woff2'))
        allowed.update('/js/' + item.name for item in (ROOT / 'js').glob('*.js'))
        allowed.update('/icons/' + item.name for item in (ROOT / 'icons').glob('*.svg'))
        if path not in allowed:
            self.send_error(404)
            return False
        return True

    def end_headers(self):
        path = urlsplit(self.path).path
        favicon = path in {'/favicon.ico', '/icons/64u-manager-favicon.png',
                           '/icons/64u-manager-favicon-16.png'}
        # Firefox persists bookmark icons only when the response permits storage.
        self.send_header('Cache-Control', 'no-cache' if favicon else 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()

    def do_GET(self):
        if self.static():
            if urlsplit(self.path).path == '/js/runtime.js':
                self.bytes_response(self.server.runtime_js, 'text/javascript')
            else:
                super().do_GET()

    def do_HEAD(self):
        if self.static():
            if urlsplit(self.path).path == '/js/runtime.js':
                self.header('text/javascript', len(self.server.runtime_js))
            else:
                super().do_HEAD()

    def header(self, content_type, size=None, status=200, name=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        if size is not None:
            self.send_header('Content-Length', str(size))
        if name is not None:
            self.send_header('Content-Disposition', "attachment; filename*=UTF-8''" + quote(name, safe=''))
        self.end_headers()

    def bytes_response(self, data, content_type, status=200):
        self.header(content_type, len(data), status)
        self.wfile.write(data)

    def json_response(self, payload, status=200):
        self.bytes_response(json.dumps(payload).encode(), 'application/json', status)

    def length(self, limit=None):
        try:
            length = int(self.headers.get('Content-Length', ''))
        except ValueError as error:
            raise StorageError('A valid Content-Length is required.') from error
        if length < 0 or (limit is not None and length > limit):
            raise StorageError('The request exceeds the supported size.')
        return length

    def do_POST(self):
        origin = self.headers.get('Origin')
        if (not self.valid_host() or self.headers.get('X-C64UE-Request') != '1'
                or origin not in (None, 'http://' + self.headers.get('Host', ''))):
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path == '/api/backend-shutdown':
            # This credential is private to the local launchers. Browsers never receive it.
            supplied = self.headers.get('X-64U-Instance', '')
            token = self.server.instance_token
            if (origin is not None or self.headers.get('Sec-Fetch-Mode') is not None or
                    not token or not supplied.isascii() or not compare_digest(token, supplied)):
                self.send_error(403)
                return
            with self.server.lifecycle_lock:
                self.server.stopping.set()
            try:
                self.json_response({'pid': os.getpid()})
            finally:
                Thread(target=self.server.shutdown, daemon=True).start()
            return
        commands = {'volumes', 'list', 'search-tree', 'mkdir', 'rename', 'remove', 'transfer', 'duplicate', 'upload', 'download', 'download-cancel', 'disk-create', 'disk-edit', 'cartridge-convert', 'machine-reset', 'machine-reboot', 'drive-eject-all', 'rom-status', 'rom-switch', 'rom-selection', 'system-info', *DISK_COMMANDS, *RUNNERS, *DRIVE_COMMANDS, *REU_COMMANDS, *JOYSTICK_COMMANDS, *VIDEO_COMMANDS, *COMMAND_INTERFACE_COMMANDS, *PRINTER_COMMANDS, 'local-settings'}
        if url.path == '/api/vic-video':
            params = parse_qs(url.query)
            transport = params.get('transport', ['unicast'])[0]
            self.server.vic_video.serve(self, rest_request, transport, params.get('keyboard', [''])[0])
            return
        if url.path == '/api/vic-audio':
            video = self.server.vic_video
            token = parse_qs(url.query).get('session', [''])[0]
            video.audio.serve(self, rest_request, video, token)
            return
        if url.path == '/api/vic-joystick':
            self.server.vic_joystick.serve(self, rest_request)
            return
        if url.path == '/api/vic-keyboard':
            self.server.vic_video.keyboard.serve(self, rest_request)
            return
        command = url.path.removeprefix('/api/')
        commands.update(('title-config-open', 'title-config-save', 'load-config',
                         'virtual-drive-companion', 'virtual-drive-map', 'virtual-drive-save-partitions',
                         'basic-workshop-machine', 'basic-workshop-save', 'configurations-read', 'configurations-save'))
        profile_actions = {'open', 'list', 'get', 'create', 'edit', 'rename', 'duplicate', 'delete',
                           'lock', 'unlock', 'import', 'export', 'edit-options', 'edit-settings', 'restore-preview', 'restore'}
        commands.update('profile-' + action for action in profile_actions)
        if command not in commands or not url.path.startswith('/api/'):
            self.send_error(404)
            return
        connected = False
        output_started = False
        download = None
        streaming = command in ('transfer', 'remove', 'duplicate', 'search-tree')

        def emit(payload):
            self.wfile.write(json.dumps(payload).encode() + b'\n')
            self.wfile.flush()

        def progress(done, total, unit):
            emit({'progress': [done, total, unit]})

        try:
            with TemporaryFile() as data:
                if command == 'upload':
                    query = parse_qs(url.query, strict_parsing=True)
                    length = self.length()
                    arguments = json.loads(query['metadata'][0])
                    remaining = length
                    while remaining:
                        block = self.rfile.read(min(CHUNK, remaining))
                        if not block:
                            raise StorageError('The browser did not finish sending the upload.')
                        data.write(block)
                        remaining -= len(block)
                    data.seek(0)
                else:
                    arguments = json.loads(self.rfile.read(self.length(4 * ((MAX_DNP_FILE + 28) // 3) + 4096 if command == 'disk-edit' else 1024 * 1024)))
                if not isinstance(arguments, dict):
                    raise StorageError('Invalid request.')
                if command in ('download', 'download-cancel') and (
                        'downloadId' in arguments or command == 'download-cancel'):
                    token = arguments.get('downloadId')
                    if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f-]{36}', token):
                        raise StorageError('Invalid download identifier.')
                    if command == 'download-cancel':
                        with self.server.downloads_lock:
                            active = self.server.downloads.get(token)
                        if active is not None:
                            active.cancel()
                            active.done.wait()
                        self.json_response({'value': active is not None})
                        return
                    with self.server.downloads_lock:
                        if token in self.server.downloads:
                            raise StorageError('This download is already active.')
                        download = DownloadFTP()
                        self.server.downloads[token] = download
                if command == 'local-settings':
                    replacement = None
                    try:
                        if 'address' in arguments:
                            address, port, replacement = self.server.update_connection(arguments)
                        else:
                            address, port = self.server.target[0], self.server.server_port
                    except (OSError, ValueError) as error:
                        self.json_response({'error': str(error)}, 400)
                        return
                    try:
                        self.json_response({'application': 'c64ue-pc-edition', 'version': self.server.version,
                                            'value': {'address': address, 'port': port}, 'pid': os.getpid(),
                                            'service': service_state() is not None})
                    finally:
                        if replacement:
                            Thread(target=self.server.shutdown, daemon=True).start()
                    return
                if command.startswith('profile-'):
                    action = command.removeprefix('profile-')
                    legacy = self.server.settings_path.with_name('configuration-profiles.json')
                    with self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Enter the C64U address in Connection Settings.')
                        with connect(*self.server.target) as ftp:
                            connected = True
                            storage = Storage(ftp, discover_volumes=False)
                            try:
                                with instance_lock('profiles-sd.lock', timeout=5):
                                    result = self.profile_command(action, arguments, storage, legacy)
                            except TimeoutError as error:
                                raise StorageError('Configuration profiles are busy. Try again.') from error
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
                    return
                if command == 'system-info':
                    target = self.server.target
                    if not target[0]:
                        raise StorageError('Connect to a device to view system information.')
                    result = system_info(target[0])
                    if result['fields'].get('firmware_version'):
                        with self.server.storage_lock:
                            if self.server.target == target:
                                self.server.profile_catalog.identify(target, result['fields'])
                    self.json_response({'value': result})
                    return
                if command == 'virtual-drive-companion':
                    with self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Enter the C64U address in Connection Settings.')
                        connected = True
                        result = Mailbox(partial(rest_request, host)).header() is not None
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
                    return
                if command in ('configurations-read', 'configurations-save'):
                    with self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Enter the C64U address in Connection Settings.')
                        device_request = partial(rest_request, host)
                        if command == 'configurations-read':
                            device_request = self.server.profile_catalog.observe(self.server.target, device_request)
                        edits = arguments.get('values')
                        if (command == 'configurations-save' and arguments.get('group') == 'system-bus'
                                and isinstance(edits, dict) and 'Fast Reset' in edits):
                            with connect(*self.server.target) as ftp:
                                result = manage_configurations(device_request, arguments, save=True, storage=Storage(ftp))
                        else:
                            result = manage_configurations(device_request, arguments,
                                                           save=command == 'configurations-save',
                                                           modem_probe=partial(modem_listener_open, host))
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
                    return
                if command in REU_COMMANDS | JOYSTICK_COMMANDS | VIDEO_COMMANDS | COMMAND_INTERFACE_COMMANDS | PRINTER_COMMANDS or command in ('basic-workshop-machine', 'machine-reset', 'machine-reboot', 'drive-eject-all', 'rom-status', 'rom-switch', 'rom-selection'):
                    with self.server.storage_lock:
                        if not self.server.target[0]:
                            raise StorageError('Enter the C64U address in Connection Settings.')
                        connected = True
                        host = self.server.target[0]
                        if command == 'basic-workshop-machine':
                            result = basic_machine_command(partial(rest_request, host), arguments)
                        elif command == 'machine-reset':
                            if arguments.get('confirmed') is not True:
                                raise StorageError('Confirm before resetting the C64.')
                            rest_request(host, 'PUT', '/v1/machine:reset', 'reset')
                            result = None
                        elif command == 'machine-reboot':
                            reboot_machine(host, arguments, self.server.mount_modes)
                            result = None
                        elif command == 'drive-eject-all':
                            if arguments.get('confirmed') is not True:
                                raise StorageError('Confirm before ejecting all virtual floppy disks.')
                            if not eject_virtual_floppies(host, self.server.mount_modes):
                                raise StorageError('A virtual floppy disk is still mounted.')
                            result = None
                        elif command in ('rom-status', 'rom-switch', 'rom-selection'):
                            device_request = partial(rest_request, host)
                            path = self.server.settings_path.with_name('rom-sets.json')
                            if command == 'rom-status':
                                selections = load_selections(path)
                                result = {**rom_status(device_request, selections), 'selections': public_selections(selections)}
                            else:
                                with connect(*self.server.target) as ftp:
                                    storage = Storage(ftp)
                                    if command == 'rom-selection':
                                        observe = (partial(self.server.profile_catalog.observe_roms, self.server.target)
                                                   if 'selection' not in arguments else None)
                                        options = available_roms(device_request, storage, observe=observe)
                                        selections = (save_selection(path, storage, arguments.get('mode'),
                                                                     arguments['selection'], options)
                                                      if 'selection' in arguments else load_selections(path))
                                        result = {'selections': public_selections(selections), 'options': options}
                                    else:
                                        selections = load_selections(path)
                                        result = {**switch_roms(device_request, storage, arguments, selections),
                                                  'selections': public_selections(selections)}
                        elif command in PRINTER_COMMANDS:
                            device_request = partial(rest_request, host)
                            if command == 'printer-status':
                                result = {key: read_printer_setting(device_request, key) for key in PRINTER_FIELDS}
                            elif command == 'printer-change':
                                result = change_printer_setting(device_request, arguments.get('field'), arguments.get('value'))
                            else:
                                with connect(*self.server.target) as ftp:
                                    storage = Storage(ftp, temp_only=self.server.temp_only)
                                    if command == 'printer-output':
                                        result = set_printer_output(device_request, storage, arguments)
                                    elif command == 'printer-create-output':
                                        result = create_output_directory(device_request, storage, arguments)
                                    elif command == 'printer-test':
                                        result = print_test_job(device_request, storage, arguments)
                                    else:
                                        result = printer_jobs(device_request, storage)
                        elif command in COMMAND_INTERFACE_COMMANDS:
                            # Use the same lock as Virtual Hard Drive mapping and companion cleanup.
                            result = command_interface_management(partial(rest_request, host), command, arguments)
                        elif command in VIDEO_COMMANDS:
                            result = video_management(host, command, arguments)
                        elif command in JOYSTICK_COMMANDS:
                            result = joystick_management(host, command, arguments)
                        else:
                            result = reu_management(host, command, arguments)
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
                    return
                with self.server.storage_access(download):
                    if not self.server.target[0]:
                        raise StorageError('Enter the C64U address in Connection Settings.')
                    ftp_connection = (connect(*self.server.target) if download is None
                                      else connect(*self.server.target, download=download))
                    with ftp_connection as ftp:
                        connected = True
                        host = self.server.target[0]
                        storage = Storage(ftp, temp_only=self.server.temp_only,
                                          mounted_guard=lambda paths: protect_mounted(host, paths))
                        locations = [arguments.get('location'), arguments.get('destination')]
                        if command == 'disk-edit' and isinstance(arguments.get('source'), dict):
                            locations.append(arguments['source'].get('location'))
                        uses_virtual = any(isinstance(location, dict) and location.get('volume') == VIRTUAL_DRIVE
                                           for location in locations)
                        if not self.server.temp_only and (command == 'volumes' or uses_virtual):
                            try:
                                storage.partitions = partition_volumes(host, storage)
                            except StorageError:
                                if uses_virtual:
                                    raise
                        if streaming:
                            self.header('application/x-ndjson')
                            output_started = True
                        if command in RUNNERS:
                            result = run_file(host, storage, command, arguments)
                        elif command in DISK_COMMANDS or command == 'drive-mount':
                            selections = read_json_settings(self.server.settings_path.with_name('floppy-drive-types.json'))
                            result = disk_command(host, storage, command, arguments, self.server.mount_modes, selections)
                        elif command == 'download' and download is not None:
                            result = storage.download(arguments['location'], arguments['names'], data, download.check)
                        elif command == 'search-tree':
                            for path, entries in storage.search_folders(arguments['location']):
                                emit({'progress': [path, entries]})
                            result = None
                        elif command == 'disk-edit':
                            result = disk_editor(storage, arguments)
                        elif command == 'disk-create':
                            result = create_blank_disk(host, storage, arguments)
                        elif command == 'cartridge-convert':
                            result = convert_cartridge(storage, arguments)
                        elif command in ('title-config-open', 'title-config-save'):
                            request = partial(rest_request, host)
                            if command == 'title-config-open':
                                request = self.server.profile_catalog.observe(self.server.target, request)
                            result = title_config(request, storage, arguments, save=command == 'title-config-save')
                        elif command == 'load-config':
                            result = load_config(partial(rest_request, host), storage, arguments,
                                                 partial(protect_cfg_drives, host))
                        elif command == 'drive-create-dnp':
                            result = create_dnp(host, storage, arguments)
                        elif command == 'basic-workshop-save':
                            location = arguments.get('location')
                            name = arguments.get('name')
                            parent = storage.directory(location, write=True)
                            if storage.in_dnp(parent):
                                raise StorageError('Choose a destination folder outside disk images.')
                            if not isinstance(name, str) or not name.lower().endswith('.prg'):
                                raise StorageError('Use a .prg filename.')
                            prg = basic_program_bytes(arguments.get('bytes'))
                            data.write(prg)
                            data.seek(0)
                            result = storage.upload(location, name, data, len(prg), arguments.get('replacement'))
                        elif command in ('virtual-drive-map', 'virtual-drive-save-partitions'):
                            request = partial(rest_request, host)

                            def read_mappings():
                                drive = software_drive(request('GET', '/v1/drives', 'Virtual Hard Drive mappings'))
                                if drive is None:
                                    raise StorageError('The Virtual Hard Drive is unavailable.')
                                return {part['id']: part['path'] for part in drive['partitions']}

                            if command == 'virtual-drive-save-partitions':
                                result = save_partitions(request, ftp, arguments.get('expected'), read_mappings)
                            else:
                                result = map_storage(request, storage, arguments, read_mappings)
                        elif command in DRIVE_COMMANDS:
                            type_path = self.server.settings_path.with_name('floppy-drive-types.json')
                            result = drive_management(host, command, arguments, self.server.mount_modes, type_path)
                        else:
                            result = self.perform(storage, command, arguments, data, progress,
                                                  length if command == 'upload' else None)
                if streaming:
                    emit({'value': result, 'connected': True, 'deviceAddress': host})
                elif command == 'download':
                    if download is not None:
                        download.check()
                    name, content_type = result
                    size = data.tell()
                    data.seek(0)
                    self.header(content_type, size, name=name)
                    output_started = True
                    while chunk := data.read(CHUNK):
                        if download is not None:
                            download.check()
                        self.wfile.write(chunk)
                else:
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
        except (DownloadCancelled, KeyError, TypeError, ValueError, FTPError, StorageError, OSError, EOFError) as error:
            if download is not None and download.cancelled.is_set():
                if not output_started:
                    # An empty HTTP connection close can make Firefox replay the POST.
                    try:
                        self.json_response({'cancelled': True})
                    except OSError:
                        pass
                return
            if isinstance(error, (BrokenPipeError, ConnectionResetError)):
                if not output_started:
                    try:
                        self.json_response({'error': str(error), 'connected': False}, 502)
                    except OSError:
                        pass
                return
            cause = error
            while cause:
                if isinstance(cause, (OSError, EOFError, HTTPException)):
                    connected = False
                cause = cause.__cause__
            if isinstance(error, (KeyError, TypeError, ValueError)):
                message = 'Invalid request.'
            else:
                message = str(error) or 'The FTP connection closed unexpectedly.'
            payload = {'error': message, 'connected': connected}
            if output_started:
                if streaming:
                    emit(payload)
            else:
                self.json_response(payload, 400 if connected else 502)

        finally:
            if download is not None:
                with self.server.downloads_lock:
                    del self.server.downloads[token]
                    download.done.set()

    def profile_command(self, action, arguments, storage, legacy):
        profiles = ProfileStore(storage)
        if legacy.exists():
            with instance_lock(legacy.with_suffix('.lock'), timeout=5):
                profiles.migrate(legacy)
        if action == 'open':
            saved = profiles.command('list', {})
            profile = next((item for item in saved if item['id'] == arguments.get('preferred')),
                           saved[0] if saved else None)
            if profile is None:
                return {'profiles': [], 'selectedId': None, 'options': None}
        elif action == 'edit-options':
            profile = profiles.command('export', arguments)
        elif action not in ('create', 'edit-settings', 'restore-preview', 'restore'):
            return profiles.command(action, arguments)

        target = self.server.target
        host = target[0]
        request = partial(rest_request, host)
        info = request('GET', '/v1/info', 'profile firmware check')
        catalog = self.server.profile_catalog
        catalog.identify(target, info)
        if (info.get('product'), info.get('firmware_version')) != ('C64 Ultimate', '1.2.1'):
            raise StorageError('Configuration profiles require qualified C64 Ultimate firmware 1.2.1.')
        if action in ('open', 'edit-options'):
            fields = catalog.fields(target, request, storage)
            options = profile_edit_options(request, storage, profile, fields=fields)
            if action == 'open':
                return {'profiles': saved, 'selectedId': profile['id'], 'options': options}
            return options

        # This wrapper only records metadata. All requests below still reach the hardware.
        request = catalog.observe(target, request)
        if action == 'create':
            return profiles.command(action, arguments, partial(capture_profile, request, storage))
        if action == 'edit-settings':
            return profiles.command('edit', arguments, edit=lambda profile: edit_profile_values(
                request, storage, profile, arguments))

        def eject_profile_disk(drive, expected):
            live = next((item for item in disk_drives(host, {'drives': [{drive: expected}]})
                         if item['id'] == drive), None)
            if not live:
                raise StorageError('The selected drive state is unavailable.')
            eject_floppy(host, live, self.server.mount_modes)

        profile = profiles.command('export', arguments)
        return restore_profile(request, storage, profile, device_key=host,
                               preview=action == 'restore-preview', confirmation=arguments.get('confirmation'),
                               eject_disk=eject_profile_disk)

    @staticmethod
    def perform(storage, command, args, data, progress, length):
        if command == 'volumes':
            volumes = [{'id': name, 'label': STORAGE_LABELS.get(name.casefold(), name),
                        'detail': 'Writable' if storage.writable(name) else 'Read-only',
                        'writable': storage.writable(name)} for name in storage.volumes]
            if storage.partitions:
                entries = partition_entries(storage)
                volumes.append({'id': VIRTUAL_DRIVE, 'label': 'Virtual Hard Drive',
                                'writable': any(entry['writable'] for entry in entries), 'partitions': entries})
            return volumes
        location = args['location']
        if command == 'list':
            if location == {'volume': VIRTUAL_DRIVE, 'path': []}:
                return partition_entries(storage)
            directory = storage.directory(location)
            entries = [asdict(entry) for entry in storage.listing(directory)]
            if location['volume'] == VIRTUAL_DRIVE and not storage.in_dnp(directory):
                for entry in entries:
                    if not entry['directory'] and entry['name'].lower().endswith('.dnp'):
                        entry['browseDnp'] = True
            return entries
        if command == 'mkdir':
            storage.mkdir(location, args['name'])
        elif command == 'rename':
            storage.rename(location, args['old'], args['name'], args.get('replacement'))
        elif command == 'remove':
            storage.remove(location, args['names'], progress)
        elif command == 'duplicate':
            storage.duplicate(location, args['names'], progress)
        elif command == 'transfer':
            if type(args['move']) is not bool:
                raise StorageError('Invalid transfer mode.')
            storage.transfer(location, args['names'], args['destination'], args['move'], progress, args.get('replacements'))
        elif command == 'upload':
            storage.upload(location, args['name'], data, length, args.get('replacement'))
        elif command == 'download':
            return storage.download(location, args['names'], data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--host', help='Override the saved C64U IPv4 address for this launch')
    parser.add_argument('--ftp-port', default=21, type=int)
    parser.add_argument('--port', type=int, help='Override the saved local HTTP port for this launch')
    parser.add_argument('--service-stdin', action='store_true', help=SUPPRESS)
    options = parser.parse_args()
    try:
        host, port = read_settings(config_path())
        if options.host is not None:
            host = device_address(options.host)
        if options.port is not None:
            port = server_port(options.port)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    with instance_lock('backend.lock'):
        stop = Event()

        def request_stop(*_):
            if not stop.is_set():
                stop.set()
                server.stopping.set()
                Thread(target=server.shutdown, daemon=True).start()

        def monitor_service():
            sys.stdin.buffer.read(1)
            request_stop()

        try:
            server = LocalServer(port, host, options.ftp_port)
        except ValueError as error:
            parser.error(str(error))
        except OSError as error:
            parser.exit(1, f'Cannot listen on localhost:{port}: {error}\n')
        server.instance_token = token_hex(32)
        if service_state() is not None:
            signal.signal(signal.SIGTERM, request_stop)
        if options.service_stdin:
            Thread(target=monitor_service, daemon=True).start()
        try:
            while True:
                with server:
                    publish_backend(server.server_port, server.instance_token)
                    if sys.stdout is not None:
                        print(f'64U Manager {server.version} live mode: http://localhost:{server.server_port}/', flush=True)
                    try:
                        if not server.stopping.is_set():
                            server.serve_forever()
                    except KeyboardInterrupt:
                        server.stopping.set()
                replacement = server.replacement
                if server.stopping.is_set() or replacement is None:
                    if replacement is not None:
                        replacement.server_close()
                    break
                server = replacement
        finally:
            instance_record().unlink(missing_ok=True)


if __name__ == '__main__':
    main()
