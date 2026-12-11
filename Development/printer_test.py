# SPDX-License-Identifier: CC0-1.0
"""Test data and C64 IEC sender for the Ultimate virtual printer."""
from itertools import groupby
from struct import pack

from live_fs import StorageError


PNG_FORMATS = ('PNG B&W', 'PNG COLOR')
TEXT_FORMATS = ('ASCII', 'RAW')
PRINTER_BUFFER = 256
SCREEN_COLOR_REGISTERS = (53280, 53281, 646)
EMULATIONS = ('Commodore MPS', 'Epson FX-80/JX-80', 'IBM Graphics Printer', 'IBM Proprinter')

# The native raster is 1,984 pixels wide with 32-pixel side margins.
PRINTABLE_WIDTH = 1920
PICA_WIDTH = 24
BITMAP_DOT_WIDTH = 4
BITMAP_DOT_HEIGHT = 3
BAND_HEIGHT = 7
# Three columns and four rows make each picture pixel 12×12 raster pixels
# at the native 4×3 dot pitch.
PICTURE_X_SCALE = BITMAP_DOT_HEIGHT
PICTURE_Y_SCALE = BITMAP_DOT_WIDTH
CYAN, MAGENTA, YELLOW, BLACK = 1, 2, 4, 8
VIOLET = CYAN | MAGENTA
ORANGE = MAGENTA | YELLOW
GREEN = CYAN | YELLOW
LIGHT = 16

# Ordered dither for readable monochrome fills at the native pin resolution.
DITHER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
MONO_DENSITY = {0: 0, LIGHT: 2, YELLOW: 4, CYAN: 7, ORANGE: 8,
                MAGENTA: 9, GREEN: 10, VIOLET: 12, BLACK: 16}


def mountain_scene():
    """A framed alpine lake, drawn in native printer ink combinations."""
    width, height = 62, 29
    canvas = [[LIGHT] * width for _ in range(height)]

    def fill(ink, *vertices):
        sides = tuple(zip(vertices, vertices[1:] + vertices[:1]))
        for y in range(min(y for _, y in vertices), max(y for _, y in vertices)):
            scanline = y + 0.5
            edges = sorted(
                x1 + (scanline - y1) * (x2 - x1) / (y2 - y1)
                for (x1, y1), (x2, y2) in sides
                if min(y1, y2) <= scanline < max(y1, y2)
            )
            for start, end in zip(edges[::2], edges[1::2]):
                left, right = int(start + 0.5), int(end + 0.5)
                canvas[y][left:right] = [ink] * (right - left)

    # A round sun against a pale sky makes the aspect ratio easy to judge.
    for y in range(2, 12):
        for x in range(46, 56):
            distance = (x - 50.5) ** 2 + (y - 6.5) ** 2
            if distance < 22:
                canvas[y][x] = ORANGE if distance >= 13 else YELLOW
    fill(0, (4, 6), (10, 6), (12, 4), (16, 4), (18, 7), (4, 7))

    # Violet distant range, then a sharply outlined mountain with snow and shade.
    fill(VIOLET, (1, 20), (12, 13), (16, 15), (44, 9), (60, 21))
    fill(0, (40, 13), (44, 9), (49, 13), (46, 12), (44, 14), (42, 12))
    fill(BLACK, (3, 21), (23, 4), (31, 12), (34, 11), (46, 21))
    fill(VIOLET, (6, 20), (23, 6), (30, 14), (34, 13), (42, 20))
    fill(CYAN, (6, 20), (23, 6), (22, 13), (26, 15), (23, 20))
    fill(0, (15, 13), (23, 6), (29, 13), (25, 12), (23, 15), (21, 12))
    fill(BLACK, (24, 16), (27, 14), (30, 15), (28, 16), (27, 15))

    # Lake reflections, two grassy banks and silhouetted pine boughs.
    fill(CYAN, (1, 20), (61, 20), (61, 28), (1, 28))
    fill(LIGHT, (21, 22), (49, 22), (42, 23), (22, 23))
    fill(VIOLET, (31, 25), (52, 25), (51, 26), (28, 26))
    fill(GREEN, (1, 21), (14, 21), (26, 25), (35, 28), (1, 28))
    fill(GREEN, (61, 20), (53, 20), (45, 23), (55, 24), (61, 27))
    fill(ORANGE, (1, 27), (15, 25), (28, 28), (1, 28))
    for x, y in ((8, 16), (15, 19), (56, 14)):
        fill(BLACK, (x, y), (x + 2, y + 4), (x + 1, y + 4),
             (x + 3, y + 7), (x + 1, y + 7), (x + 1, y + 8),
             (x - 1, y + 8), (x - 1, y + 7), (x - 3, y + 7),
             (x - 1, y + 4), (x - 2, y + 4))

    canvas[0], canvas[-1] = [BLACK] * width, [BLACK] * width
    for row in canvas:
        row[0] = row[-1] = BLACK
    return canvas


