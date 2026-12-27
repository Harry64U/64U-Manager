// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
export function createReuPanel({page, backend, showActivity}) {
  const card = page.querySelector('.reu-controls');
  const feedback = page.querySelector('.drive-status');
  const refresh = page.querySelector('.drive-refresh');
  const toggle = card.querySelector('[role="switch"]');
  const size = card.querySelector('select');
  const alternateMode = card.querySelector('.reu-alternate-mode');
  let current;
  let busy = false;
  let finishNotice;
  let noticeTimer;

  function render() {
    refresh.disabled = busy;
    card.hidden = !current;
    if (!current) return;
    const mode = current.mode.current;
    const enabled = mode === 'Enabled';
    const normal = enabled || mode === 'Disabled';
    toggle.setAttribute('aria-checked', String(enabled));
    toggle.textContent = enabled ? 'ON' : 'OFF';
    toggle.hidden = !normal;
    toggle.disabled = busy || !current.mode.values.includes(enabled ? 'Disabled' : 'Enabled');
    size.replaceChildren(...current.size.values.map(value => new Option(value, value)));
    size.value = current.size.current;
    size.disabled = busy || !normal;
    alternateMode.hidden = normal;
    alternateMode.textContent = normal ? '' : mode;
  }

  async function update(field, value) {
    if (busy) return;
    busy = true;
    feedback.textContent = '';
    render();
    const message = field ? 'Updating REU' : 'Refreshing REU';
    clearTimeout(noticeTimer);
    if (finishNotice) page.querySelector('.ui-reu-activity > span').textContent = message;
    else finishNotice = showActivity(message, page, undefined, 'ui-reu-activity');
    const started = performance.now();
    try {
      current = field ? await backend.request('reu-change', {field, value,
        expected: {mode: current.mode.current, size: current.size.current}}) :
        await backend.request('reu-status');
    } catch (error) {
      presentProblem(feedback, error.message, 'settings');
      current = null;
    } finally {
      noticeTimer = setTimeout(() => {
        finishNotice();
        finishNotice = undefined;
      }, Math.max(0, 750 - (performance.now() - started)));
      busy = false;
      render();
    }
  }

  toggle.addEventListener('click', () => update('mode', current.mode.current === 'Enabled' ? 'Disabled' : 'Enabled'));
  size.addEventListener('change', () => update('size', size.value));
  return {
    refresh: () => update(),
    clear() {
      current = null;
      feedback.textContent = '';
      render();
    }
  };
}
