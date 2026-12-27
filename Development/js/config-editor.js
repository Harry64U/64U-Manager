// SPDX-License-Identifier: GPL-2.0-or-later
import {formatSettingValue} from './model.js';
import {createSettingsSubpanel, lightingLabel, showLedColor} from './configurations.js';
import {addLevelIndicator, mixerRows} from './mixer-controls.js';

// Display aliases for the C64U's embedded factory ROMs.
export const factoryRomAliases = {
  'Kernal ROM': 'C64U-KERNAL.rom',
  'Basic ROM': 'C64U-BASIC.rom',
  'Char ROM': 'C64U-CHARGEN.rom',
};
export const profileRestoreNote = 'Only selected settings are restored when applying this profile.';
const unchangedNote = 'Only selected overrides are saved in the CFG file.';
const driveGroups = ['Drive A Settings', 'Drive B Settings'];
const driveFields = [
  ['Configuration', ['Drive Status', 'Drive Type', 'Drive Number', 'Extra RAM', 'Disk Swap Delay',
    'D64 GEOS Copy Protection', 'Track Twist']],
  ['ROM Selection', ['1541 ROM', '1571 ROM', '1581 ROM']],
];
const driveLabels = {'Resets when C64 resets': 'Resets When C64 Resets', 'Freezes in menu': 'Freezes in Menu',
 'Disk swap delay': 'Disk Swap Delay', 'D64 Geos Copy Protection': 'D64 GEOS Copy Protection'};
const systemGroups = {
  'Video Mode': 'video-output',
  'Joystick Input': 'input',
  'KERNAL ROM': 'rom',
  'BASIC ROM': 'rom',
  'Character ROM': 'rom',
  'REU Status': 'reu',
  'REU Size': 'reu',
  'DMA Load Mimics ID:': 'machine-tweaks',
};
// Read down each column before moving to the next.
const sections = [
  ['mixers', 'Audio & Speaker Mixer'],
  ['drives', 'Floppy Drive Settings'],
  ['input', 'Joystick & Controllers'],
  ['lighting', 'LED Lighting'],
  ['machine-tweaks', 'Machine Tweaks', ['Tape Playback Rate', 'DMA Load Mimics ID']],
  ['cartridge', 'Map Ultimate Audio'],
  ['Printer Settings', 'Printer Settings'],
  ['reu', 'RAM Expansion Unit', ['REU Status', 'REU Size']],
  ['rom', 'ROM Selection', ['KERNAL ROM', 'BASIC ROM', 'Character ROM']],
  ['cpu', 'Turbo Boost', ['Turbo Control', 'CPU Speed', 'Badline Timing', 'SuperCPU Detect']],
  ['ultisid', 'UltiSID & SID Addressing'],
  ['video-output', 'Video Settings'],
];

function mixerFields(controls, element, speaker, sourceOrder) {
  const sources = new Map();
  let master;
  let enable;
  for (const {label, name, values} of controls) {
    const select = label.querySelector('select');
    if (speaker && name === 'Speaker Enable') {
      label.classList.add('cfg-speaker-enable');
      enable = label;
      continue;
    }
    const [kind, source] = name.split(/ (.+)/, 2);
    select.setAttribute('aria-label', source === 'Master' ? 'Master Volume'
      : `${source} ${kind === 'Vol' ? 'Volume' : 'Pan'}`);
    label.firstElementChild.remove();
    label.classList.add('ui-centered-select-pill');
    label.dataset.mixerSizeLabel = select.options[0].text;
    addLevelIndicator(label, select, values, kind === 'Pan', value => values[Number(value) - 1]);
    if (source === 'Master') {
      master = label;
      master.classList.add('audio-mixer-master-volume');
      continue;
    }
    const key = source.toLowerCase();
    if (!sources.has(key)) sources.set(key, {source});
    sources.get(key)[kind] = label;
  }
  const alignedSources = new Map([...sourceOrder].map(([key, source]) => [key, sources.get(key) ?? {source}]));
  const rows = mixerRows(element, alignedSources, master, !speaker);
  if (enable) rows.splice(2, 0, enable);
  return rows;
}

function settingsSubpanel(title, controls, element) {
  const section = createSettingsSubpanel(element, title);
  section.append(...controls.map(({label}) => label));
  return section;
}

function categoryFields(key, controls, element) {
  if (!controls.length) return [];
  if (key === 'input') {
    const controllerNames = ['Joystick Input', 'Paddle Override'];
    const joystick = controls.filter(({name}) => controllerNames.includes(name));
    const mouse = controls.filter(({name}) => !controllerNames.includes(name));
    return [
      ...(joystick.length ? [settingsSubpanel('Joystick & Paddle', joystick, element)] : []),
      ...(mouse.length ? [settingsSubpanel('Mouse Settings', mouse, element)] : []),
    ];
  }
  return controls.map(({label}) => label);
}

