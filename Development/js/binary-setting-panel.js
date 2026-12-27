// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {UI_CONFIRMATION_MS} from './ui-timing.js';

export function createBinarySettingPanel({settingsActive, panel, read, write, showActivity, confirmationText}) {
  const toggle = panel.querySelector('[role="switch"]');
  const feedback = panel.querySelector('[role="alert"]');
  let current;
  let working = false;
  let refreshPending = false;
  let confirmationTimer;
  let finishConfirmation;

  function render() {
    const enabled = current === 'Enabled';
    toggle.hidden = current == null;
    toggle.textContent = enabled ? 'ON' : 'OFF';
    toggle.setAttribute('aria-checked', String(enabled));
    toggle.disabled = working;
    panel.setAttribute('aria-busy', String(working));
  }

  async function update(value) {
    if (!settingsActive() || panel.parentElement.closest('[hidden]')) return;
    if (working) {
      if (value === undefined) refreshPending = true;
      return;
    }
    working = true;
    feedback.hidden = true;
    if (value === undefined) current = undefined;
    render();
    const changing = value !== undefined;
    try {
      current = changing
        ? await write(value, current)
        : await read();
      panel.hidden = current === null;
      if (changing) {
        clearTimeout(confirmationTimer);
        const message = confirmationText(current);
        if (finishConfirmation) panel.querySelector('.operation-activity > span').textContent = message;
        const dismiss = finishConfirmation ?? showActivity(message, panel);
        panel.querySelector('.operation-activity').classList.add('ui-confirmation-popup');
        finishConfirmation = dismiss;
        confirmationTimer = setTimeout(() => {
          dismiss();
          finishConfirmation = undefined;
        }, UI_CONFIRMATION_MS);
      }
    } catch (error) {
      presentProblem(feedback, error.message, 'settings');
      feedback.hidden = false;
    } finally {
      working = false;
      render();
      if (refreshPending) {
        refreshPending = false;
        void update();
      }
    }
  }

  const refresh = () => update();
  toggle.addEventListener('click', () => update(current === 'Enabled' ? 'Disabled' : 'Enabled'));
  render();
  return {refresh};
}
