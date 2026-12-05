// SPDX-License-Identifier: CC0-1.0
import {SimulatedFilesystem} from './simulator.js';
import {LiveFilesystem} from './live.js';
import * as runtime from './runtime.js';
import {FileManager, typeOf, formatSize, formatModified} from './model.js';
import {createDrivePanel} from './drive-panel.js';
import {createReuPanel} from './reu-panel.js';
import {OperationDialog} from './dialog.js';
import {zip} from './archive.js';
import {openZip} from './archive-reader.js';
import {showArchiveViewer, showDiskViewer, showFileViewer, showProperties, viewType} from './viewer.js';

const $ = id => document.getElementById(id);
const query = selector => [...document.querySelectorAll(selector)];
const liveMode = runtime.liveMode;
const virtualDrive = 'virtual-hard-drive';
const backend = liveMode ? new LiveFilesystem(hardwareStatus) : new SimulatedFilesystem();

const manager = new FileManager(backend);
const dialog = new OperationDialog($('operation'));
const viewer = $('viewer');
const actionMenu = $('actions');
const actionsToggle = $('actions-toggle');
const volumeSelect = $('volumes');
const favoritesToggle = $('favorites');
const favoritesMenu = $('favorites-menu');
const recentToggle = $('recent-files');
const recentMenu = $('recent-files-menu');
const favoritesKey = '64u-manager.favorite-folders';
const lastFolderKey = '64u-manager.last-folder';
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
const diskDriveTypes = {d64: '1541', d71: '1571', d81: '1581'};
const diskDirectoryFormats = new Set(Object.keys(diskDriveTypes));
const diskEditorFormats = new Set([...diskDirectoryFormats, 'dnp']);
const diskMountFormats = new Set(['d64', 'g64', 'd71', 'g71', 'd81']);
const createDiskAction = {id: 'disk-create', label: 'Create Blank Disk Image'};
const editableDiskSizes = {d64: 174848, d71: 349696, d81: 819200};
const runnerActions = {
  'run-prg': {id: 'run-prg', label: 'Load and Run', separator: true},
  'run-cartridge': {id: 'run-cartridge', label: 'Launch Cartridge', separator: true},
  'play-sid': {id: 'play-sid', label: 'Play SID', separator: true}
};
const runnerByType = {program: 'run-prg', cartridge: 'run-cartridge', sid: 'play-sid'};
const diskMountActions = [
  {id: 'disk-mount-run', label: 'Load and Run'},
  {id: 'disk-mount', label: 'Load Read-Write', writable: true},
  {id: 'disk-mount-readonly', label: 'Load Read-Only'}
];
const formatOf = entry => /[^.]+\.([^.]+)$/u.exec(entry.name)?.[1].toLowerCase();
const defaultActions = {
  folder: 'open',
  program: null,
  sid: null,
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
search.placeholder = 'Search Filenames';
search.setAttribute('aria-label', 'Search Filenames');
const typeFilter = element('select');
typeFilter.setAttribute('aria-label', 'Filter by File Type');
function hardwareStatus(connected, failed = false) {
  const panel = $('connection');
  const state = connected === null ? 'waiting' : connected ? 'online' : 'offline';
  panel.classList.toggle('connection-error', connected === false && failed && navigator.onLine);
  if (panel.dataset.state === state) return;
  panel.dataset.state = state;
  $('connection-title').textContent = connected === null ? 'Connecting to C64U' :
    connected ? 'C64U Connected' : 'C64U Disconnected';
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
  sid: 'sid',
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

function feedback(message, error = false) {
  $('status').textContent = error ? '' : message;
  $('error').hidden = !error;
  $('error').textContent = error ? message : '';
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

function showActivity(message, host = $('viewer').open ? $('viewer') : document.querySelector('main'), cancel) {
  if (!message) return () => {};
  const status = element('div', undefined, 'operation-activity');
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

async function task(work, {notice = '', redraw = false, directory = false, message, onError, cancel} = {}) {
  if (busy || dialog.active) return;
  busy = true;
  feedback('');
  const loading = $('directory-loading');
  if (directory) loading.hidden = false;
  const finishActivity = showActivity(message, undefined, cancel);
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

function readLastFolder() {
  try {
    const saved = JSON.parse(localStorage.getItem(lastFolderKey));
    if (saved && typeof saved.volume === 'string' && Array.isArray(saved.path) &&
        saved.path.every(part => typeof part === 'string')) return saved;
  } catch {
    // Browser storage may be unavailable.
  }
  return null;
}

async function openFolderLocation(volume, path, onPage) {
  await manager.go(volume, path, onPage);
  try {
    localStorage.setItem(lastFolderKey, JSON.stringify(manager.location));
  } catch {
    // Folder navigation still works without browser storage.
  }
}

function changeFolder(volume, path, onOpened) {
  return task(async () => {
    await openFolderLocation(volume, path);
    onOpened?.();
  }, {redraw: true, directory: true});
}

function canWrite(volume = manager.location?.volume, path = manager.location?.path) {
  const storage = volumes.find(item => item.id === volume);
  if (volume === virtualDrive) return storage?.partitions.some(part => part.name === path?.[0] && part.writable) ?? false;
  return !!storage && storage.writable !== false;
}

function partitionLabel(volume, name) {
  return volume === virtualDrive ? volumes.find(item => item.id === volume)?.partitions
    .find(part => part.name === name)?.displayName ?? name : name;
}

function availableActions() {
  const count = manager.selected.size;
  if (busy || dialog.active || !manager.location) return [];
  const {volume, path} = manager.location;
  const partition = volumes.find(item => item.id === virtualDrive)?.partitions.find(item => item.name === path[0]);
  const inDnp = volume === virtualDrive && (partition?.dnp || path.slice(1).some(name => /\.dnp$/i.test(name)));
  const folderActions = liveMode && canWrite() && !inDnp ? [createDiskAction] : [];
  if (liveMode && canWrite() && fileClipboard?.slots) folderActions.unshift({id: 'disk-folder-paste', label: 'Paste'});
  if (!count) return folderActions;
  const writable = canWrite();
  const hasDestination = volumes.some(item => item.writable !== false);
  const entry = count === 1 && manager.entries.find(item => manager.selected.has(item.name));
  if (manager.location.volume === virtualDrive && !manager.location.path.length) {
    return entry ? [{id: 'open-partition', label: 'Open Partition'}] : [];
  }
  const mediaType = viewType(entry);
  const text = mediaType === 'text/plain';
  const actions = [];
  if (liveMode && entry) {
    if (entry.browseDnp) actions.push({id: 'open-partition', label: 'Open DNP'});
    if (typeOf(entry).icon === 'zip') actions.push({id: 'browse-zip', label: 'Browse ZIP Archive'});
    if (!entry.directory) {
      const runner = runnerActions[runnerByType[typeOf(entry).icon]];
      if (runner) actions.unshift(runner);
      const format = formatOf(entry);
      if (diskMountFormats.has(format)) actions.push(...diskMountActions.filter(action => (!action.writable || writable) &&
        (action.id !== 'disk-mount-run' || diskDirectoryFormats.has(format))));
      if (diskEditorFormats.has(format)) {
        const supportedSize = format === 'dnp' ? entry.size >= 65536 && entry.size <= 255 * 65536 &&
          entry.size % 65536 === 0 : entry.size === editableDiskSizes[format];
        const editable = writable && !inDnp && supportedSize;
        actions.push({id: 'disk-directory', label: editable ? 'Disk Editor' : 'View Directory'});
        if (editable && canPasteIntoDisk(manager.location, entry.name)) {
          actions.push({id: 'disk-image-paste', label: 'Paste into Disk Image'});
        }
      }
    }
  }
  const general = fileActions.filter(action => (!action.live || liveMode) && (!action.single || count === 1) &&
    (!action.filesOnly || manager.entries.every(item => !item.directory || !manager.selected.has(item.name))) &&
    (!action.viewable || mediaType) && (!action.nonTextOnly || !text) && (!action.writesHere || writable) &&
    (!action.needsDestination || hasDestination));
  if (text) {
    general[0] = {...general[0], label: 'View (Edit)'};
    const duplicate = general.findIndex(action => action.id === 'duplicate');
    if (duplicate !== -1) {
      const [action] = general.splice(duplicate, 1);
      general.splice(general.findIndex(item => item.id === 'rename') + 1, 0, action);
    }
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

function renderActionItems(actions) {
  const items = actions.flatMap(action => {
    const item = button(action.label, () => {
      closeActions(true);
      void runAction(action.id);
    });
    item.dataset.action = action.id;
    item.setAttribute('role', 'menuitem');
    if (action.id === 'delete') item.classList.add('danger-text');
    if (!action.separator) return [item];
    const divider = element('hr');
    divider.setAttribute('role', 'separator');
    return [item, divider];
  });
  actionMenu.replaceChildren(...items);
}

function openActions(invoker, x, y, actions = availableActions()) {
  if (!actions.length) return;
  menuInvoker = invoker;
  renderActionItems(actions);
  // The right-button release must not trigger native popover light dismissal.
  if (!actionMenu.matches(':popover-open')) actionMenu.showPopover();
  const {width, height} = actionMenu.getBoundingClientRect();
  actionMenu.style.left = Math.max(4, Math.min(x, window.innerWidth - width - 4)) + 'px';
  actionMenu.style.top = Math.max(4, Math.min(y, window.innerHeight - height - 4)) + 'px';
  actionsToggle.setAttribute('aria-expanded', String(invoker === actionsToggle));
  actionMenu.firstElementChild.focus({preventScroll: true});
}

function updateControls() {
  const count = manager.selected.size;
  const total = manager.entries.length;
  const shown = manager.query || manager.fileType ? manager.ordered.length : total;
  $('count').textContent = `${shown === total ? total : shown + ' of ' + total} ${total === 1 ? 'item' : 'items'} · ${count} selected`;
  search.disabled = typeFilter.disabled = busy || !manager.location;
  $('parent').disabled = busy || !manager.location?.path.length;
  const writable = canWrite();
  $('upload-hint').hidden = $('upload').disabled = busy || !writable;
  $('refresh').disabled = busy;
  document.querySelector('[data-action="mkdir"]').disabled = busy || !writable;
  const actions = availableActions();
  actionsToggle.disabled = !actions.length;
  if (actionMenu.matches(':popover-open')) {
    const items = [...actionMenu.querySelectorAll('button')];
    if (busy) {
      for (const item of items) item.disabled = true;
    } else if (!actions.length) {
      closeActions();
    } else if (items.length !== actions.length || items.some((item, index) => item.dataset.action !== actions[index].id)) {
      const focusedAction = actionMenu.contains(document.activeElement) && document.activeElement.dataset.action;
      renderActionItems(actions);
      if (focusedAction) {
        const target = actionMenu.querySelector(`[data-action="${focusedAction}"]`) ?? actionMenu.firstElementChild;
        target.focus({preventScroll: true});
      }
    } else {
      for (const item of items) item.disabled = false;
    }
  }
  volumeSelect.disabled = busy || !volumes.length;
  favoritesToggle.disabled = busy || (!manager.location && !favorites.length);
  recentToggle.disabled = busy || !recentFiles.length;
  if (busy && favoritesMenu.matches(':popover-open')) favoritesMenu.hidePopover();
  if (busy && recentMenu.matches(':popover-open')) recentMenu.hidePopover();
  if (!busy) volumeSelect.value = manager.location?.volume ?? '';
  for (const node of query('#path button, [data-sort]')) node.disabled = busy;
  for (const row of $('entries').rows) {
    if (!row.dataset.name) continue;
    const selected = manager.selected.has(row.dataset.name);
    row.classList.toggle('selected', selected);
    row.setAttribute('aria-selected', String(selected));
  }
}

const storageOrder = new Map(['usb2', 'usb0', 'usb1', 'sd', 'temp', 'flash'].map((id, index) => [id, index]));

function renderVolumes() {
  const rank = item => storageOrder.get(item.id.toLowerCase()) ?? storageOrder.size;
  const ordered = [...volumes].sort((left, right) => rank(left) - rank(right));
  volumeSelect.replaceChildren(...ordered.map(item => {
    const readOnly = item.id.toLowerCase() === 'flash' ? ' (Read Only)' : ' (Read-only)';
    return new Option(item.label + (item.writable === false ? readOnly : ''), item.id);
  }));
  volumeSelect.value = manager.location?.volume ?? '';
}

function render() {
  $('directory-loading').hidden = true;
  const {volume, path} = manager.location;
  volumeSelect.value = volume;
  const crumbs = [volumes.find(item => item.id === volume).label, ...path];
  if (volume === virtualDrive && path.length) crumbs[1] = partitionLabel(volume, path[0]);
  const crumbNodes = [];
  crumbs.forEach((name, index) => {
    if (index) {
      const divider = element('span', '/');
      divider.setAttribute('aria-hidden', 'true');
      crumbNodes.push(divider);
    }
    if (index === crumbs.length - 1) {
      const current = element('span', name);
      current.setAttribute('aria-current', 'location');
      crumbNodes.push(current);
    } else crumbNodes.push(button(name, () => changeFolder(volume, path.slice(0, index))));
  });
  const breadcrumb = $('path');
  breadcrumb.replaceChildren(...crumbNodes);
  breadcrumb.scrollLeft = breadcrumb.scrollWidth;
  if (renderedLocation !== manager.location) { search.value = manager.query; listing.scrollTop = 0; }
  if (filterEntries !== manager.entries) {
    const labels = [...new Set(manager.entries.map(entry => typeOf(entry).label))].sort();
    typeFilter.replaceChildren(new Option('All File Types', ''), ...labels.map(label => new Option(label)));
    if (!labels.includes(manager.fileType)) manager.fileType = '';
    typeFilter.value = manager.fileType;
    filterEntries = manager.entries;
  }
  const capacity = volumes.find(item => item.id === volume);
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
  const {key, direction} = manager.order;
  for (const sort of query('[data-sort]')) {
    const header = sort.closest('th');
    const active = sort.dataset.sort === key;
    if (active) header.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
    else header.removeAttribute('aria-sort');
    sort.lastElementChild.textContent = active ? (direction === 1 ? '▴' : '▾') : '';
  }
  renderWindow(manager.ordered, true);
  if (!windowRows.length) {
    const row = $('entries').insertRow();
    const cell = row.insertCell();
    cell.colSpan = 4;
    cell.className = 'empty';
    cell.textContent = manager.entries.length ? 'No files match your search or filter.' :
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
  const focus = document.activeElement?.closest('#entries tr[data-name]')?.dataset.name;
  const fragment = document.createDocumentFragment();
  function spacer(count) {
    if (!count) return;
    const row = element('tr', undefined, 'virtual-spacer');
    row.setAttribute('aria-hidden', 'true');
    const cell = element('td');
    cell.colSpan = 4;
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
    const row = entryRow(visible[index]);
    if (virtual) row.setAttribute('aria-rowindex', index + 2);
    fragment.append(row);
  }
  spacer(visible.length - end);
  $('entries').replaceChildren(fragment);
  if (focus) ([...$('entries').rows].find(row => row.dataset.name === focus) ?? listing).focus({preventScroll: true});
  if (!force) updateControls();
}

function entryRow(entry) {
  const row = element('tr');
  row.dataset.name = entry.name;
  row.tabIndex = -1;
  const name = element('div', undefined, 'filename');
  const {icon: artwork, label} = typeOf(entry);
  name.append(icon(artwork), element('span', entry.displayName ?? entry.name));
  const nameCell = element('td');
  nameCell.append(name);
  row.append(nameCell, element('td', label), element('td', formatModified(entry.modified), 'modified-cell'),
    element('td', formatSize(entry.size), 'size-cell'));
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
  const label = volumes.find(item => item.id === volume)?.label ?? volume;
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

function locationMenuDivider() {
  const separator = element('hr');
  separator.setAttribute('role', 'separator');
  return separator;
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
  favoritesMenu.replaceChildren(add, manage, locationMenuDivider(), ...bookmarks);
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
    if (saveRecentFiles([])) feedback('Recent files cleared.');
    else feedback('Recent files could not be cleared in this browser.', true);
  });
  const entries = recentFiles.map(file => {
    const entry = item(file.name, () => revealRecentFile(file));
    entry.classList.add('location-menu-entry');
    entry.title = favoriteLocation(file);
    return entry;
  });
  recentMenu.replaceChildren(clear, locationMenuDivider(), ...entries);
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
      renderWindow(manager.ordered);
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

async function destinationDialog(action, count, allowClipboard = false) {
  const candidates = volumes.filter(item => item.writable !== false);
  let destination = {volume: canWrite() ? manager.location.volume : candidates[0].id, path: []};
  const volume = element('select');
  for (const entry of candidates) volume.add(new Option(entry.label, entry.id));
  volume.value = destination.volume;
  const folder = element('select');
  folder.setAttribute('aria-label', 'Open a destination folder');
  const path = element('p', undefined, 'destination-path');
  const up = button('Parent Folder', () => navigate(destination.volume, destination.path.slice(0, -1)));
  up.classList.add('destination-parent');
  let request = 0;
  async function navigate(id, segments) {
    const active = ++request;
    dialog.accept.disabled = true;
    folder.disabled = true;
    volume.disabled = true;
    up.disabled = true;
    dialog.error.hidden = true;
    path.textContent = 'Loading';
    path.classList.add('destination-loading');
    try {
      const next = {volume: id, path: segments};
      const entries = await backend.list(next);
      if (active !== request || !dialog.dialog.open) return;
      destination = next;
      const names = segments.map((name, index) => index === 0 ? partitionLabel(id, name) : name);
      path.textContent = [volumes.find(entry => entry.id === id).label, ...names].join(' / ');
      folder.replaceChildren(new Option('Choose a subfolder…', ''));
      for (const entry of entries.filter(entry => entry.directory || entry.browseDnp))
        folder.add(new Option(entry.displayName ?? entry.name, entry.name));
      folder.disabled = folder.options.length === 1;
      up.disabled = !segments.length;
      dialog.accept.disabled = !canWrite(id, segments);
    } catch (error) {
      if (active !== request || !dialog.dialog.open) return;
      path.textContent = '';
      dialog.error.hidden = false;
      dialog.error.textContent = error.message;
    } finally {
      if (active === request && dialog.dialog.open) {
        volume.disabled = false;
        path.classList.remove('destination-loading');
      }
    }
  }
  volume.addEventListener('change', () => navigate(volume.value, []));
  folder.addEventListener('change', () => {
    if (folder.value) navigate(destination.volume, [...destination.path, folder.value]);
  });
  const clipboard = allowClipboard ? element('button', 'Copy for Paste') : undefined;
  if (clipboard) {
    clipboard.type = 'submit';
    clipboard.value = 'clipboard';
  }
  const result = dialog.show({
    title: action + ' Items', note: `Choose a destination for ${count} selected ${count === 1 ? 'item' : 'items'}.`,
    accept: action + ' Here', fields: [labelField('Storage Volume', volume), path, folder, up],
    alternate: clipboard, value: selection => selection === 'clipboard' ? {clipboard: true} : destination
  });
  void navigate(destination.volume, []);
  return result;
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
      note: `Replace the following files in /${[destination.volume, ...destination.path].join('/')}? ${details}`,
      fields: [element('p', names.join(', '))],
      accept: 'Overwrite', destructive: true
    });
    return accepted ? replacements : null;
  } catch (error) {
    onError(error.message);
    return null;
  }
}

async function mountDisk(action, location, name) {
  const run = action === 'disk-mount-run';
  let drives;
  await task(async () => {
    drives = await backend.disk('disk-drives', location, name);
    if (run) drives = drives.map(drive => ({...drive, compatible: drive.compatible && drive.number >= 8 && drive.number <= 11}));
    if (!drives.some(drive => drive.compatible)) {
      throw new Error('No enabled drive is compatible with this disk image.');
    }
  }, {message: 'Checking drives', onError: () => { drives = null; }});
  if (!drives) return;

  const defaultDrive = drives.find(drive => drive.compatible && !drive.image) ??
    drives.find(drive => drive.compatible);
  let options = {drive: defaultDrive.id};
  if (!run) {
    const choice = element('select');
    for (const drive of drives) {
      const status = !drive.enabled ? ' · disabled' : !drive.compatible ? ' · incompatible' : '';
      const label = `Drive ${drive.number} · ${drive.type} · ${drive.image || 'Empty'}${status}`;
      const item = new Option(label, drive.id);
      item.disabled = !drive.compatible;
      choice.add(item);
    }
    choice.value = defaultDrive.id;
    const readonly = action === 'disk-mount-readonly';
    const fields = [labelField('Destination Drive', choice)];
    const mode = element('select');
    if (!readonly) {
      for (const [value, label] of [['readwrite', 'Writable'], ['readonly', 'Read-only'], ['unlinked', 'Temporary writes (discarded)']]) mode.add(new Option(label, value));
      fields.push(labelField('Disk Access', mode));
    }
    options = await dialog.show({
      title: readonly ? 'Mount Read-Only' : 'Mount Disk Image',
      note: 'Choose a destination for ' + name + '.',
      accept: 'Mount',
      fields,
      value: () => ({drive: choice.value, ...(readonly ? {} : {mountMode: mode.value})})
    });
    if (!options) return;
  }
  const drive = drives.find(item => item.id === options.drive);
  options.expectedImage = drive.image;
  if (run) options.expectedNumber = drive.number;
  await task(async () => {
    await backend.disk(action, location, name, options);
    rememberRecent(location, name);
  }, {message: run ? 'Mounting and running disk' : 'Mounting disk'});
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

async function runAction(action) {
  if (busy || dialog.active || (action === 'mkdir' ? !canWrite() :
    !availableActions().some(item => item.id === action))) return;
  const names = [...manager.selected];
  const location = manager.location;
  if (action === 'open-partition') {
    openFolder(manager.entries.find(entry => entry.name === names[0]));
    return;
  }
  const runner = runnerActions[action];
  if (runner) {
    if (await dialog.show({title: runner.label, note: names[0] + ' · This may restart the C64.', accept: runner.label}))
      await task(async () => {
        await backend.runner(action, location, names[0]);
        rememberRecent(location, names[0]);
      }, {message: runner.label});
    return;
  }
  if (action === 'properties') {
    const entry = manager.entries.find(item => item.name === names[0]);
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
      if (!info.directory && diskDirectoryFormats.has(format)) {
        fields.push(['Disk Format', `${format.toUpperCase()} — Commodore ${diskDriveTypes[format]}`]);
        try {
          const disk = await backend.disk('disk-directory', location, info.name);
          const used = disk.free == null || disk.total == null ? null : disk.total - disk.free;
          fields.push(['Disk Label', disk.name.trim() ? disk.name : '(blank)'],
            ['Disk ID', disk.id.trim() ? disk.id : '(blank)'],
            ['Used Blocks', used ?? 'Unavailable'], ['Free Blocks', disk.free ?? 'Unavailable'],
            ['Total Usable Blocks', disk.total ?? 'Unavailable']);
        } catch (error) {
          fields.push(['Disk Details', error.message]);
        }
      }
      const details = element('dl', undefined, 'dashboard-details file-properties');
      for (const [label, value] of fields) details.append(element('dt', label), element('dd', value));
      showProperties(viewer, details, document.activeElement);
    }, {message: 'Loading file properties'});
  }
  if (action === 'browse-zip') {
    const entry = manager.entries.find(item => item.name === names[0]);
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
    const type = viewType(manager.entries.find(entry => entry.name === names[0]));
    return task(async () => {
      const {data, name} = await backend.download(location, names, progress);
      if (!data) throw new Error('The selected file could not be opened.');
      const editor = type === 'text/plain' && liveMode && canWrite(location.volume) ? textEditing(location, data) : undefined;
      if (await showFileViewer(viewer, name, type, data, invoker, editor)) rememberRecent(location, names[0]);
    }, {message: 'Opening file'});
  }
  const mutate = (message, work) => task(async () => {
    await work();
    await manager.refresh();
  }, {redraw: true, message});
  if (action === 'disk-folder-paste') {
    const source = fileClipboard;
    await mutate('Copying disk files', () => backend.request('disk-edit', {action: 'folder-paste', source, destination: location}));
    return;
  }
  if (action === 'disk-create') {
    const format = element('select');
    for (const [value, label] of [['d64', 'D64 — Commodore 1541'], ['d71', 'D71 — Commodore 1571'],
      ['d81', 'D81 — Commodore 1581']]) format.add(new Option(label, value));
    const filename = Object.assign(element('input'), {required: true, autofocus: true});
    const label = Object.assign(element('input'), {required: true, maxLength: 16, pattern: '[A-Za-z0-9 ._\\-]{1,16}'});
    const diskId = Object.assign(element('input'), {required: true, maxLength: 2, pattern: '[A-Za-z0-9]{2}', value: '00'});
    const values = await dialog.show({title: createDiskAction.label, accept: 'Create Image',
      fields: [labelField('Disk Format', format), labelField('Filename', filename),
        labelField('Disk Label', label), labelField('Disk ID', diskId)],
      value: () => ({format: format.value, label: label.value, diskId: diskId.value, name: filename.value.trim()})
    });
    if (values) await mutate('Creating disk image', () => backend.disk('disk-create', location, values.name, values));
  } else if (action === 'mkdir' || action === 'rename') {
    const rename = action === 'rename';
    if (rename && names.length !== 1) return;
    const name = await nameDialog(rename, rename ? names[0] : '');
    if (name === null) return;
    const selected = manager.entries.find(entry => entry.name === names[0]);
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
        (liveMode ? ' and any folder contents will be deleted from the C64U.' :
          ' and any folder contents will be removed from this session.'),
      accept: 'Delete', destructive: true
    });
    if (accepted) await mutate('Deleting files', () => backend.remove(location, names));
  } else if (action === 'copy' || action === 'move') {
    const move = action === 'move';
    const filesOnly = manager.entries.every(entry => !manager.selected.has(entry.name) || !entry.directory);
    const dest = await destinationDialog(move ? 'Move' : 'Copy', names.length, liveMode && !move && filesOnly);
    if (!dest) return;
    if (dest.clipboard) {
      fileClipboard = {location, names};
      feedback(`${names.length} ${names.length === 1 ? 'file' : 'files'} ready to paste into a disk image.`);
      updateControls();
      return;
    }
    if (liveMode && dest.volume === location.volume && JSON.stringify(dest.path) === JSON.stringify(location.path)) {
      feedback('Choose a different destination folder.', true);
      return;
    }
    const replacements = await confirmReplacements(dest, manager.entries.filter(entry => names.includes(entry.name)),
      'The selected files will replace the listed files.');
    if (replacements) await mutate(move ? 'Moving files' : 'Copying files',
      () => backend.transfer(location, names, dest, move, progress, replacements));
  } else if (action === 'duplicate') {
    await task(async () => {
      try {
        await backend.duplicate(location, names, progress);
      } finally {
        await manager.refresh();
        render();
      }
    }, {message: 'Duplicating files'});
  } else if (action === 'download') {
    const controller = new AbortController();
    const {signal} = controller;
    const downloadId = liveMode ? crypto.randomUUID() : undefined;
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
  if (!files.length || dialog.active || busy) return;
  if (!canWrite()) {
    feedback('Select a writable volume before uploading files.', true);
    return;
  }
  const location = manager.location;
  const replacements = await confirmReplacements(location, files, 'The uploaded files will replace the listed files.');
  if (!replacements) return;
  return task(async () => {
    await backend.upload(location, files, progress, replacements);
    await manager.refresh();
  }, {redraw: true, message: 'Uploading files'});
}

$('parent').addEventListener('click', () => {
  const {volume, path} = manager.location;
  if (path.length) changeFolder(volume, path.slice(0, -1));
});
function clearStorageListing() {
  manager.location = null;
  manager.entries = [];
  manager.selectAll(false);
  $('path').replaceChildren();
  renderEntries();
  renderVolumes();
}

async function applyVolumes(available, {refresh = true} = {}) {
  volumes = available;
  if (!available.some(item => item.id === manager.location?.volume)) {
    const saved = !manager.location && readLastFolder();
    clearStorageListing();
    if (!available.length) throw new Error('No storage volumes were discovered.');
    const preferred = available.find(item => item.id.toUpperCase() === 'USB2')
      ?? available.find(item => item.id.toLowerCase() === 'sd')
      ?? available[0];
    if (saved && available.some(item => item.id === saved.volume) &&
        (saved.volume !== preferred.id || saved.path.length)) {
      try {
        await openFolderLocation(saved.volume, saved.path, render);
        return;
      } catch {
        // A saved volume can still be present after its folder is removed.
      }
    }
    await openFolderLocation(preferred.id, [], render);
  } else {
    renderVolumes();
    if (refresh) await manager.refresh();
  }
}

async function refreshStorage() {
  if (liveMode || !volumes.length) await applyVolumes(await backend.volumes());
  else await manager.refresh();
}

async function discoverChanges() {
  if (busy || dialog.active || viewer.open || discovering || document.hidden || $('files-page').hidden) return;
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
  if (busy || dialog.active || viewer.open || $('files-page').hidden || document.hidden) return;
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

$('refresh').addEventListener('click', () => task(refreshStorage, {redraw: true, directory: true}));
volumeSelect.addEventListener('change', () => changeFolder(volumeSelect.value, []));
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
    if (!volumes.some(item => item.id === favorite.volume)) {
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
    const {left, bottom} = toggle.getBoundingClientRect();
    const {width, height} = menu.getBoundingClientRect();
    menu.style.left = Math.max(4, Math.min(left, window.innerWidth - width - 4)) + 'px';
    menu.style.top = Math.max(4, Math.min(bottom + 4, window.innerHeight - height - 4)) + 'px';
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
bindLocationMenu(favoritesMenu, favoritesToggle, renderFavorites);
bindLocationMenu(recentMenu, recentToggle, renderRecentFiles);
for (const node of query('[data-sort]')) node.addEventListener('click', () => {
  manager.sort(node.dataset.sort);
  renderEntries();
});
document.querySelector('[data-action="mkdir"]').addEventListener('click', () => runAction('mkdir'));
actionsToggle.addEventListener('click', () => {
  if (actionMenu.matches(':popover-open') && menuInvoker === actionsToggle) {
    closeActions(true);
    return;
  }
  const {left, bottom} = actionsToggle.getBoundingClientRect();
  openActions(actionsToggle, left, bottom + 4);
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
for (const control of [search, typeFilter]) control.addEventListener('input', () => {
  closeActions();
  manager.filter(search.value, typeFilter.value);
  listing.scrollTop = 0;
  renderEntries();
});

const browser = $('browser');
function openFolder(entry) {
  const {volume, path} = manager.location;
  void changeFolder(volume, [...path, entry.name],
    entry.browseDnp ? () => rememberRecent({volume, path}, entry.name) : undefined);
}
function selectRow(row, event) {
  manager.select(row.dataset.name, {toggle: event.ctrlKey || event.metaKey, range: event.shiftKey});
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
    manager.selectAll(false);
    updateControls();
  }
});
listing.addEventListener('dblclick', event => {
  if (busy || dialog.active || viewer.open || event.button !== 0 ||
      event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const row = event.target.closest('tr[data-name]');
  if (!row) return;
  const entry = manager.entries.find(item => item.name === row.dataset.name);
  if (!entry) return;
  if (entry.browseDnp) {
    openFolder(entry);
    return;
  }
  const type = !entry.directory && diskEditorFormats.has(formatOf(entry)) ? 'disk-with-directory' : typeOf(entry).icon;
  const action = liveMode && runnerByType[type] ? runnerByType[type] :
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
  if (!manager.selected.has(row.dataset.name)) {
    manager.select(row.dataset.name);
    updateControls();
  }
  row.focus({preventScroll: true});
  const rect = row.getBoundingClientRect();
  const keyboard = !event.clientX && !event.clientY;
  openActions(row, keyboard ? rect.left : event.clientX, keyboard ? rect.top : event.clientY);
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
    const entry = manager.entries.find(item => item.name === row.dataset.name);
    if (entry?.directory) openFolder(entry);
  } else if (event.key === ' ' && row) {
    event.preventDefault();
    selectRow(row, event);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    const step = event.key === 'ArrowDown' ? 1 : -1;
    const at = row ? windowRows.findIndex(entry => entry.name === row.dataset.name) + step : 0;
    if (at < 0 || at >= windowRows.length) return;
    if (at < windowStart || at >= windowEnd) {
      listing.scrollTop = at * rowHeight();
      renderWindow(windowRows);
    }
    [...$('entries').rows].find(item => item.dataset.name === windowRows[at].name)?.focus();
  }
});
$('files-page').addEventListener('keydown', event => {
  if (busy || dialog.active || !(event.ctrlKey || event.metaKey) || event.altKey ||
      event.key.toLowerCase() !== 'a' || event.target.matches('input, textarea, [contenteditable]')) return;
  event.preventDefault();
  manager.selectAll(true);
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
  if (busy || dialog.active) return;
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
const returnToSettings = liveMode && runtime.connectionSettings && window.location.hash === '#settings';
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
    connectionError.textContent = error.message;
    connectionError.hidden = false;
  }
}

const filters = element('div', undefined, 'file-filters');
filters.append(search, typeFilter);
document.querySelector('#browser .pathbar').append(filters);
$('connection-detail').hidden = true;
if (liveMode) {
  hardwareStatus(null);
  setInterval(discoverChanges, 5000);
}
if (!returnToSettings) void task(refreshStorage, {redraw: true, directory: true});


const files = document.querySelector('[data-page="files"]');
const about = document.querySelector('[data-page="about"]');
const aboutPage = $('about-page');

function hideAbout() {
  about.removeAttribute('aria-current');
  aboutPage.hidden = true;
}

about.addEventListener('click', () => {
  if (busy || dialog.active || !aboutPage.hidden) return;
  closeActions();
  document.querySelector('.sidebar nav [aria-current]')?.removeAttribute('aria-current');
  for (const id of ['files-page', 'drives-page', 'settings-page']) $(id).hidden = true;
  about.setAttribute('aria-current', 'page');
  aboutPage.hidden = false;
});
files.addEventListener('click', () => {
  if (aboutPage.hidden) return;
  hideAbout();
  files.setAttribute('aria-current', 'page');
  $('files-page').hidden = false;
});

if (liveMode) {
  const drives = document.querySelector('[data-page="drives"]');
  const page = $('drives-page');
  const settings = document.querySelector('[data-page="settings"]');
  const settingsPage = $('settings-page');
  const reuPage = $('reu-page');
  const reuPanel = createReuPanel({page: reuPage, backend, showActivity});
  const panel = createDrivePanel({page, backend, dialog, element, button, label: labelField, showActivity, rememberRecent,
    resetButton: document.querySelector('.drive-reset'), rebootButton: document.querySelector('.drive-reboot'),
    canControlMachine: () => !busy && !viewer.open});
  const romModels = ['1541', '1571', '1581'];
  const romPanels = new Map();
  let romReading = false;
  let romSwitching = false;
  let romSelections;
  let activeRomMode;
  function updateRomActivation() {
    for (const [mode, {activate}] of romPanels) {
      const active = mode === activeRomMode;
      activate.toggleAttribute('data-active', active);
      activate.firstElementChild.textContent = active ? 'Active ROM Set' : 'Use This ROM Set';
      activate.disabled = active || romSwitching || romListLoading || !romSelections?.[mode];
    }
  }
  function showRomState(result) {
    if (result?.selections) romSelections = result.selections;
    activeRomMode = result?.mode;
    updateRomActivation();
  }
  async function refreshRom() {
    if (romReading || romSwitching || busy || dialog.active || viewer.open || document.hidden || settingsPage.hidden) return;
    if ($('connection').dataset.state !== 'online') {
      romSelections = undefined;
      showRomState();
      return;
    }
    romReading = true;
    try {
      showRomState(await backend.request('rom-status'));
    } catch {
      showRomState();
    } finally {
      romReading = false;
    }
  }
  function renderRomSelection(mode, selection, options) {
    const {kernal, drives, save} = romPanels.get(mode);
    function fill(select, values, current) {
      select.replaceChildren(...values.map(value => new Option(value || 'Built-in Standard', value)));
      if (!values.includes(current)) select.add(new Option(`${current} (unavailable)`, current));
      select.value = current;
      if (!values.includes(current)) select.selectedOptions[0].disabled = true;
    }
    fill(kernal, options.kernal, selection.kernal);
    for (const model of romModels) fill(drives[model], options.drives[model], selection.drives[model]);
    for (const control of [kernal, ...Object.values(drives)]) {
      control.title = control.selectedOptions[0]?.text ?? '';
    }
    save.disabled = false;
  }
  const romListTools = $('rom-list-tools');
  const refreshRomList = $('refresh-rom-list');
  let romListLoading = false;
  function readRomForm(mode) {
    const {kernal, drives} = romPanels.get(mode);
    return {kernal: kernal.value,
      drives: Object.fromEntries(romModels.map(model => [model, drives[model].value]))};
  }
  async function loadRomSettings(preserveEdits = false) {
    if (romListLoading) return;
    romListLoading = true;
    updateRomActivation();
    refreshRomList.disabled = true;
    const drafts = {};
    for (const [mode, {save, status}] of romPanels) {
      if (preserveEdits && !save.disabled) drafts[mode] = readRomForm(mode);
      save.disabled = true;
      status.textContent = '';
    }
    try {
      const {selections, options} = await backend.request('rom-selection');
      romSelections = selections;
      for (const [mode, selection] of Object.entries(selections)) {
        renderRomSelection(mode, drafts[mode] ?? selection, options);
      }
    } catch (error) {
      romSelections = undefined;
      for (const {status} of romPanels.values()) {
        status.textContent = error.message;
        status.dataset.error = 'true';
      }
    } finally {
      romListLoading = false;
      refreshRomList.disabled = false;
      updateRomActivation();
      void refreshRom();
    }
  }
  romListTools.hidden = false;
  refreshRomList.addEventListener('click', () => void loadRomSettings(true));
  for (const section of document.querySelectorAll('.rom-settings')) {
    const mode = section.dataset.romSet;
    const form = section.querySelector('form');
    const save = section.querySelector('button[type="submit"]');
    const activate = section.querySelector('.activate-rom-set');
    const driveRow = form.querySelector('.rom-drive-row');
    const status = element('p', undefined, 'rom-settings-status');
    status.setAttribute('role', 'status');
    const kernal = element('select');
    const drives = Object.fromEntries(romModels.map(model => [model, element('select')]));
    save.before(labelField('KERNAL ROM', kernal));
    for (const model of romModels) driveRow.append(labelField(model + ' ROM', drives[model]));
    for (const select of [kernal, ...Object.values(drives)]) {
      select.addEventListener('change', () => { select.title = select.selectedOptions[0]?.text ?? ''; });
    }
    form.append(status);
    romPanels.set(mode, {kernal, drives, save, activate, status});
    activate.addEventListener('click', () => void activateRomSet(mode));
    section.hidden = false;
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (save.disabled || busy || romSwitching) return;
      save.disabled = true;
      status.textContent = '';
      try {
        const selection = readRomForm(mode);
        const {selections, options} = await backend.request('rom-selection', {mode, selection});
        romSelections = selections;
        updateRomActivation();
        renderRomSelection(mode, selections[mode], options);
        status.textContent = 'ROM selection saved.';
        status.dataset.error = 'false';
        await refreshRom();
      } catch (error) {
        status.textContent = error.message;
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
      title: 'Use ' + selection.name + ' ROM Set?',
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
        status.textContent = 'ROM set activated.';
        status.dataset.error = 'false';
      }, {
        onError: message => {
          status.textContent = message;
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
      if (!page.hidden) void panel.refresh();
    }
  }
  setInterval(refreshRom, 5000);
  drives.hidden = false;
  settings.hidden = !runtime.reuManagement && !runtime.connectionSettings;
  reuPage.hidden = !runtime.reuManagement;
  connectionPanel.hidden = !runtime.connectionSettings;
  drives.addEventListener('click', () => {
    if (busy || dialog.active || !page.hidden) return;
    closeActions();
    hideAbout();
    files.removeAttribute('aria-current');
    settings.removeAttribute('aria-current');
    settingsPage.hidden = true;
    drives.setAttribute('aria-current', 'page');
    $('files-page').hidden = true;
    page.hidden = false;
    void panel.refresh();
  });
  files.addEventListener('click', () => {
    if (page.hidden && settingsPage.hidden) return;
    settings.removeAttribute('aria-current');
    settingsPage.hidden = true;
    drives.removeAttribute('aria-current');
    files.setAttribute('aria-current', 'page');
    page.hidden = true;
    $('files-page').hidden = false;
  });
  function showSettings() {
    closeActions();
    hideAbout();
    files.removeAttribute('aria-current');
    drives.removeAttribute('aria-current');
    settings.setAttribute('aria-current', 'page');
    $('files-page').hidden = true;
    page.hidden = true;
    settingsPage.hidden = false;
  }

  settings.addEventListener('click', () => {
    if (busy || dialog.active || !settingsPage.hidden) return;
    showSettings();
    if (runtime.connectionSettings && savedPort === undefined) void loadConnectionSettings();
    if (runtime.reuManagement) void reuPanel.refresh();
    void loadRomSettings();
  });

  async function checkConnection() {
    hardwareStatus(null);
    await task(async () => {
      volumes = [];
      clearStorageListing();
      await refreshStorage();
    }, {
      redraw: true,
      directory: true,
      onError: message => {
        connectionError.textContent = message;
        connectionError.hidden = false;
      }
    });
    await refreshRom();
    if (!settingsPage.hidden) void loadRomSettings();
    if (!runtime.reuManagement) return;
    if ($('connection').dataset.state !== 'online') reuPanel.clear();
    else if (!settingsPage.hidden) void reuPanel.refresh();
  }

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
        window.location.replace(`http://${window.location.hostname}:${saved.port}/#settings`);
        redirecting = true;
        return;
      }
      connectionAddress.value = saved.address;
      connectionPort.value = saved.port;
      await checkConnection();
    } catch (error) {
      connectionError.textContent = error.message;
      connectionError.hidden = false;
    } finally {
      if (!redirecting) connect.disabled = false;
    }
  });

  if (returnToSettings) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
    showSettings();
    void loadConnectionSettings().then(checkConnection);
  }
}
