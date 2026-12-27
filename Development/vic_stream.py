# SPDX-License-Identifier: CC0-1.0
"""Experimental native VIC receiver and loopback browser relay."""
from contextlib import contextmanager, ExitStack
import logging
import sys
from select import select
import socket
from struct import Struct
from threading import Event, Lock, Thread
from time import monotonic, time
from urllib.parse import urlencode

from live_fs import StorageError
from vic_audio import MULTICAST_GROUP, VicAudio, stop_stream
from vic_keyboard import VicKeyboard, valid_token

VIC_WIDTH = 384
CHUNK_LINES = 4
CHUNK_BYTES = VIC_WIDTH * CHUNK_LINES // 2
VIDEO_PORT = 53248
VIC_HEADER = Struct('<HHHHBBH')
# Browser records carry image height and the host timestamp of the first packet.
# A zero-height record is a heartbeat with no payload.
FRAME_HEADER = Struct('!Hd')


class VicFrames:
    def __init__(self):
        self.frame = None
        self.rows = {}
        self.height = 0
        self.received = 0
        self.complete = False

    def push(self, packet, received):
        if len(packet) != VIC_HEADER.size + CHUNK_BYTES:
            return None
        _, frame, line, width, lines, bits, encoding = VIC_HEADER.unpack_from(packet)
        last, line = bool(line & 0x8000), line & 0x7fff
        end = line + CHUNK_LINES
        if (width, lines, bits, encoding) != (VIC_WIDTH, CHUNK_LINES, 4, 0):
            return None
        if line % CHUNK_LINES or end > 272 or (last and end not in (240, 272)):
            return None
        if self.frame != frame:
            if self.frame is not None and (frame - self.frame) % 65536 >= 32768:
                return None
            self.frame, self.height, self.received = frame, 0, received
            self.rows.clear()
            self.complete = False
        if self.complete:
            return None
        if last:
            self.height = end
        self.rows[line] = packet[VIC_HEADER.size:]
        if not self.height:
            return None
        order = range(0, self.height, CHUNK_LINES)
        if any(row not in self.rows for row in order):
            return None
        self.complete = True
        return FRAME_HEADER.pack(self.height, self.received) + b''.join(self.rows[row] for row in order)


# Indexed VIC pixels, before CSS palette conversion. The NTSC captures
# differ only at (353,217) through (362,226), inside the right border.
_ARROW = (
    "...bbbb...", "..bb11bb..", ".bb1111bb.", "bb111111bb", "b11111111b",
    "bbbb11bbbb", "...b11b...", "bbbbbbbbbb", "b11111111b", "bbbbbbbbbb",
)


def lock_pixels(frame):
    height, _ = FRAME_HEADER.unpack_from(frame)
    if height not in (240, 272) or len(frame) != FRAME_HEADER.size + height * 192:
        return None
    # PAL may shift vertically. Only search the bottom right border and
    # require an exact outline, fill, transparent pixels and clear surround.
    rows = []
    for y in range(216, 228 if height == 240 else 272):
        offset = FRAME_HEADER.size + y * 192 + 176
        rows.append(''.join(f'{byte & 15:x}{byte >> 4:x}' for byte in frame[offset:offset+6]))
    bg = rows[0][0]
    blank = bg * 12
    if all(row == blank for row in rows):
        return 'off'
    pattern = [blank, *(bg + row.replace('.', bg) + bg for row in _ARROW), blank]
    if bg not in '1b' and any(rows[i:i+12] == pattern for i in range(len(rows)-11)):
        return 'on'
    return None


