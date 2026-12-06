// SPDX-License-Identifier: CC0-1.0
export function createJoystickPanel({panel, backend}) {
  const settings = panel.closest('#settings-page');
  const refreshButton = settings.querySelector('.joystick-refresh');
  const modes = [...panel.querySelectorAll('.joystick-modes button')];
  const feedback = panel.querySelector('.joystick-error');
  let address;
  let state;
  let busy = false;

  function render() {
    refreshButton.disabled = !address || busy;
    for (const button of modes) {
      button.disabled = !address || busy || !state?.values.includes(button.value);
      const active = button.value === state?.current;
      button.setAttribute('aria-pressed', String(active));
      button.classList.toggle('ui-confirmed-button', active);
      if (button.value === 'Swapped') button.textContent = active ? 'Swapped' : 'Swap Joysticks';
    }
  }

  async function update(value) {
    if (!address || busy || settings.hidden) return;
    const target = address;
    busy = true;
    feedback.hidden = true;
    render();
    try {
      const result = value ? await backend.request('joystick-change', {value}) :
        await backend.request('joystick-status');
      if (address === target) state = result;
    } catch (error) {
      state = undefined;
      feedback.textContent = error.message;
      feedback.hidden = false;
    } finally {
      busy = false;
      render();
      if (address && address !== target) void update();
    }
  }

  const refresh = () => update();
  refreshButton.addEventListener('click', refresh);
  for (const button of modes) button.addEventListener('click', () => update(button.value));
  panel.hidden = false;
  return {
    refresh,
    setAddress(next) {
      if (address === next) return;
      address = next;
      state = undefined;
      feedback.hidden = true;
      render();
      if (address) void refresh();
    }
  };
}
