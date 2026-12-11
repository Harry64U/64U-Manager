// SPDX-License-Identifier: CC0-1.0
import {addLevelIndicator, mixerRows} from './mixer-controls.js';
import {paintColorChoice} from './screen-colors.js';
import {UI_CONFIRMATION_MS} from './ui-timing.js';

const labels = {
  'LedStrip Mode': 'Mode',
  'LedStrip Auto SID Mode': 'Auto SID Mode',
  'LedStrip Pattern': 'Pattern',
  'LedStrip SID Select': 'SID Source',
  'Strip Intensity': 'Intensity',
  'Disk swap delay': 'Disk swap delay (×100 ms)',
  'Track Twist': 'Track Twist (×100)',
  'Basic ROM': 'BASIC ROM',
  'Char ROM': 'Character ROM',
  'HDMI Scan lines': 'HDMI Scan Lines',
  'TimeZone': 'Time Zone',
  'Ulticopy Uses disk name': 'Ulticopy Uses Disk Name',
  'Filename overflow squeeze': 'Filename Overflow Squeeze',
  'Joystick Swapper': 'Joystick Input',
  'Allow Autoconfig uses UltiSid': 'Allow UltiSID Autoconfig',
  'Map Ultimate Audio $DF20-DFFF': 'Map Ultimate Audio',
  'LED Select Top': 'Power LED Output 1',
  'LED Select Bot': 'Power LED Output 2',
  'DMA Load Mimics ID:': 'DMA Load Mimics ID',
  'SuperCPU Detect (D0BC)': 'SuperCPU Detect',
  'Do RING sequence (incoming)': 'Do RING Sequence',
  'Drop connection on DTR low': 'Drop Connection on DTR Low',
  'Set Socket Opt TCP_NODELAY': 'TCP_NODELAY',
};

const driveOptionLabels = {
  'Extra RAM': 'Extra RAM',
  'Disk swap delay': 'Disk Swap Delay (×100 ms)',
  'Freezes in menu': 'Freezes in Menu',
  'Resets when C64 resets': 'Resets When C64 Resets',
  'D64 Geos Copy Protection': 'D64 GEOS Copy Protection',
  'GCR Save Align Tracks': 'GCR Save Align Tracks',
  'Track Twist': 'Track Twist (×100)',
  'Leave Menu on Mount': 'Leave Menu on Mount',
};

function isDriveOptions(group) {
  return group === 'drive-a-options' || group === 'drive-b-options';
}

// Native fixed colors follow the firmware's 24 equally spaced hues, then white.
const ledHues = ['Red', 'Scarlet', 'Orange', 'Amber', 'Yellow', 'Lemon-Lime', 'Chartreuse', 'Lime',
  'Green', 'Jade', 'Spring Green', 'Aquamarine', 'Cyan', 'Deep Sky Blue', 'Azure', 'Royal Blue',
  'Blue', 'Indigo', 'Violet', 'Purple', 'Magenta', 'Fuchsia', 'Rose', 'Cerise'];
const ledLabels = {'Strip Intensity': 'Intensity', 'Color tint': 'Color Tint'};

const interfaceLabels = {
  'Static IP': 'IP Address',
  'Static Netmask': 'Netmask',
  'Static Gateway': 'Gateway',
  'Static DNS': 'DNS',
};
const networkInterfaces = {ethernet: 'Ethernet', wifi: 'Wi-Fi'};
const networkPanelOrder = ['Network Identity', ...Object.values(networkInterfaces), 'Network Services', 'Time Synchronization'];

const modemInformation = new Set(['Modem Interface', 'Hardware Mode']);
const modemPanels = {
  'Modem Interface': 'Modem Configuration',
  'Hardware Mode': 'Modem Configuration',
  'ACIA (6551) Mapping': 'Modem Configuration',
  'Listening Port': 'Modem Configuration',
  'Do RING sequence (incoming)': 'Handshaking',
  'Drop connection on DTR low': 'Handshaking',
  'RTS Handshake (Rx)': 'Handshaking',
  'CTS Behavior': 'Handshaking',
  'DCD Behavior': 'Handshaking',
  'DSR Behavior': 'Handshaking',
  'Modem Offline Text': 'Modem Response Files',
  'Modem Connect Text': 'Modem Response Files',
  'Modem Busy Text': 'Modem Response Files',
  'Automatic Rx Pushback': 'Performance',
  'Set Socket Opt TCP_NODELAY': 'Performance',
  'Loop Delay': 'Performance',
};
const modemPanelColumns = [
  ['Modem Configuration', 'Modem Response Files'],
  ['Handshaking', 'Performance'],
];

