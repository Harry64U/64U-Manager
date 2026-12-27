# SPDX-License-Identifier: CC0-1.0
"""Mixer monitoring and bounded Ultimate Audio tests on an idle machine."""
from math import pi, sin
from pathlib import Path
from time import monotonic
from urllib.parse import quote

from paddle_test import BASE, SIZE, NativeTest, StorageError, check_owner, memory, write_memory

FREQUENCIES = (100, 250, 440, 1000, 5000, 10000)
WAVE = bytes(round(96*sin(i*pi/8)) & 255 for i in range(16))
CODE = Path(__file__).with_name('audio-sampler.bin').read_bytes()


def tone_program(mode, frequency, volume):
    pans = {'left': [0]*6, 'right': [15]*6, 'both': [7]*6,
            'alternate': [0, 15]*3, 'sweep': [7]*6}
    if (not isinstance(mode, str) or mode not in pans or frequency not in FREQUENCIES
            or type(volume) is not int or not 1 <= volume <= 16):
        raise StorageError('Invalid audio test settings.')
    steps = list(zip(pans[mode], FREQUENCIES if mode == 'sweep' else [frequency]*6))
    # 50 MHz normalized, eight voices, one fetch tick plus divider countdown.
    code = bytearray(CODE)
    for i, (pan, hz) in enumerate(steps):
        divider = round(6250000/(16*hz)) - 2
        code[3+i*3:6+i*3] = bytes([pan]) + divider.to_bytes(2, 'big')
    code[21] = volume
    return bytes(code), steps


def setting(request, category, name):
    path = '/v1/configs/' + quote(category) + '/' + quote(name)
    return request('GET', path, 'audio setup').get(category, {}).get(name, {}).get('current')


class AudioTest(NativeTest):
    commit = 9
    initial_lease = 100
    initial_wave = WAVE

    def __init__(self, token, args):
        super().__init__(token)
        self.monitor = args.get('mode') == 'monitor'
        if not self.monitor:
            if args.get('idleSampler') is not True:
                raise StorageError('Confirm that the sampler and REU are idle.')
            self.code, self.steps = tone_program(args.get('mode'), args.get('frequency'), args.get('volume'))

    def preflight(self, request):
        for name in ('RAM Expansion Unit', 'Map Ultimate Audio $DF20-DFFF'):
            if setting(request, 'C64 and Cartridge Settings', name) != 'Enabled':
                raise StorageError(f'Enable {name} before generating tones, or use Live Monitor.')
        self.pans = [setting(request, 'Audio Mixer', 'Pan Sampler ' + side) for side in 'LR']
        if not all(isinstance(pan, str) for pan in self.pans):
            raise StorageError('Cannot verify sampler mixer pans. Use Live Monitor.')
        self.volumes = [setting(request, 'Audio Mixer', 'Vol Sampler ' + side) for side in 'LR']
        self.master = setting(request, 'Audio Mixer', 'Vol Master')
        if not all(isinstance(v, str) for v in [*self.volumes, self.master]):
            raise StorageError('Cannot verify sampler and master volumes. Use Live Monitor.')
        if self.master.upper() == 'OFF':
            raise StorageError('Vol Master is OFF in Audio Mixer. No tone started.')
        # The native voice pan selects the sampler bus. The mixer has a
        # second, independent volume and pan for each of those two buses.
        for i, side in enumerate('LR'):
            if all(pan == (15 if i == 0 else 0) for pan, _ in self.steps):
                continue
            if self.volumes[i].upper() == 'OFF':
                raise StorageError(f'Vol Sampler {side} is OFF in Audio Mixer. No tone started.')
            if self.pans[i] == ('Right 5', 'Left 5')[i] and all(pan in (0, 15) for pan, _ in self.steps):
                raise StorageError(f'Pan Sampler {side} is routed fully to {self.pans[i]} in Audio Mixer.')
        if memory(request, 0xdf21, 1) != b'\x10':
            raise StorageError('Ultimate Audio register unavailable. Check the active mapping.')
        regs = memory(request, 0xdf01, 10)
        # Reject pending DMA, enabled interrupts and missing register signatures.
        if regs[0] & 0x80 or regs[8] & 0x9f != 0x1f or regs[9] & 0x3f != 0x3f:
            raise StorageError('REU unavailable, busy or interrupt enabled. Use Live Monitor.')

    def run_meter(self, request, meter, publish):
        self.meter = meter
        end = monotonic() + 4
        while self.running() and not meter.last and monotonic() < end:
            self.stop.wait(.04)
        if not self.running():
            return
        self.check_audio()
        if self.monitor:
            while self.running():
                self.report(publish)
                self.stop.wait(.04)
        else:
            self.preflight(request)
            self.check_audio()
            super().run(request, publish)

    def check_audio(self):
        if not self.meter.last or monotonic() - self.meter.last > .75:
            raise StorageError('Audio stream unavailable. Check C64U multicast reception.')

    def report(self, publish, step=0):
        self.check_audio()
        levels = self.meter.read()
        if levels is not None:
            info = {'levels': levels}
            if step:
                info.update(pans=self.pans, volumes=self.volumes, master=self.master, step=self.steps[step-1])
            publish(info)

    def collect(self, request, image, publish):
        deadline = monotonic() + 10
        poll = heartbeat = step = 0
        while self.running():
            now = monotonic()
            if now >= deadline:
                raise StorageError('Tone timeout. Check BASIC.')
            if now >= poll:
                page = memory(request, BASE, SIZE)
                check_owner(page, image)
                state, current = page[8:10]
                if current != step:
                    # Discard the window spanning setup or a change of channel.
                    self.meter.read()
                    step = current
                if state == 2:
                    if step != 6 or not page[self.lease]:
                        raise StorageError('Tone watchdog stopped playback early.')
                    return
                if state not in (0, 1) or step > 6:
                    raise StorageError('Sampler or REU transfer failed. Check BASIC and REU.')
                poll = now + .18
                self.check_audio()
                if state == 1 and now >= heartbeat and self.running():
                    write_memory(request, BASE+self.lease, bytes([self.initial_lease]), 'tone watchdog')
                    heartbeat = now + .45
            if step:
                self.report(publish, step)
            self.stop.wait(.04)

    def restore_page(self, request, saved, program):
        # The second SWAP must return our exact waveform before scratch is freed.
        if memory(request, BASE+16, 16) != WAVE:
            raise StorageError('REU exchange unconfirmed. Scratch page retained.')
        super().restore_page(request, saved, program)