class LockVideo:
    def __init__(self, host):
        self.host = host
        self.latest = None
        self.previous = None
        self.state = None
        self.transport = 'shared'
        self.failure = ''
        self.packets = self.rejected = self.frames = self.partial = 0
        self.last_source = ''
        self.last_header = ''
        self.gap = 0
        self.started = monotonic()
        self.next_log = 0
        self.last_reason = None
        self.shift_down = False
        self.shift_edge = None

    def publish(self, frame):
        now = monotonic()
        if self.latest:
            self.gap = now - self.latest[0]
        self.frames += 1
        self.latest = now, frame

    def receive(self, receiver, address, stop):
        # Drain independently of BASIC startup and REST sample latency.
        frames = VicFrames()
        try:
            while not stop.is_set():
                if not select([receiver], [], [], .05)[0]:
                    continue
                for _ in range(256):
                    try:
                        packet, source = receiver.recvfrom(2048)
                    except BlockingIOError:
                        break
                    self.packets += 1
                    if source != (address, VIDEO_PORT):
                        self.rejected += 1
                        self.last_source = f'{source[0]}:{source[1]}'
                        continue
                    if len(packet) >= VIC_HEADER.size:
                        _, _, _, width, lines, bits, encoding = VIC_HEADER.unpack_from(packet)
                        self.last_header = f'{len(packet)}B {width}x{lines} {bits}bpp enc={encoding}'
                    else:
                        self.last_header = f'short {len(packet)}B'
                    frame = frames.push(packet, time())
                    self.partial = len(frames.rows)
                    if frame:
                        self.publish(frame)
        except (OSError, ValueError) as error:
            self.failure = f'UDP read failed ({error})'

    def diagnostic(self, state):
        now = monotonic()
        record = self.latest
        age = now - record[0] if record else None
        if self.failure:
            reason = self.failure
        elif not record:
            if self.transport == 'shared':
                reason = 'waiting for shared viewer frames'
            elif not self.packets:
                reason = 'stream started, no UDP packets'
            elif self.packets == self.rejected:
                reason = 'unexpected UDP sender ' + self.last_source
            else:
                reason = 'UDP received, no complete VIC frame'
        elif age > .25:
            reason = 'stale VIC frame'
        else:
            reason = state or 'border pixels match neither arrow nor blank'
        if reason != self.last_reason or now >= self.next_log:
            self.last_reason = reason
            self.next_log = now + 2
            timing = ''
            if record:
                mode = 'NTSC' if FRAME_HEADER.unpack_from(record[1])[0] == 240 else 'PAL'
                timing = f' {mode} age={age*1000:.0f}ms gap={self.gap*1000:.0f}ms'
            udp = ''
            if self.transport != 'shared':
                udp = (f' UDP={self.packets} rejected={self.rejected} chunks={self.partial}'
                       f' {self.last_header}')
            detail = (f'{self.transport} +{now-self.started:.2f}s{udp} frames={self.frames}'
                      f'{timing} recognition={reason}')
            logging.warning('SHIFT LOCK %s', detail)
            return {'reason': reason, 'detail': detail}
        return None

    def read_for_matrix(self, shared):
        # Reject an OFF result carried over from before the matrix edge.
        # Only the shared contact waits. The rest of each sample goes straight
        # to the display, even while two fresh frames are being confirmed.
        now = monotonic()
        if not shared:
            self.shift_edge = None
        elif not self.shift_down and self.latest and now - self.latest[0] <= .25:
            self.shift_edge = now
        self.shift_down = shared
        prior = self.previous
        state = self.read()
        if self.shift_edge is None:
            return state
        if (state in ('on', 'off') and prior and prior is not self.previous
                and prior[0] > self.shift_edge):
            self.shift_edge = None
            return state
        # A frozen stream cannot establish which key closed the contact.
        # Allow a later fresh pair to resolve it, never guess Left Shift.
        return 'pending' if now - self.shift_edge < .120 else 'uncertain'

    def read(self):
        record = self.latest
        if not record or monotonic() - record[0] > .25:
            self.previous = self.state = None
        elif record is not self.previous:
            pixels = lock_pixels(record[1])
            # Require two different fresh frames in the same mode.
            self.state = (pixels if self.previous and record[0] - self.previous[0] <= .25
                          and record[1][:2] == self.previous[1][:2]
                          and pixels == lock_pixels(self.previous[1]) else ('changing' if pixels else None))
            self.previous = record
        return self.state


@contextmanager
def video_receiver(host, transport):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        # Route lookup only. No datagram is sent by this temporary socket.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((host, 80))
            address = route.getsockname()[0]
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 256 * 1024)
        if transport == 'multicast':
            receiver.bind(('', 0))
            receiver.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                                socket.inet_aton(MULTICAST_GROUP) + socket.inet_aton(address))
            address = MULTICAST_GROUP
        else:
            receiver.bind((address, 0))
        receiver.setblocking(False)
        destination = f'{address}:{receiver.getsockname()[1]}'
        yield receiver, destination


def start_video(request, host, destination):
    request(host, 'PUT', '/v1/streams/video:start?' + urlencode({'ip': destination}), 'VIC stream start')


