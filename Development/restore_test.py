# SPDX-License-Identifier: CC0-1.0
"""Experimental, exclusive observation of one prompted NMI. Never grants key credit."""
from http.client import HTTPException
import logging
from pathlib import Path
from time import monotonic, sleep

from basic_workshop import memory, write_memory
from live_fs import StorageError
from paddle_test import BASE, SIZE, NativeTest, check_owner, put_page, ready

VECTOR = 0x0318
STOCK = b'\x47\xfe'
OBSERVER = b'\x47\x90'


class RestoreTest(NativeTest):
    code = Path(__file__).with_name('restore-nmi.bin').read_bytes()
    commit = 12  # lease and cancellation follow the saved two-byte vector

    @staticmethod
    def address(value):
        return f'${int.from_bytes(value, "little"):04X}' if value else 'unread'

    def trace(self, event, page=None):
        now = monotonic()
        fields = (f'{event} elapsed={now-self.started:.3f}s heartbeat={self.renewals} '
                  f'since_refresh={now-self.refresh:.3f}s slowest_io={self.slowest:.3f}s')
        if page is not None:
            state = page[8]
            fields += (f' state={state} lease={page[13]} ticks={page[16]} stop={page[14]} '
                       f'stall={page[15]} saved={self.address(page[11:13])} '
                       f'NMI={page[9]} CIA2={page[10]}')
            if state >= 2:
                fields += (f' before_cleanup={self.address(page[19:21])}'
                           f' exit_vector={self.address(page[17:19])}')
        logging.warning('RESTORE %s', fields)
        return fields

    def run(self, device, publish):
        self.started = self.refresh = monotonic()
        self.renewals = 0
        self.slowest = 0
        self.verified = False
        self.failure = ''
        self.terminal = None

        def request(method, path, service, **kwargs):
            start = monotonic()
            try:
                return device(method, path, service, **kwargs)
            except (StorageError, OSError) as error:
                self.trace(f'{service} failed ({error.__cause__ or error})')
                raise
            finally:
                duration = monotonic() - start
                self.slowest = max(duration, self.slowest)
                if duration >= .2:
                    self.trace(f'slow {service} duration={duration:.3f}s')

        self.original = memory(request, VECTOR, 2)
        self.trace(f'preflight expected=$FE47 actual={self.address(self.original)}')
        if self.original != STOCK:
            raise StorageError(f'RESTORE requires the stock NMI vector at $FE47. '
                               f'Found {self.address(self.original)}.')
        if memory(request, 0x02a1, 1) != b'\0' or memory(request, 0x8004, 5) == b'\xc3\xc2\xcd80':
            raise StorageError('RESTORE requires idle BASIC without RS-232 or a cartridge.')
        try:
            super().run(request, publish)
        except StorageError as error:
            recovery = 'BASIC, scratch RAM and original NMI vector verified.' if self.verified else ''
            self.trace(f'failed: {error} cleanup_verified={self.verified}')
            detail = ' '.join(part for part in (str(error), self.failure, recovery) if part)
            raise StorageError(detail) from error
        return self.verified

    def record_exit(self, page):
        if self.terminal is not None:
            return
        self.terminal = page[8]
        reason = {2: 'stop requested' if page[14] else 'unexpected stop',
                  3: 'raster wait limit' if page[15] else 'watchdog lease expired',
                  4: 'installation refused', 5: 'NMI vector ownership changed'}.get(
                      self.terminal, 'unexpected observer state')
        self.failure = self.trace(f'{reason} expected_active=$9047 expected_exit=$FE47', page)

    def collect(self, request, image, publish):
        started = self.refresh = monotonic()
        active = None
        prompted = False
        while self.running():
            page = memory(request, BASE, SIZE)
            check_owner(page, image)
            now = monotonic()
            state = page[8]
            if state >= 2:
                self.record_exit(page)
            if state == 0:
                if now - started > 2:
                    raise StorageError('NMI observer did not start.')
            elif state == 4:
                raise StorageError('Observer refused the memory mapping, RS-232 state or KERNAL dispatch.')
            elif state != 1:
                if state == 3:
                    raise StorageError('VIC raster wait exceeded 65,536 polls.' if page[15] else
                                       'NMI observer watchdog expired.')
                if state == 5:
                    raise StorageError('NMI vector ownership changed.')
                raise StorageError(f'NMI observer stopped unexpectedly (state {state}).')
            else:
                if active is None:
                    actual = memory(request, VECTOR, 2)
                    self.trace(f'installation expected=$9047 actual={self.address(actual)}', page)
                    if page[11:13] != self.original or actual != OBSERVER:
                        raise StorageError(f'NMI installation expected $9047, found {self.address(actual)}. '
                                           f'Saved vector {self.address(page[11:13])}, expected $FE47.')
                    # Include the separate vector read in the renewal decision.
                    now = active = monotonic()
                if now - self.refresh >= .45 and self.running():
                    write_memory(request, BASE + self.lease, b'\xff', 'NMI observer watchdog')
                    self.renewals += 1
                    self.trace('heartbeat acknowledged (pre-write sample)', page)
                    self.refresh = now
                # Reject unsolicited edges during the initial quiet period.
                unknown, cia = page[9:11]
                if cia or unknown:
                    event = 'candidate' if prompted and unknown == 1 and not cia else 'ambiguous'
                    publish({'event': event, 'unknown': unknown, 'cia': cia})
                    return
                if now - active >= 12:
                    publish({'event': 'timeout'})
                    return
                prompted = now - active >= .35
                publish({'event': 'prompt' if prompted else 'settling'})
            self.stop.wait(.05)

    def restore(self, device, image, saved, launched, program):
        # The observer can expire autonomously during a brief network outage.
        # Retry only reads. Never replay SYS, stop, or a scratch-page write.
        until = monotonic() + 3.0

        def request(method, path, service, **kwargs):
            if method != 'GET':
                return device(method, path, service, **kwargs)
            while True:
                try:
                    data = device(method, path, service, **kwargs)
                except (StorageError, OSError) as error:
                    if (not isinstance(error.__cause__ or error, (OSError, HTTPException))
                            or monotonic() >= until):
                        raise
                    sleep(.1)
                    continue
                if len(data) == SIZE and data[:8] == image[:8] and data[8] >= 2:
                    self.record_exit(data)
                    if data[8] == 5:
                        raise StorageError('NMI vector ownership changed. Observer RAM left intact.')
                return data

        super().restore(request, image, saved, launched, program)

    def restore_page(self, request, saved, program):
        # Never remove code that may still be reachable via the NMI vector.
        actual = memory(request, VECTOR, 2)
        self.trace(f'pre-restore expected=$FE47 actual={self.address(actual)}')
        if actual != self.original:
            raise StorageError('NMI vector changed. Observer RAM left intact.')
        put_page(request, saved)
        actual = memory(request, VECTOR, 2)
        matches = ready(request) == program
        self.trace(f'readback expected=$FE47 actual={self.address(actual)} RAM=verified BASIC={matches}')
        if actual != self.original or not matches:
            raise StorageError('Final NMI vector or BASIC program verification failed.')
        self.verified = True
