// SPDX-License-Identifier: GPL-2.0-or-later
export const diskDriveTypes = {d64: '1541', g64: '1541', d71: '1571', g71: '1571', d81: '1581'};
export const formatOf = entry => /[^.]+\.([^.]+)$/u.exec(entry.name)?.[1].toLowerCase();

const groups = {
  floppy: ['d64', 'd71', 'g64', 'g71', 'd67', 'd80', 'd82'],
  'floppy-35': ['d81', 'd1m', 'd2m', 'd4m'],
  'hard-drive': ['dhd', 'dnp'], cartridge: ['crt'], cassette: ['tap', 't64'],
  program: ['prg'], seq: ['seq'], usr: ['usr'], rel: ['rel'], rom: ['rom'], snapshot: ['vsf'], zip: ['zip'], txt: ['txt'], pdf: ['pdf'], rtf: ['rtf'],
  bin: ['bin'], sid: ['sid'], mus: ['mus'], mod: ['mod'], wav: ['wav'], mp3: ['mp3'], flac: ['flac'], reu: ['reu'], configuration: ['cfg'],
  gz: ['gz', 'tgz'], '7z': ['7z'], rar: ['rar'], tar: ['tar'],
  picture: ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'tiff']
};
const labels = {
  folder: 'Folder', file: 'File', floppy: 'Floppy disk', 'floppy-35': 'Floppy disk', 'hard-drive': 'Hard drive',
  cartridge: 'Cartridge', cassette: 'Cassette', program: 'Program', seq: 'Sequential file', usr: 'User file', rel: 'Relative file', rom: 'ROM', snapshot: 'Snapshot', zip: 'ZIP archive', txt: 'Text file', pdf: 'PDF document', rtf: 'RTF document',
  bin: 'Binary file', sid: 'SID music', mus: 'MUS music', mod: 'MOD module',
  wav: 'WAV audio', mp3: 'MP3 audio', flac: 'FLAC audio', reu: 'RAM Expansion Unit', configuration: 'Configuration file',
  gz: 'GZ archive', '7z': '7Z archive', rar: 'RAR archive', tar: 'TAR archive',
  picture: 'Picture'
};
const commodoreContainers = {p: 'program', s: 'seq', u: 'usr', r: 'rel'};
const collator = new Intl.Collator(undefined, {numeric: true, sensitivity: 'base'});
export function typeOf(entry) {
  const suffix = formatOf(entry);
  const container = /^([psur])[0-9]{2}$/u.exec(suffix ?? '');
  const icon = entry.directory ? 'folder' : container ? commodoreContainers[container[1]] :
    Object.keys(groups).find(key => groups[key].includes(suffix)) ?? 'file';
  return {icon, label: labels[icon]};
}

function modificationTime(value) {
  const fields = /^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?:\.\d+)?$/.exec(value ?? '');
  if (!fields || fields[1] === '0000') return '';
  const [, year, month, day, hour, minute, second] = fields;
  const timestamp = `${year}-${month}-${day}T${hour}:${minute}:${second}`;
  // Validate the calendar fields without shifting the C64U's reported clock time.
  const date = new Date(timestamp + 'Z');
  return Number.isFinite(date.valueOf()) && date.toISOString().startsWith(timestamp) ? timestamp : '';
}

export function formatModified(value) {
  const timestamp = modificationTime(value);
  if (!timestamp) return '';
  const hour = Number(timestamp.slice(11, 13));
  const minutes = timestamp.slice(14, 16);
  return `${timestamp.slice(5, 7)}/${timestamp.slice(8, 10)}/${timestamp.slice(0, 4)} ${hour % 12 || 12}:${minutes} ${hour < 12 ? 'AM' : 'PM'}`;
}

export function formatStoragePath(path) {
  return path.replace(/^\/usb[012](?=\/|$)/iu, volume => volume.toUpperCase());
}

