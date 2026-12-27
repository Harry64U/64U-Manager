// SPDX-License-Identifier: GPL-2.0-or-later
import {unassigned,unavailable,absentMessage,unavailableReason,noteAbsence,clearAbsence} from './drive-availability.js';
import {onDriveAccessRestored, driveRecovery, driveGuidance, technicalDetails, explainProblem, presentProblem} from './user-messages.js';
// PC Edition adapter for the R28 graphical floppy drive cards.
import {diskDriveTypes, formatOf, formatStoragePath, formatStoragePathMessage} from './model.js';
import {readDriveStatus, requestDiskMount} from './disk-mount.js';
import {showPanelActivity} from './dialog.js';
import {renderBreadcrumb} from './breadcrumb.js';
import {fileListTable} from './file-list.js';
import {floppyDialogs} from './physical-floppy.js';
import {UI_CONFIRMATION_MS} from './ui-timing.js';

const slots = [8, 9, 10, 11, 12, 13, 14, 15];
const physicalHD = 'Physical Hard Drive';
const namedModels = [physicalHD, 'Other'];
const physicalModels = ['Commodore 1541', 'Commodore 1541-II', 'Commodore 1571', 'Commodore 1581', 'SD2IEC', ...namedModels];
const badgeLabels = [...physicalModels, 'Virtual Drive A', 'Virtual Drive B', 'Virtual Hard Drive', unassigned].join('\n');
const physicalKey = number => '64u-manager.physical-drive.' + number;
const accessLabels = {readwrite: 'Read-Write', readonly: 'Read-Only', unlinked: 'Temporary Writes'};
const softwareDriveModes = ['Enabled', 'Disabled', 'UCI Only'];

function driveError(message) {
  return formatStoragePathMessage(message).replace(/\b(?:Command Interface|SoftIEC|UCI(?: Only)?|Ultimate Software Only)\b(?: settings?)?/gi,
    'device setting');
}

// Interpret explicit reader and DOS reports only. A recorded phase alone
// cannot establish whether a disk is missing or a drive is absent.
export function driveFailure(detail, action) {
  const status = (text, hint, level = 'error') => ({text, detail, hint, level});
  const code = Number(/\bdrive status\s+(\d{2})\b/i.exec(detail)?.[1]);
  if (/\btimed?\s*out\b|\btimeout\b/i.test(detail))
    return status('Drive Communication Timeout', 'Wait for the drive to stop. Check the drive number and connection before any further access.');
  if (/cancelled|canceled|interrupted|aborted/i.test(detail))
    return status('Operation Interrupted', 'Wait for the drive to stop. Check what finished before continuing.', 'warning');
  if (/IEC DATA low|ATN asserted|CLOCK or DATA output busy|(?:IEC|bus) (?:is )?busy|another read is active/i.test(detail))
    return status('Drive Busy', 'Wait for the active transfer to finish. If the drive stays busy, stop and check the drive connections.', 'warning');
  if (code === 26 || /write[ -]?protect/i.test(detail))
    return status('Disk Write Protected', 'Check the disk write-protect setting. Use writable media only if you intend to change it.', 'warning');
  if (code === 74 || /drive not ready/i.test(detail))
    return status('Drive Not Ready', 'Check that the disk is seated correctly and the drive door is closed.', 'warning');
  if (absentMessage(detail))
    return status(unavailable, 'Check the drive number and power. Switch both units off before reconnecting a cable.', 'warning');
  if (/no disk\b|disk (?:missing|not (?:inserted|present|loaded))|missing disk/i.test(detail))
    return status('No Disk Inserted', 'Insert a compatible disk and close the drive latch.', 'neutral');
  if ((code >= 20 && code <= 24) || code === 27 || /read error|incomplete IEC directory/i.test(detail))
    return status('Disk Read Error', 'Wait for the drive to stop. Check that the disk is inserted fully and the drive door is closed. Keep the original disk safe and avoid writing to it.');
  if (code === 25 || code === 28 || /write error/i.test(detail))
    return status('Disk Write Error', 'Stop writing. Check the disk and verify its contents before continuing.');
  if (/IEC locked|cleanup incomplete|channel closure|terminal cleanup evidence/i.test(detail))
    return status('Drive Communication Error', 'Wait for the activity light to go out. Check power and the cable, then choose Refresh to check the current status.');
  const operation = {directory:'Directory Read Failed', format:'Format Not Verified',
    load:'Program Load Failed', run:'Program Run Failed', power:'Power Change Unconfirmed'}[action];
  return status(operation || 'Drive Operation Failed', 'Review the reported error and the drive configuration in Options.');
}

export function recoveryMessage(recovery, id, status, recoveryError) {
  const source = recovery?.device;
  const text = recovery?.locked ? driveRecovery.title : 'Drive Status Unavailable';
  const origin = [source && 'Drive ' + source, recovery?.phase].filter(Boolean).join(' · ');
  const detail = [text, origin, status?.detail, recoveryError,
    'Stop IEC operations. Do not retry or start another transfer. Allow any active transfer to finish.',
    'Before resuming, have recovery verified for DATA, CLOCK, ATN and all open IEC channels. BASIC READY alone is insufficient.',
    'Refresh only checks status. It does not release the lock.'].filter(Boolean).join('\n');
  const technical = [origin, recovery?.locked ? 'IEC recovery lock recorded.' : 'IEC recovery state unknown.',
    status?.detail, recoveryError].filter(Boolean).join('\n');
  return {text, detail, technical, level:'warning', cancel:status?.cancel};
}

export function virtualFloppyModel(drive, selection = drive.typeSelection) {
  // With an empty Auto drive the firmware can retain the last mounted model.
  return selection === 'Auto' ? (drive.image ? drive.type : '1541') : selection;
}

