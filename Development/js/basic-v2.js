// SPDX-License-Identifier: CC0-1.0
export const basicV2Tokens = Object.freeze([
  'END', 'FOR', 'NEXT', 'DATA', 'INPUT#', 'INPUT', 'DIM', 'READ',
  'LET', 'GOTO', 'RUN', 'IF', 'RESTORE', 'GOSUB', 'RETURN', 'REM',
  'STOP', 'ON', 'WAIT', 'LOAD', 'SAVE', 'VERIFY', 'DEF', 'POKE',
  'PRINT#', 'PRINT', 'CONT', 'LIST', 'CLR', 'CMD', 'SYS', 'OPEN',
  'CLOSE', 'GET', 'NEW', 'TAB(', 'TO', 'FN', 'SPC(', 'THEN',
  'NOT', 'STEP', '+', '-', '*', '/', '^', 'AND',
  'OR', '>', '=', '<', 'SGN', 'INT', 'ABS', 'USR',
  'FRE', 'POS', 'SQR', 'RND', 'LOG', 'EXP', 'COS', 'SIN',
  'TAN', 'ATN', 'PEEK', 'LEN', 'STR$', 'VAL', 'ASC', 'CHR$',
  'LEFT$', 'RIGHT$', 'MID$', 'GO'
]);

export const specialCharacters = Object.freeze({
  clr: 0x93, clear: 0x93, home: 0x13, up: 0x91, down: 0x11, left: 0x9d, right: 0x1d,
  'rvs on': 0x12, 'rvs off': 0x92,
  black: 0x90, white: 0x05, red: 0x1c, cyan: 0x9f, purple: 0x9c, green: 0x1e,
  blue: 0x1f, yellow: 0x9e, orange: 0x81, brown: 0x95, 'light red': 0x96,
  'dark gray': 0x97, gray: 0x98, 'light green': 0x99, 'light blue': 0x9a, 'light gray': 0x9b,
  f1: 0x85, f2: 0x89, f3: 0x86, f4: 0x8a, f5: 0x87, f6: 0x8b, f7: 0x88, f8: 0x8c,
  space: 0x20
});

const names = new Map(Object.entries(specialCharacters).reverse().map(([name, byte]) => [byte, name]));
const load = 0x0801;
const end = 0xa000;
export const maxBasicV2PrgBytes = end - load + 2;
export const invalidBasicV2Prg = 'This file is not a valid Commodore BASIC V2 program.';
const maxBody = 250; // Leave room for the link, line number and terminator in an 8-bit line index.
const invalid = invalidBasicV2Prg;
const data = 0x83;
const rem = 0x8f;
const petsciiSymbols = {'£': 0x5c, '↑': 0x5e, '←': 0x5f, 'π': 0xff};
const symbolText = new Map(Object.entries(petsciiSymbols).map(([char, byte]) => [byte, char]));

// KERNAL $EBC2 (Shift) and $EC03 (Commodore), ordered by A–Z.
const commodoreGraphics = [
  0xb0, 0xbf, 0xbc, 0xac, 0xb1, 0xbb, 0xa5, 0xb4, 0xa2, 0xb5, 0xa1, 0xb6, 0xa7,
  0xaa, 0xb9, 0xaf, 0xab, 0xb2, 0xae, 0xa3, 0xb8, 0xbe, 0xb3, 0xbd, 0xb7, 0xad
];
const legacyShiftedGraphics = Array.from('♠🭲🭸🭷🭶🭺🭱🭴╮╰╯🭼╲╱🭽🭾•🭻♥🭰╭╳○♣🭵♦');
const graphicCharacter = byte => String.fromCharCode(0xe000 + byte);
const shiftedGraphics = legacyShiftedGraphics.map((_, index) => 0xc1 + index);
const graphicsBytes = new Map([
  ...[...commodoreGraphics, ...shiftedGraphics].map(byte => [graphicCharacter(byte), byte]),
  ...legacyShiftedGraphics.map((character, index) => [character, shiftedGraphics[index]])
]);
const commodoreBytes = new Set(commodoreGraphics);
const shiftedTextBase = 0xe1c1;
const shiftedUppercase = /^[\uE1C1-\uE1DA]$/u;
const letterIndex = character => character.charCodeAt(0) - shiftedTextBase;

