// SPDX-License-Identifier: CC0-1.0
export function fileListTable(variant = '', columns = ['Name', 'Type', 'Date Modified', 'Size']) {
  const table = document.createElement('table');
  table.className = 'ui-file-list' + (variant ? ' ' + variant : '');
  const row = table.createTHead().insertRow();
  for (const label of columns) {
    const cell = document.createElement('th');
    cell.scope = 'col';
    switch (label) {
      case 'Name': case 'Filename': cell.className = 'file-name-heading'; break;
      case 'Type': cell.className = 'type-cell'; break;
      case 'Date Modified': cell.className = 'modified-cell'; break;
      case 'Size': case 'Blocks': case 'Bytes': cell.className = 'size-cell'; break;
    }
    const text = document.createElement('span');
    text.textContent = label;
    cell.append(text);
    row.append(cell);
  }
  table.createTBody();
  return table;
}
