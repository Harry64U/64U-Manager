# SPDX-License-Identifier: GPL-2.0-or-later
"""Physical floppy direct access and PC media operations."""
import re
from disk_images import SIDE_1541, GEOMETRIES
from live_fs import StorageError
from basic_workshop import memory
import physical_iec as iec

LAYOUT = tuple((track, sector) for track, count in enumerate(SIDE_1541, 1)
               for sector in range(count))
LENGTH = len(LAYOUT) * 256
CAPABILITIES = {'Commodore 1541':('d64',),'Commodore 1541-II':('d64',),
                'Commodore 1571':('d71','d64'),'Commodore 1581':('d81',)}
FLOPPIES = tuple(CAPABILITIES)


class SectorStream:
    """One verified handoff per sector. The C64 owns the bus throughout."""
    def __init__(self, source=None, progress=None, layout=LAYOUT):
        if source is not None and len(source) != len(layout)*256:
            raise StorageError('Image size does not match this drive format.')
        self.layout = layout
        self.source = source
        self.progress = progress
        self.data = bytearray()
        self.index = 0
        self.finished = False

    def next_packet(self, request, completed):
        if completed != self.index or self.finished:
            raise StorageError('Unexpected sector acknowledgement. Stopping.')
        if completed:
            if self.source is None:
                self.data.extend(memory(request, 0xc700, 256))
            if self.progress:
                self.progress(completed, len(self.layout))
        if completed == len(self.layout):
            self.finished = True
            return bytes([3])
        track, sector = self.layout[completed]
        op = 1 if self.source is None else 2
        command = f'U{op}:2 0 {track:02} {sector:02}'.encode('ascii')
        self.index += 1
        packet = bytes([op]) + command
        if op == 2:
            packet = packet.ljust(32, b'\0') + self.source[completed*256:self.index*256]
        return packet


def destination_status(request, target, cancelled, wide=False):
    """Read the disk controller's write-enable input and initialize the BAM."""
    if cancelled():
        raise StorageError('Cancelled before destination checks.')
    # VIA2 PB4 is write_prot_n. M-R requests exactly one byte, never M-W.
    # 1581 CIA port B bit 6, 1541/1571 VIA port B bit 4. Both active low.
    sensor = iec.transfer(request,target,b'M-R\x01\x40\x01' if wide else b'M-R\x00\x1c\x01',command=True,cancelled=cancelled)
    if len(sensor) != 1:
        raise StorageError('Cannot verify write protection. Check the destination disk. Nothing written.')
    if not sensor[0] & (0x40 if wide else 0x10):
        raise StorageError('Destination disk is write protected. Use a writable disk. Nothing written.')
    if cancelled():
        raise StorageError('Cancelled before destination checks.')
    reply = iec.transfer(request,target,b'I0',command=True,cancelled=cancelled)
    if not re.fullmatch(rb'[0-9]{2},[^,\r]+,[0-9]{2},[0-9]{2}\r?',reply):
        raise StorageError('Drive readiness could not be confirmed. Nothing written.')
    if reply.startswith(b'00,'):
        return False
    # Only explicit on-media data or ID failures. A missing sync signal may
    # also mean no disk, an open door or a defective drive.
    if reply[:2] in (b'22',b'23',b'29') and b'ERROR' in reply:
        return True
    raise StorageError('Cannot confirm destination media. Check the disk and latch. Nothing written. Drive status '+reply[:2].decode())


