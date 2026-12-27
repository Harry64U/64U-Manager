// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {menuDivider, positionMenu} from './dialog.js';
import {fileListTable} from './file-list.js';
const formats = {
  txt: 'text/plain',
  cfg: 'text/plain',
  pdf: 'application/pdf',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  png: 'image/png',
  gif: 'image/gif',
  bmp: 'image/bmp',
  webp: 'image/webp',
  tiff: 'image/tiff'
};

export function viewType(entry) {
  if (!entry || entry.directory) return undefined;
  const extension = /[^.]+\.([^.]+)$/u.exec(entry.name)?.[1].toLowerCase();
  return Object.hasOwn(formats, extension) ? formats[extension] : undefined;
}

function presentViewer(dialog, name, media, invoker, cleanup) {
  const content = dialog.querySelector('#viewer-content');
  dialog.querySelector('#viewer-title').textContent = name;
  content.replaceChildren(media);
  dialog.addEventListener('close', () => {
    content.replaceChildren();
    cleanup?.();
    if (invoker instanceof HTMLElement && invoker.isConnected) invoker.focus({preventScroll: true});
  }, {once: true});
  dialog.showModal();
}

export function showArchiveViewer(dialog, name, entries, formatSize, invoker) {
  dialog.querySelector('#viewer-download').hidden = true;
  const frame = document.createElement('div');
  frame.className = 'disk-viewer-table';
  frame.tabIndex = 0;
  frame.setAttribute('aria-label', 'ZIP contents');
  const table = fileListTable('ui-file-list--size-only', ['Location in ZIP', 'Size']);
  const [rows] = table.tBodies;
  for (const entry of entries) {
    const row = rows.insertRow();
    const path = row.insertCell();
    path.className = 'file-list-path';
    path.textContent = path.title = entry.name;
    const size = row.insertCell();
    size.className = 'size-cell';
    size.textContent = entry.directory ? 'Folder' : formatSize(entry.size);
  }
  if (!entries.length) {
    const cell = rows.insertRow().insertCell();
    cell.colSpan = 2;
    cell.textContent = 'This ZIP is empty.';
  }
  frame.append(table);
  presentViewer(dialog, name, frame, invoker);
}

export function showProperties(dialog, details, invoker, title) {
  dialog.querySelector('#viewer-download').hidden = true;
  presentViewer(dialog, title, details, invoker);
}

function textDocument(bytes) {
  const utf16 = (bytes[0] === 255 && bytes[1] === 254) || (bytes[0] === 254 && bytes[1] === 255);
  const littleEndian = bytes[0] === 255;
  const bom = utf16 ? 2 : bytes[0] === 239 && bytes[1] === 187 && bytes[2] === 191 ? 3 : 0;
  const decoder = new TextDecoder(utf16 ? (littleEndian ? 'utf-16le' : 'utf-16be') : 'utf-8', {fatal: true});
  const text = decoder.decode(bytes);
  const endings = text.match(/\r\n|\r|\n/g) ?? [];
  return {
    text,
    encode(value) {
      let line = 0;
      const restored = value.replace(/\n/g, () => endings[line++] ?? endings[0] ?? '\n');
      const content = utf16 ? new Uint8Array(restored.length * 2) : new TextEncoder().encode(restored);
      if (utf16) {
        const codes = new DataView(content.buffer);
        for (let index = 0; index < restored.length; index++) {
          codes.setUint16(index * 2, restored.charCodeAt(index), littleEndian);
        }
      }
      return new Blob([bytes.subarray(0, bom), content]);
    }
  };
}

