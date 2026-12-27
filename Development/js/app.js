// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem, technicalDetails, explainProblem} from './user-messages.js';
import {SimulatedFilesystem} from './simulator.js';
import {bindExplorer} from './settings-explorer.js';
import {mediaTools} from './media-tools.js';
import {locationsDialog,isRemote} from './remote-files.js';
import {LiveFilesystem} from './live.js';
import * as runtime from './runtime.js';
import {FileManager, mediaDestinationVolume, openStorageRoot, typeOf, formatOf, formatSize, formatModified, formatStoragePath, formatStoragePathMessage, diskDriveTypes} from './model.js';
import {createFilenameSearch} from './filename-search.js';
import {createHardwareTests} from './hardware-tests.js';
import {createBasicWorkshop} from './basic-workshop.js';
import {bindRecommendations} from './recommendations.js';
import {bindBackups} from './configuration-backups.js';
import {bindGuidedSetup} from './guided-setup.js';
import {createConfigurations, editorGroups} from './configurations.js';
import {onDriveAccessRestored,driveRecovery,driveGuidance} from './user-messages.js';
import {mountAvailability,unavailable} from './drive-availability.js';
import {preferredDrive} from './disk-mount.js';
import {createDrivePanel} from './drive-panel.js';
import {createBinarySettingPanel} from './binary-setting-panel.js';
import {createReuPanel} from './reu-panel.js';
import {initializeScreenColors} from './screen-colors.js';
import {bindHelpManual} from './help.js';
import {createJoystickPanel} from './joystick-panel.js';
import {createVideoModePanel} from './video-mode-panel.js';
import {createQuickTurboPanel} from './quick-turbo-panel.js';
import {createPrinterPanel} from './printer-panel.js';
import {createSystemInfoPanel} from './system-info-panel.js';
import {renderBreadcrumb} from './breadcrumb.js';
import {fileListTable} from './file-list.js';
import {transferPanes} from './transfer-panes.js';
import {OperationDialog, activityAnchor, menuDivider, positionMenu, positionDropdown} from './dialog.js';
import {editConfiguration, factoryRomAliases} from './config-editor.js';
import {bindProfilePanel} from './profile-panel.js';
import {createQuickControls} from './quick-controls.js';
import {bindCombinedFieldAlignment} from './combined-fields.js';
import {zip} from './archive.js';
import {openZip} from './archive-reader.js';
import {showArchiveViewer, showDiskViewer, showFileViewer, showProperties, viewType} from './viewer.js';

// Preferences are applied before either settings surface is created.
const bindPreferences = initializeScreenColors();
const shared = new Map();

function createComponent(template, id) {
  const fragment = document.importNode(document.getElementById(template).content, true);
  const root = fragment.firstElementChild;
  root.id = id;
  for (const node of fragment.querySelectorAll('[id]')) shared.set(node.id, node);
  return root;
}
const editorDialog = createComponent('configuration-editor-template', 'settings-overlay');
const $ = id => shared.get(id) ?? document.getElementById(id);
const launchers = selector => [document, editorDialog].flatMap(root => [...root.querySelectorAll(selector)]);
const query = selector => [...document.querySelectorAll(selector)];
const aboutVersion = document.querySelector('.about-version');
function showVersion(version) {
  aboutVersion.textContent = `Version ${version}`;
  aboutVersion.hidden = false;
}
if (runtime.version) showVersion(runtime.version);
else if (!runtime.liveMode) {
  // The standalone preview is served from Development/ under the project root.
  fetch(new URL('../../VERSION', import.meta.url))
    .then(response => response.ok ? response.text() : '')
    .then(value => { if (/^\d+\.\d+\.\d+$/.test(value.trim())) showVersion(value.trim()); })
    .catch(() => {});
}
bindPreferences($('screen-colors'));
bindCombinedFieldAlignment(document.body);
const liveMode = runtime.liveMode;
const virtualDrive = 'virtual-hard-drive';
const backend = liveMode ? new LiveFilesystem(hardwareStatus, requestStorageDefault, reviewConfig) : new SimulatedFilesystem();

const manager = new FileManager(backend);
const filenameSearch = createFilenameSearch(backend, updateFilenameSearch);
const visibleManager = () => filenameSearch.scan ? filenameSearch.results : manager;
const rowKey = row => row.dataset.searchKey ?? row.dataset.name;
const dialog = new OperationDialog($('operation'));

