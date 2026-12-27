# SPDX-License-Identifier: CC0-1.0
"""Exclusive, leased BASIC SYS session for the paddle and keyboard samplers."""
from functools import partial
from http.client import HTTPException
import logging
from pathlib import Path
from secrets import token_bytes
from threading import Event
from time import monotonic, sleep

from basic_workshop import (TransientReadError, LIMIT, START, at_prompt, basic_memory, memory, prompt_problem,
                            submit_basic_command, write_memory)
from live_fs import StorageError

BASE = 0x9000
SIZE = 256
CODE = Path(__file__).with_name('paddle-sampler.bin').read_bytes()
SYS = b'SYS36896\r'


def ready(request):
    system, program = basic_memory(request)

    def pointer(offset):
        return int.from_bytes(system[offset:offset + 2], 'little')

    def reject(reason):
        logging.warning('Hardware test preflight: %s', reason)
        raise StorageError(f'{reason} Leave standard BASIC at READY with an empty input line and release all keys.')

    if pointer(0x2b) != START:
        reject(f'BASIC start $2B is ${pointer(0x2b):04X}, expected ${START:04X}.')
    if not START + 2 <= pointer(0x2d) <= LIMIT:
        reject(f'BASIC variable start $2D is out of range (${pointer(0x2d):04X}).')
    if program is None:
        reject(f'BASIC V2 program validation failed at ${START:04X}–${pointer(0x2d)-1:04X}.')
    if system[0x288] != 4:
        reject(f'Screen base $0288 is ${system[0x288]:02X}00, expected $0400.')
    if pointer(0x314) != 0xea31:
        reject(f'IRQ vector $0314 is ${pointer(0x314):04X}, expected $EA31.')
    problem = prompt_problem(request, system)
    if problem:
        reject(problem)
    if not (pointer(0x2d) <= pointer(0x2f) <= pointer(0x31) <= BASE and
            BASE + SIZE <= pointer(0x33) <= pointer(0x37) <= 0xa000):
        values = ', '.join(f'${i:02X}=${pointer(i):04X}' for i in (0x2d,0x2f,0x31,0x33,0x37))
        reject(f'Cannot verify free BASIC RAM at $9000–$90FF ({values}).')
    return program


def check_cia(request):
    validate_cia(memory(request, 0xdc00, 4))


def validate_cia(cia):
    if cia[2:] != b'\xff\x00':
        raise StorageError(f'CIA 1 directions $DC02/$DC03 are ${cia[2]:02X}/${cia[3]:02X}, '
                           'expected $FF/$00. Return to standard BASIC.')
    if (cia[0] & cia[1] & 31) != 31:
        raise StorageError(f'CIA 1 inputs active ($DC00=${cia[0]:02X}, $DC01=${cia[1]:02X}). '
                           'Release all controls and return to standard BASIC.')


def put_page(request, data):
    request('POST', '/v1/machine:writemem?address=9000', 'hardware test scratch RAM', body=data)
    if memory(request, BASE, SIZE) != data:
        raise StorageError('Could not verify hardware test scratch RAM.')


def check_owner(page, image):
    if page[:8] != image[:8] or page[32:] != image[32:]:
        raise StorageError('Sampler memory changed. No further writes attempted.')


