// SPDX-License-Identifier: CC0-1.0

// PA0..7 select the rows, PB0..7 are the contacts, least significant bit first.
export const matrix = [
  ['DEL', 'RETURN', 'Horizontal cursor', 'F7', 'F1', 'F3', 'F5', 'Vertical cursor'],
  ['3', 'W', 'A', '4', 'Z', 'S', 'E', 'Left Shift'],
  ['5', 'R', 'D', '6', 'C', 'F', 'T', 'X'],
  ['7', 'Y', 'G', '8', 'B', 'H', 'U', 'V'],
  ['9', 'I', 'J', '0', 'M', 'K', 'O', 'N'],
  ['+', 'P', 'L', '−', '.', ':', '@', ','],
  ['£', '*', ';', 'HOME', 'Right Shift', '=', '↑', '/'],
  ['1', '←', 'CTRL', '2', 'SPACE', 'Commodore', 'Q', 'RUN/STOP']
];

export const layout = [
  [...'←1234567890+−£', 'HOME', 'DEL', 'F1'],
  ['CTRL', ...'QWERTYUIOP@*↑', 'RESTORE', 'F3'],
  ['RUN/STOP', 'SHIFT LOCK', ...'ASDFGHJKL:;=', 'RETURN', 'F5'],
  ['Commodore', 'Left Shift', ...'ZXCVBNM,./', 'Right Shift', 'Vertical cursor', 'Horizontal cursor', 'F7'],
  ['SPACE']
];

const legends = {
  HOME: 'CLR\nHOME', DEL: 'INST\nDEL', 'RUN/STOP': 'RUN\nSTOP', 'SHIFT LOCK': 'SHIFT\nLOCK',
  'Left Shift': 'SHIFT', 'Right Shift': 'SHIFT', Commodore: '64',
  'Vertical cursor': '↑\nCRSR\n↓', 'Horizontal cursor': '←\nCRSR\n→',
  F1: 'f 1', F3: 'f 3', F5: 'f 5', F7: 'f 7', SPACE: ''
};
const shifted = {':':'[', ';':']', ',':'<', '.':'>', '/':'?'};
const widths = {CTRL: 1.5, RESTORE: 1.5, RETURN: 2, 'Left Shift': 1.5, 'Right Shift': 1.5, SPACE: 9};

const arrowRotation = {'↑': 0, '→': 90, '↓': 180, '←': 270};

function wordLegend(text) {
  const label = document.createElement('span');
  label.className = 'matrix-word';
  label.textContent = text;
  return label;
}

function drawAsterisk(face) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 20 20');
  svg.setAttribute('width', '.9em');
  svg.setAttribute('height', '.9em');
  svg.setAttribute('aria-hidden', 'true');
  for (const angle of [0, 60, 120]) {
    const arm = document.createElementNS(svg.namespaceURI, 'path');
    arm.setAttribute('d', 'M10 1V19');
    arm.setAttribute('stroke', 'currentColor');
    arm.setAttribute('stroke-width', '4');
    arm.setAttribute('transform', `rotate(${angle} 10 10)`);
    svg.append(arm);
  }
  face.replaceChildren(svg);
}

function drawArrows(face) {
  const lines = face.textContent.split('\n');
  if (!Object.hasOwn(arrowRotation, lines[0])) return;
  face.classList.add('matrix-arrows');
  face.replaceChildren(...lines.map(line => {
    if (line === 'CRSR') return wordLegend(line);
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 20 20');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(svg.namespaceURI, 'path');
    path.setAttribute('d', 'M10 1 19 10H12V19H8V10H1Z');
    path.setAttribute('transform', `rotate(${arrowRotation[line]} 10 10)`);
    svg.append(path);
    return svg;
  }));
}

function createKey(name) {
  const key = document.createElement('div');
  key.className = 'matrix-key';
  key.title = name === 'Commodore' ? 'Commodore Key' : name;
  const fn = /^F\d$/.test(name);
  key.style.setProperty('--units', fn ? 1.5 : widths[name] ?? 1);
  const face = document.createElement('span');
  face.textContent = legends[name] ?? name;
  if (shifted[name]) face.textContent = shifted[name] + '\n' + name;
  if (face.textContent.length > 2) key.classList.add('matrix-label');
  if (shifted[name]) key.classList.add('matrix-symbol');
  if (name === 'RESTORE' || name === 'SHIFT LOCK') {
    key.classList.add('matrix-shared');
    key.title = name === 'RESTORE' ? 'Use Test RESTORE separately. Press only when prompted.' : 'Shares Left Shift. The test checks the video arrow automatically.';
  }
  if (/^[A-Z]+(\n[A-Z]+)?$/.test(face.textContent) && face.textContent.length > 1) {
    face.replaceChildren(wordLegend(face.textContent));
  } else if (name === '*') {
    drawAsterisk(face);
  } else drawArrows(face);
  key.append(face);
  if (fn) key.classList.add('matrix-function');
  return key;
}

