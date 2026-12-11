# SPDX-License-Identifier: CC0-1.0
from contextlib import nullcontext
from copy import deepcopy
from ftplib import error_perm
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import unquote
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Development'))
from live_fs import Entry, StorageError
from profiles import (CPU, FIELDS, KERNAL_CATEGORY, REU, ROM_FIELDS, TURBO, PROFILE_DIRECTORY, PROFILE_FILENAME, ProfileEditorCatalog, ProfileStore,
                      capture_profile, edit_profile_values, profile_edit_options, restore_profile)
from rom_switch import BASIC_HASH, STANDARD_HASH, DRIVE_CATEGORIES
from title_config import BASIC_ROM, CHAR_ROM, KERNAL_FIELD, MAP_ULTIMATE_AUDIO
from server import Handler, LocalServer


class TestDevice:
    def __init__(self):
        self.values = {category: dict.fromkeys(keys, 'Low') for category, keys in FIELDS.items()}
        self.values[CPU].update({TURBO: 'Off', 'CPU Speed': ' 1', 'Mouse Sensitivity': 8,
                                 'Mouse Wheel Sensitivity': 8, 'System Mode': 'NTSC'})
        self.values[KERNAL_CATEGORY].update({REU: 'Disabled', 'REU Size': '2 MB',
                                             KERNAL_FIELD: '', BASIC_ROM: '', CHAR_ROM: '', MAP_ULTIMATE_AUDIO: 'Disabled'})
        self.values['LED Strip Settings']['Strip Intensity'] = 3
        self.values['Keyboard Lighting']['Strip Intensity'] = 3
        self.values[KERNAL_CATEGORY]['DMA Load Mimics ID:'] = 8
        self.values['Printer Settings'].update({'Bus ID': 4, 'Page height (default is 60)': 60,
                                               'Page top margin (default is 5)': 5})
        self.profile_dirs = {'/SD'}
        self.profile_data = None
        self.files = {'Custom-KERNAL.rom': bytes(8192), 'Custom-Character.rom': bytes(4096)}
        for i, (drive, category) in enumerate(DRIVE_CATEGORIES.items()):
            self.values[category].update({'Disk swap delay': 1, 'Track Twist': 1, 'Drive': 'Enabled',
                                          'Drive Type': '1541', 'Drive Bus ID': 8 + i})
            for model in ('1541', '1571', '1581'):
                name = f'{drive}-{model}.rom'
                self.files[name] = drive.encode() * (16384 if model == '1541' else 32768)
                self.values[category]['ROM for ' + model + ' mode'] = name
        self.drives = {
            drive: {'enabled': True, 'type': '1541', 'rom': self.values[category]['ROM for 1541 mode'],
                    'image_file': '', 'image_path': '', 'bus_id': 8 + i}
            for i, (drive, category) in enumerate(DRIVE_CATEGORIES.items())
        }
        self.active = {KERNAL_FIELD: '', BASIC_ROM: ''}
        self.writes = []
        self.reboots = 0
        self.ejections = []
        self.fail = None
        self.fail_rollback = False
        self.fail_activation = False
        self.auto = 'Ask'

    def listing(self, path):
        if path == '/Flash/roms':
            return [Entry(name, False, len(data), None) for name, data in self.files.items()]
        if path not in self.profile_dirs:
            raise error_perm('550 Directory not found.')
        entries = [Entry(folder.rsplit('/', 1)[1], True, None)
                   for folder in self.profile_dirs if folder.rsplit('/', 1)[0] == path]
        if path == PROFILE_DIRECTORY and self.profile_data is not None:
            entries.append(Entry(PROFILE_FILENAME, False, len(self.profile_data)))
        return entries

    def mkdir(self, location, name):
        self.profile_dirs.add('/' + '/'.join([location['volume'], *location['path'], name]))

    def upload(self, location, name, source, length, approved=None, *, before_replace=None):
        assert '/' + '/'.join([location['volume'], *location['path']]) == PROFILE_DIRECTORY
        assert name == PROFILE_FILENAME
        if before_replace:
            before_replace(PROFILE_DIRECTORY + '/' + name)
        self.profile_data = source.read()
        assert len(self.profile_data) == length

    def digest(self, path, size):
        data = self.files[path.rsplit('/', 1)[-1]]
        if len(data) != size:
            raise StorageError('ROM size mismatch.')
        return sha256(data).digest()

    def retrieve(self, path, size, stream):
        data = self.profile_data if path.startswith(PROFILE_DIRECTORY + '/') else self.files[path.rsplit('/', 1)[-1]]
        assert len(data) == size
        stream.write(data)

    def read_hash(self, request, key):
        name = self.active[key]
        return sha256(self.files[name]).hexdigest() if name else {
            KERNAL_FIELD: STANDARD_HASH, BASIC_ROM: BASIC_HASH}[key]

    def menu_details(self, category):
        result = {}
        for key, current in self.values[category].items():
            if key in ROM_FIELDS.get(category, ()):
                names = [''] + list(self.files)
                result[key] = {'current': current, 'presets': names}
                continue
            if type(current) is int:
                result[key] = {'current': current, 'min': 1, 'max': max(16, current)}
                continue
            values = [current, 'High', 'Low']
            values += {REU: ['Disabled', 'Enabled', 'GeoRAM Mode'],
                       'REU Size': ['2 MB', '4 MB'], 'System Mode': ['NTSC', 'PAL'],
                       TURBO: ['Off', 'Manual'], 'LedStrip Mode': ['Fixed Color'], 'CPU Speed': [' 1', ' 2']}.get(key, [])
            if key in ('UltiSID 1 Address', 'UltiSID 2 Address'):
                values = ['$D400', '$D440']
            result[key] = {'current': current, 'values': values}
        return result

    def request(self, method, path, label, *, json_body=None, allow_missing=False, raw=False):
        if method == 'POST' and path == '/v1/configs':
            self.writes.append(deepcopy(json_body))
            for category, items in json_body.items():
                if category == self.fail:
                    self.fail = None
                    if self.fail_rollback:
                        self.fail = 'Audio Mixer'
                    raise StorageError('Injected write failure.')
                self.values[category].update(items)
                for drive, source in DRIVE_CATEGORIES.items():
                    if category == source:
                        state = self.values[category]
                        self.drives[drive].update(enabled=state['Drive'] == 'Enabled', type=state['Drive Type'],
                                                  bus_id=state['Drive Bus ID'],
                                                  rom=state[f"ROM for {state['Drive Type']} mode"])
            return {}
        if method == 'PUT' and path == '/v1/machine:reboot':
            self.reboots += 1
            self.active = {key: self.values[KERNAL_CATEGORY][key] for key in self.active}
            if self.fail_activation:
                self.fail_activation = False
                raise StorageError('Injected failure after reboot reached the device.')
            return {}
        if method != 'GET':
            raise AssertionError((method, path))
        if path == '/v1/info':
            return {'product': 'C64 Ultimate', 'firmware_version': '1.2.1'}
        if path == '/v1/drives':
            return {'drives': [{drive: status.copy()} for drive, status in self.drives.items()]}
        if path == '/v1/machine:menu_screen':
            return None
        category = unquote(path.removeprefix('/v1/configs/').split('/')[0])
        if category == 'User Interface Settings':
            return {category: {**(self.menu_details(category) if path.endswith('/*') else self.values[category]),
                               'Auto Save Config': self.auto}}
        if category == 'SID Sockets Configuration':
            return {category: {f'SID Detected Socket {i}': 'None' for i in (1, 2)}}
        if category == 'Modem Settings':
            return {category: {'ACIA (6551) Mapping': 'Off'}}
        if path.endswith('/*'):
            return {category: self.menu_details(category)}
        return {category: {**self.values[category], 'REU Preload': 'Disabled'}}

    def eject(self, drive, expected):
        self.ejections.append(drive)
        self.drives[drive].update(image_file='', image_path='')


