// SPDX-License-Identifier: CC0-1.0
import {createQuickSettingPanel} from './quick-setting-panel.js';

export function createJoystickPanel({panel, backend}) {
  return createQuickSettingPanel({panel,
    read: () => backend.request('joystick-status'),
    write: (value, state) => backend.request('joystick-change', {value, expected:state.current})
  });
}
