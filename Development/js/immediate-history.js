// SPDX-License-Identifier: CC0-1.0
const key = '64u-manager.basic-workshop.immediate-history';

export function immediateHistory(storage) {
  let lines = [];
  try {
    const saved = JSON.parse(storage().getItem(key));
    if (Array.isArray(saved)) {
      lines = saved.filter(line => typeof line === 'string' && /^[ -_a-z]{1,79}$/.test(line)).slice(-100);
    }
  } catch {
    // Private browsing or malformed storage should never prevent sending commands.
  }
  let index = lines.length;
  let draft = '';
  function save() {
    try {
      if (lines.length) storage().setItem(key, JSON.stringify(lines));
      else storage().removeItem(key);
      return true;
    } catch {
      return false;
    }
  }
  return {
    get length() { return lines.length; },
    finish() {
      const pending = index < lines.length ? draft : '';
      index = lines.length;
      return pending;
    },
    move(step, input) {
      if (index === lines.length) draft = input;
      index = Math.max(0, Math.min(lines.length, index + step));
      return lines[index] ?? draft;
    },
    record(line) {
      const browsing = index < lines.length;
      if (lines.at(-1) !== line) lines.push(line);
      if (lines.length > 100) {
        lines.shift();
        index = Math.max(0, index - 1);
      }
      if (!browsing) index = lines.length;
      return save();
    },
    clear() {
      lines = [];
      index = 0;
      return save();
    }
  };
}