function attachTextEditor(dialog, media, name, documentText, {save, discard}) {
  const header = dialog.querySelector('.viewer-header');
  const closeForm = header.querySelector('form');
  const toolbar = document.createElement('div');
  toolbar.className = 'text-editor-actions';
  const [edit, commit, saveAs] = ['Edit', 'Save', 'Save As'].map(label => {
    const control = document.createElement('button');
    control.type = 'button';
    control.textContent = label;
    toolbar.append(control);
    return control;
  });
  header.insertBefore(toolbar, closeForm);
  const input = document.createElement('textarea');
  input.className = 'text-editor-input';
  input.setAttribute('aria-label', 'File contents');
  input.spellcheck = false;
  input.wrap = 'off';
  input.value = documentText.text;
  let saved = input.value;
  let editing = false;
  let pending = false;
  const status = document.createElement('div');
  status.className = 'text-editor-status';
  status.setAttribute('role', 'status');
  status.hidden = true;
  dialog.append(status);

  const dirty = () => input.value !== saved;
  const update = () => {
    edit.disabled = editing || pending || !documentText.encode;
    commit.disabled = !editing || !dirty() || pending;
    saveAs.disabled = !editing || pending;
    input.readOnly = pending;
  };
  const report = message => {
    status.textContent = message;
    status.hidden = !message;
  };
  if (!documentText.encode) report('Editing is unavailable for this file’s encoding.');
  update();
  input.addEventListener('input', update);
  edit.addEventListener('click', () => {
    editing = true;
    media.replaceWith(input);
    update();
    input.focus();
  });
  async function write(asCopy) {
    if (pending) return;
    pending = true;
    report('');
    update();
    try {
      const bytes = documentText.encode(input.value);
      const result = await save(name, bytes, asCopy);
      if (result) {
        name = result;
        saved = input.value;
        documentText = textDocument(new Uint8Array(await bytes.arrayBuffer()));
        dialog.querySelector('#viewer-title').textContent = name;
        report('Saved ' + name);
      }
    } catch (error) {
      status.hidden = false;
      presentProblem(status, error.message, 'file');
    } finally {
      pending = false;
      update();
      input.focus();
    }
  }
  commit.addEventListener('click', () => void write(false));
  saveAs.addEventListener('click', () => void write(true));
  async function close(event) {
    event.preventDefault();
    if (pending) return;
    if (!dirty()) {
      dialog.close();
      return;
    }
    pending = true;
    update();
    try {
      if (await discard()) dialog.close();
    } finally {
      pending = false;
      update();
      if (dialog.open) input.focus();
    }
  }
  const beforeUnload = event => {
    if (dirty() || pending) {
      event.preventDefault();
      event.returnValue = '';
    }
  };
  closeForm.addEventListener('submit', close);
  dialog.addEventListener('cancel', close);
  window.addEventListener('beforeunload', beforeUnload);
  dialog.addEventListener('close', () => {
    toolbar.remove();
    status.remove();
    closeForm.removeEventListener('submit', close);
    dialog.removeEventListener('cancel', close);
    window.removeEventListener('beforeunload', beforeUnload);
  }, {once: true});
}

export function zoomableImage(image, {fitFirst = false} = {}) {
  const view = document.createElement('div');
  view.className = 'image-preview';
  const toolbar = document.createElement('div');
  toolbar.className = 'image-preview-toolbar';
  toolbar.setAttribute('role', 'group');
  toolbar.setAttribute('aria-label', 'Image zoom');
  const viewport = document.createElement('div');
  viewport.className = 'image-preview-image';
  viewport.tabIndex = 0;
  viewport.setAttribute('aria-label', 'Image preview');
  const zoomField = document.createElement('label');
  zoomField.className = 'image-preview-zoom ui-center-content ui-input-frame';
  const percentage = document.createElement('input');
  percentage.type = 'number';
  percentage.min = '1';
  percentage.max = '800';
  percentage.step = 'any';
  percentage.setAttribute('aria-label', 'Zoom percentage');
  const unit = document.createElement('span');
  unit.textContent = '%';
  unit.setAttribute('aria-hidden', 'true');
  zoomField.append(percentage, unit);
  let scale = 1;
  let fit = 'window';

  function show(next) {
    scale = next;
    image.style.width = image.naturalWidth * scale + 'px';
    percentage.value = String(Number((scale * 100).toFixed(2)));
  }

  function fitImage() {
    if (!fit || !viewport.offsetWidth || !viewport.offsetHeight) return;
    if (fit === 'width') show(viewport.clientWidth / image.naturalWidth);
    else show(Math.min(1, viewport.offsetWidth / image.naturalWidth, viewport.offsetHeight / image.naturalHeight));
  }

  function fitTo(mode) {
    fit = mode;
    viewport.toggleAttribute('data-fit-width', fit === 'width');
    fitImage();
  }

  function setZoom(next) {
    fitTo(null);
    show(Math.min(8, Math.max(.01, next)));
  }

  function enterZoom() {
    const value = percentage.valueAsNumber;
    if (Number.isFinite(value)) setZoom(value / 100);
    else show(scale);
  }

  percentage.addEventListener('change', enterZoom);
  percentage.addEventListener('keydown', event => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    enterZoom();
  });
  zoomField.addEventListener('wheel', event => {
    if (!event.deltaY || event.ctrlKey) return;
    event.preventDefault();
    setZoom((Number(percentage.value || scale * 100) + (event.deltaY < 0 ? 10 : -10)) / 100);
  }, {passive: false});

  function button(label, action) {
    const control = document.createElement('button');
    control.type = 'button';
    control.className = 'ui-center-content';
    control.textContent = label;
    control.addEventListener('click', action);
    return control;
  }

  const zoomControls = [button('Zoom Out', () => setZoom(scale * .8)), zoomField,
    button('Zoom In', () => setZoom(scale * 1.25))];
  const fitControls = [button('Fit to Window', () => fitTo('window')),
    button('Fit to Width', () => fitTo('width')), button('100%', () => setZoom(1))];
  toolbar.append(...(fitFirst ? [...fitControls, ...zoomControls] : [...zoomControls, ...fitControls]));
  view.append(toolbar, viewport);
  viewport.append(image);
  const observer = new ResizeObserver(fitImage);
  observer.observe(viewport);
  return {view, cleanup: () => observer.disconnect()};
}