function ultiSidPanels(settings, element) {
  const controls = settings.get('ultisid') ?? [];
  const panels = [1, 2].map(sid => settingsSubpanel(`UltiSID ${sid}`, controls
    .filter(({name}) => name.startsWith(`UltiSID ${sid} `)).map(({label, name}) => {
      label.firstElementChild.textContent = name.replace(/^UltiSID [12] /, '');
      return {label};
    }), element));
  const addresses = settings.get('sid-addressing') ?? [];
  if (addresses.length) {
    const order = ['SID Socket 1 Address', 'SID Socket 2 Address', 'Ext DualSID Range Split', 'UltiSID 1 Address', 'UltiSID 2 Address', 'UltiSID Range Split', 'Auto Address Mirroring'];
    const fields = order.flatMap(name => addresses.filter(control => control.name === name));
    const panel = settingsSubpanel('SID Addressing', fields, element);
    panel.classList.add('ui-settings-subpanel--wide', 'ui-settings-subpanel--paired-fields');
    panels.push(panel);
  }
  return panels;
}

const profileDriveOptions = ['Resets When C64 Resets', 'Freezes in Menu', 'GCR Save Align Tracks', 'Leave Menu on Mount'];

function driveColumns(settings, element) {
  return driveGroups.map((group, index) => {
    const column = element('section', undefined, 'cfg-drive-column');
    const title = `Drive ${index === 0 ? 'A' : 'B'}`;
    column.setAttribute('aria-label', title);
    const controls = settings.get(group) ?? [];
    for (const [section, names] of driveFields) {
      const order = section === 'Configuration' ? [...names, ...profileDriveOptions] : names;
      const fields = order.flatMap(name => controls.filter(control => control.name === name));
      if (fields.length) column.append(settingsSubpanel(`${title} ${section}`, fields, element));
    }
    return column;
  });
}

const lightingGroups = [['led', 'LED Strip Lighting'], ['keyboard', 'Keyboard Lighting']];
const lightingFields = ['Mode', 'Auto SID Mode', 'Pattern', 'SID Source', 'Intensity', 'Fixed Color', 'Color Tint'];

function lightingColumns(settings, element) {
  const panels = lightingGroups.flatMap(([group, title]) => {
    const controls = settings.get(group) ?? [];
    if (!controls.length) return [];
    const fields = lightingFields.flatMap(name => controls.filter(control => control.name === name));
    const panel = settingsSubpanel(title, fields, element);
    panel.dataset.combinedFieldPeer = 'lighting';
    return [panel];
  });
  const outputs = settings.get('power-leds');
  if (outputs?.length) {
    const power = settingsSubpanel('Power LED Outputs', outputs, element);
    power.classList.add('ui-settings-subpanel--wide', 'ui-settings-subpanel--paired-fields');
    panels.push(power);
  }
  return panels;
}

function mixerColumns(settings, element) {
  const groups = [['audio', 'Audio Mixer'], ['speaker', 'Speaker Mixer']];
  const sources = new Map();
  for (const [group] of groups) {
    for (const {name} of settings.get(group) ?? []) {
      if (!/^(Vol|Pan) /.test(name) || name === 'Vol Master') continue;
      const source = name.slice(4);
      sources.set(source.toLowerCase(), source);
    }
  }
  return groups.flatMap(([group, title]) => {
    const controls = settings.get(group) ?? [];
    if (!controls.length) return [];
    const section = createSettingsSubpanel(element, title);
    const grid = element('div', undefined, `ui-combined-fields ui-overlay-control-columns ${group}-mixer-fields`);
    grid.append(...mixerFields(controls, element, group === 'speaker', sources));
    section.append(grid);
    return [section];
  });
}

