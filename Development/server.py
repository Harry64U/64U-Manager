# SPDX-License-Identifier: GPL-2.0-or-later
"""Serve 64U Manager and its local HTTP-to-FTP adapter on IPv4 loopback."""
from argparse import ArgumentParser, SUPPRESS
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import asdict
from datetime import datetime, timezone
from errno import EADDRINUSE
from ftplib import Error as FTPError
from hashlib import sha256
from http.client import HTTPException
from c64u_http import DeviceHTTPConnection as HTTPConnection
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from functools import partial
import re
from secrets import compare_digest, token_hex
import os
import sys
import socket
from struct import pack
import signal
from time import monotonic
from tempfile import TemporaryFile
import configuration_backups as backups
import network_recovery
import recommendations
from guided_setup import assess
from configuration_safety import OperationBusy, OperationGate, recover
from threading import Event, Lock, Thread
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from disk_editor import Disk, MAX_DNP_FILE, MountedImageError, disk_editor
from cartridge import CARTRIDGES, build_crt, cartridge_profile
import drive_reservations as reservations
import physical_iec
from disk_boot import IEC_ADDRESSES, boot_program
from disk_images import DIRECTORY_FORMATS, GEOMETRIES, MOUNT_FORMATS, geometry, image_format, read_directory
from gcr_image import SIGNATURES as GCR_FORMATS
from lifecycle import instance_lock, instance_record, publish_backend
from urllib.parse import unquote
import remote_files as rf
from live_fs import DownloadCancelled, DownloadFTP, VIRTUAL_DRIVE, Storage, StorageError, connect, segment
from printer import (FIELDS as PRINTER_FIELDS, change_setting as change_printer_setting, create_output_directory,
                     list_jobs as printer_jobs, print_test as print_test_job, read_setting as read_printer_setting,
                     set_output as set_printer_output)