function supports(drive, entry) {
  const required = diskDriveTypes[formatOf(entry)];
  if (drive.typeSelection !== 'Auto') return required === drive.type && required === drive.typeSelection;
  return required === drive.type || drive.types.includes(required);
}

// Read old browser labels once, including named devices written by v1.1.1.
export function physicalAssignment(number) {
  try {
    const saved = localStorage.getItem(physicalKey(number));
    // Existing assignments store the model alone. Only custom names need a record.
    if (physicalModels.includes(saved)) return {model: saved, name: ''};
    if (!saved) return null;
    const entry = JSON.parse(saved);
    if (namedModels.includes(entry?.model) && typeof entry.name === 'string') return entry;
  } catch {
    // An unreadable entry must not prevent the rest of the bays from rendering.
  }
  return null;
}

export async function migratePhysicalDrives(backend) {
  const legacy = Object.fromEntries(slots.map(n => [n, physicalAssignment(n)]).filter(([,v]) => v));
  if (!Object.keys(legacy).length) return;
  const saved = await backend.request('physical-drives', {legacy});
  if (!saved || Object.keys(legacy).some(n => !saved[n])) throw Error('Drive import was not confirmed.');
  for (const [number, label] of Object.entries(legacy)) {
    if (saved[number].model === label.model && saved[number].name === label.name &&
        JSON.stringify(physicalAssignment(number)) === JSON.stringify(label)) {
      localStorage.removeItem(physicalKey(number));
    }
  }
}

export function virtualDriveNumbers(drive, assignments) {
  return drive.numbers.filter(n => !assignments[n]);
}