export function createConfigurationEditor(config, {element, framedSelect, readOnly = false, onChange}) {
  const profile = config.profileName !== undefined;
  const note = profile ? profileRestoreNote : unchangedNote;
  const settings = new Map();
  const choices = [];
  for (const field of config.fields) {
    if (!profile && (field.maxLength || field.numeric)) {
      // An explicit empty string is distinct from removing an override.
      const label = element('div', undefined, 'ui-labeled-field ui-input-frame cfg-text');
      const enable = element('input');
      enable.type = 'checkbox';
      enable.checked = field.selected !== null;
      enable.setAttribute('aria-label', 'Override ' + field.label);
      const input = element('input');
      input.type = field.key === 'Network Password' ? 'password' : 'text';
      input.autocomplete = 'off';
      input.setAttribute('aria-label', field.label);
      if (field.numeric) {
        input.type = 'number';
        input.min = field.min;
        input.max = field.max;
      } else input.maxLength = field.maxLength;
      input.value = field.selected ?? '';
      input.disabled = !enable.checked;
      input.placeholder = enable.checked ? 'Empty value' : 'Use Current Setting';
      enable.addEventListener('change', () => {
        input.disabled = !enable.checked;
        input.placeholder = enable.checked ? 'Empty value' : 'Use Current Setting';
        if (enable.checked) input.focus();
      });
      label.append(element('span', field.label), enable, input);
      choices.push({field, read: () => enable.checked ? input.value : null});
      if (!settings.has(field.group)) settings.set(field.group, []);
      settings.get(field.group).push({label, name: field.label});
      continue;
    }
    const control = element('select');
    control.disabled = readOnly;
    const rom = field.label.endsWith(' ROM');
    control.add(new Option('Use Current Setting', '0'));
    const options = field.group === 'speaker' && field.key === 'Speaker Enable'
      ? ['Enabled', 'Disabled'].filter(value => field.values.includes(value)) : field.values;
    const values = [null, ...options];
    if (field.selected !== null && !values.includes(field.selected)) values.push(field.selected);
    for (const [index, value] of values.entries()) {
      if (!index) continue;
      const option = new Option(value === '' ? (factoryRomAliases[field.key] ?? value) :
        field.values.includes(value) || rom ? formatSettingValue(field.key, value) : `${formatSettingValue(field.key, value)} (existing value)`, String(index));
      if ((profile || systemGroups[field.label] === 'rom') && !field.values.includes(value)) option.disabled = true;
      control.add(option);
    }
    control.value = String(values.indexOf(field.selected));
    const describeValue = () => {
      const value = values[Number(control.value)];
      const text = control.selectedOptions[0].textContent;
      control.title = rom && value !== null && !field.values.includes(value) ? `${text} (existing value)` : text;
    };
    describeValue();
    control.addEventListener('change', describeValue);
    if (onChange) control.addEventListener('change', onChange);
    choices.push({field, control, values});

    const lighting = field.group === 'led' || field.group === 'keyboard';
    const name = lighting ? lightingLabel(field.key)
      : field.key === 'SuperCPU Detect (D0BC)' ? 'SuperCPU Detect'
      : field.label === 'DMA Load Mimics ID:' ? 'DMA Load Mimics ID' : driveLabels[field.key] ?? field.label;
    const label = element('label', undefined, 'ui-labeled-field ui-input-frame');
    label.title = field.restoreLimit ? name+' · '+field.restoreLimit : name;
    label.append(element('span', name), framedSelect(control));
    if (lighting && field.key === 'Fixed Color') {
      const paint = () => showLedColor(label, values[Number(control.value)]);
      control.addEventListener('input', paint);
      control.addEventListener('change', paint);
      paint();
    }
    const group = systemGroups[field.label] ??
      (field.group === 'Tape Settings' ? 'machine-tweaks' : field.group ?? field.category);
    if (!settings.has(group)) settings.set(group, []);
    settings.get(group).push({label, name, values: field.values});
  }

  const fields = element('div', undefined, 'config-editor-fields ui-dialog-panel-menu');
  const categories = element('div', undefined, 'configurations-categories config-editor-categories ui-button-group ui-category-buttons');
  categories.setAttribute('role', 'group');
  categories.setAttribute('aria-label', profile ? 'Profile categories' : 'CFG categories');
  const panel = element('dialog', undefined, 'ui-dialog--main ui-dialog--panel');
  panel.id = 'cfg-category-panel';
  panel.setAttribute('aria-labelledby', 'cfg-category-title');
  const header = element('header', undefined, 'ui-dialog-panel-header');
  const heading = element('h2');
  heading.id = 'cfg-category-title';
  header.append(heading);
  const close = element('button', 'Close', 'ui-action-button ui-dialog-panel-close');
  close.type = 'button';
  close.autofocus = true;
  close.addEventListener('click', () => panel.close());
  const scroll = element('div', undefined, 'ui-dialog-panel-scroll');
  const panelFields = element('div', undefined, 'config-editor-panel-fields ui-combined-fields');
  scroll.append(panelFields);
  const footer = element('footer', note, 'ui-panel-footer ui-panel-footer--centered');
  panel.append(header, close, scroll, footer);
  let selectedCategory;
  panel.addEventListener('close', () => {
    selectedCategory?.setAttribute('aria-pressed', 'false');
    selectedCategory?.focus();
    selectedCategory = undefined;
    panelFields.replaceChildren();
  });
  // Keep the CFG categories in the same column and row, then append profile-only categories.
  const columnSize = sections.length / 2;
  const menu = profile ? [
    ...sections.slice(0, columnSize), ['iec-diagnostics', 'IEC Diagnostics'], ['hardware', 'Power Settings'],
    ...sections.slice(columnSize), ['sid-player', 'SID Player'], ['native-menu', 'User Interface'],
  ] : [
    ...sections.map(([id, title, order]) => [id, id === 'cartridge' ? 'Cartridge & Expansion' : title, order]),
    ['modem', 'SwiftLink Modem'], ['reu-preload', 'REU Preload'],
    ['SoftIEC Drive Settings', 'Software IEC'], ['iec-diagnostics', 'IEC Diagnostics'],
    ['sid-sockets', 'SID Sockets'], ['sid-player', 'SID Player'],
    ['hardware', 'Power Settings'], ['system-bus', 'System Bus'],
    ['network', 'Network Settings'], ['ethernet', 'Ethernet'], ['wifi', 'Wi-Fi'],
    ['streams', 'Data Streams'], ['native-menu', 'User Interface']
  ];
  for (const [key, title, order] of menu) {
    const drives = key === 'drives';
    const mixers = key === 'mixers';
    const lighting = key === 'lighting';
    const ultiSid = key === 'ultisid';
    const groups = drives ? driveGroups : mixers ? ['audio', 'speaker']
      : lighting ? [...lightingGroups.map(([group]) => group), 'power-leds']
      : ultiSid ? ['ultisid', 'sid-addressing'] : [key];
    const controls = groups.flatMap(group => settings.get(group) ?? []);
    if (order) controls.sort((a, b) => order.indexOf(a.name) - order.indexOf(b.name));
    const content = drives ? driveColumns(settings, element)
      : mixers ? mixerColumns(settings, element)
      : lighting ? lightingColumns(settings, element)
      : ultiSid ? ultiSidPanels(settings, element) : categoryFields(key, controls, element);
    const button = element('button', title);
    button.type = 'button';
    button.disabled = !controls.length;
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-controls', panel.id);
    button.setAttribute('aria-haspopup', 'dialog');
    button.addEventListener('click', () => {
      if (panel.open || selectedCategory) return;
      selectedCategory = button;
      button.setAttribute('aria-pressed', 'true');
      heading.textContent = title;
      panel.dataset.category = key;
      footer.textContent = key === 'network' ? 'CFG files store passwords in plain text. Protect this file.' :
        controls.some(({label}) => label.classList.contains('cfg-text'))
          ? 'Check a text field to override it. Uncheck it to use the current setting.' : note;
      panelFields.replaceChildren(...content);
      panel.showModal();
      scroll.scrollTop = 0;
    });
    categories.append(button);
  }
  categories.style.setProperty('--cfg-category-rows', Math.ceil(categories.childElementCount / 2));
  if (config.warnings?.length) {
    const warnings = element('div', undefined, 'cfg-review');
    warnings.append(element('strong', 'Unsupported settings will be preserved unchanged.'));
    for (const warning of config.warnings) warnings.append(element('p', warning));
    fields.append(warnings);
  }
  fields.append(categories);
  if (categories.querySelector('button:enabled')) {
    fields.append(panel);
  } else if (!profile) {
    fields.append(element('p', 'No supported settings were reported.'));
  }

  const draft = () => ({
    revision: config.revision,
    changes: choices.flatMap(({field, control, values, read}) => {
      const value = read ? read() : values[Number(control.value)];
      return value === field.selected ? [] : [{category: field.category, key: field.key, value}];
    })
  });
  function reset(readOnly) {
    for (const {field, control, values} of choices) {
      if (!control) continue;
      control.disabled = readOnly;
      const saved = String(values.indexOf(field.selected));
      if (control.value !== saved) {
        control.value = saved;
        control.dispatchEvent(new Event('change'));
      }
    }
  }
  return {fields, draft, reset};
}

export function editConfiguration(dialog, config, controls) {
  const {fields, draft} = createConfigurationEditor(config, controls);
  return dialog.show({
    title: `Edit Config: ${config.filename}`,
    note: unchangedNote,
    panelChrome: true,
    accept: 'Save Configuration',
    focusCancel: true,
    fields: [fields],
    value: draft
  });
}
