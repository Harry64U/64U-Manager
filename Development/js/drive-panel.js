// SPDX-License-Identifier: CC0-1.0
// PC Edition adapter for the R28 graphical floppy drive cards.
import {diskDriveTypes, formatOf, formatStoragePath, formatStoragePathMessage} from './model.js';
import {requestDiskMount} from './disk-mount.js';
import {showPanelActivity} from './dialog.js';
import {renderBreadcrumb} from './breadcrumb.js';
import {fileListTable} from './file-list.js';
import {UI_CONFIRMATION_MS} from './ui-timing.js';

const slots = [8, 9, 10, 11, 12, 13, 14, 15];
const accessLabels = {readwrite: 'Read-Write', readonly: 'Read-Only', unlinked: 'Temporary Writes'};
const softwareDriveModes = ['Enabled', 'Disabled', 'UCI Only'];

function driveError(message) {
  return formatStoragePathMessage(message).replace(/\b(?:Command Interface|SoftIEC|UCI(?: Only)?|Ultimate Software Only)\b(?: settings?)?/gi,
    'device setting');
}

function supports(drive, entry) {
  const required = diskDriveTypes[formatOf(entry)];
  if (drive.typeSelection !== 'Auto') return required === drive.type && required === drive.typeSelection;
  return required === drive.type || drive.types.includes(required);
}