from rom_switch import (available_roms, load_selections, public_selections, reset_reference, rom_status, save_selection, switch_roms)
from settings import config_path, device_address, read_json_settings, read_settings, save_json_settings, save_settings, server_port, service_state
from title_config import ConfigReviewRequired, SOURCE_FORMATS, VIDEO_MODES, launch_configuration, load_config, title_config
from version import read_version
from vic_stream import VicVideo
from vic_joystick import VicJoystick
from basic_workshop import ImmediateInput, TransientReadError, machine_command as basic_machine_command, program_bytes as basic_program_bytes
from configurations import JOYSTICK_CATEGORY, JOYSTICK_SETTING, joystick_status, manage_configurations
from audio_test import AudioTest
from display_test import DisplayTest, pattern_number
from sid_diagnostics import Capture, MailboxConnectTimeout, SidTest, sources as sid_sources
from paddle_test import JoystickTest, KeyboardTest, PaddleTest, MouseTest
from restore_test import RestoreTest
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
DISK_COMMANDS = {'disk-directory', 'disk-drives', 'disk-mount', 'disk-mount-readonly', 'disk-mount-run',
                 'disk-dma-load', 'disk-dma-run', 'disk-mount-prg'}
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
PROGRAM_EXTENSION = r'\.(?:prg|p[0-9]{2})'
RUNNERS = {
    'load-prg': ('load_prg', PROGRAM_EXTENSION),
    'run-prg': ('run_prg', PROGRAM_EXTENSION),
    'run-cartridge': ('run_crt', r'\.crt'),
    'play-sid': ('sidplay', r'\.sid'),
    'play-mus': ('sidplay', r'\.mus'),
    'play-mod': ('modplay', r'\.mod'),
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


# Shared by all REST reads, including the lazy pre-write configuration backup.
_assignment_deadline = ContextVar('assignment_deadline', default=None)


def assignment_budget(timeout):
    deadline = _assignment_deadline.get()
    if deadline is None:
        return timeout
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise StorageError('Drive assignment timed out.')
    return min(timeout, remaining)


_sid_job_context = ContextVar('sid_job_context', default=None)


def rest_request(host, method, path, service, body=None, *, raw=False, json_body=None, allow_missing=False, timeout=10):
    def current_bus(category, field):
        route = f'/v1/configs/{quote(category)}/{quote(field)}'
        return rest_request(host, 'GET', route, 'IEC reservation check')[category][field]['current']

    reservations.guard_config(method, path, json_body, current_bus)
    assignment_budget(timeout)
    backups.before_write(host, method, path, json_body)
    job = _sid_job_context.get()
    started = monotonic()
    connection = HTTPConnection(host, timeout=assignment_budget(timeout))
    step = 'preparing request'
    header_start = None
    try:
        headers = {'Content-Type': 'application/octet-stream'} if body is not None else {}
        if json_body is not None:
            body = json.dumps(json_body).encode()
            headers = {'Content-Type': 'application/json'}
        if job or service == 'SID watchdog':
            step = 'connecting'
            # Reserve time for another independent connection within the
            # existing read budget. Never retry or shorten a write.
            poll = job and method == 'GET' and service == 'BASIC memory read' and timeout <= .30
            if poll:
                connection.timeout = min(timeout, .18)
            connection.connect()
            if poll:
                connection.sock.settimeout(max(.001, timeout-(monotonic()-started)))
            step = 'sending request'
        connection.request(method, path, body=body, headers=headers)
        step = 'waiting for response headers'
        header_start = monotonic()
        response = connection.getresponse()
        step = 'reading response body'
        try:
            status = response.status
            data = response.read(64 * 1024)
        finally:
            response.close()
        if job:
            job.transport(method,path,service,started,step,status)
    except (OSError, HTTPException) as error:
        if isinstance(connection.key, tuple) and connection.sock and step in ('connecting', 'preparing request'):
            logging.warning('%s C64U transport failed service=%s method=%s step=%s port=%s '
                            'connect_ms=%s skipped=%s error=%s',
                            datetime.now(timezone.utc).isoformat(), service, method, step,
                            connection.key[2], connection.connect_ms, connection.skipped, type(error).__name__)
        if step == 'waiting for response headers':
            logging.warning('%s C64U response headers failed service=%s method=%s port=%s '
                            'connect_ms=%s header_ms=%.1f skipped=%s error=%s',
                            datetime.now(timezone.utc).isoformat(), service, method,
                            connection.key[2] if isinstance(connection.key, tuple) else None, connection.connect_ms,
                            (monotonic()-header_start)*1000, connection.skipped, type(error).__name__)
        if job:
            job.transport(method,path,service,started,step,type(error).__name__)
        if job and step == 'connecting' and poll and isinstance(error, TimeoutError):
            raise MailboxConnectTimeout('SID read connection timed out before transmission.') from error
        if service == 'SID watchdog':
            logging.warning('SID watchdog %s %s failed while %s: %s',method,path,step,type(error).__name__)
        raise StorageError(f'The C64U {service} did not confirm completion. Check the C64U before retrying.') from error
    finally:
        try:
            connection.close()
        finally:
            connection.release_port()

    if allow_missing and status == 404:
        if service == 'main menu display':
            # A missing endpoint must never be mistaken for a closed menu.
            try:
                missing = json.loads(data)
            except (UnicodeError, ValueError):
                missing = None
            if not isinstance(missing,dict) or missing.get('errors') != ['Menu screen unavailable.']:
                raise StorageError('Firmware did not confirm the menu was closed.')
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
        if method == 'GET' and path.startswith('/v1/machine:readmem?') and status in (408, 502, 503, 504):
            raise TransientReadError(f'The C64U {service} returned HTTP {status}.')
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
        with launch_configuration(request, storage, directory, entry.name, partial(protect_cfg_drives, host),
                                  confirmation=args.get('cfgConfirmation'), modem_probe=partial(modem_listener_open, host)):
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
    if raw.tell() != entry.size:
        raise StorageError("ROM transfer size changed. No CRT was created.")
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
    if not drive['enabled'] or str(drive['number']) in reservations.read():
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
    def current(category, field):
        drive = {'Drive A Settings': 'a', 'Drive B Settings': 'b', 'SoftIEC Drive Settings': 'softiec'}[category]
        return drive_setting(host, drive, field)[1]['current']

    reservations.guard_config('POST', '/v1/configs', changes, current)
    categories = {'a': 'Drive A Settings', 'b': 'Drive B Settings'}
    if not changes.keys() & categories.values():
        return
    for drive in disk_drives(host):
        if drive['image'] and categories.get(drive['id']) in changes:
            raise StorageError(f'Eject the disk in Drive {drive["number"]} before applying its drive settings.')


def protect_mounted(host, paths, mount_modes=None):
    candidates = [path.casefold() for path in paths]
    payload = rest_request(host, 'GET', '/v1/drives', 'drive status')
    mounted = []
    notices = []
    for drive in disk_drives(host, payload):
        image = drive['image'].casefold()
        mode = known_mount_mode(drive, mount_modes) if mount_modes is not None else None
        if image and any(image == path or image.startswith(path + '/') for path in candidates):
            mounted.append(str(drive['number']))
            if mode in (None, 'unlinked'):
                access = 'temporary writes' if mode else 'unknown access mode'
                notices.append(f'Drive {drive["number"]} has {access}.')
    if mounted:
        if notices:
            notices.append('The stored image shown here may differ from the mounted working copy. '
                           'Ejecting may discard temporary changes.')
        raise MountedImageError(f'The image mounted on drive {", ".join(mounted)} is protected. '
                                'Eject before editing.', ' '.join(notices))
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


def known_mount_mode(drive, mount_modes):
    # Stock firmware reports the path but not the access mode. Trust only an
    # uninterrupted mount observed in this Manager session.
    image, mode = mount_modes.get(drive['id'], ('', None))
    if not drive['image'] or drive['image'].casefold() != image or mode not in ('readwrite', 'readonly', 'unlinked'):
        mount_modes.pop(drive['id'], None)
        return None
    return mode


def eject_floppy(host, drive, mount_modes):
    id = drive['id']
    try:
        rest_request(host, 'PUT', f'/v1/drives/{id}:remove', f'disk ejection on drive {drive["number"]}')
        drives = disk_drives(host)
        if {**drive, 'image': ''} not in drives:
            raise StorageError('The C64U did not confirm the expected empty drive.')
    except StorageError as error:
        raise StorageError(f'Ejection failed or could not be verified on Drive {drive["number"]}. {error}') from error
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
    program = None
    if command in ('disk-dma-load', 'disk-dma-run', 'disk-mount-prg'):
        if 'revision' not in args:
            raise StorageError('Refresh the disk directory and select the program again.')
        disk = Disk(storage, args)
        program = disk.program(args.get('slots'))
        if command != 'disk-mount-prg':
            runner = 'load_prg' if command == 'disk-dma-load' else 'run_prg'
            rest_request(host, 'POST', f'/v1/runners:{runner}', 'selected program', body=program)
            return None
        parent, entry, kind, path = disk.parent, disk.entry, disk.kind, disk.path
    else:
        parent = storage.directory(location)
        entry, = storage.selected(parent, [args['name']])
        kind = image_format(entry.name)
        path = parent + '/' + entry.name
    if entry.directory:
        raise StorageError('Select a supported disk image file.')
    if command == 'disk-directory':
        if kind in GCR_FORMATS:
            return Disk(storage, args).listing(storage) | {'browseOnly': True}
        if kind not in DIRECTORY_FORMATS:
            raise StorageError('This disk format does not support directory viewing.')
        geometry(kind, entry.size)
        data = BytesIO()
        storage.retrieve(path, entry.size, data)
        return read_directory(kind, data.getvalue())

    required_type = MOUNT_FORMATS.get(kind)
    if not required_type:
        raise StorageError('Mounting is unavailable for this disk format.')
    run = command in ('disk-mount-run', 'disk-mount-prg')
    gcr_program = command == 'disk-mount-prg' and kind in GCR_FORMATS
    read_only = gcr_program or command == 'disk-mount-readonly' or (run and not storage.writable(location['volume']))
    mode = 'readonly' if read_only else args.get('mountMode', 'readwrite')
    if mode not in ('readwrite', 'readonly', 'unlinked'):
        raise StorageError('Invalid disk access mode.')
    duplicate_choice = args.get('duplicateMount')
    if duplicate_choice not in (None, 'readonly', 'accept'):
        raise StorageError('Invalid duplicate mount choice.')
    if duplicate_choice == 'readonly':
        mode = 'readonly'

    drives = [drive for drive in disk_drives(host) if drive['id'] in ('a', 'b')]
    modes = {drive['id']: known_mount_mode(drive, mount_modes) for drive in drives}
    if command == 'disk-drives':
        for drive in drives:
            selection = floppy_type_selection(type_selections, drive['id'])
            drive['sameImage'] = drive['image'].casefold() == path.casefold()
            drive['reserved'] = str(drive['number']) in reservations.read()
            drive['suitable'] = selection == 'Auto' or selection == drive['type'] == required_type
            drive['compatible'] = can_mount_image(host, drive, required_type, selection)
        return drives
    target = next((drive for drive in drives if drive['id'] == args.get('drive')), None)
    if target:
        reservations.require_free(reservations.read(), target['number'])
    selection = floppy_type_selection(type_selections, target['id']) if target else 'Auto'
    if target and selection != 'Auto' and not can_mount_image(host, target, required_type, selection):
        raise StorageError(f'Drive {target["id"].upper()} is set to {selection}. An enabled drive in {required_type} mode is required. Select Auto or set the drive type manually.')
    if not target or not can_mount_image(host, target, required_type, selection):
        raise StorageError(f'Select an enabled drive that supports the {required_type} mode.')
    if run and (target['number'] not in IEC_ADDRESSES or target['number'] != args.get('expectedNumber')):
        raise StorageError('The selected drive number changed or is unsupported. Choose the drive again.')
    if target['image'] != args.get('expectedImage'):
        raise StorageError('The mounted image changed. Open the drive selection again.')
    if command == 'drive-mount' and target['type'] != args['expectedType']:
        raise StorageError('The drive type changed. Choose the disk again.')
    same = target['image'].casefold() == path.casefold()
    current_mode = modes[target['id']]
    # Running never requests a change of access. A plain Load may also opt
    # to keep the existing mount, including an unknown or temporary mode.
    keep = run or (command in ('disk-mount', 'drive-mount') and 'mountMode' not in args)
    reuse = same and target['type'] == required_type and (keep or current_mode == mode)
    if same and keep and not reuse:
        if not current_mode:
            raise StorageError('The drive model must change, but disk access is unknown. Choose a disk access mode before remounting.')
        if not gcr_program:
            mode = current_mode
    duplicate = any(drive['id'] != target['id'] and drive['image'].casefold() == path.casefold()
                    for drive in drives)
    if not reuse and duplicate and (duplicate_choice is None or mode != 'readonly'):
        # Never open another writable handle to an already mounted image.
        return {'duplicateMount': {'allowOriginal': mode == 'readonly'}}
    if not reuse and mode != 'readonly' and not storage.writable(location['volume']):
        raise StorageError('This storage volume requires a read-only mount.')
    replacing = bool(target['image']) and not reuse
    if replacing:
        replacement = {'drive': target['id'], 'number': target['number'], 'image': target['image'],
                       'path': path, 'run': run, 'sameImage': same, 'currentMode': current_mode,
                       'mode': mode, 'type': target['type'], 'requiredType': required_type}
        if args.get('replacement') != replacement:
            return {'replacement': replacement}
    if run:
        def check_config(changes):
            protect_cfg_drives(host, changes)
            category = f'Drive {target["id"].upper()} Settings'
            configured = changes.get(category, {}).get('Drive Type')
            if configured is not None and configured != required_type:
                raise StorageError(f'The CFG selects {configured}, but this disk requires {required_type} mode.')

        with launch_configuration(partial(rest_request, host), storage, parent, entry.name, check_config,
                                  confirmation=args.get('cfgConfirmation'), modem_probe=partial(modem_listener_open, host)) as changed:
            if changed:
                updated = disk_drives(host)
                selected = next((drive for drive in updated if drive['id'] == target['id']), None)
                if (not selected or not can_mount_image(host, selected, required_type, selection)
                        or selected['image'] != target['image'] or selected['number'] not in IEC_ADDRESSES
                        or (target['image'] and selected['type'] != target['type'])
                        or (replacing and selected['number'] != target['number'])
                        or any(drive['id'] != selected['id'] and (
                            (not reuse and mode != 'readonly' and drive['image'].casefold() == path.casefold())
                            or (drive['enabled'] and drive['number'] == selected['number'])) for drive in updated)):
                    raise StorageError('The CFG leaves the selected drive incompatible or unavailable for Load & Run Disk.')
                target = selected
            if not reuse:
                mount_floppy(host, target, path, kind, mode, mount_modes, selection)
    elif not reuse:
        mount_floppy(host, target, path, kind, mode, mount_modes, selection)
    if run:
        try:
            rest_request(host, 'POST', '/v1/runners:run_prg', 'disk startup',
                         body=program if program is not None else boot_program(target['number']))
        except StorageError as error:
            raise StorageError(f'The disk is mounted on Drive {target["number"]}, but startup could not be confirmed. {error}') from error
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
    original = drive['image']
    if original:
        updated = eject_floppy(host, drive, mount_modes)
        drive = next(item for item in updated if item['id'] == drive['id'])
    try:
        target = set_floppy_type(host, drive, MOUNT_FORMATS[kind], mount_modes) if selection == 'Auto' else drive
        mount_and_verify(host, target, path, kind, mode, mount_modes)
    except StorageError as error:
        # A timeout can mean a successful mount with a lost reply. Read back
        # the actual state without repeating the write or attempting startup.
        number = drive['number']
        try:
            observed = next((item for item in disk_drives(host) if item['id'] == drive['id']
                             and item['number'] == number), None)
        except StorageError:
            observed = None
        if not observed:
            state = 'Drive status is unconfirmed.'
        elif not observed['image']:
            state = f'Drive {number} is empty.'
        else:
            state = f'Drive {number} reports "{observed["image"]}".'
        prefix = f'Ejected "{original}". ' if original else ''
        raise StorageError(f'{prefix}Mounting "{path}" on Drive {number} failed or could not be verified. {state} {error}') from error


def mount_and_verify(host, target, path, kind, mode, mount_modes):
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


def save_menu_settings(host, args):
    if args.get('confirmed') is not True:
        raise StorageError('Confirm before saving all pending settings to flash.')
    occupied = reservations.read().copy()
    for drive in ('a','b','softiec'):
        _, setting = drive_setting(host, drive, 'Soft Drive Bus ID' if drive == 'softiec' else 'Drive Bus ID')
        number = setting.get('current')
        if type(number) is not int:
            raise StorageError('Refresh the drive numbers before saving settings.')
        reservations.require_free(occupied, number)
        occupied[str(number)] = {'model': 'another virtual drive'}
    result = rest_request(host, 'PUT', '/v1/configs:save_to_flash', 'save pending settings')
    if not isinstance(result.get('written'), list):
        raise StorageError('The C64U did not report which settings were saved. Check the configuration before continuing.')
    return len(result['written'])


def menu_stream(host, video, args):
    kind = args.get('kind')
    operation = args.get('operation')
    if (args.get('confirmed') is not True or kind not in ('video', 'audio', 'debug')
            or operation not in ('start', 'stop')):
        raise StorageError('Choose a stream and confirm the action.')
    lock = video.audio.session if kind == 'audio' else video.session
    if not lock.acquire(blocking=False):
        raise StorageError('Close Remote Control or wait for the current test to finish.')
    try:
        if operation == 'stop':
            rest_request(host, 'PUT', f'/v1/streams/{kind}:stop', 'stop stream')
            return
        destination = args.get('destination')
        if not isinstance(destination, str) or not re.fullmatch(r'[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?', destination):
            raise StorageError('Enter a network address and optional port.')
        if ':' in destination and not 1 <= int(destination.split(':')[1]) <= 65535:
            raise StorageError('Choose a port between 1 and 65535.')
        if kind == 'video':
            from vic_stream import start_video
            start_video(rest_request, host, destination)
        else:
            rest_request(host, 'PUT', f'/v1/streams/{kind}:start?' + urlencode({'ip':destination}), 'start stream')
    finally:
        lock.release()


def memory_snapshot(host):
    import base64
    data = rest_request(host, 'GET', '/v1/machine:readmem?address=0000&length=65536', 'C64 memory', raw=True)
    if len(data) != 65536:
        raise StorageError('The memory copy was incomplete. No file was saved.')
    return base64.b64encode(data).decode('ascii')


def drive_management(host, command, args, mount_modes, type_path):
    type_selections = read_json_settings(type_path) if command == 'drive-status' or args.get('action') == 'type' else {}
    payload = rest_request(host, 'GET', '/v1/drives', 'drive status')
    drives = [drive for drive in disk_drives(host, payload) if drive['id'] in ('a', 'b')]
    software = software_drive(payload)
    other = [item for group in payload['drives'] for key, item in group.items()
             if key not in ('a', 'b', 'IEC Drive', 'softiec')]
    if software:
        drives.append(software)

    reserved = reservations.read()

    def available(id, number):
        return (str(number) not in reserved and not any(item['id'] != id and item['number'] == number for item in drives)
                and not any(item.get('enabled') and item.get('bus_id') == number for item in other))

    def bus_setting(id):
        return drive_setting(host, id, 'Soft Drive Bus ID' if id == 'softiec' else 'Drive Bus ID')

    if command == 'drive-status':
        saved_slots = read_json_settings(type_path.with_name('virtual-drive-slots.json')).get(host, {})
        for drive in drives:
            id = drive['id']
            if isinstance(saved_slots, dict) and saved_slots.get(id) in DRIVE_SLOTS and saved_slots[id] != drive['number']:
                drive['savedNumber'] = saved_slots[id]
            if id != 'softiec':
                drive['mountMode'] = known_mount_mode(drive, mount_modes)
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
    if action == 'reset':
        if args.get('confirmed') is not True or id not in ('a','b','softiec') or not drive['enabled']:
            raise StorageError('Select an enabled virtual drive and confirm the reset.')
        reservations.require_free(reserved, drive['number'])
        if id == 'softiec':
            physical_iec.unlocked()
        rest_request(host, 'PUT', route + 'reset', 'virtual drive reset')
        return
    if action == 'number':
        reservations.require_free(reserved, value)
    elif (action == 'enabled' and value is True) or (action == 'mode' and value == 'Enabled'):
        reservations.require_free(reserved, drive['number'])
    if id == 'softiec' and action == 'mode':
        endpoint, mode = drive_setting(host, id, 'IEC Drive')
        if mode.get('current') != expected.get('mode'):
            raise StorageError('The storage drive mode changed. Refresh and try again.')
        if value not in ('Enabled', 'UCI Only', 'Disabled') or value not in mode.get('values', []):
            raise StorageError('Select a supported storage drive mode.')
        if value == 'Enabled' and not available(id, drive['number']):
            raise StorageError('That drive number is already in use.')
        if value != mode['current']:
            rest_request(host, 'PUT', endpoint + '?' + urlencode({'value': value}), 'storage drive mode change')
            # The bus enable bit and configured IEC mode are separate fields.
            after = software_drive(rest_request(host, 'GET', '/v1/drives', 'drive status'))
            _, confirmed = drive_setting(host, id, 'IEC Drive')
            if not after or after['number'] != drive['number'] or confirmed.get('current') != value:
                raise StorageError('The C64U did not confirm the storage drive mode change.')
            return {'confirmedPower': dict(after, mode=confirmed['current'])}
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
        eject_floppy(host, drive, mount_modes)
        return
    elif drive['image']:
        raise StorageError('Eject the disk before changing the drive settings.')
    elif action == 'enabled' and type(value) is bool:
        if value and (any(item['enabled'] and item['id'] != id and item['number'] == drive['number'] for item in drives)
                      or any(item.get('enabled') and item.get('bus_id') == drive['number'] for item in other)):
            raise StorageError('That drive number is already in use.')
        endpoint, query, key, wanted = route + ('on' if value else 'off'), {}, 'enabled', value
    elif action == 'number':
        endpoint, bus = bus_setting(id)
        if type(value) is not int or value not in DRIVE_SLOTS or not bus.get('min', 30) <= value <= bus.get('max', 0):
            raise StorageError('Select a supported drive number.')
        if not available(id, value):
            raise StorageError('That drive number is already in use.')
        if args.get('confirmed') is not True:
            raise StorageError('Confirm the move from the current drive number first.')
        if id == 'softiec':
            _, mode = drive_setting(host, id, 'IEC Drive')
            if mode.get('current') != expected.get('mode') or drive['partitions'] != expected.get('partitions'):
                raise StorageError('The storage drive changed. Refresh Drives first.')
        if value == drive['number']:
            return

        # Compute supported choices before committing. The old number becomes
        # available only to peers whose firmware permits it.
        ranges = {d['id']: bus if d['id'] == id else bus_setting(d['id'])[1] for d in drives}
        numbers = {}
        for key, limits in ranges.items():
            numbers[key] = [n for n in DRIVE_SLOTS if limits.get('min',30) <= n <= limits.get('max',0)
                            and str(n) not in reserved and (key == id or n != value)
                            and not any(d['id'] not in (key,id) and d['number'] == n for d in drives)
                            and not any(d.get('enabled') and d.get('bus_id') == n for d in other)]

        def snapshot():
            data = rest_request(host, 'GET', '/v1/drives', 'verify assignment')
            peers = disk_drives(host, data)
            hard = software_drive(data)
            if hard:
                peers.append(hard)
            actual = next((d for d in peers if d['id'] == id), None)
            if not actual:
                raise StorageError('Drive status unavailable. Check the drive assignments.')
            if id == 'softiec' and drive_setting(host, id, 'IEC Drive')[1].get('current') != expected['mode']:
                raise StorageError('The virtual hard drive mode changed.')
            return actual, {d['number'] for d in peers if d['id'] != id} | {
                item.get('bus_id') for group in data['drives'] for key, item in group.items()
                if key not in ('a','b','IEC Drive','softiec') and item.get('enabled')}

        def set_number(number):
            rest_request(host, 'PUT', endpoint + '?' + urlencode({'value':number}), 'drive change')

        path = type_path.with_name('virtual-drive-slots.json')
        saved = read_json_settings(path)
        try:
            set_number(value)
            actual, used = snapshot()
            if actual != dict(drive, number=value) or value in used:
                raise StorageError('The C64U did not confirm the drive move.')
            assignment_budget(10)
            saved.setdefault(host, {})[id] = value
            save_json_settings(path, saved)
        except Exception as failure:
            if _assignment_deadline.get() is not None:
                # Reserve a separate window for verification and safe rollback.
                _assignment_deadline.set(monotonic() + 10)
            # A lost reply does not prove that the number stayed unchanged.
            try:
                actual, used = snapshot()
                if actual == dict(drive, number=value) and drive['number'] not in used:
                    reservations.require_free(reservations.read(), drive['number'])
                    set_number(drive['number'])
                    actual, used = snapshot()
                if actual != drive:
                    raise StorageError('The previous drive settings could not be verified.')
            except Exception as rollback:
                raise StorageError(f'Check both drive numbers before continuing. Recovery unconfirmed. {failure} / {rollback}') from rollback
            raise StorageError(f'Move failed. The previous assignment is unchanged. {failure}') from failure
        return {'confirmedMove':actual, 'numbers':numbers}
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
    if action == 'enabled':
        return {'confirmedPower': after}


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
            if {'mode':mode['current'], 'size':size['current']} != {**expected, field:value}:
                raise StorageError('The C64U did not confirm the REU change.')
    return {'mode': mode, 'size': size}


def joystick_sample(host):
    # Exactly CIA 1 PRA, PRB, DDRA and DDRB. Never read the interrupt register.
    data = rest_request(host, 'GET', '/v1/machine:readmem?address=DC00&length=4',
                        'joystick register read', raw=True, timeout=1.5)
    if len(data) != 4:
        raise StorageError('Incomplete joystick register sample.')
    return list(data)


def quick_setting(host, route, field, state, args, read):
    value = args.get('value')
    if not state or value not in state['values'] or state.get('current') not in state['values']:
        raise StorageError(f'The requested {field} setting is unavailable.')
    before = state['current']
    if args.get('expected') != before:
        raise StorageError(f'{field} changed. Refresh before applying.')
    if value == before:
        return state

    def write(key, target):
        query = urlencode({'value': target}, quote_via=quote)
        rest_request(host, 'PUT', f'{route}?{query}', f'{key} change')

    try:
        write(field, value)
        verified = read()
        if not verified or verified['current'] != value:
            raise StorageError(f'The C64U did not confirm {field}.')
        return verified
    except (StorageError, OSError) as error:
        recover(error, {field:before}, {field:value}, [field],
                lambda: {field:(read() or {}).get('current')}, write)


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
        return quick_setting(host, route, JOYSTICK_SETTING, state, args, read)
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
        return quick_setting(host, route, setting, state, args, read)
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


logging.getLogger('sid.resources').setLevel(logging.INFO)

class SidJob:
    """One server-owned SID run. Readers take snapshots, never execution leases."""

    def __init__(self, server, test, args, host):
        self.server, self.test, self.args, self.host = server, test, args, host
        self.lock = Lock()
        self.finished = Event()
        self.events = []
        self.cursor = 0
        self.started = monotonic()
        self.elapsed = 0
        self.error = None
        self.sample_key = None
        self.requests = 0
        self.next_resource_log = 1
        self.transport_failed = False
        self.batch = {}
        test.managed = True
        test.target_host = host
        self.thread = Thread(target=self.execute, name='SID diagnostics', daemon=False)

    def transport(self, method, path, service, started, step, result):
        self.requests += 1
        if self.requests >= self.next_resource_log:
            self.next_resource_log = self.requests + 1000
            try:
                status = Path('/proc/self/status').read_text().splitlines()
                stats = [line.strip() for line in status if line.startswith(('VmRSS:', 'Threads:'))]
                logging.getLogger('sid.resources').info('%s SID resources request=%d %s descriptors=%d events=%d',
                             datetime.now(timezone.utc).isoformat(), self.requests,
                             ' '.join(stats), len(os.listdir('/proc/self/fd')), len(self.events))
            except OSError:
                # Non-Linux hosts may not expose process counters.
                pass
        ms = (monotonic()-started)*1000
        failed = not isinstance(result,int) or result >= 400
        if failed or ms >= 250 or self.requests % 1000 == 0 or self.transport_failed:
            telemetry = getattr(self.test,'telemetry',{})
            logging.warning('%s SID request=%d elapsed=%.3fs source=%s batch=%s stage=%s lease=%s %s %s %s phase=%s result=%s duration=%.1fms',
                datetime.now(timezone.utc).isoformat(), self.requests, monotonic()-self.started,
                self.test.selection, self.batch, telemetry.get('stage'), telemetry.get('lease'),
                method, path if method=='GET' else path.partition('?')[0], service, step, result, ms)
        self.transport_failed = failed

    def publish(self, event):
        with self.lock:
            if 'filterBatch' in event:
                self.batch = event['filterBatch']
            # Keep only the current method in memory. The CSV holds the full history.
            if 'filterPlan' in event:
                self.events.clear()
                self.sample_key = None
                self.started = monotonic()-event['filterPlan']['restored']
            key = (event.get('voice'),event.get('stage')) if 'sample' in event and 'result' not in event else None
            self.cursor += 1
            if key and key == self.sample_key:
                self.events.pop()
            self.sample_key = key
            self.events.append((self.cursor,event))

    def snapshot(self, after=0, summary=False):
        with self.lock:
            active = not self.finished.is_set()
            data = dict(token=self.test.token, active=active, stopping=bool(getattr(self.test,'stop_reason',None)),
                        error=self.error, elapsed=monotonic()-self.started if active else self.elapsed,
                        filter=self.test.characterizing, cursor=self.cursor, communicationLost=self.transport_failed)
            if not summary:
                data['events'] = [event for n,event in self.events if n>after] if after<self.cursor else []
                data['source'] = self.args.get('displaySource',{})
                data['options'] = self.args.get('filterRun')
                data['resumed'] = bool(self.args.get('resume'))
            return data

    def cancel(self, reason):
        with self.lock:
            if not self.finished.is_set() and not self.test.stop.is_set():
                self.test.stop_reason = reason
                self.test.stop.set()

    def execute(self):
        server, test, args = self.server, self.test, self.args
        device = partial(rest_request,self.host,timeout=1.5)
        directory = server.settings_path.parent/'sid-logs'

        def monitor():
            return server.vic_video.audio.monitor(self.host,partial(rest_request,timeout=2),Capture())

        error = None
        context = _sid_job_context.set(self)
        try:
            if test.characterizing:
                from sid_diagnostics import filter_sessions
                reboot = None
                if args.get('rebootConfirmed') is True:
                    reboot = partial(reboot_machine,self.host,{'confirmed':True,'ejectFloppies':False},
                                     server.mount_modes)
                filter_sessions(test,device,monitor,self.publish,directory,args.get('filterRun',{}),reboot)
        except Exception as exc:
            error = str(exc) or type(exc).__name__
            logging.exception('Background SID diagnostic interrupted')
        finally:
            _sid_job_context.reset(context)
            with self.lock:
                self.error = error
                self.elapsed = monotonic()-self.started
                server.native_test = None
                try:
                    self.leases.close()
                finally:
                    self.finished.set()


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
                                          f'export const browserAudioPicker = {json.dumps(sys.platform == "win32")};\n'
                                          f'export const cartridgeTypes = {json.dumps(types)};\n'
                                          f'export const configFormats = {json.dumps(SOURCE_FORMATS)};\n').encode('ascii')
        super().__init__(('127.0.0.1', port), Handler)
        self.target = (host, ftp_port)
        self.temp_only = temp_only
        self.operations = OperationGate()
        self.storage_lock = Lock()
        from media_tools import SwapCopy
        self.swap_copy = SwapCopy()
        from tape_audio import LocalAudioFiles
        self.audio_files = LocalAudioFiles()
        self.floppy_reads = physical_iec.ReadControl()
        self.immediate = ImmediateInput()
        self.native_test = None
        self.sid_job = None
        self.profile_catalog = ProfileEditorCatalog()
        self.mount_modes = {}
        self.vic_video = VicVideo()
        self.vic_joystick = VicJoystick()
        self.settings_path = config_path()
        self.remote_locations = rf.Locations(self.settings_path.with_name("remote-locations.enc"))
        self.replacement = None
        self.lifecycle_lock = Lock()
        self.stopping = Event()
        self.instance_token = None
        self.downloads = {}
        self.downloads_lock = Lock()


    def server_close(self):
        job = getattr(self,'sid_job',None)
        if job and not job.finished.is_set():
            job.cancel('Manager server shutdown')
            job.thread.join()
        super().server_close()

    @contextmanager
    def storage_access(self, download, *, assignment=False):
        if assignment:
            if not self.storage_lock.acquire(blocking=False):
                raise StorageError('A disk operation is in progress. Wait for it to finish.')
            try:
                yield
            finally:
                self.storage_lock.release()
            return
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
                replacement.operations = self.operations
                replacement.storage_lock = self.storage_lock
                replacement.swap_copy = self.swap_copy
                replacement.floppy_reads = self.floppy_reads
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
        allowed.update(('/icons/mouse-sprite.png', '/display-patterns.bin', '/vic-viewer.html', '/vic-viewer.css', '/fonts/Bescii-Mono.woff2'))
        allowed.update('/js/' + item.name for item in (ROOT / 'js').glob('*.js'))
        allowed.update('/icons/' + item.name for item in (ROOT / 'icons').glob('*.svg'))
        allowed.update('/manual/' + item.name for item in (ROOT / 'manual').glob('*.png') if not item.is_symlink())
        allowed.add('/licenses/GPL-2.0.txt')
        allowed.add('/manual/64U-Manager-1.1.2-Illustrated-User-Manual.pdf')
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
        commands = {'video-confirm', 'volumes', 'list', 'search-tree', 'mkdir', 'rename', 'remove', 'transfer', 'duplicate', 'upload', 'download', 'download-cancel', 'disk-create', 'disk-edit', 'cartridge-convert', 'machine-reset', 'machine-reboot', 'machine-poweroff', 'machine-snapshot', 'menu-save-flash', 'menu-stream', 'drive-eject-all', 'rom-status', 'rom-switch', 'rom-selection', 'system-info', *DISK_COMMANDS, *RUNNERS, *DRIVE_COMMANDS, *REU_COMMANDS, *JOYSTICK_COMMANDS, *VIDEO_COMMANDS, *COMMAND_INTERFACE_COMMANDS, *PRINTER_COMMANDS, 'local-settings'}
        command = url.path.removeprefix('/api/')
        if command.startswith('remote-') and url.path.startswith('/api/'):
            return self.remote_files(command[7:])
        remote = {'vic-video', 'vic-audio', 'vic-keyboard', 'vic-joystick'}
        if command in remote:
            try:
                passive = command == 'vic-video' and not parse_qs(url.query).get('keyboard')
                with self.server.operations.claim('vic-observe' if passive else command):
                    return self.remote_request(url)
            except StorageError as error:
                self.json_response({'error': str(error)}, 409)
            return
        return Handler.dispatch(self, url, commands)

    def remote_files(self, op):
        store = self.server.remote_locations
        started = False
        try:
            length = self.length(None if op == 'upload' else 1024 * 1024)
            if op == 'upload':
                args = json.loads(unquote(self.headers['X-Remote-File']))
            else:
                args = json.loads(self.rfile.read(length))
            if op in ('profiles', 'unlock', 'lock', 'save', 'remove-profile', 'test', 'sign-in'):
                result = store.profile(op, args)
                if op == 'test':
                    with rf.session(result, rf.Progress()) as storage:
                        storage.listing(storage.root)
                    result = True
            elif op in ('status', 'cancel'):
                result = store.status(args['token'], op == 'cancel')
            elif op in ('list', 'download', 'upload', 'mkdir', 'rename', 'remove', 'transfer', 'search-tree'):
                with store.job(args['token']) as job, TemporaryFile() as data, ExitStack() as stack:
                    source = args['location']
                    locations = [source]
                    if op == 'transfer':
                        locations.append(args['destination'])
                    if not any(map(rf.remote, locations)):
                        raise StorageError('Choose a remote location.')
                    opened = {}
                    for loc in locations:
                        volume = loc['volume']
                        if volume in opened:
                            continue
                        if rf.remote(loc):
                            record = store.connection(volume)
                            opened[volume] = stack.enter_context(rf.session(record, job))
                        else:
                            stack.enter_context(self.server.operations.claim('transfer'))
                            stack.enter_context(self.server.storage_access(job))
                            host, port = self.server.target
                            if not host:
                                raise StorageError('Connect to your C64U before copying to or from it.')
                            ftp = stack.enter_context(connect(host, port))
                            local = Storage(rf.Protocol(ftp, job), temp_only=self.server.temp_only,
                                mounted_guard=lambda paths: protect_mounted(host, paths, self.server.mount_modes))
                            if volume == VIRTUAL_DRIVE and not self.server.temp_only:
                                local.partitions = partition_volumes(host, local)
                            opened[volume] = local
                    storage = opened[source['volume']]
                    if op == 'transfer':
                        result = rf.copy_files(storage, opened[args['destination']['volume']], args, job)
                    elif op == 'search-tree':
                        result = list(storage.search_folders(source))
                    else:
                        if op == 'upload':
                            while data.tell() < length:
                                job.check()
                                block = self.rfile.read(min(CHUNK, length - data.tell()))
                                if not block:
                                    raise StorageError('Upload interrupted. Check the destination.')
                                data.write(block)
                            data.seek(0)
                        result = self.perform(storage, op, args, data, job.report, length)
                    if op == 'download':
                        name, mime = result
                        self.header(mime, data.tell(), name=name)
                        started = True
                        data.seek(0)
                        while block := data.read(CHUNK):
                            job.check()
                            self.wfile.write(block)
                        return
            else:
                raise StorageError('Unknown remote file action.')
            self.json_response({'value':result})
        except Exception as error:
            if not started:
                self.json_response({'error':rf.explanation(error)}, 400)

    def remote_request(self, url):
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

    def dispatch(self, url, commands):
        command = url.path.removeprefix('/api/')
        native_tests = {'joystick-test': JoystickTest, 'display-test': DisplayTest, 'sid-test': SidTest, 'audio-test': AudioTest, 'mouse-test': MouseTest, 'paddle-test': PaddleTest, 'keyboard-test': KeyboardTest, 'restore-test': RestoreTest}
        native_controls = {'joystick-control': JoystickTest, 'display-control': DisplayTest, 'sid-control': SidTest, 'audio-control': AudioTest, 'mouse-control': MouseTest, 'paddle-control': PaddleTest, 'keyboard-control': KeyboardTest, 'restore-control': RestoreTest}
        commands.update(('audio-picker','render-wav','recover-tap','image-utilities','network-restore','media-tools','settings-index','settings-open-menu','settings-navigate','physical-drives', 'physical-floppy'))
        commands.update(native_tests)
        commands.update(native_controls)
        commands.update(('recommendations-review', 'recommendations-apply', 'backup-list', 'backup-create', 'backup-compare', 'backup-restore',
                         'backup-export', 'backup-import'))
        commands.update(('device-ident','sid-recover','sid-job','sid-job-stop','sid-job-start','sid-checkpoint', 'guided-setup', 'hardware-test-active', 'sid-sources', 'joystick-sample', 'title-config-open', 'title-config-save', 'load-config',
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
        streaming = command == 'media-tools' or command in native_tests or command in ('transfer', 'remove', 'duplicate', 'search-tree')

        def emit(payload):
            self.wfile.write(json.dumps(payload).encode() + b'\n')
            self.wfile.flush()

        def progress(done, total, unit):
            emit({'progress': [done, total, unit]})

        # Keep cancellation, test controls, polling and read-only calls independent.
        exclusive = (command in ('sid-recover','sid-job-start') or command in native_tests or command in RUNNERS or command.endswith('-change')
                     or command in DISK_COMMANDS - {'disk-directory', 'disk-drives'}
                     or command in {'machine-reset', 'machine-reboot', 'machine-poweroff', 'machine-snapshot', 'menu-save-flash', 'menu-stream', 'drive-eject-all', 'drive-mount',
                                    'rom-switch', 'rom-selection', 'printer-output', 'printer-test',
                                    'load-config', 'network-restore', 'configurations-save', 'profile-restore', 'backup-restore', 'recommendations-apply',
                                    'virtual-drive-map', 'virtual-drive-save-partitions'})
        leases = ExitStack()

        def reserve(operation=None):
            inputs = (self.server.vic_video.keyboard, self.server.vic_joystick)
            leases.enter_context(self.server.operations.claim('sid-test' if command=='sid-job-start' else (operation or command), inputs))
            self.server.operations.picture.guard()

        try:
            if command == 'audio-picker':
                args=json.loads(self.rfile.read(self.length(4096)))
                if not isinstance(args,dict):
                    raise ValueError('Choose an audio file.')
                self.json_response({'value':self.server.audio_files.pick(args)})
                return
            if command == 'render-wav':
                import tape_audio
                tape_audio.serve_wav(self,url)
                return
            if command == 'recover-tap':
                import tape_audio
                tape_audio.serve(self,url)
                return
            if command == 'image-utilities':
                import image_utilities
                args = json.loads(self.rfile.read(self.length(14*1024*1024)))
                if not isinstance(args,dict):
                    raise StorageError('Choose an image operation.')
                self.json_response({'value':image_utilities.process(args)})
                return
            if command == 'video-confirm':
                decision = self.server.operations.picture.decide(json.loads(self.rfile.read(self.length(256))))
                self.json_response({'value': decision})
                return
            job = getattr(self.server, 'sid_job', None)
            if command in ('sid-job','sid-job-stop'):
                query = json.loads(self.rfile.read(self.length(256)))
                if not isinstance(query,dict) or type(query.get('after',0)) is not int:
                    raise StorageError('Invalid SID job request.')
                if command=='sid-job-stop':
                    if not job or query.get('token')!=job.test.token:
                        raise StorageError('That test is no longer running.')
                    job.cancel('Stop Test')
                    self.json_response({'value':True})
                else:
                    value = {}
                    if job and job.host==self.server.target[0]:
                        same = job.test.token==query.get('token')
                        value = job.snapshot(query.get('after',0) if same else 0,query.get('summary') is True)
                    self.json_response({'value':value})
                return
            if job and not job.finished.is_set() and command not in (
                    'local-settings','hardware-test-active','sid-checkpoint','download-cancel'):
                self.json_response({'error':'SID diagnostics are running. Stop Test in Hardware Tests before using the device.'})
                return
            if command == 'device-ident':
                import ident
                if json.loads(self.rfile.read(self.length(128))) != {}:
                    raise StorageError('Device discovery takes no parameters.')
                if self.server.native_test is not None:
                    raise StorageError('Wait for the active test to finish before searching.')
                reserve()
                self.json_response({'value':ident.discover()})
                return
            if command in ('media-tools', 'settings-index', 'settings-open-menu', 'settings-navigate'):
                import base64
                import media_tools
                from configurations import settings_index
                from cartridge import extract_rom
                args = json.loads(self.rfile.read(self.length(2*1024*1024)))
                if not isinstance(args,dict):
                    raise StorageError('Invalid arguments.')
                data = base64.b64decode(args.get('file',''), validate=True)
                action = args.get('action')
                if command == 'media-tools' and action == 'extract':
                    try:
                        result = extract_rom(data)
                    except ValueError as error:
                        raise StorageError(str(error)) from error
                else:
                    reserve()
                    with self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Connect to the C64U first.')
                        request = partial(rest_request,host,timeout=3)
                        if command == 'settings-open-menu':
                            from settings_explorer import open_main_menu
                            try:
                                result = open_main_menu(request)
                            except StorageError as error:
                                logging.warning('Main menu check stopped: %s',str(error).split('rejected the request')[0][:160])
                                raise
                            self.json_response({'value':result})
                            return
                        if command == 'settings-navigate':
                            from menu_navigation import navigate_video
                            try:
                                result = navigate_video(request,self.server.vic_video,host,partial(rest_request,timeout=3),args)
                            except StorageError as error:
                                logging.warning('C64U menu navigation stopped: %s',str(error).split('rejected the request')[0][:150])
                                raise
                            self.json_response({'value':result})
                            return
                        if command == 'settings-index':
                            rows = settings_index(request, explorer=True, matched=None)
                            self.json_response({'value':rows})
                            return
                        with self.server.floppy_reads.register(args.get('readId')) as cancelled:
                            if cancelled is None:
                                raise StorageError('Missing cancellation identifier.')
                            self.header('application/x-ndjson')
                            output_started = True
                            if action in ('capture','detect'):
                                result = media_tools.capture(request,args,progress,cancelled)
                            elif action in ('copy-read','copy-write','copy-discard'):
                                result = self.server.swap_copy.run(self.server.target,request,args,
                                                                   reservations.read(),progress,cancelled)
                            else:
                                result = media_tools.disk_job(request,args,reservations.read(),
                                                              data,progress,cancelled)
                payload = {'value': result if action == 'detect' or isinstance(result,dict) else base64.b64encode(result).decode('ascii')}
                if output_started:
                    emit(payload)
                else:
                    self.json_response(payload)
                return
            if command == 'physical-floppy':
                args = json.loads(self.rfile.read(self.length(4096)))
                if not isinstance(args, dict):
                    raise StorageError('Invalid floppy request.')
                if args.get('action') == 'status':
                    self.json_response({'value': dict(physical_iec.recovery_status(),swapCopy=self.server.swap_copy.status())})
                    return
                if args.get('action') == 'resume':
                    if set(args)!={'action'}:
                        raise StorageError('Unexpected recovery parameters.')
                    reserve()
                    with self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Connect to the C64U first.')
                        state=physical_iec.resume_access(partial(rest_request,host,timeout=2))
                    self.json_response({'value':state})
                    return
                token = args.get('readId')
                if args.get('action') == 'cancel':
                    self.json_response({'value': self.server.floppy_reads.cancel(token)})
                    return
                if args.get('action') == 'format':
                    token = None
                reserve()
                with self.server.storage_lock:
                    host = self.server.target[0]
                    if not host:
                        raise StorageError('Connect to the C64U first.')
                    assignment = reservations.read().get(str(args.get('number')))
                    with self.server.floppy_reads.register(token) as cancelled:
                        result = physical_iec.operate(partial(rest_request, host), args, assignment,
                                                      cancelled=cancelled)
                self.json_response({'value':result, 'connected':True, 'deviceAddress':host})
                return
            if command == 'physical-drives':
                args = json.loads(self.rfile.read(self.length(65536)))
                if not isinstance(args, dict):
                    raise StorageError('Invalid physical drive request.')

                def occupied():
                    host = self.server.target[0]
                    if not host:
                        raise StorageError('Connect to the C64U to verify free drive numbers.')
                    payload = rest_request(host, 'GET', '/v1/drives', 'physical IEC check')
                    drives = disk_drives(host, payload)
                    numbers = {d['number'] for d in drives}
                    software = software_drive(payload)
                    if software:
                        numbers.add(software['number'])
                    for group in payload['drives']:
                        for item in group.values():
                            if item.get('enabled'):
                                numbers.add(item['bus_id'])
                    return numbers

                if args:
                    reserve()
                with self.server.storage_access(None, assignment=bool(args)):
                    if args and 'legacy' not in args and args.get('source') != args.get('destination'):
                        if args.get('confirmed') is not True or physical_iec.recovery_status().get('locked') is not False:
                            raise StorageError('Confirm the move after drive access is restored.')
                    result = reservations.update(args, occupied)
                self.json_response({'value': result})
                return
            if exclusive:
                defer_video_check = command == 'configurations-save' and 'vic-observe' in self.server.operations.remote
                if not defer_video_check:
                    reserve()
                if command not in native_tests and command not in ('sid-recover','sid-job-start','backup-restore', 'recommendations-apply'):
                    leases.enter_context(backups.protect_changes(backups.Archive(self.server.settings_path),
                                                                  self.server.version, rest_request))
            if command == 'menu-save-flash' and self.server.settings_path.with_name('pending-network.json').exists():
                raise StorageError('Restore the interrupted network change before saving to flash.')
            if command == 'sid-recover':
                import sid_recovery
                args = json.loads(self.rfile.read(self.length(256)))
                if not isinstance(args,dict) or args.get('confirmed') is not True or type(args.get('reset')) is not bool:
                    raise StorageError('Confirm SID recovery first.')
                host = self.server.target[0]
                if not host or self.server.native_test is not None:
                    raise StorageError('Connect to the C64U and stop any active tests.')
                with self.server.storage_access(None, assignment=True):
                    result = sid_recovery.recover(self.server.settings_path.parent/'sid-logs',host,
                        partial(rest_request,host,timeout=2),args['reset'])
                logging.info('SID recovery: %s',result)
                self.json_response({'value':result})
                return
            if command == 'sid-checkpoint':
                from sid_diagnostics import filter_checkpoint
                if json.loads(self.rfile.read(self.length(256))) != {}:
                    raise StorageError('This check needs no options.')
                if self.server.native_test is not None:
                    value = {'active': True}
                else:
                    state = filter_checkpoint(self.server.settings_path.parent / 'sid-logs', self.server.target[0])
                    value = {k:state[k] for k in ('id','config','done','reason','blocked','file','index','completed')
                             if state and k in state}
                    import sid_recovery
                    if self.server.target[0] and sid_recovery.pending(self.server.settings_path.parent/'sid-logs',self.server.target[0]):
                        value.update(blocked=True,exactAvailable=True)
                self.json_response({'value':value})
                return
            if command=='sid-job-start' or command in native_tests or command in native_controls:
                # Compact SID checkpoints can include five full 11-bit sweeps.
                limit = 2 * 1024 * 1024 if command in ('sid-test','sid-job-start') else 256
                args = json.loads(self.rfile.read(self.length(limit)))
                token = args.get('token') if isinstance(args, dict) else None
                if not isinstance(token, str) or not re.fullmatch(r'[a-f0-9-]{36}', token):
                    raise StorageError('Invalid hardware test session.')
                if command in native_controls:
                    # Never queue cancellation behind the sampler's exclusive lock.
                    test = self.server.native_test
                    accepted = args.get('stop') is True  # Cancellation is idempotent.
                    if isinstance(test, native_controls[command]) and test.token == token:
                        if args.get('stop') is True:
                            if command == 'sid-control':
                                test.stop_reason = str(args.get('reason') or 'Stop Test')[:140]
                            test.stop.set()
                        else:
                            accepted = test.renew()
                            if accepted and command == 'display-control' and 'pattern' in args:
                                test.pattern = pattern_number(args['pattern'])
                    if not accepted:
                        logging.warning('%s renewal rejected: session inactive, expired or mismatched', command)
                    self.json_response({'value': accepted})
                    return
                if args.get('confirmed') is not True:
                    raise StorageError('Confirm temporary use of BASIC RAM first.')
                if command in ('sid-test','sid-job-start'):
                    test = SidTest(token,args)
                    import sid_recovery
                    directory, target = self.server.settings_path.parent/'sid-logs', self.server.target[0]
                    if not target:
                        raise StorageError('Connect to the C64U before testing.')
                    if (sid_recovery.pending(directory,target) or
                        (sid_recovery.sid.filter_checkpoint(directory,target) or {}).get('blocked')):
                        raise StorageError('Use Recover SID Diagnostics before another test.')
                    test.recovery_target = directory, target
                    managed = test.characterizing
                    if args.get('continuous') or (not managed and (command=='sid-job-start' or 'filterRun' in args)):
                        raise StorageError('Choose an individual test or a single diagnostic cycle.')
                    if managed:
                        sid_recovery.sid.validate_filter_run(args.get('filterRun', {}))
                        if command=='sid-job-start':
                            source=args.get('displaySource')
                            if source is None:
                                args['displaySource']=dict(id=test.selection,name=test.selection,status='Ready',
                                   address=test.selection_address,model=test.expected_model,physical=not test.virtual)
                            elif (not isinstance(source,dict) or source.get('id')!=test.selection
                                  or source.get('address')!=test.selection_address or source.get('status')!='Ready'):
                                raise StorageError('Detect SIDs again before starting.')
                        if not self.server.storage_lock.acquire(blocking=False):
                            raise StorageError('Wait for the current operation to finish.')
                        leases.callback(self.server.storage_lock.release)
                        host = self.server.target[0]
                        if not host or self.server.stopping.is_set():
                            raise StorageError('Check the Manager connection before starting.')
                        job = SidJob(self.server,test,args,host)
                        job.leases = leases.pop_all()
                        self.server.native_test = test
                        self.server.sid_job = job
                        try:
                            job.thread.start()
                        except Exception:
                            self.server.sid_job = self.server.native_test = None
                            job.leases.close()
                            raise
                        if command=='sid-job-start':
                            self.json_response({'value':{'token':token}})
                        else:
                            # Older clients receive the same event format, but
                            # their socket never owns the worker or its locks.
                            self.header('application/x-ndjson')
                            output_started = True
                            cursor = 0
                            while True:
                                snapshot = job.snapshot(cursor)
                                for event in snapshot['events']:
                                    progress(event,0,command)
                                cursor = snapshot['cursor']
                                if not snapshot['active']:
                                    emit({'error':snapshot['error']} if snapshot['error'] else {'value':True})
                                    break
                                job.finished.wait(.2)
                        return
                if command == 'restore-test' and args.get('experimentalNmi') is not True:
                    raise StorageError('Confirm the experimental NMI observer first.')
                if not self.server.storage_lock.acquire(blocking=False):
                    self.json_response({'error': 'Another operation is active. Try again when it finishes.'})
                    return
                try:
                    host = self.server.target[0]
                    if not host:
                        raise StorageError('Enter the C64U address in Connection Settings.')
                    if command != 'sid-test':
                        test = native_tests[command](token, args) if command in ('audio-test','mouse-test','display-test') else native_tests[command](token)
                    self.server.native_test = test
                    self.header('application/x-ndjson')
                    output_started = True
                    connected = True
                    device = partial(rest_request, host, timeout=1.5)
                    verified = True
                    if command == 'display-test':
                        try:
                            _, fields = configuration(device, CARTRIDGE, 'Command Interface')
                            test.read_palette = fields.get('Command Interface', {}).get('current') == 'Enabled'
                        except (StorageError, OSError, KeyError):
                            test.read_palette = False
                    if command == 'sid-test':
                        def monitor():
                            return self.server.vic_video.audio.monitor(host, partial(rest_request, timeout=2), Capture())
                        reboot = None
                        if args.get('rebootConfirmed') is True:
                            reboot = partial(reboot_machine, host, {'confirmed': True, 'ejectFloppies': False},
                                             self.server.mount_modes)
                        def publish(sample):
                            progress(sample, 0, command)
                        test.run_session(device, monitor, publish, reboot)
                        publish(dict(recoveryVerified=getattr(test,'recovered',False)))
                    elif command == 'audio-test':
                        with self.server.vic_video.audio.monitor(host, partial(rest_request, timeout=2)) as meter:
                            test.run_meter(device, meter, lambda sample: progress(sample, 0, command))
                    elif command == 'keyboard-test':
                        with self.server.vic_video.observe_lock(host, partial(rest_request, timeout=1.5)) as video:
                            def publish_keyboard(sample):
                                state = video.read_for_matrix(bool(sample[1] & 0x80))
                                diagnostic = video.diagnostic(state)
                                emit({'progress': [sample, state or 'unknown', command, diagnostic]})

                            test.run(device, publish_keyboard)
                    else:
                        result = test.run(device, lambda sample: progress(sample, 0, command))
                        if command == 'restore-test':
                            verified = result
                    emit({'value': verified,
                          'connected': True, 'deviceAddress': host})
                finally:
                    self.server.native_test = None
                    self.server.storage_lock.release()
                return
            if command == 'sid-sources':
                if json.loads(self.rfile.read(self.length(256))) != {}:
                    raise StorageError('SID discovery takes no parameters.')
                if not self.server.storage_lock.acquire(blocking=False):
                    raise StorageError('Wait for the previous operation to finish.')
                try:
                    host = self.server.target[0]
                    if not host:
                        raise StorageError('Enter the C64U address in Connection Settings.')
                    found = sid_sources(partial(rest_request, host, timeout=2))
                    self.json_response({'value': found, 'connected': True, 'deviceAddress': host})
                finally:
                    self.server.storage_lock.release()
                return
            if command == 'joystick-sample':
                if json.loads(self.rfile.read(self.length(64))) != {}:
                    raise StorageError('Joystick sampling takes no parameters.')
                # Drop a poll instead of queuing behind another machine operation.
                if not self.server.storage_lock.acquire(blocking=False):
                    self.json_response({'value': None})
                    return
                try:
                    host = self.server.target[0]
                    if not host:
                        raise StorageError('Enter the C64U address in Connection Settings.')
                    connected = True
                    sample = joystick_sample(host)
                finally:
                    self.server.storage_lock.release()
                self.json_response({'value': sample, 'connected': True, 'deviceAddress': host})
                return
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
                if command == 'drive-change' and arguments.get('action') in ('number','reset'):
                    # No FTP session, disk access or physical bus commands are needed.
                    with leases, self.server.storage_access(None, assignment=True):
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Connect to the C64U first.')
                        token = _assignment_deadline.set(monotonic() + 25)
                        try:
                            result = drive_management(host, command, arguments, self.server.mount_modes,
                                                      self.server.settings_path.with_name('floppy-drive-types.json'))
                        finally:
                            _assignment_deadline.reset(token)
                    self.json_response({'value':result, 'connected':True, 'deviceAddress':host})
                    return
                if command in ('guided-setup','recommendations-review','recommendations-apply'):
                    if not self.server.storage_lock.acquire(blocking=False):
                        raise OperationBusy('Another operation is active. Refresh when it finishes.')
                    leases.callback(self.server.storage_lock.release)
                    target = self.server.target

                    def volumes():
                        with connect(*target) as ftp:
                            return list(Storage(ftp, temp_only=self.server.temp_only).volumes)

                    read = partial(rest_request, target[0])
                    if command == 'guided-setup':
                        if set(arguments) != {'step'}:
                            raise StorageError('Choose one Guided Setup section.')
                        value = assess(arguments['step'], target[0], read, volumes)
                    else:
                        if not target[0]:
                            raise OperationBusy('Set the machine address in 64U Manager Settings before reviewing recommendations.')
                        try:
                            value = recommendations.command(command,arguments,read,
                                backups.Archive(self.server.settings_path),self.server.version,volumes,
                                reserved=reservations.read(),locked=physical_iec.recovery_status()['locked'])
                        except (StorageError,OSError) as error:
                            result = {'error': str(error) if isinstance(error,StorageError)
                                      else 'Could not verify local snapshot storage. Check permissions and free space.'}
                            if hasattr(error,'recovery'):
                                result['recovery'] = error.recovery
                            self.json_response(result,400)
                            return
                    self.json_response({'value':value})
                    return
                if command.startswith('backup-'):
                    local = command in ('backup-list', 'backup-import', 'backup-export') or (
                        command == 'backup-compare' and arguments.get('other'))
                    if not local:
                        if not self.server.storage_lock.acquire(blocking=False):
                            raise OperationBusy('Another operation is active. Wait for cleanup before continuing.')
                        leases.callback(self.server.storage_lock.release)
                    host = self.server.target[0]
                    if not local and not host:
                        raise StorageError('Connect to the intended machine before continuing.')
                    try:
                        result = backups.command(command, arguments, backups.Archive(self.server.settings_path),
                                                 partial(rest_request, host), self.server.version)
                    except (StorageError, OSError) as error:
                        failure = {'error': str(error) if isinstance(error, StorageError)
                                   else 'Backup storage unavailable. Check local permissions and disk space.'}
                        if hasattr(error, 'recovery'):
                            failure['recovery'] = error.recovery
                        self.json_response(failure, 400)
                        return
                    self.json_response({'value': result})
                    return
                if command == 'hardware-test-active':
                    self.json_response({'value': self.server.native_test is not None})
                    return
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
                if command == 'basic-workshop-machine' and arguments.get('action') == 'cancel-immediate':
                    # Cancellation must not wait behind the active command's storage lock.
                    self.json_response({'value': self.server.immediate.handle(None, arguments)})
                    return
                if (command == 'local-settings' and 'address' in arguments) or command == 'basic-workshop-machine':
                    reserve()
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
                if command == 'configurations-save' and defer_video_check:
                    reserve('video-output-preview' if arguments.get('group') == 'video-output' else command)
                if command == 'network-restore' or (command in ('configurations-read', 'configurations-save')
                                                     and arguments.get('group') == 'network'):
                    journal = self.server.settings_path.with_name('pending-network.json')
                    # Release the operation claim after network work and cleanup,
                    # before either a result or an error can reach the client.
                    with leases, self.server.storage_lock:
                        host = self.server.target[0]
                        if not host:
                            raise StorageError('Connect to the original C64U first.')
                        transport = partial(rest_request, host)
                        if command == 'network-restore':
                            if arguments != {'confirmed': True}:
                                raise StorageError('Confirm network restoration first.')
                            result = network_recovery.restore(transport, journal)
                        elif command == 'configurations-save':
                            result = network_recovery.apply(transport, journal, arguments)
                        else:
                            observe = self.server.profile_catalog.observe(self.server.target, transport)
                            result = manage_configurations(observe, arguments)
                            result['networkRecoveryPending'] = journal.exists()
                    self.json_response({'value':result, 'connected':True, 'deviceAddress':host})
                    return
                if command in ('configurations-read', 'configurations-save'):
                    if arguments.get('group') in ('sid', 'sid-sockets') and self.server.native_test is not None:
                        self.json_response({'error':'Wait for the hardware test to finish.'})
                        return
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
                            if command == 'configurations-save' and arguments.get('group') == 'video-output':
                                original = {k:v for k,v in arguments['expected'].items() if edits[k] != v}
                                if original:
                                    def restore_output():
                                        live = manage_configurations(device_request, {'group':'video-output'})
                                        expected = {k:live['fields'][k]['current'] for k in original}
                                        if expected == original:
                                            return live
                                        if any(v not in (original[k], edits[k]) for k,v in expected.items()):
                                            raise StorageError('Video settings changed during the picture check.')
                                        return manage_configurations(device_request, dict(group='video-output',
                                            values=original, expected=expected, sessionOnly=True), save=True)
                                    result['videoConfirmation'] = self.server.operations.picture.begin(restore_output)
                    self.json_response({'value': result, 'connected': True, 'deviceAddress': host})
                    return
                if command in REU_COMMANDS | JOYSTICK_COMMANDS | VIDEO_COMMANDS | COMMAND_INTERFACE_COMMANDS | PRINTER_COMMANDS or command in ('basic-workshop-machine', 'machine-reset', 'machine-reboot', 'machine-poweroff', 'machine-snapshot', 'menu-save-flash', 'menu-stream', 'drive-eject-all', 'rom-status', 'rom-switch', 'rom-selection'):
                    # Finish the hardware operation before publishing its reply. A subsequent
                    # command (e.g. Stop Stream) can arrive as soon as the client reads it.
                    with leases, self.server.storage_lock:
                        if not self.server.target[0]:
                            raise StorageError('Enter the C64U address in Connection Settings.')
                        connected = True
                        host = self.server.target[0]
                        if command == 'basic-workshop-machine':
                            operation = self.server.immediate.handle if arguments.get('action') == 'immediate' else basic_machine_command
                            result = operation(partial(rest_request, host), arguments)
                        elif command == 'menu-save-flash':
                            result = save_menu_settings(host, arguments)
                        elif command == 'menu-stream':
                            result = menu_stream(host, self.server.vic_video, arguments)
                        elif command == 'machine-snapshot':
                            result = memory_snapshot(host)
                        elif command == 'machine-poweroff':
                            if arguments.get('confirmed') is not True:
                                raise StorageError('Confirm before powering off the C64U.')
                            rest_request(host, 'PUT', '/v1/machine:poweroff', 'C64U power off')
                            result = None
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
                                def read_reference(name):
                                    with connect(*self.server.target) as ftp:
                                        return reset_reference(Storage(ftp), name)
                                result = {**rom_status(device_request, selections, read_reference), 'selections': public_selections(selections)}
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
                                result = change_printer_setting(device_request, arguments.get('field'), arguments.get('value'), arguments.get('expected'))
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
                            if command == 'video-change' and arguments['expected'] != arguments['value']:
                                def restore_mode():
                                    live = video_management(host, 'video-status', {})
                                    if live and live['current'] == arguments['expected']:
                                        return live
                                    return video_management(host, 'video-change',
                                        dict(expected=arguments['value'], value=arguments['expected']))
                                result['videoConfirmation'] = self.server.operations.picture.begin(restore_mode)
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
                                          mounted_guard=lambda paths: protect_mounted(host, paths, self.server.mount_modes))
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
                                                 partial(protect_cfg_drives, host),
                                                 modem_probe=partial(modem_listener_open, host))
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
        except OperationBusy as conflict:
            self.json_response({'error': str(conflict), 'busy': True}, 409)
        except ConfigReviewRequired as review:
            self.json_response({'value': {'cfgReview': review.review}})
        except (DownloadCancelled, KeyError, TypeError, ValueError, FTPError, StorageError, OSError, EOFError) as error:
            if command in native_tests or command == 'joystick-sample':
                cause = error.__cause__ or error
                logging.warning('%s interrupted: %s (%s: %s)', command, error, type(cause).__name__, cause)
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
            if command in ('audio-picker','render-wav','recover-tap','image-utilities') and isinstance(error,ValueError):
                message = str(error)
            elif isinstance(error, (KeyError, TypeError, ValueError)):
                message = 'Invalid request.'
            else:
                message = str(error) or 'The FTP connection closed unexpectedly.'
            payload = {'error': message, 'connected': connected}
            if hasattr(error, 'recovery'):
                payload['recovery'] = error.recovery
            if command == 'joystick-sample':
                payload['retryable'] = isinstance(error.__cause__ or error, (OSError, HTTPException, TransientReadError))
            if output_started:
                if streaming:
                    emit(payload)
            else:
                self.json_response(payload, 400 if connected else 502)

        finally:
            leases.close()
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