def disk_job(request, args, assignments, data, progress, cancelled):
    from disk_images import SectorImage, sector_directory
    action = args.get('action')
    source = args.get('source') if action != 'write' else None
    target = args.get('target') if action != 'image' else None
    if action not in ('copy','image','write') or source == target or (action != 'image' and args.get('confirmed') is not True):
        raise StorageError('Confirm the operation and choose distinct drives.')
    numbers = [source, target] if action == 'copy' else [source if action == 'image' else target]
    expected = args.get('expected')
    if not isinstance(expected,dict):
        raise StorageError('Missing drive assignments.')
    for number in numbers:
        slot = assignments.get(str(number))
        if (type(number) is not int or number not in range(8,16) or not slot
                or slot['model'] not in FLOPPIES or expected.get(str(number)) != slot):
            raise StorageError('Refresh Drives and select an assigned physical drive.')
    if args.get('format',False) is not False or (target and
            (args.get('prepare') is not True or args.get('erase') != f'ERASE {target}')):
        raise StorageError('Confirm erasure and automatic preparation of the destination disk.')
    models = [expected[str(n)]['model'] for n in numbers]
    kind = args.get('imageKind',CAPABILITIES[models[0]][0])
    if any(kind not in CAPABILITIES[m] for m in models):
        raise StorageError('Choose drives and a disk image with matching formats.')
    tracks = GEOMETRIES[kind][0]
    layout = tuple((t,s) for t,count in enumerate(tracks,1) for s in range(count))
    length = len(layout)*256
    wide = kind=='d81'
    header = (40,0) if wide else (18,0)
    bam = layout.index(header)*256
    id_start = bam + (22 if wide else 162)
    if action=='write' and len(data)!=length:
        raise StorageError('The image length does not match this drive.')
    iec.unlocked()
    def check_slots():
        for group in request('GET','/v1/drives','physical drive conflict check')['drives']:
            for item in group.values():
                if item.get('bus_id') in numbers:
                    raise StorageError('Drive number conflict. Review Drives.')
    check_slots()

    def stage(number, label, payload=None, sectors=layout):
        if cancelled():
            raise StorageError('Cancelled before '+label)
        stream = SectorStream(payload, lambda n,total: progress(n,total,label),layout=sectors)
        return iec.transfer(request, number, b'#', sectors=stream, cancelled=cancelled)

    def check_medium(number):
        if expected[str(number)]['model']=='Commodore 1571':
            block = stage(number,'Checking disk sides',sectors=(header,))
            if len(block)!=256 or block[2]!=65 or bool(block[3]&128)!=(kind=='d71'):
                raise StorageError('Check the 1571 disk. Choose D64 for single-sided or D71 for double-sided media.')

    if source:
        check_medium(source)
        data = stage(source, 'Reading')
    if len(data) != length:
        raise StorageError('Incomplete source disk.')
    if 'Commodore 1571' in models and bool(data[bam+3]&128)!=(kind=='d71'):
        raise StorageError('Disk side information does not match the requested format.')
    if not target:
        if kind!='d64':
            sector_directory(kind,SectorImage(data,tracks),validate_programs=False,include_slots=False)
        return data
    progress(0,1,'Preparing')
    sector_directory(kind,SectorImage(data,tracks),validate_programs=False,include_slots=False)
    disk_id = data[id_start:id_start+2]
    formatting = destination_status(request,target,cancelled,wide)
    if not formatting:
        check_medium(target)
        original = stage(target,'Preparing')
        if len(original) != length:
            raise StorageError('Destination read incomplete. Nothing written.')
        if args.get('swapped') and original == data:
            raise StorageError('This disk already matches the original. Check that you inserted the destination. Nothing written.')
        formatting = original[id_start:id_start+2] != disk_id
    if formatting and models[-1] in ('Commodore 1571','Commodore 1581'):
        raise StorageError('Use a preformatted destination with the matching disk ID. Automatic formatting is limited to 1541 drives.')
    if formatting and not re.fullmatch(b'[A-Z0-9]{2}',disk_id):
        raise StorageError('The source ID cannot be used to format this disk. Use a disk with the same ID. Nothing written.')
    check_slots()
    if cancelled():
        raise StorageError('Cancelled before destination changes.')
    try:
        if formatting:
            progress(0,1,'Formatting')
            iec.operate(request,dict(action='format',number=target,expected=expected[str(target)],
                                     confirmed=True,name='D64 COPY',id=disk_id.decode('ascii')),
                        assignments[str(target)],cancelled=cancelled)
            progress(1,1,'Formatting')
        stage(target,'Writing',data)
        check = stage(target,'Verifying')
        if check != data:
            raise StorageError('Readback mismatch. The destination differs from the source.')
    except Exception as exc:
        marker = iec.lock_path()
        if not marker.exists():
            marker.write_text(f'IEC {target}, secondary 2, incomplete write or verification\n')
        raise StorageError(f'Destination may be incomplete. IEC locked. {exc}') from exc
    result = dict(verified=True,number=target,formatted=formatting)
    try:
        view = iec.operate(request,dict(action='directory',number=target,expected=expected[str(target)]),
                           assignments[str(target)],cancelled=cancelled)
        result['directory'] = view
    except StorageError as error:
        result['directoryError'] = str(error)
    return result


def reader(address, normal=False):
    # SYS 49200. Copy four visible ROM pages without touching mapper registers.
    # Compare them with RAM under ROM and restore the CPU port before RTS.
    code = bytearray.fromhex('08 78 a5 01 48')
    if address >= 0xa000 and not normal:
        # HIRAM on, LORAM off. Exclude BASIC while selecting standard ROMH.
        code.extend(bytes.fromhex('29 fe 09 02 85 01'))
    for banked in (True, False):
        if not banked:
            # Reload the saved port, not the last byte copied from ROM.
            code.extend(bytes.fromhex('68 48 29 f8 85 01'))
        code.extend(b'\xa2\x00')
        loop = len(code)
        for i in range(4):
            code.extend((0xbd,0,(address>>8)+i))
            if banked:
                code.extend((0x9d,0,0xc4+i))
            else:
                code.extend((0x5d,0,0xc4+i,0x0d,1,0xc0,0x8d,1,0xc0))
        code.extend((0xe8,0xd0,(-(len(code)-loop+3)) & 255))
    code.extend(bytes.fromhex('68 85 01 28 ee 00 c0 60'))
    return bytes(48)+code


