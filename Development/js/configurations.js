// SPDX-License-Identifier: GPL-2.0-or-later
import {formatSettingValue} from './model.js';
import {presentProblem} from './user-messages.js';
import {previewSid} from './sid-recommendations.js';
import {addLevelIndicator, mixerRows} from './mixer-controls.js';
import {paintColorChoice} from './screen-colors.js';
import {UI_CONFIRMATION_MS} from './ui-timing.js';

export function restoreSid(backend, info) {
  return backend.request('configurations-save', {group:'sid-sockets', restoreSid:info.slot,
    model:info.model, expected:info.current, confirmed:true});
}

export function sidSummary(info) {
  const format = pair => Object.values(pair).map(v => v ?? 'unknown').join(' · 1K resistor ');
  return 'Socket '+info.slot+' · '+info.model+'\nCurrent '+format(info.current)+
    '\nRecommended '+format(info.wanted);
}

const labels = {
  'LedStrip Mode': 'Mode',
  'LedStrip Auto SID Mode': 'Auto SID Mode',
  'LedStrip Pattern': 'Pattern',
  'LedStrip SID Select': 'SID Source',
  'Strip Intensity': 'Intensity',
  'Disk swap delay': 'Disk swap delay (×100 ms)',
  'Loop Delay': 'Loop Delay (×10 ms)',
  'Adjust Color Clock': 'Adjust Color Clock (ppm)',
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

// Editor identity and availability are independent of either launcher's DOM.
export const editorGroups = [
  {key:'manager', title:'64U Manager Settings', target:'manager-settings-panel'},
  {key:'mixers', title:'Audio & Speaker Mixer', target:'advanced-configuration-panel'},
  {key:'cartridge', title:'Cartridge & Expansion', target:'cartridge-expansion-panel'},
  {key:'streams', title:'Data Streams', target:'advanced-configuration-panel'},
  {key:'input', title:'Joystick & Controllers', target:'advanced-configuration-panel'},
  {key:'lighting', title:'LED Lighting', target:'advanced-configuration-panel'},
  {key:'system-bus', title:'Machine Tweaks', target:'advanced-configuration-panel'},
  {key:'modem', title:'Modem Settings', target:'advanced-configuration-panel'},
  {key:'network', title:'Network Settings', target:'advanced-configuration-panel'},
  {key:'hardware', title:'Power Settings', target:'advanced-configuration-panel'},
  {key:'reu', title:'RAM Expansion Unit', target:'reu-page'},
  {key:'rom', title:'ROM Selection', target:'rom-selection-panel'},
  {key:'sid', title:'SID Settings', target:'advanced-configuration-panel'},
  {key:'cpu', title:'Turbo Boost', target:'advanced-configuration-panel'},
  {key:'native-menu', title:'User Interface', target:'advanced-configuration-panel'},
  {key:'video-output', title:'Video Settings', target:'advanced-configuration-panel'},
];

export function editorRegistry(groups, blocked, launch) {
  const registry = new Map(groups.map(group => [group.key, group]));
  function available(key) {
    return registry.has(key);
  }
  function open(key, field, invoker) {
    if (!available(key) || blocked()) return false;
    launch({...registry.get(key), invoker}, field);
    return true;
  }
  return {available, open};
}

export function createConfigurations({groups, drivePage, overlay, backend, dialog, element, framedSelect, showActivity, panels, refreshJoystick, refreshTurbo}) {
  const registry = editorRegistry(groups, () => busy || overlay.open || dialog.active,
    (session, field) => void read(session, undefined, field));
  const openNative = overlay.querySelector('#config-open-native');
  const inExplorer = () => document.getElementById('settings-index').open;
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
  let selected, sessionOnly = false;
  let driveNotices;
  let restoreHeader;
  let busy = false;
  let refreshRequired = false;
  let configurationConfirmationTimer;
  let dismissConfigurationConfirmation;
  const controls = new Map();
  const socketUpdates = [];
  let baseline, flashCategories, sidSnapshot, testActive = true, activityTimer;
  function setSidValue(key, value) {
    const setting = controls.get(key);
    if (!setting?.writable) return;
    if (setting.setValue) setting.setValue(value);
    else setting.control.value = value;
  }
  async function checkTests() {
    const session = selected;
    let running = true;
    try {
      running = (await backend.request('hardware-test-active',{})) !== false;
    } catch { /* Fail closed if test activity cannot be verified. */ }
    if (selected !== session || !session) return true;
    if (running !== testActive) {
      testActive = running;
      updateButtons();
      overlay.ownerDocument.querySelector('.sid-plan-options')?.dispatchEvent(new Event('change'));
    }
    return running;
  }
  actions.recommend.onclick = async () => {
    if (actions.recommend.disabled || dialog.active || busy) return;
    const session = selected;
    busy = true;
    updateButtons();
    message(error);
    try {
      if (await checkTests()) return;
      const result = await backend.request('configurations-read',{group:'sid',previewSid:true});
      if (session !== selected || testActive) return;
      const current = result.recommendations.current;
      if (!sidSnapshot || Object.keys(current).some(key=>current[key] !== sidSnapshot[key])) {
        refreshRequired = true;
        throw Error('SID settings changed. Refresh before previewing.');
      }
      const draft = {...current,...changes().values};
      const proposed = await previewSid(dialog,result,draft,()=>testActive);
      if (!proposed || session !== selected || await checkTests()) return;
      for (const [key,value] of Object.entries(proposed)) setSidValue(key,value);
      message(status, Object.keys(changes().values).length ?
        'Recommendations staged. Review the changes before applying them.' : 'Settings already match.');
    } catch (failure) {
      message(error,failure.message);
    } finally {
      busy = false;
      updateButtons();
    }
  };

  function message(node, value = '') {
    if (node === error && value) presentProblem(node, value, 'settings');
    else node.textContent = value;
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

  const restoreNetwork = form.querySelector('[data-network-restore]');
  restoreNetwork.onclick = async () => {
    if (busy || restoreNetwork.hidden || selected?.key !== 'network') return;
    if (!await dialog.show({title:'Restore Network Settings?', note:'Manager will verify the connected C64U and restore only settings from the interrupted change.', accept:'Restore', focusCancel:true})) return;
    busy = true;
    updateButtons();
    try {
      render(await backend.request('network-restore', {confirmed:true}));
      refreshRequired = false;
      message(error);
      message(status, 'Previous network settings verified.');
    } catch (failure) {
      message(error, failure.message);
    } finally {
      busy = false;
      updateButtons();
    }
  };

  function updateButtons() {
    restoreNetwork.disabled = busy;
    actions.refresh.disabled = close.disabled = busy;
    for (const {control, writable} of controls.values()) control.disabled = !restoreNetwork.hidden || busy || !writable;
    const modem = selected?.key === 'modem';
    const sid = selected?.key === 'sid';
    actions.advice.hidden = sid;
    actions.advice.dataset.group = selected?.key || '';
    actions.recommend.hidden = !sid;
    actions.recommend.disabled = !sid || busy || testActive || refreshRequired || !sidSnapshot;
    const pending=changes().values;
    let blockedSocket=false;
    for (const update of socketUpdates) {
      if (update(pending)) blockedSocket=true;
    }
    const iec = driveNotices?.iec;
    if (iec) iec.menu.disabled = busy;
    const dirty = Object.keys(pending).length > 0;
    openNative.dataset.group = selected?.key || '';
    openNative.hidden = !openNative.available?.(openNative.dataset.group);
    openNative.disabled = busy || dirty || testActive;
    actions.advice.disabled = busy || dirty || refreshRequired;
    actions.advice.title = dirty ? 'Apply or discard pending edits to review live settings.' : 'Recommended Settings';
    actions.flash.hidden = !sessionOnly;
    actions.flash.disabled = !restoreNetwork.hidden || busy || dirty || refreshRequired || (sid && testActive);
    actions.save.textContent = sessionOnly ? 'Apply' : modem ? (dirty ? 'Save' : 'Reapply') : selected?.key === 'hardware' ? 'Apply' : 'Save';
    actions.save.disabled = !restoreNetwork.hidden || busy || blockedSocket || (sid && testActive) || refreshRequired || (!dirty && (!modem || !controls.has('Listening Port'))) ||
      !form.checkValidity();
  }

  function readOnlyPill(label, value) {
    const pill = element('div', undefined, 'ui-labeled-field');
    pill.append(element('span', label), element('output', value === '' ? 'Off' : value));
    return pill;
  }

  function render(result) {
    controls.clear();
    socketUpdates.length = 0;
    fields.replaceChildren();
    const group = selected?.key;
    baseline = Object.fromEntries(Object.entries(result.fields).map(([k,v]) => [k,v.current]));
    flashCategories = result.flashCategories || [];
    const mixer = group === 'mixers';
    const sid = group === 'sid';
    sidSnapshot = sid && result.sidDefaults ?
      Object.fromEntries(Object.entries(result.fields).map(([key,field])=>[key,field.current])) : null;
    const inputDevices = group === 'input';
    const lighting = group === 'lighting';
    restoreNetwork.hidden = group !== 'network' || !result.networkRecoveryPending;
    const network = group === 'network';
    const modem = group === 'modem';
    const driveOptions = isDriveOptions(group);
    const iecDiagnostics = group === 'iec-diagnostics';
    const subpanels = new Map();
    const sources = new Map();
    let masterVolume, speakerEnable, powerLedFields;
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
          const pill = readOnlyPill(displayLabel, current);
          pill.dataset.nativeField = name;
          target.append(pill);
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
      label.dataset.nativeField = fieldKey;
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
        controls.set(fieldKey, {control, current, writable, setValue});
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
          const text = formatSettingValue(name, value);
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
    if (sid) {
      appendSubpanels(fields, sidPanelOrder);
      for (const slot of [1,2]) {
        const section = subpanels.get('sid-socket-'+slot);
        if (!section) continue;
        const info = result.sidDefaults?.[slot];
        const row = element('div', undefined, 'sid-defaults ui-button-group');
        const hint = element('span');
        const restore = element('button', 'Restore SID Defaults');
        restore.type = 'button';
        row.append(hint, restore);
        section.append(row);
        socketUpdates.push(pending => {
          const socket = 'SID Socket '+slot;
          const blocked = !info && Object.entries(pending).some(([key,value]) =>
            key.startsWith(socket) && !(key===socket && value==='Disabled'));
          const changed = info && Object.entries(info.wanted).some(([key,value]) =>
            (controls.get(key)?.control.value ?? info.current[key]) !== value);
          hint.textContent = blocked ? 'Cannot identify a compatible SID. Refresh to check again or undo this change.' :
            !info ? 'No recommendation' : (changed ? 'Custom · ' : 'Default · ')+
            Object.values(info.wanted).join(' / ');
          hint.classList.toggle('custom', Boolean(changed));
          restore.disabled = busy || testActive || refreshRequired || !info?.writable || !changed;
          return blocked;
        });
        restore.onclick = async () => {
          if (restore.disabled || dialog.active) return;
          const ok = await dialog.show({title:'Restore SID Defaults', focusCancel:true,
            note:sidSummary(info)+'\nReplace these two form values? Save applies the changes.',
            accept:'Restore SID Defaults'});
          if (!ok || !row.isConnected || restore.disabled) return;
          for (const [key,value] of Object.entries(info.wanted)) setSidValue(key,value);
          message(status, 'Socket '+slot+' defaults staged. Save to apply.');
          updateButtons();
        };
      }
    }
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
    const saveScope = sessionOnly ? 'Apply changes the current session. Save to Flash stores all pending settings.' : result.fields['Fast Reset']?.values
      ? 'Changes apply to the current session. Changing Fast Reset reboots the C64.'
      : result.mixedPersistence ? 'LED Strip changes save to C64U flash. Power LED outputs apply for this session.' : result.persistent ? 'Save writes this category to C64U flash.' :
      controls.size ? 'Changes apply to the current session.' : 'Read-only. Live editing pending qualification.';
    const iec = driveNotices?.iec;
    if (iec) {

      const heading = element('strong',iecDiagnostics ? 'IEC Diagnostics' : 'Drive Settings');
      heading.className = 'drive-section-label';
      const hint = element('p', (iec.drive.savedNumber ? 'Previously saved on Drive ' + iec.drive.savedNumber + '. ' : '') + 'To move this drive, open Options in an empty slot and select this device.' +
        (iec.drive.image ? ' Eject the disk first.' : ''), 'settings-help');
      hint.classList.add('drive-section-label');
      hint.hidden = !hint.textContent;
      if (!fields.childElementCount) fields.append(element('p','No additional settings reported.'));
      fields.prepend(iec.row,hint,heading);
    }
    const hasFields = Boolean(fields.childElementCount);
    if (compact) rebootNote.hidden = !result.fields['Fast Reset']?.values;
    powerLedNote.hidden = !powerLedFields;
    message(saveScopeNote, sessionOnly && hasFields && (mixer || lighting) ? saveScope
      : modem && hasFields ? 'Changes apply to the current session and restart the modem listener.'
      : (driveOptions || iecDiagnostics) && hasFields ? saveScope
      : group === 'streams' && hasFields ? 'Start streams from the C64U menu.'
      : mixer && hasFields ? mixerSaveScope(result.flashCategories)
      : lighting && hasFields ? lightingSaveScope(result.flashCategories) : '');
    message(persistence, hasFields && !compact ? saveScope : '');
    if (!hasFields && !driveNotices) message(status, 'No supported settings were reported.');
  }

  async function discard() {
    return (!Object.keys(changes().values).length) || await dialog.show({
      title: 'Discard configuration changes?',
      accept: 'Discard Changes', focusCancel: true
    });
  }

  function closePanel() {
    clearInterval(activityTimer);
    clearTimeout(configurationConfirmationTimer);
    dismissConfigurationConfirmation?.();
    dismissConfigurationConfirmation = undefined;
    if (overlay.open) overlay.close();
    restoreHeader?.();
    restoreHeader = undefined;
    overlay.remove();
    selected?.invoker?.setAttribute('aria-pressed', 'false');
    selected = undefined;
    sessionOnly = false;
    driveNotices = undefined;
    close.textContent = 'Close';
    message(status);
    content.append(form);
    form.hidden = true;
    for (const panel of Object.values(panels)) panel.element.hidden = true;
    controls.clear();
    socketUpdates.length = 0;
    fields.replaceChildren();
  }

  const navigation = new MutationObserver(() => {
    if (!inExplorer() && selected?.invoker?.closest('.ui-page')?.hidden) closePanel();
  });
  navigation.observe(drivePage, {attributeFilter: ['hidden']});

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
    document.querySelector('main').append(overlay);
    overlay.showModal();
    close.removeAttribute('autofocus');
    content.scrollTop = 0;
  }

  async function read(session, notices, indexField) {
    if (busy || !await discard()) return;
    const hidden=()=>session.invoker?.closest('.ui-page')?.hidden && !inExplorer();
    if (busy || dialog.active || hidden()) return;

    const opening = selected !== session;
    const deferOverlay = opening && Boolean(notices);
    if (opening) {
      driveNotices = notices;
      sessionOnly = inExplorer();
    }
    selected = session;
    session.invoker?.setAttribute('aria-pressed', 'true');
    const key = session.key;
    if (opening && (key === 'sid' || openNative.available?.(key))) {
      testActive = true;
      void checkTests();
      activityTimer = setInterval(checkTests, 1500);
    }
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
    restoreNetwork.hidden = true;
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
      close.textContent = sessionOnly || driveNotices?.iec ? 'Cancel' : 'Close';
      title.textContent = driveNotices?.iec ? 'Drive ' + driveNotices.iec.drive.number + ' — Options' : special?.heading ?? session.title;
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
        await special.open(!opening || Boolean(indexField && key==='rom'));
        if (indexField && selected===session && overlay.open) {
          if (special.focusField) return special.focusField(indexField);
          const target={
            'RAM Expansion Unit':'.reu-status-field button','REU Size':'.reu-memory select',
            'Command Interface':'#command-interface-panel button',
            'Map Ultimate Audio $DF20-DFFF':'#ultimate-audio-panel button'
          }[indexField];
          if (target) special.element.querySelector(target)?.focus();
        }
      } finally {
        busy = refreshButton.disabled = false;
        updateButtons();
      }
      return;
    }
    if (opening && !group) void special?.open?.(indexField);
    if (!group) return;
    if (driveNotices) fields.inert = true;
    else updateButtons();
    try {
      const result = await backend.request('configurations-read', {group});
      if (selected !== session) return;
      refreshRequired = false;
      message(status);
      render(result);
      if (deferOverlay) {
        if ((session.invoker && !session.invoker.isConnected) || notices.current?.() === false || hidden() || dialog.active) {
          closePanel();
          return;
        }
        showOverlay(form);
      }
      if (driveNotices && !fields.childElementCount) {
        message(status, 'No supported settings were reported.');
      }
    } catch (failure) {
      if (selected !== session) return;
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
      if (indexField && selected===session && overlay.open) {
        const target=['Drive Bus ID','Soft Drive Bus ID'].includes(indexField) ? driveNotices?.iec?.menu :
          controls.get(indexField)?.control;
        if (target && !target.disabled) {
          target.scrollIntoView({block:'center'});
          target.focus({preventScroll:true});
        }
      }
    }
  }

  function refreshSelected() {
    if (selected && !dialog.active) void read(selected);
  }
  actions.refresh.addEventListener('click', refreshSelected);
  actions.advice.addEventListener('advice-applied',refreshSelected);
  for (const panel of Object.values(panels)) panel.refreshButton?.addEventListener('click', refreshSelected);
  async function dismiss() {
    if (busy || dialog.active || (!sessionOnly && !driveNotices?.iec && !await discard())) return;
    const button = selected?.invoker;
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
    const session = selected;
    const key = session.key;
    const group = panels[key]?.group ?? key;
    const edits = changes();
    if (group === 'sid') {
      edits.sidSnapshot = sidSnapshot;
      const electrical = Object.keys(edits.values).filter(k => /^SID Socket [12](?:$| Capacitors| 1K)/.test(k));
      if (electrical.length) {
        if (electrical.length !== Object.keys(edits.values).length) {
          message(error,'Apply socket changes separately. Revert either the socket or routing edits first.');
          return;
        }
        const note = electrical.map(k => k+' · '+edits.expected[k]+' → '+edits.values[k]).join(' | ');
        if (!await dialog.show({title:'Change physical SID settings?', note:note+
          '. Check the installed chip. Socket enable can affect power.', accept:'Apply socket changes',
          focusCancel:true}) || selected !== session) return;
        edits.confirmElectrical = true;
      }
    }
    const flashNames = {audio:'Audio Mixer', speaker:'Speaker Mixer', led:'LED Strip Settings',
      keyboard:'Keyboard Lighting'};
    const saving = flashCategories.filter(category => Object.keys(edits.values).some(key =>
      flashNames[key.split(':')[0]] === category && !key.includes(':LED Select ')));
    if (sessionOnly) edits.sessionOnly = true;
    else if (saving.length) {
      if (!await dialog.show({title:'Save all settings in these groups?',
        note:saving.join(', ')+'. This saves every current value in these groups, including earlier changes. Manager cannot undo this automatically.',
        accept:'Save permanently',focusCancel:true}) || selected !== session) return;
      edits.confirmFlash = true;
      edits.baseline = baseline;
    }
    if (group === 'modem') {
      const confirmed = await dialog.show({
        title: 'Apply modem settings?',
        note: 'Close the C64 terminal and end all calls. Wait at least 130 seconds after the last call before continuing.',
        accept: 'Continue',
        focusCancel: true
      });
      if (!confirmed || selected !== session) return;
      edits.confirmed = true;
    }
    if ('Fast Reset' in edits.values && Object.keys(edits.values).length > 1) {
      message(error,'Apply Fast Reset separately. Revert other edits first or apply them without Fast Reset.');
      return;
    }
    if ('Fast Reset' in edits.values) {
      const confirmed = await dialog.show({
        title: 'Apply Fast Reset?',
        note: 'The C64 will reboot. Any unsaved work will be lost.',
        accept: 'Reboot C64',
        focusCancel: true
      });
      if (!confirmed || selected !== session) return;
      edits.confirmed = true;
    }
    busy = true;
    message(error);
    const compact = form.classList.contains('ui-compact-configuration');
    message(status, compact ? '' : sessionOnly ? 'Applying settings…' : 'Saving configuration…');
    updateButtons();
    let activity = driveNotices?.show(overlay, sessionOnly ? 'Applying settings' : 'Saving configuration');
    try {
      const result = await backend.request('configurations-save', {group, ...edits});
      if (selected !== session) return;
      render(result);
      if ('Joystick Swapper' in edits.values) void refreshJoystick();
      if (group === 'cpu') void refreshTurbo();
      if (activity) {
        activity.update(result.videoReverted ? 'Previous video settings restored' : sessionOnly ? 'Settings applied' : 'Configuration saved');
        clearTimeout(configurationConfirmationTimer);
        dismissConfigurationConfirmation?.();
        dismissConfigurationConfirmation = activity.close;
        activity = undefined;
        configurationConfirmationTimer = setTimeout(dismissConfigurationConfirmation, UI_CONFIRMATION_MS);
      } else if (compact) {
        clearTimeout(configurationConfirmationTimer);
        dismissConfigurationConfirmation?.();
        dismissConfigurationConfirmation = showActivity(result.videoReverted ? 'Previous video settings restored' : group === 'hardware' ? 'Power settings applied'
          : ['mixers', 'lighting'].includes(group) && result.savedToFlash ? 'Saved to C64U.' : group === 'sid' ? 'SID settings applied' : `${title.textContent} settings applied`, formBody);
        formBody.querySelector('.operation-activity').classList.add('ui-confirmation-popup');
        configurationConfirmationTimer = setTimeout(() => {
          dismissConfigurationConfirmation();
          dismissConfigurationConfirmation = undefined;
        }, UI_CONFIRMATION_MS);
      } else {
        message(status, result.videoReverted ? 'Previous video settings restored.' : (result.savedToFlash ?? result.persistent) ? 'Saved to C64U.' : 'Applied for this session.');
      }
    } catch (failure) {
      if (selected !== session) return;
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
  function openDriveOptions(button, group, notices, field) {
    if (busy || overlay.open || dialog.active) return;
    button?.setAttribute('aria-controls', form.id);
    return read({key:group, title:button?.getAttribute('aria-label') ?? button?.textContent,
      invoker:button}, notices, field);
  }

  return {openDriveOptions, ...registry, fromExplorerRow: () => sessionOnly && !selected?.invoker};
}
