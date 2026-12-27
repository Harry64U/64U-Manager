// SPDX-License-Identifier: CC0-1.0
const folder = (name, children = []) => ({name, children});
const file = (name, content) => ({name, data: new Blob([content])});
const demo = (name, bytes) => file(name, new Uint8Array(bytes));

export function demoVolumes() {
  return [
    {id: 'sd', label: 'Internal SD', detail: 'Demo library', root: folder('', [
      folder('Games', [demo('Star Courier.d64', 174848), demo('Moon Patrol.prg', 4096)]),
      folder('Programs', [demo('Sprite Workshop.prg', 8192)]),
      folder('Utilities'), demo('Adventure.d64', 174848), demo('Arcade Collection.crt', 32768),
      demo('Backup.dhd', 1048576), demo('BASIC Toolkit.prg', 16384),
      demo('Demo Tape.tap', 65536), demo('Session Save.vsf', 131072),
      demo('System ROM.rom', 8192),
      file('Welcome.txt', 'Welcome to the 64U Manager simulation. Media images are placeholder bytes.\n')
    ])},
    {id: 'usb', label: 'USB Storage', detail: 'Demo transfer volume', root: folder('', [folder('Incoming')])}
  ];
}

const key = name => name.normalize('NFC').toLowerCase();
function find(dir, name) {
  return dir.children.find(node => key(node.name) === key(name));
}
function nameCheck(name) {
  if (typeof name !== 'string' || !name.trim() || name === '.' || name === '..' ||
      name.length > 255 || /[\\/\x00-\x1f\x7f]/u.test(name)) {
    throw new Error('Enter a filename of 1–255 characters without slashes or control characters.');
  }
}
function available(dir, name, ignored = null) {
  nameCheck(name);
  const existing = find(dir, name);
  if (existing && existing !== ignored) throw new Error(`“${name}” already exists in the destination.`);
}
const copyNode = node => node.children
  ? folder(node.name, node.children.map(copyNode))
  : file(node.name, node.data);

export class SimulatedFilesystem {
  async systemInfo() {
    // Public documentation captures use these example identifiers.
    return {fields: {
      product: 'Commodore 64 Ultimate (Sample)', hostname: 'c64u-demo', firmware_version: '1.2.1',
      git_commit_hash: 'abcdef01', fpga_version: '122', core_version: '1.49', api_version: '0.1',
      unique_id: 'DEMO01', ip_address: '192.0.2.64',
      ethernet_mac: '02:00:00:00:00:01', wifi_mac: '02:00:00:00:00:02'
    }, unavailable: []};
  }


  #volumes;

  constructor() {
    this.#volumes = demoVolumes();
  }

  async volumes() {
    return this.#volumes.map(({id, label, detail}) => ({id, label, detail}));
  }

  #directory({volume, path}) {
    let node = this.#volumes.find(item => item.id === volume)?.root;
    if (!node) throw new Error('The storage volume is unavailable.');
    for (const segment of path) {
      node = find(node, segment);
      if (!node?.children) throw new Error('The folder could not be found.');
    }
    return node;
  }

  #selection(dir, names) {
    if (!names.length) throw new Error('Select at least one item.');
    if (new Set(names.map(key)).size !== names.length) throw new Error('The selection contains duplicates.');
    return names.map(name => {
      const node = find(dir, name);
      if (!node) throw new Error(`“${name}” no longer exists.`);
      return node;
    });
  }

  async list(location) {
    return this.#directory(location).children.map(node => ({
      name: node.name, directory: Boolean(node.children), size: node.data?.size ?? null
    }));
  }

  async mkdir(location, name) {
    const dir = this.#directory(location);
    available(dir, name);
    dir.children.push(folder(name));
  }

  async rename(location, oldName, newName) {
    const dir = this.#directory(location);
    const [node] = this.#selection(dir, [oldName]);
    available(dir, newName, node);
    node.name = newName;
  }

  async remove(location, names) {
    const dir = this.#directory(location);
    const nodes = this.#selection(dir, names);
    dir.children = dir.children.filter(node => !nodes.includes(node));
  }

  async transfer(source, names, destination, move, progress = () => {}) {
    const from = this.#directory(source);
    const to = this.#directory(destination);
    const nodes = this.#selection(from, names);
    const contains = (parent, child) => parent === child ||
      Boolean(parent.children?.some(node => contains(node, child)));
    for (const node of nodes) {
      if (contains(node, to)) throw new Error('A folder cannot go inside itself.');
      available(to, node.name);
    }
    const staged = nodes.map((node, index) => {
      const result = move ? node : copyNode(node);
      progress(index + 1, nodes.length);
      return result;
    });
    to.children.push(...staged);
    if (move) from.children = from.children.filter(node => !nodes.includes(node));
  }

  async upload(location, files, progress = () => {}) {
    const dir = this.#directory(location);
    if (!files.length) throw new Error('Choose at least one file.');
    const names = new Set();
    for (const entry of files) {
      available(dir, entry.name);
      if (names.has(key(entry.name))) throw new Error(`“${entry.name}” appears twice in the upload.`);
      names.add(key(entry.name));
    }
    const staged = files.map((entry, index) => {
      const result = file(entry.name, entry);
      progress(index + 1, files.length);
      return result;
    });
    dir.children.push(...staged);
  }

  async download(location, names) {
    const nodes = this.#selection(this.#directory(location), names);
    if (nodes.length === 1 && !nodes[0].children) {
      return {name: nodes[0].name, data: nodes[0].data};
    }
    const entries = [];
    function collect(node, prefix) {
      const path = prefix + node.name;
      entries.push({path: node.children ? path + '/' : path, data: node.data});
      node.children?.forEach(child => collect(child, path + '/'));
    }
    nodes.forEach(node => collect(node, ''));
    return {name: nodes.length === 1 ? nodes[0].name + '.zip' : '64U Manager selection.zip', entries};
  }
}