class VicVideo:
    def __init__(self):
        self.session = Lock()
        self.observer = None
        self.keyboard = VicKeyboard()
        self.audio = VicAudio()
        self.multicast_token = ''

    @contextmanager
    def observe_lock(self, host, request):
        # Share a viewer's complete frames without issuing stream commands.
        observer = LockVideo(host)
        self.observer = observer
        try:
            if not self.session.acquire(blocking=False):
                yield observer
                return
            try:
                observer.transport = 'multicast'
                with self._private_video(host, request, observer) as (receiver, address):
                    if receiver is None:
                        yield observer
                        return
                    stop = Event()
                    worker = Thread(target=observer.receive, args=(receiver, address, stop),
                                    name='shift-lock-video', daemon=True)
                    worker.start()
                    try:
                        yield observer
                    finally:
                        stop.set()
                        worker.join()
            finally:
                self.session.release()
        finally:
            self.observer = None

    @contextmanager
    def _private_video(self, host, request, observer):
        with ExitStack() as stack:
            stage = 'resolve video host'
            try:
                address = socket.gethostbyname(host)
                stage = 'bind UDP receiver'
                receiver, destination = stack.enter_context(video_receiver(host, observer.transport))
                stage = 'start VIC video'
                logging.warning('SHIFT LOCK starting multicast to %s, expected sender %s:%d',
                                destination, address, VIDEO_PORT)
                start_video(request, host, destination)
            except (StorageError, OSError) as error:
                observer.failure = f'{stage} failed ({error.__cause__ or error})'
                logging.warning('SHIFT LOCK %s', observer.failure)
                yield None, None
                return
            try:
                logging.warning('SHIFT LOCK video start confirmed')
                yield receiver, address
            finally:
                try:
                    previous = sys.exc_info()[1]
                    stop_stream(request, host, 'video')
                    logging.warning('SHIFT LOCK video stop confirmed')
                except (StorageError, OSError) as error:
                    logging.warning('SHIFT LOCK video stop failed (%s)', error)
                    if previous is None:
                        raise

    def accepts_audio(self, token):
        return self.multicast_token == token

    def serve(self, handler, request, transport, token):
        if transport not in ('unicast', 'multicast'):
            handler.json_response({'error': 'Unsupported VIC video transport.'}, 400)
            return
        if token and not valid_token(token):
            handler.json_response({'error': 'Invalid VIC viewer session.'}, 400)
            return
        if not self.session.acquire(blocking=False):
            handler.json_response({'error': 'Stop the other VIC viewer first.'}, 409)
            return
        host = handler.server.target[0]
        started = False
        streaming = False
        try:
            if not host:
                raise StorageError('Connect to the C64U before starting VIC video.')
            with video_receiver(host, transport) as (receiver, destination):
                start_video(request, host, destination)
                started = True
                if token:
                    self.keyboard.open(token, host, request)
                if transport == 'multicast':
                    self.multicast_token = token
                handler.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                handler.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 128 * 1024)
                handler.connection.settimeout(1)
                handler.header('application/octet-stream')
                streaming = True
                try:
                    self.relay(handler, receiver, host)
                except OSError:
                    # If the viewer closes first, keep its receiver only for
                    # the remaining keyboard test, with remote input closed.
                    observer = self.observer
                    if observer and observer.host == host:
                        if token:
                            self.keyboard.close(request)
                            token = ''
                        self.multicast_token = ''
                        self.relay(handler, receiver, host, observer)
        except (StorageError, OSError) as error:
            if not streaming:
                try:
                    handler.json_response({'error': str(error)}, 502)
                except OSError:
                    pass
        finally:
            self.multicast_token = ''
            if started:
                if token:
                    try:
                        self.keyboard.close(request)
                    except StorageError as error:
                        handler.log_error('%s', error)
                try:
                    stop_stream(request, host, 'video')
                except StorageError as error:
                    handler.log_error('%s', error)
            self.session.release()

    @staticmethod
    def relay(handler, receiver, host, retained=None):
        frames = VicFrames()
        sender = None
        first_deadline = monotonic() + 5
        last_frame = None
        next_heartbeat = 0.0
        server = handler.server
        while not server.stopping.is_set() and server.target[0] == host and not server.replacement:
            video = getattr(server, 'vic_video', None)
            if retained and video.observer is not retained:
                return
            newest = None
            drained_until = None
            if select([receiver], [], [], .25)[0]:
                for _ in range(256):
                    try:
                        packet, source = receiver.recvfrom(2048)
                    except BlockingIOError:
                        break
                    if source[1] == VIDEO_PORT and (sender is None or source == sender):
                        if frame := frames.push(packet, time()):
                            sender = source
                            newest = frame
                            if drained_until is None:
                                drained_until = monotonic() + .004
                    # Drain ready packets, but never wait to collect more frames.
                    if drained_until is not None and monotonic() >= drained_until:
                        break
            now = monotonic()
            if newest is not None:
                last_frame = now
                observer = video.observer if video else None
                if observer and observer.host == host:
                    observer.publish(newest)
                if not retained:
                    handler.wfile.write(newest)
                next_heartbeat = now + .25
            if not retained and now >= next_heartbeat:
                handler.wfile.write(FRAME_HEADER.pack(0, 0))
                next_heartbeat = now + .25
            if now >= (first_deadline if last_frame is None else last_frame + 5):
                return
