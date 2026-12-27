// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {positionDropdown} from './dialog.js';
export function createQuickSettingPanel({panel, read, write, format = value => value}) {
  const visible = () => Boolean(panel.closest('dialog[open], .ui-page:not([hidden])') || document.getElementById('settings-index')?.open);
  const refreshButton = panel.querySelector('header button');
  const speedTrigger = panel.querySelector('[data-speed-trigger]');
  const speedMenu = speedTrigger?.popoverTargetElement;
  const selectedText = panel.querySelector('[data-selected-text]');
  const choices = [...panel.querySelectorAll('[data-quick-choice]')];
  const toggle = panel.querySelector('[data-quick-toggle]');
  const feedback = panel.querySelector('[role="alert"]');
  let address;
  let state;
  let busy = false;

  function setDisabled(control, unavailable) {
    control.toggleAttribute('data-control-pending', busy && !unavailable);
    control.disabled = busy || unavailable;
  }

  function render() {
    panel.hidden = !state && !feedback.textContent;
    setDisabled(refreshButton, !address);
    for (const button of choices) {
      const active = button.value === state?.current;
      setDisabled(button, !address || !state?.values.includes(button.value));
      button.setAttribute('aria-pressed', String(active));
      button.classList.toggle('ui-confirmed-button', active);
    }
    if (toggle) {
      const on = Boolean(state?.enabled);
      setDisabled(toggle, !address || !state);
      toggle.textContent = on ? 'ON' : 'OFF';
      toggle.setAttribute('aria-pressed', String(on));
      toggle.classList.toggle('ui-confirmed-button', on);
    }
    if (speedMenu) {
      setDisabled(speedTrigger, !address || !state?.values.length);
      if (speedTrigger.disabled && speedMenu.matches(':popover-open')) speedMenu.hidePopover();
      speedTrigger.value = state?.current ?? '';
      speedTrigger.title = state?.summary ?? '';
      selectedText.textContent = state ? format(state.current) : '';
      speedMenu.replaceChildren(...(state?.values ?? []).map(value => {
        const option = document.createElement('button');
        option.type = 'button';
        option.tabIndex = -1;
        option.value = value;
        option.textContent = format(value);
        option.setAttribute('role', 'menuitemradio');
        option.setAttribute('aria-checked', String(!state.summary && value === state.current));
        return option;
      }));
    }
  }

  async function update(value, {background = false, power = false} = {}) {
    if (!address || busy || (!visible() && !background)) return;
    const target = address;
    busy = true;
    feedback.textContent = '';
    feedback.hidden = true;
    render();
    try {
      const result = value === undefined ? await read(state) : await write(value, state, power);
      if (address !== target) return;
      state = result;
    } catch (error) {
      if (address !== target) return;
      presentProblem(feedback, error.message, 'settings');
      feedback.hidden = false;
      if (value !== undefined) {
        try {
          const result = await read(state);
          if (address === target) state = result;
        } catch {
          if (address === target) state = undefined;
        }
      }
    } finally {
      busy = false;
      render();
      if (address !== target) void update(undefined, {background: true});
    }
  }

  const refresh = options => update(undefined, options);
  refreshButton.addEventListener('click', () => void refresh());
  if (speedMenu) {
    speedMenu.addEventListener('beforetoggle', event => {
      speedTrigger.setAttribute('aria-expanded', String(event.newState === 'open'));
    });
    speedMenu.addEventListener('toggle', () => {
      if (!speedMenu.matches(':popover-open')) return;
      positionDropdown(speedMenu, speedTrigger);
      (speedMenu.querySelector('[aria-checked="true"]') ?? speedMenu.firstElementChild)?.focus();
    });
    speedTrigger.addEventListener('keydown', event => {
      if (!['ArrowDown', 'ArrowUp'].includes(event.key) || speedMenu.matches(':popover-open')) return;
      event.preventDefault();
      speedMenu.showPopover({source: speedTrigger});
    });
    speedMenu.addEventListener('keydown', event => {
      const {key} = event;
      if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(key)) return;
      event.preventDefault();
      const options = [...speedMenu.children];
      const index = options.indexOf(document.activeElement);
      const next = key === 'Home' ? 0 : key === 'End' ? options.length - 1 :
        (index + (key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
      options[next]?.focus();
    });
    speedMenu.addEventListener('click', async event => {
      const option = event.target.closest('button');
      if (!option) return;
      speedMenu.hidePopover();
      if (option.value !== state.current || state.summary) await update(option.value);
      if (visible()) speedTrigger.focus({preventScroll: true});
    });
    speedMenu.addEventListener('focusout', event => {
      if (speedMenu.matches(':popover-open') && !speedMenu.contains(event.relatedTarget) && event.relatedTarget !== speedTrigger)
        speedMenu.hidePopover();
    });
  }
  for (const button of choices) {
    button.addEventListener('click', () => {
      if (button.value !== state?.current) void update(button.value);
    });
  }
  toggle?.addEventListener('click', () => void update(state.current, {power: true}));
  return {
    refresh,
    setAddress(next) {
      if (address === next) return;
      address = next;
      state = undefined;
      feedback.textContent = '';
      feedback.hidden = true;
      render();
      if (address) void refresh();
    }
  };
}
