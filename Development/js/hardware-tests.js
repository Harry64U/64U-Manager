// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem, technicalDetails, explainProblem} from './user-messages.js';
import {bindDisplayTest} from './display-test.js';
import {bindSidTest} from './sid-test.js';
import {bindAudioTest} from './audio-output.js';
import {createMouseDisplay} from './mouse-test.js';
import {bindCurveAnalyzer} from './paddle-curve.js';
import {createKeyboardDisplay} from './keyboard-test.js';

import {saveHtml,sidHtml,observationHtml} from './diagnostic-report.js';

const tabs = ['Keyboard', 'Mouse', 'Joystick', 'Paddles', 'Audio Output', 'SID Diagnostics', 'Display Tests'];
const tabLabels = {'audio-output': 'Audio', 'sid-diagnostics': 'SID', 'display-tests': 'Display'};
const directions = ['Up', 'Up Right', 'Right', 'Down Right', 'Down', 'Down Left', 'Left', 'Up Left'];
const masks = [1, 9, 8, 10, 2, 6, 4, 5];
const hex = byte => '$' + byte.toString(16).toUpperCase().padStart(2, '0');

export function decodeJoystick(byte) {
  const pressed = ~byte & 15;
  const index = masks.indexOf(pressed);
  return {index, direction: directions[index] ?? (pressed ? 'Conflicting' : 'Neutral'),
    fire: !(byte & 16), raw: hex(byte)};
}