export function basicLetterKey(key, shift, uppercaseGraphics, commodore = false) {
  const letter = key.toLowerCase();
  if (!/^[a-z]$/u.test(letter)) return null;
  const index = letter.charCodeAt(0) - 0x61;
  if (commodore) return graphicCharacter(commodoreGraphics[index]);
  if (uppercaseGraphics) return shift ? graphicCharacter(shiftedGraphics[index]) : letter.toUpperCase();
  return shift ? String.fromCharCode(shiftedTextBase + index) : letter;
}

function tokenState() {
  return {
    quoted: false, data: false, rem: false,
    get literal() { return this.quoted || this.data || this.rem; },
    advance(byte) {
      if (this.rem) return;
      if (byte === 0x22) this.quoted = !this.quoted;
      else if (!this.quoted) {
        if (byte === 0x3a) this.data = false;
        else if (!this.data && byte === rem) this.rem = true;
        else if (byte === data) this.data = true;
      }
    }
  };
}
function isToken(byte) {
  return byte >= 0x80 && byte < 0x80 + basicV2Tokens.length;
}
function petscii(character) {
  if (Object.hasOwn(petsciiSymbols, character)) return petsciiSymbols[character];
  if (character >= 'a' && character <= 'z') return character.charCodeAt(0) - 32;
  if ((character >= ' ' && character <= '[') || character === ']') return character.charCodeAt(0);
  throw new Error('Unsupported character ' + JSON.stringify(character) + '.');
}
function representation(text) {
  const name = text.toLowerCase().trim();
  if (Object.hasOwn(specialCharacters, name)) return [specialCharacters[name]];
  const repeat = /^space\*(\d+)$/u.exec(name);
  if (repeat && Number(repeat[1]) >= 1 && Number(repeat[1]) <= maxBody)
    return Array(Number(repeat[1])).fill(0x20);
  if (/^\$[0-9a-f]{2}$/u.test(name) && name !== '$00') return [Number.parseInt(name.slice(1), 16)];
  return null;
}
function encodeLine(text) {
  const state = tokenState();
  const upper = text.replace(/[a-z\uE1C1-\uE1DA]/gu, character =>
    shiftedUppercase.test(character) ? String.fromCharCode(0x41 + letterIndex(character)) : character.toUpperCase());
  const body = [];
  function append(byte) {
    if (!state.literal && byte >= 0x80 && byte !== 0xff && !isToken(byte))
      throw new Error('Use this PETSCII character inside a string, DATA or REM.');
    body.push(byte);
    state.advance(byte);
    if (body.length > maxBody) throw new Error('The tokenized line is too long.');
  }
  for (let offset = 0; offset < text.length;) {
    if (text[offset] === '{') {
      const escape = /^\{([^{}]*)\}/u.exec(text.slice(offset));
      const bytes = escape && representation(escape[1]);
      if (bytes) {
        if (!state.literal && !escape[1].trim().startsWith('$') && bytes.some(byte => byte !== 0x20))
          throw new Error('Use this PETSCII character inside a string, DATA or REM.');
        for (const byte of bytes) append(byte);
        offset += escape[0].length;
        continue;
      }
      throw new Error('Unknown special character representation.');
    }
    if (!state.literal) {
      if (text[offset] === '?') {
        append(0x99);
        offset++;
        continue;
      }
      const index = basicV2Tokens.findIndex(keyword => upper.startsWith(keyword, offset));
      if (index !== -1) {
        append(0x80 + index);
        offset += basicV2Tokens[index].length;
        continue;
      }
    }
    const character = String.fromCodePoint(text.codePointAt(offset));
    const graphic = graphicsBytes.get(character);
    if (graphic !== undefined) {
      if (!state.literal) throw new Error('Use this PETSCII character inside a string, DATA or REM.');
      append(graphic);
    } else if (shiftedUppercase.test(character)) {
      append((state.literal ? 0xc1 : 0x41) + letterIndex(character));
    } else {
      append(petscii(character));
    }
    offset += character.length;
  }
  return body;
}

