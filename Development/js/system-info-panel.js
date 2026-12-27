// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
export function createSystemInfoPanel({panel, backend, showPageRefresh, simulated}) {
  const about = panel.closest('dialog');
  const button = panel.querySelector('button');
  const status = panel.querySelector('[role="status"]');
  const values = [...panel.querySelectorAll('[data-info]')];
  let address;
  let request = 0;

  function display(fields = {}, message = '') {
    for (const cell of values) {
      const value = fields[cell.dataset.info];
      cell.textContent = typeof value === 'string' && value.trim() ? value : 'Unavailable';
    }
    status.textContent = message;
    status.hidden = !message;
  }

  async function refresh({pageRefresh = false} = {}) {
    const id = ++request;
    const available = simulated || Boolean(address);
    button.disabled = true;
    display({}, available ? (pageRefresh ? '' : 'Loading system information…') : 'Connect to a device to view system information.');
    if (!available) return;
    const finish = pageRefresh ? showPageRefresh(panel) : undefined;
    try {
      const {fields, unavailable} = await backend.systemInfo();
      if (id !== request) return;
      display(fields, unavailable.length ? 'Could not retrieve ' + unavailable.join(' or ') + '.' : '');
    } catch (error) {
      if (id === request) { display({}, 'Unavailable'); presentProblem(status, error.message, 'connection'); }
    } finally {
      finish?.();
      if (id === request) button.disabled = false;
    }
  }

  button.addEventListener('click', () => refresh({pageRefresh: true}));
  return {
    refresh,
    setAddress(next) {
      if (next === address) return;
      address = next;
      if (about.open) void refresh();
      else {
        request++;
        display();
        button.disabled = true;
      }
    }
  };
}
