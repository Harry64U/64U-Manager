// SPDX-License-Identifier: CC0-1.0
// PC Edition adapter for the R28 graphical floppy drive cards.
const imageTypes = {d64: '1541', g64: '1541', d71: '1571', g71: '1571', d81: '1581'};
const slots = [8, 9, 10, 11, 12, 13, 14, 15];
const accessLabels = {readwrite: 'Read-Write', readonly: 'Read-Only', unlinked: 'Temporary Writes'};

function supports(type, name) {
  const required = imageTypes[name.split('.').at(-1).toLowerCase()];
  return required === type || (required === '1541' && type === '1571');
}

export function createDrivePanel({page, backend, dialog, element, button, label, showActivity, rememberRecent, resetButton, rebootButton, canControlMachine}) {
  const panel = page.querySelector('.drive-panel');
  const cards = page.querySelector('.drive-cards');
  const status = page.querySelector('.drive-status');
  const refreshButton = page.querySelector('.drive-refresh');
  resetButton.hidden = rebootButton.hidden = false;
  let current = [];
  let working = false;
  let selectedPartition;

  function select(items, value) {
    const control = element('select');
    for (const item of items) control.add(new Option(item, item));
    if (!items.includes(value)) control.add(new Option(value, value));
    control.value = value;
    return control;
  }

  function driveCard(drive) {
    const software = drive.id === 'softiec';
    const title = element('h2', software ? 'Virtual Hard Drive' : 'Virtual Floppy Drive ' + drive.id.toUpperCase());
    const card = element('article', undefined, 'drive-card ' + (software ? 'hard-drive' : 'floppy-drive'));
    card.dataset.drive = drive.id;
    const identity = element('div', undefined, 'drive-identity');
    identity.append(title);
    if (software) {
      const status = element('div', drive.enabled ? 'ON' : 'OFF', 'state-switch softiec-status');
      status.dataset.enabled = String(drive.enabled);
      identity.append(status);
    } else {
      const toggle = button(drive.enabled ? 'ON' : 'OFF', () => change(drive, 'enabled', !drive.enabled));
      toggle.classList.add('drive-toggle', 'state-switch');
      toggle.setAttribute('role', 'switch');
      toggle.setAttribute('aria-label', title.textContent);
      toggle.setAttribute('aria-checked', String(drive.enabled));
      toggle.disabled = working || Boolean(drive.image);
      identity.append(toggle);
    }
    const number = select(drive.numbers, drive.number);
    number.disabled = working || Boolean(drive.image) || !drive.numbers.some(value => value !== drive.number);
    number.addEventListener('change', () => change(drive, 'number', Number(number.value)));
    if (software) {
      let readout;
      if (drive.partitions.length) {
        readout = element('select', undefined, 'drive-image partition-select');
        readout.setAttribute('aria-label', 'Virtual Hard Drive Partitions');
        for (const {id, path} of drive.partitions) {
          const [volume, ...parts] = path.split('/').filter(Boolean);
          const labels = {SD: 'Internal SD', USB2: 'Internal USB', USB0: 'External USB0', USB1: 'External USB1',
            TEMP: 'Temp', FLASH: 'Flash'};
          const option = new Option(id + ' · ' + [labels[volume?.toUpperCase()] ?? volume, ...parts].join('/'), id);
          option.title = path;
          readout.add(option);
        }
        if (drive.partitions.some(part => part.id === selectedPartition)) readout.value = selectedPartition;
        readout.addEventListener('change', () => { selectedPartition = Number(readout.value); });
      } else {
        readout = element('p', drive.enabled ? 'No Partitions Reported' : 'Disabled', 'drive-image');
      }
      const controls = element('div', undefined, 'drive-controls');
      const create = button('Create DNP', () => update(createImage, 'Refreshing drives'));
      create.classList.add('drive-create-dnp');
      create.disabled = working;
      controls.append(label('Drive Number', number), create);
      card.append(identity, readout, controls);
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

    const type = select(drive.types, drive.type);
    type.disabled = working || Boolean(drive.image) || !drive.enabled || !drive.types.some(value => value !== drive.type);
    type.addEventListener('change', () => change(drive, 'type', type.value));
    const load = button('Load', () => update(() => mount(drive), 'Loading disk'));
    load.disabled = working || !drive.enabled;
    const eject = button('Eject', () => change(drive, 'eject'));
    eject.classList.add('drive-eject');
    eject.disabled = working || !drive.image;
    const controls = element('div', undefined, 'drive-controls');
    controls.append(label('Drive Number', number), label('Drive Type', type), load, eject);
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
        const numberField = element('div', undefined, 'unassigned-drive-number');
        numberField.append(element('span', 'Drive Number'), element('span', String(number), 'unassigned-value'));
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

  async function update(work, message, showDuringWork = false) {
    if (working) return;
    working = true;
    refreshButton.disabled = resetButton.disabled = rebootButton.disabled = true;
    status.textContent = '';
    render();
    let finish = showDuringWork ? showActivity(message) : null;
    const minimumNotice = showDuringWork ? new Promise(resolve => setTimeout(resolve, 750)) : null;
    let failure;
    let notice;
    try {
      notice = await work?.();
    } catch (error) {
      failure = error.message;
    }
    finish ??= showActivity(message, panel);
    try {
      current = await backend.request('drive-status');
      status.textContent = failure || notice || (current.length ? '' : 'No emulated drives reported.');
    } catch (error) {
      status.textContent = [failure, error.message].filter(Boolean).join(' ');
      current = [];
    } finally {
      if (minimumNotice) await minimumNotice;
      finish();
      working = false;
      refreshButton.disabled = resetButton.disabled = rebootButton.disabled = false;
      render();
    }
    if (showDuringWork && page.hidden && status.textContent && failure) {
      window.alert(status.textContent);
    }
  }

  const change = (expected, action, value) => update(
    () => backend.request('drive-change', {expected, action, value}), 'Refreshing drives');
  const refresh = () => update(null, 'Refreshing drives');
  refreshButton.addEventListener('click', refresh);
  resetButton.addEventListener('click', async () => {
    if (working || dialog.active || !canControlMachine()) return;
    const confirmed = await dialog.show({
      title: 'Reset C64?',
      note: 'This resets the C64 and ends the running program. Mounted disks and the active cartridge are preserved.',
      accept: 'Reset C64', acceptClass: 'reset-confirmation', destructive: true
    });
    if (confirmed) await update(() => backend.request('machine-reset', {confirmed: true}), 'Resetting C64', true);
  });
  rebootButton.addEventListener('click', async () => {
    if (working || dialog.active || !canControlMachine()) return;
    const eject = element('button', 'Eject Virtual Floppy Disks & Reboot C64', 'primary reboot-confirmation reboot-eject');
    eject.type = 'submit';
    eject.value = 'eject-and-reboot';
    const options = await dialog.show({
      title: 'Reboot C64?',
      note: 'This restarts the C64 and ends the running program.',
      accept: 'Reboot Only', acceptClass: 'reboot-confirmation', destructive: true,
      alternate: eject, value: selection => ({confirmed: true, ejectFloppies: selection === eject.value})
    });
    if (options) await update(() => backend.request('machine-reboot', options), 'Rebooting C64', true);
  });

  async function mount(drive) {
    const volumes = await backend.volumes();
    if (!volumes.length) throw new Error('No storage volumes are available.');
    const volume = element('select');
    const folder = element('select');
    const disk = element('select');
    const up = button('Up', () => navigate(path.slice(0, -1)));
    const mode = element('select');
    mode.add(new Option('Read-Write', 'readwrite'));
    mode.add(new Option('Read-Only', 'readonly'));
    const breadcrumb = element('p');
    let path = [];
    for (const item of volumes) volume.add(new Option(item.label, item.id));
    volume.value = volumes.find(item => item.id.toLowerCase() === 'usb2')?.id ?? volumes[0].id;
    async function navigate(next) {
      const id = volume.value;
      const storage = volumes.find(item => item.id === id);
      for (const control of [volume, folder, up, disk, mode, dialog.accept]) control.disabled = true;
      dialog.error.hidden = true;
      breadcrumb.textContent = [storage.label, ...next].join(' / ');
      try {
        const entries = await backend.list({volume: id, path: next});
        path = next;
        folder.replaceChildren(new Option('Open Folder…', ''));
        disk.replaceChildren(new Option('Choose Disk Image…', ''));
        for (const entry of entries) {
          if (entry.directory) folder.add(new Option(entry.name, entry.name));
          else if (supports(drive.type, entry.name)) disk.add(new Option(entry.name, entry.name));
        }
        mode.value = storage.writable ? 'readwrite' : 'readonly';
        folder.disabled = folder.options.length === 1;
        disk.disabled = disk.options.length === 1;
        mode.disabled = !storage.writable;
        up.disabled = !path.length;
      } catch (error) {
        dialog.error.textContent = error.message;
        dialog.error.hidden = false;
      } finally {
        volume.disabled = false;
      }
    }

    volume.addEventListener('change', () => navigate([]));
    folder.addEventListener('change', () => { if (folder.value) void navigate([...path, folder.value]); });
    disk.addEventListener('change', () => { dialog.accept.disabled = !disk.value; });
    const result = dialog.show({
      title: 'Load Disk Image',
      note: drive.image ? 'This replaces ' + drive.image.split('/').at(-1) + '.' : 'Drive ' + drive.id.toUpperCase(),
      fields: [label('Storage Volume', volume), breadcrumb, label('Folder', folder), up,
        label('Disk Image', disk), label('Disk Access', mode)],
      accept: drive.image ? 'Replace Disk' : 'Load',
      value: () => ({location: {volume: volume.value, path}, name: disk.value, drive: drive.id,
        mountMode: mode.value, expectedImage: drive.image, expectedType: drive.type})
    });
    void navigate([]);
    const selected = await result;
    if (selected?.name) {
      await backend.request('drive-mount', selected);
      rememberRecent?.(selected.location, selected.name);
    }
  }

  async function createImage() {
    const volumes = (await backend.volumes()).filter(volume => volume.writable);
    if (!volumes.length) throw new Error('No writable storage volumes are available.');

    const volume = element('select');
    for (const item of volumes) volume.add(new Option(item.label, item.id));
    volume.value = volumes.find(item => item.id.toLowerCase() === 'sd')?.id ?? volumes[0].id;
    const folder = element('select');
    const breadcrumb = element('p', '', 'destination-path');
    let path = [];
    let open = true;
    const up = button('Up', () => navigate(path.slice(0, -1)));
    const name = Object.assign(element('input'), {required: true, autofocus: true});
    const tracks = Object.assign(element('input'), {type: 'number', min: '1', max: '255', step: '1', value: '64', required: true});
    tracks.id = 'dnp-tracks';
    const capacity = element('div', undefined, 'dnp-capacity');
    const heading = element('div', undefined, 'dnp-capacity-heading');
    const caption = element('label', 'Capacity (Tracks)');
    caption.htmlFor = tracks.id;
    const maximum = element('span', '255 Tracks: (16 MB)');
    heading.append(caption, maximum);
    capacity.append(heading, tracks);
    const size = element('output', undefined, 'dnp-size');
    size.htmlFor.add(tracks.id);
    size.setAttribute('aria-label', 'Image Size');
    const updateSize = () => {
      size.textContent = tracks.validity.valid ? (tracks.valueAsNumber / 16).toFixed(4) + ' MB' : '';
    };
    updateSize();
    tracks.addEventListener('input', updateSize);

    async function navigate(next) {
      const id = volume.value;
      [volume, folder, up, dialog.accept].forEach(control => { control.disabled = true; });
      dialog.error.hidden = true;
      try {
        const entries = await backend.list({volume: id, path: next});
        if (!open) return;
        path = next;
        breadcrumb.textContent = [volumes.find(item => item.id === id).label, ...path].join(' / ');
        folder.replaceChildren(new Option('Open Folder…', ''), ...entries.filter(entry => entry.directory)
          .map(entry => new Option(entry.name, entry.name)));
        up.disabled = !path.length;
        folder.disabled = folder.options.length === 1;
        dialog.accept.disabled = false;
      } catch (error) {
        if (open) {
          dialog.error.textContent = error.message;
          dialog.error.hidden = false;
        }
      } finally {
        volume.disabled = false;
      }
    }

    volume.addEventListener('change', () => navigate([]));
    folder.addEventListener('change', () => { if (folder.value) void navigate([...path, folder.value]); });
    const result = dialog.show({
      title: 'Create Blank DNP', accept: 'Create Image',
      fields: [label('Storage Volume', volume), breadcrumb, label('Folder', folder), up,
        label('Image Name', name), capacity],
      actionContent: size,
      value: () => ({location: {volume: volume.value, path}, name: name.value.trim().replace(/\.dnp$/i, '') + '.dnp',
        tracks: tracks.valueAsNumber})
    });
    void navigate([]);
    const selected = await result;
    open = false;
    if (selected) {
      const finish = showActivity('Creating DNP', panel);
      try {
        await backend.request('drive-create-dnp', selected);
        return 'Created ' + selected.name;
      } finally {
        finish();
      }
    }
  }

  return {refresh};
}