class NativeTest:
    check_inputs = staticmethod(check_cia)
    browser_timeout = 4
    initial_lease = 255
    initial_wave = b''


    # Bytes 0–9 hold session, state and sequence. Each image places its
    # commit byte immediately after the data, then the lease and stop bytes.
    def __init__(self, token):
        self.lease = self.commit + 1
        self.cancel = self.commit + 2
        self.token = token
        self.stop = Event()
        self.deadline = monotonic() + self.browser_timeout

    def renew(self):
        now = monotonic()
        if self.stop.is_set() or now >= self.deadline:
            return False
        self.deadline = now + self.browser_timeout
        return True

    def running(self):
        if self.stop.is_set():
            return False
        now = monotonic()
        if now >= self.deadline:
            raise StorageError(f'Hardware tester lost contact with the browser. '
                               f'No renewal for {now - self.deadline + self.browser_timeout:.1f}s.')
        return True

    def run(self, request, publish):
        program = ready(request)
        self.check_inputs(request)
        self.vectors = memory(request, 0x314, 6)
        saved = memory(request, BASE, SIZE)
        image = bytearray(SIZE)
        image[:8] = token_bytes(8)
        image[self.lease] = self.initial_lease
        image[16:16+len(self.initial_wave)] = self.initial_wave
        image[32:32+len(self.code)] = self.code
        if not self.running():
            return
        launched = False
        failure = None
        try:
            put_page(request, bytes(image))
            if not self.running():
                return
            if ready(request) != program:
                raise StorageError('BASIC changed before starting the test.')
            if not self.running():
                return
            launched = True
            submit_basic_command(request, SYS)
            self.collect(request, image, publish)
        except (StorageError, OSError, HTTPException) as error:
            failure = error
            raise
        finally:
            try:
                self.restore(request, image, saved, launched, program)
            except (StorageError, OSError, HTTPException) as error:
                original = f' Initial interruption: {failure}' if failure else ''
                raise StorageError('Recovery not confirmed. Wait for READY before continuing. '
                                   'Scratch RAM may still contain the sampler. ' + str(error) + original) from error

    def read_sample(self, request, fresh):
        # Retry only reads of the sample page. A write with a missing reply
        # might already have taken effect and must never be replayed.
        for attempt in range(1, 4):
            try:
                read = request
                if attempt > 1:
                    remaining = min(fresh + 2, self.deadline) - monotonic()
                    if remaining <= 0:
                        raise StorageError('No fresh sample within the recovery window.')
                    read = partial(request, timeout=min(1.5, remaining))
                return memory(read, BASE, SIZE)
            except (StorageError, OSError, HTTPException) as error:
                cause = error.__cause__ or error
                if not isinstance(cause, (OSError, HTTPException, TransientReadError)):
                    raise
                age = monotonic() - fresh
                reason = f'{type(cause).__name__}: {cause}'
                logging.warning('%s read $9000 attempt=%d sample_age=%.3fs %s',
                                type(self).__name__, attempt, age, reason)
                if not self.running():
                    return None
                if attempt == 3 or age + .05 >= 2:
                    raise StorageError(f'Sampler read failed after {attempt} attempt(s). {reason}') from error
                if self.stop.wait(.05) or not self.running():
                    return None

    def collect(self, request, image, publish):
        last = 0
        started = fresh = heartbeat = monotonic()
        page = None
        phase = 'sample read'
        try:
            while self.running():
                phase = 'sample read'
                sample = self.read_sample(request, fresh)
                if sample is None or not self.running():
                    return
                check_owner(sample, image)
                page = sample
                now = monotonic()
                state = page[8]
                if state == 2 and not page[self.lease] and not page[self.cancel]:
                    raise StorageError(f'Native watchdog expired. Last refresh {now-heartbeat:.2f}s ago.')
                if state == 3:
                    raise StorageError('Sampler raster wait timed out. Check the C64 display.')
                if state == 4:
                    raise StorageError('Sampler refused startup. Check CIA 1 directions and release controls.')
                if state not in (0, 1):
                    raise StorageError(f'Unexpected sampler exit (state {state}, stop {page[self.cancel]}).')
                if now - fresh > 2:
                    reason = 'Sampler did not start' if state == 0 else 'No fresh coherent sample'
                    raise StorageError(f'{reason} for {now-fresh:.2f}s.')
                if state == 1 and page[9] == page[self.commit] and page[9] != last:
                    last = page[9]
                    fresh = now
                    if now - heartbeat >= .5 and self.running():
                        phase = 'watchdog refresh'
                        write_memory(request, BASE + self.lease, b'\xff', 'sampler watchdog')
                        heartbeat = now
                    phase = 'browser stream'
                    publish(list(page[10:self.commit]))
                self.stop.wait(.025)
        except (StorageError, OSError, HTTPException) as error:
            now = monotonic()
            status = ('no verified sample' if page is None else
                      f'state={page[8]} sequence={page[9]}/{page[self.commit]} '
                      f'lease={page[self.lease]} stop={page[self.cancel]}')
            cause = error.__cause__ or error
            logging.warning('%s interrupted during %s: %s (%s: %s) elapsed=%.3fs '
                            'sample_age=%.3fs refresh_age=%.3fs browser_remaining=%.3fs %s',
                            type(self).__name__, phase, error, type(cause).__name__, cause,
                            now-started, now-fresh, now-heartbeat, self.deadline-now, status)
            if phase == 'watchdog refresh':
                raise StorageError(f'Watchdog refresh failed. {type(cause).__name__}: {cause}') from error
            raise

    def restore(self, device, image, saved, launched, program):
        deadline = monotonic() + 3.5

        def request(method, path, service, **kwargs):
            # A lost reply can also occur during verification after put_page.
            # Retry only an interrupted read, never replay a write or bypass
            # the sampler ownership, program, or READY checks.
            if method != 'GET':
                return device(method, path, service, **kwargs)
            for attempt in range(2):
                try:
                    return device(method, path, service, **kwargs)
                except (StorageError, OSError, HTTPException) as error:
                    cause = error.__cause__ or error
                    if not isinstance(cause, (OSError, HTTPException)):
                        raise
                    if attempt or monotonic() + .1 >= deadline:
                        address = path.partition('address=')[2].split('&')[0]
                        raise StorageError(f'{error} Read at ${address} failed on attempt {attempt+1} '
                                           f'({type(cause).__name__}: {cause}).') from error
                    sleep(.1)

        stopping = False
        while monotonic() < deadline:
            page = memory(request, BASE, SIZE)
            if not launched and page == saved:
                return
            check_owner(page, image)
            state = page[8]
            if not launched or state in (2, 3, 4):
                # Wait for SYS to return before replacing even the final RTS.
                system, current = basic_memory(request)
                if current == program and at_prompt(request, system):
                    if ready(request) != program:
                        raise StorageError('The BASIC program changed during recovery.')
                    final = memory(request, BASE, SIZE)
                    check_owner(final, image)
                    if final[8] != state:
                        raise StorageError('Sampler state changed during recovery.')
                    if memory(request, 0x314, 6) != self.vectors:
                        raise StorageError('Interrupt vector changed. Sampler RAM retained.')
                    self.restore_page(request, saved, program)
                    # Port pins can reflect held inputs and normal KERNAL scans.
                    # Compare direction registers, never force live pin values.
                    if memory(request, 0xdc02, 2) != b'\xff\x00':
                        raise StorageError('CIA 1 directions changed. Check BASIC before retesting.')
                    return
            elif state == 1 and not stopping:
                write_memory(request, BASE + self.cancel, b'\x01', 'sampler stop')
                stopping = True
            sleep(.05)
        raise StorageError('No verified return to BASIC.')

    def restore_page(self, request, saved, program):
        put_page(request, saved)


class JoystickTest(NativeTest):
    code = Path(__file__).with_name('joystick-sampler.bin').read_bytes()
    commit = 12


class PaddleTest(NativeTest):
    code = CODE
    commit = 16


class KeyboardTest(NativeTest):
    code = Path(__file__).with_name('keyboard-sampler.bin').read_bytes()
    commit = 18



class MouseTest(NativeTest):
    commit = 17

    def __init__(self, token, args):
        super().__init__(token)
        port, mode, source = (args.get(key) for key in ('port', 'mode', 'connection'))
        if (type(port) is not int or port not in (1, 2) or mode not in ('1351', 'joystick')
                or source not in ('usb', 'nine') or source == 'usb' and (mode != '1351' or port != 1)):
            raise StorageError('Invalid mouse connection, mode or port.')
        self.code = Path(__file__).with_name(f'mouse-{mode}-{port}.bin').read_bytes()
        if not 0 < len(self.code) <= SIZE - 32:
            raise StorageError('Invalid mouse sampler size.')