export async function showFileViewer(dialog, name, type, data, invoker, editor) {
  const download = dialog.querySelector('#viewer-download');
  let media;
  let url;
  let unavailable = false;
  let documentText;
  if (type === 'text/plain') {
    media = document.createElement('pre');
    media.tabIndex = 0;
    if (editor) {
      try {
        documentText = textDocument(new Uint8Array(await data.arrayBuffer()));
      } catch {
        documentText = {text: await data.text()};
      }
    }
    media.textContent = documentText ? documentText.text : await data.text();
  } else if (type === 'application/pdf') {
    // Only pass PDF bytes to the native viewer, with an explicit MIME type.
    if (await data.slice(0, 5).text() !== '%PDF-') throw new Error('This file does not have a valid PDF header.');
    url = URL.createObjectURL(data.slice(0, data.size, type));
    media = document.createElement('iframe');
    media.title = 'PDF viewer';
    media.src = url;
  } else {
    url = URL.createObjectURL(data.slice(0, data.size, type));
    media = document.createElement('img');
    media.alt = name;
    media.src = url;
    try {
      await media.decode();
    } catch {
      unavailable = true;
      media = document.createElement('p');
      media.textContent = 'This browser could not display the picture. Download it to open it locally.';
    }
  }
  download.hidden = !unavailable;
  if (unavailable) {
    download.href = url;
    download.download = name;
  }
  const zoom = media instanceof HTMLImageElement ? zoomableImage(media) : null;
  presentViewer(dialog, name, zoom?.view ?? media, invoker, () => {
    zoom?.cleanup();
    download.removeAttribute('href');
    download.removeAttribute('download');
    if (url) URL.revokeObjectURL(url);
  });
  if (documentText) attachTextEditor(dialog, media, name, documentText, editor);
  return !unavailable;
}

// Draw the legacy Unicode block and line glyphs that desktop fonts may lack.
function legacyGlyphShape(code) {
  if (code >= 0x1fb70 && code <= 0x1fb75) return [[code - 0x1fb70 + 1, 0, 1, 8]];
  if (code >= 0x1fb76 && code <= 0x1fb7b) return [[0, code - 0x1fb76 + 1, 8, 1]];
  switch (code) {
    case 0x1fb7c: return [[0, 0, 1, 8], [0, 7, 8, 1]];
    case 0x1fb7d: return [[0, 0, 1, 8], [0, 0, 8, 1]];
    case 0x1fb7e: return [[7, 0, 1, 8], [0, 0, 8, 1]];
    case 0x1fb7f: return [[7, 0, 1, 8], [0, 7, 8, 1]];
    case 0x1fb82: return [[0, 0, 8, 2]];
    case 0x1fb83: return [[0, 0, 8, 3]];
    case 0x1fb87: return [[6, 0, 2, 8]];
    case 0x1fb88: return [[5, 0, 3, 8]];
    case 0x1fb8c:
    case 0x1fb8f: {
      const pixels = [];
      for (let y = code === 0x1fb8f ? 4 : 0; y < 8; y++) {
        for (let x = y % 2; x < (code === 0x1fb8c ? 4 : 8); x += 2) pixels.push([x, y, 1, 1]);
      }
      return pixels;
    }
    default: return null;
  }
}

