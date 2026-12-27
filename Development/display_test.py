# SPDX-License-Identifier: CC0-1.0
"""Fixed bitmap tests in the standard BASIC VIC bank."""
from pathlib import Path
from time import monotonic

from basic_workshop import memory, write_memory
from paddle_test import BASE, SIZE, NativeTest, StorageError, check_owner

FRAMES = Path(__file__).with_name('display-patterns.bin').read_bytes()
PALETTE_CODE = Path(__file__).with_name('display-palette.bin').read_bytes()
ENGINE = 0x8000
# Offsets 0, 48, 96 and 144 in the native palette table.
RGB = bytes.fromhex('000000 ffffff ff0000 00ffff ff00ff 00ff00 0000ff ffff00 767676') + bytes(21)
GRAY = bytes(c for v in range(0,256,17) for c in [v]*3)
LEVELS = bytes(c for v in (0,4,8,12,16,20,24,32,223,231,235,239,243,247,251,255) for c in [v]*3)
def grid_line(pitch,offset):
    return bytes(sum(128>>bit for bit in range(8) if (8*col+bit)%pitch==offset)
                 for col in range(40))


GRIDS = (10,12,13,14)
MASK = 0x600


def grid_data(ntsc,pattern):
    # Four phases per cell. Each hidden bank alternates between two
    # bitmaps. Reverse motion starts at fine offset 7 and counts down.
    w,h = (28,21) if ntsc else (31,29)
    left,top = (320%w)//2,(200%h)//2
    vertical = pattern in (13,14)
    reverse = pattern in (12,14)
    pitch = h if vertical else w
    step = (pitch+3)//4
    # Distribute short phases so each leaves at least 10 frames for
    # vertical preparation (two scanlines per frame).
    starts = [i*step for i in range(4)] if not vertical else [round(i*h/4) for i in range(4)]
    timing = bytearray()
    for t in range(2*w):
        distance = t*pitch//(2*w)
        phase = max(i for i,start in enumerate(starts) if start<=distance)
        fine = distance-starts[phase]
        timing.append(phase*16 + (7-fine if reverse else fine)*2)
    timing = timing.ljust(62,b'\0') + bytes([2*w,vertical])
    origin = top+3 if vertical else left  # VIC vertical fine offset 3 is neutral.
    offsets = [(origin+(-7-v if reverse else v))%pitch for v in starts]
    if vertical:
        # VIC vertical scroll 3 is the normal origin. XOR only the rows
        # that change, preserving the vertical lines at intersections.
        line = grid_line(w,left)
        mask = b''.join(bytes(y for y in range(200) if y%h in (offsets[i],offsets[i+2])).ljust(20,b'\xff')
                        for i in (0,1)) + bytes(v^255 for v in line)
    else:
        mask = bytes(a^b for i in (0,1) for a,b in zip(
            grid_line(w,offsets[i]),grid_line(w,offsets[i+2])))
    def bitmap(offset):
        row = grid_line(w,left if vertical else offset)
        y0 = offset if vertical else top
        return bytes(255 if (tile*8+r)%h==y0 else v
                     for tile in range(25) for v in row for r in range(8))
    return bytes(timing)+mask,bitmap(offsets[0]),bitmap(offsets[1])


ENGINE_IMAGE = (PALETTE_CODE[:1024] + bytes(48) + RGB + GRAY + LEVELS + bytes(112)
                + PALETTE_CODE[1024:]).ljust(MASK,b'\0') + bytes(144)
MODES = {1:2,4:3,5:1,6:1,7:1,8:1,9:1,11:1}
REGIONS = ((0x0c00,1000),(0x2000,8000))


def bar_label_row(rgb):
    # Select the highest luminance contrast among the other C64 grays.
    def linear(v):
        v /= 255
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4

    light = {i: .05 + sum(w*linear(rgb[3*i+c]) for c,w in enumerate((.2126,.7152,.0722)))
             for i in (11,12,15)}
    row = bytearray(FRAMES[921:961])  # cell row 23, pixels 184–191
    for bg in light:
        ink = max((i for i in light if i!=bg),
                  key=lambda i:max(light[i],light[bg])/min(light[i],light[bg]))
        start = (bg-8)*5+1
        row[start:start+3] = bytes([(ink<<4)|bg])*3
    return bytes(row)


def pattern_number(value):
    if type(value) is not int or not 0 <= value < 15:
        raise StorageError('Choose a valid display pattern.')
    return value


def video_state(request):
    return (memory(request,0xdd00,1)[0]&3, memory(request,0xdd02,1)[0]&3,
            memory(request,0xd011,1)[0]&127, memory(request,0xd016,1)[0]&63,
            memory(request,0xd018,1)[0]&254, memory(request,0xd015,1)[0],
            memory(request,0xd020,1)[0]&15, memory(request,0xd021,1)[0]&15)