function illustration(port) {
  const id = 'stick' + port;
  const fireButton = x => `
    <g transform="translate(${x} -107)">
      <circle r="32" fill="#0a0909" stroke="#777" stroke-width=".9"/>
      <circle r="29.5" fill="#73200d" stroke="#260902" stroke-width="2"/>
      <circle r="27" class="stick-fire" fill="url(#${id}-fire)"/>
      <circle cy="-1" r="23" fill="none" stroke="#ffb089" opacity=".42"/>
      <path d="M-21 -10Q-10 -29 10 -22" stroke="#ffe5c5" stroke-width="1.4" fill="none" opacity=".65"/>
    </g>`;
  const arrows = directions.map((name, i) => `
    <g class="stick-arrow" transform="rotate(${45 * i})">
      <path d="M-6 -81.5L0 -88L6 -81.5Z"/>
    </g>`).join('');
  return `<svg viewBox="-155 -185.5 310 330" aria-hidden="true" class="stick">
    <defs>
      <linearGradient id="${id}-edge" x2="0" y2="1">
        <stop stop-color="#474747"/><stop offset=".2" stop-color="#171717"/>
        <stop offset=".9" stop-color="#151515"/><stop offset="1" stop-color="#080808"/>
      </linearGradient>
      <linearGradient id="${id}-bevel" x2=".18" y2="1">
        <stop stop-color="#656565"/><stop offset=".08" stop-color="#343434"/>
        <stop offset=".6" stop-color="#171717"/><stop offset="1" stop-color="#090909"/>
      </linearGradient>
      <radialGradient id="${id}-case" cx=".3" cy=".08" r="1">
        <stop stop-color="#303030"/><stop offset=".88" stop-color="#171717"/>
        <stop offset="1" stop-color="#101010"/>
      </radialGradient>
      <linearGradient id="${id}-plate" x2=".98" y2=".24">
        <stop stop-color="#87898a"/><stop offset=".34" stop-color="#d5d5d2"/>
        <stop offset=".64" stop-color="#a8aaab"/><stop offset=".88" stop-color="#c7c7c5"/>
        <stop offset="1" stop-color="#919394"/>
      </linearGradient>
      <pattern id="${id}-brush" width="226" height="7" patternUnits="userSpaceOnUse">
        <path d="M0 .5H226M0 4H226" stroke="#fff" opacity=".18" stroke-width=".6"/>
        <path d="M0 2H226M0 5.5H226" stroke="#25282a" opacity=".16" stroke-width=".8"/>
      </pattern>
      <filter id="${id}-grain" x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency=".78" numOctaves="2" stitchTiles="stitch"/>
        <feColorMatrix type="saturate" values="0"/>
      </filter>
      <pattern id="${id}-plastic" width="48" height="48" patternUnits="userSpaceOnUse">
        <rect width="48" height="48" filter="url(#${id}-grain)"/>
      </pattern>
      <linearGradient id="${id}-metal" x2=".94" y2=".16">
        <stop stop-color="#37383b"/><stop offset=".14" stop-color="#ebebea"/>
        <stop offset=".32" stop-color="#929295"/><stop offset=".57" stop-color="#414143"/>
        <stop offset=".79" stop-color="#fff"/><stop offset="1" stop-color="#656567"/>
      </linearGradient>
      <radialGradient id="${id}-ball" fx=".31" fy=".23" r=".51">
        <stop stop-color="#ff5b58"/><stop offset=".27" stop-color="#db102a"/>
        <stop offset=".56" stop-color="#aa001f"/><stop offset=".81" stop-color="#61001a"/>
        <stop offset=".94" stop-color="#400014"/><stop offset="1" stop-color="#790c20"/>
      </radialGradient>
      <linearGradient id="${id}-reflection" x2=".3" y2="1">
        <stop stop-color="#fff5ea" stop-opacity=".7"/>
        <stop offset=".55" stop-color="#ffb59e" stop-opacity=".23"/>
        <stop offset="1" stop-color="#ff7067" stop-opacity="0"/>
      </linearGradient>
      <radialGradient id="${id}-fire" cx=".45" cy=".37" r=".64">
        <stop stop-color="#ff5942"/><stop offset=".7" stop-color="#ff2517"/>
        <stop offset=".84" stop-color="#ff6550"/><stop offset="1" stop-color="#b1140a"/>
      </radialGradient>
    </defs>
    <rect x="-146" y="-157" width="292" height="278" rx="39" fill="url(#${id}-edge)"/>
    <rect x="-146" y="-161" width="292" height="277" rx="39" fill="#050505"/>
    <rect x="-145" y="-162" width="290" height="275" rx="38" fill="url(#${id}-bevel)"/>
    <rect x="-136" y="-154" width="272" height="256" rx="30" fill="url(#${id}-case)"/>
    <rect x="-144" y="-161" width="288" height="273" rx="37" fill="url(#${id}-plastic)" opacity=".13"/>
    <rect x="-113" y="-132" width="226" height="221" rx="17" fill="url(#${id}-plate)" stroke="#101010" stroke-width="2"/>
    <rect x="-112" y="-131" width="224" height="219" rx="16" fill="url(#${id}-brush)"/>
    <circle r="57" fill="#19191b" stroke="#59595a"/>
    <circle r="54" fill="url(#${id}-metal)"/>
    <circle r="50" fill="#080809"/>
    <circle r="47" fill="url(#${id}-metal)"/>
    <circle r="39" fill="#161617" stroke="#444"/>
    <circle r="32" fill="#080808" stroke="#333"/>
    <circle r="26" fill="url(#${id}-metal)" stroke="#171719"/>
    <g class="stick-handle">
      <ellipse cx="3" cy="5" rx="62" ry="61" opacity=".34"/>
      <circle r="61" fill="url(#${id}-ball)" stroke="#33000d"/>
      <path d="M-54 -9C-49 -44 -15 -64 17 -53C-12 -50 -26 -33 -32 -10Z" fill="url(#${id}-reflection)"/>
      <path d="M-38 -33Q-30 -45 -11 -49Q-26 -43 -32 -31Z" fill="#fff3e9" opacity=".79"/>
      <path d="M32 39Q53 21 54 -6Q60 24 32 39" fill="#ff756f" opacity=".34"/>
    </g>
    ${arrows}
    ${fireButton(-87)}
    ${fireButton(87)}
    <rect x="-49" y="93" width="98" height="15" rx="5" fill="#111" stroke="#414141"/>
    <text y="104" text-anchor="middle" font-family="sans-serif" font-size="10" font-weight="bold" letter-spacing="1" fill="#bbb">64U MANAGER</text>
  </svg>`;
}

