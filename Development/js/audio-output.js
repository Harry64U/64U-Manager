// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem, technicalDetails} from './user-messages.js';
// The face is a relative VU scale. Digital readings are unweighted dBFS.
const angle = amplitude => -45 + 90 * Math.min(1, amplitude * 10 ** (15/20));
const zeroVU = angle(10 ** (-18 / 20));
const decibels = v => v ? (20 * Math.log10(v)).toFixed(1) : '−∞';
const polar = (a, radius) => [250 + radius*Math.sin(a*Math.PI/180), 295 - radius*Math.cos(a*Math.PI/180)];
function arc(from, to, r, width, color) {
  return `<path d="M${polar(from,r)} A${r} ${r} 0 0 1 ${polar(to,r)}" stroke="${color}" stroke-width="${width}" fill="none"/>`;
}

function face(side) {
  const ink = '#A6B6C8', red = '#b22222';
  const tick = (a,r,len,width,color) =>
    `<path d="M${polar(a,r)} L${polar(a,r-len)}" stroke="${color}" stroke-width="${width}"/>`;
  const mark = db => angle(10 ** ((db-18)/20));
  let scale = arc(-45, mark(0), 226, 2.5, ink) + arc(mark(0), 45, 225, 6, red);
  for (const db of [-20,-10,-7,-5,-3,-2,-1,0,1,2,3]) {
    const a = mark(db), color = db >= 0 ? red : ink;
    scale += tick(a,227,15,2.2,color);
    scale += `<text transform="translate(${polar(a,246)}) rotate(${a})" fill="${color}">${db > 0 ? '+' : ''}${db}</text>`;
  }
  for (let i=0;i<=50;i++) {
    const a = -45 + 1.8*i;
    scale += tick(a,207,i%5 ? 4 : 9,1.3,a >= mark(0) ? red : ink);
  }
  return `<div class="vu-window"><svg viewBox="0 0 500 286" aria-hidden="true">
    <defs>
      <clipPath id="dial-${side}"><rect x="21" y="21" width="458" height="216" rx="6"/></clipPath>
      <linearGradient id="ice-${side}">
        <stop offset=".24" stop-color="#70D6FF"/>
        <stop offset=".4" stop-color="#BDEEFF"/>
        <stop offset=".56" stop-color="#70D6FF"/>
      </linearGradient>
      <linearGradient id="graphite-${side}" x2="0" y2="1">
        <stop stop-color="#343639"/><stop offset=".12" stop-color="#18191b"/>
        <stop offset=".9" stop-color="#101113"/><stop offset="1" stop-color="#1b1d20"/>
      </linearGradient>
      <radialGradient id="ruby-${side}" cy=".55" r=".55">
        <stop stop-color="#801025"/>
        <stop offset=".7" stop-color="#460613"/>
        <stop offset="1" stop-color="#190107"/>
      </radialGradient>
      <radialGradient id="bulb-${side}" cy=".56" r=".56">
        <stop stop-color="#ffad54"/>
        <stop offset=".23" stop-color="#ff661c"/>
        <stop offset=".54" stop-color="#f42509"/>
        <stop offset=".8" stop-color="#ac0412"/>
        <stop offset="1" stop-color="#48000b"/>
      </radialGradient>
    </defs>
    ${side === 'LEFT' ? `
      <rect x="2" y="2" width="496" height="282" rx="15" fill="url(#graphite-LEFT)" stroke="#070809" stroke-width="4"/>
      <rect x="15" y="15" width="470" height="226" rx="10" fill="#08090a" stroke="#292b2e" stroke-width="2"/>
      <rect x="21" y="21" width="458" height="216" rx="6" fill="#000000"/>` : ''}
    <g class="vu-dial" text-anchor="middle" font-family="Arial,sans-serif" font-weight="bold" font-size="16" fill="${ink}">
      <g class="vu-scale">${scale}</g>
      <g clip-path="url(#dial-${side})">
        <g class="vu-needle">
          <path d="M253 62L258 241H252Z" fill="${ink}" opacity=".22"/>
          <path d="M249 60H251L253 241H247Z" fill="url(#ice-${side})"/>
        </g>
      </g>
      <path clip-path="url(#dial-${side})" d="M161 240Q174 201 250 201T339 240Z" fill="url(#graphite-${side})" stroke="#101112" stroke-width="3"/>
      <text x="250" y="225" font-size="13.6" letter-spacing="3">${side}</text>
      <g transform="translate(250 263)">
        <g class="vu-jewel">
          <g transform="scale(1.35 1.2)">
            <rect x="-18" y="-7.5" width="36" height="15" rx="7.5" fill="#030304" stroke="#222326"/>
            <rect x="-16.5" y="-6" width="33" height="12" rx="6" fill="url(#ruby-${side})"/>
            <rect class="vu-lamp" x="-16.5" y="-6" width="33" height="12" rx="6" fill="url(#bulb-${side})"/>
            <path d="M-15 -1 Q-14 -5.5 -9 -5 Q-1 -5.6 7 -4.6 Q-12 -4.8 -15 -1" fill="#ffddd4" opacity=".43"/>
            <path d="M9 4.9 Q14 5 15 1" stroke="#ff8776" stroke-width=".65" fill="none" opacity=".36"/>
          </g>
          <text y="3" font-size="8.5" fill="white" stroke="#460000" stroke-opacity=".55" stroke-width=".8" paint-order="stroke">PEAK</text>
        </g>
      </g>
    </g>
  </svg></div>
  <div class="vu-readings"><span>RMS <b>—</b> dBFS</span><span>Peak Hold <b>—</b> dBFS</span></div>`;
}

