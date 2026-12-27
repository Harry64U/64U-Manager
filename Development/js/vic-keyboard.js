// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
// Workshop also uses Left Alt as the Commodore key.
const controls = {
  Enter: 'return', NumpadEnter: 'return', Backspace: 'inst_del', Delete: 'inst_del',
  Insert: '+inst_del', Escape: 'run_stop', Home: 'clr_home', End: '+clr_home',
  ArrowRight: 'cursor_left_right', ArrowLeft: '+cursor_left_right',
  ArrowDown: 'cursor_up_down', ArrowUp: '+cursor_up_down',
  F1: 'f1', F2: '+f1', F3: 'f3', F4: '+f3', F5: 'f5', F6: '+f5', F7: 'f7', F8: '+f7',
  ShiftLeft: 'left_shift', ShiftRight: 'right_shift', AltLeft: 'commodore',
  ControlLeft: 'ctrl', ControlRight: 'ctrl', Space: 'space',
  Pause: 'restore', PageUp: 'restore', Backquote: 'arrow_left'
};

// A leading + requires C64 Shift. A leading - requires the unshifted C64 key.
const symbols = {
  '!': '+1', '"': '+2', '#': '+3', '$': '+4', '%': '+5', '&': '+6',
  "'": '+7', '(': '+8', ')': '+9', '+': '-plus', '-': '-minus', '.': '-period',
  ':': '-colon', '@': '-at', ',': '-comma', '£': '-pound', '*': '-star',
  ';': '-semicolon', '=': '-equals', '/': '-slash', '?': '+slash', '<': '+comma',
  '>': '+period', '[': '+colon', ']': '+semicolon', '^': '-arrow_up',
  '_': '-arrow_left', '←': '-arrow_left', '↑': '-arrow_up'
};

function mapping(event) {
  if (Object.hasOwn(controls, event.code)) return controls[event.code];
  if (Object.hasOwn(symbols, event.key)) return symbols[event.key];
  if (/^Key[A-Z]$/.test(event.code)) return event.code.at(-1).toLowerCase();
  if (/^[0-9]$/.test(event.key)) return '-' + event.key;
  return undefined;
}

export function vicKeyboard(display, button, status) {
  const down = new Map();
  let token;
  let enabled = false;
  let sequence = 0;
  let generation = 0;
  let heartbeat;
  let queue = Promise.resolve();

  function post(keys, restore = false) {
    const body = JSON.stringify({token, sequence: ++sequence, keys, restore});
    return fetch('/api/vic-keyboard', {
      method: 'POST', keepalive: true,
      headers: {'X-C64UE-Request': '1', 'Content-Type': 'application/json'},
      body
    }).then(async response => {
      if (!response.ok) throw new Error((await response.json()).error);
    });
  }

  function release() {
    generation++;
    clearTimeout(heartbeat);
    down.clear();
    queue = Promise.resolve();
    if (token && sequence) return post([]);
  }

  function setEnabled(value) {
    enabled = value;
    button.textContent = value ? 'Keyboard ON' : 'Keyboard OFF';
    button.setAttribute('aria-pressed', String(value));
  }

  function failed(error) {
    setEnabled(false);
    presentProblem(status, error.message, 'remote');
    release()?.catch(() => {});
  }

  function send(restore = false) {
    const bindings = [...down.values()];
    const keys = new Set(bindings.map(key => key.replace(/^[+-]/, '')).filter(key => key !== 'restore'));
    if (bindings.some(key => key.startsWith('+'))) {
      keys.add('left_shift');
    } else if (bindings.some(key => key.startsWith('-'))) {
      keys.delete('left_shift');
      keys.delete('right_shift');
    }
    const current = generation;
    queue = queue.then(() => {
      if (current === generation) return post([...keys], restore);
    }).catch(error => {
      if (current === generation) failed(error);
    });
  }

  function renew() {
    clearTimeout(heartbeat);
    if (down.size) heartbeat = setTimeout(() => {
      send();
      renew();
    }, 500);
  }

  button.addEventListener('click', () => {
    setEnabled(!enabled);
    if (enabled) {
      status.textContent = '';
      display.focus();
    } else {
      release()?.catch(failed);
    }
  });
  display.addEventListener('pointerdown', () => display.focus());
  display.addEventListener('keydown', event => {
    if (!enabled || !token || event.isComposing || event.metaKey || event.code === 'Tab') return;
    const key = mapping(event);
    if (!key) return;
    event.preventDefault();
    if (event.repeat || down.has(event.code)) return;
    down.set(event.code, key);
    send(key === 'restore');
    renew();
  });
  display.addEventListener('keyup', event => {
    if (!down.delete(event.code)) return;
    event.preventDefault();
    send();
    renew();
  });
  function blur() {
    if (enabled && token) release()?.catch(failed);
  }
  display.addEventListener('blur', blur);
  window.addEventListener('blur', blur);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) blur();
  });

  return {
    open(session) {
      token = session;
      sequence = 0;
      status.textContent = '';
      button.disabled = false;
    },
    close() {
      release()?.catch(() => {});
      token = undefined;
      setEnabled(false);
      button.disabled = true;
    }
  };
}
