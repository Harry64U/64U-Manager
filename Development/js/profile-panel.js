// SPDX-License-Identifier: GPL-2.0-or-later
import {technicalDetails, explainProblem} from './user-messages.js';
import {activityAnchor, menuDivider} from './dialog.js';
import {createConfigurationEditor, profileRestoreNote} from './config-editor.js';

export function bindProfilePanel({panel, backend, dialog, element, framedSelect,
                                  bindLocationMenu, locationMenuItem, saveDownload, showActivity, onRestore, onLockChange}) {
  const status = panel.querySelector('[data-profile-status]');
  const empty = panel.querySelector('[data-profile-empty]');
  const close = panel.querySelector('[data-profile-close]');
  const restoreButton = panel.querySelector('[data-profile-restore]');
  const save = panel.querySelector('[data-profile-save]');
  const actions = panel.querySelector('[data-profile-actions]');
  const menu = panel.querySelector('#profile-actions');
  const select = panel.querySelector('[data-profile-select]');
  const lockState = panel.querySelector('[data-profile-lock]');
  const editorHost = panel.querySelector('[data-profile-editor-host]');
  const file = panel.querySelector('input[type=file]');
  select.parentElement.append(framedSelect(select));
  panel.querySelector('[data-profile-footer]').textContent = profileRestoreNote;

  let busy = false;
  let profiles = [];
  let selected;
  let editor;

  const emptyEditor = createConfigurationEditor({profileName: '', fields: []}, {element, framedSelect});
  const request = (action, args = {}) => backend.request(`profile-${action}`, args);
  const dirty = () => Boolean(editor?.draft().changes.length);
  const report = text => {
    status.textContent = text;
    status.hidden = !text;
  };

  function sync() {
    select.disabled = busy || profiles.length === 0;
    restoreButton.disabled = busy || !selected;
    save.disabled = busy || !selected || selected.locked || !dirty();
    save.title = !selected ? 'Use Actions to create or import a profile.' :
      selected.locked ? 'Duplicate the locked profile to edit a copy.' :
      !dirty() ? 'Edit a setting to save changes to the SD profile.' : 'Save changes to this SD profile.';
    restoreButton.title = selected ? 'Review the saved settings before restoring.' : 'Create or import a profile first.';
    actions.disabled = busy;
    close.disabled = busy;
    editorHost.inert = busy;
    if (busy) panel.setAttribute('aria-busy', 'true');
    else panel.removeAttribute('aria-busy');
    lockState.hidden = !selected;
    lockState.disabled = busy || !selected;
    if (selected) {
      lockState.setAttribute('aria-pressed', String(selected.locked));
      lockState.classList.toggle('ui-confirmed-button', selected.locked);
      lockState.lastElementChild.textContent = selected.locked ? 'Locked' : 'Unlocked';
    }
  }

  const showProfileActivity = (title, host) =>
    showActivity(title, host, undefined, 'ui-page-refresh-activity');

  async function run(title, operation, host = panel, notifyError) {
    if (busy) return;
    busy = true;
    sync();
    report('');
    try {
      await operation();
      return true;
    } catch (error) {
      if (notifyError) notifyError(error.message);
      else await dialog.show({title, note: explainProblem(error.message, 'profile'), fields:[technicalDetails(error.message)], accept: 'Close', kind:'error', dismissOnly: true, panelChrome: true, anchor: () => host});
    } finally {
      busy = false;
      sync();
    }
  }

  async function discardChanges() {
    return !dirty() || await dialog.show({
      title: 'Discard Profile Changes?', note: 'Unsaved edits to this profile will be discarded.',
      accept: 'Discard Changes', destructive: true, focusCancel: true, panelChrome: true
    });
  }

  const limits = 'Profiles exclude socket power and components, physical addresses, network, streams, modem, printer path and mounted media. Keep ROMs and files separately. SID routing restore depends on socket state.';

  function namePrompt(title, accept, initial = '', footerActions = false) {
    const label = element('label', undefined, 'ui-labeled-field ui-input-frame');
    const input = element('input');
    input.value = initial;
    input.required = true;
    input.maxLength = 80;
    input.pattern = '.*\\S.*';
    input.autofocus = true;
    label.append(element('span', 'Profile Name'), input);
    const fields = footerActions ? element('div', undefined, 'ui-dialog-panel-menu ui-combined-fields profile-create-fields') : label;
    if (footerActions) fields.append(label);
    return dialog.show({title, accept, note:footerActions ? limits : undefined, fields: [fields], panelChrome: true, footerActions,
      actionsClass: footerActions ? 'ui-equal-actions' : undefined, value: () => input.value.trim()});
  }

  async function restore(profile, host = panel, notify = report, activity = showProfileActivity) {
    const {id, name} = profile;
    async function apply(confirmation) {
      const dismiss = activity('Restoring Profile', host);
      try {
        return await request('restore', {id, confirmation});
      } finally {
        dismiss();
      }
    }
    let result = await apply();
    if (result.confirmation) {
      const actions = [`Restore “${name}”.`, limits];
      if (result.ejectDrives.length) {
        const drives = result.ejectDrives.map(drive => `Drive ${drive.toUpperCase()}`).join(' and ');
        actions.push(`Eject disks from ${drives}.`);
      }
      if (result.requiresReboot) actions.push('Reboot the C64. Any unsaved work will be lost.');
      const accepted = await dialog.show({title: 'Restore Profile?', note: actions.join(' '),
        accept: 'Restore Profile', destructive: true, focusCancel: true, panelChrome: true});
      if (!accepted) return;
      result = await apply(result.confirmation);
    }
    if (!result.applied) throw new Error('The C64U did not confirm the profile restore.');
    onRestore();
    const changed = Object.keys(result.changes).length;
    const characterConfigured = Object.hasOwn(result.changes['C64 and Cartridge Settings'] ?? {}, 'Char ROM');
    notify(changed ? `Restored ${name}.${characterConfigured ? ' Character ROM selector verified.' : ''}`
      : 'Already Matches');
  }

  function profileEditor(profile, options) {
    return createConfigurationEditor(options, {element, framedSelect, readOnly: profile.locked, onChange: sync});
  }

  function display(profile, nextEditor) {
    selected = profile;
    editor = nextEditor;
    select.value = selected?.id ?? '';
    editorHost.replaceChildren(editor?.fields ?? emptyEditor.fields);
    empty.hidden = profiles.length !== 0;
    sync();
  }

  async function refresh(preferred) {
    const result = await request('open', {preferred});
    profiles = result.profiles;
    select.replaceChildren(...(profiles.length
      ? profiles.map(profile => new Option(profile.name, profile.id))
      : [new Option('No profiles', '')]));
    const profile = profiles.find(item => item.id === result.selectedId);
    display(profile, profile && profileEditor(profile, result.options));
  }

  select.addEventListener('change', () => {
    const next = profiles.find(profile => profile.id === select.value);
    select.value = selected?.id ?? '';
    if (!next || next === selected) return;
    void run('Could not load profile', async () => {
      if (await discardChanges()) display(next, profileEditor(next, await request('edit-options', {id: next.id})));
    });
  });

  restoreButton.addEventListener('click', () => void run('Could not restore profile', async () => {
    if (dirty() && !await dialog.show({
      title: 'Restore Saved Profile?', note: 'Restore the saved version to the C64U and keep your unsaved edits in the editor.',
      accept: 'Restore Profile', focusCancel: true, panelChrome: true
    })) return;
    await restore(selected);
  }));

  save.addEventListener('click', () => void run('Could not save profile', async () => {
    const {id, name} = selected;
    await request('edit-settings', {id, ...editor.draft()});
    display(selected, profileEditor(selected, await request('edit-options', {id})));
    report(`Saved ${name}.`);
  }));

  const createProfile = async () => {
    if (!await discardChanges()) return;
    const name = await namePrompt('Create Profile', 'Create', '', true);
    if (name === null) return;
    const profile = await request('create', {name});
    await refresh(profile.id);
  };

  async function named(profile, command, title, accept, initial) {
    if (!await discardChanges()) return;
    const name = await namePrompt(title, accept, initial, command === 'duplicate');
    if (name === null) return;
    const updated = await request(command, {id: profile.id, name});
    await refresh(updated.id);
  }

  lockState.addEventListener('click', async () => {
    if (busy || !selected) return;
    const {id, locked} = selected;
    await run(locked ? 'Could not unlock profile' : 'Could not lock profile', async () => {
      if (!await discardChanges()) return;
      const updated = await request(locked ? 'unlock' : 'lock', {id});
      profiles = profiles.map(profile => profile.id === id ? updated : profile);
      selected = updated;
      editor?.reset(updated.locked);
      sync();
      onLockChange?.();
    });
    if (panel.open) lockState.focus({preventScroll: true});
  });

  function renderMenu() {
    const entries = [
      ['Create Profile', createProfile],
      ['Import Profile', () => file.click()],
    ];
    if (selected) {
      const {id, name, locked} = selected;
      entries.push(null);
      if (!locked) entries.push(['Rename Profile', () => named(selected, 'rename', 'Rename Profile', 'Rename', name)]);
      entries.push(
        ['Duplicate Profile', () => named(selected, 'duplicate', 'Duplicate Profile', 'Duplicate', `${name.slice(0, 75)} Copy`)],
        ['Export Profile', async () => {
          const document = await request('export', {id});
          const filename = name.replace(/[\\/:*?"<>|]/g, '_') + '.json';
          saveDownload(new Blob([JSON.stringify(document, null, 2) + '\n'],
            {type: 'application/json'}), filename, panel);
        }]
      );
      if (!locked) entries.push(null, ['Delete Profile', async () => {
        const edits = dirty() ? ' Unsaved edits will also be discarded.' : '';
        if (!await dialog.show({title: 'Delete Profile?', note: `Delete “${name}” from the C64U SD card?${edits}`,
          accept: 'Delete', destructive: true, focusCancel: true, panelChrome: true})) return;
        await request('delete', {id});
        await refresh();
      }]);
    }
    menu.replaceChildren(...entries.map(entry => {
      if (!entry) return menuDivider();
      const [label, action] = entry;
      return locationMenuItem(menu, actions, label, () => run(`Could not ${label.toLowerCase()}`, action));
    }));
  }

  bindLocationMenu(menu, actions, renderMenu);
  file.addEventListener('change', () => {
    const [fileToImport] = file.files;
    file.value = '';
    if (!fileToImport) return;
    void run('Could not import profile', async () => {
      if (fileToImport.size > 64 * 1024) throw new Error('Choose a profile JSON file no larger than 64 KiB.');
      let document;
      try {
        document = JSON.parse(await fileToImport.text());
      } catch {
        throw new Error('The selected file is not a valid profile JSON document.');
      }
      if (!await discardChanges()) return;
      const imported = await request('import', {profile: document});
      await refresh(imported.id);
    });
  });

  async function open(invoker, preferred = selected?.id, feedback = {}) {
    if (busy || dialog.active || panel.open) return;
    const owner = invoker.closest('dialog, .ui-page');
    const host = activityAnchor(invoker);
    const ready = await run('Could not load profiles', async () => {
      const activity = feedback.activity ?? showProfileActivity;
      const dismiss = activity('Loading Profiles', host);
      try {
        await refresh(preferred);
      } finally {
        dismiss();
      }
    }, host, feedback.error);
    if (ready && invoker.isConnected && !invoker.closest('[hidden]') &&
        invoker.closest('dialog, .ui-page') === owner &&
        (owner?.matches('dialog') ? owner.open : !document.querySelector('dialog:modal'))) {
      panel.showModal();
      // Keep the opening dimensions while the scrollable content and status change.
      const {width, height} = panel.getBoundingClientRect();
      panel.style.inlineSize = `${width}px`;
      panel.style.blockSize = `${height}px`;
      return true;
    }
    return false;
  }
  function closePanel() {
    if (busy) return;
    if (!dirty()) panel.close();
    else void run('Could not close profiles', async () => {
      if (await discardChanges()) {
        panel.close();
        display(selected);
      }
    });
  }
  close.addEventListener('click', closePanel);
  panel.addEventListener('close', () => {
    panel.style.removeProperty('inline-size');
    panel.style.removeProperty('block-size');
  });
  panel.addEventListener('cancel', event => {
    event.preventDefault();
    closePanel();
  });
  return {open, restore};
}
