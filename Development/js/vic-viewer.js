// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {vicAudio} from './vic-audio.js';
import {vicJoystick} from './vic-joystick.js';
import {vicKeyboard} from './vic-keyboard.js';

const width = 384;
const headerBytes = 10;
const canvas = document.querySelector('canvas');
const context = canvas.getContext('2d', {alpha: false});
const start = document.querySelector('#vic-start');
const stop = document.querySelector('#vic-stop');
const transport = document.querySelector('#vic-transport');
const status = document.querySelector('#vic-status');
const keyboard = vicKeyboard(canvas, document.querySelector('#vic-keyboard'),
  document.querySelector('#vic-keyboard-status'));
const audio = vicAudio(document.querySelector('#vic-audio'), document.querySelector('#vic-volume'),
  document.querySelector('#vic-audio-status'));
const joystick = vicJoystick(document.querySelector('#vic-joystick-toggle'),
  document.querySelector('#vic-joystick-port'), document.querySelector('#vic-joystick-status'));
if (new URLSearchParams(location.search).get('mode') === 'joystick') {
  document.body.classList.add('vic-joystick-only');
  document.querySelector('#vic-title').textContent = 'C64U Remote Joystick';
  document.title = 'C64U Remote Joystick · 64U Manager';
  status.hidden = true;
}


const names = ['black', 'white', 'red', 'cyan', 'purple', 'green', 'blue', 'yellow',
  'orange', 'brown', 'light-red', 'dark-gray', 'medium-gray', 'light-green', 'light-blue', 'light-gray'];
const probe = document.createElement('span');
probe.hidden = true;
probe.style.color = 'var(--ui-c64-choice)';
document.body.append(probe);
const palette = names.map(name => {
  probe.dataset.c64Color = name;
  const rgb = getComputedStyle(probe).color.match(/\d+/g).slice(0, 3).map(Number);
  return new Uint32Array(Uint8Array.of(...rgb, 255).buffer)[0];
});
probe.remove();

let controller;
const frames = [];
let animation;
let pixels;
let image;
let nextStatus = 0;

// Diagnostic captures use the native bitmap. Only CSS scales the display.
// The operator labels the state. Capturing never sends input to the C64U.
const captures = document.querySelectorAll('[data-shift-lock]');
let lastPaint;
function allowCapture(enabled) {
  for (const button of captures) button.disabled = !enabled;
}
for (const button of captures) {
  button.addEventListener('click', () => {
    if (!controller || controller.signal.aborted || performance.now() - lastPaint > 1000) {
      allowCapture(false);
      status.textContent = 'Waiting for a fresh video frame. Please capture again.';
      return;
    }
    const mode = canvas.height === 272 ? 'PAL' : 'NTSC';
    const time = new Date().toISOString().replaceAll(':', '-');
    const link = document.createElement('a');
    link.download = `64U-${mode}-SHIFT-LOCK-${button.dataset.shiftLock}-${time}.png`;
    link.href = canvas.toDataURL('image/png');
    link.click();
  });
}

function paint() {
  animation = undefined;
  const now = Date.now();
  const due = now - audio.videoDelay();
  let frame;
  while (frames.length && frames[0].timestamp * 1000 <= due) frame = frames.shift();
  if (frames.length) animation = requestAnimationFrame(paint);
  if (!frame) return;
  const {height, timestamp, packed} = frame;
  if (image?.height !== height) {
    canvas.height = height;
    image = context.createImageData(width, height);
    pixels = new Uint32Array(image.data.buffer);
  }
  for (let i = 0, j = 0; i < packed.length; i++) {
    const byte = packed[i];
    pixels[j++] = palette[byte & 15];
    pixels[j++] = palette[byte >> 4];
  }
  context.putImageData(image, 0, 0);
  lastPaint = performance.now();
  if (captures[0].disabled) allowCapture(true);
  if (now >= nextStatus) {
    status.textContent = `${width} × ${height} · ${Math.max(0, Math.round(now - timestamp * 1000))} ms from UDP receipt`;
    nextStatus = now + 1000;
  }
}

async function receive(signal) {
  const session = crypto.randomUUID().replaceAll('-', '');
  const params = new URLSearchParams({transport: transport.value, keyboard: session});
  const response = await fetch('/api/vic-video?' + params, {
    method: 'POST',
    headers: {'X-C64UE-Request': '1'},
    signal
  });
  if (!response.ok) throw new Error((await response.json()).error);
  keyboard.open(session);
  audio.open(session, transport.value);
  const reader = response.body.getReader();
  let pending = new Uint8Array();
  try {
    for (;;) {
      const {done, value} = await reader.read();
      if (done) throw new Error('Video streaming requires a wired Ethernet connection on the C64U.\nOnly Remote Joystick is available over Wi-Fi.');
      const bytes = new Uint8Array(pending.length + value.length);
      bytes.set(pending);
      bytes.set(value, pending.length);
      const view = new DataView(bytes.buffer);
      let offset = 0;
      while (bytes.length - offset >= headerBytes) {
        const height = view.getUint16(offset);
        if (height && height !== 240 && height !== 272) throw new Error('Invalid VIC frame dimensions.');
        const end = offset + headerBytes + width * height / 2;
        if (end > bytes.length) break;
        if (height) {
          audio.mode(height);
          const timestamp = view.getFloat64(offset + 2);
          const delay = audio.videoDelay();
          const due = Date.now() - delay;
          // Keep only the newest frame already eligible to paint, plus a small
          // window of future frames while synchronized with audio.
          while (frames.length && frames[0].timestamp * 1000 <= due &&
                 (timestamp * 1000 <= due || frames[1]?.timestamp * 1000 <= due)) frames.shift();
          frames.push({height, timestamp, packed: bytes.subarray(offset + headerBytes, end)});
          if (frames.length > Math.ceil(delay / 16) + 2) frames.shift();
        }
        offset = end;
      }
      if (frames.length && animation === undefined) animation = requestAnimationFrame(paint);
      pending = bytes.slice(offset);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

function stopVideo() {
  allowCapture(false);
  joystick.close();
  audio.close();
  keyboard.close();
  controller?.abort();
  if (animation !== undefined) cancelAnimationFrame(animation);
  animation = undefined;
  frames.length = 0;
  context.clearRect(0, 0, canvas.width, canvas.height);
}

start.addEventListener('click', async () => {
  if (controller) return;
  controller = new AbortController();
  start.disabled = transport.disabled = true;
  stop.disabled = false;
  nextStatus = 0;
  status.textContent = 'Waiting for video…';
  try {
    await receive(controller.signal);
  } catch (error) {
    if (controller.signal.aborted) status.textContent = 'Remote Control stopped.';
    else presentProblem(status, error.message, 'remote');
  } finally {
    stopVideo();
    controller = undefined;
    start.disabled = transport.disabled = false;
    stop.disabled = true;
  }
});
stop.addEventListener('click', stopVideo);
window.addEventListener('pagehide', stopVideo);