export function createDrivePanel({page, backend, dialog, element, button, label, framedSelect, entryRow, showActivity, showPageRefresh, rememberRecent,
  resetButton, rebootButton, canControlMachine, pickMappedStorage, refreshMappedStorage, refreshCommandInterface, openDriveOptions}) {
  const panel = page.querySelector('.drive-panel');
  const cards = page.querySelector('.drive-cards');
  // Keep the partition gaps in screen pixels across Firefox zoom and monitor changes.
  function syncPartitionScale() {
    const scale = window.devicePixelRatio || 1;
    cards.style.setProperty('--partition-pixel', (1 / scale) + 'px');
    window.matchMedia(`(resolution: ${scale}dppx)`).addEventListener('change', syncPartitionScale, {once: true});
  }
  syncPartitionScale();

  const refreshButton = page.querySelector('.drive-refresh');
  resetButton.hidden = rebootButton.hidden = false;
  let current = [];
  let assignments = {};
  let recovery, recoveryError, statusError;
  async function syncRecovery(client = backend) {
    try {
      recovery = await client.request('physical-floppy', {action:'status'});
      recoveryError = undefined;
    } catch (error) {
      recoveryError = error.message;
      recovery = undefined;
    }
    if (recovery?.locked !== false) disks.clear();
  }
  page.addEventListener('media-finished', async event => {
    const result = event.detail;
    if (result?.verified) disks.delete(result.number);
    else disks.clear();
    await syncRecovery();
    if (!recovery?.locked && recovery && result?.verified && result.directory && assignments[result.number]) {
      clearAbsence(result.number);
      disks.set(result.number, {model:assignments[result.number].model, name:result.directory.name});
      messages.delete('physical-' + result.number);
    }
    render();
  });
  const availableBay = number => !assignments[number] && !current.some(d => d.number === number) &&
    !physicalAssignment(number);
  let unconfirmed = false;
  let working = false;
  let pendingPower;
  let choosingMapping = false;
  let selectedPartition;

  function select(items, value, format = item => item) {
    const control = element('select');
    for (const item of items) control.add(new Option(format(item), item));
    if (!items.includes(value)) control.add(new Option(format(value), value));
    control.value = value;
    return control;
  }

  function assignmentField(number, original, device) {
    const menu = element('select');
    menu.className = 'drive-assignment';
    const occupied = Boolean(original || device);
    menu.add(new Option('Unassigned', ''));
    menu.options[0].disabled = Boolean(device);
    const group = label => {
      const node = element('optgroup');
      node.label = label;
      menu.append(node);
      return node;
    };
    const virtual = group('Virtual drives');
    for (const id of ['a','b','softiec']) {
      const drive = current.find(d => d.id === id);
      const label = id === 'softiec' ? 'Virtual Hard Drive' : 'Virtual Drive ' + id.toUpperCase();
      const option = new Option(label + (drive && drive.number !== number ? ' — Drive ' + drive.number : ''), id);
      option.disabled = !drive || (drive !== device && (occupied || !drive.numbers.includes(number) ||
        Boolean(drive.image) || Boolean(physicalAssignment(number))));
      virtual.append(option);
    }
    const physical = group('Physical drives');
    for (const model of physicalModels) {
      const option = new Option(model, model);
      option.disabled = Boolean(device) || current.some(d => d.number === number);
      physical.append(option);
    }
    if (!occupied && !physicalAssignment(number)) {
      for (const [source, item] of Object.entries(assignments)) {
        const option = new Option('Move ' + (item.name || item.model) + ' — Drive ' + source, 'move-' + source);
        option.disabled = recovery?.locked !== false || Boolean(physicalAssignment(source));
        physical.append(option);
      }
    }
    menu.value = device?.id ?? original ?? '';
    const row = element('label', undefined, 'ui-labeled-field drive-iec-field');
    row.append(element('span', 'Drive Assignment'), framedSelect(menu));
    return {row, menu};
  }

  async function chooseNumber(drive) {
    if (working || unconfirmed || dialog.active || pendingPower || choosingMapping || !canControlMachine())
      throw Error('Wait for the current operation to finish, then choose Refresh.');
    if (drive.image) throw Error('Eject the mounted disk before moving this drive.');
    const choices = slots.filter(number => availableBay(number) && drive.numbers.includes(number));
    if (!choices.length) throw Error('No other drive numbers are available.');
    const menu = select(choices, choices[0], number => 'Drive ' + number);
    const field = element('label', undefined, 'ui-labeled-field drive-iec-field');
    field.append(element('span', 'Move to'), framedSelect(menu));
    if (!await dialog.show({title:'Move Drive '+drive.number, fields:[field],
        accept:'Review Move', focusCancel:true, panelChrome:true})) return;
    const destination = Number(menu.value);
    if (!choices.includes(destination) || !availableBay(destination) || !current.includes(drive))
      throw Error('The available drive numbers changed. Choose Refresh before moving this drive.');
    return configureBay(destination, null, drive);
  }

  async function configureBay(number, original, selectedDrive) {
    if (working || unconfirmed || dialog.active || pendingPower) return;
    const expected = assignments[number] ?? null;
    const legacy = physicalAssignment(number);
    const {menu, row} = assignmentField(number, original);
    if (selectedDrive) menu.value = selectedDrive.id;
    const fields = element('div', undefined, 'ui-dialog-panel-menu ui-combined-fields');
    const name = element('input');
    name.type = 'text';
    name.value = expected?.name ?? '';
    const nameRow = element('label', undefined, 'ui-labeled-field');
    nameRow.append(element('span', 'Drive Name'), name);
    const hint = element('p', undefined, 'settings-help');
    fields.append(row, nameRow, hint);
    const sourceNumber = () => menu.value.startsWith('move-') ? Number(menu.value.slice(5)) : number;
    const virtual = () => current.find(d => d.id === menu.value);
    function updateFields() {
      nameRow.hidden = !namedModels.includes(menu.value);
      name.placeholder = menu.value.toUpperCase();
      const drive = virtual();
      hint.textContent = drive ? 'Currently Drive ' + drive.number + '. Save to review the move to Drive ' + number + '.'
        : menu.value ? 'Manager reserves this number even when offline. Set Drive ' + number + ' on the physical drive itself.'
        : expected ? 'Saving releases this reservation. It does not change the physical drive.'
        : 'Choose a device. Mounted virtual floppies must be ejected before moving. Unavailable numbers cannot be selected.';
    }
    menu.addEventListener('change', updateFields);
    updateFields();
    const save = selectedDrive || await dialog.show({
      title: 'Drive ' + number + ' — Options',
      note: legacy ? 'Browser assignment: ' + (legacy.name || legacy.model) + '. Manager assignment: ' +
          (expected?.name || expected?.model || 'Unassigned') + '. Save your choice to resolve both records.'
        : expected && current.some(d => d.number === number) ? 'Two drives share this number. Move one to an empty slot or release this reservation.'
        : '',
      fields:[fields], centered:true, accept:'Save', footerActions:true
    });
    if (!save || working || pendingPower || unconfirmed || menu.selectedOptions[0]?.disabled !== false) return;
    const drive = virtual();
    if (selectedDrive && selectedDrive !== drive) return;
    const source = drive?.number ?? sourceNumber();
    const moving = source !== number;
    const item = assignments[source] ?? null;
    if (moving) {
      if (expected || !availableBay(number) || legacy || (!drive && recovery?.locked !== false) ||
          (drive && (!drive.numbers.includes(number) || drive.image))) return;
      const label = drive ? (drive.id === 'softiec' ? 'Virtual Hard Drive' : 'Virtual Drive ' + drive.id.toUpperCase())
        : item.name || item.model;
      if (!await dialog.show({title:'Move ' + label + '?', note:'Move from Drive ' + source + ' to Drive ' + number + '?' +
        (drive ? '' : ' Set the physical drive to Drive ' + number + ' as well.'), accept:'Move', focusCancel:true})) return;
    } else if (expected && (expected.model !== menu.value) && !await dialog.show({
      title:'Release Drive ' + number + '?', note:'This removes the reservation for ' + (expected.name || expected.model) +
        '. Make sure that device no longer uses Drive ' + number + '.', accept:'Continue', focusCancel:true})) return;
    if (working || pendingPower || unconfirmed) return;
    if (!drive && !expected && !menu.value && !legacy) return;
    working = true;
    let activity, failure;
    const controller = new AbortController();
    let timer;
    // One bounded transaction, including the authoritative readback. Never replay a save.
    const deadline = new Promise((_, reject) => {
      timer = setTimeout(() => {
        reject(Error('Drive assignment timed out.'));
        controller.abort();
      }, 40000);
    });
    const saveRequest = (command, args) => Promise.race([
      deadline, backend.request(command, args, undefined, controller.signal)
    ]);
    let reservation;
    try {
      refreshButton.disabled = resetButton.disabled = rebootButton.disabled = true;
      render();
      activity = showDriveActivity('Saving drive assignment');
      if (drive) {
        const result = await saveRequest('drive-change', {action:'number', expected:drive, value:number, confirmed:true});
        const after = result?.confirmedMove;
        if (after?.id !== drive.id || after.number !== number || after.enabled !== drive.enabled ||
            after.image !== drive.image || after.type !== drive.type ||
            current.some(d => !Array.isArray(result.numbers?.[d.id]))) {
          throw Error('Drive move unconfirmed. Refresh to check both numbers.');
        }
      } else {
        const assignment = moving ? item : menu.value ? {model:menu.value, name:namedModels.includes(menu.value) ? name.value.trim() : ''} : null;
        const saved = await saveRequest('physical-drives', {
          source, destination:number, expected:moving ? item : expected, assignment, confirmed:true
        });
        reservation = saved[number];
        for (const n of [source,number]) {
          disks.delete(n);
          clearAbsence(n);
          messages.delete('physical-' + n);
        }
        if (legacy && JSON.stringify(legacy) === JSON.stringify(physicalAssignment(number))) localStorage.removeItem(physicalKey(number));
      }
      await syncDrives({request:saveRequest});
      const actual = assignments[number];
      const verified = drive
        ? current.some(d => d.id === drive.id && d.number === number) && !actual
        : actual?.model === reservation?.model && actual?.name === reservation?.name &&
          (!moving || !assignments[source]);
      if (!verified) throw Error('Drive assignment changed during verification. Check the current drive numbers.');
      page.dispatchEvent(new CustomEvent('drive-assignments-read', {detail:{assignments, recovery}}));
    } catch (error) {
      failure = error.message || 'Drive move unconfirmed.';
      if (!/previous assignment is unchanged|already in use|is reserved|operation is (?:in progress|active)/i.test(failure)) {
        statusError = failure;
        unconfirmed = true;
      }
    } finally {
      clearTimeout(timer);
      working = false;
      activity?.close();
      refreshButton.disabled = resetButton.disabled = rebootButton.disabled = false;
      render();
    }
    if (failure) await showDriveError(failure);
    cards.querySelector('[data-drive-slot="' + number + '"] .drive-options')?.focus();
  }

  function bayButton(number, model, text) {
    const control = button(text, () => configureBay(number, model));
    control.classList.add('drive-configure');
    control.setAttribute('aria-label', text + ' — Configure Drive ' + number);
    control.setAttribute('aria-haspopup', 'dialog');
    control.disabled = working;
    return control;
  }

  function driveHeader(description, number) {
    const identity = element('div', undefined, 'drive-identity');
    const plate = element('h2', undefined, 'drive-nameplate');
    plate.dataset.badgeLabels = badgeLabels;
    plate.append(element('span', description));
    identity.append(plate, element('span', `Drive ${number}`, 'drive-number-field'), element('span', undefined, 'drive-vents'));
    return identity;
  }

  function driveMechanism(readout, model) {
    const mechanism = element('div', undefined, 'drive-mechanism');
    if (model === '1581' || model === 'Commodore 1581') mechanism.classList.add('drive-mechanism-small');
    mechanism.append(readout);
    if (model === physicalHD || model === 'softiec') mechanism.append(element('div', undefined, 'drive-platter'));
    return mechanism;
  }

  const disks = new Map();
  const messages = new Map();
  onDriveAccessRestored(state=>{
    recovery=state;
    recoveryError=undefined;
    for (const key of messages.keys()) {
      if (key.startsWith('physical-') && messages.get(key).level) messages.delete(key);
    }
    render();
  });

  const explanations = {
    'Drive Communication Timeout': 'The drive did not respond within the allowed time. Its connection and disk state are unknown.',
    'Operation Interrupted': 'The operation stopped before Manager could verify that it finished.',
    'Drive Busy': 'Another operation may still be using the connection shared by your drives.',
    'Disk Write Protected': 'The disk refused a change because it is protected against writing.',
    'Drive Not Ready': 'The drive responded but could not use the disk. The cause is still unknown.',
    'Drive Not Available': 'No device answered at this drive number.',
    'No Disk Inserted': 'The drive reported that no disk is available.',
    'Disk Read Error': 'The drive could not read the requested data reliably.',
    'Disk Write Error': 'The drive could not finish writing. The disk may contain incomplete data.',
    'Drive Communication Error': 'Manager could not confirm that the drive finished the last operation safely.',
    'Drive Status Unavailable': 'Manager could not check whether the last transfer ended safely.',
    'Directory Read Failed': 'Manager could not obtain a complete directory from the disk.',
    'Format Not Verified': 'Manager could not verify the formatted disk. Its contents may have changed.',
    'Program Load Failed': 'Manager could not confirm that the program was loaded.',
    'Program Run Failed': 'Manager could not confirm that the program started.',
    'Power Change Unconfirmed': 'The drive did not confirm the requested power change. The button shows its last confirmed state.',
    'Drive Number Conflict': 'More than one drive is assigned to this number.',
    'Assignment Differs': 'This browser has a different saved assignment from the one Manager is using.',
    'Status Unconfirmed': 'Manager could not retrieve the current virtual drive settings.'
  };

  async function showStatusDetails(card, number, status) {
    if (working || dialog.active) return;
    if (status.recovery || status.text===unavailable) {
      return driveGuidance(dialog,[number],Boolean(status.recovery),status.technical || status.detail,refresh,backend);
    }
    const issue = status.text;
    const guidance = {
      'Drive Number Conflict': 'Review both assignments in Options. Move the conflicting drive to a free number. Eject any mounted image before changing a virtual drive number.',
      'Assignment Differs': 'Compare the saved drive model and number in Options with the physical device before saving an assignment.',
      'Drive Status Unavailable': 'Check that the C64U is on and connected to Manager, then choose Refresh. Do not repeat the last disk operation.',
      'Status Unconfirmed': 'Check the C64U connection. Use Refresh when the connection is available.',
      'Power Change Unconfirmed': 'Check the connection and use Refresh to verify power before requesting another change.'
    };
    const blocked = Array.from(card.querySelectorAll('.drive-controls :disabled, .drive-toggle:disabled, .storage-drive-mapped :disabled'))
      .filter(control => !control.matches('.drive-readout'))
      .map(control => control.matches('.drive-toggle') ? 'Power' : control.matches('select')
        ? control.getAttribute('aria-label') : control.textContent);
    const body = element('div', undefined, 'drive-status-help');
    body.append(element('strong', status.text),
      element('p', explanations[issue] || 'Manager could not confirm that the requested drive operation completed.'),
      element('p', blocked.length ? 'Temporarily disabled: ' + blocked.join(', ') + '.' :
        'No drive controls are temporarily disabled.'),
      element('strong', 'Recommended steps'));
    body.firstElementChild.dataset.tone = status.level === 'error' ? 'error' : 'warning';
    const steps = [guidance[issue] || status.hint || 'Check the drive settings in Options and review the technical details before continuing.'];
    const list = element('ol');
    for (const step of steps) list.append(element('li', step));
    const details = technicalDetails(status.technical || status.detail || status.text);
    details.addEventListener('toggle', () => {
      if (details.open) details.scrollIntoView({block:'nearest'});
    });
    body.append(list, details);
    await dialog.show({title:'Drive ' + number + ' — ' + (status.level === 'error' ? 'Error' : 'Warning'),
      fields:[body], accept:'Close', dismissOnly:true, panelChrome:true});
    // A transient partition message previously dismissed on click. Restore the
    // covered controls after Close without touching the recovery record.
    if (card.dataset.drive === 'softiec' && messages.get('softiec') === status) {
      messages.delete('softiec');
      render();
      cards.querySelector('[data-drive="softiec"] .drive-options')?.focus();
    }
  }

  function displayStatus(card, number, status) {
    const window = card.querySelector('.drive-image');
    const {level, cancel} = status;
    const text = status.recovery ? driveRecovery.title : ({
      [unavailable]:driveRecovery.title,
      'Disk Read Error':'Unable to read disk. Click here for more info.',
      'Disk Write Error':'Unable to write disk. Click here for more info.'
    })[status.text] || status.text;
    const detail = [status.detail || text, status.hint].filter(Boolean).join('\n');
    if (text.length > 23) window.dataset.extended = '';
    const clickable = level && text !== 'No Disk Inserted';
    if (clickable) window.removeAttribute('title');
    else window.title = detail;
    window.setAttribute('role', 'status');
    window.setAttribute('aria-label', clickable ? text : detail);
    const partitions = window.classList.contains('storage-drive-mapped');
    if (partitions) {
      for (const child of window.children) child.inert = true;
    } else {
      window.replaceChildren();
    }
    if (level) window.dataset.level = level;
    if (clickable) {
      const readout = button(text, () => showStatusDetails(card, number, status));
      readout.className = 'drive-readout';
      readout.type='button';
      if (status.recovery) readout.dataset.resumeDrive='';
      readout.disabled = working;
      readout.setAttribute('aria-haspopup', 'dialog');
      readout.setAttribute('aria-label', 'Drive ' + number + ' — ' + text + '. Show details');
      window.append(readout);
    } else {
      window.append(element('span', text, partitions ? 'drive-readout' : undefined));
    }
    if (cancel) card.querySelector('.drive-controls button').replaceWith(cancel);
  }

  function cardStatus(card, number, conflict, legacy) {
    const id = card.dataset.drive;
    const status = messages.get(id);
    const window = card.querySelector('.drive-image');
    if (!window) return;
    const details = [];
    let warning;
    if (legacy) {
      warning = 'Assignment Differs';
      details.push('Browser assignment ' + (legacy.name || legacy.model) + ' differs. Review physical Options.');
    }
    if (conflict) {
      warning = 'Drive Number Conflict';
      details.push('Drive Number Conflict. Choose a free number in Options.');
    }
    if (unconfirmed && id && !card.classList.contains('physical-drive')) {
      warning = 'Status Unconfirmed';
      details.push('Virtual drive status is unconfirmed. Use Refresh to retry.');
      if (statusError) details.push(statusError);
      for (const control of card.querySelectorAll('button, select')) control.disabled = true;
    }
    if (card.classList.contains('physical-drive') && !warning) {
      const reason=unavailableReason(number,assignments[number],recovery);
      if (reason && !(recovery?.locked && Number(recovery.device)===number)) {
        displayStatus(card,number,driveFailure(reason));
        return;
      }
    }
    if (card.classList.contains('physical-floppy') && recovery?.locked !== false) {
      const locked = recoveryMessage(recovery, id, status, recoveryError);
      locked.detail = [locked.detail, ...details].join('\n');
      displayStatus(card, number, {...locked, recovery:Boolean(recovery?.locked),
        hint:'Check the Manager connection and refresh the drive status.'});
      return;
    }
    if (status) details.push(status.detail || status.text);
    if (warning || status) {
      displayStatus(card, number, warning
        ? {text:warning, level:'warning', detail:details.join('\n'), cancel:status?.cancel}
        : status);
    }
  }

  const floppy = floppyDialogs({element, dialog});

  async function useFloppy(number, expected, format) {
    if (working || dialog.active || unavailableReason(number,expected,recovery)) return;
    let command = format ? await floppy.format(number) : {action:'directory'};
    if (!command || working || recovery?.locked !== false) return;
    const driveId = 'physical-' + number;
    let operation;
    const progress = {directory:'Reading Disk', format:'Writing Disk',
      load:'Reading Disk', run:'Reading Disk'};
    working = true;
    render();
    try {
      while (command) {
        const {action} = command;
        operation = action;
        let cancel, readId;
        if (action !== 'format') {
          readId = Array.from(crypto.getRandomValues(new Uint8Array(16)),
            n => n.toString(16).padStart(2, '0')).join('');
          cancel = element('button', 'Cancel', 'ui-action-button');
          cancel.type = 'button';
          cancel.onclick = async () => {
            cancel.disabled = true;
            try {
              const accepted = await backend.request('physical-floppy', {action:'cancel', readId});
              activity.update(accepted ? 'Stopping the read safely…' : 'No active read found.');
              if (!accepted) cancel.disabled = false;
            } catch {
              activity.update('Cancellation unconfirmed. Waiting for the reader…');
            }
          };
        }
        const activity = showDriveActivity(progress[action], driveId, page, cancel);
        let result;
        try {
          result = await backend.request('physical-floppy', {number, expected, readId, ...command});
        } finally {
          activity.close();
        }
        if (action === 'directory' || action === 'format') {
          clearAbsence(number);
          disks.set(number, {model:expected.model, name:result.name});
          render();
          if (action === 'directory') {
            command = await floppy.directory(number, result);
            continue;
          }
        }
        if (action === 'format') break;
        const message = action === 'run' ? 'Run command sent' : 'Program loaded';
        const notice = showDriveActivity(message, driveId);
        setTimeout(notice.close, UI_CONFIRMATION_MS);
        break;
      }
    } catch (error) {
      disks.delete(number);
      await syncRecovery();
      noteAbsence(number,expected,error.message);
      messages.set(driveId, driveFailure(error.message, operation));
    } finally {
      working = false;
      render();
    }
  }

  function localCard(number, assignment) {
    const model = assignment?.model ?? null;
    const card = element('article', undefined, 'drive-card drive-case ' + (model ? 'physical-drive' : 'drive-blank'));
    if (model) {
      card.dataset.drive = 'physical-' + number;
      if (model === physicalHD) card.classList.add('hard-drive');
      const header = driveHeader(assignment.name || model, number);
      if (assignment.name) header.querySelector('h2').title = assignment.name;
      const last = disks.get(number);
      const report=recovery?.drives?.[number] ?? recovery?.devices?.[number] ?? assignment;
      const diskStatus=report.diskInserted===false?'No Disk Inserted':
        last?.model===model?last.name || 'Ready':report.ready===true?'Ready':'';
      const window = element('p',diskStatus,'drive-image');
      if (diskStatus==='No Disk Inserted') window.dataset.level='neutral';
      window.id = 'drive-status-' + number;
      window.title = window.textContent;
      window.setAttribute('role', 'status');
      card.append(header, driveMechanism(window, model));
    } else {
      const plate = element('div', undefined, 'drive-mechanism');
      plate.setAttribute('aria-hidden', 'true');
      card.append(driveHeader(unassigned, number), plate);
    }
    const controls = element('div', undefined, 'drive-controls');
    const configure = bayButton(number, model, 'Options');
    configure.classList.add('ui-action-button', 'drive-options');
    if (model?.startsWith('Commodore ')) {
      card.classList.add('physical-floppy');
      const conflict = current.some(d => d.number === number);
      for (const name of ['Directory','Format']) {
        const control = button(name, () => useFloppy(number, assignment, name === 'Format'));
        control.classList.add('ui-action-button');
        control.setAttribute('aria-haspopup', 'dialog');
        control.disabled = working || unconfirmed || conflict || recovery?.locked !== false ||
          Boolean(unavailableReason(number,assignment,recovery));
        control.setAttribute('aria-describedby', 'drive-status-' + number);
        controls.append(control);
      }
    }
    controls.append(configure);
    card.append(controls);
    return card;
  }

  function configure(drive, invoker, field) {
    if (working || dialog.active) return;
    return openDriveOptions(invoker, drive.id === 'softiec' ? 'iec-diagnostics' : `drive-${drive.id}-options`, {
      current: () => current.includes(drive) && !working,
      iec: {...assignmentField(drive.number, null, drive), drive},
      show: (host, message) => showDriveActivity(message, drive.id, host),
      error: message => showDriveError(message, drive.id)
    }, field);
  }

  function driveCard(drive) {
    const software = drive.id === 'softiec';
    const identity = driveHeader(software ? 'Virtual Hard Drive' : 'Virtual Drive ' + drive.id.toUpperCase(), drive.number);
    if (software) identity.querySelector('h2').title = 'Makes a C64U folder or DNP image available as a C64 drive';
    const card = element('article', undefined, 'drive-card drive-case ' + (software ? 'hard-drive' : 'floppy-drive'));
    card.dataset.drive = drive.id;
    const conflict = Boolean(assignments[drive.number]);
    const enabled = software ? drive.mode === 'Enabled' : drive.enabled;
    const displayed = pendingPower?.id === drive.id ? pendingPower.on : enabled;
    const toggle = button(displayed ? 'ON' : 'OFF', () => setPower(drive, !enabled, toggle));
    toggle.classList.add('drive-toggle');
    toggle.setAttribute('aria-label', software ? 'Virtual Hard Drive' : 'Virtual Floppy Drive ' + drive.id.toUpperCase());
    toggle.setAttribute('aria-pressed', String(displayed));
    if (pendingPower?.id === drive.id) toggle.setAttribute('aria-busy', 'true');
    toggle.disabled = working || (conflict && !enabled) || Boolean(drive.image) || (software && !softwareDriveModes.includes(drive.mode));
    const options = button('Options', () => configure(drive, options));
    options.classList.add('ui-action-button', 'drive-options');
    options.setAttribute('aria-label', software ? 'Virtual Hard Drive Options' : `Drive ${drive.id.toUpperCase()} Options`);
    options.setAttribute('aria-haspopup', 'dialog');
    options.disabled = working;
    identity.append(toggle);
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
      const edit = mappingButton('Change', drive, 'change', getPartition);
      edit.classList.add('partition-change');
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
      controls.append(save, options);
      card.append(identity, driveMechanism(storage, drive.id), controls);
      return card;
    }

    const filename = drive.image.split('/').at(-1);
    const image = element('p', undefined, 'drive-image');
    const media = element('span', filename || 'No Disk Inserted');
    if (!filename) image.dataset.level='neutral';
    if (filename) {
      const access = accessLabels[drive.mountMode] || 'Access Not Reported';
      const detail = drive.mountMode ? 'Mode selected when mounted in this 64U Manager session' :
        'The stock drive status does not report disk access mode';
      media.title = [drive.image, access, detail].join('\n');
    }
    image.append(media);

    const mechanism = driveMechanism(image, virtualFloppyModel(drive));
    const type = select(['Auto', '1541', '1571', '1581'], drive.typeSelection, value => `Drive Type: ${value}`);
    for (const option of type.options) {
      option.disabled = option.value !== 'Auto' && option.value !== drive.type &&
        (Boolean(drive.image) || !drive.enabled || !drive.types.includes(option.value));
    }
    type.setAttribute('aria-label', 'Drive Type');
    type.disabled = working;
    // Keep the native picker and allow its visible label to wrap in narrow bays.
    const picker = element('span', undefined, 'drive-type-picker');
    const caption = element('span', undefined, 'drive-type-caption');
    const updateCaption = () => { caption.textContent = `Drive\u00a0Type: ${type.value}`; };
    updateCaption();
    caption.setAttribute('aria-hidden', 'true');
    picker.append(type, caption);
    type.addEventListener('change', () => {
      if (working) type.value = drive.typeSelection;
      else {
        mechanism.classList.toggle('drive-mechanism-small', virtualFloppyModel(drive, type.value) === '1581');
        void change(drive, 'type', type.value);
      }
      updateCaption();
    });
    // Rebuild from confirmed drive status after each operation or refresh.
    const mediaAction = drive.image
      ? button('Eject', () => change(drive, 'eject'))
      : button('Load', () => update(() => mount(drive), undefined, false, drive.id));
    mediaAction.classList.toggle('drive-eject', Boolean(drive.image));
    mediaAction.disabled = working || (!drive.image && (!drive.enabled || conflict));
    const controls = element('div', undefined, 'drive-controls');
    controls.append(picker, mediaAction, options);
    card.append(identity, mechanism, controls);
    return card;
  }

  function render() {
    const panels = [];
    for (const number of [...new Set([...slots,...current.map(d => d.number)])].sort((a,b) => a-b)) {
      const assigned = current.filter(d => d.number === number);
      const assignment = assignments[number];

      const slot = element('div', undefined, 'drive-slot');
      slot.dataset.driveSlot = number;
      slot.setAttribute('role', 'group');
      slot.setAttribute('aria-label', 'Drive ' + number);
      if (assignment || !assigned.length) {
        const card = localCard(number, assignment);
        card.querySelector('.drive-configure').disabled = working || unconfirmed || (!assignment && !availableBay(number));
        slot.append(card);
      }
      const legacy = physicalAssignment(number);
      slot.append(...assigned.map(driveCard));
      const conflict = assigned.length + Number(Boolean(assignment)) > 1;
      if (legacy && !assignment && !assigned.length) {
        slot.querySelector('.drive-options').title =
          'Browser assignment ' + (legacy.name || legacy.model) + ' differs. Review physical Options.';
      }
      for (const card of slot.children) cardStatus(card, number, conflict, legacy);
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

  function showDriveActivity(message, driveId, host = page, action) {
    if (host === page && !page.hidden && driveId && driveAnchor(driveId).matches('.drive-card')) {
      const status = {text:message, cancel:action};
      messages.set(driveId, status);
      render();
      return {
        update(text) {
          if (messages.get(driveId) !== status) return;
          status.text = text;
          render();
        },
        close() {
          if (messages.get(driveId) !== status) return;
          messages.delete(driveId);
          render();
        }
      };
    }
    return showPanelActivity(host, () => page.hidden ? null : driveAnchor(driveId), driveTitle(driveId), message, action);
  }

  async function syncDrives(client = backend) {
    await syncRecovery(client);
    const reserved = await client.request('physical-drives');
    statusError = undefined;
    try {
      current = await readDriveStatus(client, () => {
        unconfirmed = true;
        render();
      });
    } catch (error) {
      statusError = error.message;
      throw error;
    }
    assignments = reserved;
    unconfirmed = false;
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
    if (!work) {
      messages.clear();
    }
    else if (driveId) messages.delete(driveId);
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
      await syncDrives();
    } catch (error) {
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
    if (failure && (driveId || !statusError || !current.length || page.hidden || work)) {
      await showDriveError(failure, driveId);
    }
    return !failure;
  }

  async function showDriveError(note, driveId, action) {
    if (driveId && !page.hidden && !dialog.active && driveAnchor(driveId).matches('.drive-card')) {
      messages.set(driveId, driveFailure(note, action));
      render();
      return;
    }
    const raw = note;
    note = driveError(note);
    while (dialog.active) {
      await new Promise(resolve => dialog.dialog.addEventListener('close', resolve, {once: true}));
    }
    const partitionSaveError = 'The C64U did not show the expected menu. No partition save could be confirmed.';
    const centered = driveId === 'softiec' && note.includes(partitionSaveError);
    return dialog.show({
      title: driveTitle(driveId) + ' Error',
      note: centered ? 'Manager could not confirm that your partitions were saved. Check the partition list before making more changes.' : explainProblem(note, 'drive'),
      fields:[technicalDetails(raw)],
      accept: 'Close', centered, kind:'error', dismissOnly: true, panelChrome: true,
      anchor: page.hidden ? undefined : driveAnchor(driveId)
    });
  }

  async function setPower(expected, on, toggle) {
    if (working) return;
    working = true;
    const {id} = expected;
    const action = id === 'softiec' ? 'mode' : 'enabled';
    const value = action === 'mode' ? (on ? 'Enabled' : 'Disabled') : on;
    // Only the button previews the request. Keep the confirmed drive record for rollback.
    messages.delete(id);
    pendingPower = {id, on};
    toggle.textContent = on ? 'ON' : 'OFF';
    toggle.setAttribute('aria-pressed', String(on));
    toggle.setAttribute('aria-busy', 'true');
    toggle.disabled = true;
    cards.inert = true;
    let failure;
    try {
      const result = await backend.request('drive-change', {expected, action, value});
      let after = result?.confirmedPower;
      if (result == null) {
        // Older servers return no readback. Read once without repeating the write.
        const drives = await backend.request('drive-status');
        after = drives.find(d => d.id === id);
      }
      if (after?.id !== id || after.number !== expected.number || after.type !== expected.type ||
          after.image !== expected.image || typeof after.enabled !== 'boolean' || after[action] !== value) {
        throw new Error('The C64U did not confirm the power change. Use Refresh to check the current state.');
      }
      Object.assign(expected, after);
    } catch (error) {
      failure = error.message || 'The drive power change failed.';
    } finally {
      cards.inert = false;
      pendingPower = undefined;
      working = false;
      render();
    }
    if (failure) await showDriveError(failure, id, 'power');
    else return {drive:expected};
  }

  async function change(expected, action, value) {
    if (action === 'eject' && expected.mountMode === 'unlinked' && !await dialog.show({
      title: `Eject disk from drive ${expected.number}?`,
      note: 'Ejecting this disk will discard temporary changes.',
      yesNo: true, focusCancel: true, panelChrome: true
    })) return false;
    return update(() => backend.request('drive-change', {expected, action, value}), undefined, false, expected.id);
  }

  async function saveMappings(drive) {
    if (working || choosingMapping || dialog.active || !canControlMachine()) return;
    await update(
      () => backend.request('virtual-drive-save-partitions', {expected: drive.partitions}),
      'Saving Virtual Hard Drive partitions', true, drive.id, 'Partitions saved');
  }

  function mappingButton(text, drive, operation, getPartition) {
    const invoke = async () => {
      if (working || choosingMapping || dialog.active || !canControlMachine()) return;
      choosingMapping = true;
      control.disabled = true;
      try {
        await editMapping(drive, operation, getPartition?.());
      } finally {
        choosingMapping = false;
        render();
      }
    };
    const control = button(text,invoke);
    control.invokeMapping=invoke;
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
      await showDriveError(error.message, drive.id);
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
        presentProblem(dialog.error, error.message, 'file');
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

  function mountFile(action, location, name, options) {
    if (working) throw new Error('A drive operation is in progress. Try again when it finishes.');
    return update(async () => {
      if (!await requestDiskMount(dialog, args => backend.disk(action, location, name, args), options)) return false;
      rememberRecent?.(location, name);
    }, undefined, false, options.drive);
  }

  async function chooseEject() {
    if (working) throw new Error('A drive operation is in progress. Try again when it finishes.');
    await syncDrives();
    render();
    const drives = current.filter(d => ['a', 'b'].includes(d.id));
    const choice = element('select');
    for (const drive of drives) {
      const disk = drive.image.split('/').at(-1) || 'Empty';
      const item = new Option(`Drive ${drive.id.toUpperCase()} · Drive ${drive.number} · ${disk}`, drive.id);
      item.disabled = !drive.image;
      choice.add(item);
    }
    const mounted = drives.find(d => d.image);
    if (!mounted) throw new Error('No disk is mounted in Drive A or Drive B.');
    choice.value = mounted.id;
    const drive = await dialog.show({
      title: 'Eject Disk', accept: 'Eject', fields: [label('Drive', choice)],
      value: () => drives.find(d => d.id === choice.value)
    });
    if (!drive) return;
    if (working) throw new Error('A drive operation is in progress. Try again when it finishes.');
    await change(drive, 'eject');
  }

  async function menuAction(item,createBlank) {
    const {action,drive:expected,on,model}=item;
    if (working || choosingMapping || dialog.active || !canControlMachine()) throw Error('Wait for the current operation to finish.');
    if (action==='reset') return reset();
    if (action==='reboot') return reboot();
    if (!await refresh()) throw Error('Refresh before trying again.');
    const drive=current.find(d=>d.id===expected.id);
    if (!drive || ['number','enabled','mode','image','type'].some(k=>drive[k]!==expected[k]))
      throw Error('The drive changed. Open the action menu again to see the current options.');
    const card=cards.querySelector('[data-drive="'+drive.id+'"]');
    const control=selector=>{
      const el=card?.querySelector(selector);
      if (!el || el.disabled) throw Error('This control is unavailable. Check the drive on the Drives page.');
      return el;
    };
    switch (action) {
      case 'power': return setPower(drive,on,control('.drive-toggle'));
      case 'type': {
        const menu=control('.drive-type-picker select');
        if (![...menu.options].some(o=>o.value===model && !o.disabled)) throw Error('This drive type is unavailable.');
        return change(drive,'type',model);
      }
      case 'eject': return change(drive,'eject');
      case 'resetDrive':
        if (!await dialog.show({title:'Reset '+driveTitle(drive.id)+'?',note:'This interrupts work on this virtual drive. Make sure no disk operation is running.',
          accept:'Reset Drive',destructive:true,focusCancel:true,panelChrome:true})) return;
        return update(()=>backend.request('drive-change',{expected:drive,action:'reset',confirmed:true}),'Resetting drive',true,drive.id);
      case 'blank':
        if (drive.image || !drive.enabled || assignments[drive.number]) throw Error('Use an empty, available virtual drive.');
        return update(async ()=>{
          const selected=await createBlank(drive);
          if (!selected) return false;
          if (!await requestDiskMount(dialog,args=>backend.request('drive-mount',args),selected)) return false;
          rememberRecent?.(selected.location,selected.name);
        },undefined,false,drive.id);
      case 'save': return saveMappings(drive);
      case 'map': return control('.storage-drive-mapped button').invokeMapping();
      case 'partitions': {
        const select=control('.storage-drive-partition-select select');
        const list=element('ol');
        for (const option of select.options) list.append(element('li',option.text));
        return dialog.show({title:'Virtual Hard Drive Partitions',fields:[list],dismissOnly:true,accept:'Close',panelChrome:true});
      }
      default: throw Error('This action is unavailable.');
    }
  }

  return {refresh, chooseEject, mountFile, chooseNumber, configure, snapshot:id=>current.find(d=>d.id===id), menuAction, machineActions: {floppies: ejectFloppies}};
}
