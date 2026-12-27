// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
const threshold = .5;

export function joystickInputs(pad) {
  const pressed = index => Boolean(pad.buttons[index]?.pressed);
  const [x = 0, y = 0] = pad.axes;
  const horizontal = pressed(14) === pressed(15) ? x : (pressed(14) ? -1 : 1);
  const vertical = pressed(12) === pressed(13) ? y : (pressed(12) ? -1 : 1);
  return [
    ...(vertical < -threshold ? ['up'] : vertical > threshold ? ['down'] : []),
    ...(horizontal < -threshold ? ['left'] : horizontal > threshold ? ['right'] : []),
    ...(pressed(0) ? ['fire'] : [])
  ];
}

export function vicJoystick(button, port, status) {
  let session;
  let polling;
  let activePad;
  let last;
  let changed;
  let queue = Promise.resolve();
  let queued = false;

  function post(current, action, state = {port: Number(port.value), keys: []}) {
    return fetch('/api/vic-joystick', {
      method: 'POST', keepalive: true,
      headers: {'X-C64UE-Request': '1', 'Content-Type': 'application/json'},
      body: JSON.stringify({action, token: current.token, sequence: ++current.sequence, ...state})
    }).then(async response => {
      if (!response.ok) throw new Error((await response.json()).error);
    });
  }

  function stop(message = '') {
    const current = session;
    session = undefined;
    activePad = last = changed = undefined;
    cancelAnimationFrame(polling);
    button.setAttribute('aria-pressed', 'false');
    button.textContent = 'USB Joystick OFF';
    status.textContent = message;
    if (current) {
      const cleanup = post(current, 'close');
      button.disabled = true;
      cleanup.catch(error => { presentProblem(status, error.message, 'remote'); }).finally(() => {
        button.disabled = false;
      });
    }
  }

  function send(current) {
    if (queued || !changed) return;
    queued = true;
    const state = changed;
    changed = undefined;
    queue = post(current, 'state', state).catch(error => {
      if (session === current) { stop(); presentProblem(status, error.message, 'remote'); }
    }).finally(() => {
      queued = false;
      if (session === current) send(current);
    });
  }

  function poll(now) {
    const current = session;
    if (!current) return;
    const pads = Array.from(navigator.getGamepads()).filter(pad => pad?.connected);
    const pad = pads.find(candidate => candidate.index === activePad) ?? pads[0];
    if (activePad !== pad?.index) {
      activePad = pad?.index;
      status.textContent = pad ? pad.id || 'USB joystick connected.' :
        'Waiting for a USB joystick. Press a button on the controller.';
    }
    const keys = pad ? joystickInputs(pad) : [];
    const selectedPort = Number(port.value);
    const signature = selectedPort + ':' + keys.join(',');
    if (signature !== last?.signature || (keys.length && now - last.sent >= 600)) {
      if (keys.length || last?.keys.length) {
        // Renew a held input locally so an interrupted browser cannot strand it.
        // An unchanged state generates no native C64U request.
        changed = {port: selectedPort, keys};
        send(current);
      }
      last = {signature, keys, sent: now};
    }
    polling = requestAnimationFrame(poll);
  }

  async function toggle() {
    if (session) {
      stop();
      return;
    }
    if (!navigator.getGamepads) {
      status.textContent = 'This browser cannot use a joystick. Use a browser that supports game controllers.';
      return;
    }
    const current = {token: crypto.randomUUID().replaceAll('-', ''), sequence: 0};
    session = current;
    button.disabled = true;
    try {
      // Check browser access before opening a session.
      navigator.getGamepads();
      await post(current, 'open');
      await queue;
      if (session !== current) return;
      button.setAttribute('aria-pressed', 'true');
      button.textContent = 'USB Joystick ON';
      status.textContent = 'Waiting for a USB joystick. Press a button on the controller.';
      polling = requestAnimationFrame(poll);
    } catch (error) {
      if (session === current) { stop(); presentProblem(status, error.message, 'remote'); }
    } finally {
      if (session === current) button.disabled = false;
    }
  }

  button.addEventListener('click', toggle);
  window.addEventListener('gamepaddisconnected', event => {
    if (session && activePad === event.gamepad.index) stop('USB joystick disconnected.');
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && session) stop();
  });
  window.addEventListener('pagehide', () => stop());
  return {close: stop};
}