def picture_commands(emulation, color, newline):
    mps = emulation == 'Commodore MPS'
    carriage_return = b'\x8d' if mps else b'\r'
    inks = ((CYAN, 2, b'c'), (MAGENTA, 1, b'm'), (YELLOW, 4, b'y'), (BLACK, 0, b'b'))
    if not color:
        inks = inks[-1:]
    picture = mountain_scene()
    width = PICTURE_X_SCALE * len(picture[0])
    native_height = PICTURE_Y_SCALE * len(picture)
    height = round(native_height * 1.30)
    # Stretch the enclosed scene while keeping the top and bottom frame at
    # their original four native dot rows. Side borders keep their X scale.
    border = PICTURE_Y_SCALE
    interior_height = height - 2 * border
    left_margin = (PRINTABLE_WIDTH // BITMAP_DOT_WIDTH - width) // 2
    spaces, remaining = divmod(left_margin, PICA_WIDTH // BITMAP_DOT_WIDTH)
    data = bytearray()

    def covered(x, y, mask):
        if y >= height:
            return False
        if y < border:
            row = 0
        elif y >= height - border:
            row = len(picture) - 1
        else:
            row = 1 + (y - border) * (len(picture) - 2) // interior_height
        pixel = picture[row][x // PICTURE_X_SCALE]
        if color:
            return bool(pixel & mask) or (pixel == LIGHT and mask == CYAN and DITHER[y % 4][x % 4] < 2)
        return DITHER[y % 4][x % 4] < MONO_DENSITY[pixel]

    for top in range(0, height, BAND_HEIGHT):
        for mask, ink, code in inks:
            columns = [sum(1 << row for row in range(BAND_HEIGHT) if covered(x, top + row, mask))
                       for x in range(width)]
            while columns and not columns[-1]:
                columns.pop()
            if columns:
                if color:
                    data.extend(ink_command(emulation, ink, code))
                if mps:
                    data.extend(mps_position(left_margin))
                else:
                    data.extend(b' ' * spaces)
                    columns = [0] * remaining + columns
                data.extend(graphic_command(columns, mps))
                # Lay all ink planes down at the same Y position before advancing.
                if color:
                    data.extend(carriage_return)
        data.extend(newline)
    return bytes(data)


def mps_position(column):
    # ESC POS takes an absolute position in units of four raster pixels.
    return b'\x1b\x10' + pack('>H', column)


def graphic_command(columns, mps):
    if mps:
        # MPS puts the first dot in the low bit and uses bit 7 to flag graphics.
        data = bytearray(b'\x08')
        for column, run in groupby(columns):
            count = sum(1 for _ in run)
            value = column | 0x80
            if count > 3:
                data.extend((0x1a, count, value))
            else:
                data.extend(bytes((value,)) * count)
        return bytes(data) + b'\x0f'
    # ESC K uses the most significant bit for the first dot.
    pixels = bytes(sum(0x80 >> y for y in range(BAND_HEIGHT) if column & (1 << y)) for column in columns)
    return b'\x1bK' + pack('<H', len(columns)) + pixels


def ink_command(emulation, ink, proprinter):
    if emulation == 'IBM Proprinter':
        return b'\x1b' + proprinter
    return b'\x1br' + bytes((ink,))


def test_data(emulation, output):
    if emulation not in EMULATIONS or output not in PNG_FORMATS + TEXT_FORMATS:
        raise StorageError('The current printer emulation or output format is unsupported.')
    mps = emulation == 'Commodore MPS'
    epson = emulation == 'Epson FX-80/JX-80'
    petscii = mps or output in TEXT_FORMATS
    newline = b'\r' if petscii else b'\n' if epson else b'\r\n'

    def line(text, group_width=None):
        prefix = b''
        if group_width is not None:
            inset = (PRINTABLE_WIDTH - group_width * PICA_WIDTH) // 2
            spaces, remaining = divmod(inset, PICA_WIDTH)
            prefix = b' ' * spaces
            if remaining and output in PNG_FORMATS:
                if mps:
                    prefix = mps_position(inset // BITMAP_DOT_WIDTH)
                else:
                    prefix += graphic_command([0] * (remaining // BITMAP_DOT_WIDTH), mps=False)
        raw = text.encode('ascii')
        if petscii:
            raw = bytes(byte + 0x80 if 65 <= byte <= 90 else byte - 0x20 if 97 <= byte <= 122
                        else 0x7d if byte == ord('|') else byte for byte in raw)
        return prefix + raw + newline

    title_text = '64U Manager - Printer Test'
    title = line(title_text, len(title_text))
    alignment_rule = '+' + '+'.join(['-' * 13] * 3) + '+'
    text_width = len(alignment_rule)
    divider = '-' * text_width
    lines = (
        divider,
        'Uppercase   ABCDEFGHIJKLMNOPQRSTUVWXYZ',
        'Lowercase   abcdefghijklmnopqrstuvwxyz',
        'Numbers     0123456789',
        'Punctuation !?.,:;+-=*/()[]',
        '',
        alignment_rule,
        '|{:<13}|{:^13}|{:>13}|'.format('Left', 'Center', 'Right'),
        '|{:<13}|{:^13}|{:>13}|'.format('123', '456', '789'),
        alignment_rule,
    )
    samples = b''.join(line(text, text_width) if text else newline for text in lines)
    if output in TEXT_FORMATS:
        # These formats append text once the first 256-byte printer buffer fills.
        return title + samples

    if mps:
        quality_on, quality_off = b'\x11\x1f', b'\x9f'
    elif epson:
        quality_on, quality_off = b'\x1bx\x01', b'\x1bx\x00'
    else:
        quality_on = quality_off = b''
    color = output == 'PNG COLOR'
    black = ink_command(emulation, 0, b'b') if color else b''
    # Use the model's native draft/high-quality or emphasis controls.
    data = black + quality_on + b'\x1bE' + title + b'\x1bF' + samples
    spacing_on = b'' if mps else b'\x1b3' + bytes((BAND_HEIGHT * BITMAP_DOT_HEIGHT,))
    spacing_off = b'' if mps else b'\x1bA\x0c\x1b2' if emulation == 'IBM Proprinter' else b'\x1b2'
    heading = 'Mountain Scene'
    data += newline + line(heading, len(heading)) + spacing_on
    data += picture_commands(emulation, color, newline)
    data += spacing_off + black
    # Form feed commits the PNG page on the printer itself.
    data += quality_off + b'\x0c'
    # Deliver the form feed even when it is in the printer's final partial buffer.
    return data + bytes(-len(data) % PRINTER_BUFFER)


# The firmware BASIC loader initializes the standard screen at $0400.
# Use its last rows briefly, so the cleanup can erase the entire PRG and
# the KERNAL screen clear can then erase the cleanup routine itself.
SCREEN_CLEANUP = 0x0780
BASIC_LOAD_ADDRESS = 0x0801


def cleanup_program(end):
    # SEI; erase [BASIC_LOAD_ADDRESS, end) using an advancing STA operand.
    code = bytearray(b'\x78')
    loop = len(code)
    code.extend(b'\xa9\x00\x8d' + pack('<H', BASIC_LOAD_ADDRESS))
    operand = SCREEN_CLEANUP + loop + 3
    low = pack('<H', operand)
    high = pack('<H', operand + 1)
    code.extend(b'\xee' + low + b'\xd0\x03\xee' + high)
    for address, limit in zip((low, high), pack('<H', end)):
        code.extend(b'\xad' + address + b'\xc9' + bytes((limit,)) + b'\xd0')
        code.append((loop - len(code) - 1) & 0xff)
    # BASIC V2 NEW entry (past the syntax test) resets variable and text pointers.
    code.extend(bytes.fromhex('2044a6'))
    # Push BASIC's warm-start address minus one as CHROUT's return address.
    # CHROUT clears this screen-resident routine before returning into BASIC.
    code.extend(bytes.fromhex('38ad02a0e901aaad03a0e900488a48a993584cd2ff'))
    return code


def test_program(device, emulation, output, screen_colors=None, lowercase=False):
    if type(device) is not int or device not in (4, 5):
        raise StorageError('The C64U did not report a supported IEC printer device number.')
    data = test_data(emulation, output)
    # The firmware loader initializes the screen before BASIC starts. Restore
    # the original colors and character mode, then clear before printing.
    lines = []
    if screen_colors is not None:
        lines.append(b':'.join(b'\x97' + f'{address},{color}'.encode('ascii')
                               for address, color in zip(SCREEN_COLOR_REGISTERS, screen_colors)))
    character_mode = b'14' if lowercase else b'142'
    lines.append(b'\x99\xc7(' + character_mode + b');\xc7(147);"PRINTING TEST PAGE..."')
    lines.append(b'\x9e0000')
    load_address = BASIC_LOAD_ADDRESS
    start = load_address + 2 + sum(len(line) + 5 for line in lines)
    lines[-1] = b'\x9e' + str(start).encode('ascii')
    prg = bytearray(pack('<H', load_address))
    next_line = load_address
    for number, line in enumerate(lines, start=1):
        next_line += len(line) + 5
        prg.extend(pack('<HH', next_line, number * 10) + line + b'\x00')
    prg.extend(b'\x00\x00')
    secondary = 7 if emulation == 'Commodore MPS' else 0
    # SETNAM empty, SETLFS logical file 1, OPEN, then CHKOUT.
    code = bytearray((0xa9, 0, 0xa2, 0, 0xa0, 0, 0x20, 0xbd, 0xff,
                      0xa9, 1, 0xa2, device, 0xa0, secondary, 0x20, 0xba, 0xff,
                      0x20, 0xc0, 0xff, 0xb0, 0,
                      0xa2, 1, 0x20, 0xc9, 0xff, 0xb0, 0))
    open_failed = 22
    channel_failed = 29
    loop = len(code)
    # LDA absolute (self-advancing operand), CHROUT, then check both address bytes.
    low = pack('<H', start + loop + 1)
    high = pack('<H', start + loop + 2)
    code.extend(b'\xad\x00\x00\x20\xd2\xff\xee' + low + b'\xd0\x03\xee' + high)
    compare_low = len(code)
    code.extend(b'\xad' + low + b'\xc9\x00\xd0\x00')
    compare_high = len(code)
    code.extend(b'\xad' + high + b'\xc9\x00\xd0\x00')
    for compare in (compare_low, compare_high):
        branch_operand = compare + 6
        code[branch_operand] = (loop - branch_operand - 1) & 0xff
    cleanup = len(code)
    # CLRCHN; CLOSE the only printer channel opened by this program.
    code.extend(bytes.fromhex('20ccffa90120c3ff'))
    for branch in (open_failed, channel_failed):
        code[branch] = cleanup - branch - 1

    # Copy the final cleanup to screen RAM and jump there, past both the BASIC
    # text and this routine. The transfer and data addresses are fixed up below.
    stub_size = len(cleanup_program(0))
    copy = len(code)
    code.extend(b'\xa2' + bytes((stub_size - 1,)) + b'\xbd\x00\x00\x9d'
                + pack('<H', SCREEN_CLEANUP) + b'\xca\x10\xf7\x4c'
                + pack('<H', SCREEN_CLEANUP))
    stub_start = start + len(code)
    data_start = stub_start + stub_size
    program_end = data_start + len(data)
    code[copy + 3:copy + 5] = pack('<H', stub_start)
    code[loop + 1:loop + 3] = pack('<H', data_start)
    code[compare_low + 4], code[compare_high + 4] = pack('<H', program_end)
    return bytes(prg + code + cleanup_program(program_end) + data)
