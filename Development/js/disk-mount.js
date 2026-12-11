// SPDX-License-Identifier: CC0-1.0

export async function requestDiskMount(dialog, mount, options) {
  let result = await mount(options);
  if (!result?.duplicateMount) return true;

  const readOnly = document.createElement('button');
  readOnly.type = 'submit';
  readOnly.value = 'readonly';
  readOnly.textContent = 'Load Read-Only';
  readOnly.className = 'ui-action-button';
  const choice = await dialog.show({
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
  if (!choice) return false;
  result = await mount({...options, duplicateMount: choice});
  if (result?.duplicateMount) throw new Error('Load Read-Only is required while this image is mounted on another drive.');
  return true;
}