let updateMappedStoragePicker = () => {};
let mediaSelection;
const localVolume = ':computer:';
function pickerVolume() {
  if (mediaSelection?.awaiting) return '';
  return mediaSelection?.computer ? localVolume : manager.location?.volume ?? '';
}
function pickerEntries(entries) {
  if (!mediaSelection) return entries;
  return entries.filter(entry => entry.directory || (!mediaSelection.save &&
    mediaSelection.extension.split(',').some(ext=>entry.name.toLowerCase().endsWith('.'+ext))));
}
const viewer = $('viewer');
const actionMenu = $('actions');
const actionsToggle = $('actions-toggle');
const volumeSelect = $('volumes');
const favoritesToggle = $('favorites');
const favoritesMenu = $('favorites-menu');
const recentToggle = $('recent-files');
const recentMenu = $('recent-files-menu');
const favoritesKey = '64u-manager.favorite-folders';
const recentFilesKey = '64u-manager.recent-files';
const recentLimit = 10;
let recentFiles = readLocations(recentFilesKey).slice(0, recentLimit);
let favorites = readLocations(favoritesKey);
const listing = document.querySelector('.table-frame');
let menuInvoker = null;
let fileClipboard = null;
const fileActions = [
  {id: 'view', label: 'View', viewable: true},
  {id: 'copy', label: 'Copy', needsDestination: true},
  {id: 'duplicate', label: 'Duplicate', filesOnly: true, live: true, writesHere: true},
  {id: 'move', label: 'Move', writesHere: true},
  {id: 'rename', label: 'Rename', single: true, writesHere: true},
  {id: 'properties', label: 'Properties', single: true, live: true, nonTextOnly: true},
  {id: 'download', label: 'Download to PC'},
  {id: 'delete', label: 'Delete', writesHere: true}
];
const diskDirectoryFormats = new Set(['d64', 'd71', 'd81']);
const gcrFormats = new Set(['g64', 'g71']);
const diskBrowserFormats = new Set([...diskDirectoryFormats, 'dnp', ...gcrFormats]);
const diskMountFormats = new Set(Object.keys(diskDriveTypes));
const createDiskAction = {id: 'disk-create', label: 'Create Blank Disk Image'};
const cartridgeActions = [
  {id: 'cartridge-convert', label: 'Convert to CRT'},
  {id: 'cartridge-convert-run', label: 'Convert & Run Cartridge'}
];
const editableDiskSizes = {d64: 174848, d71: 349696, d81: 819200};
const runnerActions = {
  'load-prg': {id: 'load-prg', label: 'Load Program'},
  'run-prg': {id: 'run-prg', label: 'Run Program'},
  'run-cartridge': {id: 'run-cartridge', label: 'Launch Cartridge'},
  'play-sid': {id: 'play-sid', label: 'Play SID'},
  'play-mus': {id: 'play-mus', label: 'Play MUS'},
  'play-mod': {id: 'play-mod', label: 'Play MOD'}
};
const runnerByType = {program: 'run-prg', cartridge: 'run-cartridge', sid: 'play-sid', mus: 'play-mus', mod: 'play-mod'};
const diskMountActions = [
  {id: 'disk-mount-run', label: 'Load & Run Disk'},
  {id: 'disk-mount', label: 'Load Disk R/W', writable: true},
  {id: 'disk-mount-readonly', label: 'Load Disk R/O'}
];
const defaultActions = {
  folder: 'open',
  program: null,
  sid: null, mus: null, mod: null,
  cartridge: null,
  txt: 'view',
  configuration: 'view',
  pdf: 'view',
  picture: 'view',
  'disk-with-directory': 'disk-directory',
  floppy: null,
  'floppy-35': null,
  'hard-drive': null
};
let volumes = [];
let remoteVolumes = [];
let storagePickerActive=false;
const fileVolumes = () => storagePickerActive ? volumes : [...volumes,...remoteVolumes];
function syncRemote(items,edited) {
  remoteVolumes=items.map(i=>({id:i.id,label:i.name+' · '+i.protocol.toUpperCase(),writable:true,remote:true}));
  const active=manager.location?.volume;
  if (isRemote(active) && (edited===active || !remoteVolumes.some(i=>i.id===active))) clearStorageListing();
  renderVolumes();
  updateControls();
}
$('remote-locations').onclick=async()=>{
  if (busy || dialog.active) return;
  try {
    await locationsDialog(dialog,syncRemote,id=>changeFolder(id,[]),manager.location?.volume);
  } catch(e) {feedback(e.message,true);}
};
let pendingStorage = null;
const usbStartupMs = 12000;
let busy = false;
let dragDepth = 0;
let discovering = false;
let renderedLocation = null;
let filterEntries;
let windowRows = [];
let windowStart = -1;
let windowEnd = -1;
let scrollFrame;
const virtualLimit = 500;
const search = element('input');
search.type = 'search';
search.id = 'filename-query';
search.autocomplete = 'off';
search.autocapitalize = 'off';
search.spellcheck = false;
search.setAttribute('autocorrect', 'off');
const clearSearch = element('button', undefined, 'ui-field-clear');
clearSearch.append(element('span', '×'));
clearSearch.type = 'button';
clearSearch.hidden = true;
clearSearch.title = 'Clear Search';
clearSearch.setAttribute('aria-label', 'Clear Search');
const typeFilter = element('select', undefined, 'ui-toolbar-control');
typeFilter.setAttribute('aria-label', 'Filter by File Type');
const nativeHttp = $('native-http');
const joystick = liveMode ? createJoystickPanel({panel: $('joystick-panel'), backend}) : null;
const videoMode = liveMode ? createVideoModePanel({panel: $('video-mode-panel'), backend}) : null;
const quickTurbo = liveMode ? createQuickTurboPanel({panel: $('quick-turbo-panel'), backend}) : null;
const printer = liveMode ? createPrinterPanel({
  page: $('printer-page'), backend, dialog, showActivity, showPageRefresh, saveDownload, framedSelect, icon,
  pickDirectory: async start => printerDirectoryDialog(start, await backend.volumes())
}) : null;
const systemInfo = createSystemInfoPanel({panel: $('system-information'), backend, showPageRefresh, simulated: !liveMode});
let refreshLoadedConfig;
let nativeHttpAddress;
let quickControls;
let drivePanel;
nativeHttp.addEventListener('click', () => {
  if (!nativeHttp.disabled) window.open(`http://${nativeHttpAddress}/`, '_blank', 'noopener,noreferrer');
});
let retryConnection;
async function openConnectionHelp() {
  if (dialog.active) return;
  const content=element('div',undefined,'drive-status-help');
  const steps=element('ol');
  for (const step of ['Make sure the C64U is switched on.',
    'Check that the local PC and the C64U are on the same network.',
    'Open Settings and compare the saved address with the one on the C64U.'])
    steps.append(element('li',step));
  content.append(element('p','Manager needs a connection to show files and control the C64U.'),steps,
    technicalDetails(navigator.onLine?'No C64U connection confirmed.':'The browser reports that the local PC is offline.'));
  const again=element('button','Try Again','ui-action-button');
  again.type='submit';
  again.value='retry';
  const result=await dialog.show({title:'Unable to Connect to C64U',fields:[content],accept:'Close',
    dismissOnly:true,panelChrome:true,footerActions:true,choices:retryConnection?[again]:[],value:key=>key});
  if (result==='retry' && !busy && $('connection').dataset.state==='offline') await retryConnection();
}
function hardwareStatus(connected, failed = false, deviceAddress) {
  if (!connected) nativeHttpAddress = undefined;
  else if (deviceAddress) nativeHttpAddress = deviceAddress;
  nativeHttp.disabled = !nativeHttpAddress;
  joystick?.setAddress(nativeHttpAddress);
  videoMode?.setAddress(nativeHttpAddress);
  quickTurbo?.setAddress(nativeHttpAddress);
  printer?.setAddress(nativeHttpAddress);
  systemInfo.setAddress(nativeHttpAddress);
  quickControls?.setAddress(nativeHttpAddress);
  const panel = $('connection');
  const state = connected === null ? 'waiting' : connected ? 'online' : 'offline';
  panel.classList.toggle('connection-error', connected === false && failed && navigator.onLine);
  if (panel.dataset.state === state) return;
  if (connected && panel.dataset.state === 'offline' && !pendingStorage) requestStorageDefault(false);
  panel.dataset.state = state;
  $('connection-title').textContent = connected === null ? 'Connecting to C64U' :
    connected ? 'Connected to C64U' : '';
  if (connected===false) {
    const help=button('Unable to connect to C64U. Click here for more info.',openConnectionHelp);
    help.setAttribute('aria-haspopup','dialog');
    $('connection-title').append(help);
  }
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function button(text, action) {
  const node = element('button', text);
  node.type = 'button';
  node.addEventListener('click', action);
  return node;
}
const approvedArtwork = {
  floppy: 'floppy-525',
  'hard-drive': 'hard-drive',
  cartridge: 'cartridge',
  program: 'prg',
  rom: 'rom',
  bin: 'bin',
  sid: 'sid', mus: 'sid', mod: 'sid', wav: 'sid', mp3: 'sid', flac: 'sid',
  reu: 'reu',
  configuration: 'configuration',
  snapshot: 'snapshot',
  zip: 'zip'
};

function icon(name) {
  const img = element('img');
  img.alt = '';
  const asset = (approvedArtwork[name] ?? name) + '.svg';
  img.src = 'icons/' + asset;
  return img;
}

onDriveAccessRestored(()=>{
  if ($('status').querySelector('.drive-paused')) feedback('Drive access is available again.');
});
function feedback(message, error = false) {
  const raw = message;
  message = formatStoragePathMessage(message);
  $('status').textContent = error ? '' : message;
  $('error').hidden = !error;
  if (error && /IEC locked|IEC cleanup incomplete|external ATN|drive channel closure/i.test(raw)) {
    $('error').hidden=true;
    const warning=button(driveRecovery.title,()=>driveGuidance(dialog,[],true,raw,null,backend));
    warning.className='ui-action-button ui-message-action drive-paused';
    $('status').replaceChildren(warning);
  } else presentProblem($('error'), error ? raw : '', 'file');
}
function progress(done, total, unit = 'items') {
  const bar = $('progress');
  if (performance.now() >= progressAfter) $('transfer-progress').hidden = false;
  if (done === null) {
    bar.removeAttribute('value');
    $('progress-text').textContent = 'Waiting for the C64U to finish writing…';
    return;
  }
  if (total == null) {
    bar.removeAttribute('value');
    $('progress-text').textContent = done.toLocaleString() + ' bytes downloaded';
    return;
  }
  bar.max = total;
  bar.value = done;
  $('progress-text').textContent = `Processed ${done.toLocaleString()} of ${total.toLocaleString()} ${unit}.`;
}

let progressAfter = Infinity;

function showActivity(message, host, cancel, variant) {
  if (!message) return () => {};
  const page = document.querySelector('main > .ui-page:not([hidden])');
  host ??= document.activeElement?.closest('dialog') ??
    [...document.querySelectorAll('dialog[open]')].at(-1) ??
    activityAnchor(document.activeElement) ?? page?.querySelector('.browser') ?? page ?? document.querySelector('main');
  const status = element('div', undefined, 'operation-activity');
  if (variant) status.classList.add(variant);
  const label = element('span', message);
  if (cancel) {
    label.setAttribute('role', 'status');
    const group = element('div', undefined, 'download-activity');
    const action = button('Cancel', () => {
      action.disabled = true;
      cancel();
    });
    group.append(label, action);
    status.append(group);
  } else {
    status.setAttribute('role', 'status');
    status.append(label);
  }
  host.append(status);
  return () => status.remove();
}

function showPageRefresh(page) {
  return showActivity('Refreshing', page, undefined, 'ui-page-refresh-activity');
}

async function task(work, {notice = '', redraw = false, directory = false, refreshPage, message, onError, cancel} = {}) {
  if (busy || dialog.active) return;
  busy = true;
  feedback('');
  const loading = $('directory-loading');
  if (directory && !refreshPage) loading.hidden = false;
  const finishActivity = refreshPage ? showPageRefresh(refreshPage) : showActivity(message, undefined, cancel);
  const indicator = $('transfer-progress');
  const progressText = $('progress-text');
  progressAfter = directory ? Infinity : performance.now() + 500;
  updateControls();
  try {
    await work();
    if (redraw) render();
    feedback(notice);
  } catch (error) {
    feedback(error.message, true);
    onError?.(error.message);
  } finally {
    progressAfter = Infinity;
    finishActivity();
    if (directory) loading.hidden = true;
    if (!indicator.hidden) indicator.hidden = true;
    $('progress').removeAttribute('value');
    progressText.textContent = '';
    busy = false;
    updateControls();
  }
}

async function openFolderLocation(volume, path) {
  if (filenameSearch.scan?.running) filenameSearch.cancel();
  await manager.go(volume, path);
  // A successful explicit navigation takes precedence over pending discovery.
  pendingStorage = null;
}

function searchPathLabel(path) {
  const volume = filenameSearch.scan.location.volume;
  const label = fileVolumes().find(item => item.id === volume)?.label ?? volume;
  return [label, ...path.map((name, index) => index === 0 ? partitionLabel(volume, name) : name)].join(' / ');
}

function updateFilenameSearch(event) {
  const scan = filenameSearch.scan;
  const progress = $('filename-search-progress');
  progress.hidden = !scan;
  $('filename-search-path').hidden = !scan;
  if (!scan) return;
  progress.querySelector('button').hidden = !scan.running;
  progress.querySelector('span').textContent = scan.running ? 'Searching… ' + scan.folders.toLocaleString() + ' folders scanned' :
    scan.error ? 'Search incomplete. ' + scan.error : scan.cancelled ? 'Search cancelled. Showing partial results.' : 'Search complete.';
  if (scan.error) presentProblem(progress.querySelector('span'), scan.error, 'search');
  if (event === 'complete') {
    syncFileTypes(filenameSearch.results);
    renderEntries();
  }
}

function clearFilenameSearch() {
  filenameSearch.clear();
  updateFilenameSearch();
}

function filterFiles(immediate = false) {
  closeActions();
  const type = typeFilter.value;
  let searchComplete;
  if (search.value.trim()) {
    if (!filenameSearch.scan) filenameSearch.results.order = manager.order;
    searchComplete = filenameSearch.filter(manager.location, search.value, type, immediate);
  } else {
    clearFilenameSearch();
    manager.filter('', type);
    syncFileTypes(manager);
  }
  updateFilenameSearch();
  listing.scrollTop = 0;
  renderEntries();
  return searchComplete;
}

function selectionContext() {
  const view = visibleManager();
  const entries = view.selected.size === 1 || filenameSearch.scan
    ? view.entries.filter(entry => view.selected.has(view.entryKey(entry))) : [];
  const location = filenameSearch.scan && entries.length
    ? {...manager.location, path: entries[0].searchPath} : manager.location;
  return {view, entries, location, names: filenameSearch.scan ? entries.map(entry => entry.name) : [...manager.selected]};
}

function changeFolder(volume, path, onOpened) {
  return task(async () => {
    await openFolderLocation(volume, path);
    onOpened?.();
  }, {redraw: true, directory: true,onError:()=>{volumeSelect.value=pickerVolume();}});
}

function canWrite(volume = manager.location?.volume, path = manager.location?.path) {
  const storage = fileVolumes().find(item => item.id === volume);
  if (volume === virtualDrive) return storage?.partitions.some(part => part.name === path?.[0] && part.writable) ?? false;
  return !!storage && storage.writable !== false;
}

function partitionLabel(volume, name) {
  return volume === virtualDrive ? fileVolumes().find(item => item.id === volume)?.partitions
    .find(part => part.name === name)?.displayName ?? name : name;
}

function availableActions({rowMenu = false} = {}) {
  if (busy || dialog.active) return [];
  const eject = liveMode ? [{id: 'disk-eject', label: 'Eject Disk'}] : [];
  if (!manager.location) return eject;
  const {view, entries, location, names} = selectionContext();
  const count = names.length;
  const {volume, path} = location;
  const partition = volumes.find(item => item.id === virtualDrive)?.partitions.find(item => item.name === path[0]);
  const inDnp = volume === virtualDrive && (partition?.dnp || path.slice(1).some(name => /\.dnp$/i.test(name)));
  const writable = canWrite(volume, path);
  const folderActions = !rowMenu && !filenameSearch.scan && liveMode && writable && !inDnp ? [createDiskAction] : [];
  if (!filenameSearch.scan && liveMode && writable && fileClipboard?.slots) folderActions.unshift({id: 'disk-folder-paste', label: 'Paste from Clipboard'});
  folderActions.push(...eject);
  if (!count) return isRemote(volume) ? [{id:'new-remote-file',label:'New File'}] : folderActions;
  const hasDestination = fileVolumes().some(item => item.writable !== false);
  const entry = count === 1 && entries[0];
  if (volume === virtualDrive && !path.length) {
    return entry ? [{id: 'open-partition', label: 'Open Partition'}, ...eject] : eject;
  }
  const mediaType = viewType(entry);
  const text = mediaType === 'text/plain';
  const actions = [];
  if (liveMode && entry) {
    if (entry.browseDnp) actions.push({id: 'open-partition', label: 'Open DNP'});
    if (typeOf(entry).icon === 'zip') actions.push({id: 'browse-zip', label: 'Browse ZIP Archive'});
    if (!entry.directory) {
      const runner = runnerActions[runnerByType[typeOf(entry).icon]];
      if (runner?.id === 'run-prg') actions.push(runnerActions['load-prg']);
      if (runner) actions.push(runner);
      const format = formatOf(entry);
      if (format === 'cfg' && runtime.configFormats) actions.push({id: 'load-config', label: 'Load Config'});
      if (writable && !inDnp && runtime.cartridgeTypes && ['bin', 'rom'].includes(format)) {
        actions.push(...cartridgeActions);
      }
      if (diskMountFormats.has(format)) actions.push(...diskMountActions.filter(action => !action.writable || writable));
      if (diskBrowserFormats.has(format)) {
        const supportedSize = format === 'dnp' ? entry.size >= 65536 && entry.size <= 255 * 65536 &&
          entry.size % 65536 === 0 : entry.size === editableDiskSizes[format];
        const editable = !gcrFormats.has(format) && writable && !inDnp && supportedSize;
        actions.push({id: 'disk-directory', label: editable ? 'Explore Disk' : 'View Directory', explore: editable});
        if (editable && canPasteIntoDisk(location, entry.name)) {
          actions.push({id: 'disk-image-paste', label: 'Paste into Disk Image'});
        }
      }
      if (writable && !inDnp && runtime.configFormats && format !== 'prg' &&
          (format === 'cfg' || runtime.configFormats.includes(format) || /^p[0-9]{2}$/.test(format))) {
        actions.push({id: 'edit-config', label: 'Edit Config'});
      }
    }
  }
  const folders = view.entries.reduce((total, item) =>
    item.directory && view.selected.has(view.entryKey(item)) ? total + 1 : total, 0);
  const noun = folders === 0 ? (count === 1 ? 'File' : 'Files') :
    folders === count ? (count === 1 ? 'Folder' : 'Folders') : 'Files and Folders';
  const general = fileActions.filter(action => (!action.live || liveMode) && (!action.single || count === 1) &&
    (!action.filesOnly || !folders) &&
    (!action.viewable || mediaType) && (!action.nonTextOnly || !text) && (!action.writesHere || writable) &&
    (!action.needsDestination || hasDestination)).map(action => {
      if (action.id === 'properties') return {...action, label: noun + ' Properties'};
      if (['copy', 'duplicate', 'move', 'rename', 'delete'].includes(action.id)) {
        return {...action, label: action.label + ' ' + noun};
      }
      return action;
    });
  if (text) {
    general[0] = {...general[0], label: 'View (Edit)'};
    const duplicate = general.findIndex(action => action.id === 'duplicate');
    if (duplicate !== -1) {
      const [action] = general.splice(duplicate, 1);
      general.splice(general.findIndex(item => item.id === 'rename') + 1, 0, action);
    }
  }
  if (filenameSearch.scan && entry) actions.push({id: 'open-containing-folder', label: 'Open Containing Folder'});
  if (isRemote(volume)) {
    return general.filter(a=>['rename','delete','download','copy'].includes(a.id) && !(folders && a.id==='copy'));
  }
  return actions.concat(general, folderActions);
}

function closeActions(restoreFocus = false) {
  if (!actionMenu.matches(':popover-open')) return;
  actionMenu.hidePopover();
  actionsToggle.setAttribute('aria-expanded', 'false');
  if (restoreFocus) {
    const target = menuInvoker?.isConnected ? menuInvoker : listing;
    target.focus({preventScroll: true});
  }
  menuInvoker = null;
}

const launchCommands = new Set([...Object.keys(runnerActions), 'disk-mount-run', 'cartridge-convert-run']);

function actionGroup(id) {
  if (['disk-create', 'disk-eject', 'disk-folder-paste'].includes(id)) return 'disk';
  if (id === 'delete') return 'delete';
  if (['copy', 'duplicate', 'move', 'rename', 'properties', 'download'].includes(id)) return 'files';
  return 'open';
}

function renderActionItems(actions) {
  const items = actions.flatMap((action, index) => {
    const item = button(action.label, () => {
      closeActions(true);
      void runAction(action.id);
    });
    item.dataset.action = action.id;
    item.setAttribute('role', 'menuitem');
    if (action.explore || launchCommands.has(action.id)) item.classList.add('program-command');
    if (action.id === 'delete') item.classList.add('danger-text');
    const separate = index && actionGroup(actions[index - 1].id) !== actionGroup(action.id);
    return separate ? [menuDivider(), item] : [item];
  });
  actionMenu.replaceChildren(...items);
}

function openActions(invoker, x, y, actions = availableActions()) {
  if (!actions.length) return;
  menuInvoker = invoker;
  renderActionItems(actions);
  // The right-button release must not trigger native popover light dismissal.
  if (!actionMenu.matches(':popover-open')) actionMenu.showPopover();
  actionMenu.scrollTop = 0;
  if (x === undefined) positionDropdown(actionMenu, invoker);
  else positionMenu(actionMenu, x, y);
  actionsToggle.setAttribute('aria-expanded', String(invoker === actionsToggle));
  actionMenu.firstElementChild.focus({preventScroll: true});
}

function updateControls() {
  const view = visibleManager();
  const count = view.selected.size;
  const total = view.entries.length;
  const shown = view.query || view.fileType ? view.ordered.length : total;
  $('count').textContent = `${shown === total ? total : shown + ' of ' + total} ${total === 1 ? 'item' : 'items'} · ${count} selected`;
  search.disabled = typeFilter.disabled = clearSearch.disabled = busy || !manager.location;
  clearSearch.hidden = !search.value;
  $('parent').disabled = busy || !manager.location?.path.length;
  const writable = !filenameSearch.scan && canWrite();
  $('upload-hint').hidden = $('upload').disabled = busy || !writable;
  $('refresh').disabled = busy;
  updateMappedStoragePicker();
  document.querySelector('[data-action="mkdir"]').disabled = busy || !writable;
  const rowMenu = Boolean(menuInvoker && menuInvoker !== actionsToggle);
  const actions = availableActions({rowMenu});
  actionsToggle.disabled = !actions.length;
  if (actionMenu.matches(':popover-open')) {
    const items = [...actionMenu.querySelectorAll('button')];
    if (busy) {
      for (const item of items) item.disabled = true;
    } else if (!actions.length) {
      closeActions();
    } else if (items.length !== actions.length || items.some((item, index) => item.dataset.action !== actions[index].id ||
      item.textContent !== actions[index].label)) {
      const focusedAction = actionMenu.contains(document.activeElement) && document.activeElement.dataset.action;
      const {left, top} = actionMenu.getBoundingClientRect();
      renderActionItems(actions);
      positionMenu(actionMenu, left, top);
      if (focusedAction) {
        const target = actionMenu.querySelector(`[data-action="${focusedAction}"]`) ?? actionMenu.firstElementChild;
        target.focus({preventScroll: true});
      }
    } else {
      for (const item of items) item.disabled = false;
    }
  }
  $('remote-locations').hidden=!liveMode || storagePickerActive;
  $('remote-locations').disabled=busy;
  volumeSelect.disabled = busy || (!fileVolumes().length && !mediaSelection);
  favoritesToggle.disabled = busy || (!manager.location && !favorites.length);
  recentToggle.disabled = busy || !recentFiles.length;
  if (busy && favoritesMenu.matches(':popover-open')) favoritesMenu.hidePopover();
  if (busy && recentMenu.matches(':popover-open')) recentMenu.hidePopover();
  if (!busy) volumeSelect.value = pickerVolume();
  for (const node of query('#path button, [data-sort]')) node.disabled = busy;
  for (const row of $('entries').rows) {
    if (!row.dataset.name) continue;
    const selected = view.selected.has(rowKey(row));
    row.classList.toggle('selected', selected);
    row.setAttribute('aria-selected', String(selected));
  }
}

const storageOrder = new Map(['usb2', 'usb0', 'usb1', 'sd', 'temp', 'flash'].map((id, index) => [id, index]));

function renderVolumes() {
  const rank = item => storageOrder.get(item.id.toLowerCase()) ?? storageOrder.size;
  const ordered = volumes.filter(item=>mediaDestinationVolume(item,mediaSelection)).sort((left, right) => rank(left) - rank(right));
  volumeSelect.replaceChildren(...ordered.map(item => {
    const readOnly = item.id.toLowerCase() === 'flash' ? ' (Read Only)' : ' (Read-only)';
    return new Option(item.label + (item.writable === false ? readOnly : ''), item.id);
  }));
  if (!storagePickerActive && remoteVolumes.length) {
    const group=document.createElement('optgroup');
    group.label='Remote Locations';
    for (const item of remoteVolumes) group.append(new Option(item.label,item.id));
    volumeSelect.append(group);
  }
  if (mediaSelection?.awaiting) {
    const placeholder=new Option('Choose storage','');
    placeholder.disabled=true;
    volumeSelect.prepend(placeholder);
  }
  if (mediaSelection && !mediaSelection.capture) volumeSelect.add(new Option('Local PC',localVolume));
  volumeSelect.value = pickerVolume();
}

function syncFileTypes(view) {
  if (filterEntries === view.entries) return;
  const types = new Set(view.entries.map(entry => typeOf(entry).label));
  if (view === filenameSearch.results && view.fileType) types.add(view.fileType);
  const labels = [...types].sort();
  typeFilter.replaceChildren(new Option('All Files', ''), ...labels.map(label => new Option(label)));
  view.filter(view.query, labels.includes(view.fileType) ? view.fileType : '');
  typeFilter.value = view.fileType;
  filterEntries = view.entries;
}

function render() {
  $('directory-loading').hidden = true;
  const {volume, path} = manager.location;
  volumeSelect.value = pickerVolume();
  const crumbs = [fileVolumes().find(item => item.id === volume).label, ...path];
  if (volume === virtualDrive && path.length) crumbs[1] = partitionLabel(volume, path[0]);
  renderBreadcrumb($('path'), crumbs, index => changeFolder(volume, path.slice(0, index)));
  if (renderedLocation !== manager.location) {
    clearFilenameSearch();
    if (search.value !== manager.query) search.value = manager.query;
    listing.scrollTop = 0;
  }
  if (!filenameSearch.scan?.running) syncFileTypes(visibleManager());
  const capacity = fileVolumes().find(item => item.id === volume);
  $('free-space').textContent = Number.isSafeInteger(capacity.freeBytes) && Number.isSafeInteger(capacity.totalBytes) &&
    capacity.freeBytes >= 0 && capacity.totalBytes >= capacity.freeBytes ?
    formatSize(capacity.freeBytes) + ' free of ' + formatSize(capacity.totalBytes) : '';
  renderEntries();
  if (renderedLocation !== manager.location) {
    listing.scrollTop = 0;
    renderedLocation = manager.location;
  }
}

function renderEntries() {
  const view = visibleManager();
  const {key, direction} = view.order;
  for (const sort of query('[data-sort]')) {
    const header = sort.closest('th');
    const active = sort.dataset.sort === key;
    if (active) header.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
    else header.removeAttribute('aria-sort');
    sort.lastElementChild.textContent = active ? (direction === 1 ? '▴' : '▾') : '';
  }
  renderWindow(pickerEntries(view.ordered), true);
  if (!windowRows.length) {
    const row = $('entries').insertRow();
    const cell = row.insertCell();
    cell.colSpan = filenameSearch.scan ? 5 : 4;
    cell.className = 'empty';
    cell.textContent = filenameSearch.scan?.running ? 'Searching this folder and its subfolders…' :
      filenameSearch.scan || view.entries.length ? 'No files match your search or filter.' :
      'This folder is empty. Upload files or create a folder.';
  }
  updateControls();
}

function rowHeight() {
  return document.body.classList.contains('compact-files') ? 29 : 36;
}

function renderWindow(visible, force = false) {
  const virtual = visible.length > virtualLimit;
  const height = rowHeight();
  const start = virtual ? Math.max(0, Math.floor(listing.scrollTop / height) - 12) : 0;
  const end = virtual ? Math.min(visible.length, start + Math.ceil(listing.clientHeight / height) + 26) : visible.length;
  if (!force && start === windowStart && end === windowEnd && visible === windowRows) return;
  const activeRow = document.activeElement?.closest('#entries tr[data-name]');
  const focus = activeRow && rowKey(activeRow);
  const fragment = document.createDocumentFragment();
  function spacer(count) {
    if (!count) return;
    const row = element('tr', undefined, 'virtual-spacer');
    row.setAttribute('aria-hidden', 'true');
    const cell = element('td');
    cell.colSpan = filenameSearch.scan ? 5 : 4;
    cell.style.height = count * height + 'px';
    row.append(cell);
    fragment.append(row);
  }
  windowRows = visible;
  windowStart = start;
  windowEnd = end;
  listing.classList.toggle('virtual-directory', virtual);
  if (virtual) listing.querySelector('table').setAttribute('aria-rowcount', visible.length + 1);
  else listing.querySelector('table').removeAttribute('aria-rowcount');
  spacer(start);
  for (let index = start; index < end; index++) {
    const entry = visible[index];
    const row = entryRow(entry);
    if (filenameSearch.scan) {
      row.dataset.searchKey = filenameSearch.results.entryKey(entry);
      const path = searchPathLabel(entry.searchPath);
      const cell = element('td', path, 'file-list-path');
      cell.title = path;
      row.append(cell);
    }
    if (virtual) row.setAttribute('aria-rowindex', index + 2);
    fragment.append(row);
  }
  spacer(visible.length - end);
  $('entries').replaceChildren(fragment);
  if (focus) ([...$('entries').rows].find(row => rowKey(row) === focus) ?? listing).focus({preventScroll: true});
  if (!force) updateControls();
}

function entryRow(entry) {
  const row = element('tr');
  row.dataset.name = entry.name;
  row.tabIndex = -1;
  const name = element('div', undefined, 'filename');
  const {icon: artwork, label} = typeOf(entry);
  const filename = element('span', entry.displayName ?? entry.name);
  filename.title = filename.textContent;
  name.append(icon(artwork), filename);
  const nameCell = element('td');
  nameCell.append(name);
  const type = element('td', label, 'type-cell');
  type.title = label;
  const modified = element('td', formatModified(entry.modified), 'modified-cell');
  const size = element('td', formatSize(entry.size), 'size-cell');
  modified.title = modified.textContent;
  size.title = size.textContent;
  row.append(nameCell, type, modified, size);
  return row;
}

function labelField(text, field) {
  const label = element('label', text);
  label.append(field);
  return label;
}
function readLocations(key) {
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(saved)) return saved.filter(item => item && typeof item.name === 'string' &&
      typeof item.volume === 'string' && Array.isArray(item.path) && item.path.every(part => typeof part === 'string'));
  } catch {
    // The File Manager remains usable if browser storage is unavailable.
  }
  return [];
}