class ProfilesTests(unittest.TestCase):
    def setUp(self):
        self.device = TestDevice()
        for k in ('UltiSID 1 Address', 'UltiSID 2 Address'):
            self.device.values['SID Addressing'][k] = '$D400'
        for module in ('profiles', 'title_config'):
            patcher = patch(f'{module}.active_rom_hash', self.device.read_hash)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.document = capture_profile(self.device.request, self.device, 'Working setup')

    def restore(self, profile=None, **kwargs):
        return restore_profile(self.device.request, self.device, profile or self.document,
                               device_key='fixture', eject_disk=self.device.eject, **kwargs)

    def test_store_management_and_locks_persist(self):
        store = ProfileStore(self.device)
        created = store.command('create', {'name': self.document['name']}, lambda name: self.document)
        identifier = {'id': created['id']}
        store.command('lock', identifier)
        reopened = ProfileStore(self.device)
        self.assertTrue(reopened.command('get', identifier)['locked'])
        for action in ('edit', 'rename', 'delete'):
            with self.assertRaisesRegex(StorageError, 'Unlock'):
                reopened.command(action, {**identifier, 'profile': self.document, 'name': 'Forbidden'})
        with self.assertRaisesRegex(StorageError, 'already has'):
            reopened.command('import', {'profile': self.document, **identifier})
        self.assertEqual(reopened.command('export', identifier), self.document)
        duplicate = reopened.command('duplicate', {**identifier, 'name': 'Copy'})
        self.assertFalse(duplicate['locked'])
        profile = reopened.command('export', identifier)
        profile['name'] = 'Imported'
        self.assertEqual(reopened.command('import', {'profile': profile})['name'], 'Imported')
        self.assertTrue(self.restore(reopened.command('export', identifier))['applied'])
        self.assertEqual(self.device.writes, [])
        reopened.command('unlock', identifier)
        renamed = reopened.command('rename', {**identifier, 'name': 'Renamed'})
        profile = reopened.command('export', identifier)
        profile['values']['Audio Mixer']['Vol Sampler L'] = 'High'
        edited = reopened.command('edit', {**identifier, 'profile': profile})
        self.assertEqual(edited['name'], renamed['name'])
        self.assertEqual(edited['values']['Audio Mixer']['Vol Sampler L'], 'High')
        reopened.command('delete', identifier)
        self.assertEqual(len(reopened.command('list', {})), 2)

    def test_reject_credentials_unknown_values_missing_roms_and_changed_hashes_before_writes(self):
        invalid = deepcopy(self.document)
        invalid['values']['Network Settings'] = {'Network Password': 'example'}
        with self.assertRaisesRegex(StorageError, 'categories'):
            self.restore(invalid)
        invalid = deepcopy(self.document)
        invalid['values']['Audio Mixer']['Vol Sampler L'] = 'Unsupported'
        with self.assertRaisesRegex(StorageError, 'Unsupported'):
            self.restore(invalid)
        original = self.device.files.pop('a-1541.rom')
        with self.assertRaises(StorageError):
            self.restore()
        self.device.files['a-1541.rom'] = bytes(len(original))
        with self.assertRaisesRegex(StorageError, 'checksum'):
            self.restore()
        self.assertEqual((self.device.writes, self.device.reboots, self.device.ejections), ([], 0, []))

    def test_restore_only_differences_in_dependency_order(self):
        self.document['values'][CPU].update({TURBO: 'Manual', 'CPU Speed': ' 2'})
        self.document['values'][KERNAL_CATEGORY].update({REU: 'Enabled', 'REU Size': '4 MB'})
        result = self.restore()
        self.assertEqual(self.device.writes[:3], [{CPU: {TURBO: 'Manual'}},
                         {KERNAL_CATEGORY: {'REU Size': '4 MB'}}, {KERNAL_CATEGORY: {REU: 'Enabled'}}])
        self.assertEqual(self.device.writes[-1], {CPU: {'CPU Speed': ' 2'}})
        self.assertTrue(result['applied'])
        self.assertEqual(result['roms']['active'][CHAR_ROM], 'configured-only')
        self.assertEqual(self.device.reboots, 0)
        self.assertEqual(self.device.values, self.document['values'])

    def test_rom_and_ejection_require_fresh_confirmation_and_keep_independent_selectors(self):
        self.document['values'][KERNAL_CATEGORY][KERNAL_FIELD] = 'Custom-KERNAL.rom'
        self.document['romHashes'][KERNAL_CATEGORY] = {
            KERNAL_FIELD: sha256(self.device.files['Custom-KERNAL.rom']).hexdigest()}
        before = deepcopy(self.device.values)
        self.device.drives['a'].update(image_file='Sample.d64', image_path='/USB0')
        preview = self.restore(preview=True)
        self.assertEqual(self.restore(), preview)
        self.assertTrue(preview['requiresReboot'])
        self.assertEqual(preview['ejectDrives'], ['a'])
        self.device.drives['a']['image_file'] = 'Other.d64'
        with self.assertRaisesRegex(StorageError, 'mounted disks changed'):
            self.restore(confirmation=preview['confirmation'])
        self.assertEqual(self.device.writes, [])
        self.assertEqual(self.device.ejections, [])
        preview = self.restore(preview=True)
        result = self.restore(confirmation=preview['confirmation'])
        self.assertEqual(self.device.ejections, ['a'])
        self.assertEqual(self.device.reboots, 1)
        self.assertEqual(result['roms']['active'][KERNAL_FIELD], 'sha256-verified')
        for category in DRIVE_CATEGORIES.values():
            self.assertEqual(self.device.values[category], before[category])

    def test_partial_failure_rolls_back_verified_or_reports_failure(self):
        self.document['values']['Audio Mixer']['Vol Sampler L'] = 'High'
        self.document['values']['Speaker Mixer']['Vol Tape Read'] = 'High'
        before = deepcopy(self.device.values)
        self.device.fail = 'Speaker Mixer'
        with self.assertRaisesRegex(StorageError, 'restored and verified'):
            self.restore()
        self.assertEqual(self.device.values, before)
        self.device.fail = 'Speaker Mixer'
        self.device.fail_rollback = True
        with self.assertRaisesRegex(StorageError, 'Could not verify rollback'):
            self.restore()

    def test_auto_save_yes_refuses_writes(self):
        self.device.auto = 'Yes'
        self.document['values']['Audio Mixer']['Vol Sampler L'] = 'High'
        with self.assertRaisesRegex(StorageError, 'Auto Save'):
            self.restore()
        self.assertEqual(self.device.writes, [])

    def test_independent_drive_rom_restore_leaves_other_mounted_drive_alone(self):
        category = DRIVE_CATEGORIES['a']
        field = 'ROM for 1541 mode'
        self.document['values'][category][field] = 'b-1541.rom'
        self.document['romHashes'][category][field] = sha256(self.device.files['b-1541.rom']).hexdigest()
        self.device.drives['b'].update(image_file='Keep.d64', image_path='/USB0')
        result = self.restore()
        self.assertTrue(result['applied'])
        self.assertEqual(self.device.writes, [{category: {field: 'b-1541.rom'}}])
        self.assertEqual(result['roms']['active']['floppy']['a']['name'], 'b-1541.rom')
        self.assertEqual(self.device.drives['b']['image_file'], 'Keep.d64')
        self.assertEqual((self.device.reboots, self.device.ejections), (0, []))

    def test_failed_reboot_restores_original_active_rom(self):
        self.document['values'][KERNAL_CATEGORY][KERNAL_FIELD] = 'Custom-KERNAL.rom'
        self.document['romHashes'][KERNAL_CATEGORY] = {
            KERNAL_FIELD: sha256(self.device.files['Custom-KERNAL.rom']).hexdigest()}
        before = deepcopy(self.device.values)
        token = self.restore(preview=True)['confirmation']
        self.device.fail_activation = True
        with self.assertRaisesRegex(StorageError, 'restored and verified'):
            self.restore(confirmation=token)
        self.assertEqual(self.device.values, before)
        self.assertEqual(self.device.active[KERNAL_FIELD], '')
        self.assertEqual(self.device.reboots, 2)

    def test_staged_edit_checks_revision_native_options_and_locked_state(self):
        options = profile_edit_options(self.device.request, self.device, self.document)
        args = {'revision': options['revision'], 'changes': [
            {'category': KERNAL_CATEGORY, 'key': KERNAL_FIELD, 'value': 'Custom-KERNAL.rom'},
            {'category': CPU, 'key': 'Mouse Sensitivity', 'value': '9'},
        ]}
        original = deepcopy(self.device.values)
        store = ProfileStore(self.device)
        created = store.command('import', {'profile': self.document})
        args['id'] = created['id']
        def edit(profile):
            return edit_profile_values(self.device.request, self.device, profile, args)
        store.command('lock', args)
        with self.assertRaisesRegex(StorageError, 'Unlock'):
            store.command('edit', args, edit=edit)
        store.command('unlock', args)
        updated = store.command('edit', args, edit=edit)
        self.assertEqual(updated['values'][CPU]['Mouse Sensitivity'], 9)
        self.assertEqual(updated['romHashes'][KERNAL_CATEGORY][KERNAL_FIELD],
                         sha256(self.device.files['Custom-KERNAL.rom']).hexdigest())
        with self.assertRaisesRegex(StorageError, 'profile changed'):
            store.command('edit', args, edit=edit)
        self.assertEqual(self.device.values, original)
        self.assertEqual(self.device.writes, [])

    def test_excluded_lighting_and_rom_settings_stay_untouched(self):
        keyboard = 'Keyboard Lighting'
        self.document['values'][keyboard].update({'LedStrip Mode': 'Fixed Color', 'Fixed Color': 'High'})
        options = profile_edit_options(self.device.request, self.device, self.document)
        draft = edit_profile_values(self.device.request, self.device, self.document, {
            'revision': options['revision'],
            'changes': [{'category': category, 'key': key, 'value': None}
                        for category, keys in ROM_FIELDS.items() for key in keys] +
                       [{'category': 'LED Strip Settings', 'key': 'Strip Intensity', 'value': None}],
        })
        self.assertFalse(draft['romHashes'])
        self.assertEqual(self.device.writes, [])
        self.device.values['LED Strip Settings']['Strip Intensity'] = 4
        self.device.values[KERNAL_CATEGORY][KERNAL_FIELD] = 'Unavailable.rom'
        self.assertTrue(self.restore(draft)['applied'])
        self.assertEqual(self.device.writes, [{keyboard: {'LedStrip Mode': 'Fixed Color', 'Fixed Color': 'High'}}])
        self.assertEqual(self.device.values['LED Strip Settings']['Strip Intensity'], 4)
        self.assertEqual(self.device.values[KERNAL_CATEGORY][KERNAL_FIELD], 'Unavailable.rom')
        self.assertEqual(self.device.reboots, 0)

    def test_expanded_values_are_optional_for_saved_profiles(self):
        legacy = deepcopy(self.document)
        legacy['values'] = {'Audio Mixer': {'Vol Sampler L': 'Low'}}
        legacy['romHashes'] = {}
        self.device.values['Audio Mixer']['Pan Sampler R'] = 'High'
        self.device.values['Keyboard Lighting']['LedStrip Pattern'] = 'High'
        options = profile_edit_options(self.device.request, self.device, legacy)
        fields = {(field['category'], field['key']): field for field in options['fields']}
        self.assertEqual(len([key for key in fields if key[0] == 'Audio Mixer']), 21)
        self.assertEqual(len([key for key in fields if key[0] == 'Speaker Mixer']), 11)
        self.assertIsNone(fields['Audio Mixer', 'Pan Sampler R']['selected'])
        self.assertIsNone(fields['Keyboard Lighting', 'LedStrip Pattern']['selected'])
        self.assertTrue(self.restore(legacy)['applied'])
        self.assertEqual(self.device.writes, [])
        self.assertEqual(self.device.values['Audio Mixer']['Pan Sampler R'], 'High')
        self.assertEqual(self.device.values['Keyboard Lighting']['LedStrip Pattern'], 'High')

    def test_drive_profile_refuses_occupied_address_before_writing(self):
        category = DRIVE_CATEGORIES['a']
        self.document['values'][category]['Drive Bus ID'] = self.device.drives['b']['bus_id']
        with self.assertRaisesRegex(StorageError, 'IEC address 9 is in use'):
            self.restore()
        self.assertEqual(self.device.writes, [])

    def test_migration_verifies_sd_copy_before_removing_legacy_file(self):
        identifier = 'a' * 32
        legacy = {identifier: {'document': self.document, 'locked': True}}
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'configuration-profiles.json'
            original = json.dumps(legacy).encode()
            path.write_bytes(original)
            store = ProfileStore(self.device)
            with patch.object(self.device, 'upload', side_effect=StorageError('Injected failure')):
                with self.assertRaisesRegex(StorageError, 'Injected failure'):
                    store.migrate(path)
            self.assertEqual(path.read_bytes(), original)
            store.migrate(path)
            self.assertFalse(path.exists())
            self.assertEqual(store.snapshot()[0], legacy)

            path.write_bytes(original)
            edited = deepcopy(legacy)
            edited[identifier]['locked'] = False
            self.device.profile_data = json.dumps(edited).encode()
            with self.assertRaisesRegex(StorageError, 'conflicts'):
                store.migrate(path)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(store.snapshot()[0], edited)

    def test_editor_catalog_reuses_only_metadata_and_refreshes_for_device_and_rom_changes(self):
        catalog = ProfileEditorCatalog()
        target = ('fixture', 21)
        calls = []

        def trace(method, route, *args, **kwargs):
            calls.append(route)
            return self.device.request(method, route, *args, **kwargs)

        catalog.identify(target, {'firmware_version': '1.2.1', 'unique_id': 'a'})
        route = '/v1/configs/Audio%20Mixer/*'
        catalog.observe(target, trace)('GET', route, 'existing Settings read')
        calls.clear()
        fields = catalog.fields(target, trace, self.device)
        self.assertNotIn(route, calls)
        self.assertNotIn('current', fields['Audio Mixer', 'Vol Sampler L'])
        calls.clear()
        self.assertEqual(catalog.fields(target, trace, self.device), fields)
        self.assertEqual(calls, [])

        self.device.files['New-KERNAL.rom'] = bytes(8192)
        updated = catalog.fields(target, trace, self.device)
        self.assertIn('New-KERNAL.rom', updated[KERNAL_CATEGORY, KERNAL_FIELD]['values'])
        self.assertTrue(calls)
        self.assertNotIn(route, calls)

        calls.clear()
        catalog.identify(target, {'firmware_version': '1.2.1', 'unique_id': 'b'})
        catalog.fields(target, trace, self.device)
        self.assertIn(route, calls)
        calls.clear()
        catalog.identify(target, {'firmware_version': '1.2.2', 'unique_id': 'b'})
        catalog.fields(target, trace, self.device)
        self.assertIn(route, calls)

    def test_loopback_endpoints_keep_profile_and_live_state_separate(self):
        with (TemporaryDirectory() as directory, LocalServer(0, '127.0.0.1', 21) as server,
              patch('server.rest_request', side_effect=lambda host, *args, **kwargs: self.device.request(*args, **kwargs)),
              patch('server.connect', return_value=nullcontext(self.device)),
              patch('server.Storage', return_value=self.device),
              patch('server.instance_lock', side_effect=lambda *args, **kwargs: nullcontext()),
              patch.object(Handler, 'log_message')):
            server.settings_path = Path(directory) / 'connection.json'
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def call(action, args=None, authorized=True):
                    req = Request(f'http://127.0.0.1:{server.server_port}/api/profile-{action}',
                                  data=json.dumps(args or {}).encode(),
                                  headers={'X-C64UE-Request': '1'} if authorized else {})
                    with urlopen(req, timeout=3) as response:
                        return json.load(response)['value']

                with self.assertRaises(HTTPError) as blocked:
                    call('list', authorized=False)
                self.assertEqual(blocked.exception.code, 403)
                self.assertEqual(call('list'), [])
                created = call('create', {'name': 'Loopback'})
                identifier = {'id': created['id']}
                opened = call('open')
                self.assertEqual(opened['selectedId'], created['id'])
                self.assertEqual(len(opened['options']['fields']), 132)
                self.assertTrue(all('current' not in field for field in opened['options']['fields']))
                saved = call('export', identifier)
                call('lock', identifier)
                self.device.values['Audio Mixer']['Vol Sampler L'] = 'High'
                self.assertEqual(call('export', identifier), saved)
                self.assertEqual(call('restore-preview', identifier)['changes'],
                                 {'Audio Mixer': {'Vol Sampler L': 'Low'}})
                self.assertTrue(call('restore', identifier)['applied'])
                self.assertEqual(call('export', identifier), saved)
                self.assertTrue(call('get', identifier)['locked'])
            finally:
                server.shutdown()
                thread.join(timeout=3)
