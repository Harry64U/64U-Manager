// SPDX-License-Identifier: GPL-2.0-or-later

export function preferredDrive(drives, requiredType) {
  const compatible = drives.filter(drive => drive.compatible);
  return compatible.find(drive => drive.sameImage && drive.type === requiredType) ??
    compatible.find(drive => !drive.image && drive.type === requiredType) ??
    compatible.find(drive => !drive.image) ??
    compatible.find(drive => drive.type === requiredType) ?? compatible[0];
}

// Retry only the read. A lost reply never authorizes repeating a disk operation.
export async function readDriveStatus(backend, unconfirmed, wait = () => new Promise(resolve => setTimeout(resolve, 250))) {
  try {
    return await backend.request('drive-status');
  } catch {
    unconfirmed();
    await wait();
    try {
      return await backend.request('drive-status');
    } catch (error) {
      throw new Error('Drive status is unconfirmed. Use Refresh to retry. ' + error.message);
    }
  }
}

const modeLabels = {readwrite: 'read-write access', readonly: 'read-only access', unlinked: 'temporary writes'};

function replacementQuestion({number, image, path, run, sameImage, currentMode, mode, type, requiredType}) {
  const sameName = image.split('/').at(-1) === path.split('/').at(-1);
  const label = value => sameName ? value : value.split('/').at(-1);
  const model = type !== requiredType ? ` in ${requiredType} mode` : '';
  let note = sameImage
    ? `Remount "${path.split('/').at(-1)}"${model} with ${modeLabels[mode]}${run ? ' and run it' : ''}?`
    : `Eject "${label(image)}" and ${run ? 'run' : 'load'} "${label(path)}"?`;
  if (currentMode === 'unlinked') note += '\nEjecting this disk will discard temporary changes.';
  if (!currentMode) note += '\nCurrent access is unknown. Ejecting could discard temporary changes.';
  return {title: `Drive ${number} already contains a disk.`, note, yesNo: true, focusCancel: true, panelChrome: true};
}

export async function requestDiskMount(dialog, mount, options) {
  let result = await mount(options);
  if (result?.duplicateMount) {
    const choice = await duplicateChoice(dialog, result);
    if (!choice) return false;
    options = {...options, duplicateMount: choice};
    result = await mount(options);
  }
  if (result?.replacement) {
    if (!await dialog.show(replacementQuestion(result.replacement))) return false;
    result = await mount({...options, replacement: result.replacement});
  }
  if (result?.duplicateMount || result?.replacement) {
    throw new Error('The mount conditions changed. Choose the disk again.');
  }
  return true;
}

function duplicateChoice(dialog, result) {
  const readOnly = document.createElement('button');
  readOnly.type = 'submit';
  readOnly.value = 'readonly';
  readOnly.textContent = 'Load Disk R/O';
  readOnly.className = 'ui-action-button';
  return dialog.show({
    title: 'Disk Already Mounted',
    note: 'This disk image is already mounted on another drive',
    accept: 'Load Anyway',
    acceptDisabled: !result.duplicateMount.allowOriginal,
    choices: [readOnly],
    actionsClass: 'ui-equal-actions',
    focusCancel: true,
    footerActions: true,
    centered: true,
    value: selection => selection
  });
}
