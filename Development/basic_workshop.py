# SPDX-License-Identifier: CC0-1.0
"""BASIC Workshop PRG verification and native C64U operations."""
from hashlib import sha256
from time import sleep
from urllib.parse import urlencode

from live_fs import StorageError

START, LIMIT = 0x0801, 0xA000
INVALID = 'This file is not a valid Commodore BASIC V2 program.'


def program_bytes(values):
    if not isinstance(values, list) or not 4 <= len(values) <= LIMIT - START + 2:
        raise StorageError(INVALID)
    if any(type(value) is not int or not 0 <= value <= 255 for value in values):
        raise StorageError(INVALID)
    prg = bytes(values)
    validate_program(prg)
    return prg


def validate_program(prg):
    if not 4 <= len(prg) <= LIMIT - START + 2 or prg[:2] != b'\x01\x08':
        raise StorageError(INVALID)
    offset, previous = 2, -1
    while offset + 2 <= len(prg):
        pointer = int.from_bytes(prg[offset:offset + 2], 'little')
        if not pointer and offset + 2 == len(prg):
            return
        end = pointer - START + 2
        number = int.from_bytes(prg[offset + 2:offset + 4], 'little')
        if (not 0 < end - offset - 5 <= 250 or end > len(prg) - 2 or
                not previous < number <= 63999 or prg[end - 1] or 0 in prg[offset + 4:end - 1]):
            break
        quoted = literal_data = False
        for byte in prg[offset + 4:end - 1]:
            if not quoted and not literal_data and byte == 0x8f:
                break
            if byte == 0x22:
                quoted = not quoted
            elif not quoted:
                if byte == 0x3a:
                    literal_data = False
                elif byte == 0x83:
                    literal_data = True
                elif not literal_data and 0xcc <= byte < 0xff:
                    raise StorageError(INVALID)
        offset, previous = end, number
    raise StorageError(INVALID)


def memory(request, address, length):
    query = urlencode({'address': f'{address:04x}', 'length': length})
    data = request('GET', '/v1/machine:readmem?' + query, 'BASIC memory read', raw=True)
    if len(data) != length:
        raise StorageError('The C64U returned an incomplete BASIC memory read.')
    return data


def basic_memory(request):
    # BASIC's text and variable pointers plus KERNAL cursor, input count and IRQ vector.
    system = memory(request, 0, 0x400)
    start = int.from_bytes(system[0x2b:0x2d], 'little')
    end = int.from_bytes(system[0x2d:0x2f], 'little')
    if start != START or not start + 2 <= end <= LIMIT:
        return system, None
    prg = b'\x01\x08' + memory(request, start, end - start)
    try:
        validate_program(prg)
    except StorageError:
        return system, None
    return system, prg


def at_prompt(request, system):
    cursor = system[0xd6]
    if not 1 <= cursor < 25 or system[0xc6] or system[0xd3]:
        return False
    screen = int.from_bytes(system[0x288:0x289], 'little') << 8
    if not 0x0400 <= screen <= 0xf800:
        return False
    rows = memory(request, screen + (cursor - 1) * 40, 80)
    return (bytes(byte & 0x7f for byte in rows[:40]).strip(b' ') == b'\x12\x05\x01\x04\x19.' and
            not bytes(byte & 0x7f for byte in rows[40:]).strip(b' '))


def write_memory(request, address, data, service):
    query = urlencode({'address': f'{address:04x}', 'data': data.hex()})
    request('PUT', '/v1/machine:writemem?' + query, service)


def submit_basic_command(request, command):
    # The KERNAL queue holds ten characters. Wait for each non-final chunk
    # before filling it again, and leave the final command to run on its own.
    for start in range(0, len(command), 10):
        chunk = command[start:start + 10]
        write_memory(request, 0x0277, chunk, 'BASIC keyboard buffer')
        write_memory(request, 0x00c6, bytes((len(chunk),)), 'BASIC keyboard input')
        if start + len(chunk) == len(command):
            return
        for _ in range(20):
            if memory(request, 0x00c6, 1) == b'\x00':
                break
            sleep(.05)
        else:
            raise StorageError('The C64 did not accept the BASIC screen command.')