function createPort(container, port) {
  const card = document.createElement('section');
  card.className = 'test-port';
  card.innerHTML = `<h2>Joystick Port ${port}</h2>
    <div class="stick-frame">${illustration(port)}</div>
    <dl>${['Direction', 'Fire', port === 1 ? '$DC01' : '$DC00'].map(label =>
      `<div><dt>${label}</dt><dd>—</dd></div>`).join('')}</dl>`;
  container.append(card);
  const arrows = [...card.querySelectorAll('.stick-arrow')];
  const handle = card.querySelector('.stick-handle');
  const fireButtons = card.querySelectorAll('.stick-fire');
  const fields = card.querySelectorAll('dd');
  let previous;
  return (byte, reset = false) => {
    if (byte === previous && !reset) return;
    previous = byte;
    const reading = byte === undefined ? null : decodeJoystick(byte);
    const index = reading?.index ?? -1;
    arrows.forEach((arrow, i) => {
      arrow.classList.toggle('lit', i === index);
      if (reset) arrow.classList.remove('seen');
      if (i === index) arrow.classList.add('seen');
    });
    const angle = index * Math.PI / 4;
    const distance = index < 0 ? 0 : 19;
    handle.setAttribute('transform', `translate(${distance * Math.sin(angle)} ${-distance * Math.cos(angle)})`);
    fireButtons.forEach(button => button.classList.toggle('lit', Boolean(reading?.fire)));
    fields[0].textContent = reading?.direction ?? '—';
    fields[1].textContent = reading ? (reading.fire ? 'Pressed' : 'Released') : '—';
    fields[2].textContent = reading?.raw ?? '—';
  };
}

function bindTabs(page, stop) {
  const bar = page.querySelector('[role=tablist]');
  const panels = [];
  const buttons = tabs.map((title, index) => {
    const key = title.toLowerCase().replaceAll(' ', '-');
    const existing = page.querySelector('#test-' + key);
    const panel = existing ?? document.createElement('section');
    if (!existing) {
      panel.className = 'drive-card test-placeholder';
      panel.textContent = title + ' testing is not available yet.';
      panel.hidden = true;
      page.append(panel);
    }
    panel.id = 'test-' + key;
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', 'tab-' + key);
    panel.tabIndex = 0;
    panels.push(panel);
    const button = document.createElement('button');
    button.id = 'tab-' + key;
    button.textContent = tabLabels[key] ?? title;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-controls', panel.id);
    button.setAttribute('aria-selected', String(!index));
    button.tabIndex = index ? -1 : 0;
    bar.append(button);
    button.addEventListener('click', () => {
      if (!panel.hidden) return;
      stop();
      buttons.forEach((tab, i) => {
        panels[i].hidden = i !== index;
        tab.tabIndex = i === index ? 0 : -1;
        tab.setAttribute('aria-selected', String(i === index));
      });
    });
    button.addEventListener('keydown', event => {
      const count = tabs.length;
      const next = {ArrowLeft: (index + count - 1) % count, ArrowRight: (index + 1) % count,
        Home: 0, End: count - 1}[event.key];
      if (!Number.isInteger(next)) return;
      event.preventDefault();
      buttons[next].focus();
      buttons[next].click();
    });
    return button;
  });
  return () => buttons[0].click();
}

function createJoystickDisplay(panel) {
  const ports = [1, 2].map(port => createPort(panel.querySelector('.test-ports'), port));
  return {
    clear(reset) {
      for (const port of ports) port(undefined, reset);
    },
    update([a, b]) {
      // Both raw CIA bytes belong to the same committed native sample.
      ports[0](b);
      ports[1](a);
    }
  };
}

