// SPDX-License-Identifier: CC0-1.0
import {checksum, updateChecksum} from './archive.js';

const maxBytes = 256 * 1024 * 1024;
const maxEntries = 8192;
const utf8 = new TextDecoder('utf-8', {fatal: true});
const u16 = (data, offset) => data.getUint16(offset, true);
const u32 = (data, offset) => data.getUint32(offset, true);
const view = async (file, first, last) => new DataView(await file.slice(first, last).arrayBuffer());
const bad = () => new Error('This ZIP archive is damaged or uses an unsupported format.');

export async function openZip(file) {
  if (file.size > maxBytes) throw new Error('ZIP browsing supports archives up to 256 MB.');
  const endStart = Math.max(0, file.size - 65557);
  const end = await view(file, endStart);
  let footer = end.byteLength - 22;
  while (footer >= 0 && (u32(end, footer) !== 0x06054b50 || footer + 22 + u16(end, footer + 20) !== end.byteLength))
    footer--;
  if (footer < 0) throw bad();
  const count = u16(end, footer + 10);
  const indexSize = u32(end, footer + 12);
  const indexOffset = u32(end, footer + 16);
  if (u16(end, footer + 4) || u16(end, footer + 6) || u16(end, footer + 8) !== count ||
      count > maxEntries || indexSize > 16 * 1024 * 1024 ||
      indexOffset + indexSize !== endStart + footer) throw bad();
  const central = await view(file, indexOffset, indexOffset + indexSize);
  const entries = [];
  let at = 0, total = 0;
  for (let index = 0; index < count; index++) {
    if (at + 46 > indexSize || u32(central, at) !== 0x02014b50) throw bad();
    const flags = u16(central, at + 8), method = u16(central, at + 10);
    const length = u16(central, at + 28), offset = u32(central, at + 42);
    const next = at + 46 + length + u16(central, at + 30) + u16(central, at + 32);
    const compressed = u32(central, at + 20), size = u32(central, at + 24);
    const attributes = u32(central, at + 38);
    if (!length || next > indexSize || u16(central, at + 34) || offset + 30 > indexOffset ||
        flags & ~0x080e || ![0, 8].includes(method) || method === 0 && compressed !== size ||
        (attributes >>> 28) === 10 || (total += size) > maxBytes) throw bad();
    const rawName = new Uint8Array(central.buffer, at + 46, length);
    if (!(flags & 0x0800) && rawName.some(byte => byte >= 128))
      throw new Error('ZIP filenames must use UTF-8 or ASCII.');
    const name = utf8.decode(rawName);
    const directory = name.endsWith('/');
    if (directory && size) throw bad();
    entries.push({name, directory, size, compressed, offset, flags, method, rawName, crc: u32(central, at + 16)});
    at = next;
  }
  if (at !== indexSize) throw bad();

  async function extract(entry, signal) {
    signal?.throwIfAborted();
    const header = await view(file, entry.offset, entry.offset + 30 + entry.rawName.length);
    if (header.byteLength !== 30 + entry.rawName.length || u32(header, 0) !== 0x04034b50 || u16(header, 6) !== entry.flags || u16(header, 8) !== entry.method ||
        u16(header, 26) !== entry.rawName.length) throw bad();
    const start = entry.offset + 30 + entry.rawName.length + u16(header, 28);
    if (start + entry.compressed > indexOffset) throw bad();
    const localName = new Uint8Array(header.buffer, 30, entry.rawName.length);
    if (localName.some((byte, index) => byte !== entry.rawName[index])) throw bad();
    const body = file.slice(start, start + entry.compressed);
    let result = body;
    let actualCrc;
    if (entry.method === 8) {
      if (!globalThis.DecompressionStream) throw new Error('This browser does not support deflated ZIP files.');
      const chunks = [];
      let size = 0;
      let crc = 0xffffffff;
      for await (const chunk of body.stream().pipeThrough(new DecompressionStream('deflate-raw'))) {
        signal?.throwIfAborted();
        size += chunk.length;
        if (size > entry.size) throw bad();
        crc = updateChecksum(crc, chunk);
        chunks.push(chunk);
      }
      result = new Blob(chunks);
      actualCrc = (crc ^ 0xffffffff) >>> 0;
    } else {
      actualCrc = await checksum(result, signal);
    }
    if (result.size !== entry.size || actualCrc !== entry.crc)
      throw new Error('ZIP verification failed for ' + entry.name + '.');
    signal?.throwIfAborted();
    return result;
  }
  return {entries, extract};
}