export function formatStoragePathMessage(message) {
  return message.replace(/(“\/[^”]*”|‘\/[^’]*’|"\/[^"]*"|'\/[^']*')|(^|[\s(])(\/usb[012])(?=\/|[\s”’"')?!,.:]|$)/giu,
    (_, quoted, before, volume) => quoted
      ? quoted[0] + formatStoragePath(quoted.slice(1, -1)) + quoted.at(-1)
      : before + formatStoragePath(volume));
}

// Presentation only. Firmware 1.2.1 supplies some formats separately from
// the stored value. CPU Speed is a padded enum with a firmware "%s MHz" label.
const settingFormats = new Map([
  ['CPU Speed', '%s MHz'], ['Adjust Color Clock', '%d ppm'],
  ['Disk swap delay', '%d00 ms'], ['Loop Delay', '%d0 ms'], ['Track Twist', '%d00']
]);
export function formatSettingValue(key, value, format) {
  const raw = String(value);
  const number = raw.trim();
  if (!/^[+-]?\d+(?:\.\d+)?$/.test(number)) return raw;
  const spec = format || settingFormats.get(key);
  if (!spec) return raw;
  const match = /^%[ds](0{0,2})(?: +(MHz|kHz|Hz|ms|s|seconds|KB|MB|pF|nF|ohms?|Ohms?|Ω|ppm|dB))?$/.exec(spec);
  if (!match || (!match[1] && !match[2])) return raw;
  const scaled = match[1] ? String(Number(number) * 10 ** match[1].length) : number;
  return match[2] ? scaled+' '+match[2] : scaled;
}

export function formatSize(bytes) {
  if (bytes === null) return '—';
  if (bytes < 1024) return bytes + ' B';
  return bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB';
}

// Keep discovery order within each tier and pass the original volume ID back to FTP.
export async function openStorageRoot(discover, open, deadline = 0,
    now = () => performance.now(), wait = ms => new Promise(resolve => setTimeout(resolve, ms))) {
  for (;;) {
    let failure;
    try {
      const available = await discover();
      const rank = item => {
        const id = item.id.toLowerCase();
        return id === 'usb2' ? 0 : id === 'sd' ? 1 : 2;
      };
      const candidates = [...available].sort((a, b) => rank(a) - rank(b));
      for (const item of candidates) {
        // USB can be advertised before its root directory is readable.
        if (rank(item) !== 0 && now() < deadline) break;
        try {
          await open(item.id, available);
          return;
        } catch (error) {
          failure ??= error;
        }
      }
    } catch (error) {
      failure = error;
    }
    const remaining = deadline - now();
    if (remaining <= 0) throw failure ?? new Error('No storage volumes were discovered.');
    await wait(Math.min(1000, remaining));
  }
}

export class FileManager {
  constructor(backend, entryKey = entry => entry.name) {
    this.backend = backend;
    this.entryKey = entryKey;
    this.location = null;
    this.entries = [];
    this.selected = new Set();
    this.anchor = null;
    this.order = {key: 'name', direction: 1};
    this.query = this.fileType = '';
  }

  list(location, onPage) {
    if (this.backend.listEntries && this.order.key !== 'size') {
      return this.backend.listEntries(location, onPage);
    }
    return this.backend.list(location);
  }

  async go(volume, path = [], onPage) {
    const location = {volume, path: [...path]};
    const previous = {location: this.location, entries: this.entries, query: this.query, fileType: this.fileType,
      selected: this.selected, anchor: this.anchor};
    let partial = false;
    try {
      const entries = await this.list(location, onPage && (page => {
        partial = true;
        this.location = location;
        this.entries = page;
        this.query = this.fileType = '';
        this.selected = new Set();
        this.anchor = null;
        onPage();
      }));
      this.location = location;
      this.entries = entries;
      this.query = this.fileType = '';
      this.selected.clear();
      this.anchor = null;
    } catch (error) {
      if (partial) {
        Object.assign(this, previous);
        if (this.location) onPage();
      }
      throw error;
    }
  }