function favoriteLocation({volume, path}) {
  const label = fileVolumes().find(item => item.id === volume)?.label ?? volume;
  return [label, ...path].join(' / ');
}

function locationMenuItem(menu, toggle, label, action) {
  const item = button(label, () => {
    menu.hidePopover();
    toggle.focus({preventScroll: true});
    void action();
  });
  item.setAttribute('role', 'menuitem');
  return item;
}

function renderFavorites() {
  const item = (label, choice) => locationMenuItem(favoritesMenu, favoritesToggle, label, () => chooseFavorite(choice));
  const add = item('Add Current Folder', 'add');
  add.disabled = !manager.location;
  const manage = item('Manage Favorites', 'manage');
  manage.disabled = !favorites.length;
  const bookmarks = favorites.map((favorite, index) => {
    const bookmark = item(favorite.name, index);
    bookmark.classList.add('location-menu-entry');
    bookmark.title = favoriteLocation(favorite);
    return bookmark;
  });
  favoritesMenu.replaceChildren(add, manage, ...(bookmarks.length ? [menuDivider(), ...bookmarks] : []));
}

function saveRecentFiles(next) {
  try {
    localStorage.setItem(recentFilesKey, JSON.stringify(next));
  } catch {
    return false;
  }
  recentFiles = next;
  recentToggle.disabled = busy || !recentFiles.length;
  return true;
}

function rememberRecent(location, name) {
  const {volume, path} = location;
  const others = recentFiles.filter(item => item.name !== name || item.volume !== volume ||
    item.path.length !== path.length || item.path.some((part, index) => part !== path[index]));
  saveRecentFiles([{volume, path: [...path], name}, ...others].slice(0, recentLimit));
}

function renderRecentFiles() {
  const item = (label, action) => locationMenuItem(recentMenu, recentToggle, label, action);
  const clear = item('Clear Recent Files', () => {
    if (!saveRecentFiles([])) feedback('Recent files could not be cleared in this browser.', true);
  });
  const entries = recentFiles.map(file => {
    const entry = item(file.name, () => revealRecentFile(file));
    entry.classList.add('location-menu-entry');
    entry.title = favoriteLocation(file);
    return entry;
  });
  recentMenu.replaceChildren(clear, ...(entries.length ? [menuDivider(), ...entries] : []));
}

function revealRecentFile({volume, path, name}) {
  if (!volumes.some(item => item.id === volume)) {
    feedback('This recent file’s storage volume is unavailable.', true);
    return;
  }
  return task(async () => {
    await openFolderLocation(volume, path);
    const index = manager.ordered.findIndex(entry => entry.name === name && !entry.directory);
    if (index !== -1) manager.select(name);
    render();
    if (index === -1) throw new Error('This recent file is no longer in the folder.');
    if (index >= windowEnd) {
      listing.scrollTop = index * rowHeight();
      renderWindow(pickerEntries(manager.ordered));
    }
    const row = [...$('entries').rows].find(item => item.dataset.name === name);
    row?.scrollIntoView({block: 'nearest'});
    row?.focus({preventScroll: true});
  }, {directory: true});
}

function saveFavorites(next) {
  try {
    localStorage.setItem(favoritesKey, JSON.stringify(next));
  } catch {
    feedback('Favorites could not be saved in this browser.', true);
    return false;
  }
  favorites = next;
  updateControls();
  return true;
}

async function manageFavorites() {
  const draft = favorites.map(favorite => ({...favorite}));
  let index = 0;
  const select = element('select');
  select.autofocus = true;
  const name = element('input');
  name.required = true;
  const location = element('p', '', 'favorite-location');
  const actions = element('div', undefined, 'favorite-actions');
  const up = button('Move Up', () => move(-1));
  const down = button('Move Down', () => move(1));
  const remove = button('Remove', () => {
    draft.splice(index, 1);
    index = Math.max(0, Math.min(index, draft.length - 1));
    renderDraft();
  });
  actions.append(up, down, remove);

  function move(delta) {
    const next = index + delta;
    [draft[index], draft[next]] = [draft[next], draft[index]];
    index = next;
    renderDraft();
  }

  function renderDraft() {
    const current = draft[index];
    select.replaceChildren(...draft.map((favorite, i) => new Option(favorite.name, String(i))));
    if (!current) select.add(new Option('No Favorites', ''));
    select.selectedIndex = index;
    select.disabled = name.disabled = remove.disabled = !current;
    name.value = current?.name ?? '';
    location.textContent = current ? favoriteLocation(current) : '';
    location.hidden = !current;
    up.disabled = index === 0;
    down.disabled = index >= draft.length - 1;
    dialog.accept.disabled = draft.some(favorite => !favorite.name);
  }

  select.addEventListener('change', () => {
    index = select.selectedIndex;
    renderDraft();
  });
  name.addEventListener('input', () => {
    draft[index].name = name.value.trim();
    select.options[index].textContent = draft[index].name || '(Unnamed)';
    dialog.accept.disabled = draft.some(favorite => !favorite.name);
  });
  const editing = dialog.show({title: 'Manage Favorites', accept: 'Save',
    fields: [labelField('Favorite Folder', select), labelField('Name', name), location, actions],
    value: () => draft
  });
  renderDraft();
  select.focus();
  const result = await editing;
  if (result && saveFavorites(result)) feedback('Favorites saved.');
}

function nameDialog(rename, name) {
  const input = element('input');
  input.required = true;
  input.maxLength = 255;
  input.value = name ?? '';
  input.autofocus = true;
  return dialog.show({
    title: rename ? 'Rename Item' : 'New Folder',
    note: rename ? 'Enter a new name for this item.' : 'Create a folder in the current location.',
    accept: rename ? 'Rename' : 'Create Folder',
    fields: [labelField('Name', input)], value: () => input.value
  });
}

function framedSelect(control) {
  const frame = element('span', undefined, 'ui-select');
  frame.append(control);
  return frame;
}

function printerDirectoryDialog(start, available) {
  const candidates = available.filter(item => item.writable !== false && item.id !== virtualDrive);
  return folderChooser(start, candidates, {
    displayVolume: volume => formatStoragePath('/' + volume).slice(1)
  });
}

async function folderChooser(start, candidates, {forDiskImage = false, title, displayVolume} = {}) {
  if (!candidates.length) throw new Error('No writable storage volumes are available.');
  const preferred = start ?? (canWrite() && !isRemote(manager.location?.volume) ? {volume: manager.location.volume, path: []} : null);
  let destination = candidates.some(item => item.id === preferred?.volume) ?
    preferred : {volume: candidates[0].id, path: []};
  const volume = element('select');
  for (const entry of candidates) volume.add(new Option(entry.label, entry.id));
  volume.value = destination.volume;
  const volumeField = labelField('Storage Volume', framedSelect(volume));
  volumeField.hidden = forDiskImage;
  const folders = element('div', undefined, 'table-frame ui-scroll-list folder-chooser-list');
  folders.tabIndex = 0;
  folders.setAttribute('role', 'region');
  folders.setAttribute('aria-label', 'Destination folders');
  const table = fileListTable('ui-file-list--compact');
  const [rows] = table.tBodies;
  folders.append(table);
  const path = element('p', undefined, 'destination-path');
  const up = button('Parent Folder', () => navigate(destination.volume, destination.path.slice(0, -1)));
  let request = 0;
  async function navigate(id, segments) {
    const active = ++request;
    const focusList = folders.contains(document.activeElement);
    dialog.accept.disabled = true;
    folders.inert = true;
    volume.disabled = true;
    up.disabled = true;
    dialog.error.hidden = true;
    path.textContent = 'Loading';
    path.removeAttribute('title');
    path.classList.add('destination-loading');
    try {
      const next = {volume: id, path: segments};
      const entries = await backend.list(next);
      if (active !== request || !dialog.fields.contains(folders)) return;
      destination = next;
      const names = segments.map((name, index) => index === 0 ? partitionLabel(id, name) : name);
      renderBreadcrumb(path, [displayVolume?.(id) ?? candidates.find(entry => entry.id === id).label, ...names],
        index => navigate(id, segments.slice(0, index)));
      const entriesToShow = entries.filter(entry => entry.directory &&
        (!forDiskImage || id !== virtualDrive || segments.length || (entry.writable && !entry.dnp)));
      rows.replaceChildren(...entriesToShow.map(entry => {
        const row = entryRow(entry);
        const label = row.querySelector('.filename span');
        const open = button(label.textContent, () => navigate(id, [...segments, entry.name]));
        open.title = label.title;
        label.replaceWith(open);
        return row;
      }));
      if (!entriesToShow.length) {
        const cell = rows.insertRow().insertCell();
        cell.colSpan = 4;
        cell.className = 'empty';
        cell.textContent = 'No subfolders.';
      }
      folders.scrollTop = 0;
      folders.inert = false;
      if (focusList) folders.focus();
      up.disabled = !segments.length;
      dialog.accept.disabled = forDiskImage && id === virtualDrive && !segments.length;
    } catch (error) {
      if (active !== request || !dialog.fields.contains(folders)) return;
      path.textContent = '';
      up.disabled = !destination.path.length;
      folders.inert = false;
      dialog.error.hidden = false;
      presentProblem(dialog.error, error.message, 'file');
    } finally {
      if (active === request && dialog.fields.contains(folders)) {
        volume.disabled = false;
        path.classList.remove('destination-loading');
      }
    }
  }
  volume.addEventListener('change', () => navigate(volume.value, []));
  const result = dialog.show({
    title: title ?? (forDiskImage ? 'Choose Destination Folder' : 'Printer Output Directory'),
    note: 'Choose an existing output folder.',
    accept: 'Use This Folder',
    fields: [volumeField, path, folders],
    actionContent: up,
    actionsClass: 'ui-equal-actions',
    value: () => destination
  });
  void navigate(destination.volume, destination.path);
  return result;
}

async function blankDiskDialog(location, drive) {
  const format = element('select');
  for (const [value, text] of [['d64', 'D64 — Commodore 1541'], ['d71', 'D71 — Commodore 1571'],
    ['d81', 'D81 — Commodore 1581'], ['dnp', 'DNP — Native Partition']]) format.add(new Option(text, value));
  if (drive) {
    format.value=({1541:'d64',1571:'d71',1581:'d81'})[drive.type];
    if (!format.value) throw Error('Choose a supported drive type first.');
    format.disabled=true;
  }
  const filename = Object.assign(element('input'), {required: true, autofocus: true});
  const label = Object.assign(element('input'), {required: true, maxLength: 16, pattern: '[A-Za-z0-9 ._\\-]{1,16}'});
  const diskId = Object.assign(element('input'), {required: true, maxLength: 2, pattern: '[A-Za-z0-9]{2}', value: '00'});
  const floppyFields = [labelField('Disk Label', label), labelField('Disk ID', diskId)];

  const candidates = volumes.filter(volume => volume.writable);
  const volume = element('select');
  for (const item of candidates) volume.add(new Option(item.label, item.id));
  let destination = location;
  volume.value = destination.volume;
  const path = Object.assign(element('input'), {readOnly: true, id: 'blank-disk-destination'});
  const browse = button('Browse', () => dialog.dialog.close('browse'));
  const destinationField = element('div', undefined, 'blank-disk-destination');
  const destinationLabel = element('label', 'Destination Folder');
  destinationLabel.htmlFor = path.id;
  const destinationControls = element('div', undefined, 'blank-disk-destination-controls');
  destinationControls.append(path, browse);
  destinationField.append(destinationLabel, destinationControls);
  const tracks = Object.assign(element('input'), {type: 'number', min: '1', max: '255', step: '1', value: '64', required: true});
  tracks.id = 'dnp-tracks';
  const capacity = element('div', undefined, 'dnp-capacity');
  const heading = element('div', undefined, 'dnp-capacity-heading');
  const caption = element('label', 'Capacity (Tracks)');
  caption.htmlFor = tracks.id;
  heading.append(caption, element('span', '255 tracks maximum'));
  capacity.append(heading, tracks);
  const size = element('output', undefined, 'dnp-size');
  size.htmlFor.add(tracks.id);
  size.setAttribute('aria-label', 'Image Size');
  const dnpFields = [labelField('Storage Volume', framedSelect(volume)), destinationField, capacity];
  const isDnp = () => format.value === 'dnp';
  const needsPartition = () => isDnp() && destination.volume === virtualDrive && !destination.path.length;

  function updateSize() {
    size.textContent = tracks.validity.valid ? (tracks.valueAsNumber / 16).toFixed(4) + ' MiB' : '';
  }

  function showDestination() {
    const {volume: id, path: segments} = destination;
    const names = segments.map((name, index) => index === 0 ? partitionLabel(id, name) : name);
    path.value = [candidates.find(item => item.id === id)?.label ?? id, ...names].join(' / ');
    path.title = path.value;
    dialog.accept.disabled = needsPartition();
  }

  function showFormatFields() {
    const dnp = isDnp();
    for (const field of floppyFields) field.hidden = dnp;
    for (const field of dnpFields) field.hidden = !dnp && !(drive && field!==capacity);
    label.disabled = diskId.disabled = dnp;
    tracks.disabled = size.hidden = !dnp;
    if (dnp) updateSize();
    showDestination();
  }

  const fields = element('div', undefined, 'blank-disk-fields');
  fields.append(labelField('Disk Format', framedSelect(format)), labelField('Filename', filename),
    ...floppyFields, ...dnpFields);
  format.addEventListener('change', showFormatFields);
  tracks.addEventListener('input', updateSize);
  volume.addEventListener('change', () => {
    destination = {volume: volume.value, path: []};
    showDestination();
  });
  showFormatFields();

  for (;;) {
    const result = dialog.show({title: drive?'Insert Blank Disk — Drive '+drive.number:createDiskAction.label,
      accept: drive?'Create and Load':'Create Image',fields:[fields],
      actionContent: size, acceptDisabled: needsPartition(),
      value: () => isDnp() ? {format: format.value, destination, tracks: tracks.valueAsNumber,
        name: filename.value.trim().replace(/\.dnp$/i, '') + '.dnp'} :
        {format: format.value, label: label.value, diskId: diskId.value, name: filename.value.trim(), ...(drive?{destination}:{})}
    });
    const values = await result;
    if (dialog.dialog.returnValue !== 'browse') return values;
    destination = await folderChooser(destination, candidates.filter(item => item.id === destination.volume),
      {forDiskImage: true}) ?? destination;
    showDestination();
  }
}

async function confirmReplacements(destination, requested, details, onError = message => feedback(message, true)) {
  if (!liveMode) return {};
  try {
    let entries;
    busy = true;
    const finishActivity = showActivity('Checking destination');
    updateControls();
    try {
      entries = await backend.list(destination);
    } finally {
      finishActivity();
      busy = false;
      updateControls();
    }
    const replacements = Object.create(null);
    const seen = new Set();
    for (const item of requested) {
      const key = item.name.toLowerCase();
      if (seen.has(key)) throw new Error(`“${item.name}” appears twice in the selection.`);
      seen.add(key);
      const existing = entries.find(entry => entry.name.toLowerCase() === key);
      if (!existing) continue;
      if (existing.directory || item.directory || existing.name !== item.name) {
        throw new Error(`“${item.name}” conflicts with an existing name. Only files with exactly matching names can be replaced.`);
      }
      replacements[item.name] = existing;
    }
    if (!Object.keys(replacements).length) return replacements;
    const names = Object.keys(replacements);
    const accepted = await dialog.show({
      title: 'Overwrite Existing Files?',
      note: `Replace the following files in ${formatStoragePath('/' + [destination.volume, ...destination.path].join('/'))}? ${details}`,
      fields: [element('p', names.join(', '))],
      accept: 'Overwrite', destructive: true
    });
    return accepted ? replacements : null;
  } catch (error) {
    onError(error.message);
    return null;
  }
}

