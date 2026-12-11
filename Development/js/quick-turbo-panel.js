// SPDX-License-Identifier: CC0-1.0
import {createQuickSettingPanel} from './quick-setting-panel.js';

const formatSpeed = value => `${value.trim()} MHz`;
const modeName = 'Turbo Control';
const speedName = 'CPU Speed';

function turboState({fields}) {
  const mode = fields[modeName];
  const speed = fields[speedName];
  if (!mode?.values?.includes('Off') || !mode.values.includes('Manual') || !speed?.values) return null;
  const enabled = mode.current !== 'Off';
  return {
    values: speed.values,
    current: speed.current,
    summary: enabled && mode.current !== 'Manual' ? `${mode.current} · ${formatSpeed(speed.current)}` : undefined,
    enabled,
    mode: mode.current,
    speed: speed.current
  };
}

export function createQuickTurboPanel({panel, backend}) {
  const group = 'cpu';
  return createQuickSettingPanel({panel, format: formatSpeed,
    async read() {
      return turboState(await backend.request('configurations-read', {group}));
    },
    async write(value, state, power) {
      const turningOff = power && state.enabled;
      const values = {};
      const expected = {};
      if (power || state.enabled) {
        values[modeName] = turningOff ? 'Off' : 'Manual';
        expected[modeName] = state.mode;
      }
      if (!turningOff) {
        values[speedName] = value;
        expected[speedName] = state.speed;
      }
      return turboState(await backend.request('configurations-save', {group, values, expected}));
    }
  });
}