export function readMatrix(rows) {
  const pressed = new Set();
  const ambiguous = new Set();
  rows.forEach((bits, row) => {
    let ghost = 0;
    rows.forEach((other, index) => {
      const shared = bits & other;
      if (row !== index && (shared & (shared - 1))) ghost |= shared;
    });
    matrix[row].forEach((name, bit) => {
      if (bits & (1 << bit)) pressed.add(name);
      if (ghost & (1 << bit)) ambiguous.add(name);
    });
  });
  return {pressed, ambiguous};
}

export function createKeyboardDisplay(panel) {
  const board = panel.querySelector('.keyboard-case');
  const current = panel.querySelector('.keyboard-pressed span');
  const keys = new Map();
  const tested = new Set();
  let previous = new Set();
  let lastRows, lastVideo;
  let lockReady = false;
  let lockHeld = false;
  let lockTested = false;
  let restoreObserved = false;
  let flash;
  board.innerHTML = '<div class="matrix-badge"><span>Scanning</span></div>';
  for (const row of layout) {
    const strip = document.createElement('div');
    strip.className = 'matrix-row';
    for (const name of row) {
      const key = createKey(name);
      keys.set(name, key);
      strip.append(key);
    }
    board.append(strip);
  }

  function render(pressed, ambiguous = new Set()) {
    for (const [name, key] of keys) {
      key.classList.toggle('is-held', pressed.has(name));
      const marked = name === 'SHIFT LOCK' ? lockTested
        : name === 'RESTORE' ? restoreObserved : tested.has(name);
      key.classList.toggle('is-tested', marked);
    }
    current.textContent = (pressed.size ? [...pressed].join(' + ') : '—') +
      (ambiguous.size ? ' · Ambiguous matrix, retest individually' : '');
    panel.querySelector('[data-tested]').textContent = tested.size;
    panel.querySelector('[data-remaining]').textContent = 64 - tested.size;
    panel.querySelector('[data-coverage]').textContent = Math.round(tested.size * 1000 / 64) / 10 + '%';
  }

  return {
    flashRestore() {
      // The interrupt signals an edge, so the green flash is timed.
      const key = keys.get('RESTORE');
      key.classList.add('is-held');
      clearTimeout(flash);
      flash = setTimeout(() => key.classList.remove('is-held'), 500);
    },
    markRestoreObserved() {
      // Separate from the 64 matrix contacts. Green takes precedence until the flash ends.
      restoreObserved = true;
      keys.get('RESTORE').classList.add('is-tested');
    },
    clear(reset) {
      clearTimeout(flash);
      if (reset) tested.clear();
      if (reset) lockTested = restoreObserved = false;
      lockReady = false;
      lockHeld = false;
      previous.clear();
      lastRows = undefined;
      board.classList.remove('scanning');
      render(previous);
    },
    update(rows, video) {
      if (lastRows && video === lastVideo && rows.every((value, i) => value === lastRows[i])) return;
      lastRows = rows;
      lastVideo = video;
      board.classList.add('scanning');
      const {pressed, ambiguous} = readMatrix(rows);
      const shift = pressed.has('Left Shift');
      // Establish a clear border with the contact released before accepting an arrow.
      if (video === 'off' && !shift) lockReady = true;
      if (lockReady && video === 'on' && shift && !ambiguous.has('Left Shift')) lockHeld = true;
      if (video === 'unknown') {
        lockReady = false;
        if (!shift) lockHeld = false;
      }
      const waiting = video === 'pending' || video === 'uncertain' || video === 'changing';
      if (lockHeld || video === 'on' || waiting) {
        // Matrix and video arrive independently. Never turn a late arrow
        // or an interrupted video sample into a Left Shift release.
        previous.delete('Left Shift');
        pressed.delete('Left Shift');
      }
      if (lockHeld && video === 'off' && !shift) {
        lockTested = true;
        lockHeld = false;
      }
      // A timeout or an ambiguous rectangle is not evidence of a key release.
      for (const name of previous) if (!pressed.has(name)) tested.add(name);
      previous = new Set([...pressed].filter(name => !ambiguous.has(name)));
      if (lockHeld && shift && video === 'on') pressed.add('SHIFT LOCK');
      render(pressed, ambiguous);
    }
  };
}