def check_cartridge_settings(request):
    from sid_diagnostics import group, CARTRIDGE
    settings = group(request, CARTRIDGE)
    if settings.get('Cartridge') != '' or settings.get('Cartridge Preference') not in ('Auto', 'External'):
        raise StorageError('Virtual cartridge status is unclear. Disable virtual cartridges and select Auto or External in Cartridge Settings.')


def classify_mapping(lower, upper, lower_rom, upper_rom, basic):
    if not lower_rom or lower[4:9] != b'\xc3\xc2\xcd80' or lower[4:12] == b'CBMBASIC':
        raise StorageError('No supported cartridge signature (CBM80) was found. The cartridge may be hidden or use a different layout.')
    if not upper_rom:
        if basic:
            return 8
        raise StorageError('Size inconclusive. The upper memory could not be distinguished from RAM.')
    if basic or upper[4:12] == b'CBMBASIC':
        raise StorageError('BASIC is visible in the upper half. A 16 KB cartridge cannot be verified.')
    if lower == upper or len(set(upper)) < 2:
        raise StorageError('Size inconclusive. The upper half repeats the lower half or appears empty.')
    return 16


def capture(request, args, progress, cancelled):
    from cartridge import build_crt
    from time import monotonic, sleep
    detecting = args.get('action') == 'detect'
    size = args.get('romKB')
    if not detecting and (type(size) is not int or size not in (8,16)):
        raise StorageError('Select a standard 8 or 16 KB ROM.')
    if args.get('confirmed') is not True or args.get('static') is not True:
        raise StorageError('Confirm a standard cartridge with no virtual cartridge.')
    check_cartridge_settings(request)
    before = iec.ready(request)
    saved = memory(request, iec.BASE, iec.SIZE)
    safe = True

    def read_block(address, normal=False):
        nonlocal safe
        if cancelled():
            raise StorageError('Capture cancelled.')
        image = reader(address, normal)
        request('POST','/v1/machine:writemem?address=c000','ROM reader',body=image)
        if memory(request,iec.BASE,len(image)) != image or iec.ready(request) != before:
            raise StorageError('Reader verification failed.')
        safe = False
        iec.submit_basic_command(request,b'SYS49200\r')
        deadline = monotonic()+4
        while True:
            header = memory(request,iec.BASE,len(image))
            if header[2:] != image[2:]:
                raise StorageError('Reader ownership lost.')
            if header[0] == 1:
                system, _ = iec.basic_memory(request)
                if iec.at_prompt(request,system) and iec.ready(request) == before:
                    break
            if monotonic() >= deadline:
                raise StorageError('Reader return unverified. Scratch RAM left untouched after launch.')
            sleep(.05)
        safe = True
        return memory(request,0xc400,1024), bool(header[1])

    try:
        if detecting or args.get('automatic'):
            # Compare separate windows, twice, with and without BASIC enabled.
            # No mapper writes or reads from cartridge control registers.
            probes = [(0x8000,False),(0x9c00,False),(0xa000,False),(0xbc00,False),(0xa000,True)]
            samples = {}
            for step, probe in enumerate(probes * 2):
                block = read_block(*probe)
                if probe in samples and samples[probe] != block:
                    raise StorageError('Size inconclusive. Repeated cartridge reads did not match.')
                samples[probe] = block
                progress(step+1,10,'Checking cartridge size')
            lo, end_lo, hi, end_hi, visible = samples.values()
            basic = visible[0][4:12] == b'CBMBASIC' and visible[1]
            if hi[1] != end_hi[1]:
                raise StorageError("Size inconclusive. Only part of the upper cartridge area was visible.")
            if hi[1] and visible[0] != hi[0]:
                raise StorageError('Size inconclusive. The upper memory changes with the BASIC mapping.')
            detected = classify_mapping(lo[0]+end_lo[0],hi[0]+end_hi[0],lo[1] and end_lo[1],
                                        hi[1] or end_hi[1],basic)
            if detecting:
                return detected
            if detected != size:
                raise StorageError('The cartridge mapping has changed. Check the size again.')
        result = bytearray()
        flags = []
        for step in range(size*2):
            offset = (step % size)*1024
            block, different = read_block(0x8000+offset)
            if step < size:
                result.extend(block)
                flags.append(different)
            elif result[offset:offset+1024] != block or flags[step-size] != different:
                raise StorageError('Inconsistent ROM reads.')
            progress(step+1,size*2,'Reading ROM twice')
        if not any(flags[:8]) or result[4:9] != b'\xc3\xc2\xcd80':
            raise StorageError('No visible standard CBM80 ROM detected.')
        if size == 16:
            if not any(flags[8:]):
                raise StorageError('No upper CBM80 ROM detected. The selected size is not supported.')
            classify_mapping(result[:8192],result[8192:],True,True,False)
        return build_crt(bytes(result),f'standard{size}')
    finally:
        if safe:
            request('POST','/v1/machine:writemem?address=c000','restore scratch',body=saved)
            if memory(request,iec.BASE,iec.SIZE) != saved or iec.ready(request) != before:
                raise StorageError('Scratch restoration unverified.')