function meter(element, side) {
  element.innerHTML = face(side);
  const [rms, peak] = element.querySelectorAll('b');
  const needle = element.querySelector('.vu-needle');
  const lamp = element.querySelector('.vu-lamp');
  let held = 0, lampTimer, frame;
  function trackNeedle() {
    // Read the interpolated rotation, not the destination of the CSS transition.
    const matrix = new DOMMatrixReadOnly(getComputedStyle(needle).transform);
    const degrees = Math.atan2(matrix.b, matrix.a) * 180 / Math.PI;
    // Allow for rounding in the browser's serialized transform matrix.
    if (degrees >= zeroVU - 0.0001) {
      clearTimeout(lampTimer);
      lampTimer = undefined;
      lamp.classList.add('lit');
    } else if (lamp.classList.contains('lit') && lampTimer === undefined) {
      lampTimer = setTimeout(extinguish, 100);
    }
    frame = needle.getAnimations().length ? requestAnimationFrame(trackNeedle) : undefined;
  }
  function extinguish() {
    clearTimeout(lampTimer);
    lampTimer = undefined;
    lamp.classList.remove('lit');
  }
  let rawRms = 0, sensitivity = 1, active = false;
  function deflect() {
    needle.style.transform = `rotate(${angle(rawRms * sensitivity)}deg)`;
    if (!active) {
      cancelAnimationFrame(frame);
      frame = undefined;
      extinguish();
    } else if (frame === undefined) frame = requestAnimationFrame(trackNeedle);
  }
  function set(value, maximum) {
    held = Math.max(held, maximum);
    rms.textContent = decibels(value);
    peak.textContent = held ? decibels(held) : '—';
    active = true;
    rawRms = value;
    deflect();
  }
  return {set, setSensitivity(factor) {
    sensitivity = factor;
    deflect();
  }, idle() {
    active = false;
    rawRms = 0;
    rms.textContent = '—';
    deflect();
  }, reset() {
    held = 0;
    this.idle();
    peak.textContent = '—';
  }};
}