function appendPetscii(node, text) {
  const ns = 'http://www.w3.org/2000/svg';
  for (const character of text) {
    const shape = legacyGlyphShape(character.codePointAt(0));
    if (!shape) {
      node.append(character);
      continue;
    }
    const wrapper = document.createElement('span');
    wrapper.className = 'petscii-graphic';
    const label = document.createElement('span');
    label.className = 'petscii-graphic-text';
    label.textContent = character;
    const glyph = document.createElementNS(ns, 'svg');
    glyph.setAttribute('viewBox', '0 0 8 8');
    glyph.setAttribute('preserveAspectRatio', 'none');
    glyph.setAttribute('fill', 'currentColor');
    glyph.setAttribute('shape-rendering', 'crispEdges');
    glyph.setAttribute('aria-hidden', 'true');
    for (const [x, y, width, height] of shape) {
      const part = document.createElementNS(ns, 'rect');
      for (const [name, value] of Object.entries({x, y, width, height})) part.setAttribute(name, value);
      glyph.append(part);
    }
    wrapper.append(label, glyph);
    node.append(wrapper);
  }
}

const diskTypeIcons = {PRG: 'program', SEQ: 'seq', USR: 'usr', REL: 'rel', DIR: 'folder'};

export function showDiskViewer(dialog, name, data, createIcon, invoker, edit, initialAction) {
  const create = (tag, text) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const viewer = create('div');
  viewer.className = 'disk-viewer';
  const summary = create('p');
  summary.className = 'disk-viewer-summary';
  const actions = create('div');
  actions.className = 'disk-viewer-actions';
  const status = create('p');
  status.className = 'disk-editor-status';
  status.setAttribute('role', 'status');
  const menu = create('div');
  menu.className = 'action-menu disk-editor-menu';
  menu.setAttribute('popover', 'manual');
  menu.setAttribute('role', 'menu');
  menu.setAttribute('aria-label', 'Disk file actions');

  const frame = create('div');
  frame.className = 'disk-viewer-table';
  frame.tabIndex = 0;
  frame.setAttribute('role', 'region');
  frame.setAttribute('aria-label', 'Scrollable disk directory');
  const table = fileListTable('ui-file-list--compact ui-file-list--disk', ['Name', 'Type', 'Blocks', 'Bytes']);
  const instruction = data.browseOnly ? 'Select a file for details. Right-click to refresh the directory.'
    : 'Right-click selected files or empty space for available commands.';
  const details = create('p', instruction);
  details.setAttribute('aria-live', 'polite');
  const hex = value => '$' + value.toString(16).toUpperCase().padStart(4, '0');
  table.setAttribute('aria-label', 'Disk directory');
  const [body] = table.tBodies;
  frame.append(table);
  viewer.append(summary, actions, frame, status, menu);

  let busy = false;
  let anchor = null;
  const selected = new Set();
  let parentFolder;
  const rows = new Map();
  const entries = () => data.entries.filter(entry => selected.has(entry.slot));
  const native = Array.isArray(data.folders);
  const commands = [
    ['disk-dma-load', 'Load Program', 'program-command'],
    ['disk-dma-run', 'Run Program', 'program-command'],
    ['disk-mount-prg', 'Run Program\n& Mount Disk', 'program-command mount-program'],
    [null],
    ...(native ? [['up', 'Parent Folder'], ['open-folder', 'Open Folder'], ['mkdir', 'New Folder'], [null]] : []),
    ['copy', 'Copy to Clipboard'], ['paste', 'Paste from Clipboard'], ['rename', 'Rename File'],
    ['upload', 'Upload from PC'], ['download', 'Download to PC'], ['open', 'Refresh Directory'], [null], ['delete', 'Delete File']
  ];
  const enabled = command => {
    if (busy || !edit) return false;
    if (data.browseOnly) return command === 'open';
    const selection = entries();
    const program = selection.length === 1 && selection[0].type === 'PRG' && selection[0].validProgram;
    const copyable = selection.length && selection.every(entry => entry.canCopy);
    const writable = !data.editError;
    const changeable = writable && selection.length && selection.every(entry => entry.canChange);
    return {
      'disk-dma-load': program,
      'disk-dma-run': program,
      'disk-mount-prg': program && !native,
      copy: copyable, paste: writable && edit.canPaste(),
      upload: writable, download: copyable && selection.length === 1,
      rename: changeable && selection.length === 1, delete: changeable, open: true,
      up: Boolean(data.folders?.length), mkdir: native && writable,
      'open-folder': selection.length === 1 && selection[0].type === 'DIR' && selection[0].closed
    }[command];
  };
  function updateSelection() {
    for (const [slot, row] of rows) {
      row.classList.toggle('selected', selected.has(slot));
      row.setAttribute('aria-selected', String(selected.has(slot)));
    }
    const program = selected.size === 1 && entries()[0];
    details.textContent = program?.validProgram && Number.isInteger(program.programSize)
      ? `Load Address ${hex(program.loadAddress)} · End Address ${hex(program.endAddress)} · Program Size ${program.programSize.toLocaleString()} ${program.programSize === 1 ? 'byte' : 'bytes'}`
      : instruction;
    if (parentFolder) parentFolder.disabled = !enabled('up');
  }
  function select(entry, event) {
    const slot = entry.slot;
    if (event.shiftKey && anchor !== null) {
      const slots = data.entries.map(item => item.slot);
      const range = [slots.indexOf(anchor), slots.indexOf(slot)].sort((a, b) => a - b);
      if (!event.ctrlKey && !event.metaKey) selected.clear();
      for (const item of slots.slice(range[0], range[1] + 1)) selected.add(item);
    } else {
      const toggle = event.ctrlKey || event.metaKey;
      const deselect = toggle && selected.has(slot);
      if (!toggle) selected.clear();
      if (deselect) selected.delete(slot);
      else selected.add(slot);
      anchor = slot;
    }
    updateSelection();
    if (!busy) {
      const selection = entries();
      const issue = selection.find(item => item.fileError || item.programError);
      status.classList.toggle('disk-editor-error', Boolean(issue));
      status.textContent = issue ? `“${issue.name}” — ${issue.fileError || issue.programError}`
        : data.browseOnly ? statusHint()
        : selection.length > 1 ? 'Select a single valid PRG to load or run it.'
        : selection.length && selection[0].type !== 'PRG' ? 'Only PRG files can be loaded or run directly.'
        : statusHint();
    }
  }
  const windowTitle = () => `${data.editError ? 'View Directory' : 'Explore Disk'} — ${name}`;
  const statusHint = () => data.editError || edit?.clipboardHint() || '';
  function render() {
    dialog.querySelector('#viewer-title').textContent = windowTitle();
    summary.replaceChildren();
    const directory = data.folders?.length ? [name, ...data.folders].join(' / ') : data.name || name;
    appendPetscii(summary, [directory, data.id && 'ID ' + data.id,
      Number.isInteger(data.free) && data.free.toLocaleString() + ' blocks free'].filter(Boolean).join(' · '));
    if (data.mountAdvisory) summary.append('\n' + data.mountAdvisory);
    body.replaceChildren();
    rows.clear();
    for (const entry of data.entries) {
      const row = body.insertRow();
      const nameCell = row.insertCell();
      const filename = create('div');
      filename.className = 'filename';
      const label = create('span');
      appendPetscii(label, entry.name || '(unnamed)');
      label.title = entry.name || '(unnamed)';
      filename.append(createIcon(diskTypeIcons[entry.type] ?? 'file'), label);
      nameCell.append(filename);
      const type = row.insertCell();
      type.className = 'type-cell';
      type.textContent = entry.type;
      if (entry.fileError || entry.programError) {
        row.title = entry.fileError || entry.programError;
        type.textContent += ' ⚠';
      }
      const blocks = row.insertCell();
      blocks.className = 'size-cell';
      blocks.textContent = entry.blocks.toLocaleString();
      const bytes = row.insertCell();
      bytes.className = 'size-cell';
      bytes.textContent = Number.isInteger(entry.byteSize) ? entry.byteSize.toLocaleString() : '—';
      if (!edit) continue;
      rows.set(entry.slot, row);
      row.tabIndex = 0;
      row.addEventListener('click', event => select(entry, event));
      if (entry.type === 'DIR') row.addEventListener('dblclick', () => {
        select(entry, {});
        void run('open-folder');
      });
      row.addEventListener('keydown', event => {
        if (event.key === ' ' || event.key === 'Enter') {
          event.preventDefault();
          select(entry, event);
          if (event.key === 'Enter' && entry.type === 'DIR') void run('open-folder');
        }
      });
      row.addEventListener('contextmenu', event => {
        event.preventDefault();
        if (!selected.has(entry.slot)) select(entry, {});
        const rect = row.getBoundingClientRect();
        showMenu(event.clientX || rect.left, event.clientY || rect.top, row);
      });
    }
    updateSelection();
  }
  async function run(command) {
    if (!enabled(command)) return;
    if (menu.matches(':popover-open')) menu.hidePopover();
    busy = true;
    status.classList.remove('disk-editor-error');
    status.textContent = 'Working…';
    updateSelection();
    try {
      const result = await edit.perform(command, data, entries());
      if (result?.directory) {
        data = result.directory;
        selected.clear();
        anchor = null;
        render();
      }
      status.textContent = result?.message || statusHint();
    } catch (error) {
      presentProblem(status, error.message, 'preview');
      status.classList.add('disk-editor-error');
    } finally {
      busy = false;
      updateSelection();
    }
  }
  let menuOrigin;
  function dismissMenu(restoreFocus = false) {
    if (!menu.matches(':popover-open')) return;
    menu.hidePopover();
    if (restoreFocus) menuOrigin?.focus({preventScroll: true});
  }
  function dismissOutside(event) {
    if (event.button === 0 && !menu.contains(event.target)) dismissMenu();
  }
  function dismissOnEscape(event) {
    if (event.key !== 'Escape' || !menu.matches(':popover-open')) return;
    event.preventDefault();
    event.stopPropagation();
    dismissMenu(true);
  }
  function showMenu(x, y, row) {
    dismissMenu();
    menuOrigin = row ?? frame;
    menu.replaceChildren();
    let separate = false;
    for (const [command, label, className] of commands) {
      if (!command) {
        separate = menu.childElementCount > 0;
        continue;
      }
      if (!enabled(command)) continue;
      if (separate) menu.append(menuDivider());
      separate = false;
      const item = create('button', command === 'delete' && selected.size > 1 ? 'Delete Files' : label);
      item.type = 'button';
      item.setAttribute('role', 'menuitem');
      if (className) item.className = className;
      if (command === 'delete') item.classList.add('danger-text');
      item.addEventListener('click', () => {
        dismissMenu(true);
        void run(command);
      });
      menu.append(item);
    }
    if (!menu.childElementCount) return;
    menu.showPopover();
    menu.scrollTop = 0;
    positionMenu(menu, x, y);
    menu.firstElementChild.focus({preventScroll: true});
  }
  if (edit) {
    if (native) {
      parentFolder = create('button', 'Parent Folder');
      parentFolder.type = 'button';
      parentFolder.addEventListener('click', () => void run('up'));
      actions.append(parentFolder);
    }
    actions.append(details);
    viewer.addEventListener('contextmenu', event => {
      if (event.defaultPrevented || event.target.closest('button')) return;
      event.preventDefault();
      selected.clear();
      anchor = null;
      updateSelection();
      showMenu(event.clientX, event.clientY);
    });
    menu.addEventListener('contextmenu', event => event.preventDefault());
    document.addEventListener('pointerdown', dismissOutside, true);
    dialog.addEventListener('keydown', dismissOnEscape, true);
    viewer.addEventListener('keydown', event => {
      if (!(event.ctrlKey || event.metaKey) || !['c', 'v'].includes(event.key.toLowerCase())) return;
      const command = event.key.toLowerCase() === 'c' ? 'copy' : 'paste';
      if (!enabled(command)) return;
      event.preventDefault();
      void run(command);
    });
  }
  const preventClose = event => { if (busy) event.preventDefault(); };
  const closeForm = dialog.querySelector('.viewer-header form');
  dialog.addEventListener('cancel', preventClose);
  closeForm.addEventListener('submit', preventClose);
  status.textContent = statusHint();
  render();
  dialog.querySelector('#viewer-download').hidden = true;
  presentViewer(dialog, windowTitle(), viewer, invoker, () => {
    document.removeEventListener('pointerdown', dismissOutside, true);
    dialog.removeEventListener('keydown', dismissOnEscape, true);
    dialog.removeEventListener('cancel', preventClose);
    closeForm.removeEventListener('submit', preventClose);
  });
  if (initialAction) void run(initialAction);
}
