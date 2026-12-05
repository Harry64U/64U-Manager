// SPDX-License-Identifier: CC0-1.0
// Classic ZIP with UTF-8 names and uncompressed entries, assembled as Blob parts.
const crcTable = Uint32Array.from({length: 256}, (_, value) => {
  for (let bit = 0; bit < 8; bit++) value = value & 1 ? (value >>> 1) ^ 0xedb88320 : value >>> 1;
  return value;
});
export function updateChecksum(crc, chunk) {
  for (let i = 0; i < chunk.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ chunk[i]) & 255];
  return crc;
}

export async function checksum(data, signal) {
  let crc = 0xffffffff;
  if (data) {
    for await (const chunk of data.stream()) {
      signal?.throwIfAborted();
      crc = updateChecksum(crc, chunk);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}
function header(size, sig) {
  const view = new DataView(new ArrayBuffer(size));
  view.setUint32(0, sig, true);
  return view;
}

export async function zip(entries, progress = () => {}, signal) {
  if (entries.length > 65535) throw new Error('The selection has too many items for a ZIP file.');
  const local = [], central = [];
  let offset = 0, centralSize = 0;
  for (const {path, data} of entries) {
    const name = new TextEncoder().encode(path);
    const size = data?.size ?? 0;
    if (name.length > 65535 || offset + size + centralSize + name.length * 2 + 98 > 0xffffffff) {
      throw new Error('The selection is too large for a ZIP file.');
    }
    signal?.throwIfAborted();
    const crc = await checksum(data, signal);
    const item = header(30, 0x04034b50);
    item.setUint16(4, 20, true);
    item.setUint16(6, 0x0800, true);
    item.setUint16(12, 33, true);
    item.setUint32(14, crc, true);
    item.setUint32(18, size, true);
    item.setUint32(22, size, true);
    item.setUint16(26, name.length, true);
    const index = header(46, 0x02014b50);
    index.setUint16(4, 20, true);
    index.setUint16(6, 20, true);
    index.setUint16(8, 0x0800, true);
    index.setUint16(14, 33, true);
    index.setUint32(16, crc, true);
    index.setUint32(20, size, true);
    index.setUint32(24, size, true);
    index.setUint16(28, name.length, true);
    index.setUint32(38, data ? 0 : 16, true);
    index.setUint32(42, offset, true);
    local.push(item.buffer, name);
    if (data) local.push(data);
    central.push(index.buffer, name);
    offset += 30 + name.length + size;
    centralSize += 46 + name.length;
    progress(central.length / 2, entries.length);
  }
  const end = header(22, 0x06054b50);
  end.setUint16(8, entries.length, true);
  end.setUint16(10, entries.length, true);
  end.setUint32(12, centralSize, true);
  end.setUint32(16, offset, true);
  return new Blob([...local, ...central, end.buffer], {type: 'application/zip'});
}