function layoutMeters(panel) {
  const [dial, rightDial] = panel.querySelectorAll('.vu-window svg');
  const divider = panel.querySelector('.audio-settings');
  const readings = panel.querySelectorAll('.vu-readings');
  const layers = [...dial.querySelectorAll(':scope > rect')].map(rect => ({
    rect, width: rect.width.baseVal.value, top: rect.y.baseVal.value, height: rect.height.baseVal.value
  }));
  // Keep the viewBox fixed so only the housing extends into the upper margin.
  const observer = new ResizeObserver(() => {
    const bounds = dial.getBoundingClientRect();
    if (!bounds.width) return;
    // Measure from the fixed dial and divider, independent of previous translations.
    const midpoint = (bounds.bottom + divider.getBoundingClientRect().top) / 2;
    const frame = panel.getBoundingClientRect();
    const extra = Math.max(0, (bounds.top - frame.top) - (bounds.left - frame.left));
    // Stretch only the shared case and glass behind the two fixed dial viewBoxes.
    const scale = dial.getScreenCTM().d;
    const extension = extra / scale;
    const span = (rightDial.getBoundingClientRect().left - bounds.left) / scale;
    // Divide the unused glass equally around the two unscaled, numbered arcs.
    const marks = dial.querySelector('.vu-scale');
    const arc = marks.getBBox();
    const width = marks.getBoundingClientRect().width / scale;
    const gap = (458 + span - 2 * width) / 3;
    const inset = gap + width / 2;
    const center = arc.x + arc.width / 2;
    const offsets = [21 + inset - center, 479 - inset - center];
    [dial, rightDial].forEach((svg, i) => {
      const row = readings[i];
      const bottom = row.parentElement.getBoundingClientRect().bottom;
      // Keep the digital readouts apart when they nearly fill both columns.
      const cells = row.children;
      const spare = row.clientWidth - (cells[1].getBoundingClientRect().right - cells[0].getBoundingClientRect().left);
      const shift = Math.min(Math.abs(offsets[i] * scale), Math.max(0, spare / 2));
      row.style.translate = `${Math.sign(offsets[i]) * shift}px ${midpoint - bottom + row.getBoundingClientRect().height / 2}px`;
      svg.querySelector('.vu-dial').setAttribute('transform', `translate(${offsets[i]} 0)`);
      // Keep the legend readable without exceeding the lower rail on compact displays.
      const size = Math.min(2.2, Math.max(1, 1 / scale));
      svg.querySelector('.vu-jewel').setAttribute('transform', `scale(${size})`);
    });
    for (const {rect, width, top, height} of layers) {
      rect.setAttribute('width', width + span);
      rect.setAttribute('y', top - extension);
      rect.setAttribute('height', height + extension);
    }
  });
  observer.observe(panel.querySelector('.audio-deck'));
  observer.observe(dial.parentElement);
  for (const row of readings) observer.observe(row);
}

