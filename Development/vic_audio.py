# SPDX-License-Identifier: CC0-1.0
"""Native stereo mixer receiver for the Remote Control viewer."""
import socket
from struct import Struct
from threading import Lock
from time import monotonic, time
from urllib.parse import urlencode

from live_fs import StorageError

SOURCE_PORT = 54272
MULTICAST_GROUP = '239.255.64.8'
PACKET_BYTES = 2 + 192 * 4
BATCH_PACKETS = 2
# Number of UDP packets in this batch, first sequence number, host receive time.
BATCH_HEADER = Struct('!HHd')


class AudioPackets:
    def __init__(self):
        self.sender = None
        self.previous = None
        self.timestamp = 0
        self.payloads = []

    def flush(self):
        if not self.payloads:
            return None
        count = len(self.payloads)
        first = (self.previous - count + 1) & 0xffff
        result = BATCH_HEADER.pack(count, first, self.timestamp) + b''.join(self.payloads)
        self.payloads.clear()
        return result

    def push(self, packet, source, received):
        if len(packet) != PACKET_BYTES or source[1] != SOURCE_PORT:
            return
        if self.sender is None:
            self.sender = source
        if source != self.sender:
            return
        sequence = int.from_bytes(packet[:2], 'little')
        if self.previous is not None:
            advance = (sequence - self.previous) & 0xffff
            if not 0 < advance < 0x8000:
                return
            if advance != 1 and (batch := self.flush()):
                yield batch
        if not self.payloads:
            self.timestamp = received
        self.payloads.append(packet[2:])
        self.previous = sequence
        if len(self.payloads) == BATCH_PACKETS:
            yield self.flush()


class VicAudio:
    def __init__(self):
        self.session = Lock()

    def serve(self, handler, request, owner, token):
        if not token or not owner.accepts_audio(token):
            handler.json_response({'error': 'Start Remote Control using Multicast before enabling audio.'}, 409)
            return
        if not self.session.acquire(blocking=False):
            handler.json_response({'error': 'The previous audio stream is still stopping.'}, 409)
            return
        host = handler.server.target[0]
        started = False
        streaming = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
                    route.connect((host, 80))
                    address = route.getsockname()[0]
                receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 * 1024)
                receiver.bind(('', 0))
                receiver.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                                    socket.inet_aton(MULTICAST_GROUP) + socket.inet_aton(address))
                receiver.settimeout(.05)
                destination = f'{MULTICAST_GROUP}:{receiver.getsockname()[1]}'
                request(host, 'PUT', '/v1/streams/audio:start?' + urlencode({'ip': destination}), 'audio stream start')
                started = True
                handler.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                handler.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 16 * 1024)
                handler.connection.settimeout(.5)
                handler.header('application/octet-stream')
                streaming = True
                self.relay(handler, receiver, owner, token, host)
        except (StorageError, OSError) as error:
            if not streaming:
                try:
                    handler.json_response({'error': str(error)}, 502)
                except OSError:
                    pass
        finally:
            if started:
                try:
                    request(host, 'PUT', '/v1/streams/audio:stop', 'audio stream stop')
                except StorageError as error:
                    handler.log_error('%s', error)
            self.session.release()

    @staticmethod
    def relay(handler, receiver, owner, token, host):
        packets = AudioPackets()
        deadline = monotonic() + 5
        server = handler.server
        while (monotonic() < deadline and owner.accepts_audio(token) and
               server.target[0] == host and not server.stopping.is_set() and not server.replacement):
            try:
                packet, source = receiver.recvfrom(2048)
            except socket.timeout:
                if batch := packets.flush():
                    handler.wfile.write(batch)
                continue
            for batch in packets.push(packet, source, time()):
                handler.wfile.write(batch)
                deadline = monotonic() + 5
