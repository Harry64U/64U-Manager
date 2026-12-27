// SPDX-License-Identifier: GPL-2.0-or-later
// Native directory data stays in the service. Only the revision and row
// index come back from the browser when the user selects a program.
export function floppyDialogs({element, dialog}) {
  function action(name, value) {
    const control = element('button', name, 'ui-action-button');
    control.type = 'submit';
    control.value = value;
    return control;
  }

  function directory(number, view) {
    const container = element('div', undefined, 'physical-directory ui-dialog-panel-menu');
    const scroll = element('div', undefined, 'physical-list');
    const table = element('table');
    table.setAttribute('aria-label', 'Drive ' + number + ' directory');
    const heading = table.createTHead().insertRow();
    for (const name of ['Filename','File type','Blocks']) heading.append(element('th', name));
    const body = table.createTBody();
    const load = action('Load Program', 'load');
    const run = action('Run Program', 'run');
    load.disabled = run.disabled = true;
    let index;
    for (const [i, file] of view.entries.entries()) {
      const row = body.insertRow();
      const cell = row.insertCell();
      if (file.program) {
        const label = element('label');
        const radio = element('input');
        radio.type = 'radio';
        radio.name = 'physical-prg';
        radio.onchange = () => {
          index = i;
          load.disabled = run.disabled = false;
        };
        label.append(radio, element('span', file.name));
        cell.append(label);
        row.onclick = event => {
          if (!event.target.closest('label')) radio.click();
        };
      } else cell.textContent = file.name;
      row.insertCell().textContent = file.type;
      row.insertCell().textContent = file.blocks;
    }
    if (!view.entries.length) {
      const empty = body.insertRow().insertCell();
      empty.colSpan = 3;
      empty.textContent = 'Empty disk';
    }
    scroll.append(table);
    container.append(scroll, element('strong', view.free + ' blocks free'));
    return dialog.show({
      title: 'Directory · Drive ' + number, note: (view.name || 'Untitled')+' · ID '+view.id,
      fields: [container], centered: true, footerActions: true, actionsClass: 'ui-equal-actions',
      choices: [load, run], accept: 'Refresh', cancelLabel: 'Close',
      value: key => ({action: key === 'accept' ? 'directory' : key, index, revision: view.revision})
    });
  }

  async function format(number) {
    const fields = element('div', undefined, 'ui-dialog-panel-menu physical-format');
    function field(title, limit, pattern) {
      const label = element('label', title);
      const input = element('input');
      input.type = 'text';
      input.maxLength = limit;
      input.required = true;
      input.pattern = pattern;
      input.autocomplete = 'off';
      input.oninput = () => { input.value = input.value.toUpperCase(); };
      label.append(input);
      fields.append(label);
      return input;
    }
    const name = field('Disk name · 1–16 characters',16,'[A-Z0-9 ._\\-]{1,16}');
    const id = field('Disk ID · two letters or digits',2,'[A-Z0-9]{2}');
    const warning = element('label');
    const check = element('input');
    check.type = 'checkbox';
    check.required = true;
    warning.append(check, element('span','Erase the entire disk in drive '+number));
    fields.append(warning);
    fields.oninput = () => {
      dialog.accept.disabled = !check.checked || !name.value.trim() ||
        !name.validity.valid || !id.validity.valid;
    };
    return dialog.show({
      title: 'Format · Drive '+number, centered:true, footerActions:true, fields:[fields],
      note:'Check the physical drive number and disk. Formatting permanently erases all files.',
      accept:'Format', acceptDisabled:true, destructive:true, focusCancel:true,
      value: () => ({action:'format', name:name.value.trim(), id:id.value, confirmed:check.checked})
    });
  }
  return {directory, format};
}