export function tokenizeBasicV2(source, autoTargets) {
  const prg = [load & 0xff, load >> 8];
  let previous = -1;
  for (const [index, line] of source.split(/\r\n|\r|\n/u).entries()) {
    if (!line.trim()) continue;
    try {
      const match = /^[ \t]*(\d+)[ \t]?(.*)$/u.exec(line);
      if (!match) throw new Error('Start the line with a BASIC line number.');
      const number = Number(match[1]);
      if (number > 63999) throw new Error('Use a BASIC line number from 0 through 63999.');
      if (number === previous) throw new Error('Duplicate BASIC line number ' + number + '.');
      if (number < previous) throw new Error('BASIC line numbers must increase without duplicates.');
      const body = encodeLine(match[2].replace(/^[ \t]+/u, ''));
      if (!body.length) throw new Error('Enter a BASIC statement after the line number.');
      if (autoTargets) checkAutoTargets(body, number, autoTargets);
      const next = load + prg.length - 2 + body.length + 5;
      if (next + 2 > end) throw new Error('The program does not fit in standard BASIC memory.');
      prg.push(next & 0xff, next >> 8, number & 0xff, number >> 8, ...body, 0);
      previous = number;
    } catch (error) {
      throw new Error('Line ' + (index + 1) + ' — ' + error.message);
    }
  }
  return Uint8Array.from([...prg, 0, 0]);
}

const raw = byte => '{$' + byte.toString(16).padStart(2, '0') + '}';
function decodeLine(bytes, uppercaseGraphics) {
  const state = tokenState();
  let text = '';
  for (const byte of bytes) {
    if (!state.literal && isToken(byte)) text += basicV2Tokens[byte - 0x80];
    else if (!state.literal && byte >= 0x80 && byte !== 0xff) throw new Error(invalid);
    else if (byte !== 0x20 && names.has(byte)) text += '{' + names.get(byte) + '}';
    else if (symbolText.has(byte)) text += symbolText.get(byte);
    else if (state.literal && commodoreBytes.has(byte)) text += graphicCharacter(byte);
    else if (state.literal && byte >= 0xc1 && byte <= 0xda)
      text += uppercaseGraphics ? graphicCharacter(byte) : String.fromCharCode(shiftedTextBase + byte - 0xc1);
    else if (state.literal && !uppercaseGraphics && byte >= 0x41 && byte <= 0x5a)
      text += String.fromCharCode(byte + 0x20);
    else if (byte >= 0x20 && byte <= 0x5d) text += String.fromCharCode(byte);
    else text += raw(byte);
    state.advance(byte);
  }
  // Adjacent tokens or literal letters can spell a different token when joined.
  // Escape the original bytes in that uncommon case to keep a lossless round trip.
  try {
    const encoded = encodeLine(text);
    if (text.startsWith(' ') || encoded.length !== bytes.length || encoded.some((byte, index) => byte !== bytes[index]))
      return Array.from(bytes, raw).join('');
  } catch {
    return Array.from(bytes, raw).join('');
  }
  return text;
}

export function detokenizeBasicV2(prg, uppercaseGraphics = true) {
  const word = offset => prg[offset] | (prg[offset + 1] << 8);
  if (prg.length < 4 || prg.length > maxBasicV2PrgBytes || word(0) !== load) throw new Error(invalid);
  const lines = [];
  let previous = -1;
  let offset = 2;
  while (offset + 2 <= prg.length) {
    const pointer = word(offset);
    if (!pointer && offset + 2 === prg.length) return lines.join('\n');
    const next = pointer - load + 2;
    if (!pointer || next <= offset + 5 || next > prg.length - 2 || next - offset - 5 > maxBody ||
        prg[next - 1] !== 0) throw new Error(invalid);
    const number = word(offset + 2);
    const body = prg.subarray(offset + 4, next - 1);
    if (number <= previous || number > 63999 || body.includes(0)) throw new Error(invalid);
    lines.push(number + ' ' + decodeLine(body, uppercaseGraphics));
    previous = number;
    offset = next;
  }
  throw new Error(invalid);
}

