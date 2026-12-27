// SPDX-License-Identifier: GPL-2.0-or-later
const preferenceKey = '64u-manager.screen-colors';
const colors = new Map([
  ['storage', ['Soft Yellow', '--ui-drives-accent']],
  ['basic', ['Amber', '--ui-basic-accent']],
  ['configuration', ['Soft Green', '--ui-configuration-accent']],
  ['printer', ['Soft Purple', '--ui-printer-accent']],
  ['information', ['Soft Blue', '--ui-information-accent']],
  ['cyan', ['Cyan', '--ui-c64-cyan']],
  ['green', ['Green', '--ui-c64-green']],
  ['yellow', ['Yellow', '--ui-c64-yellow']],
  ['light-red', ['Light Red', '--ui-c64-light-red']],
  ['light-green', ['Light Green', '--ui-c64-light-green']],
  ['light-blue', ['Light Blue', '--ui-c64-light-blue']],
  ['light-gray', ['Light Gray', '--ui-basic-screen-text']],
  ['white', ['White', '--ui-white']],
]);

export function paintColorChoice(frame, color) {
  frame.style.setProperty('--ui-c64-choice', color);
  const hex = color.slice(1);
  const channels = hex.length === 3 ? [...hex].map(digit => digit.repeat(2)) : hex.match(/../g);
  const [r, g, b] = channels.map(channel => {
    const value = parseInt(channel, 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  frame.style.setProperty('--ui-c64-choice-ink', luminance > 0.179 ? '#000' : 'var(--ui-white)');
}

export function initializeScreenColors() {
  const root = document.documentElement;
  const theme = getComputedStyle(root);
  const buttons = [...document.querySelectorAll('.sidebar nav [data-page]')];
  const pages = buttons.map(button => {
    const key = button.dataset.page;
    return {
      key,
      label: button.textContent.trim(),
      variable: '--ui-screen-' + key + '-accent',
      defaultColor: getComputedStyle(button).getPropertyValue('--page-accent').trim(),
    };
  });

  // Retain the original preference for the quick controls now inside Settings.
  pages.splice(pages.findIndex(page => page.key === 'settings') + 1, 0, {
    key: 'quick-controls', label: 'Quick Controls', variable: '--ui-screen-quick-controls-accent',
    defaultColor: theme.getPropertyValue('--ui-c64-green').trim()
  });

  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(preferenceKey)) || {};
    saved['quick-controls'] ??= saved.dashboard;
  } catch {
    // Defaults remain available if browser storage is unavailable.
  }
  const selected = new Map(pages.filter(({key}) => colors.has(saved[key])).map(({key}) => [key, saved[key]]));

  function apply() {
    for (const {key, variable} of pages) {
      const token = colors.get(selected.get(key))?.[1];
      if (token) root.style.setProperty(variable, `var(${token})`);
      else root.style.removeProperty(variable);
    }
  }
  apply();

  return function bindPreferences(panel) {
    const allField = panel.querySelector('[data-screen-color-all]');
    const pageFields = panel.querySelector('[data-screen-color-pages]');
    function createChoice(container, name, initialLabel) {
      const label = document.createElement('label');
      label.className = 'ui-labeled-field ui-input-frame ui-color-pill';
      const caption = document.createElement('span');
      caption.textContent = name;
      const frame = document.createElement('span');
      frame.className = 'ui-select';
      const select = document.createElement('select');
      select.add(new Option(initialLabel, ''));
      for (const [key, [name]] of colors) select.add(new Option(name, key));
      frame.append(select);
      label.append(caption, frame);
      container.append(label);
      return select;
    }

    const all = createChoice(allField, 'All Screens', 'Choose Color');
    all.options[0].disabled = true;
    const controls = pages.map(page => ({...page, select: createChoice(pageFields, page.label, 'Default')}));
    const resolve = token => theme.getPropertyValue(token).trim();

    function render() {
      for (const {key, defaultColor, select} of controls) {
        const color = selected.get(key);
        const token = colors.get(color)?.[1];
        select.value = color ?? '';
        paintColorChoice(select.closest('label'), token ? resolve(token) : defaultColor);
      }
      const shared = selected.get(pages[0].key);
      const common = shared && pages.every(({key}) => selected.get(key) === shared) ? shared : '';
      all.value = common;
      paintColorChoice(all.closest('label'), resolve(common ? colors.get(common)[1] : '--panel-background'));
    }

    function commit() {
      apply();
      render();
      try {
        if (selected.size) localStorage.setItem(preferenceKey, JSON.stringify(Object.fromEntries(selected)));
        else localStorage.removeItem(preferenceKey);
      } catch {
        // Keep the selected accents for the current session.
      }
    }

    for (const {key, select} of controls) {
      select.addEventListener('change', () => {
        if (colors.has(select.value)) selected.set(key, select.value);
        else selected.delete(key);
        commit();
      });
    }
    all.addEventListener('change', () => {
      if (!colors.has(all.value)) return;
      for (const {key} of pages) selected.set(key, all.value);
      commit();
    });
    panel.querySelector('#restore-screen-colors').addEventListener('click', () => {
      selected.clear();
      commit();
    });
    render();
  };
}