def clean_ready_screen(request, system):
    if not at_prompt(request, system):
        return False
    screen = memory(request, system[0x288] << 8, 1000)
    rows = (bytes(byte & 0x7f for byte in screen[i:i + 40]).strip(b' ')
            for i in range(0, len(screen), 40))
    return [row for row in rows if row] == [b'\x12\x05\x01\x04\x19.']


def machine_command(request, args):
    action = args.get('action')
    if action == 'stop':
        endpoint = '/v1/machine:input'
        keyboard = request('GET', endpoint, 'keyboard input').get('keyboard', {})
        if 'run_stop' in keyboard.get('inputs', []):
            return {'message': 'RUN/STOP is already held.'}
        event = {'kind': 'keyboard', 'inputs': ['run_stop'], 'transition': 'press'}
        try:
            request('POST', endpoint, 'RUN/STOP key press', json_body={'events': [event]})
            # Hold across several C64 keyboard scans on firmware where a tap is too brief.
            sleep(.25)
        finally:
            request('POST', endpoint, 'RUN/STOP key release',
                    json_body={'events': [{**event, 'transition': 'release'}]})
        return {'message': 'RUN/STOP sent.'}
    if action not in ('load', 'load-run', 'run'):
        raise StorageError('Select a supported BASIC Workshop operation.')
    system, resident = basic_memory(request)
    ready = resident is not None and at_prompt(request, system)
    if action == 'run':
        if not ready or len(resident) == 4:
            raise StorageError('Load a BASIC program and leave the C64 at a clear READY prompt before using Run.')
        # The KERNAL buffer is consumed as normal BASIC input once the count is set.
        request('PUT', '/v1/machine:writemem?address=0277&data=52554e0d', 'BASIC keyboard buffer')
        request('PUT', '/v1/machine:writemem?address=00c6&data=04', 'BASIC RUN command')
        return {'message': 'RUN sent to BASIC.'}
    prg = program_bytes(args.get('bytes'))
    state = sha256(resident or b'').hexdigest() + (':ready' if ready else ':active')
    if (not ready or len(resident) > 4) and args.get('confirmedState') != state:
        return {'confirm': state}
    border, background = (color & 0x0f for color in memory(request, 0xd020, 2))
    text_color = system[0x286] & 0x0f
    lowercase = bool(memory(request, 0xd018, 1)[0] & 0x02)
    request('POST', '/v1/runners:load_prg', 'BASIC program loader', body=prg)
    for _ in range(20):
        loaded_system, loaded = basic_memory(request)
        if loaded == prg and at_prompt(request, loaded_system):
            break
        sleep(.15)
    else:
        raise StorageError('The C64U did not confirm the loaded program at the BASIC READY prompt.')

    write_memory(request, 0xd020, bytes((border, background)), 'C64 screen colors')
    write_memory(request, 0x0286, bytes((text_color,)), 'C64 text color')
    character_mode = 14 if lowercase else 142
    command = f'?CHR$({character_mode});CHR$(147);'.encode('ascii')
    if action == 'load-run':
        # Clearing and RUN are in the same direct-mode statement. Nothing writes
        # to the screen after RUN, so the loaded program owns its own display.
        submit_basic_command(request, command + b':RUN\r')
        return {'message': 'Program loaded and started.'}

    submit_basic_command(request, command + b'\r')
    for _ in range(20):
        if clean_ready_screen(request, memory(request, 0, 0x400)):
            return {'message': 'Program loaded into BASIC memory.'}
        sleep(.15)
    raise StorageError('The program loaded, but the C64 did not return to a clean BASIC READY prompt.')