async function compatibleDrives(location, name, run) {
  let drives = await backend.disk('disk-drives', location, name);
  if (run) drives = drives.map(drive => ({...drive, compatible: drive.compatible && drive.number >= 8 && drive.number <= 11}));
  return drives;
}

async function mountDisk(action, location, name, program) {
  const run = action === 'disk-mount-run' || action === 'disk-mount-prg';
  let drives;
  if (program) {
    // The disk viewer owns busy state and error reporting while its modal is open.
    drives = await compatibleDrives(location, name, run);
  } else {
    await task(async () => {
      drives = await compatibleDrives(location, name, run);
    }, {message: 'Checking drives'});
  }
  if (!drives) return;

  const reason=mountAvailability(drives,run);
  if (reason) {
    const info=element('p',reason===unavailable ?
      'Unable to access a virtual drive. Open Drives and switch on a compatible virtual drive. Then select the disk image again.' :
      'No Drive Assigned. Open Drives and choose Options on an empty slot to assign a compatible virtual drive.');
    info.className='drive-availability';
    await dialog.show({title:'Destination Drive',fields:[info],dismissOnly:true,accept:'Close',panelChrome:true});
    return;
  }
  const requiredType = diskDriveTypes[formatOf({name})];
  const defaultDrive = preferredDrive(drives, requiredType);
  let options = {drive: defaultDrive.id};
  if (!run || program) {
    const choice = element('select');
    for (const drive of drives) {
      const status = !drive.enabled ? ' · '+unavailable : !drive.compatible ? ' · incompatible'
        : drive.type !== requiredType ? ` · switches to ${requiredType}` : '';
      const designation = program ? `Drive ${drive.id.toUpperCase()} · Drive ${drive.number}` : `Drive ${drive.number}`;
      const label = `${designation} · ${drive.type} · ${drive.image || 'Empty'}${status}`;
      const item = new Option(label, drive.id);
      item.disabled = !drive.compatible;
      choice.add(item);
    }
    choice.value = defaultDrive.id;
    const readonly = action === 'disk-mount-readonly';
    const fields = [labelField('Destination Drive', choice)];
    const mode = element('select');
    if (!readonly && !program) {
      for (const [value, label] of [['readwrite', 'Writable'], ['readonly', 'Read-only'], ['unlinked', 'Temporary writes (discarded)']]) mode.add(new Option(label, value));
      const keep = new Option('Keep current access', '');
      mode.prepend(keep);
      let explicitMode;
      mode.addEventListener('change', () => { explicitMode = mode.value || undefined; });
      const updateMode = () => {
        const target = drives.find(item => item.id === choice.value);
        keep.hidden = keep.disabled = !target.sameImage || target.type !== requiredType;
        mode.value = explicitMode ?? (keep.disabled ? 'readwrite' : '');
      };
      choice.addEventListener('change', updateMode);
      updateMode();
      fields.push(labelField('Disk Access', mode));
    }
    options = await dialog.show({
      title: program ? 'Run Program & Mount Disk' : readonly ? 'Mount Read-Only' : 'Mount Disk Image',
      note: 'Choose a destination for ' + name + '.',
      accept: program ? 'Mount & Run' : 'Mount',
      fields,
      value: () => ({drive: choice.value, ...(mode.value ? {mountMode: mode.value} : {})})
    });
    if (!options) return;
  }
  const drive = drives.find(item => item.id === options.drive);
  options.expectedImage = drive.image;
  if (run) options.expectedNumber = drive.number;
  if (program) return drivePanel.mountFile(action, location, name, {...options, ...program});
  await task(() => drivePanel.mountFile(action, location, name, options),
    {message: run ? 'Mounting and running disk' : 'Mounting disk'});
}

function textEditing(location, original) {
  let source = original;
  let written = false;
  viewer.addEventListener('close', () => {
    if (written) void task(() => manager.refresh(), {redraw: true});
  }, {once: true});

  return {
    discard: () => dialog.show({
      title: 'Discard Unsaved Changes?',
      note: 'Your edits will be lost.',
      accept: 'Discard Changes', destructive: true
    }),
    async save(currentName, data, asCopy) {
      if (!canWrite(location.volume)) throw new Error('This storage volume is read-only.');
      let name = currentName;
      let replacements;
      if (asCopy) {
        const input = element('input');
        input.value = currentName;
        input.required = true;
        input.maxLength = 255;
        input.autofocus = true;
        name = await dialog.show({
          title: 'Save As', note: 'Enter a different TXT or CFG filename in this folder.',
          accept: 'Save As', fields: [labelField('Filename', input)], value: () => input.value
        });
        if (name === null) return null;
        if (name.toLowerCase() === currentName.toLowerCase() || viewType({name}) !== 'text/plain') {
          throw new Error('Enter a different filename ending in .txt or .cfg.');
        }
        replacements = await confirmReplacements(location, [{name}], 'The edited file will replace the listed file.',
          message => { throw new Error(message); });
        if (!replacements) return null;
      }
      const finish = showActivity('Saving file');
      try {
        if (!asCopy) {
          const entry = (await backend.list(location)).find(item => item.name === name && !item.directory);
          if (!entry) throw new Error('The original file is missing. Use Save As to keep your edits.');
          const latest = await backend.download(location, [name], () => {});
          const before = new Uint8Array(await source.arrayBuffer());
          const current = new Uint8Array(await latest.data.arrayBuffer());
          if (before.length !== current.length || before.some((byte, index) => byte !== current[index])) {
            throw new Error('The original file changed. Use Save As to keep your edits.');
          }
          replacements = {[name]: entry};
        }
        await backend.upload(location, [new File([data], name)], () => {}, replacements);
        source = data;
        written = true;
        return name;
      } finally {
        finish();
      }
    }
  };
}

function canPasteIntoDisk(location, name, folders = []) {
  if (!fileClipboard) return false;
  return !fileClipboard.slots || fileClipboard.name !== name ||
    fileClipboard.location.volume !== location.volume ||
    JSON.stringify(fileClipboard.location.path) !== JSON.stringify(location.path) ||
    JSON.stringify(fileClipboard.folders ?? []) !== JSON.stringify(folders);
}

function diskClipboardHint() {
  if (!fileClipboard) return '';
  const count = (fileClipboard.slots ?? fileClipboard.names).length;
  const source = fileClipboard.name ? ` from “${fileClipboard.name}”` : '';
  return `${count} ${count === 1 ? 'file' : 'files'} copied${source}.`;
}

function diskEditing(location, name) {
  let folders = [];
  async function perform(action, data, entries) {
    const slots = entries.map(entry => entry.slot);
    const request = (operation, extra = {}) => backend.request('disk-edit', {
      action: operation, location, name, folders, revision: data.revision, ...extra
    });
    async function importFiles(details) {
      const result = await request(action, details);
      if (!result.conflicts) return {directory: result};
      const decisions = [];
      for (const [index, conflict] of result.conflicts.entries()) {
        const choiceButton = (label, choice, disabled = false) => {
          const button = element('button', label);
          button.value = choice;
          if (choice === 'replace-all') button.classList.add('destructive');
          button.disabled = disabled;
          return button;
        };
        const choices = [choiceButton('Skip', 'skip')];
        if (result.count > 1) {
          choices.push(choiceButton('Replace All', 'replace-all',
            result.conflicts.slice(index).some(item => !item.replaceable)));
          choices.push(choiceButton('Skip All', 'skip-all'));
        }
        const choice = await dialog.show({
          title: 'File Already Exists',
          note: conflict.replaceable ? `Replace “${conflict.name}” in this disk image?` :
            `“${conflict.name}” cannot be safely replaced. Skip this file or cancel.`,
          accept: 'Replace', acceptDisabled: !conflict.replaceable, destructive: true, choices,
          value: selection => selection === 'accept' ? 'replace' : selection
        });
        if (!choice) return {message: 'No files were changed.'};
        if (choice.endsWith('-all')) {
          decisions.push(...Array(result.conflicts.length - index).fill(choice.slice(0, -4)));
          break;
        }
        decisions.push(choice);
      }
      if (decisions.length === result.count && decisions.every(choice => choice === 'skip')) {
        return {message: 'No files were changed.'};
      }
      return {directory: await request(action, {...details, approval: {token: result.token, decisions}})};
    }
    if (action === 'disk-dma-load' || action === 'disk-dma-run') {
      await backend.disk(action, location, name, {folders, revision: data.revision, slots});
      const verb = action === 'disk-dma-load' ? 'Loaded' : 'Started';
      return {message: `${verb} ${entries[0].name}.`};
    }
    if (action === 'disk-mount-prg') {
      const started = await mountDisk(action, location, name, {folders, revision: data.revision, slots});
      // Startup or drive refresh may fail after a successful mount. Recheck write protection.
      if (started === false) return {directory: await request('open')};
      if (started) {
        if (gcrFormats.has(formatOf({name}))) return {message: `Started ${entries[0].name}.`};
        const editError = 'Eject the disk and refresh its directory before editing.';
        return {directory: {...data, editError}, message: `Started ${entries[0].name}. ${editError}`};
      }
      return;
    }
    if (action === 'copy') {
      fileClipboard = {location, name, folders, revision: data.revision, slots};
      updateControls();
      return {message: diskClipboardHint() + ' Open the destination and choose Paste from Clipboard.'};
    }
    if (['open', 'up', 'open-folder'].includes(action)) {
      const next = action === 'up' ? folders.slice(0, -1) :
        action === 'open-folder' ? [...folders, slots[0]] : folders;
      const scope = {action: 'open', location, name, folders: next};
      if (action === 'open-folder') scope.revision = data.revision;
      const directory = await backend.request('disk-edit', scope);
      folders = next;
      return {directory};
    }
    if (action === 'mkdir') {
      const input = element('input');
      input.maxLength = 16;
      input.required = true;
      const newName = await dialog.show({
        title: 'New Disk Folder', accept: 'Create',
        fields: [labelField('Commodore Folder Name', input)], value: () => input.value
      });
      if (newName) return {directory: await request(action, {newName})};
      return;
    }
    if (action === 'paste') {
      if (fileClipboard) return importFiles({source: fileClipboard});
      return;
    }
    if (action === 'rename') {
      const input = element('input');
      input.maxLength = 16;
      input.required = true;
      input.value = /^[A-Z0-9]/.test(entries[0].name) ? entries[0].name : '';
      const newName = await dialog.show({
        title: 'Rename Disk File', accept: 'Rename',
        fields: [labelField('Commodore Filename', input)], value: () => input.value
      });
      if (newName) return {directory: await request(action, {slots, newName})};
      return;
    }
    if (action === 'delete') {
      const confirmed = await dialog.show({
        title: 'Delete Selected Disk Files?', note: `Delete ${slots.length} selected ${slots.length === 1 ? 'file' : 'files'} from this image?`,
        accept: 'Delete', destructive: true
      });
      if (confirmed) return {directory: await request(action, {slots, confirmed: true})};
      return;
    }
    if (action === 'upload') {
      const file = element('input');
      file.type = 'file';
      file.required = true;
      const input = element('input');
      input.maxLength = 16;
      input.placeholder = 'Use the file’s name';
      const type = element('select');
      for (const [label, value] of [['Use File Type', ''], ['PRG', 'PRG'], ['SEQ', 'SEQ'], ['USR', 'USR']])
        type.add(new Option(label, value));
      const chosen = await dialog.show({
        title: 'Upload to Disk Image', accept: 'Upload',
        note: 'Use a Commodore filename of up to 16 characters. Unrecognized file types are stored as USR.',
        fields: [labelField('PC File', file), labelField('Commodore Filename', input), labelField('File Type', type)],
        value: () => ({file: file.files[0], newName: input.value, fileType: type.value || null})
      });
      if (!chosen?.file) return;
      const maxSize = Array.isArray(data.folders) ? 255 * 256 * 254 : 3160 * 254;
      if (chosen.file.size > maxSize + 26) throw new Error('The file is too large for this disk image format.');
      const bytes = new Uint8Array(await chosen.file.arrayBuffer());
      let text = '';
      for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192));
      return importFiles({filename: chosen.file.name, content: btoa(text),
        newName: chosen.newName, fileType: chosen.fileType});
    }
    const file = await request('download', {slots});
    const bytes = Uint8Array.from(atob(file.data), character => character.charCodeAt(0));
    saveDownload(new Blob([bytes]), file.name, viewer);
    return {message: 'Download started.'};
  }
  return {perform, canPaste: () => canPasteIntoDisk(location, name, folders), clipboardHint: diskClipboardHint};
}