export function bindAudioTest(page, backend, dialog) {
  const panel = page.querySelector('#test-audio-output');
  const find = sel => panel.querySelector(sel);
  const [left,right] = [...panel.querySelectorAll('.audio-channel')].map((el,i) => meter(el,i ? 'RIGHT' : 'LEFT'));
  layoutMeters(panel);
  const [mode,frequency] = panel.querySelectorAll('select');
  const volume = find('[name=volume]');
  const gain = find('[name=meterGain]');
  const gainKey = '64u-manager.meter-gain-db';
  try {
    const saved = Number(localStorage.getItem(gainKey));
    if (Number.isInteger(saved) && saved >= Number(gain.min) && saved <= Number(gain.max)) gain.value = saved;
  } catch { /* Storage is optional. */ }
  function applySensitivity() {
    const db = gain.valueAsNumber;
    const text = (db < 0 ? '−' : db > 0 ? '+' : '') + Math.abs(db) + ' dB';
    gain.nextElementSibling.textContent = text;
    gain.setAttribute('aria-valuetext', text);
    const factor = mode.value === 'monitor' ? 10 ** (db / 20) : 1;
    left.setSensitivity(factor);
    right.setSensitivity(factor);
  }
  gain.oninput = () => {
    applySensitivity();
    try { localStorage.setItem(gainKey, gain.value); } catch { /* Session only. */ }
  };
  gain.ondblclick = () => {
    gain.value = 0;
    gain.oninput();
  };
  const start = find('[data-test=start]'), stop = find('[data-test=stop]');
  const status = find('[role=status]'), note = find('.test-note');
  const hint = note.textContent;
  let token, timer, last, controller, stopping, abortTimer;
  function report(text,state='') {
    status.textContent = text;
    status.dataset.state = state;
  }
  function controls() {
    mode.disabled = start.disabled = Boolean(token);
    stop.disabled = !token || stopping;
    volume.disabled = Boolean(token) || mode.value === 'monitor';
    frequency.disabled = volume.disabled || mode.value === 'sweep';
  }
  let routing = '';
  function showHint() {
    if (!token) {
      report('Not monitoring');
      note.textContent = mode.value === 'monitor' ? hint : 'Use an idle sampler and low speaker volume. Tones stop after about six seconds.';
    }
  }
  function reset() {
    left.reset();
    right.reset();
    routing = '';
    showHint();
  }
  mode.onchange = () => {
    gain.parentElement.hidden = mode.value !== 'monitor';
    volume.parentElement.hidden = mode.value === 'monitor';
    applySensitivity();
    controls();
    showHint();
  };
  mode.onchange();
  volume.oninput = () => { volume.nextElementSibling.textContent = volume.value + ' / 63'; };
  function finish() {
    if (!token || stopping) return;
    stopping = true;
    controls();
    report('Stopping…');
    clearInterval(timer);
    abortTimer = setTimeout(() => controller.abort(), 15000);
    void backend.request('audio-control', {token,stop:true}).catch(() => {});
  }
  function update({levels,step,pans,volumes,master}) {
    if (stopping) return;
    if (!Array.isArray(levels) || levels.length !== 4 ||
        levels.some(v => !Number.isFinite(v) || v < 0 || v > 1)) throw Error('Invalid mixer levels.');
    last = performance.now();
    panel.observation.count++;
    panel.observation.lastSample={levels,step,pans,volumes,master};
    left.set(levels[0], levels[1]);
    right.set(levels[2], levels[3]);
    report('Connected · Live','live');
    if (step) {
      const route = step[0] === 0 ? 'Left' : step[0] === 15 ? 'Right' : 'Both';
      routing = `L ${volumes[0]} / ${pans[0]} · R ${volumes[1]} / ${pans[1]} · Master ${master}`;
      note.textContent = `${route} · ${step[1]} Hz · ${routing}`;
    }
  }
  start.onclick = async () => {
    if (token || dialog.active || panel.hidden || page.hidden) return;
    const tone = mode.value !== 'monitor';
    if (tone && !await dialog.show({
      actionsClass: 'ui-button-group',
      title:'Start Audio Test?',
      note:'Lower the volume and save your work. Leave BASIC at READY. Stop other sound and memory expansion tasks. The test changes sound settings that cannot be restored and needs free memory. Check Technical Details first. Avoid reset and RESTORE. If disconnected, check the C64 before continuing.',
      fields:[technicalDetails('Lower speaker volume. Save work and leave stock BASIC at READY. Use only an idle REU and sampler with no cartridge conflicts. The test replaces unreadable voice settings at $DF20, swaps 16 REU bytes and uses $9000–$90FF. It mutes the voice and swaps back on timeout. Scratch RAM may remain after connection loss. Avoid reset and RESTORE. Mixer routing can blend channels.')],
      accept:'Start Test', focusCancel:true
    })) return;
    if (document.hidden || page.hidden || panel.hidden || token) return;
    reset();
    panel.observation={started:new Date().toISOString(),count:0,configuration:mode.selectedOptions[0].text,
      frequency:frequency.value,volume:volume.value,limit:tone?'Previous sounds cannot be restored.':'Listening mode does not change the sound settings.'};
    token = crypto.randomUUID();
    stopping = false;
    controls();
    controller = new AbortController();
    last = performance.now();
    report('Waiting for multicast…');
    let nextRenewal = last + 1000, timedOut = false;
    timer = setInterval(() => {
      const age = performance.now() - last;
      if (age > 850 && status.dataset.state === 'live') {
        left.idle();
        right.idle();
        report('Waiting for audio','error');
      }
      if (age > 15000) {
        timedOut = true;
        return finish();
      }
      if (performance.now() >= nextRenewal) {
        nextRenewal = performance.now() + 1000;
        void backend.request('audio-control',{token}).catch(error => console.warn('[audio] renewal failed:', error.message));
      }
    },200);
    try {
      await backend.request('audio-test',{token,confirmed:true,idleSampler:tone,mode:mode.value,
        frequency:Number(frequency.value),volume:Number(volume.value)},update,controller.signal);
      if (timedOut) throw Error('No audio readings received for 15s. Test stopped.');
      left.idle();
      right.idle();
      panel.observation.finished=true;
      report(tone ? 'Stopped · Check BASIC for READY' : 'Stopped');
      note.textContent = tone ? routing || 'No tone readings received.' : hint;
    } catch (error) {
      left.idle();
      right.idle();
      panel.observation.error=error.message;
      console.warn('[audio] stopped:', error.message);
      report(tone ? 'Tone test interrupted' : 'Audio unavailable','error');
      presentProblem(note, controller.signal.aborted ? 'Recovery unconfirmed. ' + error.message : error.message, 'audio');
    } finally {
      clearInterval(timer);
      clearTimeout(abortTimer);
      token = null;
      controls();
    }
  };
  find('[data-test=reset]').onclick = reset;
  stop.onclick = finish;
  return finish;
}