export function createHardwareTests(page, backend, dialog, saveDownload, deviceAddress) {
  const stopJoystick = bindSampler(page, backend, dialog, 'joystick', '#test-joystick');
  const stopPaddles = bindSampler(page, backend, dialog, 'paddle', '#test-paddles', saveDownload);
  const stopKeyboard = bindSampler(page, backend, dialog, 'keyboard', '#test-keyboard');
  const stopMouse = bindSampler(page, backend, dialog, 'mouse', '#test-mouse');
  const stopAudio = bindAudioTest(page, backend, dialog);
  const stopDisplay = bindDisplayTest(page, backend, dialog, deviceAddress);
  const stopSid = bindSidTest(page, backend, dialog, saveDownload);
  function stopAll() {
    stopJoystick();
    stopPaddles();
    stopKeyboard();
    stopMouse();
    stopAudio();
    stopSid();
    stopDisplay();
  }
  const open = bindTabs(page, stopAll);
  const save=page.querySelector('#hardware-report');
  save.onclick=()=>{
    const panel=page.querySelector('.test-panel:not([hidden])');
    if (!panel) return;
    const title=tabs.find(t=>'test-'+t.toLowerCase().replaceAll(' ','-')===panel.id);
    const data=panel.observation;
    if (title==='SID Diagnostics') {
      if (!panel.querySelector('.sid-curve').hidden) {
        panel.querySelector('[data-curve=html]').click();
        return;
      }
      if (data) saveHtml(saveDownload,title,sidHtml(data));
      else panel.querySelector('[data-sid=report]').click();
      return;
    }
    saveHtml(saveDownload,title,observationHtml(title,{...data,display:panel.innerText}));
  };
  function availability() {
    const panel=page.querySelector('.test-panel:not([hidden])');
    save.disabled=!panel || (panel.id==='test-sid-diagnostics' &&
      (!panel.querySelector('.sid-curve').hidden ? panel.querySelector('[data-curve=html]').disabled :
       !panel.observation && panel.querySelector('[data-sid=report]').disabled));
  }
  for(const panel of page.querySelectorAll('.test-panel'))
    new MutationObserver(availability).observe(panel,{attributes:true,subtree:true,attributeFilter:['disabled','hidden']});
  availability();
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopAll(); });
  window.addEventListener('pagehide', stopAll);
  return {open() {
    if (document.querySelector('[data-page="hardware-tests"].sid-running'))
      page.querySelector('[aria-controls="test-sid-diagnostics"]').click();
    else open();
  }, stop: stopAll};
}

function dial(number) {
  const id = 'pot' + number;
  const grip = Array.from({length: 64}, (_, i) =>
    `<path transform="rotate(${i * 5.625})" d="M0 -74v8"/>`).join('');
  return `<svg class="paddle-housing" viewBox="-108 -159 216 320" aria-hidden="true">
    <defs>
      <path id="${id}-body" d="M-88 -127Q-88 -143 -74 -147Q0 -162 74 -147Q88 -143 88 -127
        C88 -13 85 43 66 132Q63 148 50 150Q0 157 -50 150Q-63 148 -66 132C-85 43 -88 -13 -88 -127Z"/>
      <linearGradient id="${id}-edge" x2=".23" y2="1">
        <stop stop-color="#646465"/><stop offset=".07" stop-color="#303031"/>
        <stop offset=".57" stop-color="#141414"/><stop offset="1" stop-color="#090909"/>
      </linearGradient>
      <radialGradient id="${id}-plastic" cx=".35" cy=".22" r=".79">
        <stop stop-color="#393939"/><stop offset=".8" stop-color="#202021"/><stop offset="1" stop-color="#161617"/>
      </radialGradient>
      <filter id="${id}-grain" x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency=".76" numOctaves="2" stitchTiles="stitch"/>
        <feColorMatrix type="saturate" values="0"/>
      </filter>
      <pattern id="${id}-texture" width="40" height="40" patternUnits="userSpaceOnUse">
        <rect width="40" height="40" filter="url(#${id}-grain)"/>
      </pattern>
      <linearGradient id="${id}-button" x2="1" y2=".1">
        <stop stop-color="#ad100b"/><stop offset=".18" stop-color="#ff6653"/>
        <stop offset=".36" stop-color="#fa2a1c"/><stop offset="1" stop-color="#9e0c07"/>
      </linearGradient>
      <linearGradient id="${id}-rim" x2=".3" y2="1">
        <stop stop-color="#737374"/><stop offset=".24" stop-color="#242426"/>
        <stop offset=".67" stop-color="#141415"/><stop offset="1" stop-color="#525253"/>
      </linearGradient>
      <radialGradient id="${id}-cap" cx=".33" cy=".22" r=".84">
        <stop stop-color="#424243"/><stop offset=".8" stop-color="#242425"/><stop offset="1" stop-color="#171718"/>
      </radialGradient>
    </defs>
    <g class="paddle-button">
      <rect x="-104" y="-127" width="28" height="74" rx="6" fill="#690906"/>
      <rect x="-104" y="-128" width="28" height="71" rx="6" fill="url(#${id}-button)"/>
      <path d="M-101 -116V-121Q-101 -126 -96 -126H-88" fill="none" stroke="#ffab97" stroke-width="2"/>
    </g>
    <use href="#${id}-body" y="4" fill="#090909" stroke="#1e1e1f"/>
    <use href="#${id}-body" fill="url(#${id}-edge)"/>
    <use href="#${id}-body" transform="translate(0 -2) scale(.95 .96)" fill="url(#${id}-plastic)"/>
    <use href="#${id}-body" fill="url(#${id}-texture)" opacity=".19"/>
    <path d="M-53 94H53Q60 94 58 102L51 131Q50 136 44 136H-44Q-50 136 -51 131L-58 102Q-60 94 -53 94Z"
      fill="#121213" stroke="#080808" stroke-width="5"/>
    <path d="M-51 97H51Q57 97 55 104L49 129Q48 133 43 133H-43Q-48 133 -49 129L-55 104Q-57 97 -51 97Z"
      fill="#222223" stroke="#777775"/>
    <text y="119" text-anchor="middle" font-family="sans-serif" font-weight="bold" font-size="11.5" fill="#d2d0c9">64U MANAGER</text>
  </svg>
  <svg class="paddle-knob" viewBox="-108 -159 216 320" aria-hidden="true">
    <ellipse cy="4" rx="79" ry="81" fill="#090909" opacity=".7"/>
    <circle r="75" fill="url(#${id}-rim)" stroke="#070707"/>
    <g class="paddle-ring" stroke="#060607" stroke-width="3">${grip}</g>
    <circle r="66" fill="url(#${id}-rim)" stroke="#090909"/>
    <circle r="62" fill="#101011" stroke="#050505" stroke-width="2"/>
    <circle r="59" fill="url(#${id}-rim)"/>
    <circle r="55" fill="url(#${id}-cap)" stroke="#060606" stroke-width="2"/>
    <circle r="54" fill="url(#${id}-texture)" opacity=".09"/>
    <text y="10" text-anchor="middle" fill="white" font-size="30" font-weight="bold"></text>
  </svg>`;
}