class SwapCopy:
    """One pending copy per Manager service. Mutations run under storage_lock."""
    pending = None

    def status(self):
        item = self.pending
        if not item:
            return None
        return {key:item[key] for key in ('token','number','kind','location')}

    @staticmethod
    def fetch(ftp, path, size):
        data = bytearray()
        def receive(chunk):
            if len(data)+len(chunk)>size:
                raise StorageError('Temporary image is larger than expected.')
            data.extend(chunk)
        ftp.retrbinary('RETR '+path, receive)
        return bytes(data)

    def run(self, endpoint, request, args, assignments, progress, cancelled):
        from hashlib import sha256
        from io import BytesIO
        from uuid import uuid4
        from ftplib import all_errors
        from live_fs import Storage, connect
        from disk_images import SectorImage, sector_directory
        action = args['action']
        number = args.get('source')
        kind = args.get('imageKind')
        item = self.pending
        if action == 'copy-read':
            if item:
                raise StorageError('A disk is already buffered. Refresh to finish or discard it.')
            if number != args.get('target') or kind not in GEOMETRIES:
                raise StorageError('Choose one drive and a matching image format.')
            read = dict(args,action='image')
            data = bytes(disk_job(request,read,assignments,None,progress,cancelled))
            sector_directory(kind,SectorImage(data,GEOMETRIES[kind][0]),validate_programs=False,include_slots=False)
            def verify(n,total,label):
                progress(n,total,'Checking source disk')
            if data != disk_job(request,read,assignments,None,verify,cancelled):
                raise StorageError('The two source reads differ. Leave the original in place and check the disk.')
            if cancelled():
                raise StorageError('Cancelled before buffering.')
            progress(0,1,'Checking temporary image')
            token = uuid4().hex
            item = dict(token=token,number=number,kind=kind,endpoint=endpoint,
                        slot=assignments[str(number)].copy(),digest=sha256(data).digest(),
                        size=len(data),location='Manager memory',data=data)
            name = 'swap-'+token+'.'+kind
            try:
                with connect(*endpoint) as ftp:
                    storage = Storage(ftp,temp_only=True)
                    temp = next((v for v in storage.volumes if v.casefold()=='temp'),None)
                    if temp:
                        storage.upload(dict(volume=temp,path=[]),name,BytesIO(data),len(data))
                        item.update(location='C64U Temp',path='/'+temp+'/'+name,data=None)
            except all_errors + (StorageError,) as error:
                import logging
                logging.info('Temporary disk staging %s unavailable (%s)',name,type(error).__name__)
            self.pending = item
            return self.status()

        if not item or args.get('token') != item['token'] or endpoint != item['endpoint']:
            raise StorageError('Reconnect to the original C64U and refresh before continuing.')
        if action == 'copy-write':
            if (args.get('swapped') is not True or number != item['number'] or
                    args.get('target') != number or kind != item['kind'] or
                    assignments.get(str(number)) != item['slot']):
                raise StorageError('Check the original drive assignment and confirm the disk swap.')
            progress(0,1,'Rechecking buffered image')
            data = item['data']
            if data is None:
                with connect(*endpoint) as ftp:
                    data = self.fetch(ftp,item['path'],item['size'])
            if sha256(data).digest() != item['digest']:
                raise StorageError('The temporary image changed. Discard it and read the original again.')
            result = disk_job(request,dict(args,action='write'),assignments,data,progress,cancelled)
        elif action == 'copy-discard':
            result = dict(discarded=True)
        else:
            raise StorageError('Unknown disk copy step.')
        self.pending = None
        if item['data'] is None:
            try:
                with connect(*endpoint) as ftp:
                    current = self.fetch(ftp,item['path'],item['size'])
                    if sha256(current).digest() != item['digest']:
                        raise StorageError('Temporary file changed.')
                    ftp.delete(item['path'])
            except all_errors + (StorageError,):
                result['cleanupWarning'] = 'Check temporary file '+item['path']+'. Removal could not be confirmed.'
        return result
