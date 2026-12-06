// SPDX-License-Identifier: CC0-1.0
const encoder = new TextEncoder();

async function imageData(data) {
  const image = await createImageBitmap(data);
  try {
    const {width, height} = image;
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext('2d', {alpha: false});
    context.fillStyle = '#fff';
    context.fillRect(0, 0, width, height);
    context.drawImage(image, 0, 0);
    const rgba = context.getImageData(0, 0, width, height).data;
    const rgb = new Uint8Array(width * height * 3);
    for (let source = 0, target = 0; source < rgba.length; source += 4) {
      rgb[target++] = rgba[source];
      rgb[target++] = rgba[source + 1];
      rgb[target++] = rgba[source + 2];
    }
    const compressed = new Blob([rgb]).stream().pipeThrough(new CompressionStream('deflate'));
    return {width, height, pixels: new Uint8Array(await new Response(compressed).arrayBuffer())};
  } finally {
    image.close();
  }
}

export async function printJobsPdf(pages) {
  const chunks = [];
  const offsets = [0];
  const children = [];
  let length = 0;
  function append(value) {
    const bytes = typeof value === 'string' ? encoder.encode(value) : value;
    chunks.push(bytes);
    length += bytes.byteLength;
  }
  function object(id, body, stream) {
    offsets[id] = length;
    append(id + ' 0 obj\n' + body + '\n');
    if (stream) {
      append('stream\n');
      append(stream);
      append('\nendstream\n');
    }
    append('endobj\n');
  }

  append('%PDF-1.4\n');
  object(1, '<< /Type /Catalog /Pages 2 0 R >>');
  for await (const {data} of pages) {
    const {width, height, pixels} = await imageData(data);
    const [pageWidth, pageHeight] = width > height ? [842, 595] : [595, 842];
    const scale = Math.min((pageWidth - 56) / width, (pageHeight - 56) / height);
    const w = width * scale;
    const h = height * scale;
    const transform = [w, 0, 0, h, (pageWidth - w) / 2, (pageHeight - h) / 2].map(n => n.toFixed(5)).join(' ');
    const contents = encoder.encode('q\n' + transform + ' cm\n/PageImage Do\nQ\n');
    const page = 3 + children.length * 3;
    const content = page + 1;
    const image = page + 2;
    children.push(page + ' 0 R');
    object(page, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + pageWidth + ' ' + pageHeight + ']' +
      ' /Resources << /XObject << /PageImage ' + image + ' 0 R >> >> /Contents ' + content + ' 0 R >>');
    object(content, '<< /Length ' + contents.byteLength + ' >>', contents);
    object(image, '<< /Type /XObject /Subtype /Image /Width ' + width + ' /Height ' + height +
      ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length ' + pixels.byteLength + ' >>', pixels);
  }
  if (!children.length) throw new Error('Select at least one PNG print page.');
  object(2, '<< /Type /Pages /Count ' + children.length + ' /Kids [' + children.join(' ') + '] >>');
  const xref = length;
  append('xref\n0 ' + offsets.length + '\n0000000000 65535 f \n');
  for (const offset of offsets.slice(1)) append(String(offset).padStart(10, '0') + ' 00000 n \n');
  append('trailer\n<< /Root 1 0 R /Size ' + offsets.length + ' >>\nstartxref\n' + xref + '\n%%EOF\n');
  return new Blob(chunks, {type: 'application/pdf'});
}