function paddleChannel(pair, index) {
  const node = document.createElement('div');
  node.className = 'paddle-channel';
  node.innerHTML = `<h3>Paddle ${index + 1} · ${index % 2 ? 'Y' : 'X'}</h3>
    <div class="paddle-face">${dial(index + 1)}</div>
    <div class="paddle-level" role="meter" aria-label="Paddle ${index + 1}" aria-valuemin="0" aria-valuemax="255"><span></span></div>
    <div class="paddle-range"><span>Min <b>—</b></span><span>Max <b>—</b></span></div>
    <span class="paddle-fire">FIRE</span>`;
  pair.append(node);
  const ring = node.querySelector('.paddle-ring');
  const number = node.querySelector('.paddle-knob text');
  const level = node.querySelector('.paddle-level');
  const [min, max] = node.querySelectorAll('b');
  const fire = node.querySelector('.paddle-fire');
  let low = 256, high = -1;
  return (value, pressed, reset = false) => {
    if (reset) {
      low = 256;
      high = -1;
      min.textContent = max.textContent = '—';
    }
    const active = value !== undefined;
    number.textContent = value ?? '';
    level.firstElementChild.style.transform = 'scaleX(' + (active ? value / 255 : 0) + ')';
    fire.classList.toggle('lit', Boolean(pressed));
    fire.setAttribute('aria-label', !active ? 'Fire unknown' : pressed ? 'Fire pressed' : 'Fire released');
    if (!active) {
      level.removeAttribute('aria-valuenow');
      return;
    }
    ring.setAttribute('transform', `rotate(${140 - value * 280 / 255})`);
    level.setAttribute('aria-valuenow', value);
    if (value < low) min.textContent = low = value;
    if (value > high) max.textContent = high = value;
  };
}

function createPaddleDisplay(panel) {
  const channels = [];
  for (const port of [1, 2]) {
    const card = document.createElement('section');
    card.className = 'test-port paddle-port';
    card.innerHTML = `<h2>Joystick Port ${port}</h2><div class="paddle-pair"></div>`;
    panel.querySelector('.test-ports').append(card);
    const pair = card.lastElementChild;
    channels.push(paddleChannel(pair, channels.length));
    channels.push(paddleChannel(pair, channels.length));
  }

  return {
    clear(reset) { channels.forEach(channel => channel(undefined, false, reset)); },
    update(data) {
      channels.forEach((channel, i) => channel(data[i], !(data[4 + (i >> 1)] & (4 << (i % 2)))));
    }
  };
}

