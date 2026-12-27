// SPDX-License-Identifier: GPL-2.0-or-later
// The service has no interactive desktop. Only the browser receives file grants.
export async function inspectRecording(file) {
  const kind=file.name.split('.').pop().toLowerCase();
  if (!/\.(wav|flac)$/i.test(file.name) || !file.size || file.size>1024**3)
    throw Error('Choose a WAV or FLAC recording up to 1 GiB.');
  const bytes=async (offset,n)=>new Uint8Array(await file.slice(offset,offset+n).arrayBuffer());
  const code=(a,i=0)=>String.fromCharCode(...a.subarray(i,i+4));
  const head=await bytes(0,42);
  let channels;
  if (kind==='flac' && head.length===42 && code(head)==='fLaC' &&
      !(head[4]&127) && !head[5] && !head[6] && head[7]===34) {
    channels=1+((head[20]>>1)&7);
  }
  if (kind==='wav' && code(head)==='RIFF' && code(head,8)==='WAVE') {
    // Skip metadata and padding without buffering the whole recording.
    let offset=12;
    for (let i=0;i<1024 && offset+8<=file.size;i++) {
      const chunk=await bytes(offset,24);
      const view=new DataView(chunk.buffer);
      const size=view.getUint32(4,true);
      if (offset+8+size>file.size) break;
      if (code(chunk)==='fmt ') {
        if (size>=16 && [1,65534].includes(view.getUint16(8,true)))
          channels=view.getUint16(10,true);
        break;
      }
      offset+=8+size+(size&1);
    }
  }
  if (![1,2].includes(channels)) throw Error('Choose a complete mono or stereo PCM WAV or FLAC recording.');
  return {file,kind,channels,name:file.name,path:file.name};
}

export function openRecording() {
  const input=document.createElement('input');
  input.type='file';
  input.accept='.wav,.flac';
  return new Promise((resolve,reject)=>{
    input.oncancel=()=>resolve(null);
    input.onchange=()=>resolve(input.files[0] ? inspectRecording(input.files[0]) : null);
    input.click();
  });
}

export async function saveRecording(target,blob) {
  const {handle,original}=target;
  // Reading the original snapshot after an external edit fails on supporting browsers.
  const current=await handle.getFile();
  if (current.size!==original.size || current.lastModified!==original.lastModified)
    throw Error('The destination changed. Choose the file again.');
  await original.slice(0,1).arrayBuffer();
  const writer=await handle.createWritable();
  try {
    await writer.write(blob);
    await writer.close();
  } catch (error) {
    await writer.abort().catch(()=>{});
    throw error;
  }
  const saved=await handle.getFile();
  if (saved.size!==blob.size) throw Error('The saved file size could not be verified.');
}
