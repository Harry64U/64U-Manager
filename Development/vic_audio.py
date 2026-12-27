# SPDX-License-Identifier: CC0-1.0
"""Native stereo mixer receiver for the Remote Control viewer."""
import socket
from contextlib import contextmanager
from math import sqrt
from struct import Struct
from threading import Event, Lock, Thread
from time import monotonic, time, sleep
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


def stop_stream(request, host, kind):
    # Only for a stream started by the owner holding the session lock.
    for attempt in range(2):
        try:
            request(host, 'PUT', f'/v1/streams/{kind}:stop', f'{kind} stream stop')
            return
        except (StorageError, OSError) as error:
            if attempt:
                raise StorageError(f'{kind} stream shutdown unconfirmed. {error}') from error
            sleep(.15)


@contextmanager
def multicast(host, request):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((host, 80))
            address = route.getsockname()[0]
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 128 * 1024)
        receiver.bind(('', 0))
        receiver.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                            socket.inet_aton(MULTICAST_GROUP) + socket.inet_aton(address))
        receiver.settimeout(.05)
        destination = f'{MULTICAST_GROUP}:{receiver.getsockname()[1]}'
        request(host, 'PUT', '/v1/streams/audio:start?' + urlencode({'ip': destination}), 'audio stream start')
        try:
            yield receiver
        except Exception as original:
            try:
                stop_stream(request, host, 'audio')
            except (StorageError, OSError) as error:
                raise StorageError(f'{original} Audio stream stop also failed. {error}') from original
            raise
        else:
            stop_stream(request, host, 'audio')


class StereoMeter:
    """Linear RMS and absolute peaks over all complete frames since last read."""
    pair = Struct('<hh')

    def __init__(self):
        self.lock = Lock()
        self.last = 0
        self.count = self.l2 = self.r2 = self.lp = self.rp = 0

    def add(self, batch):
        left = right = lp = rp = 0
        samples = memoryview(batch)[BATCH_HEADER.size:]
        for l, r in self.pair.iter_unpack(samples):
            left += l*l
            right += r*r
            lp = max(lp, abs(l))
            rp = max(rp, abs(r))
        with self.lock:
            self.l2 += left
            self.r2 += right
            self.lp = max(self.lp, lp)
            self.rp = max(self.rp, rp)
            self.count += len(samples) // 4
            self.last = monotonic()

    def read(self):
        with self.lock:
            if not self.count:
                return None
            levels = [sqrt(self.l2/self.count), self.lp, sqrt(self.r2/self.count), self.rp]
            self.count = self.l2 = self.r2 = self.lp = self.rp = 0
            return [v/32768 for v in levels]

    def receive(self, receiver, host, stop):
        packets = AudioPackets()
        address = socket.gethostbyname(host)
        while not stop.is_set():
            try:
                packet, source = receiver.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                return
            if source[0] == address:
                for batch in packets.push(packet, source, time()):
                    self.add(batch)


class VicAudio:
    def __init__(self):
        self.session = Lock()
        self.viewer = self.tap = None

    def serve(self, handler, request, owner, token):
        if not token or not owner.accepts_audio(token):
            handler.json_response({'error': 'Start Remote Control using Multicast before enabling audio.'}, 409)
            return
        if not self.session.acquire(blocking=False):
            handler.json_response({'error': 'The previous audio stream is still stopping.'}, 409)
            return
        host = handler.server.target[0]
        streaming = False
        try:
            with multicast(host, request) as receiver:
                self.viewer = host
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
            self.viewer = None
            self.session.release()

    @contextmanager
    def monitor(self, host, request, meter=None):
        if meter is None:
            meter = StereoMeter()
        if not self.session.acquire(blocking=False):
            if self.viewer != host:
                raise StorageError('Audio stream busy. Try again when it finishes starting or stopping.')
            # Tap decoded batches without starting, redirecting or stopping the viewer.
            self.tap = meter
            try:
                yield meter
            finally:
                self.tap = None
            return
        try:
            with multicast(host, request) as receiver:
                stop = Event()
                thread = Thread(target=meter.receive, args=(receiver, host, stop), daemon=True)
                thread.start()
                try:
                    yield meter
                finally:
                    stop.set()
                    thread.join()
        finally:
            self.session.release()

    def relay(self, handler, receiver, owner, token, host):
        address = socket.gethostbyname(host)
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
            if source[0] != address:
                continue
            for batch in packets.push(packet, source, time()):
                tap = self.tap
                if tap:
                    tap.add(batch)
                handler.wfile.write(batch)
                deadline = monotonic() + 5
