// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {renderBreadcrumb} from './breadcrumb.js';
import {fileListTable} from './file-list.js';
import {FileManager} from './model.js';

const dragType = 'application/x-64u-transfer';

export function transferPanes({backend, source, sourceFiles, sourceOrder, selection, volumes,
    move, allowClipboard, canWrite, pathSegments, entryRow, transfer, refreshSource}) {
  const action = move ? 'Move' : 'Copy';
  const origins = new FileManager(backend);
  origins.entries = sourceFiles;
  origins.order = sourceOrder;
  origins.selected = new Set(selection);
  origins.anchor = selection.at(-1) ?? null;
  const destinations = new FileManager(backend);
  const root = document.createElement('div');
  root.className = 'transfer-panes';
  const modal = document.createElement('dialog');
  modal.id = 'transfer-operation';
  modal.setAttribute('aria-labelledby', 'transfer-title');
  const title = document.createElement('h2');
  title.id = 'transfer-title';
  title.textContent = action + ' Items';
  const actions = document.createElement('div');
  actions.className = 'transfer-tools transfer-actions';
  const footer = document.createElement('div');
  footer.className = 'transfer-feedback';
  const status = document.createElement('p');
  status.className = 'transfer-status';
  status.setAttribute('role', 'status');
  const count = document.createElement('span');
  const percentage = document.createElement('span');
  const bar = document.createElement('progress');
  bar.setAttribute('aria-label', 'Transfer progress');
  footer.append(status, count, percentage, bar);
  modal.append(title, root, footer);
  let destination;
  let viewed;
  let loading = false;
  let working = false;
  let completed = false;
  let result;
  let request = 0;
  let dragging = false;
  let highlighted;

  function button(text, handler) {
    const control = document.createElement('button');
    control.type = 'button';
    control.textContent = text;
    control.addEventListener('click', handler);
    return control;
  }

  function pane(title) {
    const section = document.createElement('section');
    section.className = 'drive-card transfer-pane';
    const heading = document.createElement('h3');
    heading.textContent = title;
    const breadcrumb = document.createElement('p');
    breadcrumb.className = 'transfer-path';
    const frame = document.createElement('div');
    frame.className = 'table-frame ui-scroll-list transfer-table';
    frame.tabIndex = 0;
    frame.setAttribute('role', 'region');
    frame.setAttribute('aria-label', title + ' directory entries');
    const table = fileListTable('ui-file-list--compact');
    const [rows] = table.tBodies;
    frame.append(table);
    section.append(heading, breadcrumb, frame);
    root.append(section);
    return {breadcrumb, frame, rows};
  }

  function repaint({rows}, model, draggable = false) {
    for (const row of rows.rows) {
      const selected = model.selected.has(row.dataset.name);
      row.classList.toggle('selected', selected);
      row.setAttribute('aria-selected', String(selected));
      row.draggable = draggable && selected;
    }
  }

  function render(pane, model, emptyText, draggable = false) {
    const entries = model.ordered;
    const rows = document.createDocumentFragment();
    for (const entry of entries) rows.append(entryRow(entry));
    pane.rows.replaceChildren(rows);
    if (!entries.length) {
      const cell = pane.rows.insertRow().insertCell();
      cell.colSpan = 4;
      cell.className = 'empty';
      cell.textContent = emptyText;
    } else repaint(pane, model, draggable);
  }

  function select(pane, model, update, ready) {
    const {frame, rows} = pane;
    const change = (row, event) => {
      model.select(row.dataset.name, {toggle: event.ctrlKey || event.metaKey, range: event.shiftKey});
      update();
    };
    frame.addEventListener('click', event => {
      if (!ready() || event.target.closest('thead')) return;
      const row = event.target.closest('tr[data-name]');
      if (row) {
        row.focus({preventScroll: true});
        change(row, event);
      } else {
        frame.focus({preventScroll: true});
        model.selectAll(false);
        update();
      }
    });
    frame.addEventListener('keydown', event => {
      if (!ready()) return;
      const row = event.target.closest('tr[data-name]');
      if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'a') {
        event.preventDefault();
        model.selectAll(true);
        update();
      } else if (event.key === ' ' && row) {
        event.preventDefault();
        change(row, event);
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const next = !row ? rows.querySelector('[data-name]') :
          event.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling;
        next?.focus();
      }
    });
  }

  const left = pane('Source');
  const right = pane('Destination');
  renderBreadcrumb(left.breadcrumb, pathSegments(source));
  const storage = document.createElement('select');
  storage.setAttribute('aria-label', 'Destination storage volume');
  for (const volume of volumes) storage.add(new Option(volume.label, volume.id));
  const parent = button('Parent Folder', () => void navigate({...viewed, path: viewed.path.slice(0, -1)}));
  const open = button('Open Folder', () => void openFolder([...destinations.selected][0]));
  const tools = document.createElement('div');
  tools.className = 'transfer-tools';
  tools.append(storage, parent, open);
  right.breadcrumb.before(tools);

  const clipboard = allowClipboard ? button('Copy to Clipboard', () => {
    result = {clipboard: true, names: [...origins.selected]};
    modal.close();
  }) : null;
  const accept = button(action + ' to Destination', () => void transferTo(destination));
  accept.className = 'primary';
  let controller;
  const close = button('Cancel', () => {
    if (!working) modal.close();
    else if (controller) {controller.abort();close.disabled=true;showStatus('Stopping transfer…');}
  });
  if (clipboard) actions.append(clipboard);
  actions.append(accept, close);
  left.breadcrumb.before(actions);
  modal.addEventListener('cancel', event => {
    if (working) event.preventDefault();
  });

  function showStatus(message = 'Ready', error = false) {
    if (error) presentProblem(status, message, 'transfer');
    else status.textContent = message;
    status.classList.toggle('transfer-error', error);
  }

  function resetProgress(running = false) {
    count.textContent = '0 items processed';
    percentage.textContent = '—';
    if (running) bar.removeAttribute('value');
    else bar.value = 0;
  }

  function reportProgress(done, total, unit = 'items') {
    if (!Number.isInteger(done) || !Number.isInteger(total) || total <= 0) return;
    bar.max = total;
    bar.value = done;
    count.textContent = done.toLocaleString() + ' of ' + total.toLocaleString() + ' '+unit;
    percentage.textContent = Math.floor(done / total * 100) + '%';
  }

  function targetAllowed(target) {
    if (!target || !canWrite(target.volume, target.path)) return false;
    if (target.volume !== source.volume) return true;
    if (!source.path.every((part, index) => part === target.path[index])) return true;
    if (target.path.length === source.path.length) return false;
    const child = target.path[source.path.length];
    return !origins.selected.has(child) || !origins.entries.some(entry => entry.name === child && entry.directory);
  }

  function browsable(name) {
    return destinations.entries.some(entry => entry.name === name && (entry.directory || entry.browseDnp));
  }

  function update() {
    const locked = loading || working;
    accept.disabled = completed || locked || !origins.selected.size || !targetAllowed(destination);
    close.disabled = working && (!controller || controller.signal.aborted);
    storage.disabled = locked;
    right.breadcrumb.inert = locked;
    parent.disabled = locked || !viewed?.path.length;
    open.disabled = locked || destinations.selected.size !== 1 || !browsable([...destinations.selected][0]);
    if (clipboard) {
      clipboard.hidden = origins.entries.some(entry => entry.directory && origins.selected.has(entry.name));
      clipboard.disabled = completed || working || !origins.selected.size;
    }
    repaint(left, origins, !working && !completed);
    repaint(right, destinations);
  }

  async function navigate(next) {
    const active = ++request;
    loading = true;
    viewed = next;
    destination = undefined;
    clearHighlight();
    if (!completed) showStatus();
    renderBreadcrumb(right.breadcrumb, pathSegments(next),
      index => navigate({...next, path: next.path.slice(0, index)}));
    destinations.entries = [];
    destinations.selectAll(false);
    render(right, destinations, 'Loading directory…');
    update();
    try {
      const files = await backend.list(next);
      if (active !== request || !root.isConnected) return;
      destination = next;
      destinations.entries = files;
      right.frame.scrollTop = 0;
      render(right, destinations, 'This folder is empty.');
    } catch (error) {
      if (active !== request || !root.isConnected) return;
      showStatus(error.message, true);
      render(right, destinations, 'Directory unavailable.');
    } finally {
      if (active === request && root.isConnected) {
        loading = false;
        update();
      }
    }
  }

  function openFolder(name) {
    if (!loading && !working && destination && browsable(name)) {
      return navigate({...destination, path: [...destination.path, name]});
    }
  }

  storage.addEventListener('change', () => void navigate({volume: storage.value, path: []}));
  right.frame.addEventListener('dblclick', event => {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey) {
      void openFolder(event.target.closest('tr[data-name]')?.dataset.name);
    }
  });
  right.frame.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      void openFolder(event.target.closest('tr[data-name]')?.dataset.name);
    }
  });
  select(left, origins, update, () => !working && !completed && !dragging);
  select(right, destinations, update, () => !loading && !working && !dragging);

  function clearHighlight() {
    highlighted?.classList.remove('transfer-drop-target');
    highlighted = undefined;
  }

  function endDrag() {
    dragging = false;
    clearHighlight();
  }

  left.frame.addEventListener('dragstart', event => {
    const row = event.target.closest('tr[data-name]');
    if (working || completed || !row || !origins.selected.has(row.dataset.name)) {
      event.preventDefault();
      return;
    }
    dragging = true;
    event.dataTransfer.effectAllowed = move ? 'move' : 'copy';
    event.dataTransfer.setData(dragType, action);
  });
  left.frame.addEventListener('dragend', endDrag);
  right.frame.addEventListener('dragleave', event => {
    if (!right.frame.contains(event.relatedTarget)) clearHighlight();
  });

  function dropTarget(event) {
    if (!dragging || loading || working || completed || !destination || !event.dataTransfer.types.includes(dragType)) return null;
    const row = event.target.closest('tr[data-name]');
    const folder = row && browsable(row.dataset.name);
    const target = folder ? {...destination, path: [...destination.path, row.dataset.name]} : destination;
    return targetAllowed(target) ? {target, highlight: folder ? row : right.frame} : null;
  }

  right.frame.addEventListener('dragover', event => {
    const drop = dropTarget(event);
    if (drop?.highlight !== highlighted) clearHighlight();
    if (!drop) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = move ? 'move' : 'copy';
    highlighted = drop.highlight;
    highlighted.classList.add('transfer-drop-target');
  });
  right.frame.addEventListener('drop', event => {
    const drop = dropTarget(event);
    endDrag();
    if (!drop) return;
    event.preventDefault();
    void transferTo(drop.target);
  });

  async function transferTo(target) {
    if (loading || working || completed || !origins.selected.size || !targetAllowed(target)) return;
    const names = [...origins.selected];
    const entries = origins.entries.filter(entry => origins.selected.has(entry.name));
    working = true;
    update();
    try {
      if (target !== destination) {
        await navigate(target);
        if (!destination) return;
      }
      showStatus('Checking destination…');
      if ([source,target].some(place=>place.volume.startsWith('remote:'))) controller=new AbortController();
      const outcome = await transfer({signal:controller?.signal,destination: target, names, entries, reportProgress,
        onStart: () => {
          update();
          resetProgress(true);
          showStatus(move ? 'Moving files…' : 'Copying files…');
        }});
      completed = outcome.completed;
      if (!outcome.attempted) {
        showStatus(outcome.error || 'Ready', Boolean(outcome.error));
        return;
      }

      showStatus('Refreshing directories…');
      const [sourceResult, destinationResult] = await Promise.allSettled([refreshSource(), backend.list(target)]);
      if (sourceResult.status === 'fulfilled') {
        origins.entries = sourceResult.value;
        origins.filter('', '');
        render(left, origins, 'This folder is empty.');
      }
      if (destinationResult.status === 'fulfilled') {
        destinations.entries = destinationResult.value;
        destinations.filter('', '');
        render(right, destinations, 'This folder is empty.');
      }
      const refreshError = sourceResult.status === 'rejected' ? sourceResult.reason.message :
        destinationResult.status === 'rejected' ? destinationResult.reason.message : '';
      if (completed) {
        if (controller) reportProgress(names.length,names.length);
        close.textContent = 'Close';
        close.classList.add('ui-action-button');
        showStatus(refreshError ? 'Transfer complete. Could not refresh: ' + refreshError : 'Transfer complete.', Boolean(refreshError));
      } else {
        if (!bar.hasAttribute('value')) bar.value = 0;
        showStatus(outcome.error || 'The transfer did not complete.', true);
      }
    } catch (error) {
      showStatus(error.message, true);
    } finally {
      controller=undefined;
      working = false;
      update();
      close.focus({preventScroll: true});
    }
  }

  render(left, origins, 'This folder is empty.', true);
  const initial = {volume: volumes.some(volume => volume.id === source.volume) ? source.volume : volumes[0].id, path: []};
  storage.value = initial.volume;
  // Both lists share a width. Reserve space for the platform's horizontal scrollbar when present.
  const listSize = new ResizeObserver(([entry]) => {
    const scrollbarHeight = entry.borderBoxSize[0].blockSize - entry.contentBoxSize[0].blockSize;
    root.style.setProperty('--transfer-scrollbar-height', scrollbarHeight + 'px');
  });
  document.body.append(modal);
  listSize.observe(left.frame);
  const closed = new Promise(resolve => modal.addEventListener('close', () => {
    listSize.disconnect();
    modal.remove();
    resolve(result);
  }, {once: true}));
  resetProgress();
  modal.showModal();
  void navigate(initial);
  return closed;
}
