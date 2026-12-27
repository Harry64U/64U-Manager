// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
const headerBytes = 12;
const framesPerPacket = 192;
const minDelay = 36;
const maxQueue = 75;
const maxArrivalAge = 45;
const scheduleMargin = 10;
// Video has an extra VIC frame/paint interval before it becomes visible.
const videoPresentationLead = 20;
const modeRates = {240: 47940, 272: 47983};

export function vicAudio(button, volume, status) {
  let session;
  let current;
  let height;

  function setState(enabled) {
    button.textContent = enabled ? 'Audio ON' : 'Audio OFF';
    button.setAttribute('aria-pressed', String(enabled));
  }

  function stop() {
    if (!current) return;
    const {controller, context} = current;
    current = undefined;
    setState(false);
    controller.abort();
    void context.close().catch(() => {});
  }

  function clock(context) {
    const output = context.getOutputTimestamp();
    if (output.performanceTime > 0) return output;
    return {
      contextTime: context.currentTime,
      performanceTime: performance.now() + 1000 * (context.baseLatency + (context.outputLatency || 0))
    };
  }

  function schedule(playback, view, offset, count, sequence, received) {
    const rate = modeRates[height];
    if (!rate) return;
    const {context, gain} = playback;
    const output = clock(context);
    const hostTime = received * 1000 - performance.timeOrigin;
    const now = performance.now();
    const deviceLead = Math.max(0, 1000 * (context.currentTime - output.contextTime) +
      output.performanceTime - now);
    const age = now - hostTime;
    // Do not learn latency from queued data after a stall. Audio devices can have
    // their own output delay, so cap software lookahead separately.
    if (age > maxArrivalAge) return;
    const required = age + deviceLead + scheduleMargin;
    playback.delay = Math.max(minDelay, required, playback.delay - .035);
    const target = output.contextTime + (hostTime + playback.delay - output.performanceTime) / 1000;
    if (target < context.currentTime + .006 || target > context.currentTime + maxQueue / 1000) return;
    const contiguous = sequence === playback.sequence && rate === playback.rate;
    const error = target - playback.end;
    const smooth = contiguous && Math.abs(error) < .025 && playback.end > context.currentTime + .004;
    const start = smooth ? playback.end : target;
    if (start < playback.end) return;
    const frames = count * framesPerPacket;
    const buffer = context.createBuffer(2, frames, rate);
    const left = buffer.getChannelData(0);
    const right = buffer.getChannelData(1);
    for (let i = 0; i < frames; i++, offset += 4) {
      left[i] = view.getInt16(offset, true) / 32768;
      right[i] = view.getInt16(offset + 2, true) / 32768;
    }
    const source = context.createBufferSource();
    const correction = smooth ? Math.max(-.02, Math.min(.02, error * 2)) : 0;
    source.buffer = buffer;
    source.playbackRate.value = 1 - correction;
    source.connect(gain);
    source.start(start);
    playback.end = start + buffer.duration / source.playbackRate.value;
    playback.sequence = (sequence + count) & 0xffff;
    playback.rate = rate;
    playback.synced = true;
  }

  async function receive(playback) {
    const response = await fetch('/api/vic-audio?' + new URLSearchParams({session}), {
      method: 'POST',
      headers: {'X-C64UE-Request': '1'},
      signal: playback.controller.signal
    });
    if (!response.ok) throw new Error((await response.json()).error);
    const reader = response.body.getReader();
    let pending = new Uint8Array();
    try {
      for (;;) {
        const {done, value} = await reader.read();
        if (done) throw new Error('Audio stream ended. Check the C64U Ethernet connection.');
        const bytes = new Uint8Array(pending.length + value.length);
        bytes.set(pending);
        bytes.set(value, pending.length);
        const view = new DataView(bytes.buffer);
        let offset = 0;
        while (bytes.length - offset >= headerBytes) {
          const count = view.getUint16(offset);
          if (count < 1 || count > 2) throw new Error('Invalid stereo audio packet.');
          const end = offset + headerBytes + count * framesPerPacket * 4;
          if (end > bytes.length) break;
          schedule(playback, view, offset + headerBytes, count, view.getUint16(offset + 2),
            view.getFloat64(offset + 4));
          offset = end;
        }
        pending = bytes.slice(offset);
      }
    } finally {
      await reader.cancel().catch(() => {});
      reader.releaseLock();
    }
  }

  button.addEventListener('click', async () => {
    if (current) {
      stop();
      return;
    }
    if (!session) return;
    let playback;
    try {
      status.textContent = '';
      const context = new AudioContext({latencyHint: 'interactive'});
      const gain = context.createGain();
      gain.gain.value = Number(volume.value) / 100;
      gain.connect(context.destination);
      playback = {controller: new AbortController(), context, gain, end: 0, delay: minDelay};
      current = playback;
      setState(true);
      await context.resume();
      if (current === playback) await receive(playback);
    } catch (error) {
      if (!playback || current === playback) {
        presentProblem(status, error.message, 'remote');
        stop();
      }
    }
  });
  volume.addEventListener('input', () => {
    if (current) {
      const {context, gain} = current;
      gain.gain.setTargetAtTime(Number(volume.value) / 100, context.currentTime, .015);
    }
  });

  return {
    open(token, transport) {
      session = transport === 'multicast' ? token : undefined;
      button.disabled = !session;
    },
    mode(newHeight) {
      height = newHeight;
    },
    videoDelay() {
      return current?.synced ? Math.min(110, current.delay - videoPresentationLead) : 0;
    },
    close() {
      stop();
      height = session = undefined;
      button.disabled = true;
    }
  };
}