def check_space(request):
    if int.from_bytes(memory(request,0x31,2),'little') > 0x0c00:
        raise StorageError('Display Tests requires free BASIC RAM from $0C00. Save your program first.')


def put(request,address,data):
    request('POST',f'/v1/machine:writemem?address={address:04x}','display pattern RAM',body=data)
    if memory(request,address,len(data)) != data:
        raise StorageError(f'Display RAM verification failed at ${address:04X}.')


class DisplayTest(NativeTest):
    commit = 9
    code = Path(__file__).with_name('display-test.bin').read_bytes()

    def __init__(self,token,args):
        super().__init__(token)
        self.pattern = pattern_number(args.get('pattern'))
        self.backups = {}
        self.expected = {}
        self.pending = {}
        self.read_palette = False
        self.installed = False
        self.original = None
        self.grid_table = bytes(144)

    def install(self,request,image,publish):
        check_space(request)
        self.backups[ENGINE] = memory(request,ENGINE,len(ENGINE_IMAGE))
        self.pending[ENGINE] = ENGINE_IMAGE
        put(request,ENGINE,ENGINE_IMAGE)
        self.expected[ENGINE] = self.pending.pop(ENGINE)
        page = memory(request,BASE,SIZE)
        check_owner(page,image)
        if page[8]!=1 or page[18]!=0:
            raise StorageError('Display bootstrap timed out.')
        if not self.running():
            return
        self.installed = True
        write_memory(request,BASE+19,bytes([int(self.read_palette)]),'display palette permission')
        write_memory(request,BASE+18,b'\x01','start display engine')
        deadline = monotonic()+1.75
        while self.running():
            page = memory(request,BASE,SIZE)
            check_owner(page,image)
            if page[8]!=1 or monotonic()>deadline:
                raise StorageError('Display engine did not confirm startup.')
            if page[18]==2:
                self.ntsc = not page[22]
                if self.read_palette and page[19]==2:
                    self.original = memory(request,ENGINE+1024,48)
                    if memory(request,ENGINE+1280,48)!=self.original:
                        raise StorageError('Original palette copies disagree.')
                self.label_row = bar_label_row(self.original) if self.original else None
                publish(dict(labelRow=list(self.label_row) if self.label_row else None,
                             palette=list(self.original) if self.original else None,
                             border=FRAMES[0],
                             system='NTSC' if self.ntsc else 'PAL'))
                return
            self.stop.wait(.02)

    def run(self,request,publish):
        check_space(request)
        self.video = video_state(request)
        if self.video[:4] != (3,3,27,8) or self.video[4] not in (20,22) or self.video[5]:
            raise StorageError('Use standard BASIC text mode in VIC bank 0 with sprites off.')
        super().run(request,publish)

    def upload(self,request,image,bank,frame):
        for (addr,size),data in zip(REGIONS,(frame[1:1001],frame[1001:])):
            if not self.running():
                return False
            addr += bank * 0x4000
            previous = memory(request,addr,size)
            if previous != self.expected.get(addr,previous):
                raise StorageError('Display RAM changed externally.')
            self.backups.setdefault(addr,previous)
            owner = memory(request,BASE,SIZE)
            check_owner(owner,image)
            if owner[8] != 1:
                raise StorageError('Display watchdog expired during transfer.')
            if not self.running():
                return False
            self.pending[addr] = data
            write_memory(request,BASE+self.lease,b'\xff','display watchdog')
            put(request,addr,data)
            self.expected[addr] = self.pending.pop(addr)
        return True

    def park_grid(self,request,image,bank):
        write_memory(request,BASE+30,b'\x00','park scrolling grid')
        # Allow a full scroll cycle and the final hidden row updates.
        deadline = monotonic()+1.75
        while self.running():
            page = memory(request,BASE,SIZE)
            check_owner(page,image)
            if page[8]!=1 or monotonic()>deadline:
                raise StorageError('Scrolling grid did not release its second buffer.')
            if not page[31]:
                if memory(request,0xdd00,1)[0]&3 != 3-(bank^1):
                    raise StorageError('Scrolling grid bank not confirmed.')
                return
            self.stop.wait(.015)

    def collect(self,request,image,publish):
        current = last = None
        bank = 0
        blocked = None
        fresh = monotonic()
        while self.running():
            page = memory(request,BASE,SIZE)
            check_owner(page,image)
            if page[8] not in (0,1):
                raise StorageError('Display watchdog expired. Check BASIC.')
            if page[8] and last != page[9]:
                fresh,last = monotonic(),page[9]
                if not self.installed:
                    self.install(request,image,publish)
                    if not self.running():
                        return
                    fresh = monotonic()
                target = self.pattern
                mode = MODES.get(target,0)
                if target in (2,3) and self.original and self.original[:6]!=RGB[:6]:
                    mode = 1
                if mode and self.original is None:
                    write_memory(request,BASE+self.lease,b'\xff','display watchdog')
                    if blocked != target:
                        publish(dict(unavailable=target))
                    blocked = target
                    self.stop.wait(.25)
                    continue
                blocked = None
                if target != current:
                    check_space(request)
                    # The two NTSC grids are private variants of menu items 2 and 3.
                    index = target+10 if self.ntsc and target in (2,3) else target
                    if target in GRIDS:
                        index = 14 if self.ntsc else 10
                    frame = FRAMES[index*9001:(index+1)*9001]
                    if target==0 and self.label_row:
                        frame = frame[:921]+self.label_row+frame[961:]
                    if len(frame)!=9001:
                        raise StorageError('Incomplete display pattern.')
                    if current in GRIDS:
                        self.park_grid(request,image,bank)
                        current = None
                    if target in GRIDS:
                        table,pixels,shifted = grid_data(self.ntsc,target)
                        if memory(request,ENGINE+MASK,len(table))!=self.grid_table:
                            raise StorageError('Scrolling grid table changed externally.')
                        self.grid_table = table
                        put(request,ENGINE+MASK,table)
                        frame = frame[:1001]+pixels
                    if not self.upload(request,image,bank,frame):
                        return
                    owner = memory(request,BASE,SIZE)
                    check_owner(owner,image)
                    if owner[8] != 1:
                        raise StorageError('Display watchdog expired during transfer.')
                    if not self.running():
                        return
                    if self.pattern != target:
                        # An obsolete upload was never exposed. Reuse the same back buffer.
                        continue
                    border = frame[0]
                    command = (128 if target in GRIDS else 0) | mode<<5 | bank<<4 | border
                    write_memory(request,BASE+12,bytes([command]),'display frame switch')
                    deadline = monotonic() + 1
                    while self.running():
                        ack = memory(request,BASE,SIZE)
                        check_owner(ack,image)
                        if ack[21]:
                            if target==11:
                                raise StorageError('Gray card unavailable · Exact RGB palette could not be verified.')
                            raise StorageError('Palette verification failed. Check recovery before retrying.')
                        if ack[8] != 1:
                            raise StorageError('Display watchdog expired during frame switch.')
                        if ack[15] == command:
                            if ack[23] != 48*mode or bool(ack[20]) != bool(mode):
                                raise StorageError('Palette switch was not confirmed.')
                            break
                        if monotonic() >= deadline:
                            raise StorageError('VIC frame switch was not confirmed.')
                        self.stop.wait(.01)
                    else:
                        return
                    # Never recycle the old buffer until the VIC has switched away.
                    if memory(request,0xdd00,1)[0] & 3 != 3-bank:
                        raise StorageError('VIC bank switch could not be verified.')
                    bank ^= 1
                    if target in GRIDS:
                        if not self.upload(request,image,bank,frame[:1001]+shifted):
                            return
                        page = memory(request,BASE,SIZE)
                        check_owner(page,image)
                        if page[8]!=1 or page[15]!=command:
                            raise StorageError('Scrolling grid preparation interrupted.')
                        write_memory(request,BASE+30,b'\x01','animate scrolling grid')
                    current = target
                    fresh = monotonic()
                else:
                    write_memory(request,BASE+self.lease,b'\xff','display watchdog')
                publish(current)
            if monotonic()-fresh > 2:
                raise StorageError('Display sampler stopped responding.')
            self.stop.wait(.25)

    def restore_page(self,request,saved,program):
        check_space(request)
        if self.installed and memory(request,BASE+20,1)[0]:
            # Preserve both native snapshots if firmware stopped answering.
            raise StorageError('Palette restoration unconfirmed. Original RGB retained at $8400 and $8500.')
        changed = []
        for addr,original in self.backups.items():
            current = memory(request,addr,len(original))
            if current == original:
                continue
            if addr==ENGINE and self.installed:
                # Only the two snapshots and the reply field are writable.
                if (current[:1024]==ENGINE_IMAGE[:1024] and
                        current[1328:MASK]==ENGINE_IMAGE[1328:MASK] and
                        current[MASK:] in (ENGINE_IMAGE[MASK:],self.grid_table) and
                        current[1072:1216]==ENGINE_IMAGE[1072:1216] and
                        current[1264:1280]==ENGINE_IMAGE[1264:1280]):
                    self.expected[addr] = current
            if current not in (self.expected.get(addr),self.pending.get(addr)):
                changed.append(f'${addr:04X}')
                continue
            put(request,addr,original)
        super().restore_page(request,saved,program)
        if changed:
            raise StorageError('External RAM changes preserved at ' + ', '.join(changed))
        if video_state(request) != self.video:
            raise StorageError('VIC display settings could not be verified.')