  async refresh() {
    this.entries = await this.list(this.location);
    const names = new Set(this.entries.map(entry => entry.name));
    for (const name of this.selected) if (!names.has(name)) this.selected.delete(name);
    if (!names.has(this.anchor)) this.anchor = null;
  }

  sort(key) {
    this.order = {key, direction: key === this.order.key ? -this.order.direction : 1};
    this.anchor = null;
  }

  get ordered() {
    const {key, direction} = this.order;
    if (this.sortedEntries !== this.entries || this.sortedOrder !== this.order) {
      const types = key === 'type' ? new Map(this.entries.map(entry => [entry, typeOf(entry).label])) : null;
      const dates = key === 'modified' ? new Map(this.entries.map(entry => [entry, modificationTime(entry.modified)])) : null;
      this.sorted = this.entries.slice().sort((a, b) => {
        if (a.directory !== b.directory) return a.directory ? -1 : 1;
        const byName = collator.compare(a.name, b.name);
        if (dates) {
          const left = dates.get(a);
          const right = dates.get(b);
          if (Boolean(left) !== Boolean(right)) return left ? -1 : 1;
          return (collator.compare(left, right) || byName) * direction;
        }
        const compare = key === 'size' ? (a.size ?? 0) - (b.size ?? 0) :
          types ? collator.compare(types.get(a), types.get(b)) : byName;
        return (compare || byName) * direction;
      });
      this.sortedEntries = this.entries;
      this.sortedOrder = this.order;
    }
    const query = this.query.trim().toLowerCase();
    if (!query && !this.fileType) return this.sorted;
    return this.sorted.filter(entry => (!query || entry.name.toLowerCase().includes(query)) &&
      (!this.fileType || typeOf(entry).label === this.fileType));
  }

  filter(query, type) {
    this.query = query;
    this.fileType = type;
    const visible = new Set(this.ordered.map(this.entryKey));
    for (const name of this.selected) if (!visible.has(name)) this.selected.delete(name);
    if (!visible.has(this.anchor)) this.anchor = null;
  }

  select(name, {toggle = false, range = false} = {}) {
    const names = this.ordered.map(this.entryKey);
    if (!names.includes(name)) return;
    const anchorIndex = names.indexOf(this.anchor);
    if (range && anchorIndex >= 0) {
      const index = names.indexOf(name);
      this.selected = new Set(names.slice(Math.min(index, anchorIndex), Math.max(index, anchorIndex) + 1));
      return;
    }
    if (!toggle) this.selected.clear();
    if (toggle && this.selected.has(name)) this.selected.delete(name);
    else this.selected.add(name);
    this.anchor = name;
  }

  selectAll(enabled) {
    this.selected = new Set(enabled ? this.ordered.map(this.entryKey) : []);
    this.anchor = null;
  }
}

// A service or partition shortcut is never a physical storage root.
export function storageKind(v) {
  if (!v || v.remote || v.isRemote || [v.id,v.kind,v.type,v.source,v.protocol,v.url,v.label].some(
    field=>/remote|ftp/i.test(field || ''))) return 'remote';
  if (v.id==='virtual-hard-drive') return 'partitions';
  return /^(sd|flash|temp|usb[0-9]+)$/i.test(v.id) ? 'c64u' : 'other';
}

// Only save pickers restrict roots. A virtual drive needs a writable partition.
export function mediaDestinationVolume(volume, picker) {
  if (!picker?.save) return true;
  if (!volume || volume.writable===false) return false;
  const kind=storageKind(volume);
  if (kind==='partitions') return !picker.capture && !!volume.partitions?.some(part=>part.writable);
  if (kind!=='c64u' || volume.id.toLowerCase()==='flash') return false;
  return !picker.capture || /^(usb[0-2]|sd)$/i.test(volume.id);
}
