# SPDX-License-Identifier: CC0-1.0
"""SoftIEC partition writes through the qualified C64UE v4 companion."""
from contextlib import contextmanager
from pathlib import Path
from struct import pack, unpack_from
from time import monotonic, sleep
from urllib.parse import quote, urlencode

from live_fs import StorageError, segment

COMPANION = Path(__file__).with_name('virtual-drive-companion.prg')
MACHINE = '/v1/machine:'
CARTRIDGE = 'C64 and Cartridge Settings'
SOFTIEC = 'SoftIEC Drive Settings'
SCOPE = ('C64UE', 'Graphical')


class Mailbox:
    # Protocol from Virtual-Hard-Drive-Review/Candidate/Development/graphical-native/mailbox.js.
    def __init__(self, request):
        self.request = request
        self.sequence = 0

    def header(self, include_stopped=False):
        data = self.request('GET', MACHINE + 'readmem?address=4000&length=16', 'mailbox read', raw=True)
        if len(data) != 16:
            raise StorageError('The C64U returned a short mailbox read.')
        if (data[:3] != b'CUE' or not data[15] or data[3] != 48 + data[15] or
                data[4] == 0 or (data[4] == 4 and not include_stopped)):
            return None
        if data[:4] != b'CUE4' or data[12:] != b'\x00\x80\x01\x04':
            raise StorageError('Stop the incompatible C64UE companion before changing mappings.')
        return data

    def wait(self, predicate, include_stopped=False):
        deadline = monotonic() + 15
        while monotonic() < deadline:
            header = self.header(include_stopped)
            if predicate(header):
                return header
            sleep(.1)
        raise StorageError('The C64UE companion did not acknowledge the request.')

    def attach(self):
        header = self.wait(lambda row: row is not None and row[4] in (1, 3))
        self.sequence = unpack_from('<H', header, 6)[0] if header[4] == 3 else 0
        self.command(9 if header[4] == 3 else 1)

    def command(self, operation, payload=b''):
        self.sequence = (self.sequence + 1) & 65535
        packet = pack('<BBHHBBHBB', 2, operation, self.sequence, len(payload), 0, 0, 32768, 1, 4) + payload
        try:
            self.request('POST', MACHINE + 'writemem?address=4004', 'mailbox write', body=packet)
        except StorageError:
            # A lost HTTP reply can still mean the C64 received the command.
            header = self.header(operation == 10)
            if header is None or unpack_from('<H', header, 6)[0] != self.sequence:
                raise
        states = (3, 4) if operation == 10 else (3,)
        header = self.wait(lambda row: row is not None and row[4] in states and
                           unpack_from('<H', row, 6)[0] == self.sequence, operation == 10)
        if header[10] or (operation == 10 and header[4] != 4):
            raise StorageError(f'The C64UE companion rejected the mapping operation ({header[10]}).')

    def write(self, number, path):
        # Companion filesystem operation 11, subcommand 4 or 5. The
        # qualified PRG issues Software IEC target 5, command $20 or $21.
        self.command(11, bytes((4 if path else 5, number)) + (path or '').encode())


def configuration(request, category, field=None):
    route = '/v1/configs/' + quote(category)
    if field:
        route += '/' + quote(field)
    return route, request('GET', route, 'companion settings')[category]


def change_setting(request, category, field, value):
    route, _ = configuration(request, category, field)
    request('PUT', route + '?' + urlencode({'value': value}), 'companion setting change')
    if configuration(request, category, field)[1][field]['current'] != value:
        raise StorageError(f'The C64U did not confirm {field}.')


def create_scope(storage, created):
    volume = next((item for item in storage.volumes if item.casefold() == 'sd'), None)
    if not volume:
        raise StorageError('Insert the Internal SD card for the C64UE companion scratch space.')
    path = '/' + volume
    for name in SCOPE:
        entry = next((item for item in storage.listing(path) if item.name.casefold() == name.casefold()), None)
        if entry and not entry.directory:
            raise StorageError('The companion scratch directory conflicts with a file.')
        path += '/' + (entry.name if entry else name)
        if not entry:
            storage.ftp.mkd(path)
            created.append(path)


@contextmanager
def companion(request, storage, start_confirmed):
    mailbox = Mailbox(request)
    active = mailbox.header() is not None
    if not active and start_confirmed is not True:
        raise StorageError('Confirm starting the C64UE companion before changing mappings.')
    changed, created = [], []
    launched = False
    try:
        if not active:
            settings = configuration(request, CARTRIDGE)[1]
            amount, _, units = settings.get('REU Size', '').partition(' ')
            if not amount.isdecimal() or units not in ('KB', 'MB') or int(amount) * (1024 if units == 'MB' else 1) < 2048:
                raise StorageError('The C64UE companion requires at least 2 MB of REU.')
            if settings.get('REU Preload') != 'Disabled':
                raise StorageError('Disable REU Preload before starting the C64UE companion.')
            create_scope(storage, created)
            for field in ('Command Interface', 'RAM Expansion Unit'):
                value = settings.get(field)
                if value == 'Disabled':
                    changed.append((CARTRIDGE, field, value))
                    change_setting(request, CARTRIDGE, field, 'Enabled')
                elif value != 'Enabled':
                    raise StorageError(f'The current {field} setting is incompatible with the C64UE companion.')
            launched = True
            request('POST', '/v1/runners:run_prg', 'C64UE companion startup', body=COMPANION.read_bytes())
        mailbox.attach()
        mode = configuration(request, SOFTIEC, 'IEC Drive')[1]['IEC Drive']['current']
        if mode == 'Disabled':
            changed.append((SOFTIEC, 'IEC Drive', mode))
            change_setting(request, SOFTIEC, 'IEC Drive', 'UCI Only')
        yield mailbox
    finally:
        errors = []
        stop_failed = False
        if launched:
            try:
                if mailbox.header() is not None:
                    # Recover the current sequence in case the last HTTP reply was lost.
                    mailbox.attach()
                    mailbox.command(10)
            except (OSError, StorageError) as error:
                errors.append(str(error))
                stop_failed = True
        for category, field, value in reversed(changed):
            # Leave RAM/command access available if the companion could not restore REU.
            if stop_failed and category == CARTRIDGE:
                continue
            try:
                change_setting(request, category, field, value)
            except StorageError as error:
                errors.append(str(error))
        for path in reversed(created):
            if not storage.listing(path):
                storage.ftp.rmd(path)
        if errors:
            raise StorageError('Companion cleanup could not be verified. ' + ' '.join(errors))


