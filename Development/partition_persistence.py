# SPDX-License-Identifier: CC0-1.0
"""Invoke the native Software IEC Save Partitions action and verify its IPR."""
from ftplib import Error as FTPError
import json
import re
from time import monotonic, sleep

from live_fs import StorageError
from virtual_drive import same_mappings

DEFAULT_IPR = '/Flash/config/iec_partitions.ipr'
MAX_IPR_BYTES = 12288
MENU_SCREEN = '/v1/machine:menu_screen'
MENU_BUTTON = '/v1/machine:menu_button'
INPUT = '/v1/machine:input'


class MenuScreen:
    def __init__(self, data):
        if len(data) != 2000:
            raise StorageError('The C64U returned an unexpected menu screen.')
        self.text = [bytes(byte & 0x7f for byte in data[i:i + 40]).decode('ascii') for i in range(0, 1000, 40)]
        self.colors = data[1000:]

    def find(self, label):
        matches = []
        for row, line in enumerate(self.text):
            for field in re.finditer(r'[ -~]+', line):
                if field[0].strip() == label:
                    matches.append((row, field.start() + len(field[0]) - len(field[0].lstrip())))
        return matches[0] if len(matches) == 1 else None

    def browser(self):
        return 'COMMODORE 64' in self.text[0] and self.text[24].startswith('/')


class NativeMenu:
    def __init__(self, request):
        self.request = request

    def screen(self):
        data = self.request('GET', MENU_SCREEN, 'menu screen', raw=True, allow_missing=True)
        return MenuScreen(data) if data is not None else None

    def wait(self, predicate):
        deadline = monotonic() + 2
        while monotonic() < deadline:
            screen = self.screen()
            if screen is not None and predicate(screen):
                return screen
            sleep(.06)
        raise StorageError('The C64U did not show the expected menu. No partition save could be confirmed.')

    def key(self, name):
        self.request('POST', INPUT, 'menu input', json_body={
            'events': [{'kind': 'keyboard', 'inputs': [name], 'transition': 'tap'}]
        })
        sleep(.12)

    def select(self, label, screen, siblings):
        target = screen.find(label)
        if target is None:
            raise StorageError(f'The native menu does not show “{label}”.')
        # Menu siblings share the same left edge. Ignore the highlight in a parent menu.
        row, column = target
        siblings = tuple(siblings)

        def selected(view):
            if view.find(label) != target:
                return None
            candidates = [view.find(item) for item in siblings]
            rows = {y for option in candidates if option is not None
                    for y, x in (option,) if x == column and view.colors[y * 40 + x] >> 4}
            return next(iter(rows)) if len(rows) == 1 else None

        for _ in range(24):
            current = selected(screen)
            if current is None:
                break
            if current == row:
                self.key('return')
                return
            self.key('s' if current < row else 'w')
            screen = self.wait(lambda view: selected(view) not in (None, current))
        raise StorageError(f'The C64U did not highlight “{label}”.')

    def save_default(self, read, expected):
        if self.screen() is not None:
            raise StorageError('Close the C64U menu before saving partitions.')
        if self.request('GET', INPUT, 'keyboard input').get('keyboard', {}).get('inputs'):
            raise StorageError('Release remote keyboard input before saving partitions.')
        try:
            self.request('PUT', MENU_BUTTON, 'open menu')
            screen = self.wait(lambda view: view.browser() or view.find('DISK FILE BROWSER'))
            if not screen.browser():
                self.select('DISK FILE BROWSER', screen, (
                    'DISK FILE BROWSER', 'COMMOSERVE FILE SEARCH', 'MEMORY & ROMS', 'TURBO BOOST',
                    'VIDEO SETUP', 'AUDIO SETUP', 'JOYSTICK & CONTROLLERS', 'LED LIGHTING',
                    'NETWORK SERVICES & TIMEZONE', 'WIRED NETWORK SETUP', 'WI-FI NETWORK SETUP',
                    'MODEMS', 'PRINTERS', 'USER INTERFACE', 'BUILT-IN DRIVE A', 'BUILT-IN DRIVE B',
                    'SYSTEM INFORMATION'))
                screen = self.wait(MenuScreen.browser)
            if not screen.find('Save Partitions'):
                if not screen.find('Software IEC'):
                    self.key('f1')
                    screen = self.wait(lambda view: view.find('Software IEC') and view.find('Power & Reset'))
                self.select('Software IEC', screen, ('Power & Reset', 'Built-in Drive A', 'Built-in Drive B',
                                                    'Software IEC', 'Printer', 'Configuration', 'Streams',
                                                    'Developer', 'Return to Main Menu'))
            screen = self.wait(lambda view: view.find('Save Partitions') and view.find('Show Partitions'))
            if not same_mappings(read(), expected):
                raise StorageError('The Virtual Hard Drive mappings changed. Refresh and try again.')
            self.select('Save Partitions', screen, ('Turn On', 'Turn Off', 'Reset', 'Show Partitions',
                                                  'Set Partition here', 'Save Partitions'))
            self.wait(lambda view: any("Give filename or 'default'" in line for line in view.text)
                      and any(line.strip(' \x03\x04') == 'default' or ' default ' in line for line in view.text))
            self.key('return')
            self.wait(lambda view: not any("Give filename or 'default'" in line for line in view.text))
        finally:
            if self.screen() is not None:
                self.request('PUT', MENU_BUTTON, 'close menu')


