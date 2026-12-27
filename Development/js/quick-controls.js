// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {activityAnchor} from './dialog.js';

export function createQuickControls({page, backend, dialog, profileEditor, machineActions}) {
  const select = page.querySelector('[data-quick-controls-profile]');
  const lock = page.querySelector('[data-quick-controls-lock]');
  const restore = page.querySelector('[data-quick-controls-restore]');
  const profilesPanel = activityAnchor(restore);
  const manage = page.querySelector('[data-quick-controls-manage]');
  const profileStatus = page.querySelector('[data-quick-controls-profile-status]');
  let address;
  let profiles = [];
  let restoring = false;
  let acting = false;
  const actionButtons = [...page.querySelectorAll('[data-quick-controls-action]')];
  let profileRequest = 0;
  page.querySelector('#open-vic-viewer').addEventListener('click', () => {
    window.open('/vic-viewer.html', '64u-vic-viewer', 'popup,width=1040,height=720')?.focus();
  });

  page.querySelector('#open-joystick-viewer').addEventListener('click', () => {
    const width = 600;
    const height = 280;
    const url = new URL('/vic-viewer.html?mode=joystick', location.href);
    const popup = window.open('', '64u-joystick-viewer', `popup,width=${width},height=${height}`);
    if (!popup) return;
    try {
      // Firefox sizes in zoomed CSS pixels. Keep enough room for the controls
      // and status even when the display uses a higher pixel density.
      const scale = Math.min(popup.devicePixelRatio, 1.2);
      const popupWidth = Math.round(width / scale);
      const popupHeight = Math.round(height / scale);
      if (popup.outerWidth !== popupWidth || popup.outerHeight !== popupHeight) {
        popup.resizeTo(popupWidth, popupHeight);
      }
      // Reopening the utility must keep the current controller session.
      if (popup.location.href !== url.href) popup.location.replace(url.href);
    } catch (error) {
      if (error.name !== 'SecurityError') throw error;
      popup.location = url.href;
    }
    popup.focus();
  });

  function message(text, kind = '') {
    if (kind === 'error') presentProblem(profileStatus, text, 'profile');
    else profileStatus.textContent = text;
    profileStatus.hidden = !text;
    profileStatus.dataset.kind = kind;
  }
  function showProfileActivity(text) {
    message(text, 'activity');
    return () => {
      if (profileStatus.dataset.kind === 'activity' && profileStatus.textContent === text) message('');
    };
  }
  const profileFeedback = {
    activity: showProfileActivity,
    error: text => message(text, 'error')
  };

  function updateSelection() {
    const profile = profiles.find(item => item.id === select.value);
    lock.textContent = profile ? (profile.locked ? 'Locked' : 'Unlocked') : '';
    lock.hidden = !profile;
    select.disabled = restoring || acting || !profile;
    restore.disabled = restoring || acting || !profile;
    manage.disabled = restoring || acting || !address;
    manage.title = address ? 'Create, import or edit SD profiles.' : 'Connect to your C64U first.';
    restore.title = profile ? 'Review this saved profile.' : 'Create or import a profile in Manage Profiles first.';
    for (const button of actionButtons) button.disabled = restoring || acting || !address;
    return profile;
  }

  async function refreshProfiles() {
    if (!page.isConnected || page.closest('[hidden]') || !address) return;
    const request = ++profileRequest;
    const preferred = select.value;
    try {
      const result = await backend.request('profile-list');
      if (request !== profileRequest) return;
      profiles = result;
      select.replaceChildren(...profiles.map(profile => new Option(profile.name, profile.id)));
      if (profiles.some(profile => profile.id === preferred)) select.value = preferred;
      message(profiles.length ? '' : 'No profiles saved.');
    } catch (error) {
      if (request !== profileRequest) return;
      profiles = [];
      select.replaceChildren();
      message(error.message, 'error');
    }
    updateSelection();
  }

  select.addEventListener('change', updateSelection);
  const canManage = () => Boolean(address && !restoring && !acting);
  function manageProfiles() {
    if (canManage()) return profileEditor.open(manage, select.value, profileFeedback);
  }
  manage.addEventListener('click', manageProfiles);
  restore.addEventListener('click', async () => {
    if (restoring || acting || dialog.active) return;
    const profile = updateSelection();
    if (!profile) return;
    restoring = true;
    updateSelection();
    message('');
    try {
      await profileEditor.restore(profile, profilesPanel, message, showProfileActivity);
    } catch (error) {
      profileFeedback.error(error.message);
    } finally {
      restoring = false;
      updateSelection();
    }
  });

  for (const button of actionButtons) {
    button.addEventListener('click', async () => {
      if (acting || restoring || dialog.active || !address) return;
      acting = true;
      updateSelection();
      try {
        await machineActions[button.dataset.quickControlsAction]();
      } finally {
        acting = false;
        updateSelection();
      }
    });
  }

  return {
    refreshProfiles, canManage, manageProfiles,
    setAddress(next) {
      if (next === address) return;
      address = next;
      profileRequest++;
      profiles = [];
      select.replaceChildren();
      message(address ? '' : 'Connect to a C64U.');
      updateSelection();
      void refreshProfiles();
    }
  };
}