function bindSampler(page, backend, dialog, kind, selector, saveDownload) {
  const panel = page.querySelector(selector);
  const restoreButton = panel.querySelector('[data-test=restore]');
  const reset = panel.querySelector('[data-test=reset]');
  let action = kind;
  const details = panel.querySelector('[data-test=details]');
  let detailText = '';
  function setDetails(text = '') {
    detailText = text;
    if (details) details.hidden = !text;
    if (restoreButton) restoreButton.hidden = Boolean(text);
  }
  details?.addEventListener('click', () => dialog.show({
    actionsClass: 'ui-button-group',
    title: 'Keyboard Test Details', note: explainProblem(detailText, 'test'), fields:[technicalDetails(detailText)], accept: 'Close',
    kind:'error', dismissOnly: true, panelChrome: true
  }));
  const joystick = kind === 'joystick';
  const keyboard = kind === 'keyboard';
  const mouse = kind === 'mouse';
  const display = joystick ? createJoystickDisplay(panel) : mouse ? createMouseDisplay(panel) : keyboard ? createKeyboardDisplay(panel) : createPaddleDisplay(panel);
  const start = panel.querySelector('[data-test=start]');
  const stopButton = panel.querySelector('[data-test=stop]');
  const status = panel.querySelector('[role=status]');
  const rate = panel.querySelector('.test-rate');
  const note = panel.querySelector('.test-note');
  const hint = note.textContent;
  const curve = kind === 'paddle' ? bindCurveAnalyzer(panel, saveDownload) : null;
  let token, stopping, last, timer, controller, recoveryTimer, interruption;
  const times = [];
  function report(text, state = '') {
    status.textContent = text;
    status.dataset.state = state;
  }
  function clear(reset = false) {
    display.clear(reset);
    curve?.disconnect();
    times.length = 0;
    rate.textContent = '— samples/s';
  }
  function stop() {
    if (!token || stopping) return;
    stopping = true;
    curve?.disconnect();
    if (document.hidden && !interruption) interruption = 'Browser tab hidden. Test stopped for safety.';
    if (interruption) console.warn('[' + action + '] ' + interruption);
    stopButton.disabled = true;
    clearInterval(timer);
    if (action === 'restore') note.textContent = 'Release RESTORE. Checking that the keyboard is back to normal…';
    report('Stopping · Checking BASIC');
    // A lost localhost stream must not leave Start disabled indefinitely.
    recoveryTimer = setTimeout(() => controller.abort(), 12000);
    void backend.request(action + '-control', {token, stop: true}).catch(() => {
      if (stopping) report('Waiting for the test to stop safely', 'error');
    });
  }
  let videoReason;
  function sample(data, lock, command, diagnostic) {
    if (stopping) return;
    if (!Array.isArray(data) || data.length !== (joystick ? 2 : keyboard ? 8 : mouse ? 7 : 6) ||
        data.some(n => !Number.isInteger(n) || n < 0 || n > 255)) {
      throw new Error('Invalid hardware sample. Check the C64 display.');
    }
    last = performance.now();
    panel.observation.count++;
    panel.observation.lastSample=data;
    times.push(last);
    while (times[0] < last - 1000) times.shift();
    if (last - times[0] >= 250) {
      rate.textContent = ((times.length - 1) * 1000 / (last - times[0])).toFixed(1) + ' samples/s';
    }
    if (status.dataset.state !== 'live') {
      report('Connected · Live', 'live');
    }
    if (keyboard) {
      if (diagnostic) {
        videoReason = diagnostic.reason;
        console.info('[SHIFT LOCK]', diagnostic.detail);
      }
      const message = !lock || lock === 'unknown'
        ? 'Manager cannot check SHIFT LOCK separately. Open Details to check the video connection.'
        : lock === 'uncertain' ? 'Shift contact active · Waiting for fresh video'
        : lock === 'changing' || lock === 'pending' ? 'Checking SHIFT LOCK…'
        : 'SHIFT LOCK ' + lock.toUpperCase() + ' · Release all keys before stopping.';
      setDetails(!lock || lock === 'unknown' ? videoReason || 'Waiting for video' : '');
      if (note.textContent !== message) note.textContent = message;
    }
    display.update(data, lock);
    curve?.sample(data, last);
  }

  async function run(restore) {
    if (token || dialog.active || page.hidden || panel.hidden) return;
    const confirmed = restore ? await dialog.show({
      actionsClass: 'ui-button-group',
      title: 'Experimental RESTORE Test',
      note: 'Save your work and leave BASIC at READY. Disconnect cartridges and stop serial or remote input. Release all keys. Press RESTORE alone only when asked. Never hold RUN/STOP or Commodore with it. A flash alone does not confirm a working key. This test needs free memory. Check Technical Details before starting. A lost connection may leave test data behind.',
      fields:[technicalDetails('Save work. Use stock BASIC at READY without a cartridge, RS-232 or remote input. Release all keys. This test temporarily uses $9000–$90FF, redirects the NMI vector and reads CIA 2 interrupt flags. Press RESTORE alone only when prompted. Never hold RUN/STOP or Commodore with it. A green flash indicates a possible RESTORE event only. If disconnected, the watchdog releases the vector but scratch bytes may remain.')],
      accept: 'Start RESTORE Test', focusCancel: true
    }) : keyboard || await dialog.show({
      actionsClass: 'ui-button-group',
      title: joystick ? 'Start Joystick Test?' : mouse ? 'Start Mouse Test?' : 'Start Paddle Test?',
      note: 'Save your work and leave BASIC at READY. Release all controls. The keyboard pauses during the test. Do not type or reset the C64. The test needs free memory. Check Technical Details before starting. A lost connection may leave test data behind.',
      fields:[technicalDetails('Save your work first. Leave standard BASIC at READY and release all controls. The test types SYS36896, uses free RAM at $9000–$90FF and temporarily controls CIA 1. Keyboard scanning pauses. The BASIC program stays loaded. Stop restores scratch RAM after READY. If the connection fails, the sampler times out but its bytes may remain. Avoid typing or resetting during the test.')],
      accept: 'Start Test', focusCancel: true
    });
    if (!confirmed || document.hidden || page.hidden || panel.hidden) return;
    panel.observation={started:new Date().toISOString(),count:0,configuration:restore?'RESTORE key':kind};
    action = restore ? 'restore' : kind;
    if (restoreButton) restoreButton.disabled = true;
    reset.disabled = restore;
    start.disabled = true;
    stopButton.disabled = false;
    stopping = false;
    interruption = '';
    if (keyboard) {
      videoReason = '';
      setDetails();
    }
    token = crypto.randomUUID();
    controller = new AbortController();
    if (mouse) display.begin();
    clear(!restore);
    let result = 'Stopped without an event.';
    let restoreCandidate = false;
    function observe({event, unknown, cia}) {
      if (stopping) return;
      last = performance.now();
      if (event === 'settling' || event === 'prompt') {
        report('Waiting for RESTORE', 'live');
        note.textContent = event === 'prompt' ? 'Press RESTORE by itself once.' : 'Wait for the prompt. Release all keys.';
        return;
      }
      restoreCandidate = event === 'candidate' && unknown === 1 && cia === 0;
      if (restoreCandidate) {
        display.flashRestore();
        result = 'A key press was detected. Waiting for confirmation.';
      } else if (event === 'ambiguous') {
        result = 'Manager could not identify the key press. Release all keys and check Details.';
        setDetails(`CIA 2: ${cia} · Other: ${unknown}`);
      } else result = 'No key press was detected in time. Check the RESTORE key.';
      note.textContent = result;
      report('Checking recovery');
    }
    note.textContent = restore ? 'Checking BASIC. Do not press RESTORE yet.' : keyboard ? 'Wait for Live. Avoid RESTORE and reset.' : joystick ? 'Keyboard scan paused during sampling. Release both sticks before stopping.' : mouse ? display.hint() : 'Raw readings · Release controls before stopping. Wait for BASIC to return to READY.';
    report('Checking BASIC');
    last = performance.now();
    let nextRenewal = last + 1000;
    const session = token;
    timer = setInterval(() => {
      const age = performance.now() - last;
      if (age > 500 && status.dataset.state === 'live') {
        clear();
        if (restore) note.textContent = 'Do not press RESTORE. Waiting for the observer.';
        report('Waiting for new readings', 'error');
      }
      if (age > 6000) {
        interruption = 'No test data received for ' + (age / 1000).toFixed(1) + 's.';
        return stop();
      }
      // Timer callbacks can be coalesced. Renew by elapsed time, never in bursts.
      const now = performance.now();
      if (now >= nextRenewal) {
        if (now - nextRenewal > 500) console.warn('[' + action + '] heartbeat delayed by', Math.round(now - nextRenewal), 'ms');
        nextRenewal = now + 1000;
        void backend.request(action + '-control', {token}).then(accepted => {
          if (accepted === false && session === token && !stopping)
            console.warn('[' + action + '] backend rejected session renewal');
        }).catch(error => {
          if (session === token && !stopping) console.warn('[' + action + '] renewal failed:', error.message);
        });
      }
    }, 100);
    try {
      const args = {token, confirmed: true};
      if (mouse) Object.assign(args, display.options());
      panel.observation.options={...args,token:undefined};
      if (restore) args.experimentalNmi = true;
      const verified = await backend.request(action + '-test', args, restore ? observe : sample, controller.signal);
      panel.observation.finished=true;
      if (restore) {
        panel.observation.restoration=verified===true;
        panel.observation.recoveryScope='The original keyboard test settings were checked.';
        panel.observation.count=restoreCandidate?1:0;
      }
      if (interruption || (!restore && !stopping)) {
        panel.observation.error=interruption || 'Unexpected end';
        clear();
        report('Test interrupted', 'error');
        presentProblem(note, interruption || 'Unexpected end of sampler stream.', 'test',
          'The readings stopped early. Manager restored the original settings. Check the connection.');
        return;
      }
      if (restore) {
        if (verified && restoreCandidate && !stopping) {
          display.markRestoreObserved();
          result = 'RESTORE key press detected';
        }
        report(verified ? 'Test finished. The original settings were restored.' : 'Cancelled before installation');
        note.textContent = result;
        return;
      }
      report(joystick ? 'Stopped · Last sample' : 'Stopped · BASIC ready');
      if (keyboard) display.clear(false);
      setDetails();
      note.textContent = joystick ? 'BASIC ready. Temporary test data removed.' : keyboard || mouse ? 'Temporary test data removed.' :
        'Temporary test data removed. Reset Results clears the recorded range.';
    } catch (error) {
      clear();
      report('Test interrupted', 'error');
      const failure = controller.signal.aborted
        ? 'Recovery not confirmed. Wait for BASIC READY. The sampler may remain in scratch RAM.'
        : error.message;
      panel.observation.error=failure;
      const diagnostic = interruption ? failure + ' ' + interruption : failure;
      console.warn('[' + action + '] stopped:', diagnostic);
      if (keyboard) {
        setDetails(diagnostic);
        if (restore) {
          if (diagnostic.includes('ownership changed') || diagnostic.includes('NMI vector changed')) {
            report('Keyboard settings changed', 'error');
          } else if (diagnostic.includes('watchdog lease expired')) {
            report('The test stopped responding', 'error');
          } else if (diagnostic.includes('raster wait limit')) {
            report('The display did not respond in time', 'error');
          }
        }
        note.textContent = diagnostic.startsWith('Recovery not confirmed')
          ? 'Manager could not confirm that the test ended safely. Check the C64 and open Details.'
          : restore && diagnostic.endsWith('original NMI vector verified.')
            ? 'Recovery verified. See Details.'
            : 'The keyboard test stopped early. Open Details before continuing.';
      } else presentProblem(note, diagnostic, 'test');
    } finally {
      curve?.disconnect();
      if (mouse) display.end();
      clearTimeout(recoveryTimer);
      clearInterval(timer);
      rate.textContent = '— samples/s';
      token = null;
      stopping = false;
      if (restoreButton) restoreButton.disabled = false;
      reset.disabled = false;
      action = kind;
      start.disabled = false;
      stopButton.disabled = true;
    }
  }
  start.addEventListener('click', () => run(false));
  restoreButton?.addEventListener('click', () => run(true));
  reset.addEventListener('click', () => {
    if (!token) panel.observation=null;
    clear(true);
    if (!token) {
      note.textContent = hint;
      setDetails();
      report('Not sampling');
    }
  });
  stopButton.addEventListener('click', stop);
  return stop;
}
