// SPDX-License-Identifier: GPL-2.0-or-later
import {technicalDetails, explainProblem} from './user-messages.js';
import {positionDropdown} from './dialog.js';
import {immediateHistory} from './immediate-history.js';
import {autoNumberBasicV2, immediateLines, basicLetterKey, detokenizeBasicV2, invalidBasicV2Prg, maxBasicV2PrgBytes, tokenizeBasicV2} from './basic-v2.js';

const c64ColorNames = [
  'Black', 'White', 'Red', 'Cyan', 'Purple', 'Green', 'Blue', 'Yellow',
  'Orange', 'Brown', 'Light Red', 'Dark Gray', 'Medium Gray', 'Light Green', 'Light Blue', 'Light Gray'
];

function bindColorMenu(trigger, defaultColor, applyColor) {
  const menu = document.getElementById(trigger.getAttribute('popovertarget'));
  const storageKey = '64u-manager.basic-workshop.' + trigger.dataset.basicColor + '-color';
  let saved;
  try {
    saved = localStorage.getItem(storageKey);
  } catch {
    // The picker remains usable without browser storage.
  }
  let selected;
  let preview;
  const options = c64ColorNames.map(name => {
    const value = name.toLowerCase().replaceAll(' ', '-');
    const option = document.createElement('button');
    option.type = 'button';
    option.tabIndex = -1;
    option.value = value;
    option.setAttribute('role', 'menuitemradio');
    const colorSwatch = document.createElement('span');
    colorSwatch.className = 'ui-color-swatch';
    colorSwatch.setAttribute('aria-hidden', 'true');
    colorSwatch.dataset.c64Color = value;
    option.append(colorSwatch, name);
    option.addEventListener('focus', () => highlight(option));
    option.addEventListener('pointerenter', () => option.focus({preventScroll: true}));
    option.addEventListener('click', () => {
      paintSelection(option);
      try {
        localStorage.setItem(storageKey, value);
      } catch {
        // The committed choice remains active for the session.
      }
      menu.hidePopover();
      trigger.focus({preventScroll: true});
    });
    menu.append(option);
    return option;
  });

  function paintSelection(option) {
    selected?.setAttribute('aria-checked', 'false');
    selected = option;
    selected.setAttribute('aria-checked', 'true');
    trigger.parentElement.dataset.c64Color = selected.value;
    trigger.title = selected.textContent;
    applyColor(selected.value);
  }

  function highlight(option) {
    if (!menu.matches(':popover-open')) return;
    preview?.removeAttribute('data-preview');
    preview = option;
    preview.setAttribute('data-preview', '');
    applyColor(option.value);
  }

  for (const option of options) option.setAttribute('aria-checked', 'false');
  paintSelection(options.find(option => option.value === saved) ??
    options.find(option => option.value === defaultColor));

  menu.addEventListener('beforetoggle', event => {
    const open = event.newState === 'open';
    trigger.setAttribute('aria-expanded', String(open));
    if (!open) {
      preview?.removeAttribute('data-preview');
      preview = undefined;
      applyColor(selected.value);
    }
  });
  menu.addEventListener('toggle', () => {
    if (!menu.matches(':popover-open')) return;
    positionDropdown(menu, trigger);
    selected.focus();
  });
  trigger.addEventListener('keydown', event => {
    if (!['ArrowDown', 'ArrowUp'].includes(event.key) || menu.matches(':popover-open')) return;
    event.preventDefault();
    menu.showPopover({source: trigger});
  });
  menu.addEventListener('keydown', event => {
    const {key} = event;
    if (key === 'Escape' || key === 'Tab') {
      if (key === 'Escape') event.preventDefault();
      menu.hidePopover();
      trigger.focus({preventScroll: true});
      return;
    }
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(key)) return;
    event.preventDefault();
    const index = options.indexOf(document.activeElement);
    const next = key === 'Home' ? 0 : key === 'End' ? options.length - 1 :
      (index + (key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
    options[next].focus();
  });
  menu.addEventListener('focusout', event => {
    if (menu.matches(':popover-open') && !menu.contains(event.relatedTarget) && event.relatedTarget !== trigger)
      menu.hidePopover();
  });
}

function createBlockCaret(editor) {
  const layer = document.createElement('div');
  layer.className = 'basic-workshop-caret-layer';
  layer.setAttribute('aria-hidden', 'true');
  const mirror = document.createElement('span');
  mirror.className = 'basic-workshop-caret-mirror';
  const text = mirror.appendChild(document.createTextNode(''));
  const caret = document.createElement('span');
  caret.className = 'basic-workshop-caret';
  caret.hidden = true;
  layer.append(mirror, caret);
  editor.after(layer);
  const range = document.createRange();
  const segmenter = new Intl.Segmenter();
  let source;
  let graphemes;
  let frame;
  let composing = false;

  function update() {
    frame = undefined;
    if (document.activeElement !== editor || editor.readOnly || composing ||
        editor.selectionStart !== editor.selectionEnd || !editor.getClientRects().length) {
      caret.hidden = true;
      return;
    }
    layer.dataset.characterMode = editor.dataset.characterMode;
    if (editor.dataset.c64Color) layer.dataset.c64Color = editor.dataset.c64Color;
    const position = editor.selectionStart;
    if (source !== editor.value) {
      source = editor.value;
      graphemes = segmenter.segment(source);
      // Keep an addressable position after a trailing newline.
      text.data = source + '\u200b';
    }
    const glyph = graphemes.containing(position);
    const start = glyph?.index ?? position;
    range.setStart(text, 0);
    range.setEnd(text, 1);
    const first = range.getBoundingClientRect();
    range.setStart(text, start);
    range.setEnd(text, start + (glyph?.segment.length ?? 1));
    const rect = range.getBoundingClientRect();
    const box = layer.getBoundingClientRect();
    const line = parseFloat(getComputedStyle(layer).lineHeight);
    caret.textContent = glyph?.segment.trim() ? glyph.segment : '';
    caret.style.transform = `translate(${rect.left - box.left - editor.scrollLeft}px, ${Math.round((rect.top - first.top) / line) * line - editor.scrollTop}px)`;
    caret.hidden = false;
  }

  function schedule() {
    frame ??= requestAnimationFrame(update);
  }
  for (const event of ['focus', 'blur', 'input', 'select', 'keyup', 'click', 'scroll', 'selectionchange']) {
    editor.addEventListener(event, schedule);
  }
  editor.addEventListener('compositionstart', () => {
    composing = true;
    schedule();
  });
  editor.addEventListener('compositionend', () => {
    composing = false;
    schedule();
  });
  new ResizeObserver(schedule).observe(layer);
  document.fonts.ready.then(schedule);
  return schedule;
}

export function createBasicWorkshop({page, dialog, backend, pickProgram, saveProgram, showActivity}) {
  const editor = page.querySelector('textarea');
  const updateCaret = createBlockCaret(editor);
  const status = page.querySelector('.basic-workshop-status');
  const panel = page.querySelector('.basic-workshop-panel');
  const palette = page.querySelector('#basic-special-characters');
  const controls = [...page.querySelectorAll('button[data-basic]')];
  for (const trigger of page.querySelectorAll('[data-basic-color]')) {
    const screenColor = trigger.dataset.basicColor === 'screen';
    const target = screenColor ? editor.parentElement : editor;
    const paletteTarget = screenColor ? palette.parentElement : palette;
    bindColorMenu(trigger, screenColor ? 'blue' : 'light-gray', color => {
      target.dataset.c64Color = paletteTarget.dataset.c64Color = color;
      updateCaret();
    });
  }

  const characterMode = page.querySelector('#basic-character-mode');
  const characterModeKey = '64u-manager.basic-workshop.character-mode';
  let uppercaseGraphics = true;
  try {
    uppercaseGraphics = localStorage.getItem(characterModeKey) !== 'lowercase';
  } catch {
    // Default to uppercase/graphics when browser storage is unavailable.
  }
  function showCharacterMode() {
    characterMode.setAttribute('aria-checked', String(uppercaseGraphics));
    characterMode.textContent = uppercaseGraphics ? 'ON' : 'OFF';
    editor.dataset.characterMode = uppercaseGraphics ? 'graphics' : 'lowercase';
    updateCaret();
  }
  showCharacterMode();
  function toggleCharacterMode() {
    uppercaseGraphics = !uppercaseGraphics;
    showCharacterMode();
    try {
      localStorage.setItem(characterModeKey, uppercaseGraphics ? 'graphics' : 'lowercase');
    } catch {
      // The editor still uses the selected mode for the remainder of this session.
    }
  }
  characterMode.addEventListener('click', toggleCharacterMode);

  function insertText(text) {
    if (!document.execCommand('insertText', false, text)) {
      editor.setRangeText(text, editor.selectionStart, editor.selectionEnd, 'end');
      editor.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }
  let commodoreHeld = false;
  let commodoreShift = false;
  function switchIfChordIsNew(event) {
    if (!event.repeat && !commodoreShift) {
      commodoreShift = true;
      toggleCharacterMode();
    }
  }
  editor.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.isComposing || event.ctrlKey || event.metaKey || editor.readOnly) return;
    if (event.altKey && ['ArrowUp', 'ArrowDown'].includes(event.key)) return;
    if (event.code === 'AltLeft') {
      event.preventDefault();
      commodoreHeld = true;
      if (event.shiftKey) switchIfChordIsNew(event);
      return;
    }
    if (event.key === 'Shift' && commodoreHeld) {
      event.preventDefault();
      switchIfChordIsNew(event);
      return;
    }
    if (event.altKey && !commodoreHeld) return;
    const text = basicLetterKey(event.key, event.shiftKey, uppercaseGraphics, commodoreHeld);
    if (commodoreHeld || text !== null) event.preventDefault();
    if (text !== null) insertText(text);
  });
  editor.addEventListener('keyup', event => {
    if (event.code === 'AltLeft' && commodoreHeld) {
      event.preventDefault();
      commodoreHeld = false;
      commodoreShift = false;
    } else if (event.key === 'Shift' && !event.shiftKey) {
      commodoreShift = false;
    }
  });
  editor.addEventListener('blur', () => {
    commodoreHeld = false;
    commodoreShift = false;
  });

  const workspace = editor.closest('.basic-workshop-workspace');
  // These measurements affect the same grid. Coalesce notifications and
  // read current dimensions outside Firefox's observer delivery cycle.
  function observeLayout(target, update) {
    let pending;
    new ResizeObserver(() => {
      pending ??= requestAnimationFrame(() => {
        pending = undefined;
        if (target.offsetWidth) update();
      });
    }).observe(target);
  }

  observeLayout(editor.parentElement, () => {
    const frame = editor.parentElement.getBoundingClientRect();
    workspace.parentElement.style.setProperty('--basic-screen-width', frame.width + 'px');
  });
  const modeLabel = page.querySelector('#basic-character-mode-label');
  // Size both side columns to fit the uncondensed label beside the switch.
  observeLayout(modeLabel, () => {
    const pill = getComputedStyle(characterMode.closest('label'));
    const label = getComputedStyle(modeLabel);
    const fixedWidth = ['paddingInlineStart', 'paddingInlineEnd', 'borderInlineStartWidth', 'borderInlineEndWidth', 'columnGap']
      .reduce((sum, property) => sum + parseFloat(pill[property]), 0);
    const width = modeLabel.getBoundingClientRect().width + characterMode.getBoundingClientRect().width +
      fixedWidth + parseFloat(label.marginInlineStart);
    workspace.style.setProperty('--ui-basic-side-column-min', width + 'px');
  });

  // Compare widths from one layout of the borderless editor. A ResizeObserver
  // snapshot may predate a cell-size change and look like a scrollbar.
  let reservedGutter = 0;
  observeLayout(editor, () => {
    const gutter = editor.offsetWidth - editor.clientWidth;
    if (gutter === reservedGutter) return;
    reservedGutter = gutter;
    editor.style.setProperty('--ui-editor-scrollbar-inline', gutter + 'px');
    workspace.style.setProperty('--ui-basic-scrollbar-width', gutter + 'px');
  });
  let file;
  let savedSource = '';
  let validation;
  let activity = '';
  let message = '';
  let feedback = '';
  let failed = false;
  const history = immediateHistory(() => localStorage);
  const command = page.querySelector('#basic-command');
  const clearHistory = page.querySelector('#basic-clear-history');
  let queue;

  function sendImmediate(source = editor) {
    if (activity || dialog.active) return;
    source.focus({preventScroll: true});
    void perform('Immediate Mode', async () => {
      const lines = source === editor
        ? immediateLines(editor.value, editor.selectionStart, editor.selectionEnd)
        : immediateLines(command.value, 0, 0);
      const log = [];
      queue = {stopped: false};
      render();
      try {
        for (const [index, line] of lines.entries()) {
          if (queue.stopped) break;
          queue.id = crypto.randomUUID();
          feedback = `Sending ${index + 1}/${lines.length} · ${line}`;
          render();
          history.record(line);
          const reply = await backend.request('basic-workshop-machine', {action: 'immediate', id: queue.id, line});
          if (source === command && !queue.stopped) command.value = history.finish();
          log.push(`${line} → ${reply.output ?? 'See the C64 display.'}`);
        }
      } catch (failure) {
        if (!queue.stopped) throw failure;
      } finally {
        if (queue.stopped) log.push('Queue stopped. Check the C64 display for the last command.');
        feedback = log.join('\n');
        queue = undefined;
      }
    }, false);
  }

  function stopQueue() {
    if (!queue || queue.stopped) return;
    queue.stopped = true;
    render();
    void backend.request('basic-workshop-machine', {action: 'cancel-immediate', id: queue.id})
      .catch(() => {
        feedback = 'Remaining commands cancelled. Check the C64 display for the active command.';
        failed = true;
        render();
      });
  }

  editor.addEventListener('keydown', event => {
    if (event.isComposing || event.metaKey || event.shiftKey) return;
    const selected = editor.selectionStart !== editor.selectionEnd;
    if (event.key === 'Enter' && !event.altKey && (event.ctrlKey || selected)) {
      event.preventDefault();
      if (!event.repeat) sendImmediate();
      return;
    }
  });

  command.addEventListener('keydown', event => {
    if (event.isComposing || event.altKey || event.metaKey || event.shiftKey || event.ctrlKey || activity) return;
    if (event.key === 'Enter') {
      event.preventDefault();
      if (!event.repeat && command.value.trim()) sendImmediate(command);
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      command.value = history.move(event.key === 'ArrowUp' ? -1 : 1, command.value);
      command.setSelectionRange(command.value.length, command.value.length);
    }
  });

  clearHistory.addEventListener('click', () => {
    command.value = history.move(history.length, command.value);
    failed = !history.clear();
    feedback = failed ? 'History cleared in memory. Browser storage unavailable.' : 'Command history cleared.';
    render();
    command.focus();
  });

  function validate() {
    try {
      validation = {prg: tokenizeBasicV2(editor.value)};
    } catch (failure) {
      validation = {error: /^\s*\d/m.test(editor.value) ? failure.message : 'Unnumbered BASIC'};
    }
  }

  function render() {
    const statusText = [
      file?.name ?? 'Untitled.prg',
      editor.value !== savedSource ? 'Modified' : file ? 'Saved' : 'Unsaved',
      validation.prg ? validation.prg.length.toLocaleString() + ' bytes' : '— bytes',
      validation.error ?? (validation.prg.length > 4 ? 'Valid BASIC V2' : 'Empty program'),
      activity || message
    ].filter(Boolean).join(' · ');
    const problem = failed && feedback;
    status.firstElementChild.textContent = problem ? explainProblem(problem, 'basic') :
      feedback ? feedback.split('\n').at(-1) : statusText;
    status.title = problem ? '' : feedback || statusText;
    status.querySelector('.basic-problem')?.remove();
    if (problem) {
      const more = document.createElement('button');
      more.className = 'basic-problem';
      more.type = 'button';
      more.textContent = 'Details';
      more.onclick = () => dialog.show({title:'BASIC Workshop', note:explainProblem(problem,'basic'),
        fields:[technicalDetails(problem)], accept:'Close', kind:'error', dismissOnly:true});
      status.append(more);
    }
    status.classList.toggle('has-error', failed);
    for (const button of controls) {
      const action = button.dataset.basic;
      if (action === 'stop' && queue) {
        button.disabled = queue.stopped;
        continue;
      }
      button.disabled = Boolean(activity) || (action === 'auto-run' && !editor.value.trim()) || (
        ['save', 'save-as', 'load', 'load-run'].includes(action) && !validation.prg
      ) || (['load', 'load-run'].includes(action) && validation.prg?.length === 4);
    }
    command.readOnly = Boolean(activity);
    clearHistory.disabled = Boolean(activity) || !history.length;
    editor.readOnly = Boolean(activity);
    updateCaret();
    for (const button of palette.children) button.disabled = Boolean(activity);
  }

  async function discardChanges() {
    return editor.value === savedSource || await dialog.show({
      title: 'Discard Unsaved BASIC Changes?',
      note: 'The changes in the editor will be discarded.',
      accept: 'Discard Changes', destructive: true, focusCancel: true
    });
  }

  async function perform(label, operation, overlay = true) {
    if (activity) return;
    feedback = '';
    failed = false;
    message = '';
    activity = label;
    render();
    const finish = overlay ? showActivity(label, panel) : null;
    try {
      await operation();
    } catch (failure) {
      feedback = [feedback, failure.message].filter(Boolean).join('\n');
      failed = true;
    } finally {
      finish?.();
      activity = '';
      validate();
      render();
    }
  }

  async function machine(action, numberedCopy) {
    const args = {action};
    if (numberedCopy) args.confirmReplace = true;
    if (action === 'load' || action === 'load-run') args.bytes = Array.from(numberedCopy ?? validation.prg);
    let result = await backend.request('basic-workshop-machine', args);
    while (result.confirm) {
      const confirmed = await dialog.show({
        title: 'Replace the Program in C64 Memory?',
        note: numberedCopy ? 'Auto-number & Run uses a temporary copy numbered 10, 20, 30… and resets the C64, replacing its program. Your editor text stays unchanged.' :
          'Loading resets the C64 and replaces its current program or interrupts its current activity.',
        accept: action === 'load' ? 'Replace and Load' : 'Replace and Run', focusCancel: true
      });
      if (!confirmed) return;
      result = await backend.request('basic-workshop-machine', {...args, confirmedState: result.confirm});
    }
    message = result.message;
  }

  for (const button of controls) button.addEventListener('click', event => {
    const action = button.dataset.basic;
    if (action === 'immediate') {
      if (event.detail < 2) sendImmediate();
    } else if (action === 'stop' && queue) {
      stopQueue();
    } else if (action === 'auto-run') {
      void perform('Auto-numbering and running', () => machine('load-run', autoNumberBasicV2(editor.value)), false);
    } else if (action === 'new' || action === 'open') {
      void perform(action === 'new' ? 'Creating a new program' : 'Opening PRG', async () => {
        if (!await discardChanges()) return;
        if (action === 'new') {
          file = undefined;
          editor.value = savedSource = '';
          editor.focus();
          return;
        }
        const selection = await pickProgram();
        if (!selection) return;
        if (selection.size > maxBasicV2PrgBytes) throw new Error(invalidBasicV2Prg);
        const {data} = await backend.download(selection.location, [selection.name], () => {});
        if (!data) throw new Error('The selected PRG could not be read.');
        const source = detokenizeBasicV2(new Uint8Array(await data.arrayBuffer()), uppercaseGraphics);
        file = {location: selection.location, name: selection.name};
        editor.value = savedSource = source;
        editor.focus();
      }, false);
    } else if (action === 'save' || action === 'save-as') {
      void perform('Saving PRG', async () => {
        const saved = await saveProgram(action === 'save' ? file : undefined, file?.name, validation.prg);
        if (!saved) return;
        file = saved;
        savedSource = editor.value;
      }, false);
    } else {
      const labels = {load: 'Loading to C64', 'load-run': 'Loading and running', run: 'Starting BASIC program', stop: 'Sending RUN/STOP'};
      void perform(labels[action], () => machine(action));
    }
  });

  const paletteOrder = [
    'clr', 'clear',
    'home', 'space',
    'up', 'down',
    'left', 'right',
    'rvs on', 'rvs off',
    'black', 'orange',
    'white', 'brown',
    'red', 'light red',
    'cyan', 'dark gray',
    'purple', 'gray',
    'green', 'light green',
    'blue', 'light blue',
    'yellow', 'light gray',
    'f1', 'f2',
    'f3', 'f4',
    'f5', 'f6',
    'f7', 'f8'
  ];
  for (const entry of paletteOrder) {
    const button = document.createElement('button');
    const token = '{' + entry + '}';
    button.type = 'button';
    button.textContent = entry.replace(/^light /, 'lt ').replace(/^dark /, 'dk ').replace('*', ' ');
    button.title = token;
    button.setAttribute('aria-label', token);
    button.addEventListener('click', () => {
      editor.focus({preventScroll: true});
      insertText(token);
    });
    palette.append(button);
  }

  observeLayout(palette, () => {
    const first = palette.firstElementChild.getBoundingClientRect();
    if (!first.height) return;
    const last = palette.lastElementChild.getBoundingClientRect();
    const rowIntervals = paletteOrder.length / 2 - 1;
    const rowGap = (last.top - first.top) / rowIntervals - first.height;
    palette.style.setProperty('--basic-character-row-gap', rowGap + 'px');
  });

  editor.addEventListener('input', () => {
    feedback = '';
    failed = false;
    message = '';
    validate();
    render();
  });
  validate();
  render();
}
