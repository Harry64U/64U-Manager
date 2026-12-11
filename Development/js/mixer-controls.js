// SPDX-License-Identifier: CC0-1.0
export function addLevelIndicator(pill, select, values, pan, nativeValue = value => value) {
  function readLevel(value) {
    if (typeof value !== 'string') return NaN;
    if (pan) {
      if (value === 'Center') return 0;
      const side = /^(Left|Right) (\d+)$/i.exec(value);
      if (side) return Number(side[2]) * (side[1].toLowerCase() === 'left' ? -1 : 1);
    } else {
      const gain = /^([+-]?\d+) dB$/i.exec(value.trim());
      if (gain) return Number(gain[1]);
    }
    return NaN;
  }
  const levels = values.map(readLevel).filter(Number.isFinite);
  const minimum = Math.min(0, ...levels);
  const maximum = pan ? Math.max(0, ...levels) : Math.max(...levels);

  function update() {
    const level = readLevel(nativeValue(select.value));
    let start = '0%';
    let end = '0%';
    if (!pan) {
      if (Number.isFinite(level)) {
        const percent = 100 * 10 ** ((level - maximum) / 20);
        end = `max(var(--ui-level-minimum-volume-width), ${percent}%)`;
      }
    } else if (level === 0) {
      start = 'calc(50% - var(--ui-level-center-half-width))';
      end = 'calc(50% + var(--ui-level-center-half-width))';
    } else if (level < 0) {
      const extent = 50 * level / minimum;
      start = `${50 - extent}%`;
      end = '50%';
    } else if (level > 0) {
      const extent = 50 * level / maximum;
      start = '50%';
      end = `${50 + extent}%`;
    }
    pill.style.setProperty('--ui-level-start', start);
    pill.style.setProperty('--ui-level-end', end);
  }

  pill.classList.add('ui-level-select');
  centerMixerValue(select, update);
}

function centerMixerValue(select, onChange) {
  const display = document.createElement('span');
  display.className = 'ui-select-value';
  display.setAttribute('aria-hidden', 'true');
  select.after(display);

  function update() {
    display.textContent = select.selectedOptions[0]?.text.trim() ?? '';
    onChange();
  }
  select.addEventListener('input', update);
  select.addEventListener('change', update);
  update();
}

export function mixerRows(element, sources, masterVolume, audio) {
  const rows = [element('strong', 'Audio Source'), element('strong', 'Volume')];
  if (audio) rows.push(element('strong', 'Pan'));
  if (masterVolume) rows.push(element('span', 'Master Volume'), masterVolume);
  for (const {source, Vol, Pan} of sources.values()) {
    rows.push(element('span', source), Vol ?? element('span'));
    if (audio) rows.push(Pan ?? element('span'));
  }
  return rows;
}
