# SPDX-License-Identifier: CC0-1.0
"""BASIC Workshop PRG verification and native C64U operations."""
from collections import deque
from hashlib import sha256
import re
from threading import Lock
from time import monotonic, sleep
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


class TransientReadError(StorageError):
    """Interrupted or incomplete read-only memory request."""


def memory(request, address, length):
    query = urlencode({'address': f'{address:04x}', 'length': length})
    data = request('GET', '/v1/machine:readmem?' + query, 'BASIC memory read', raw=True)
    if len(data) != length:
        raise TransientReadError('The C64U returned an incomplete BASIC memory read.')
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


def prompt_problem(request, system):
    """Describe the first failed KERNAL prompt check without logging screen contents."""
    cursor = system[0xd6]
    if not 1 <= cursor < 25:
        return f'Cursor row $D6 is {cursor}, expected 1–24.'
    if system[0xc6]:
        return f'Keyboard queue $C6 contains {system[0xc6]} pending byte(s).'
    if system[0xd3]:
        return f'Cursor column $D3 is {system[0xd3]}, expected 0.'
    screen = system[0x288] << 8
    if not 0x0400 <= screen <= 0xf800:
        return f'Invalid screen base ${screen:04X}.'
    rows = memory(request, screen + (cursor - 1) * 40, 80)
    if bytes(byte & 0x7f for byte in rows[:40]).strip(b' ') != b'\x12\x05\x01\x04\x19.':
        return f'READY. missing on screen row {cursor-1} above the cursor.'
    if bytes(byte & 0x7f for byte in rows[40:]).strip(b' '):
        return f'Input row {cursor} contains nonblank screen characters.'
    return None


def at_prompt(request, system):
    return prompt_problem(request, system) is None


def write_memory(request, address, data, service):
    query = urlencode({'address': f'{address:04x}', 'data': data.hex()})
    request('PUT', '/v1/machine:writemem?' + query, service)


def submit_basic_command(request, command, check=None):
    # The KERNAL queue holds ten characters. Wait for each non-final chunk
    # before filling it again, and leave the final command to run on its own.
    for start in range(0, len(command), 10):
        if check:
            check()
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
    if (args.get('confirmReplace') is True or not ready or len(resident) > 4) and args.get('confirmedState') != state:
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


class ImmediateInput:
    """One request per line. Never replay a submitted line after a lost HTTP response."""

    def __init__(self):
        self.lock = Lock()
        self.recent = deque(maxlen=256)
        self.cancelled = deque(maxlen=256)

    def handle(self, request, args):
        token = args.get('id')
        if not isinstance(token, str) or not re.fullmatch(r'[a-f0-9-]{36}', token):
            raise StorageError('Invalid immediate command ID.')
        with self.lock:
            if args['action'] == 'cancel-immediate':
                self.cancelled.append(token)
                return {'cancelled': True}
            if token in self.recent:
                raise StorageError('This command was already submitted. Check the C64 display.')
            self.recent.append(token)

        def check():
            with self.lock:
                if token in self.cancelled:
                    raise StorageError('Queue stopped. Check the C64 display before continuing.')

        return immediate_command(request, args.get('line'), check)


def immediate_line(line):
    if not isinstance(line, str) or not re.fullmatch(r'[ -_a-z]{1,79}', line):
        raise StorageError('Use 1–79 plain C64 keyboard characters per immediate command.')
    line = line.strip().upper()
    if not line or line[0].isdigit():
        raise StorageError('Immediate commands cannot have line numbers.')
    # Reject program replacement commands, including after a colon or THEN.
    statements = re.sub(r'"[^"]*"?', '', line).replace(' ', '')
    if re.search(r'NEW|LOAD|CLR', statements):
        raise StorageError('NEW, LOAD and CLR are unavailable in Immediate Mode.')
    return line.encode('ascii')


def screen_rows(request, system):
    data = memory(request, system[0x288] << 8, 1000)
    # Standard C64 screen codes, ignoring the reverse-video cursor.
    text = ''.join(chr(code + 64 if code < 32 else code) if code < 64 else '�'
                   for code in (byte & 127 for byte in data))
    return [text[i:i + 40] for i in range(0, 1000, 40)]


def immediate_result(command, rows, cursor):
    """Only attribute output immediately below the echoed command to this request."""
    body = [row.rstrip() for row in rows[:cursor - 1]]
    while body and not body[-1]:
        body.pop()
    if body and (re.match(r'^\?.* ERROR(?: IN \d+)?$', body[-1]) or body[-1].startswith('BREAK')):
        raise StorageError('BASIC stopped: ' + body[-1])
    if not command.startswith(('PRINT', '?')) or ':' in command or ';' in command:
        return None
    echo = [command[i:i + 40].rstrip() for i in range(0, len(command), 40)]
    if len(body) < len(echo) + 1 or body[-len(echo)-1:-1] != echo:
        return None
    value = body[-1].strip()
    if not value or '�' in value or len(body[-1]) >= 40:
        return None
    return value


def immediate_command(request, line, check):
    command = immediate_line(line)
    check()
    system, resident = basic_memory(request)
    if resident is None or not at_prompt(request, system):
        raise StorageError('Leave BASIC at READY. with a blank input line before sending.')
    screen = system[0x288]
    # Type via the KERNAL queue. Verify the echo before committing with a single RETURN.
    check()
    submit_basic_command(request, command, check)
    deadline = monotonic() + 3
    while monotonic() < deadline:
        check()
        state = memory(request, 0, 0x400)
        if not state[0xc6] and state[0x288] == screen and state[0xd3] == len(command):
            start = state[0xd6] - len(command) // 40
            if 0 <= start <= state[0xd6] < 25:
                rows = screen_rows(request, state)
                typed = ''.join(rows[start:state[0xd6] + 1]).rstrip()
                if typed == command.decode('ascii'):
                    break
        sleep(.05)
    else:
        raise StorageError('Could not verify the typed line. No RETURN sent. Check the C64 display.')
    check()
    submit_basic_command(request, b'\r')
    deadline = monotonic() + 10
    while monotonic() < deadline:
        check()
        sleep(.06)
        state = memory(request, 0, 0x400)
        if state[0x288] != screen or not at_prompt(request, state):
            continue
        rows = screen_rows(request, state)
        cursor = state[0xd6]
        if rows[cursor - 1].strip() != 'READY.' or rows[cursor].strip():
            continue
        output = immediate_result(command.decode('ascii'), rows, cursor)
        return {'output': output}
    raise StorageError('Timed out waiting for BASIC READY. Check the C64 display. The command was not retried.')
