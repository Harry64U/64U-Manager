// SPDX-License-Identifier: CC0-1.0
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
  frame.className = 'disk-viewer-table archive-viewer';
  frame.tabIndex = 0;
  frame.setAttribute('aria-label', 'ZIP contents');
  const table = document.createElement('table');
  const header = table.createTHead().insertRow();
  for (const title of ['Location in ZIP', 'Size']) {
    const cell = document.createElement('th');
    cell.textContent = title;
    header.append(cell);
  }
  const rows = table.createTBody();
  for (const entry of entries) {
    const row = rows.insertRow();
    row.insertCell().textContent = entry.name;
    row.insertCell().textContent = entry.directory ? 'Folder' : formatSize(entry.size);
  }
  if (!entries.length) rows.insertRow().insertCell().textContent = 'This ZIP is empty.';
  frame.append(table);
  presentViewer(dialog, name, frame, invoker);
}

export function showProperties(dialog, details, invoker) {
  dialog.querySelector('#viewer-download').hidden = true;
  presentViewer(dialog, 'Properties', details, invoker);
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
      report(error.message);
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
  presentViewer(dialog, name, media, invoker, () => {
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

const diskTypeIcons = {PRG: 'program', SEQ: 'seq', USR: 'usr', REL: 'rel'};

export function showDiskViewer(dialog, name, data, createIcon, invoker) {
  const create = (tag, text) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const viewer = create('div');
  viewer.className = 'disk-viewer';
  const summary = create('p');
  summary.className = 'disk-viewer-summary';
  appendPetscii(summary, [data.name || name, data.id && 'ID ' + data.id,
    Number.isInteger(data.free) && data.free.toLocaleString() + ' blocks free'].filter(Boolean).join(' · '));
  const frame = create('div');
  frame.className = 'disk-viewer-table';
  frame.tabIndex = 0;
  frame.setAttribute('role', 'region');
  frame.setAttribute('aria-label', 'Scrollable disk directory');
  const table = create('table');
  table.setAttribute('aria-label', 'Disk directory');
  const headings = table.createTHead().insertRow();
  for (const heading of ['Name', 'Type', 'Blocks']) {
    const cell = create('th', heading);
    cell.scope = 'col';
    headings.append(cell);
  }
  const body = table.createTBody();
  for (const entry of data.entries) {
    const row = body.insertRow();
    const nameCell = row.insertCell();
    const filename = create('div');
    filename.className = 'filename';
    const label = create('span');
    appendPetscii(label, entry.name || '(unnamed)');
    filename.append(createIcon(diskTypeIcons[entry.type] ?? 'file'), label);
    nameCell.append(filename);
    row.insertCell().textContent = entry.type;
    row.insertCell().textContent = entry.blocks.toLocaleString();
  }
  frame.append(table);
  viewer.append(summary, frame);
  dialog.querySelector('#viewer-download').hidden = true;
  presentViewer(dialog, name, viewer, invoker);
}