def read_saved_partitions(ftp):
    data = bytearray()

    def receive(chunk):
        data.extend(chunk[:MAX_IPR_BYTES + 1 - len(data)])

    try:
        ftp.retrbinary('RETR ' + DEFAULT_IPR, receive)
        if len(data) > MAX_IPR_BYTES:
            raise StorageError('The saved partition file exceeds the firmware startup limit.')
        result = json.loads(data)
        if result.get('version') != 1:
            raise ValueError
        entries = result['partitions']
        saved = {item['number']: item['path'] for item in entries}
        if len(saved) != len(entries) or any(type(item['number']) is not int or
                not 1 <= item['number'] <= 255 or not isinstance(item['path'], str) or
                not isinstance(item['name'], str) for item in entries):
            raise ValueError
        return saved
    except (FTPError, AttributeError, KeyError, TypeError, ValueError) as error:
        raise StorageError('The saved partition file could not be read and verified.') from error


def save_partitions(request, ftp, partitions, read):
    if not isinstance(partitions, list) or not partitions:
        raise StorageError('Map a partition before saving. The firmware does not restore an empty table.')
    if any(not isinstance(part, dict) or type(part.get('id')) is not int or not 1 <= part['id'] <= 255
           or not isinstance(part.get('path'), str) or not part['path'].startswith('/') for part in partitions):
        raise StorageError('Refresh the Virtual Hard Drive before saving its partition table.')
    expected = {part['id']: part['path'] for part in partitions}
    if len(expected) != len(partitions):
        raise StorageError('Refresh the Virtual Hard Drive before saving its partition table.')
    if not same_mappings(read(), expected):
        raise StorageError('The Virtual Hard Drive mappings changed. Refresh and try again.')
    settings = request('GET', '/v1/configs/SoftIEC%20Drive%20Settings', 'drive settings')
    override = settings.get('SoftIEC Drive Settings', {}).get('Partition config file')
    if isinstance(override, dict):
        override = override.get('current')
    if override:
        raise StorageError('The C64U is configured to load a custom partition list. Save it from the native menu.')
    menu = NativeMenu(request)
    menu.save_default(read, expected)
    if not same_mappings(read_saved_partitions(ftp), expected):
        raise StorageError('The saved file does not match the complete live partition table.')
    if not same_mappings(read(), expected):
        raise StorageError('The Virtual Hard Drive mappings changed while saving.')