// Validate tokenized branch operands so quotes, REM and DATA keep their literal meaning.
function checkAutoTargets(body, number, targets) {
  const state = tokenState();
  const token = name => 0x80 + basicV2Tokens.indexOf(name);
  const digit = byte => byte >= 48 && byte <= 57;
  let on = false;
  for (let i = 0; i < body.length; i++) {
    const byte = body[i];
    const literal = state.literal;
    state.advance(byte);
    if (byte === 58 && !state.literal) on = false;
    if (literal) continue;
    if (byte === token('ON')) on = true;
    const go = byte === token('GO');
    const then = byte === token('THEN');
    const run = byte === token('RUN');
    if (!go && !then && !run && byte !== token('GOTO') && byte !== token('GOSUB')) continue;
    let pos = i + 1;
    const spaces = () => { while (body[pos] === 32) pos++; };
    const fail = () => { throw new Error(`Line ${number} — expected a generated line number as the branch target.`); };
    spaces();
    if (go) {
      if (body[pos++] !== token('TO')) fail();
      spaces();
    }
    if (then && !digit(body[pos]) && pos < body.length && body[pos] !== 58) continue;
    if (run && (pos === body.length || body[pos] === 58)) continue;
    while (true) {
      spaces();
      if (!digit(body[pos])) fail();
      let target = 0;
      while (digit(body[pos])) target = target * 10 + body[pos++] - 48;
      if (!targets.has(target)) throw new Error(`Line ${number} — target ${target} does not exist in the numbered copy.`);
      spaces();
      if (body[pos] !== 44 || !on) break;
      pos++;
    }
    if (pos < body.length && body[pos] !== 58) fail();
  }
}

export function autoNumberBasicV2(source) {
  const lines = source.split(/\r\n?|\n/).filter(line => line.trim());
  if (!lines.length) throw new Error('Enter a BASIC program first.');
  const numbered = lines.filter(line => /^\s*\d/.test(line)).length;
  if (numbered === lines.length) throw new Error('This program already has line numbers. Use Send to C64 and Run.');
  if (numbered) throw new Error('Mixed numbered and unnumbered lines. Remove the line numbers before auto-numbering.');
  const targets = new Set(lines.map((_, index) => (index + 1) * 10));
  const copy = lines.map((line, index) => (index + 1) * 10 + ' ' + line).join('\n');
  return tokenizeBasicV2(copy, targets);
}

// Only strip digits belonging to the source line's prefix, never an operand
// at the start of a partial selection. Keep the editor and its selection intact.
export function immediateLines(value, start, end) {
  const first = start === 0 ? 0 : value.lastIndexOf('\n', start - 1) + 1;
  const current = start === end;
  const newline = value.indexOf('\n', start);
  const block = value.slice(first, current ? (newline < 0 ? value.length : newline) : end);
  const lines = [];
  for (const [index, line] of block.split('\n').entries()) {
    const offset = index === 0 && !current ? start - first : 0;
    if (!line.slice(offset).trim()) continue;
    const prefix = line.match(/^[ \t]*\d+[ \t]*/);
    const command = line.slice(Math.max(offset, prefix?.[0].length ?? 0)).trim();
    if (!command || /^\d/.test(command)) throw new Error('Select a BASIC command, including its keyword.');
    lines.push(command);
  }
  if (!lines.length) throw new Error('Enter a command or select BASIC lines in the editor.');
  if (lines.some(line => !/^[ -_a-z]{1,79}$/.test(line))) {
    throw new Error('Use 1–79 plain C64 keyboard characters per command.');
  }
  return lines;
}