export function createDrivePanel({page, backend, dialog, element, button, label, framedSelect, entryRow, showActivity, showPageRefresh, rememberRecent,
  resetButton, rebootButton, canControlMachine, pickMappedStorage, refreshMappedStorage, refreshCommandInterface, openDriveOptions}) {
  const panel = page.querySelector('.drive-panel');
  const cards = page.querySelector('.drive-cards');
  const refreshButton = page.querySelector('.drive-refresh');
  resetButton.hidden = rebootButton.hidden = false;
  let current = [];
  let working = false;
  let choosingMapping = false;
  let selectedPartition;

  function select(items, value, format = item => item) {
    const control = element('select');
    for (const item of items) control.add(new Option(format(item), item));
    if (!items.includes(value)) control.add(new Option(format(value), value));
    control.value = value;
    return control;
  }

  function driveCard(drive) {
    const software = drive.id === 'softiec';
    const title = element('h2', software ? 'Virtual Hard Drive' : 'Virtual Floppy Drive ' + drive.id.toUpperCase());
    if (software) title.title = 'Makes a C64U folder or DNP image available as a C64 drive';
    const card = element('article', undefined, 'drive-card ' + (software ? 'hard-drive' : 'floppy-drive'));
    card.dataset.drive = drive.id;
    const identity = element('div', undefined, 'drive-identity');
    identity.append(title);
    const enabled = software ? drive.mode === 'Enabled' : drive.enabled;
    const toggle = button(enabled ? 'ON' : 'OFF', () => {
      if (working) return;
      toggle.textContent = enabled ? 'OFF' : 'ON';
      toggle.setAttribute('aria-checked', String(!enabled));
      return software
        ? change(drive, 'mode', enabled ? 'Disabled' : 'Enabled')
        : change(drive, 'enabled', !enabled);
    });
    toggle.classList.add('drive-toggle', 'state-switch');
    toggle.setAttribute('role', 'switch');
    toggle.setAttribute('aria-label', title.textContent);
    toggle.setAttribute('aria-checked', String(enabled));
    toggle.disabled = working || Boolean(drive.image) || (software && !softwareDriveModes.includes(drive.mode));
    const options = button(software ? 'Diagnostics' : 'Options', () => {
      if (working) return;
      openDriveOptions(options, software ? 'iec-diagnostics' : `drive-${drive.id}-options`, {
        show: (host, message) => showDriveActivity(message, drive.id, host),
        error: message => showDriveError(driveError(message), drive.id)
      });
    });
    options.classList.add('ui-action-button');
    options.setAttribute('aria-label', software ? 'IEC Diagnostics' : `Drive ${drive.id.toUpperCase()} Options`);
    options.setAttribute('aria-haspopup', 'dialog');
    options.disabled = working;
    const optionsSlot = element('div', undefined, 'drive-options-slot');
    optionsSlot.append(options);
    identity.append(optionsSlot, toggle);
    const number = select(drive.numbers, drive.number, value => `Drive ${value}`);
    number.setAttribute('aria-label', 'Drive Number');
    number.disabled = working || Boolean(drive.image) || !drive.numbers.some(value => value !== drive.number);
    number.addEventListener('change', () => {
      if (working) number.value = String(drive.number);
      else void change(drive, 'number', Number(number.value));
    });
    const numberField = label('', number);
    numberField.classList.add('drive-number-field');
    if (software) {
      const partitions = [...drive.partitions].sort((a, b) => a.id - b.id);
      const picker = element('select');
      picker.setAttribute('aria-label', 'Virtual Hard Drive partition');
      const frame = element('span', undefined, 'ui-select storage-drive-partition-select');
      frame.append(picker);
      const labels = {SD: 'Internal SD', USB2: 'Internal USB', USB0: 'External USB0', USB1: 'External USB1',
        TEMP: 'Temp', FLASH: 'Flash'};
      for (const part of partitions) {
        const [volume, ...parts] = part.path.split('/').filter(Boolean);
        const root = volume?.toUpperCase();
        const name = [root === 'TEMP' ? 'Temp (RAM Disk)' : labels[root] ?? volume, ...parts].join(' / ');
        const option = new Option(part.id + ' · ' + name, part.id);
        option.title = option.text;
        picker.add(option);
      }
      if (!partitions.length) picker.add(new Option('No mapped partitions', ''));
      const selected = partitions.find(part => part.id === selectedPartition) ??
        partitions.find(part => selectedPartition === undefined || part.id > selectedPartition) ?? partitions.at(-1);
      picker.value = selected ? String(selected.id) : '';
      const unavailable = working || choosingMapping;
      picker.disabled = unavailable || !selected;
      const add = mappingButton('Add Partition', drive, 'add');
      add.disabled ||= partitions.length >= 255;
      const getPartition = () => partitions.find(part => String(part.id) === picker.value);
      const edit = mappingButton('Change…', drive, 'change', getPartition);
      const remove = mappingButton('Remove', drive, 'remove', getPartition);
      function updateSelection() {
        selectedPartition = getPartition()?.id;
        frame.title = picker.selectedOptions[0].text;
        edit.disabled = remove.disabled = unavailable || selectedPartition === undefined;
        if (selectedPartition !== undefined) {
          edit.setAttribute('aria-label', 'Change partition ' + selectedPartition);
          remove.setAttribute('aria-label', 'Remove partition ' + selectedPartition);
        }
      }
      picker.addEventListener('change', () => {
        if (working) picker.value = String(selectedPartition ?? '');
        else updateSelection();
      });
      updateSelection();
      const storage = element('div', undefined, 'drive-image storage-drive-mapped');
      storage.append(frame, add, edit, remove);
      const controls = element('div', undefined, 'drive-controls');
      const save = button('Save Partitions', () => void saveMappings(drive));
      save.className = 'storage-drive-save';
      save.title = 'Save all mapped partitions for the next C64U startup';
      save.disabled = unavailable || !partitions.length;
      controls.append(numberField, save);
      const storageArea = element('div', undefined, 'drive-storage');
      storageArea.append(storage);
      card.append(identity, storageArea, controls);
      return card;
    }

    const filename = drive.image.split('/').at(-1);
    const image = element('p', undefined, 'drive-image');
    const media = element('span', filename || 'No Disk Loaded');
    if (filename) {
      media.title = drive.image;
      const access = element('span', accessLabels[drive.mountMode] || 'Access Not Reported', 'drive-access');
      access.title = drive.mountMode ? 'Mode selected when mounted in this 64U Manager session' :
        'The stock drive status does not report disk access mode';
      image.append(media, access);
    } else image.append(media);

    const typeStatus = !filename && drive.typeSelection === 'Auto' ? 'Auto' : 'Active: ' + drive.type;
    image.append(element('span', typeStatus, 'drive-access'));

    const type = select(['Auto', '1541', '1571', '1581'], drive.typeSelection);
    for (const option of type.options) {
      option.disabled = option.value !== 'Auto' && option.value !== drive.type &&
        (Boolean(drive.image) || !drive.enabled || !drive.types.includes(option.value));
    }
    type.setAttribute('aria-label', 'Drive Type');
    type.disabled = working;
    type.addEventListener('change', () => {
      if (working) type.value = drive.typeSelection;
      else void change(drive, 'type', type.value);
    });
    const load = button('Load', () => update(() => mount(drive), undefined, false, drive.id));
    load.disabled = working || !drive.enabled;
    const eject = button('Eject', () => change(drive, 'eject'));
    eject.classList.add('drive-eject');
    eject.disabled = working || !drive.image;
    const controls = element('div', undefined, 'drive-controls');
    controls.append(numberField, type, load, eject);
    card.append(identity, image, controls);
    return card;
  }

  function render() {
    if (!current.length) {
      cards.replaceChildren();
      return;
    }
    const panels = slots.map(number => {
      const assigned = current.filter(drive => drive.number === number);
      const slot = element('div', undefined, 'drive-slot');
      slot.dataset.driveSlot = number;
      slot.setAttribute('role', 'group');
      slot.setAttribute('aria-label', 'IEC ' + number);
      if (assigned.length) slot.append(...assigned.map(driveCard));
      else {
        const card = element('article', undefined, 'drive-card');
        const identity = element('div', undefined, 'drive-identity');
        identity.append(element('h2', 'Unassigned'));
        const controls = element('div', undefined, 'drive-controls');
        const numberField = element('div', undefined, 'unassigned-drive-number drive-number-field');
        numberField.append(element('span', `Drive ${number}`, 'unassigned-value'));
        controls.append(numberField);
        card.append(identity, controls);
        slot.append(card);
      }
      return slot;
    });
    const outside = current.filter(drive => !slots.includes(drive.number));
    for (const drive of outside) {
      const slot = element('div', undefined, 'drive-slot');
      slot.append(element('p', 'IEC ' + drive.number), driveCard(drive));
      panels.push(slot);
    }
    cards.replaceChildren(...panels);
  }

  function driveAnchor(driveId) {
    return (driveId && cards.querySelector(`[data-drive="${CSS.escape(driveId)}"]`)) || page.closest('main');
  }

  function driveTitle(driveId) {
    return driveId ? driveAnchor(driveId).querySelector(':scope > .drive-identity h2')?.textContent ?? 'Drives' : 'Drives';
  }

  function showDriveActivity(message, driveId, host = page) {
    return showPanelActivity(host, () => page.hidden ? null : driveAnchor(driveId), driveTitle(driveId), message);
  }

  async function update(work, message, showDuringWork = false, driveId, confirmation) {
    if (working) return;
    working = true;
    let activity;
    const showProgress = () => {
      if (activity) return;
      refreshButton.disabled = resetButton.disabled = rebootButton.disabled = true;
      render();
      activity = !work
        ? {close: showPageRefresh(page)}
        : page.hidden && showDuringWork && !driveId
          ? {close: showActivity(message)}
          : showDriveActivity(message, driveId);
    };
    if (!work || showDuringWork) showProgress();
    let failure;
    try {
      if (await work?.() === false) {
        working = false;
        return;
      }
    } catch (error) {
      failure = error.message;
    }
    try {
      current = await backend.request('drive-status');
    } catch (error) {
      if (!failure && !driveId) current = [];
      failure = [failure, error.message].filter(Boolean).join(' ');
    } finally {
      working = false;
      if (activity) refreshButton.disabled = resetButton.disabled = rebootButton.disabled = false;
      render();
    }
    const notice = confirmation ?? (current.length ? '' : 'No emulated drives reported.');
    if (activity && !failure && notice) {
      if (activity.update) activity.update(notice);
      else {
        activity.close();
        activity = showDriveActivity(notice, driveId);
      }
      setTimeout(activity.close, UI_CONFIRMATION_MS);
    } else activity?.close();
    if (failure) await showDriveError(driveError(failure), driveId);
  }

  async function showDriveError(note, driveId) {
    while (dialog.active) {
      await new Promise(resolve => dialog.dialog.addEventListener('close', resolve, {once: true}));
    }
    const partitionSaveError = 'The C64U did not show the expected menu. No partition save could be confirmed.';
    const centered = driveId === 'softiec' && note.includes(partitionSaveError);
    return dialog.show({
      title: driveTitle(driveId) + ' Error',
      note: centered ? note.replace(partitionSaveError, 'The C64U did not show the expected menu.\nNo partition save could be confirmed.') : note,
      accept: 'Close', centered, dismissOnly: true, panelChrome: true,
      anchor: page.hidden ? undefined : driveAnchor(driveId)
    });
  }

  function change(expected, action, value) {
    return update(() => backend.request('drive-change', {expected, action, value}), undefined, false, expected.id);
  }

  async function saveMappings(drive) {
    if (working || choosingMapping || dialog.active || !canControlMachine()) return;
    await update(
      () => backend.request('virtual-drive-save-partitions', {expected: drive.partitions}),
      'Saving Virtual Hard Drive partitions', true, drive.id, 'Partitions saved');
  }

  function mappingButton(text, drive, operation, getPartition) {
    const control = button(text, async () => {
      if (working || choosingMapping || dialog.active || !canControlMachine()) return;
      choosingMapping = true;
      control.disabled = true;
      try {
        await editMapping(drive, operation, getPartition?.());
      } finally {
        choosingMapping = false;
        render();
      }
    });
    control.disabled = working || choosingMapping;
    return control;
  }

  async function editMapping(drive, operation, part) {
    const args = {operation, partition: part?.id, expected: drive.partitions};
    if (operation === 'remove') {
      if (!await dialog.show({
        title: 'Remove Virtual Hard Drive partition ' + part.id + '?',
        note: formatStoragePath(part.path) + ' will stay on storage.',
        accept: 'Remove Partition', focusCancel: true
      })) return;
    } else {
      const selection = await pickMappedStorage();
      if (!selection) return;
      const {location, name, displayPath} = selection;
      if (part?.path.replace(/\/+$/, '').toLowerCase() === displayPath.toLowerCase()) return;
      if (part && !await dialog.show({
        title: 'Replace Virtual Hard Drive mapping?',
        fields: [element('p', 'Current: ' + formatStoragePath(part.path)), element('p', 'New: ' + formatStoragePath(displayPath))],
        accept: 'Replace Mapping', focusCancel: true
      })) return;
      Object.assign(args, {location, name});
    }
    let startConfirmed = false;
    try {
      if (!await backend.request('virtual-drive-companion')) {
        startConfirmed = await dialog.show({
          title: 'Virtual Hard Drive Setup',
          note: 'The C64 will reset to run the Virtual HD utility, then return to BASIC.\n\nAny unsaved work will be lost.',
          accept: 'Continue', acceptClass: 'reset-confirmation', centered: true, focusCancel: true
        });
        if (!startConfirmed) return;
      }
    } catch (error) {
      await showDriveError(driveError(error.message), drive.id);
      return;
    }
    await update(async () => {
      const result = await backend.request('virtual-drive-map', {...args, startConfirmed});
      if (operation === 'add') selectedPartition = result.partition;
      await refreshMappedStorage();
    }, 'Updating Virtual Hard Drive mapping', true, drive.id);
    void refreshCommandInterface();
  }

  const refresh = () => update(null);
  refreshButton.addEventListener('click', refresh);
  async function reset() {
    if (working || dialog.active || !canControlMachine()) return false;
    const confirmed = await dialog.show({
      title: 'Reset C64',
      note: 'Reset the C64 and end the running program\nMounted Disks and Cartridges are Preserved',
      accept: 'Reset C64', acceptClass: 'reset-confirmation', destructive: true
    });
    if (!confirmed) return false;
    await update(() => backend.request('machine-reset', {confirmed: true}), 'Resetting C64', true);
    return true;
  }

  async function reboot() {
    if (working || dialog.active || !canControlMachine()) return false;
    const eject = element('button', 'Eject Virtual Floppy Disks & Reboot C64', 'primary reboot-confirmation reboot-eject');
    eject.type = 'submit';
    eject.value = 'eject-and-reboot';
    const options = await dialog.show({
      title: 'Reboot C64',
      note: 'Reboot the C64 and Remove any Active Cartridge',
      accept: 'Reboot Only', acceptClass: 'reboot-confirmation', destructive: true,
      alternate: eject,
      value: selection => ({confirmed: true, ejectFloppies: selection === eject.value})
    });
    if (!options) return false;
    await update(() => backend.request('machine-reboot', options), 'Rebooting C64', true);
    return true;
  }

  async function ejectFloppies() {
    if (working || dialog.active || !canControlMachine()) return false;
    if (!await dialog.show({
      title: 'Eject All Virtual Floppy Disks?',
      note: 'Eject mounted disk images from both virtual floppy drives.',
      accept: 'Eject All', focusCancel: true, panelChrome: true
    })) return false;
    await update(() => backend.request('drive-eject-all', {confirmed: true}));
    return true;
  }

  resetButton.addEventListener('click', reset);
  rebootButton.addEventListener('click', reboot);

  async function mount(drive) {
    const volumes = await backend.volumes();
    if (!volumes.length) throw new Error('No storage volumes are available.');
    const volume = element('select');
    const browser = element('div', undefined, 'table-frame ui-scroll-list folder-chooser-list');
    browser.tabIndex = 0;
    browser.setAttribute('role', 'region');
    browser.setAttribute('aria-label', 'Folders and disk images');
    const table = fileListTable('ui-file-list--compact ui-file-list--disk', ['Name', 'Type', 'Size']);
    const [rows] = table.tBodies;
    browser.append(table);
    const up = button('Up', () => navigate(path.slice(0, -1)));
    const mode = element('select');
    mode.add(new Option('Read-Write', 'readwrite'));
    mode.add(new Option('Read-Only', 'readonly'));
    up.classList.add('ui-action-button');
    const breadcrumb = element('div');
    const pathRow = element('div', undefined, 'drive-mount-path');
    pathRow.append(breadcrumb, up);
    const fields = element('div', undefined, 'ui-combined-fields ui-dialog-panel-menu drive-mount-fields');
    const pill = (text, control) => {
      const field = element('label', undefined, 'ui-labeled-field');
      field.append(element('span', text), framedSelect(control));
      return field;
    };
    fields.append(pill('Storage Volume', volume), pathRow, browser, pill('Disk Access', mode));
    let path = [];
    let listedVolume;
    let selectedDisk;
    let preferredMode = mode.value;
    for (const item of volumes) volume.add(new Option(item.label, item.id));
    volume.value = volumes.find(item => item.id.toLowerCase() === 'usb2')?.id ?? volumes[0].id;

    async function navigate(next) {
      const id = volume.value;
      const storage = volumes.find(item => item.id === id);
      const focusList = browser.contains(document.activeElement) || breadcrumb.contains(document.activeElement) ||
        document.activeElement === up;
      for (const control of [volume, up, mode, dialog.accept]) control.disabled = true;
      browser.inert = breadcrumb.inert = true;
      dialog.error.hidden = true;
      try {
        const entries = await backend.list({volume: id, path: next});
        if (!fields.isConnected) return;
        path = next;
        listedVolume = id;
        renderBreadcrumb(breadcrumb, [storage.label, ...path], index => navigate(path.slice(0, index)));
        selectedDisk = undefined;
        const visible = entries.filter(entry => entry.directory || supports(drive, entry));
        rows.replaceChildren(...visible.map(entry => {
          const row = entryRow(entry);
          row.querySelector('.modified-cell').remove();
          row.tabIndex = 0;
          const choose = () => {
            rows.querySelector('.selected')?.classList.remove('selected');
            row.classList.add('selected');
            selectedDisk = entry.directory ? undefined : entry.name;
            dialog.accept.disabled = !selectedDisk;
          };
          row.addEventListener('click', () => {
            row.focus();
            choose();
          });
          if (entry.directory) row.addEventListener('dblclick', () => navigate([...path, entry.name]));
          row.addEventListener('keydown', event => {
            if (event.key !== 'Enter' && event.key !== ' ') return;
            event.preventDefault();
            if (entry.directory && event.key === 'Enter') void navigate([...path, entry.name]);
            else choose();
          });
          return row;
        }));
        if (!visible.length) {
          const cell = rows.insertRow().insertCell();
          cell.colSpan = table.tHead.rows[0].cells.length;
          cell.className = 'empty';
          cell.textContent = 'No folders or compatible disk images.';
        }
        browser.scrollTop = 0;
        mode.value = storage.writable ? preferredMode : 'readonly';
      } catch (error) {
        if (!fields.isConnected) return;
        if (listedVolume) volume.value = listedVolume;
        dialog.error.textContent = error.message;
        dialog.error.hidden = false;
      } finally {
        if (fields.isConnected) {
          volume.disabled = false;
          browser.inert = breadcrumb.inert = false;
          mode.disabled = !volumes.find(item => item.id === listedVolume)?.writable;
          up.disabled = !path.length;
          dialog.accept.disabled = !selectedDisk;
          if (focusList && dialog.dialog.open && document.activeElement === document.body) browser.focus();
        }
      }
    }

    volume.addEventListener('change', () => navigate([]));
    mode.addEventListener('change', () => { preferredMode = mode.value; });
    const result = dialog.show({
      title: 'Load Disk Image — Drive ' + drive.id.toUpperCase(),
      note: drive.image ? 'This replaces ' + drive.image.split('/').at(-1) + '.' : undefined,
      fields: [fields],
      accept: 'Load',
      acceptDisabled: true,
      footerActions: true,
      anchor: driveAnchor(drive.id),
      minTop: () => page.querySelector('.section-title').getBoundingClientRect().bottom +
        parseFloat(getComputedStyle(page).rowGap),
      value: () => ({location: {volume: listedVolume, path}, name: selectedDisk, drive: drive.id,
        mountMode: mode.value, expectedImage: drive.image, expectedType: drive.type})
    });
    void navigate([]);
    const selected = await result;
    if (!selected?.name) return false;
    if (!await requestDiskMount(dialog, args => backend.request('drive-mount', args), selected)) return false;
    rememberRecent?.(selected.location, selected.name);
  }

  return {refresh, machineActions: {floppies: ejectFloppies}};
}