function saveDownload(data, name, host = document.body) {
  const url = URL.createObjectURL(data);
  const link = element('a');
  link.href = url;
  link.download = name;
  host.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

async function refreshActionLocation(location) {
  if (!filenameSearch.scan || JSON.stringify(location.path) === JSON.stringify(manager.location.path)) {
    await manager.refresh();
  }
  if (filenameSearch.scan) filterFiles(true);
}

async function convertCartridge(action, location, entry) {
  const run = action === 'cartridge-convert-run';
  const title = cartridgeActions.find(item => item.id === action).label;
  const type = element('select');
  type.required = true;
  type.add(new Option('Choose a cartridge type…', ''));
  let compatible = false;
  for (const profile of runtime.cartridgeTypes) {
    const choice = new Option(profile.label, profile.id);
    choice.disabled = !profile.sizes.includes(entry.size);
    compatible ||= !choice.disabled;
    type.add(choice);
  }
  const filename = Object.assign(element('input'), {
    required: true, value: entry.name.replace(/\.[^.]+$/, '.crt')
  });
  const details = element('dl', undefined, 'file-details');
  const size = Number.isInteger(entry.size) ? `${formatSize(entry.size)} (${entry.size.toLocaleString()} bytes)` : 'Unavailable';
  for (const [label, value] of [['Source Filename', entry.name], ['ROM Size', size]]) {
    details.append(element('dt', label), element('dd', value));
  }
  const selection = await dialog.show({
    title,
    note: compatible ? (run ? 'Choose the cartridge hardware for this ROM. Launching may restart the C64.' :
      'Choose the cartridge hardware for this ROM.') : 'No supported cartridge type matches this ROM size.',
    accept: run ? 'Convert & Run' : 'Convert',
    acceptDisabled: !compatible,
    fields: [details, labelField('Cartridge Type', framedSelect(type)), labelField('Output Filename', filename)],
    value: () => ({type: type.value, name: filename.value.trim()})
  });
  if (!selection) return;
  if (!selection.name) {
    feedback('Enter an output filename.', true);
    return;
  }
  if (!/\.crt$/i.test(selection.name)) selection.name += '.crt';
  const replacements = await confirmReplacements(location, [selection], 'The converted cartridge will replace the listed file.');
  if (!replacements) return;
  await task(async () => {
    const name = await backend.request('cartridge-convert', {
      location, source: entry.name, size: entry.size, ...selection, replacement: replacements[selection.name]
    });
    await refreshActionLocation(location);
    render();
    if (run) {
      try {
        await backend.runner('run-cartridge', location, name);
      } catch (error) {
        throw new Error(`Saved ${name}, but the cartridge could not be launched. ${error.message}`);
      }
      rememberRecent(location, name);
    }
  }, {message: run ? 'Converting and launching cartridge' : 'Converting cartridge'});
}

function reviewConfig({filename, warnings, risks, changes}) {
  const details = element('div', undefined, 'cfg-review');
  if (warnings.length) {
    details.append(element('strong', 'Unsupported settings will be skipped and preserved in the file.'));
    details.append(element('p', 'Some settings cannot be applied to this C64U. Check the skipped items before continuing.'), technicalDetails(warnings.join('\n')));
  }
  for (const risk of risks) details.append(element('p', risk));
  if (changes.length) {
    details.append(element('strong', 'Pending changes'));
    for (const item of changes) details.append(element('p', item));
  } else {
    details.append(element('p', 'No supported settings need changing.'));
  }
  return dialog.show({title: warnings.length ? 'Apply only supported settings?' : 'Apply configuration?',
    note: filename, fields: [details], accept: 'Continue', focusCancel: true});
}

async function runAction(action) {
  if (action==='new-remote-file' && !busy && !dialog.active && isRemote(manager.location?.volume)) {
    const name=document.createElement('input');
    name.placeholder='File name';
    name.required=true;
    if (await dialog.show({title:'New empty file',accept:'Create',fields:[name],footerActions:true}))
      await upload([new File([],name.value)]);
    return;
  }
  if (busy || dialog.active || (action === 'mkdir' ? !canWrite() :
    !availableActions().some(item => item.id === action))) return;
  const {entries, names, location} = selectionContext();
  if (action === 'disk-eject') return task(() => drivePanel.chooseEject());
  if (action === 'load-config') {
    const [name] = names;
    let preview;
    await task(async () => {
      preview = await backend.request('load-config', {location, name, preview: true});
    }, {message: 'Checking configuration'});
    if (!preview) return;
    const {rebootConfirmation, cfgReview} = preview;
    if (cfgReview && !await reviewConfig(cfgReview)) return;
    if (rebootConfirmation) {
      const confirmed = await dialog.show({
        title: 'Activate system ROMs?',
        note: 'The C64 will reboot to activate the selected system ROMs. Any unsaved work will be lost.',
        accept: 'Reboot C64',
        focusCancel: true
      });
      if (!confirmed) return;
    }
    let changes;
    await task(async () => {
      changes = await backend.request('load-config', {location, name, rebootConfirmation, cfgConfirmation: cfgReview?.token});
    }, {message: 'Loading configuration', notice: 'Loaded ' + name});
    if (changes) await refreshLoadedConfig(changes);
    return;
  }
  if (action === 'edit-config') {
    const [name] = names;
    let config;
    await task(async () => {
      config = await backend.request('title-config-open', {location, name});
    }, {message: 'Reading configuration'});
    if (!config) return;
    const selection = await editConfiguration(dialog, config, {element, framedSelect});
    if (!selection) return;
    return task(async () => {
      await backend.request('title-config-save', {location, name, ...selection});
      await refreshActionLocation(location);
    }, {redraw: true, message: 'Saving configuration', notice: 'Saved ' + config.filename});
  }
  if (cartridgeActions.some(item => item.id === action)) return convertCartridge(action, location, entries[0]);
  if (action === 'open-containing-folder') {
    const [name] = names;
    return changeFolder(location.volume, location.path, () => manager.select(name));
  }
  if (action === 'open-partition') {
    openFolder(entries[0]);
    return;
  }
  const runner = runnerActions[action];
  if (runner) {
    const warning = action === 'play-mod'
      ? 'This stops the running program and overwrites REU memory. Save your work first.'
      : 'This may restart the C64.';
    if (await dialog.show({title: runner.label, note: names[0] + ' · ' + warning, accept: runner.label}))
      await task(async () => {
        await backend.runner(action, location, names[0]);
        rememberRecent(location, names[0]);
      }, {message: runner.label});
    return;
  }
  if (action === 'properties') {
    const entry = entries[0];
    return task(async () => {
      const info = (await backend.list(location)).find(item => item.name === entry.name);
      if (!info) throw new Error('The selected file is no longer available.');
      const volume = volumes.find(item => item.id === location.volume);
      const fields = [['Name', entry.displayName ?? entry.name], ['Type', typeOf(entry).label],
        ['Location', [volume.label, ...location.path].join(' / ')]];
      if (!info.directory && info.size != null && info.size !== 0xffffffff) fields.push(['Size', info.size.toLocaleString() + ' bytes']);
      const modified = formatModified(info.modified);
      if (modified) fields.push(['Modified', modified]);
      if (volume.writable === false) fields.push(['Access', 'Read-only']);
      const format = formatOf(entry);
      if (!info.directory && diskMountFormats.has(format)) {
        fields.push(['Disk Format', `${format.toUpperCase()} — Commodore ${diskDriveTypes[format]}`]);
      }
      if (!info.directory && diskDirectoryFormats.has(format)) {
        try {
          const disk = await backend.disk('disk-directory', location, info.name);
          const used = disk.free == null || disk.total == null ? null : disk.total - disk.free;
          fields.push(['Disk Label', disk.name.trim() ? disk.name : '(blank)'],
            ['Disk ID', disk.id.trim() ? disk.id : '(blank)'],
            ['Used Blocks', used ?? 'Unavailable'], ['Free Blocks', disk.free ?? 'Unavailable'],
            ['Total Usable Blocks', disk.total ?? 'Unavailable']);
        } catch (error) {
          fields.push(['Disk Details', explainProblem(error.message, 'preview')]);
        }
      }
      const details = element('dl', undefined, 'file-details file-properties');
      for (const [label, value] of fields) details.append(element('dt', label), element('dd', value));
      showProperties(viewer, details, document.activeElement, info.directory ? 'Folder Properties' : 'File Properties');
    }, {message: 'Loading file properties'});
  }
  if (action === 'browse-zip') {
    const entry = entries[0];
    const invoker = document.activeElement;
    return task(async () => {
      if (entry.size > 256 * 1024 * 1024) throw new Error('ZIP browsing supports archives up to 256 MB.');
      const {data} = await backend.download(location, [entry.name], progress);
      const archive = await openZip(data);
      showArchiveViewer(viewer, entry.name, archive.entries, formatSize, invoker);
      rememberRecent(location, entry.name);
    }, {message: 'Opening archive'});
  }
  if (action === 'disk-directory' || action === 'disk-image-paste') {
    const invoker = document.activeElement;
    const name = names[0];
    return task(async () => {
      const directory = await backend.request('disk-edit', {action: 'open', location, name});
      showDiskViewer(viewer, name, directory, icon, invoker, diskEditing(location, name),
        action === 'disk-image-paste' ? 'paste' : undefined);
      rememberRecent(location, name);
    }, {message: 'Reading disk directory'});
  }
  if (diskMountActions.some(item => item.id === action)) {
    return mountDisk(action, location, names[0]);
  }
  if (action === 'view') {
    const invoker = document.activeElement;
    const type = viewType(entries[0]);
    return task(async () => {
      const {data, name} = await backend.download(location, names, progress);
      if (!data) throw new Error('The selected file could not be opened.');
      const editor = type === 'text/plain' && liveMode && canWrite(location.volume, location.path) ? textEditing(location, data) : undefined;
      if (await showFileViewer(viewer, name, type, data, invoker, editor)) rememberRecent(location, names[0]);
    }, {message: 'Opening file'});
  }
  const mutate = (message, work) => task(async () => {
    await work();
    await refreshActionLocation(location);
  }, {redraw: true, message});
  if (action === 'disk-folder-paste') {
    const source = fileClipboard;
    await mutate('Copying disk files', () => backend.request('disk-edit', {action: 'folder-paste', source, destination: location}));
    return;
  }
  if (action === 'disk-create') {
    const values = await blankDiskDialog(location);
    if (values) await mutate('Creating disk image', () => values.format === 'dnp' ?
      backend.request('drive-create-dnp', {location: values.destination, name: values.name, tracks: values.tracks}) :
      backend.disk('disk-create', location, values.name, values));
  } else if (action === 'mkdir' || action === 'rename') {
    const rename = action === 'rename';
    if (rename && names.length !== 1) return;
    const name = await nameDialog(rename, rename ? names[0] : '');
    if (name === null) return;
    const selected = entries[0];
    const replacements = rename && name !== names[0] ?
      await confirmReplacements(location, [{name, directory: selected.directory}], 'The renamed file will replace the existing file.') : {};
    if (!replacements) return;
    await mutate(rename ? 'Renaming' : 'Creating folder', () => rename ? backend.rename(location, names[0], name, replacements[name]) :
      backend.mkdir(location, name));
  } else if (!names.length) return;
  else if (action === 'delete') {
    const accepted = await dialog.show({
      title: 'Delete Selected Items?',
      note: (names.length === 1 ? `“${names[0]}”` : `${names.length} selected items`) +
        (isRemote(location.volume) ? ' and any folder contents will be permanently deleted from the remote server.' :
         liveMode ? ' and any folder contents will be deleted from the C64U.' :
          ' and any folder contents will be removed from this session.'),
      accept: 'Delete', destructive: true
    });
    if (accepted) await mutate('Deleting files', () => backend.remove(location, names));
  } else if (action === 'copy' || action === 'move') {
    const move = action === 'move';
    let sourceFiles = manager.entries;
    if (filenameSearch.scan) {
      sourceFiles = undefined;
      await task(async () => { sourceFiles = await backend.list(location); }, {message: 'Reading source directory'});
      if (!sourceFiles) return;
    }
    let changed = false;
    const result = await transferPanes({dialog, backend, source: location, sourceFiles, sourceOrder: manager.order,
      selection: names, volumes: fileVolumes().filter(item => item.writable !== false && !(item.remote && (move || sourceFiles.some(e=>e.directory && names.includes(e.name))))),
      move, allowClipboard: liveMode && !move && !isRemote(location.volume), canWrite, entryRow,
      async transfer({destination, names: selectedNames, entries, reportProgress, onStart, signal}) {
        let error = '';
        const replacements = await confirmReplacements(destination, entries,
          'The selected files will replace the listed files.', message => { error = message; });
        if (!replacements) return {completed: false, attempted: false, error};
        let attempted = false;
        let completed = false;
        await task(async () => {
          attempted = true;
          changed = true;
          onStart();
          await backend.transfer(location, selectedNames, destination, move, reportProgress, replacements, signal);
          completed = true;
        }, {onError: message => { error = message; }});
        return {attempted, completed, error};
      },
      async refreshSource() {
        if (filenameSearch.scan) return backend.list(location);
        await manager.refresh();
        render();
        return manager.entries;
      },
      pathSegments: ({volume, path}) => [fileVolumes().find(item => item.id === volume)?.label ?? volume,
        ...path.map((name, index) => index === 0 ? partitionLabel(volume, name) : name)]});
    if (changed && filenameSearch.scan) await task(async () => {
      await manager.refresh();
      filterFiles(true);
    });
    if (result?.clipboard) {
      fileClipboard = {location, names: result.names};
      feedback(`${result.names.length} ${result.names.length === 1 ? 'file' : 'files'} ready to paste into a disk image.`);
      updateControls();
    }
  } else if (action === 'duplicate') {
    await task(async () => {
      try {
        await backend.duplicate(location, names, progress);
      } finally {
        await refreshActionLocation(location);
        render();
      }
    }, {message: 'Duplicating files'});
  } else if (action === 'download') {
    const controller = new AbortController();
    const {signal} = controller;
    const downloadId = liveMode && !isRemote(location.volume) ? crypto.randomUUID() : undefined;
    let received = false;
    let cancellation;
    const cancel = () => {
      controller.abort();
      if (downloadId) {
        cancellation = (async () => {
          // The cancel request may arrive before the download is registered.
          while (!received) {
            if (await backend.cancelDownload(downloadId)) break;
            await new Promise(resolve => setTimeout(resolve, 50));
          }
        })().catch(error => error);
      }
    };
    await task(async () => {
      try {
        const result = await backend.download(location, names, progress, {downloadId, signal})
          .finally(() => { received = true; });
        signal.throwIfAborted();
        const data = result.data ?? await zip(result.entries, progress, signal);
        signal.throwIfAborted();
        saveDownload(data, result.name);
      } catch (error) {
        if (!signal.aborted) throw error;
      } finally {
        const error = await cancellation;
        if (error) throw error;
      }
    }, {message: 'Preparing download', cancel});
  }
}

async function upload(files) {
  if (!files.length || dialog.active || busy || filenameSearch.scan) return;
  if (!canWrite()) {
    feedback('Select a writable volume before uploading files.', true);
    return;
  }
  const location = manager.location;
  const replacements = await confirmReplacements(location, files, 'The uploaded files will replace the listed files.');
  if (!replacements) return;
  const controller=new AbortController();
  return task(async () => {
    await backend.upload(location, files, progress, replacements,controller.signal);
    await manager.refresh();
  }, {redraw: true, message: 'Uploading files',cancel:isRemote(location.volume)?()=>controller.abort():undefined});
}

$('parent').addEventListener('click', () => {
  const {volume, path} = manager.location;
  if (path.length) changeFolder(volume, path.slice(0, -1));
});
function clearStorageListing() {
  clearFilenameSearch();
  manager.location = null;
  manager.entries = [];
  manager.selectAll(false);
  $('path').replaceChildren();
  renderEntries();
  renderVolumes();
}

function requestStorageDefault(reboot) {
  pendingStorage = {deadline: reboot ? performance.now() + usbStartupMs : 0};
  // Wait for the command to finish and defer discovery while another page is active.
  setTimeout(refreshPendingStorage, 0);
}

function refreshPendingStorage() {
  if (!pendingStorage || busy || dialog.active || viewer.open || document.hidden || $('files-page').hidden) return;
  void task(refreshStorage, {redraw: true, directory: true});
}

async function selectStorageRoot(initial) {
  const pending = pendingStorage;
  volumes = [];
  clearStorageListing();
  let first = initial;
  await openStorageRoot(async () => {
    const available = first ?? await backend.volumes();
    first = undefined;
    return available;
  }, async (id, available) => {
    volumes = available;
    renderVolumes();
    await manager.go(id, [], render);
  }, pending?.deadline);
  if (pending === pendingStorage) pendingStorage = null;
}

async function applyVolumes(available, {refresh = true} = {}) {
  if (pendingStorage || !available.some(item => item.id === manager.location?.volume)) {
    await selectStorageRoot(available);
  } else {
    volumes = available;
    renderVolumes();
    if (refresh) await manager.refresh();
  }
}

async function refreshStorage() {
  if (isRemote(manager.location?.volume)) return manager.refresh();
  if (pendingStorage || !manager.location) await selectStorageRoot();
  else if (liveMode) await applyVolumes(await backend.volumes());
  else await manager.refresh();
}

async function discoverChanges() {
  if (isRemote(manager.location?.volume)) return;
  if (busy || dialog.active || viewer.open || filenameSearch.scan?.running || $('transfer-operation')?.open || discovering || document.hidden || $('files-page').hidden) return;
  if (pendingStorage) return refreshPendingStorage();
  const location = manager.location;
  discovering = true;
  let available;
  try {
    available = await backend.volumes();
  } catch (error) {
    if (!busy && !dialog.active && !$('files-page').hidden && !document.hidden && $('error').hidden)
      feedback(error.message, true);
    return;
  } finally {
    discovering = false;
  }
  if (busy || dialog.active || viewer.open || $('transfer-operation')?.open || $('files-page').hidden || document.hidden) return;
  if (pendingStorage) return refreshPendingStorage();
  if (location !== manager.location) return;
  if (available.length !== volumes.length || available.some((item, index) =>
    item.id !== volumes[index].id || item.label !== volumes[index].label || item.writable !== volumes[index].writable ||
    JSON.stringify(item.partitions) !== JSON.stringify(volumes[index].partitions))) {
    const removed = manager.location && !available.some(item => item.id === manager.location.volume);
    await task(() => applyVolumes(available, {refresh: false}), {
      notice: removed ? 'The current storage volume was removed.' : '',
      redraw: removed
    });
  }
}

$('refresh').addEventListener('click', () => {
  const page = $('files-page');
  if (filenameSearch.scan) {
    const finish = showPageRefresh(page);
    void Promise.resolve(filterFiles(true)).finally(finish);
  } else void task(refreshStorage, {redraw: true, directory: true, refreshPage: page});
});
$('filename-search-progress').querySelector('button').addEventListener('click', () => {
  filenameSearch.cancel();
  search.focus({preventScroll: true});
});
volumeSelect.addEventListener('change', () => {
  const id = volumeSelect.value;
  if (mediaSelection) {
    const picker=mediaSelection;
    picker.computer = id === localVolume;
    picker.awaiting=picker.save && !picker.computer;
    mediaSelection.unavailable = false;
    updateMappedStoragePicker();
    if (picker.computer) return;
    if (picker.save) {
      void changeFolder(id, [],()=>{picker.awaiting=false;});
      return;
    }
  }
  void changeFolder(id, []);
});
async function chooseFavorite(choice) {
  if (busy || dialog.active) return;
  if (choice === 'add') {
    const {volume, path} = manager.location;
    if (favorites.some(item => item.volume === volume && item.path.length === path.length &&
        item.path.every((part, index) => part === path[index]))) {
      feedback('This folder is already in Favorites.');
      return;
    }
    const folder = {volume, path: [...path]};
    if (saveFavorites([...favorites, {...folder, name: favoriteLocation(folder)}])) feedback('Folder added to Favorites.');
  } else if (choice === 'manage') {
    await manageFavorites();
  } else {
    const favorite = favorites[choice];
    if (!fileVolumes().some(item => item.id === favorite.volume)) {
      feedback('This favorite’s storage volume is unavailable.', true);
      return;
    }
    await changeFolder(favorite.volume, favorite.path);
  }
}

function bindLocationMenu(menu, toggle, renderMenu) {
  menu.addEventListener('beforetoggle', event => {
    if (event.newState !== 'open') return;
    closeActions();
    renderMenu();
    const {left, bottom} = toggle.getBoundingClientRect();
    menu.style.left = left + 'px';
    menu.style.top = bottom + 4 + 'px';
  });
  menu.addEventListener('toggle', () => {
    const open = menu.matches(':popover-open');
    toggle.setAttribute('aria-expanded', String(open));
    if (!open) return;
    menu.scrollTop = 0;
    positionDropdown(menu, toggle);
    menu.querySelector('button:enabled')?.focus({preventScroll: true});
  });
  menu.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      event.preventDefault();
      menu.hidePopover();
      toggle.focus({preventScroll: true});
    } else {
      navigateMenu(event);
    }
  });
}
window.addEventListener('resize', () => {
  for (const menu of document.querySelectorAll('.action-menu:popover-open')) {
    const {left, top} = menu.getBoundingClientRect();
    positionMenu(menu, left, top);
  }
});
bindLocationMenu(favoritesMenu, favoritesToggle, renderFavorites);
bindLocationMenu(recentMenu, recentToggle, renderRecentFiles);
for (const node of query('[data-sort]')) node.addEventListener('click', () => {
  visibleManager().sort(node.dataset.sort);
  renderEntries();
});
document.querySelector('[data-action="mkdir"]').addEventListener('click', () => runAction('mkdir'));
actionsToggle.addEventListener('click', () => {
  if (actionMenu.matches(':popover-open') && menuInvoker === actionsToggle) {
    closeActions(true);
    return;
  }
  openActions(actionsToggle);
});
document.addEventListener('click', event => {
  if (event.button === 0 && !actionMenu.contains(event.target) && !actionsToggle.contains(event.target)) closeActions();
}, true);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || !actionMenu.matches(':popover-open')) return;
  event.preventDefault();
  closeActions(true);
});
actionMenu.addEventListener('contextmenu', event => event.preventDefault());
function navigateMenu(event) {
  const items = [...event.currentTarget.querySelectorAll('button:not(:disabled)')];
  const index = items.indexOf(document.activeElement);
  const {key} = event;
  if (items.length && (key === 'ArrowDown' || key === 'ArrowUp' || key === 'Home' || key === 'End')) {
    event.preventDefault();
    const next = key === 'Home' ? 0 : key === 'End' ? items.length - 1 :
      (index + (key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
    items[next].focus();
  }
}
actionMenu.addEventListener('keydown', navigateMenu);
$('upload').addEventListener('click', () => $('upload-input').click());
$('upload-input').addEventListener('change', event => {
  const files = [...event.target.files];
  event.target.value = '';
  void upload(files);
});
for (const control of [search, typeFilter]) control.addEventListener('input', () => filterFiles());

const browser = $('browser');
function openFolder(entry) {
  const {volume, path} = manager.location;
  void changeFolder(volume, [...(entry.searchPath ?? path), entry.name],
    entry.browseDnp ? () => rememberRecent({volume, path}, entry.name) : undefined);
}
function selectRow(row, event) {
  visibleManager().select(rowKey(row), filenameSearch.scan ? {} : {toggle: event.ctrlKey || event.metaKey, range: event.shiftKey});
  updateControls();
}
listing.addEventListener('click', event => {
  if (busy || dialog.active || event.target.closest('thead')) return;
  const row = event.target.closest('tr[data-name]');
  if (row) {
    row.focus({preventScroll: true});
    selectRow(row, event);
  } else {
    listing.focus({preventScroll: true});
    visibleManager().selectAll(false);
    updateControls();
  }
});
listing.addEventListener('dblclick', event => {
  if (busy || dialog.active || viewer.open || event.button !== 0 ||
      event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const row = event.target.closest('tr[data-name]');
  if (!row) return;
  const entry = visibleManager().entries.find(item => visibleManager().entryKey(item) === rowKey(row));
  if (!entry) return;
  if (mediaSelection && !entry.directory) {
    selectRow(row,event);
    mediaSelection.choose();
    return;
  }
  if (entry.browseDnp) {
    openFolder(entry);
    return;
  }
  const type = !entry.directory && diskBrowserFormats.has(formatOf(entry)) ? 'disk-with-directory' : typeOf(entry).icon;
  const action = isRemote(manager.location?.volume) ? (entry.directory?'open':'download') :
    liveMode && runnerByType[type] ? runnerByType[type] :
    liveMode && type === 'zip' ? 'browse-zip' :
    Object.hasOwn(defaultActions, type) ? defaultActions[type] : 'download';
  if (!action) return;
  if (action === 'open') {
    openFolder(entry);
    return;
  }
  selectRow(row, event);
  void runAction(action);
});
listing.addEventListener('contextmenu', event => {
  const row = event.target.closest('tr[data-name]');
  if (busy || dialog.active) return;
  if (!row) {
    const actions = availableActions().filter(action => [createDiskAction.id, 'disk-folder-paste'].includes(action.id));
    if (!actions.length) return;
    event.preventDefault();
    openActions(actionsToggle, event.clientX, event.clientY, actions);
    return;
  }
  event.preventDefault();
  if (!visibleManager().selected.has(rowKey(row))) {
    visibleManager().select(rowKey(row));
    updateControls();
  }
  row.focus({preventScroll: true});
  const rect = row.getBoundingClientRect();
  const keyboard = !event.clientX && !event.clientY;
  const actions = availableActions({rowMenu: true});
  openActions(row, keyboard ? rect.left : event.clientX, keyboard ? rect.top : event.clientY, actions);
});
document.addEventListener('contextmenu', event => {
  if (!event.defaultPrevented && !actionMenu.contains(event.target)) closeActions();
});
listing.addEventListener('scroll', () => {
  if (scrollFrame) return;
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = null;
    if (windowRows.length > virtualLimit) renderWindow(windowRows);
  });
});
listing.addEventListener('keydown', event => {
  if (busy || dialog.active) return;
  const row = event.target.closest('tr[data-name]');
  if (event.target !== listing && !row) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'v' &&
      availableActions().some(action => action.id === 'disk-folder-paste')) {
    event.preventDefault();
    void runAction('disk-folder-paste');
  } else if (event.key === 'Enter' && row) {
    event.preventDefault();
    const entry = visibleManager().entries.find(item => visibleManager().entryKey(item) === rowKey(row));
    if (entry?.directory) openFolder(entry);
    else if (mediaSelection) { selectRow(row,event); mediaSelection.choose(); }
  } else if (event.key === ' ' && row) {
    event.preventDefault();
    selectRow(row, event);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    const step = event.key === 'ArrowDown' ? 1 : -1;
    const at = row ? windowRows.findIndex(entry => visibleManager().entryKey(entry) === rowKey(row)) + step : 0;
    if (at < 0 || at >= windowRows.length) return;
    if (at < windowStart || at >= windowEnd) {
      listing.scrollTop = at * rowHeight();
      renderWindow(windowRows);
    }
    [...$('entries').rows].find(item => rowKey(item) === visibleManager().entryKey(windowRows[at]))?.focus();
  }
});
$('files-page').addEventListener('keydown', event => {
  if (busy || dialog.active || !(event.ctrlKey || event.metaKey) || event.altKey ||
      event.key.toLowerCase() !== 'a' || event.target.matches('input, textarea, [contenteditable]')) return;
  event.preventDefault();
  if (!filenameSearch.scan) manager.selectAll(true);
  updateControls();
});

