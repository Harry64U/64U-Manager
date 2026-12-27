// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem} from './user-messages.js';
import {activityAnchor} from './dialog.js';
import {FileManager, formatSize, formatStoragePath, formatStoragePathMessage, typeOf} from './model.js';
import {printJobsPdf} from './print-pdf.js';
import {zoomableImage} from './viewer.js';

const fields = {
  enabled: 'Printer', device: 'Device Number',
  emulation: 'Printer Emulation', commodore: 'Character Set', epson: 'Character Set', ibm: 'Character Set',
  density: 'Ink Density', height: 'Page Height (Lines)', margin: 'Top Margin (Lines)',
  format: 'Output Format'
};
const png = name => /\.png$/i.test(name);

function rawPrintText(bytes) {
  // RAW jobs contain IEC PETSCII bytes, including printer commands.
  return Array.from(bytes, byte => {
    if (byte === 13) return '\n';
    if (byte === 0x7d) return '|';
    if (byte >= 0xc1 && byte <= 0xda) return String.fromCharCode(byte - 0x80);
    if (byte >= 0x41 && byte <= 0x5a) return String.fromCharCode(byte + 0x20);
    return byte >= 0x20 && byte <= 0x7e ? String.fromCharCode(byte) : '';
  }).join('');
}

export function createPrinterPanel({page, backend, dialog, pickDirectory, saveDownload, showActivity, showPageRefresh, framedSelect, icon}) {
  const get = id => page.querySelector('#printer-' + id);
  const refreshSettings = get('refresh-settings');
  const refreshJobs = get('refresh-jobs');
  const printTest = get('test');
  const jobsPanel = activityAnchor(printTest);
  const settingsPanel = activityAnchor(refreshSettings);
  const settingsFields = get('settings-fields');
  const prefixForm = get('prefix-form');
  const prefix = get('prefix');
  const directory = get('directory');
  const outputStatus = get('output-status');
  const browse = get('browse');
  const createDirectory = get('create-directory');
  const jobsList = get('jobs-list');
  const listFrame = jobsList.closest('.table-frame');
  const jobsNote = get('jobs-note');
  const error = get('error');
  const previewClose = document.createElement('button');
  previewClose.type = 'button';
  previewClose.id = 'printer-preview-close';
  previewClose.className = 'ui-center-content';
  previewClose.textContent = 'Close';
  const previewStatus = get('preview-status');
  const previewImage = get('preview-image');
  const actions = Object.fromEntries(['download', 'pdf', 'delete'].map(id => [id, get(id)]));
  let address;
  let settings;
  let explorerPower=false;
  let jobs;
  let busy = false;
  const jobFiles = new FileManager(backend);
  let previewJob;
  let previewRequest;
  let releasePreview;

  function output(value = '') {
    const slash = value.lastIndexOf('/');
    directory.textContent = slash >= 0 ? formatStoragePath(value.slice(0, slash)) : '';
    directory.title = directory.textContent;
    prefix.value = value.slice(slash + 1);
  }

  function drawSettings() {
    settingsFields.replaceChildren();
    if (!settings) return;
    const emulation = settings.emulation.current;
    const charset = emulation.startsWith('Epson') ? 'epson' : emulation.startsWith('IBM') ? 'ibm' : 'commodore';
    for (const [key, title] of Object.entries(fields)) {
      if (['commodore', 'epson', 'ibm'].includes(key) && charset !== key) continue;
      const {current, values, min, max} = settings[key];
      const label = document.createElement(key === 'enabled' ? 'div' : 'label');
      label.className = 'ui-labeled-field ui-input-frame';
      label.dataset.printerField = key;
      const text = document.createElement('span');
      text.textContent = title;
      label.append(text);
      let control;
      if (key === 'enabled') {
        control = document.createElement('button');
        control.type = 'button';
        control.className = 'state-switch';
        control.setAttribute('role', 'switch');
        control.setAttribute('aria-label', 'Printer');
        const enabled = current === 'Enabled';
        control.setAttribute('aria-checked', String(enabled));
        control.textContent = enabled ? 'ON' : 'OFF';
        control.addEventListener('click', () => change(key, enabled ? 'Disabled' : 'Enabled'));
      } else if (values || key === 'device') {
        control = document.createElement('select');
        for (const value of values ?? [min, max]) control.add(new Option(value, value));
        control.value = current;
        control.addEventListener('change', () => change(key, key === 'device' ? Number(control.value) : control.value));
      } else {
        control = document.createElement('input');
        control.type = 'number';
        control.min = min;
        control.max = max;
        control.value = current;
        control.required = true;
        control.addEventListener('change', () => {
          if (control.reportValidity()) void change(key, control.valueAsNumber);
          else control.value = current;
        });
      }
      label.append(control.tagName === 'SELECT' ? framedSelect(control) : control);
      settingsFields.append(label);
    }
  }

  function chosen() {
    return jobFiles.ordered.filter(file => jobFiles.selected.has(file.name)).map(file => file.name);
  }

  function controls() {
    const disabled = !address || busy;
    const names = chosen();
    refreshSettings.disabled = refreshJobs.disabled = disabled;
    printTest.disabled = disabled || settings?.enabled.current !== 'Enabled' || !jobs || Boolean(jobs.missingDirectory);
    const locked = item => disabled || !item || item.readOnly || item.readonly ||
      item.writable === false || item.disabled || item.enabled === false;
    for (const control of settingsFields.querySelectorAll('select,input,button')) {
      const field = control.closest('[data-printer-field]')?.dataset.printerField;
      control.disabled = locked(settings?.[field]);
    }
    browse.disabled = prefix.disabled = prefixForm.querySelector('button').disabled = locked(settings?.output);
    createDirectory.hidden = !jobs?.missingDirectory;
    createDirectory.disabled = disabled;
    for (const row of jobsList.rows) {
      const selected = jobFiles.selected.has(row.dataset.name);
      row.classList.toggle('selected', selected);
      row.setAttribute('aria-selected', String(selected));
    }
    actions.download.disabled = actions.delete.disabled = disabled || !names.length;
    actions.pdf.disabled = disabled || !names.length || !names.every(png);
    const job = names.length === 1 ? jobFiles.entries.find(file => file.name === names[0]) : undefined;
    void showPreview(job);
  }

  async function showPreview(job) {
    if (job === previewJob) return;
    previewJob = job;
    previewRequest?.abort();
    releasePreview?.();
    releasePreview = undefined;
    previewImage.replaceChildren();
    previewImage.hidden = true;
    previewStatus.hidden = false;
    previewStatus.textContent = job ? 'Loading print preview…' : 'Select a print job to preview';
    if (!job) return;

    const controller = new AbortController();
    previewRequest = controller;
    const {signal} = controller;
    let url;
    try {
      const {data} = await backend.download(jobs.location, [job.name], undefined, {signal});
      signal.throwIfAborted();
      if (png(job.name)) {
        url = URL.createObjectURL(data.slice(0, data.size, 'image/png'));
        const image = document.createElement('img');
        image.alt = job.name;
        image.src = url;
        await image.decode();
        signal.throwIfAborted();
        const {view, cleanup} = zoomableImage(image, {fitFirst: true});
        view.querySelector('.image-preview-toolbar').append(previewClose);
        const imageURL = url;
        releasePreview = () => {
          cleanup();
          URL.revokeObjectURL(imageURL);
        };
        url = undefined;
        previewImage.replaceChildren(view);
      } else {
        const content = new Uint8Array(await data.arrayBuffer());
        signal.throwIfAborted();
        const text = document.createElement('pre');
        text.tabIndex = 0;
        text.className = 'table-frame';
        text.textContent = /\.txt$/i.test(job.name)
          ? new TextDecoder('iso-8859-1').decode(content).replace(/\r\n?/g, '\n')
          : rawPrintText(content);
        const view = document.createElement('div');
        view.className = 'printer-text-preview';
        const close = previewClose.cloneNode(true);
        close.removeAttribute('id');
        close.classList.add('ui-action-button');
        close.addEventListener('click', () => previewClose.click());
        view.append(close, text);
        previewImage.replaceChildren(view);
      }
      previewImage.hidden = false;
      previewStatus.hidden = true;
    } catch (failure) {
      if (!signal.aborted) presentProblem(previewStatus, failure.message || 'Could not display this print job.', 'preview');
    } finally {
      if (url) URL.revokeObjectURL(url);
      if (previewRequest === controller) previewRequest = undefined;
    }
  }

  function drawJobs() {
    jobsList.replaceChildren();
    jobsNote.textContent = !address ? 'Connect to the C64U to manage the printer.' :
      jobs && !jobs.missingDirectory && !jobs.files.length ? 'No print jobs for this output prefix.' : '';
    for (const file of jobFiles.ordered) {
      const row = jobsList.insertRow();
      row.dataset.name = file.name;
      row.tabIndex = -1;
      const filename = document.createElement('div');
      filename.className = 'filename';
      const name = document.createElement('span');
      name.textContent = name.title = file.name;
      filename.append(icon(typeOf(file).icon), name);
      row.insertCell().append(filename);
      const size = row.insertCell();
      size.className = 'size-cell';
      size.textContent = formatSize(file.size);
    }
  }

  function selectRow(row, event) {
    jobFiles.select(row.dataset.name, {toggle: event.ctrlKey || event.metaKey, range: event.shiftKey});
    controls();
  }

  previewClose.addEventListener('click', () => {
    jobFiles.selectAll(false);
    controls();
    previewStatus.hidden = true;
    listFrame.focus({preventScroll: true});
  });

  listFrame.addEventListener('click', event => {
    if (!address || busy || dialog.active || event.target.closest('thead')) return;
    const row = event.target.closest('tr[data-name]');
    if (row) {
      row.focus({preventScroll: true});
      selectRow(row, event);
    } else {
      listFrame.focus({preventScroll: true});
      jobFiles.selectAll(false);
      controls();
    }
  });

  listFrame.addEventListener('keydown', event => {
    if (!address || busy || dialog.active) return;
    const row = event.target.closest('tr[data-name]');
    if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'a') {
      event.preventDefault();
      jobFiles.selectAll(true);
      controls();
    } else if (event.key === ' ' && row) {
      event.preventDefault();
      selectRow(row, event);
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const next = !row ? jobsList.rows[0] :
        event.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling;
      next?.focus();
    }
  });

  function applyJobs(result) {
    directory.textContent = formatStoragePath(result.output.slice(0, result.output.lastIndexOf('/')));
    if (jobs?.output !== result.output) {
      jobFiles.selectAll(false);
      listFrame.scrollTop = 0;
    }
    jobFiles.entries = result.files;
    jobFiles.filter('', '');
    jobs = result;
  }

  async function loadJobs(target) {
    try {
      const result = await backend.request('printer-jobs');
      if (address !== target) return;
      applyJobs(result);
    } catch (failure) {
      jobs = undefined;
      jobFiles.entries = [];
      jobFiles.selectAll(false);
      throw failure;
    } finally {
      drawJobs();
    }
  }

  async function run(work, activity, cancel, background = false, host = jobsPanel) {
    const explorer=page.hidden && (settingsFields.closest('.explorer-window') || explorerPower);
    if (!address || busy || (page.hidden && !background && !explorer) || dialog.active) return;
    const target = address;
    busy = true;
    error.hidden = true;
    outputStatus.textContent = '';
    controls();
    const finish = background ? null : typeof activity === 'function' ? activity() : showActivity(activity, host, cancel);
    try {
      await work(target);
    } catch (failure) {
      if (explorer && !background) {
        await dialog.show({title:'Unable to update printer',note:failure.message,accept:'Close',dismissOnly:true,panelChrome:true});
      }
      presentProblem(error, failure.message, 'printing');
      error.hidden = false;
    } finally {
      finish?.();
      busy = false;
      if (error.hidden && jobs?.missingDirectory) {
        presentProblem(error, jobs.error || 'Print folder missing', 'folder');
        error.hidden = false;
      }
      controls();
      if (address && address !== target) void refresh();
    }
  }

  function refresh({background = false, host = page} = {}) {
    return run(async target => {
      const result = await backend.request('printer-status');
      if (address !== target) return;
      settings = result;
      output(result.output.current);
      drawSettings();
      await loadJobs(target);
    }, () => showPageRefresh(host), undefined, background);
  }

  function change(field, value) {
    return run(async target => {
      try {
        const setting = await backend.request('printer-change', {field, value, expected:settings[field].current});
        if (address === target) settings[field] = setting;
      } finally {
        drawSettings();
      }
    }, 'Updating printer', undefined, false, settingsPanel);
  }

  async function changeOutput(target, location) {
    const expected = Object.fromEntries(Object.entries(settings).map(([key,field])=>[key,field.current]));
    const name = prefix.value;
    const temporary = !!settingsFields.closest('.explorer-window');
    if (temporary && !await dialog.show({title:'Apply printer output?',
      note:'Printing may pause. This changes the current session only.',accept:'Apply',focusCancel:true})) return;
    if (!temporary && !await dialog.show({title:'Save Printer Settings to flash?',
      note:'This persists the entire printer category, including previous live edits, even if the output path is unchanged. Printing may pause. Flash cannot be automatically undone.',
      accept:'Save to flash', focusCancel:true}) || address !== target) return;
    const result = await backend.request('printer-output', {location, prefix:name, expected, ...(temporary ? {sessionOnly:true} : {confirmFlash:true})});
    if (address !== target) return;
    settings.output = result;
    output(result.current);
    outputStatus.textContent = (temporary ? 'Printer output applied to ' : 'Printer output saved to ') + formatStoragePath(result.current);
    await loadJobs(target);
  }

  refreshSettings.addEventListener('click', () => refresh({host: settingsPanel}));
  refreshJobs.addEventListener('click', () => run(loadJobs, () => showPageRefresh(jobsPanel)));
  browse.addEventListener('click', () => run(async target => {
    const location = await pickDirectory(jobs?.location);
    if (location && target === address) await changeOutput(target, location);
  }));
  createDirectory.addEventListener('click', () => run(async target => {
    const {missingDirectory: path, output: expected} = jobs;
    const confirmed = await dialog.show({
      title: 'Create Printer Output Folder?',
      note: formatStoragePath(path),
      accept: 'Create Folder', focusCancel: true
    });
    if (!confirmed || address !== target) return;
    const result = await backend.request('printer-create-output', {expected, path});
    if (address !== target) return;
    applyJobs(result);
    drawJobs();
    outputStatus.textContent = 'Printer output folder created: ' + formatStoragePath(path);
  }));
  prefixForm.addEventListener('submit', event => {
    event.preventDefault();
    void run(target => changeOutput(target), 'Updating printer output', undefined, false, settingsPanel);
  });

  printTest.addEventListener('click', async () => {
    if (printTest.disabled || dialog.active) return;
    const target = address;
    const format = settings.format.current;
    const output = jobs.output;
    const confirmed = await dialog.show({
      title: 'Print Test',
      note: 'The Printer Test Will Clear the C64 Memory',
      accept: 'Print Test', centered: true, focusCancel: true, footerActions: true
    });
    if (!confirmed || target !== address) return;
    await run(async current => {
      const name = await backend.request('printer-test', {confirmed: true, format, output});
      await loadJobs(current);
      if (address === current) jobFiles.select(name);
    }, () => showActivity('Printing Test Page Please Wait', jobsPanel, undefined, 'ui-page-refresh-activity'));
  });

  actions.download.addEventListener('click', () => run(async target => {
    const result = await backend.download(jobs.location, chosen());
    if (address === target) saveDownload(result.data, result.name);
  }, 'Preparing download'));
  async function* selectedPages(target, signal) {
    const location = jobs.location;
    for (const name of chosen()) {
      signal.throwIfAborted();
      const result = await backend.download(location, [name], undefined, {signal});
      if (address !== target) throw new Error('The C64U connection changed while loading print pages.');
      yield result;
    }
  }

  actions.pdf.addEventListener('click', () => {
    const controller = new AbortController();
    const {signal} = controller;
    void run(async target => {
      try {
        const pdf = await printJobsPdf(selectedPages(target, signal));
        if (!signal.aborted && address === target) saveDownload(pdf, 'C64U Print Jobs.pdf');
      } catch (failure) {
        if (!signal.aborted) throw failure;
      }
    }, 'Preparing PDF', () => controller.abort());
  });
  actions.delete.addEventListener('click', () => run(async target => {
    const names = chosen();
    const location = jobs.location;
    const confirmed = await dialog.show({
      title: 'Delete Print Jobs',
      note: 'Permanently delete ' + (names.length === 1 ? names[0] : names.length + ' selected print jobs') + '?',
      accept: 'Delete', destructive: true
    });
    if (!confirmed || target !== address) return;
    await backend.remove(location, names);
    await loadJobs(target);
  }));

  drawJobs();
  return {
    refresh,
    async setPower(on) {
      if (!address || busy) throw Error('Wait for Print Manager to finish connecting.');
      explorerPower=true;
      try {
        const target=address;
        const latest=await backend.request('printer-status');
        if (busy || address!==target || latest.enabled.current!==(on?'Disabled':'Enabled'))
          throw Error('The printer changed. Choose Refresh before trying again.');
        settings=latest;
        drawSettings();
        controls();
        const button=settingsFields.querySelector('[data-printer-field="enabled"] button');
        if (!button || button.disabled) throw Error('Printer controls are unavailable. Choose Refresh.');
        await change('enabled',on?'Enabled':'Disabled');
      } finally {
        explorerPower=false;
      }
    },
    setAddress(next) {
      if (address === next) return;
      address = next;
      settings = jobs = undefined;
      jobFiles.entries = [];
      jobFiles.selectAll(false);
      output();
      drawSettings();
      drawJobs();
      error.hidden = true;
      outputStatus.textContent = '';
      controls();
      if (address) void refresh();
    }
  };
}
