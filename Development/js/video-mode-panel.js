// SPDX-License-Identifier: CC0-1.0
import {createQuickSettingPanel} from './quick-setting-panel.js';

export function createVideoModePanel({panel, backend}) {
  return createQuickSettingPanel({panel,
    read: () => backend.request('video-status'),
    write: (value, state) => backend.request('video-change', {value, expected:state.current})
  });
}