function fileDrag(event) {
  return [...event.dataTransfer.types].includes('Files');
}
browser.addEventListener('dragenter', event => {
  if (!fileDrag(event)) return;
  event.preventDefault();
  dragDepth++;
  browser.classList.add('drag-over');
});
browser.addEventListener('dragover', event => {
  if (!fileDrag(event)) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = busy || dialog.active || !canWrite() ? 'none' : 'copy';
});
browser.addEventListener('dragleave', () => {
  if (dragDepth > 0) dragDepth--;
  if (!dragDepth) browser.classList.remove('drag-over');
});
browser.addEventListener('drop', event => {
  if (!fileDrag(event)) return;
  event.preventDefault();
  dragDepth = 0;
  browser.classList.remove('drag-over');
  if (busy || dialog.active || mediaSelection?.computer) return;
  if ([...event.dataTransfer.items].some(item => item.webkitGetAsEntry?.()?.isDirectory)) {
    feedback('Folder upload is unavailable. Select individual files.', true);
    return;
  }
  void upload([...event.dataTransfer.files]);
});
document.addEventListener('dragover', event => { if (fileDrag(event)) event.preventDefault(); });
document.addEventListener('drop', event => { if (fileDrag(event)) event.preventDefault(); });


const connectionPanel = $('connection-settings-panel');
const connectionForm = $('connection-settings-form');
const connectionError = $('connection-settings-error');
const connectionAddress = connectionForm.elements.address;
const connectionPort = connectionForm.elements.port;
const connect = $('connection-connect');
const returnToConnection = liveMode && runtime.connectionSettings &&
  ['#advanced-settings', '#settings'].includes(window.location.hash);
const octet = '(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])';
connectionAddress.pattern = octet + '(?:\\.' + octet + '){3}';
let savedPort;

async function loadConnectionSettings() {
  try {
    const {address, port} = await backend.request('local-settings');
    connectionAddress.value = address ?? '';
    connectionPort.value = port;
    savedPort = port;
    connect.disabled = false;
    connectionError.hidden = true;
  } catch (error) {
    presentProblem(connectionError, error.message, 'connection');
    connectionError.hidden = false;
  }
}

const searchLabel = element('label', ' Search for File:', 'ui-toolbar-label');
searchLabel.htmlFor = search.id;
const searchField = element('div', undefined, 'ui-labeled-field ui-input-frame filename-search');
clearSearch.addEventListener('click', () => {
  search.value = '';
  search.focus({preventScroll: true});
  filterFiles();
});
searchField.append(searchLabel, search, clearSearch);
$('upload').before(searchField);
document.querySelector('#browser .pathbar').append(framedSelect(typeFilter));
$('connection-detail').hidden = true;
if (liveMode) {
  hardwareStatus(null);
  setInterval(discoverChanges, 5000);
}
const initialStorage = returnToConnection ? null : task(refreshStorage, {redraw: true, directory: true});


const files = document.querySelector('[data-page="files"]');
const about = document.querySelector('.sidebar-brand');
const aboutDialog = $('about-dialog');
about.addEventListener('click', () => {
  if (busy || dialog.active || aboutDialog.open) return;
  closeActions();
  aboutDialog.showModal();
  void systemInfo.refresh();
});

const help = document.querySelector('[data-page="help"]');
const workspaceNav = query('.sidebar nav [data-page]');
const testsNav = document.querySelector('[data-page="hardware-tests"]');
const hardwareTests = liveMode ? createHardwareTests($('hardware-tests-page'), backend, dialog, saveDownload, () => nativeHttpAddress) : null;
function activateWorkspace(selected) {
  if (selected.dataset.page !== 'settings' && !$('settings-preview').hidden) {
    $('settings-preview').hidden = true;
    $('settings-index').close();
  }
  if (selected !== testsNav) hardwareTests?.stop();
  else if ($('hardware-tests-page').hidden) hardwareTests?.open();
  closeActions();
  for (const nav of workspaceNav) {
    const active = nav === selected;
    const view = $(nav.dataset.page + '-page');
    if (view) view.hidden = !active;
    if (active) nav.setAttribute('aria-current', 'page');
    else nav.removeAttribute('aria-current');
  }
}
bindHelpManual($('help-page'));
help.addEventListener('click', () => {
  if (!dialog.active && $('help-page').hidden) activateWorkspace(help);
});
files.addEventListener('click', () => {
  if ($('files-page').hidden) activateWorkspace(files);
  refreshPendingStorage();
});

