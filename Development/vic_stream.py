# SPDX-License-Identifier: CC0-1.0
"""Experimental native VIC receiver and loopback browser relay."""
from select import select
import socket
from struct import Struct
from threading import Lock
from time import monotonic, time
from urllib.parse import urlencode

from live_fs import StorageError
from vic_audio import MULTICAST_GROUP, VicAudio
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


class VicVideo:
    def __init__(self):
        self.session = Lock()
        self.keyboard = VicKeyboard()
        self.audio = VicAudio()
        self.multicast_token = ''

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
                request(host, 'PUT', '/v1/streams/video:start?' + urlencode({'ip': destination}), 'VIC stream start')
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
                self.relay(handler, receiver, host)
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
                    request(host, 'PUT', '/v1/streams/video:stop', 'VIC stream stop')
                except StorageError as error:
                    handler.log_error('%s', error)
            self.session.release()

    @staticmethod
    def relay(handler, receiver, host):
        frames = VicFrames()
        sender = None
        first_deadline = monotonic() + 5
        last_frame = None
        next_heartbeat = 0.0
        server = handler.server
        while not server.stopping.is_set() and server.target[0] == host and not server.replacement:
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
                handler.wfile.write(newest)
                next_heartbeat = now + .25
            if now >= next_heartbeat:
                handler.wfile.write(FRAME_HEADER.pack(0, 0))
                next_heartbeat = now + .25
            if now >= (first_deadline if last_frame is None else last_frame + 5):
                return