const networkPanels = {
  'Host Name': 'Network Identity',
  'Unique ID': 'Network Identity',
  'SNTP Enable': 'Time Synchronization',
  TimeZone: 'Time Synchronization',
  'Time Server 1': 'Time Synchronization',
  'Time Server 2': 'Time Synchronization',
  'Time Server 3': 'Time Synchronization',
};

const sidPanelOrder = ['SID Socket 1', 'SID Socket 2', 'UltiSID 1', 'UltiSID 2',
  'Physical SID Addressing', 'UltiSID Addressing', 'SID Player & Mirroring'];

function mixerSaveScope(flashMixers = []) {
  if (flashMixers.length === 2) return 'Save writes each changed mixer category to C64U flash.';
  if (!flashMixers.length) return 'Changes apply to the current session.';
  const [persistentMixer] = flashMixers;
  const sessionMixer = persistentMixer === 'Audio Mixer' ? 'Speaker Mixer' : 'Audio Mixer';
  return `${persistentMixer} changes save to C64U flash. ${sessionMixer} changes apply to the current session.`;
}

function lightingSaveScope(flashCategories = []) {
  if (flashCategories.length === 2) return 'Save writes changed LED Strip and Keyboard Lighting categories to C64U flash.';
  if (!flashCategories.length) return 'Lighting changes apply to the current session.';
  return flashCategories[0] === 'LED Strip Settings'
    ? 'LED Strip changes save to C64U flash. Keyboard Lighting changes apply to the current session.'
    : 'Keyboard Lighting changes save to C64U flash. LED Strip changes apply to the current session.';
}

function sidField(name) {
  const detected = /^SID Detected Socket ([12])$/.exec(name);
  if (detected) return {panel: `SID Socket ${detected[1]}`, label: 'Detected SID', status: true};
  const socket = /^SID Socket ([12])(?: (1K Ohm Resistor|Capacitors))?$/.exec(name);
  if (socket) return {panel: `SID Socket ${socket[1]}`, label: socket[2] ?? 'Socket Enable'};
  const ultiSid = /^(UltiSID [12]) (Filter Curve|Filter Resonance|Combined Waveforms|Digis Level)$/.exec(name);
  if (ultiSid) return {panel: ultiSid[1], label: ultiSid[2]};
  if (/^SID Socket [12] Address$/.test(name) || name === 'Ext DualSID Range Split') {
    return {panel: 'Physical SID Addressing', label: name.replace(/^SID Socket /, 'Socket ')};
  }
  if (name.startsWith('UltiSID ')) return {panel: 'UltiSID Addressing', label: name};
  return {panel: 'SID Player & Mirroring', label: labels[name] ?? name};
}

export function lightingLabel(key) {
  return ledLabels[key] ?? labels[key] ?? key;
}

export function showLedColor(pill, value) {
  const hue = ledHues.indexOf(value);
  if (hue < 0 && value !== 'White') {
    pill.classList.remove('ui-color-pill');
    return;
  }
  const rise = hue % 4 * 255 / 4;
  const fall = 255 - rise;
  const channels = value === 'White' ? [255, 255, 255] : [
    [255, rise, 0], [fall, 255, 0], [0, 255, rise],
    [0, fall, 255], [rise, 0, 255], [255, 0, fall],
  ][Math.floor(hue / 4)];
  const color = '#' + channels.map(channel => Math.round(channel).toString(16).padStart(2, '0')).join('');
  pill.classList.add('ui-color-pill');
  paintColorChoice(pill, color);
}