def normalized(path):
    return path.rstrip('/').casefold() if path else None


def same_mappings(left, right):
    return {key: normalized(path) for key, path in left.items()} == {
        key: normalized(path) for key, path in right.items()}


def replace_mapping(mailbox, read, number, expected, target):
    before = read()
    if not same_mappings(before, expected):
        raise StorageError('The Virtual Hard Drive mappings changed. Refresh and try again.')
    previous = before.get(number)
    if normalized(previous) == normalized(target):
        return
    if target and any(normalized(path) == normalized(target) for path in before.values()):
        raise StorageError('That folder or DNP is already mapped.')
    if target:
        mailbox.command(11, target.rstrip('/').encode())
        if previous:
            mailbox.command(11, previous.rstrip('/').encode())
    desired = dict(before)
    if target:
        desired[number] = target
    else:
        desired.pop(number, None)

    try:
        if previous:
            mailbox.write(number, None)
            if number in read():
                raise StorageError('The C64U did not confirm removal of the previous mapping.')
        if target:
            mailbox.write(number, target)
        if not same_mappings(read(), desired):
            raise StorageError('The C64U did not confirm the new mapping.')
    except (OSError, StorageError) as error:
        try:
            current = read().get(number)
            if normalized(current) != normalized(previous):
                if current is not None and normalized(current) != normalized(target):
                    raise StorageError('Another client changed this partition.')
                mailbox.attach()
                if current:
                    mailbox.write(number, None)
                if previous:
                    mailbox.write(number, previous.rstrip('/'))
            if not same_mappings(read(), before):
                raise StorageError('The previous partition table could not be verified.')
        except (OSError, StorageError) as rollback:
            raise StorageError(f'{error} Rollback could not be verified. {rollback}') from error
        raise StorageError(f'{error} The previous mapping was restored.') from error


def mapping_target(storage, location, name):
    if not isinstance(location, dict) or not isinstance(location.get('volume'), str) or not (
            location['volume'].casefold() in ('sd', 'temp', 'usb0', 'usb1', 'usb2')):
        raise StorageError('Choose a folder or DNP on Internal SD, USB, or Temp.')
    target = storage.directory(location, write=True)
    if name is not None:
        entry, = storage.selected(target, [segment(name)])
        if (entry.directory or not entry.name.lower().endswith('.dnp') or entry.size is None or
                entry.size % 65536 or not 1 <= entry.size // 65536 <= 255):
            raise StorageError('Choose a valid DNP image.')
        target += '/' + entry.name
    if len(target.encode()) > 240 or ':' in target:
        raise StorageError('The selected path is unsupported by the C64UE companion.')
    return target


def map_storage(request, storage, args, read):
    operation = args.get('operation', 'set')
    if operation not in ('add', 'change', 'remove', 'set'):
        raise StorageError('Select a supported Virtual Hard Drive operation.')
    expected = {item['id']: item['path'] for item in args['expected']}
    if not same_mappings(read(), expected):
        raise StorageError('The Virtual Hard Drive mappings changed. Refresh and try again.')
    if operation == 'add':
        number = next((slot for slot in range(1, 256) if slot not in expected), None)
        if number is None:
            raise StorageError('All Virtual Hard Drive partition numbers are in use.')
    else:
        number = args.get('partition')
        if type(number) is not int or not 1 <= number <= 255:
            raise StorageError('Choose a valid partition number.')
        if operation in ('change', 'remove') and number not in expected:
            raise StorageError('That partition is no longer mapped.')
    # Removal only updates the SoftIEC partition table. It never touches the backing file or folder.
    target = None if operation == 'remove' else mapping_target(storage, args['location'], args.get('name'))
    if normalized(expected.get(number)) == normalized(target):
        return expected[number]
    if target and any(normalized(path) == normalized(target) for path in expected.values()):
        raise StorageError('That folder or DNP is already mapped.')
    with companion(request, storage, args.get('startConfirmed')) as mailbox:
        replace_mapping(mailbox, read, number, expected, target)
    confirmed = read().get(number)
    if normalized(confirmed) != normalized(target):
        raise StorageError('The C64U did not retain the confirmed partition table change after companion cleanup.')
    return {'partition': number, 'path': confirmed} if operation == 'add' else confirmed