if (liveMode) {
  const drives = document.querySelector('[data-page="drives"]');
  const advanced = document.querySelector('[data-page="media-utilities"]');
  const openAdvanced = mediaTools(backend, saveDownload, dialog, {
    label: id => volumes.find(v=>v.id===id)?.label ??
      ({usb2:'Internal USB',usb0:'External USB0',usb1:'External USB1',sd:'Internal SD'}[id.toLowerCase()] || id),
    valid: folder=>Boolean(folder && (folder.local || (mediaDestinationVolume(
      volumes.find(v=>v.id===folder.volume),{save:true}) && canWrite(folder.volume,folder.path)))),
    async pick(options) {
      if (options.save) {
        if (busy || dialog.active || finishMappingPick) return null;
        await task(async()=>{
          try { volumes=await backend.volumes(); }
          catch { volumes=[]; options.discoveryFailed=true; }
        },{message:'Checking storage…'});
        const found=options.start && volumes.some(v=>v.id===options.start.volume && mediaDestinationVolume(v,options));
        if (!found) options.start=null;
        options.awaiting=!options.computer;
      }
      return pickFileManagerStorage(false,options);
    },
    prepare: async (location,name) => {
      if (location.volume.toLowerCase()==='usb2') {
        const internal = volumes.find(v=>v.id.toLowerCase()==='usb2');
        if (internal) location.volume = internal.id;
      }
      if (!canWrite(location.volume,location.path)) throw Error('Choose a writable destination folder.');
      return confirmReplacements(location,[{name}],'The saved file will replace this file.',error=>{throw Error(error);});
    },
    async save(location,name,blob,approval,progress) {
      await backend.upload(location,[new File([blob],name)],progress,approval);
      if (manager.location?.volume===location.volume) {
        try { await manager.refresh(); render(); } catch { /* The upload has already completed. */ }
      }
    }
  });
  advanced.hidden = false;
  advanced.addEventListener('click', () => {
    if (busy || dialog.active || !$('media-utilities-page').hidden) return;
    activateWorkspace(advanced);
    openAdvanced();
  });
  const page = $('drives-page');
  const settings = document.querySelector('[data-page="settings"]');
  const settingsPage = $('settings-page');
  const explorer = $('settings-index');
  const preview = $('settings-preview');
  const quickSettings = $('quick-settings');
  const quickGrid = quickSettings.querySelector('.quick-controls-grid');
  const settingsActive = () => explorer.open || (settingsPage?.hidden === false && quickGrid.isConnected);
  let verifiedFastReset = '';
  const openRecovery = bindBackups($('configuration-backups'), backend, element, dialog, saveDownload, launchers('[data-backups-open]'));
  bindRecommendations($('setting-recommendations'), backend, element, dialog, openRecovery, launchers('[data-advice]'), {
    available: () => quickControls?.canManage(), open: () => quickControls.manageProfiles(),
  });
  bindGuidedSetup($('guided-setup'), [$('preview-guided')], backend, element, () => nativeHttpAddress);
  const workshopNav = document.querySelector('[data-page="basic-workshop"]');
  const workshopPage = $('basic-workshop-page');
  function showWorkshop() {
    if (busy || dialog.active || !workshopPage.hidden) return;
    activateWorkspace(workshopNav);
  }
  testsNav.hidden = false;
  testsNav.addEventListener('click', () => {
    if (!busy && !dialog.active) activateWorkspace(testsNav);
  });
  workshopNav.hidden = false;
  workshopNav.addEventListener('click', showWorkshop);
  const cartridgePanel = $('cartridge-expansion-panel');
  const commandInterface = createBinarySettingPanel({
    settingsActive, panel: $('command-interface-panel'), showActivity,
    confirmationText: value => `Command Interface ${value}`,
    read: () => backend.request('command-interface-status'),
    write: (value, expected) => backend.request('command-interface-change', {value, expected})
  });
  const audioField = 'Map Ultimate Audio $DF20-DFFF';
  const audio = createBinarySettingPanel({
    settingsActive, panel: $('ultimate-audio-panel'), showActivity,
    confirmationText: value => `Audio Mapping ${value}`,
    async read() {
      const {fields} = await backend.request('configurations-read', {group: 'cartridge'});
      const setting = fields[audioField];
      return setting?.values?.includes('Enabled') && setting.values.includes('Disabled') ? setting.current : null;
    },
    async write(value, expected) {
      const {fields} = await backend.request('configurations-save', {
        group: 'cartridge', values: {[audioField]: value}, expected: {[audioField]: expected},
        ...(explorer.open ? {sessionOnly:true} : {})
      });
      return fields[audioField].current;
    }
  });
  connectionPanel.hidden = !runtime.connectionSettings;
  const groups = editorGroups.filter(group => group.key !== 'reu' || runtime.reuManagement);
  const editors = createConfigurations({
    groups, drivePage: page, overlay: editorDialog, backend, dialog, element, framedSelect, showActivity,
    refreshJoystick: () => joystick.refresh({background: true}),
    refreshTurbo: () => quickTurbo.refresh({background: true}),
    panels: {
      reu: {element: $('reu-page'), refreshButton: $('reu-page').querySelector('.drive-refresh'), open: () => reuPanel.refresh()},
      rom: {element: $('rom-selection-panel'), refreshButton: $('refresh-rom-list'), open: loadRomSettings, focusField: focusRomField},
      cartridge: {element: cartridgePanel, refreshButton: $('cartridge-refresh'),
        open: () => Promise.all([audio.refresh(), commandInterface.refresh()])},
      manager: {element: $('manager-settings-panel'), open: field => {
        connectionPanel.hidden = !runtime.connectionSettings || field === 'colors';
        $('screen-colors').hidden = field === 'connection';
        $('manager-settings-title').textContent = field ? 'Manager Preferences' : '64U Manager Settings';
        if (runtime.connectionSettings && savedPort === undefined) return loadConnectionSettings();
      }}
    }
  });
  const printerNav = document.querySelector('[data-page="printer"]');
  const printerPage = $('printer-page');
  printerNav.hidden = false;
  printerNav.addEventListener('click', () => {
    if (busy || dialog.active || !printerPage.hidden) return;
    activateWorkspace(printerNav);
    const field=printerPage.dataset.indexField;
    delete printerPage.dataset.indexField;
    void printer.refresh().then(()=>{
      if (!field || printerPage.hidden) return;
      const target=field==='output' ? $('printer-prefix') :
        printerPage.querySelector('[data-printer-field="'+CSS.escape(field)+'"] :is(input,select,button)');
      target?.focus();
    });
  });
  const reuPage = $('reu-page');
  const reuPanel = createReuPanel({page: reuPage, backend, showActivity});
  const mappingPicker = element('footer', undefined, 'mapping-picker');
  mappingPicker.setAttribute('aria-label', 'Virtual Hard Drive storage selection');
  mappingPicker.hidden = true;
  $('browser').append(mappingPicker);
  const mappingSummary = element('p', undefined, 'mapping-picker-summary');
  mappingSummary.setAttribute('aria-live', 'polite');
  let finishMappingPick;
  let pickingProgram = false;
  function mappingSelection() {
    const {location} = manager;
    if (!location) return {};
    const eligible = ({volume, path}) => /^(?:sd|temp|usb[0-2])$/i.test(volume) && canWrite(volume, path);
    const {entries, names, location: selectedLocation} = selectionContext();
    const [entry] = entries;
    const displayPath = '/' + [location.volume, ...location.path].join('/');
    const folder = eligible(location) ? {location, displayPath} : undefined;
    const dnp = names.length === 1 && entry && !entry.directory && formatOf(entry) === 'dnp' && eligible(selectedLocation)
      ? {location: selectedLocation, name: entry.name,
        displayPath: '/' + [selectedLocation.volume, ...selectedLocation.path, entry.name].join('/')}
      : undefined;
    return {folder, dnp, displayPath};
  }
  const useFolder = button('Use This Folder', () => {
    const {folder} = mappingSelection();
    if (folder) finishMappingPick?.(folder);
  });
  const useDnp = button('Use Selected DNP', () => {
    const {dnp} = mappingSelection();
    if (dnp) finishMappingPick?.(dnp);
  });
  function selectedProgram() {
    const {entries, names, location} = selectionContext();
    const [entry] = entries;
    if (names.length === 1 && entry && !entry.directory && /\.prg$/iu.test(entry.name))
      return {location, name: entry.name, size: entry.size};
  }
  const openProgram = button('Open Selected PRG', () => {
    const selection = selectedProgram();
    if (selection) finishMappingPick?.(selection);
  });
  function selectedMedia() {
    if (!mediaSelection || busy || mediaSelection.awaiting) return;
    if (mediaSelection.computer) return {local:true};
    if (!manager.location) return;
    if (mediaSelection.save) {
      const volume=volumes.find(item=>item.id===manager.location.volume);
      if (volume && mediaDestinationVolume(volume,mediaSelection) && canWrite() && !filenameSearch.scan)
        return {location:{volume:manager.location.volume,path:[...manager.location.path]}};
      return;
    }
    const {location,entries,names} = selectionContext();
    if (names.length===1 && entries[0] && !entries[0].directory &&
        mediaSelection.extension.split(',').some(ext=>entries[0].name.toLowerCase().endsWith('.'+ext)))
      return {location,name:entries[0].name,size:entries[0].size};
  }
  const computerNote = element('p', '', 'mapping-computer-note');
  computerNote.hidden = true;
  browser.append(computerNote);
  const useMedia = button('Open File',()=>{
    const chosen = selectedMedia();
    if (!chosen) return;
    if (chosen.local && !mediaSelection.save) {
      // Stay in the picker if the native chooser is cancelled.
      const picker = mediaSelection;
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.' + picker.extension.split(',').join(',.');
      input.onchange = () => {
        if (mediaSelection === picker && picker.computer && input.files.length)
          finishMappingPick?.({local:true,file:input.files[0]});
      };
      input.click();
      return;
    }
    finishMappingPick?.(chosen);
  });
  const mappingActions = element('div', undefined, 'mapping-picker-actions');
  mappingActions.append(useFolder, useDnp, openProgram, useMedia, button('Cancel', () => finishMappingPick?.(null)));
  mappingPicker.append(mappingSummary, mappingActions);
  updateMappedStoragePicker = () => {
    if (mappingPicker.hidden) return;
    useMedia.hidden = !mediaSelection;
    useFolder.hidden = useDnp.hidden = pickingProgram || Boolean(mediaSelection);
    if (mediaSelection) {
      openProgram.hidden = true;
      const {save, computer, unavailable, awaiting} = mediaSelection;
      browser.classList.toggle('mapping-computer',Boolean(computer || awaiting));
      computerNote.hidden = !computer && !awaiting;
      if (awaiting) computerNote.textContent = mediaSelection.discoveryFailed && !volumes.length
        ? 'Could not check C64U storage. Check the connection or cancel and try again.'
        : volumeSelect.options.length>1 ? 'Choose a storage location above.' : 'No writable storage is available. Connect a device and try again.';
      if (computer) computerNote.textContent = save
        ? 'Save Here selects Local PC. Your browser handles the download when you run the utility.'
        : 'Choose Open File to browse for a '+mediaSelection.extension.toUpperCase()+' file on the local PC.';
      useMedia.textContent = save ? 'Save Here' : 'Open File';
      const choice = selectedMedia();
      useMedia.disabled = !choice;
      const location = choice?.location || manager.location;
      const path = location && [volumes.find(v=>v.id===location.volume)?.label || location.volume,
        ...location.path, ...(choice?.name ? [choice.name] : [])].join(' / ');
      mappingSummary.textContent = awaiting ? 'Choose a storage location' : computer ? 'Local PC' :
        (unavailable ? 'Saved device unavailable. ' : '') + (path || 'Choose a storage location');
      mappingSummary.title = mappingSummary.textContent;
      return;
    }
    openProgram.hidden = !pickingProgram;
    if (pickingProgram) {
      const selected = selectedProgram();
      openProgram.disabled = busy || !selected;
      mappingSummary.textContent = mappingSummary.title = selected?.name ?? 'Select a PRG file';
      return;
    }
    const {folder, dnp, displayPath} = mappingSelection();
    useFolder.disabled = busy || !folder;
    useDnp.disabled = busy || !dnp;
    const summary = 'Virtual Hard Drive: ' + formatStoragePath(dnp?.displayPath ?? displayPath ?? 'Select a storage volume');
    if (mappingSummary.textContent !== summary) mappingSummary.textContent = summary;
    mappingSummary.title = summary;
  };
  function pickFileManagerStorage(program = false, media = null) {
    if (finishMappingPick || busy || dialog.active) return Promise.resolve(null);
    storagePickerActive=true;
    if (isRemote(manager.location?.volume)) clearStorageListing();
    renderVolumes();
    updateControls();
    mediaSelection = media;
    if (media) media.choose = () => useMedia.click();
    return new Promise(resolve => {
      pickingProgram = program;
      const filesPage = $('files-page');
      const heading = $('title');
      const originalTitle = heading.textContent;
      const inline=$('settings-index').open && !program && !media;
      let pickerWindow;
      const observer = new MutationObserver(() => {
        if (filesPage.hidden) complete(null, false);
      });
      function complete(selection, returnToTool = true) {
        observer.disconnect();
        finishMappingPick = undefined;
        mappingPicker.hidden = true;
        heading.textContent = originalTitle;
        mediaSelection = null;
        storagePickerActive=false;
        renderVolumes();
        updateControls();
        if (media) {
          browser.classList.remove('mapping-computer');
          computerNote.hidden = true;
          renderVolumes();
          if (manager.location) renderEntries();
          updateControls();
        }
        if (inline) {
          filesPage.hidden=true;
          pickerWindow?.close();
        } else if (returnToTool) media ? activateWorkspace(advanced) : program ? showWorkshop() : showDrives(false);
        resolve(selection);
      }
      finishMappingPick = complete;
      if (inline) {
        filesPage.hidden=false;
        pickerWindow=explorerWindow(filesPage,'Choose Partition',()=>finishMappingPick?.(null));
        refreshPendingStorage();
      } else files.click();
      if (filesPage.hidden) {
        complete(null, false);
        return;
      }
      observer.observe(filesPage, {attributes: true, attributeFilter: ['hidden']});
      if (!manager.location && !media && volumes.length) void changeFolder(volumes[0].id,[]);
      if (media) {
        renderVolumes();
        clearFilenameSearch();
        manager.filter('','');
        search.value='';
        if (manager.location) render();
        const start = media.start && volumes.find(v=>v.id.toLowerCase()===media.start.volume.toLowerCase());
        if (start && !media.computer) void changeFolder(start.id,media.start.path,()=>{media.awaiting=false;});
        else if (!start && media.start) media.unavailable = true;
      }
      heading.textContent = media ? (media.save ? 'Choose Destination' : 'Choose '+media.extension.toUpperCase()+' File') : program ? 'Select a BASIC PRG' : 'Select Virtual Hard Drive Storage';
      mappingPicker.setAttribute('aria-label', heading.textContent);
      mappingPicker.classList.toggle("media-picker", Boolean(media));
      mappingPicker.hidden = false;
      updateMappedStoragePicker();
      if (media) { updateControls(); volumeSelect.focus(); }
      else mappingPicker.querySelector('button:not([hidden]):not(:disabled)')?.focus();
    });
  }
  drivePanel = createDrivePanel({page, backend, dialog, element, button, label: labelField, framedSelect, entryRow, showActivity, showPageRefresh, rememberRecent,
    resetButton: document.querySelector('.drive-reset'), rebootButton: document.querySelector('.drive-reboot'),
    canControlMachine: () => !busy && !viewer.open,
    pickMappedStorage: pickFileManagerStorage, openDriveOptions: editors.openDriveOptions, refreshCommandInterface: commandInterface.refresh,
    refreshMappedStorage: async () => applyVolumes(await backend.volumes(), {refresh: false})});
  async function createDriveImage(drive) {
    await applyVolumes(await backend.volumes(),{refresh:false});
    const writable=volumes.filter(v=>v.writable);
    if (!writable.length) throw Error('Connect writable C64U storage first.');
    const start=writable.some(v=>v.id===manager.location?.volume)?manager.location:{volume:writable[0].id,path:[]};
    const values=await blankDiskDialog(start,drive);
    if (!values) return;
    const {destination:location,format,label,diskId}=values;
    const name=values.name.replace(/\.(d64|d71|d81)$/i,'')+'.'+format;
    const finish=showActivity('Creating disk image');
    try {
      await backend.disk('disk-create',location,name,{format,label,diskId});
      if (manager.location?.volume===location.volume && JSON.stringify(manager.location.path)===JSON.stringify(location.path)) {
        await manager.refresh();
        render();
      }
      return {drive:drive.id,location,name,expectedType:drive.type,expectedImage:'',mountMode:'readwrite'};
    } finally {finish();}
  }
  async function runExplorerAction(item) {
    if (busy || dialog.active || viewer.open) throw Error('Wait for the current operation to finish.');
    if (item.action==='flash') {
      if (!await dialog.show({title:'Save all pending settings to flash?',
        note:'This permanently saves every pending change on the C64U, including changes made outside Manager. Review your settings first.',
        accept:'Save to Flash',focusCancel:true,destructive:true,panelChrome:true})) return;
      const finish=showActivity('Backing up and saving settings');
      let count;
      try {count=await backend.request('menu-save-flash',{confirmed:true});}
      finally {finish();}
      await dialog.show({title:'Save to Flash',note:count?'Settings saved in '+count+' categories.':'No changes were waiting to be saved.',
        dismissOnly:true,accept:'Close',panelChrome:true});
      return;
    }
    if (item.action==='memory') {
      const data=await backend.request('machine-snapshot');
      const bytes=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
      if (bytes.length!==65536) throw Error('The memory copy was incomplete. No file was saved.');
      saveDownload(new Blob([bytes],{type:'application/octet-stream'}),'C64-memory.bin');
      return;
    }
    if (item.action==='stream') {
      const address=Object.assign(element('input'),{value:item.target || '',required:true,placeholder:'Address or address:port'});
      const stop=element('button','Stop Stream','ui-action-button');
      stop.type='submit';
      stop.value='stop';
      stop.formNoValidate=true;
      const operation=await dialog.show({title:item.label,fields:[labelField('Send to',address)],
        note:'Start sends data to this address. Stop ends the current stream. Only send to a receiver you trust.'+
          (item.stream==='audio'?'':' Video and debug streams share the same hardware.'),
        alternate:stop,accept:'Start Stream',focusCancel:true,panelChrome:true,
        value:choice=>choice==='stop'?'stop':'start'});
      if (!operation) return;
      const destination=address.value.trim();
      if (operation==='start' && !await dialog.show({title:'Start '+item.label+'?',note:'Send '+item.label+' to '+destination+' until stopped?',
        accept:'Start Stream',focusCancel:true,panelChrome:true})) return;
      await backend.request('menu-stream',{kind:item.stream,operation,destination,confirmed:true});
      return;
    }
    if (item.action==='poweroff') {
      if (await dialog.show({title:'Power off the C64U?',note:'Save your work first. You will need to turn the C64U on again at the computer.',
        destructive:true,focusCancel:true,accept:'Power Off',panelChrome:true})) {
        await backend.request('machine-poweroff',{confirmed:true});
      }
      return;
    }
    if (item.action==='printer') {
      await printer.setPower(item.on);
      return;
    }
    return drivePanel.menuAction(item,createDriveImage);
  }
  // Borrow the real controls so validation, confirmations and event handlers stay shared.
  function explorerWindow(content,title,onClose) {
    const host=element('dialog',undefined,'ui-dialog--main ui-dialog--panel explorer-window');
    const marker=document.createComment('Manager control');
    const header=element('header',undefined,'ui-dialog-panel-header');
    const close=button('Close',()=>host.close());
    close.className='ui-action-button';
    header.append(element('h2',title),close);
    host.setAttribute('aria-label',title);
    content.replaceWith(marker);
    host.append(header,content);
    document.body.append(host);
    host.onclose=()=>{
      marker.replaceWith(content);
      host.remove();
      onClose();
    };
    host.showModal();
    return host;
  }
  async function editPanel(group,field) {
    const printing=group==='printer';
    if (printing) await printer.refresh({background:true});
    else await videoMode.refresh({background:true});
    const content=printing?$('printer-settings-fields').closest('section'):$('video-mode-panel');
    if (!printing && (content.hidden || !content.querySelector('[data-quick-choice][aria-pressed=true]:enabled') ||
        content.querySelector('[role=alert]')?.textContent)) {
      throw Error('Manager could not confirm the video mode. Choose Refresh or check Video on the C64U.');
    }
    await new Promise(resolve=>{
      const submit=printing && content.querySelector('#printer-prefix-form button');
      const prior=submit && submit.textContent;
      if (submit) submit.textContent='Apply';
      const host=explorerWindow(content,printing?'Printer':'Video',()=>{
        if (submit) {
          submit.textContent=prior;
          void printer.refresh({background:true});
        }
        resolve();
      });
      if (submit) host.querySelector('header button').textContent='Cancel';
      content.querySelector(printing?(field==='output'?'#printer-prefix':
        '[data-printer-field="'+field+'"] :is(button,select,input)'):'[data-quick-choice][aria-pressed=true]')?.focus();
    });
  }
  const openExplorer = bindExplorer(backend,dialog,async (drive,key) => {
    if (!await drivePanel.refresh()) return;
    const card = page.querySelector('[data-drive="'+drive+'"]');
    const expected=drivePanel.snapshot(drive);
    if (!expected) throw Error('This drive is no longer assigned. Choose Refresh.');
    if (['Drive Bus ID','Soft Drive Bus ID'].includes(key)) return drivePanel.chooseNumber(expected);
    const power=['Drive','IEC Drive'].includes(key);
    if (!power && key !== 'Drive Type') return drivePanel.configure(expected, undefined, key);
    const selector=power?'.drive-toggle':'.drive-type-picker select';
    const control=card?.querySelector(selector);
    if (!control || control.disabled) throw Error('Drive control unavailable.');
    const input=control.cloneNode(true);
    input.value=control.value;
    const field=power?element('p','Turn this drive '+(control.textContent==='ON'?'off':'on')+'?'):labelField(key,framedSelect(input));
    if (!await dialog.show({title:control.getAttribute('aria-label') || key,fields:[field],
        accept:power?(control.textContent==='ON'?'Turn Off':'Turn On'):'Apply',focusCancel:true,panelChrome:true})) return;
    return drivePanel.menuAction({action:power?'power':'type',drive:expected,
      on:control.textContent!=='ON',model:input.value},createDriveImage);
  },runExplorerAction,editPanel,{
    editors, id: $, fastReset: () => verifiedFastReset,
    prepare: () => Promise.all([videoMode.refresh({background:true}), refreshRom({background:true})]),
  });
  createBasicWorkshop({page: workshopPage, dialog, backend, showActivity,
    pickProgram: () => pickFileManagerStorage(true),
    async saveProgram(file, suggestedName, prg) {
      let target = file;
      if (!target || !canWrite(target.location.volume, target.location.path)) {
        const candidates = (await backend.volumes()).filter(volume => volume.writable !== false && volume.id !== virtualDrive);
        const location = await folderChooser(file?.location ?? manager.location, candidates, {title: 'Choose Destination Folder'});
        if (!location) return;
        const field = Object.assign(element('input'), {required: true, value: suggestedName || 'Untitled.prg'});
        const name = await dialog.show({
          title: 'Save BASIC Program As', accept: 'Save', fields: [labelField('Filename', field)],
          value: () => field.value.trim()
        });
        if (!name) return;
        target = {location, name: /\.prg$/iu.test(name) ? name : name + '.prg'};
      }
      const replacements = await confirmReplacements(target.location, [{name: target.name}],
        'The saved BASIC program will replace the listed file.', error => { throw new Error(error); });
      if (!replacements) return;
      await backend.request('basic-workshop-save', {...target, bytes: Array.from(prg), replacement: replacements[target.name]});
      try {
        await manager.refresh();
        render();
      } catch (error) {
        feedback('The program was saved. File Manager could not refresh: ' + error.message, true);
      }
      return target;
    }
  });
  const romModels = ['1541', '1571', '1581'];
  const systemRomSlots = [
    ['kernal', 'KERNAL ROM', factoryRomAliases['Kernal ROM']],
    ['basic', 'BASIC ROM', factoryRomAliases['Basic ROM']],
    ['character', 'Character ROM', factoryRomAliases['Char ROM']],
  ];
  const romPanels = new Map();
  let romReading;
  let romSwitching = false;
  let romSelections;
  let activeRomMode;
  function updateRomActivation() {
    for (const [mode, {activate}] of romPanels) {
      const active = mode === activeRomMode;
      activate.classList.toggle('ui-confirmed-button', active);
      activate.firstElementChild.textContent = active ? 'Active ROM Set' : 'Use This ROM Set';
      activate.disabled = active || romSwitching || romListLoading || !romSelections?.[mode];
    }
  }
  function showRomState(result) {
    if (result?.selections) romSelections = result.selections;
    activeRomMode = result?.mode;
    verifiedFastReset = result?.fastReset ?? '';
    updateRomActivation();
  }
  async function refreshRom({background = false} = {}) {
    if (romReading) return romReading;
    if (romSwitching || busy || dialog.active || viewer.open || document.hidden ||
        (!settingsActive() && !background)) return;
    if ($('connection').dataset.state !== 'online') {
      romSelections = undefined;
      showRomState();
      return;
    }
    romReading = backend.request('rom-status').then(showRomState,()=>showRomState())
      .finally(()=>{romReading=undefined;});
    return romReading;
  }
  refreshLoadedConfig = async changes => {
    const u64 = changes['U64 Specific Settings'];
    const c64 = changes['C64 and Cartridge Settings'];
    const drivesChanged = changes['Drive A Settings'] || changes['Drive B Settings'];
    const softIec = changes['SoftIEC Drive Settings'];
    await Promise.all([
      u64?.includes('Joystick Swapper') && joystick.refresh({background: true}),
      u64?.includes('System Mode') && videoMode.refresh({background: true}),
      u64?.some(key => key === 'Turbo Control' || key === 'CPU Speed') && quickTurbo.refresh({background: true}),
      c64?.some(key => key === 'RAM Expansion Unit' || key === 'REU Size') && reuPanel.refresh(),
      (Object.keys(factoryRomAliases).some(field=>c64?.includes(field)) || drivesChanged) && refreshRom({background: true}),
      (softIec || drivesChanged) && drivePanel.refresh(),
      changes['Printer Settings'] && printer.refresh({background: true})
    ]);
    if (softIec) await task(refreshStorage, {redraw: true, refreshPage: $('files-page')});
  };
  function setRomSaved(button, saved = false) {
    button.textContent = saved ? 'SAVED' : 'Save';
    button.classList.toggle('ui-confirmed-button', saved);
  }
  function renderRomSelection(mode, selection, options) {
    const {system, drives, save} = romPanels.get(mode);
    if (systemRomSlots.some(([slot]) => system[slot].value !== selection[slot])
        || romModels.some(model => drives[model].value !== selection.drives[model])) {
      setRomSaved(save);
    }
    function fill(select, values, current, factoryName = '') {
      select.replaceChildren(...values.map(value => new Option(value || factoryName, value)));
      if (!values.includes(current)) select.add(new Option(`${current} (unavailable)`, current));
      select.value = current;
      if (!values.includes(current)) select.selectedOptions[0].disabled = true;
    }
    for (const [slot, , factoryName] of systemRomSlots) fill(system[slot], options[slot], selection[slot], factoryName);
    for (const model of romModels) fill(drives[model], options.drives[model], selection.drives[model]);
    for (const control of [...Object.values(system), ...Object.values(drives)]) {
      control.title = control.selectedOptions[0]?.text ?? '';
    }
    save.disabled = false;
  }
  const romListTools = $('rom-list-tools');
  let romListLoading = false;
  function readRomForm(mode) {
    const {system, drives} = romPanels.get(mode);
    return {...Object.fromEntries(systemRomSlots.map(([slot]) => [slot, system[slot].value])),
      drives: Object.fromEntries(romModels.map(model => [model, drives[model].value]))};
  }
  function focusRomField(slot) {
    if (!romSelections) return;
    const current=romPanels.get(activeRomMode);
    const field=panel=>panel.system[slot] ?? panel.drives[slot];
    if (current && field(current)) {
      field(current).focus();
      return;
    }
    // A custom setup need not match either saved set. Leave both sets intact.
    const hint=$('rom-set-hint');
    hint.textContent='No active ROM set was confirmed. Choose the highlighted selector in the set you want to edit.';
    for (const panel of romPanels.values()) field(panel)?.closest('label').classList.add('rom-target');
    hint.focus();
  }
  let romDraftAddress;
  async function loadRomSettings(preserveEdits = false) {
    if (romListLoading) return;
    romListLoading = true;
    $('rom-set-hint').textContent='Load Custom ROMs via the menu on the C64U to register them.';
    for (const target of editorDialog.querySelectorAll('.rom-target')) target.classList.remove('rom-target');
    updateRomActivation();
    const drafts = {};
    for (const [mode, {save, status}] of romPanels) {
      if (preserveEdits && romDraftAddress===nativeHttpAddress && !save.disabled && save.dataset.dirty)
        drafts[mode] = readRomForm(mode);
      save.disabled = true;
      status.textContent = '';
    }
    try {
      const {selections, options} = await backend.request('rom-selection');
      romSelections = selections;
      romDraftAddress=nativeHttpAddress;
      for (const [mode, selection] of Object.entries(selections)) {
        renderRomSelection(mode, drafts[mode] ?? selection, options);
        if (!drafts[mode]) delete romPanels.get(mode).save.dataset.dirty;
      }
    } catch (error) {
      romSelections = undefined;
      for (const {status} of romPanels.values()) {
        presentProblem(status, error.message, 'rom');
        status.dataset.error = 'true';
      }
    } finally {
      try {if (romSelections) await refreshRom();}
      finally {
        romListLoading = false;
        updateRomActivation();
      }
    }
  }
  romListTools.hidden = false;
  for (const section of editorDialog.querySelectorAll('.rom-settings')) {
    const mode = section.dataset.romSet;
    const form = section.querySelector('form');
    const save = section.querySelector('button[type="submit"]');
    const activate = section.querySelector('.activate-rom-set');
    const fields = form.querySelector('.rom-fields');
    const status = element('p', undefined, 'rom-settings-status');
    status.setAttribute('role', 'status');
    const system = Object.fromEntries(systemRomSlots.map(([slot]) => [slot, element('select')]));
    const drives = Object.fromEntries(romModels.map(model => [model, element('select')]));
    for (const [name, control] of [...systemRomSlots.map(([slot, label]) => [label, system[slot]]), ...romModels.map(model => [model + ' ROM', drives[model]])]) {
      const label = element('label', undefined, 'ui-labeled-field ui-input-frame');
      label.append(element('span', name), framedSelect(control));
      fields.append(label);
    }
    let editRevision = 0;
    for (const select of [...Object.values(system), ...Object.values(drives)]) {
      select.addEventListener('change', () => {
        select.title = select.selectedOptions[0]?.text ?? '';
        editRevision++;
        save.dataset.dirty='true';
        setRomSaved(save);
      });
    }
    form.append(status);
    romPanels.set(mode, {system, drives, save, activate, status});
    activate.addEventListener('click', () => void activateRomSet(mode));
    section.hidden = false;
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (save.disabled || busy || romSwitching) return;
      save.disabled = true;
      setRomSaved(save);
      status.textContent = '';
      const submittedRevision = editRevision;
      try {
        const selection = readRomForm(mode);
        const {selections, options} = await backend.request('rom-selection', {mode, selection});
        romSelections = selections;
        updateRomActivation();
        const unchanged = editRevision === submittedRevision;
        renderRomSelection(mode, unchanged ? selections[mode] : readRomForm(mode), options);
        if (unchanged) delete save.dataset.dirty;
        setRomSaved(save, unchanged);
        void refreshRom();
      } catch (error) {
        presentProblem(status, error.message, 'rom');
        status.dataset.error = 'true';
      } finally {
        save.disabled = false;
      }
    });
  }
  const romProgress = $('rom-activation-progress');
  romProgress.addEventListener('cancel', event => event.preventDefault());
  async function activateRomSet(mode) {
    if (mode === activeRomMode || busy || dialog.active || viewer.open || romReading || romSwitching || romListLoading) return;
    const selection = romSelections?.[mode];
    if (!selection) return;
    const confirmation = dialog.show({
      title: 'Use ' + selection.name + '?',
      note: 'This applies the saved ROM set and restarts the C64. Eject all virtual floppy disks before proceeding.',
      accept: 'Activate & Reboot', acceptClass: 'rom-confirmation', destructive: true
    });
    const {height} = dialog.dialog.getBoundingClientRect();
    if (!await confirmation) return;
    romProgress.style.height = height + 'px';
    romProgress.showModal();
    const {status} = romPanels.get(mode);
    status.textContent = '';
    romSwitching = true;
    updateRomActivation();
    try {
      await task(async () => {
        showRomState(await backend.request('rom-switch', {mode, selection, confirmed: true}));
      }, {
        onError: message => {
          presentProblem(status, message, 'rom');
          status.dataset.error = 'true';
        }
      });
    } finally {
      romSwitching = false;
      updateRomActivation();
      try {
        await refreshRom();
      } finally {
        romProgress.close();
      }
      if (!page.hidden) void drivePanel.refresh();
    }
  }
  setInterval(refreshRom, 5000);
  drives.hidden = false;
  settings.hidden = false;
  function showDrives(refresh = true) {
    if (busy || dialog.active || !page.hidden) return;
    activateWorkspace(drives);
    if (refresh) void drivePanel.refresh();
  }
  drives.addEventListener('click', () => showDrives());
  function showExplorerPage() {
    if (!settingsPage?.isConnected) return openExplorer();
    if (busy || dialog.active || explorer.open) return;
    quickSettings.hidden = true;
    settingsPage.append(preview);
    preview.hidden = false;
    settingsPage.setAttribute('aria-labelledby','preview-title');
    $('explorer-workspace').append(explorer);
    activateWorkspace(settings);
    openExplorer();
  }
  explorer.addEventListener('close', () => {
    if (explorer.open || !explorer.closest('#explorer-workspace')) return;
    document.body.append(explorer);
    if (!preview.hidden) {
      preview.hidden = true;
      showSettings();
      $('open-index').focus({preventScroll:true});
    }
  });
  $('preview-connection').hidden = !runtime.connectionSettings;
  $('preview-connection').onclick = () => editors.open('manager','connection');
  $('preview-colors').onclick = () => editors.open('manager','colors');
  $('preview-rom').onclick = event => editors.open('rom', undefined, event.currentTarget);
  $('open-index').onclick = showExplorerPage;
  function backToSettings() {
    if (!explorer.inert && !explorer.hasAttribute('aria-busy')) explorer.close();
  }
  $('back-to-settings').onclick = backToSettings;
  function showSettings() {
    if (!settingsPage?.isConnected) return openExplorer();
    settingsPage.setAttribute('aria-labelledby','settings-title');
    settingsPage.append(quickSettings);
    quickSettings.hidden = false;
    activateWorkspace(settings);
    void quickControls.refreshProfiles();
    void joystick.refresh();
    void videoMode.refresh();
    void quickTurbo.refresh();
  }

  function refreshConfigurationControls() {
    if (!settingsActive()) return;
    void joystick.refresh({background: true});
    void videoMode.refresh({background: true});
    void quickTurbo.refresh({background: true});
  }
  $('setting-recommendations').addEventListener('configuration-changed',refreshConfigurationControls);
  $('configuration-backups').addEventListener('configuration-restored',refreshConfigurationControls);
  const profilesPanel = $('configuration-profiles');
  const profileEditor = bindProfilePanel({
    panel: profilesPanel, backend, dialog, element, framedSelect, bindLocationMenu, locationMenuItem, saveDownload, showActivity,
    onLockChange: () => void quickControls.refreshProfiles(),
    onRestore: () => {
      refreshConfigurationControls();
      document.querySelector('[data-advice=guided]').dispatchEvent(new Event('advice-applied'));
    },
  });
  quickControls = createQuickControls({page: quickGrid, backend, dialog, profileEditor,
    machineActions: drivePanel.machineActions});
  profilesPanel.addEventListener('close', () => void quickControls.refreshProfiles());
  settings.addEventListener('click', () => {
    if (busy || dialog.active) return;
    if (explorer.open) return backToSettings();
    if (!settingsActive()) showSettings();
  });

  retryConnection=checkConnection;
  async function checkConnection() {
    hardwareStatus(null);
    pendingStorage = null;
    await task(() => selectStorageRoot(), {
      redraw: true,
      directory: true,
      onError: message => {
        presentProblem(connectionError, message, 'connection', null, checkConnection);
        connectionError.hidden = false;
      }
    });
    await refreshRom();
    if (!cartridgePanel.hidden) void commandInterface.refresh();
    if (!$("rom-selection-panel").hidden) void loadRomSettings();
    if (!runtime.reuManagement) return;
    if ($('connection').dataset.state !== 'online') reuPanel.clear();
    else if (!reuPage.hidden) void reuPanel.refresh();
  }

  const findDevice = $('connection-find');
  findDevice.onclick = async () => {
    if (busy || findDevice.disabled || connect.disabled) return;
    findDevice.disabled = connect.disabled = true;
    connectionError.hidden = true;
    try {
      const devices = await backend.request('device-ident', {}, undefined, AbortSignal.timeout(5000));
      if (!connectionPanel.getClientRects().length) return;
      if (!devices.length) {
        await dialog.show({title:'Find C64U',dismissOnly:true,accept:'Close',
          note:'No reply received. Discovery may be switched off or blocked by the network. You can still enter the C64U IP address and select Connect.'});
        return;
      }
      const select = element('select');
      const address = element('select');
      const details = element('p');
      devices.forEach((d,i)=>select.add(new Option([d.product,d.hostname].filter(Boolean).join(' · '),i)));
      function describe() {
        const d=devices[select.selectedIndex];
        address.replaceChildren(...d.addresses.map(ip=>new Option(ip,ip)));
        if (d.addresses.includes(connectionAddress.value)) address.value=connectionAddress.value;
        details.textContent = [['Firmware',d.firmware_version],['FPGA',d.fpga_version],['Core',d.core_version],['ID',d.unique_id]]
          .filter(([,value])=>value).map(([key,value])=>key+' '+value)
          .concat(d.password_protected ? ['Password protected'] : []).join(' · ');
      }
      select.onchange = describe;
      describe();
      const choice=await dialog.show({title:'Find C64U',accept:'Use Address',
        fields:[labelField('Device',framedSelect(select)),details,labelField('Address',framedSelect(address))],
        note:'Choose your C64U. Select Connect afterward to use this address.',value:()=>address.value});
      if (choice) connectionAddress.value=choice;
    } catch (error) {
      connectionError.textContent = error.message+' You can also enter the IP address manually.';
      connectionError.hidden=false;
    } finally {
      findDevice.disabled = connect.disabled = false;
    }
  };

  connectionForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (connect.disabled || busy) return;
    connect.disabled = true;
    connectionError.hidden = true;
    let redirecting = false;
    try {
      const saved = await backend.request('local-settings', {
        address: connectionAddress.value, port: connectionPort.valueAsNumber
      });
      if (saved.port !== savedPort) {
        window.location.replace(`http://${window.location.hostname}:${saved.port}/#${explorer.open ? "explorer" : "settings"}`);
        redirecting = true;
        return;
      }
      connectionAddress.value = saved.address;
      connectionPort.value = saved.port;
      await checkConnection();
    } catch (error) {
      presentProblem(connectionError, error.message, 'connection');
      connectionError.hidden = false;
    } finally {
      if (!redirecting) connect.disabled = false;
    }
  });

  if (returnToConnection) {
    showSettings();
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
    void loadConnectionSettings().then(checkConnection);
  }
  quickControls.setAddress(nativeHttpAddress);
  async function openLinkedExplorer() {
    if (!['#explorer','#settings-preview','#quick-settings'].includes(window.location.hash)) return;
    await initialStorage;
    if (dialog.active) return;
    if (window.location.hash === '#quick-settings' && explorer.open) return backToSettings();
    if (!document.querySelector('dialog[open]')) {
      if (window.location.hash === '#explorer') showExplorerPage();
      else showSettings();
    }
  }
  window.addEventListener('hashchange', openLinkedExplorer);
  void openLinkedExplorer();
}