export function createSettingsSubpanel(element, title, id) {
  const section = element('section', undefined, 'drive-card ui-settings-subpanel ui-combined-fields');
  const heading = element('h2', title);
  if (id) {
    heading.id = id;
    section.setAttribute('aria-labelledby', id);
  }
  const header = element('header', undefined, 'settings-panel-heading');
  header.append(heading);
  section.append(header);
  return section;
}

export function createConfigurations({page, drivePage, overlay, backend, dialog, element, framedSelect, showActivity, panels, refreshJoystick, refreshTurbo}) {
  const categories = [...page.querySelectorAll('[data-config-group]')];
  const close = overlay.querySelector('[data-settings-close]');
  const content = overlay.querySelector('.ui-dialog-panel-scroll');
  const form = overlay.querySelector('#advanced-configuration-panel');
  const formHeader = form.querySelector('.ui-dialog-panel-header');
  const formActions = formHeader.querySelector('[data-config-actions]');
  const title = formHeader.querySelector('h2');
  const formBody = form.querySelector('.ui-configuration-content');
  const footer = form.querySelector('[data-config-footer]');
  const saveScopeNote = footer.querySelector('[data-config-save-scope]');
  const powerLedNote = footer.querySelector('[data-config-led-note]');
  const sessionNote = footer.querySelector('[data-config-session-note]');
  const powerNotes = footer.querySelectorAll('[data-config-power-note]');
  const rebootNote = footer.querySelector('[data-config-reboot-note]');
  const fields = form.querySelector('.configurations-fields');
  const persistence = form.querySelector('[data-config-persistence]');
  const status = form.querySelector('[role="status"]');
  const error = form.querySelector('[role="alert"]');
  const actions = Object.fromEntries([...form.querySelectorAll('[data-config-action]')]
    .map(button => [button.dataset.configAction, button]));
  let selected;
  let driveNotices;
  let restoreHeader;
  let busy = false;
  let refreshRequired = false;
  let configurationConfirmationTimer;
  let dismissConfigurationConfirmation;
  const controls = new Map();

  function message(node, value = '') {
    node.textContent = value;
    node.hidden = !value;
  }

  function changes() {
    const values = {};
    const expected = {};
    for (const [name, setting] of controls) {
      if (!setting.writable) continue;
      const {control, current} = setting;
      const value = typeof current === 'number' ? control.valueAsNumber : control.value;
      if (value !== current) {
        values[name] = value;
        expected[name] = current;
      }
    }
    return {values, expected};
  }

  function updateButtons() {
    categories.forEach(button => { button.disabled = busy; });
    actions.refresh.disabled = close.disabled = busy;
    for (const {control, writable} of controls.values()) control.disabled = busy || !writable;
    const modem = selected?.dataset.configGroup === 'modem';
    const dirty = Object.keys(changes().values).length > 0;
    actions.save.textContent = modem ? (dirty ? 'Save' : 'Reapply') : selected?.dataset.configGroup === 'hardware' ? 'Apply' : 'Save';
    actions.save.disabled = busy || refreshRequired || (!dirty && (!modem || !controls.has('Listening Port'))) ||
      !form.checkValidity();
  }

  function readOnlyPill(label, value) {
    const pill = element('div', undefined, 'ui-labeled-field');
    pill.append(element('span', label), element('output', value === '' ? 'Off' : value));
    return pill;
  }

  function render(result) {
    controls.clear();
    fields.replaceChildren();
    const group = selected?.dataset.configGroup;
    const mixer = group === 'mixers';
    const sid = group === 'sid';
    const inputDevices = group === 'input';
    const lighting = group === 'lighting';
    const network = group === 'network';
    const modem = group === 'modem';
    const driveOptions = isDriveOptions(group);
    const iecDiagnostics = group === 'iec-diagnostics';
    const subpanels = new Map();
    const sources = new Map();
    let masterVolume, speakerEnable, powerLedFields;
    const turbo = form.classList.contains('ui-turbo-panel');
    const compact = form.classList.contains('ui-compact-configuration');
    const narrow = form.classList.contains('ui-narrow-configuration');
    const fieldOrder = modem ? modemPanels : driveOptions ? driveOptionLabels : result.fields;
    const entries = Object.keys(fieldOrder).filter(name => name in result.fields).map(name => [name, result.fields[name]]);
    if (network) {
      for (const [key, title] of Object.entries(networkInterfaces)) {
        for (const name of Object.keys(interfaceLabels)) {
          const field = result.interfaces?.[key]?.[name];
          if (field) entries.push([name, {...field, panel: title}]);
        }
      }
    }
    for (const [fieldKey, field] of entries) {
      const [channel, name] = (mixer || lighting) ? fieldKey.split(':', 2) : ['', fieldKey];
      const audio = channel === 'audio';
      const {current, min, max, minLength, maxLength, presets, values, readOnly} = field;
      const modemTitle = modem ? modemPanels[name] : null;
      const modemInfo = modem && modemInformation.has(name);
      if (modem && readOnly && !modemInfo) continue;
      let target = fields;
      const sidControl = sid ? sidField(name) : null;
      const fieldLabel = sidControl?.label ?? (driveOptions ? driveOptionLabels[name] : lighting ? lightingLabel(name) : labels[name] ?? name.replace(/^Vol /, 'Volume '));
      if (sidControl || inputDevices || lighting || network || modem) {
        if (sidControl && readOnly && !sidControl.status) continue;
        const controller = inputDevices && (name === 'Joystick Swapper' || name === 'Paddle Override');
        const networkTitle = network ? (field.panel ?? networkPanels[name] ?? 'Network Services') : null;
        const lightingTitle = lighting ? (channel === 'led' ? 'LED Strip Lighting' : 'Keyboard Lighting') : null;
        const panelName = sidControl?.panel ?? networkTitle ?? modemTitle ?? lightingTitle;
        const key = panelName ? panelName.toLowerCase().replaceAll(' ', '-')
          : controller ? 'controller' : 'mouse';
        if (!subpanels.has(key)) {
          const title = panelName ?? (controller ? 'Joystick & Paddle' : 'Mouse Settings');
          const section = createSettingsSubpanel(element, title, `${group}-${key}-title`);
          if (sidControl) {
            section.classList.add('ui-combined-fields--full-labels');
            const row = sidPanelOrder.indexOf(title);
            if (row >= 4) section.classList.add(row === 6 ? 'sid-settings-player' : 'sid-settings-addressing');
          }
          if (modem) section.classList.add('ui-combined-fields--full-labels');
          if (lightingTitle) section.dataset.combinedFieldPeer = 'lighting';
          if (networkTitle === 'Network Identity') section.classList.add('ui-settings-subpanel--wide');
          if (networkTitle === 'Network Identity' || field.panel) {
            section.classList.add('ui-settings-subpanel--paired-fields');
          }
          fields.append(section);
          subpanels.set(key, section);
        }
        target = subpanels.get(key);
        if (lighting && name.startsWith('LED Select ')) {
          if (!powerLedFields) {
            powerLedFields = createSettingsSubpanel(element, 'Power LED Outputs');
            powerLedFields.classList.add('power-led-fields', 'ui-settings-subpanel--wide', 'ui-settings-subpanel--paired-fields');
          }
          target = powerLedFields;
        }
        if (sidControl?.status || (network && (readOnly || field.panel)) || modemInfo) {
          const displayLabel = field.panel ? (interfaceLabels[name] ?? fieldLabel) : fieldLabel;
          target.append(readOnlyPill(displayLabel, current));
          continue;
        }
      }
      const switchValues = sid && name.endsWith('1K Ohm Resistor') ? ['Off', 'On'] : ['Disabled', 'Enabled'];
      const [off, on] = name === 'Allow Autoconfig uses UltiSid' ? ['No', 'Yes']
        : name === 'Mouse Acceleration' ? ['Off', 'Adaptive'] : switchValues;
      const qualifiedSwitch = values?.length === 2 && values.includes(on) && values.includes(off);
      const fastResetUnavailable = name === 'Fast Reset' && Boolean(field.reason);
      if (narrow && !iecDiagnostics && !inputDevices && !lighting && readOnly && !fastResetUnavailable) continue;
      const binary = compact && !driveOptions && !iecDiagnostics && (qualifiedSwitch || fastResetUnavailable);
      const label = element(binary ? 'div' : 'label', undefined, compact ? 'ui-labeled-field ui-input-frame' : undefined);
      const mixerChannel = mixer && (name.startsWith('Vol ') || name.startsWith('Pan ')) && name !== 'Vol Master';
      const levelPill = mixerChannel || audio && name === 'Vol Master';
      if (levelPill) label.classList.add('ui-centered-select-pill');
      else label.append(element('span', fieldLabel));
      if (binary) {
        const control = element('button', undefined, 'state-switch');
        control.type = 'button';
        control.setAttribute('role', 'switch');
        control.setAttribute('aria-label', labels[name] ?? name);
        function setValue(value) {
          control.value = value;
          control.textContent = value === on ? 'ON' : 'OFF';
          control.setAttribute('aria-checked', String(value === on));
        }
        setValue(current);
        const writable = !readOnly && qualifiedSwitch;
        if (!writable) control.title = field.reason ?? 'This setting is unavailable.';
        control.addEventListener('click', () => {
          setValue(control.value === on ? off : on);
          updateButtons();
        });
        label.append(control);
        controls.set(fieldKey, {control, current, writable});
        if (mixer && name === 'Speaker Enable') speakerEnable = label;
        else target.append(label);
        continue;
      }
      if (readOnly) {
        const display = element('input');
        display.readOnly = true;
        display.value = current;
        display.placeholder = 'Not set';
        display.title = field.reason ?? String(current);
        label.append(display);
        target.append(label);
        continue;
      }
      const control = element(values ? 'select' : 'input');
      if (values) {
        for (const value of values) {
          const text = turbo && name === 'CPU Speed' ? `${value.trim()} MHz` : value;
          control.add(new Option(text, value));
        }
        if (lighting && name === 'Fixed Color') {
          showLedColor(label, current);
          control.addEventListener('input', () => showLedColor(label, control.value));
        }
        label.append(framedSelect(control));
      } else if (min !== undefined) {
        control.type = 'number';
        control.min = min;
        control.max = max;
        control.step = '1';
        control.required = true;
        label.append(control);
      } else {
        control.type = 'text';
        control.maxLength = maxLength;
        if (minLength !== undefined) {
          control.minLength = minLength;
          control.required = true;
        }
        label.append(control);
        if (presets) {
          const choices = element('datalist');
          choices.id = 'network-unique-id-presets';
          choices.append(...presets.map(value => new Option(value, value)));
          control.setAttribute('list', choices.id);
          label.append(choices);
        }
      }
      control.value = current;
      if (levelPill && values) addLevelIndicator(label, control, values, name.startsWith('Pan '));
      controls.set(fieldKey, {control, current, writable: !readOnly && (values ? values.length > 1 : maxLength !== undefined || min < max)});
      if (mixerChannel) {
        const [kind, source] = name.split(/ (.+)/, 2);
        const key = source.toLowerCase();
        if (!sources.has(key)) sources.set(key, {source});
        sources.get(key)[audio ? kind : 'Speaker'] = label;
        control.setAttribute('aria-label', `${source} ${kind === 'Vol' ? 'Volume' : 'Pan'}`);
      } else if (audio && name === 'Vol Master') {
        control.setAttribute('aria-label', 'Master Volume');
        label.classList.add('audio-mixer-master-volume');
        masterVolume = label;
      } else {
        target.append(label);
      }
    }
    if (sources.size || masterVolume || speakerEnable) {
      const audio = createSettingsSubpanel(element, 'Audio Mixer');
      const speaker = createSettingsSubpanel(element, 'Speaker Mixer');
      const audioGrid = element('div', undefined, 'ui-combined-fields ui-overlay-control-columns audio-mixer-fields');
      const speakerGrid = element('div', undefined, 'ui-combined-fields ui-overlay-control-columns speaker-mixer-fields');
      audioGrid.append(...mixerRows(element, sources, masterVolume, true));
      const speakerSources = new Map([...sources].map(([key, {source, Speaker}]) => [key, {source, Vol: Speaker}]));
      const speakerRows = mixerRows(element, speakerSources, undefined, false);
      if (speakerEnable) speakerRows.splice(2, 0, speakerEnable);
      speakerGrid.append(...speakerRows);
      audio.append(audioGrid);
      speaker.append(speakerGrid);
      fields.append(audio, speaker);
    }
    function appendSubpanels(parent, titles) {
      for (const title of titles) {
        const section = subpanels.get(title.toLowerCase().replaceAll(' ', '-'));
        if (section) parent.append(section);
      }
    }
    if (network) appendSubpanels(fields, networkPanelOrder);
    if (sid) appendSubpanels(fields, sidPanelOrder);
    if (powerLedFields) fields.append(powerLedFields);
    if (modem) {
      for (const titles of modemPanelColumns) {
        const column = element('div', undefined, 'ui-subpanel-stack');
        appendSubpanels(column, titles);
        if (!column.childElementCount) continue;
        if (titles === modemPanelColumns[0]) {
          const information = createSettingsSubpanel(element, 'Modem Information');
          information.classList.add('modem-information');
          information.append(element('p',
            'The built-in SwiftLink virtual modem provides\nTCP/IP connectivity for compatible C64 software.'));
          column.append(information);
        }
        fields.append(column);
      }
    }
    const saveScope = result.fields['Fast Reset']?.values
      ? 'Changes apply to the current session. Changing Fast Reset reboots the C64.'
      : result.mixedPersistence ? 'LED Strip changes save to C64U flash. Power LED outputs apply for this session.' : result.persistent ? 'Save writes this category to C64U flash.' :
      controls.size ? 'Changes apply to the current session.' : 'Read-only. Live editing pending qualification.';
    const hasFields = Boolean(fields.childElementCount);
    if (compact) rebootNote.hidden = !result.fields['Fast Reset']?.values;
    powerLedNote.hidden = !powerLedFields;
    message(saveScopeNote, modem && hasFields ? 'Changes apply to the current session and restart the modem listener.'
      : (driveOptions || iecDiagnostics) && hasFields ? saveScope
      : group === 'streams' && hasFields ? 'Start streams from the C64U menu.'
      : mixer && hasFields ? mixerSaveScope(result.flashCategories)
      : lighting && hasFields ? lightingSaveScope(result.flashCategories) : '');
    message(persistence, hasFields && !compact ? saveScope : '');
    if (!hasFields && !driveNotices) message(status, 'No supported settings were reported.');
  }

  async function discard() {
    return !Object.keys(changes().values).length || await dialog.show({
      title: 'Discard configuration changes?',
      accept: 'Discard Changes', focusCancel: true
    });
  }

  function closePanel() {
    clearTimeout(configurationConfirmationTimer);
    dismissConfigurationConfirmation?.();
    dismissConfigurationConfirmation = undefined;
    if (overlay.open) overlay.close();
    restoreHeader?.();
    restoreHeader = undefined;
    selected?.setAttribute('aria-pressed', 'false');
    selected = undefined;
    driveNotices = undefined;
    message(status);
    content.append(form);
    form.hidden = true;
    for (const panel of Object.values(panels)) panel.element.hidden = true;
    controls.clear();
    fields.replaceChildren();
  }

  const navigation = new MutationObserver(() => {
    if (selected?.closest('.ui-page')?.hidden) closePanel();
  });
  for (const view of [page, drivePage]) navigation.observe(view, {attributeFilter: ['hidden']});

  function showOverlay(panel) {
    overlay.setAttribute('aria-labelledby', panel.getAttribute('aria-labelledby'));
    if (overlay.open) return;
    const header = panel.querySelector(':scope > .ui-dialog-panel-header');
    if (panel !== form && panel.contains(form)) header.append(formActions);
    content.before(header);
    restoreHeader = () => {
      panel.prepend(header);
      formHeader.append(formActions);
    };
    close.setAttribute('autofocus', '');
    overlay.showModal();
    close.removeAttribute('autofocus');
    content.scrollTop = 0;
  }

  async function read(button, notices) {
    if (busy || !await discard()) return;
    if (busy || dialog.active || button.closest('.ui-page')?.hidden) return;

    const opening = selected !== button;
    const deferOverlay = opening && Boolean(notices);
    if (opening) driveNotices = notices;
    selected = button;
    button.setAttribute('aria-pressed', 'true');
    const key = button.dataset.configGroup;
    const special = panels[key];
    const group = special ? special.group : key;
    const section = special?.element.querySelector('[data-config-section]');
    for (const panel of Object.values(panels)) panel.element.hidden = panel !== special;
    form.hidden = !group;
    const power = group === 'hardware';
    const mixer = group === 'mixers';
    const lighting = group === 'lighting';
    const network = group === 'network';
    const modem = group === 'modem';
    const iecDiagnostics = group === 'iec-diagnostics';
    const narrow = power || iecDiagnostics || ['system-bus', 'video-output', 'native-menu', 'streams'].includes(group);
    const sid = group === 'sid';
    const subpanels = sid || lighting || network || modem || group === 'input';
    const driveOptions = isDriveOptions(group);
    const compact = narrow || mixer || subpanels || group === 'cpu' || driveOptions;
    sessionNote.hidden = power || mixer || lighting || modem || driveOptions || iecDiagnostics;
    footer.querySelector('[data-config-network-note]').hidden = !network;
    powerNotes.forEach(note => { note.hidden = !power; });
    form.classList.toggle('ui-turbo-panel', group === 'cpu');
    form.classList.toggle('ui-narrow-configuration', narrow);
    for (const name of ['ui-compact-configuration', 'ui-multi-section-panel', 'ui-compact-panel']) form.classList.toggle(name, compact);
    formBody.classList.toggle('ui-multi-section-body', compact);
    fields.classList.toggle('ui-combined-fields', compact);
    fields.classList.toggle('ui-overlay-control-columns', compact);
    fields.classList.toggle('ui-single-column', narrow || group === 'input');
    fields.classList.toggle('mixer-settings-fields', mixer);
    fields.classList.toggle('lighting-settings-fields', lighting);
    fields.classList.toggle('sid-settings-fields', sid);
    fields.classList.toggle('network-settings-fields', network);
    fields.classList.toggle('modem-settings-fields', modem);
    fields.classList.toggle('drive-options-fields', driveOptions);
    fields.classList.toggle('ui-settings-subpanels', subpanels);
    footer.hidden = !compact;
    const refreshButton = special?.refreshButton;
    form.classList.toggle('drive-card', !section);
    form.classList.toggle('ui-panel-content', Boolean(section));
    formHeader.classList.toggle('settings-panel-heading', Boolean(section));
    formHeader.classList.toggle('ui-dialog-panel-header', !section);
    formHeader.classList.toggle('ui-dialog-panel-header--wrap-title', group === 'input');
    if (section) section.append(form);
    else content.append(form);
    if (group) {
      title.textContent = special?.heading ?? button.getAttribute('aria-label') ?? button.textContent;
      if (!compact || opening) render({fields: {}});
      message(error);
      message(status, compact || driveNotices ? '' : 'Reading configuration…');
      busy = true;
    }
    if (!deferOverlay) showOverlay(special?.element ?? form);
    if (refreshButton) {
      busy = refreshButton.disabled = true;
      updateButtons();
      try {
        await special.open(!opening);
      } finally {
        busy = refreshButton.disabled = false;
        updateButtons();
      }
      return;
    }
    if (opening && !group) void special?.open?.();
    if (!group) return;
    if (driveNotices) fields.inert = true;
    else updateButtons();
    try {
      const result = await backend.request('configurations-read', {group});
      if (selected !== button) return;
      refreshRequired = false;
      message(status);
      render(result);
      if (deferOverlay) {
        if (!button.isConnected || button.closest('.ui-page')?.hidden || dialog.active) {
          closePanel();
          return;
        }
        showOverlay(form);
      }
      if (driveNotices && !fields.childElementCount) {
        message(status, 'No supported settings were reported.');
      }
    } catch (failure) {
      if (selected !== button) return;
      message(status);
      if (driveNotices) {
        const reportError = driveNotices.error;
        if (deferOverlay) closePanel();
        await reportError(failure.message);
      } else message(error, failure.message);
    } finally {
      fields.inert = false;
      busy = false;
      updateButtons();
    }
  }

  for (const button of categories) {
    if (!button.hasAttribute('aria-controls')) button.setAttribute('aria-controls', form.id);
    button.addEventListener('click', () => {
      if (!overlay.open && !dialog.active) void read(button);
    });
  }
  function refreshSelected() {
    if (selected && !dialog.active) void read(selected);
  }
  actions.refresh.addEventListener('click', refreshSelected);
  for (const panel of Object.values(panels)) panel.refreshButton?.addEventListener('click', refreshSelected);
  async function dismiss() {
    if (busy || dialog.active || !await discard()) return;
    const button = selected;
    closePanel();
    if (button?.isConnected && !button.closest('.ui-page')?.hidden) button.focus();
  }
  close.addEventListener('click', dismiss);
  overlay.addEventListener('cancel', event => {
    event.preventDefault();
    void dismiss();
  });
  form.addEventListener('input', updateButtons);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!selected || busy || actions.save.disabled || dialog.active) return;
    const button = selected;
    const key = button.dataset.configGroup;
    const group = panels[key]?.group ?? key;
    const edits = changes();
    if (group === 'modem') {
      const confirmed = await dialog.show({
        title: 'Apply modem settings?',
        note: 'Close the C64 terminal and end all calls. Wait at least 130 seconds after the last call before continuing.',
        accept: 'Continue',
        focusCancel: true
      });
      if (!confirmed || selected !== button) return;
      edits.confirmed = true;
    }
    if ('Fast Reset' in edits.values) {
      const confirmed = await dialog.show({
        title: 'Apply Fast Reset?',
        note: 'The C64 will reboot. Any unsaved work will be lost.',
        accept: 'Reboot C64',
        focusCancel: true
      });
      if (!confirmed || selected !== button) return;
      edits.confirmed = true;
    }
    busy = true;
    message(error);
    const compact = form.classList.contains('ui-compact-configuration');
    message(status, compact ? '' : 'Saving configuration…');
    updateButtons();
    let activity = driveNotices?.show(overlay, 'Saving configuration');
    try {
      const result = await backend.request('configurations-save', {group, ...edits});
      if (selected !== button) return;
      render(result);
      if ('Joystick Swapper' in edits.values) void refreshJoystick();
      if (group === 'cpu') void refreshTurbo();
      if (activity) {
        activity.update('Configuration saved');
        clearTimeout(configurationConfirmationTimer);
        dismissConfigurationConfirmation?.();
        dismissConfigurationConfirmation = activity.close;
        activity = undefined;
        configurationConfirmationTimer = setTimeout(dismissConfigurationConfirmation, UI_CONFIRMATION_MS);
      } else if (compact) {
        clearTimeout(configurationConfirmationTimer);
        dismissConfigurationConfirmation?.();
        dismissConfigurationConfirmation = showActivity(group === 'hardware' ? 'Power settings applied'
          : ['mixers', 'lighting'].includes(group) && result.savedToFlash ? 'Saved to C64U.' : group === 'sid' ? 'SID settings applied' : `${title.textContent} settings applied`, formBody);
        formBody.querySelector('.operation-activity').classList.add('ui-confirmation-popup');
        configurationConfirmationTimer = setTimeout(() => {
          dismissConfigurationConfirmation();
          dismissConfigurationConfirmation = undefined;
        }, UI_CONFIRMATION_MS);
      } else {
        message(status, (result.savedToFlash ?? result.persistent) ? 'Saved to C64U.' : 'Applied for this session.');
      }
    } catch (failure) {
      if (selected !== button) return;
      refreshRequired = true;
      message(status);
      if (driveNotices) {
        activity?.close();
        await driveNotices.error(failure.message);
      } else message(error, failure.message);
    } finally {
      activity?.close();
      busy = false;
      updateButtons();
    }
  });
  return function openDriveOptions(button, group, notices) {
    if (busy || overlay.open || dialog.active) return;
    button.dataset.configGroup = group;
    button.setAttribute('aria-controls', form.id);
    void read(button, notices);
  };

}
