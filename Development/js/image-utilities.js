// SPDX-License-Identifier: GPL-2.0-or-later
import * as runtime from './runtime.js';
import {openRecording,saveRecording} from './windows-audio.js';
import {renderBreadcrumb} from './breadcrumb.js';
const timing={auto:'From file',pal:'PAL',ntsc:'NTSC'};
const tools = {
  record:{actions:timing,button:'Choose TAP File',help:'Select a C64U TAP on USB or SD. Only continue if your firmware offers physical cassette recording. This guide sends no commands. Recording overwrites the cassette. Hardware support is unverified.'},
  inspect:{actions:timing,button:'Check Tape Image',help:'Open TAP or T64 to review size, structure and supported programs. Choose PAL or NTSC to override TAP timing. T64 contains no pulse timings. A readable image may contain unsupported loaders.'},
  encode:{actions:{...timing,auto:'Automatic'},button:'Convert',
    help:'Use TAP File to open a C64 TAP version 0 or 1 file. Automatic reads the timing flag. Override it if the recording used a different clock. Choose 96 kHz for finer timing. Save to opens the local save dialog. Select a folder and filename on Local PC. Convert writes the selected file. Changing format requires confirming the new filename. Output Format defaults to WAV. Choose FLAC for lossless compression with Xiph FLAC. The filename extension follows the format. Manager creates a mono 16-bit PCM recording using every pulse, including turbo data. Use Normal unless your cassette connection reverses polarity. Disable sound effects and automatic level changes. Check a recording before relying on it.'},
  decode:{actions:{ntsc:'NTSC',pal:'PAL'},button:'Convert',
    help:'Audio File opens the Local PC file picker and shows the recording name on Windows or the full path where available. Manager converts locally. Use Save to and choose a writable destination in File Manager before converting. Use PCM WAV or native FLAC at 44.1, 48, 96 or 192 kHz. Select the original timing (NTSC by default). Leave polarity at Normal unless the signal is inverted. Mono uses the single channel or averages both stereo channels. Opposite phases can cancel the signal. Try Left or Right separately if pulses are missing. Check the result in Tape Image Utilities. FLAC requires Xiph FLAC.'},
  datasette: {
    actions:{},button:'Guide',
    help:'Choose a USB or SD folder with Save to. Click the filename in Save Path to rename the TAP. Guide checks for a name conflict and explains manual capture if your firmware supports it. The recorded 1.2.1 menu did not show a capture command. Manager cannot control the recorder. Use Check TAP for an existing C64 TAP v0 or v1 up to 8 MiB. Validation checks the file structure, not recording quality.'
  },
  tape: {
    actions:{create:'New image or PRG',append:'Existing D64'},
    button:'Convert',
    help:'TAP File analyzes the tape. Select the programs, then use Save to to choose the format, folder and filename. Repeat Save to to change the format or click a filename to rename it. Only Convert creates files. Use TAP File to open a C64 TAP (version 0 or 1) or a T64 file. A bootstrap starts the tape loader. Manager will not convert a suspected bootstrap alone. Checked data means a block passed its format checks. An incomplete extraction can omit damaged or unsupported data. Check the program names, byte counts and load addresses. Select programs or use Select All. Automatic chooses the smallest disk with enough blocks and directory entries. Choose PRG for separate files. Multiple PC files download together in a ZIP. For Existing D64, choose the disk next. Save a new copy. Supported blocks include standard C64, Turbo Tape 250, early Pavloda and experimental Super Pavloda T1/T2 and Cyberload F4 variants. Ocean/Imagine is detection only. Other loaders may be missing. Successful extraction does not prove that a program runs without its tape.'
  },
  disk: {
    actions:{verify:'Verify Image',blank:'Create Blank Image',import:'Import PRG',extract:'Extract PRG',rename:'Rename Entry',delete:'Delete Entry',convert:'Convert Image'},
    button:'Continue',
    help:'Choose an operation. For output files select Save to, then Continue. Open a standard D64, D71 or D81. Verify checks the directory, file links and free space. Conversion copies ordinary PRG, SEQ and USR files. Use a new filename to keep your original. Protected disks, relative files, special loaders and extra tracks are unsupported.'
  },
  rom: {
    actions:{wrap:'Choose hardware after opening'},
    button:'Convert',
    help:'Choose a raw ROM or BIN. Choose Save to and select a folder. Click the filename in Save Path to rename the output. Select the cartridge type and address mapping that match the original board. Size alone cannot identify it. Manager checks the CRT header and reads the ROM bytes back. This does not test startup.'
  }
};
const formats = {d64:'D64 · 1541',d71:'D71 · 1571',d81:'D81 · 1581'};
const cancel = Symbol('cancel');
function required(value) {
  if (value==null) throw cancel;
  return value;
}
function dropdown(items) {
  const wrap=document.createElement('span'), select=document.createElement('select');
  wrap.className='ui-select';
  for (const [key,text] of Object.entries(items)) select.add(new Option(text,key));
  wrap.append(select);
  return {wrap,select};
}
function field(text,control) {
  const label=document.createElement('label'), caption=document.createElement('span');
  label.className='ui-labeled-field';
  caption.textContent=text;
  label.append(caption,control);
  return label;
}
// File paths use the selected storage, every folder and the exact filename.
function mediaPath(host,role,folder,filename,storage,choose) {
  host.dataset.pathLabel=role+' Path:';
  if (folder?.nativePath) {
    renderBreadcrumb(host,['Local PC',folder.nativePath],choose ? ()=>choose(null) : undefined,'·');
    return;
  }
  const parts=folder ? (folder.local ? ['Local PC',...(folder.path || [])]
    : [storage.label(folder.volume),...folder.path]) : [];
  if (filename) parts.push(filename);
  renderBreadcrumb(host,parts,choose && folder ? index=>{
    if (host.closest('fieldset')?.disabled) return;
    choose(folder.local ? null : {...folder,path:folder.path.slice(0,index)});
  } : undefined);
}

export function renderMediaSource(host,item,storage,choose) {
  const local=item?.local;
  const folder=local ? {local:true,path:item.file.webkitRelativePath?.split('/').slice(0,-1)} : item?.location;
  mediaPath(host,'Source',folder,local ? item.file.name : item?.name,storage,choose);
}

export function renderMediaSave(host,folder,filename,storage,choose,edit) {
  mediaPath(host,'Save',folder,folder?filename:'',storage,folder?.local ? undefined : choose);
  if (!folder || !filename || !edit) return;
  const link=document.createElement('button');
  link.type='button';
  link.textContent=folder?.nativePath || filename;
  link.title='Change output filename';
  link.setAttribute('aria-label','Change output filename '+filename);
  link.onclick=()=>edit(filename);
  host.querySelector('[aria-current]').replaceWith(link);
}

export async function editMediaName(dialog,filename,extension,apply) {
  if (dialog.active) return;
  const input=document.createElement('input');
  input.value=filename;
  input.autocomplete='off';
  input.spellcheck=false;
  if (extension==='tap') input.maxLength=128;
  const suffix='.'+extension;
  const valid=()=>{
    const value=input.value.trim();
    return value.length>suffix.length && value.toLowerCase().endsWith(suffix) &&
      !/[\\/:*?"<>|\x00-\x1f]/.test(value);
  };
  input.oninput=()=>{dialog.accept.disabled=!valid();};
  const value=await dialog.show({title:'Change output filename',note:'Enter a filename ending in '+suffix+'.',
    fields:[field('Save as',input)],accept:'Apply',acceptDisabled:!valid(),footerActions:true,
    value:()=>valid()?input.value.trim():null});
  if (value) apply(value);
}

export function imageTools(page,backend,saveDownload,dialog,storage,internalUSB,setActive) {
  const groups=[], refreshPaths=[], validators=[];
  let convertCheckedTape;
  for (const card of page.querySelectorAll('[data-image-tool]')) {
    const type=card.dataset.imageTool, tool=tools[type], title=card.querySelector('h3');
    const header=document.createElement('header'), help=document.createElement('button');
    header.className='ui-dialog-panel-header';
    help.className='ui-action-button';
    help.textContent='Help';
    help.onclick=()=>dialog.show({title:title.textContent,note:tool.help,kind:'help',dismissOnly:true,accept:'Close',panelChrome:true});
    title.replaceWith(header);
    header.append(title,help);
    const box=document.createElement('fieldset'), row=document.createElement('div'), start=document.createElement('button');
    box.className='ui-panel-content';
    groups.push(box);
    const {wrap,select}=dropdown(tool.actions);
    let destination=type==='encode'?{local:true}:null, outputName, check;
    const options={};
    let recording, tapeInput, tapePlan, tapeFolder;
    function needsDestination() {
      return ['rom','tape','datasette','decode'].includes(type) || (type==='disk' && select.value!=='verify');
    }
    function validateDestination() {
      if (type==='rom') return validateRom();
      if (type==='disk' && select.value==='verify') start.disabled=false;
      if (!needsDestination()) return;
      start.disabled=!storage.valid(destination) || (type==='decode' && !recording) ||
        (type==='tape' && (!tapePlan || new Set(tapePlan.names.map(n=>n.toLowerCase())).size!==tapePlan.names.length));
    }
    validators.push(validateDestination);
    function outputFolder() {
      if (!storage.valid(destination)) throw Error('Select a writable folder with Save to.');
      return destination.local ? {local:true} : {location:destination};
    }
    function saveButton(handler) {
      const button=document.createElement('button');
      button.className='ui-action-button';
      button.textContent='Save to';
      button.onclick=()=>execute(false,handler);
      row.append(button);
      return button;
    }
    let romInput, savePath, showSource, audioName='';
    const paths=document.createElement('div');
    paths.className='utility-paths';
    box.append(paths);
    function pathRow(field) {
      const path=document.createElement('nav');
      path.dataset.field=field;
      path.setAttribute('aria-label',field==='destination'?'Save file location':'Source file location');
      paths.append(path);
      return path;
    }
    function updateSavePath() {
      renderMediaSave(savePath,destination,outputName || audioName,storage,setDestination,filename=>{
        if (type==='encode') return execute(false,pickAudioOutput);
        const extension={rom:'crt',datasette:'tap',decode:'tap'}[type];
        return editMediaName(dialog,filename,extension,value=>{
          outputName=value;
          if (type==='rom') validateRom();
          updateSavePath();
          show('');
        });
      });
    }
    function setDestination(folder) {
      destination=folder;
      validateDestination();
      updateSavePath();
      show('');
    }
    function clearOutputs() {
      for (const extra of box.querySelectorAll('[data-extra-path]')) extra.remove();
      if (savePath && !outputName && type!=='encode') renderMediaSave(savePath,type==='disk'?destination:null,'',storage,setDestination);
    }
    function extraPath(field) {
      const path=pathRow(field);
      path.dataset.extraPath='';
      if (field==='sourcePath') savePath.before(path);
      return path;
    }
    async function secondaryInput(extension) {
      const item=required(await storage.pick({extension,start:internalUSB()}));
      renderMediaSource(extraPath('sourcePath'),item,storage);
      return read(extension,item);
    }
    function validateRom() {
      const name=outputName;
      start.disabled=!storage.valid(destination) || !romInput || !/^.+\.crt$/i.test(name) || /[\\/:*?"<>|\x00-\x1f]/.test(name);
    }
    function sourceTrail(choose) {
      const path=pathRow('sourcePath');
      const display=item=>{
        if (item) clearOutputs();
        renderMediaSource(path,item,storage,choose);
      };
      display();
      return display;
    }
    if (type==='rom') {
      outputName='cartridge.crt';
      showSource=sourceTrail(folder=>execute(false,()=>chooseRom(folder)));
      savePath=pathRow('destination');
      savePath.id='destination-rom';
      updateSavePath();
      const browse=document.createElement('button'),folder=document.createElement('button');
      browse.className=folder.className='ui-action-button';
      browse.textContent='ROM File';
      folder.textContent='Save to';
      folder.setAttribute('aria-describedby',savePath.id);
      browse.onclick=()=>execute(false,chooseRom);
      folder.onclick=()=>execute(false,async()=>{
        const selected=required(await storage.pick({extension:'crt',save:true,
          start:destination?.local?null:destination,computer:!!destination?.local}));
        setDestination(selected.local?{local:true}:selected.location);
      });
      row.append(browse,folder);
      validateRom();
    } else if (['encode','decode','record','inspect'].includes(type)) {
      const fields = ['encode','decode'].includes(type) ? document.createElement('div') : box;
      if (fields !== box) {
        fields.className='ui-panel-grid';
        box.append(fields);
      }
      const add=(key,caption,items,value)=>{
        const control=dropdown(items);
        options[key]=control.select;
        if (value) control.select.value=value;
        fields.append(field(caption,control.wrap));
      };
      fields.append(field('Timing',wrap));
      options.mode=select;
      if (type==='encode') {
        add('rate','Sample Rate',{44100:'44.1 kHz',48000:'48 kHz',96000:'96 kHz'},'96000');
        add('polarity','Polarity',{normal:'Normal',invert:'Inverted'});
        add('format','Output Format',{wav:'WAV',flac:'FLAC'},'wav');
        options.format.onchange=()=>{
          if (destination.nativePath) {
            destination={local:true,nativePath:destination.nativePath.replace(/\.(wav|flac)$/i,'.'+options.format.value)};
          }
          audioName=audioName.replace(/\.(wav|flac)$/i,'.'+options.format.value);
          updateSavePath();
          show('');
        };
        showSource=sourceTrail(folder=>execute(false,()=>chooseSource(folder)));
        savePath=pathRow('destination');
        updateSavePath();
        const browse=document.createElement('button'),folder=document.createElement('button');
        browse.className=folder.className='ui-action-button';
        browse.textContent='TAP File';
        folder.textContent='Save to';
        start.disabled=true;
        async function chooseSource(folder=internalUSB()) {
          const item=required(await storage.pick({extension:'tap',start:folder,computer:folder===null}));
          recording=null;
          start.disabled=true;
          if (options.sourceSelected) destination={local:true};
          options.sourceSelected=true;
          if (!destination.nativePath) audioName=(item.local?item.file.name:item.name).slice(0,-4)+'.'+options.format.value;
          showSource(item);
          updateSavePath();
          recording=await read('tap',item);
          start.disabled=false;
          show('');
        }
        browse.onclick=()=>execute(false,chooseSource);
        folder.onclick=()=>execute(false,pickAudioOutput);
        row.append(browse,folder);
      } else if (type==='decode') {
        add('channel','Channel',{mono:'Mono',left:'Left',right:'Right'});
        add('polarity','Polarity',{normal:'Normal',invert:'Inverted'});
        const browse=document.createElement('button');
        browse.className='ui-action-button';
        browse.textContent='Audio File';
        const path=pathRow('sourcePath');
        browse.onclick=()=>execute(false,selectAudio);
        showSource=item=>mediaPath(path,'Source',{local:true,nativePath:item?.path},item?.name,storage,browse.onclick);
        showSource();
        row.append(browse);
        saveButton(async()=>{
          const folder=required(await storage.pick({extension:'tap',save:true,
            start:destination?.local?null:destination,computer:!!destination?.local}));
          setDestination(folder.local?{local:true}:folder.location);
        });
        start.disabled=true;
      }
    } else if (type==='datasette') {
      outputName='cassette.tap';
      savePath=pathRow('destination');
      updateSavePath();
      const folder=document.createElement('button');
      check=document.createElement('button');
      folder.className=check.className='ui-action-button';
      folder.textContent='Save to';
      check.textContent='Check TAP';
      folder.onclick=async()=>{
        const chosen=await storage.pick({save:true,capture:true,extension:'tap',start:destination});
        if (!chosen) return;
        if (!/^(usb[0-2]|sd)$/i.test(chosen.location?.volume))
          return dialog.show({title:'Choose C64U Storage',note:'Choose USB or SD storage visible on the C64U. Use Check TAP for a file already on the local PC.',accept:'Close',dismissOnly:true});
        setDestination(chosen.location);
      };
      row.append(folder,check);
    } else box.append(field(type==='disk'?'Operation':'Destination',wrap));
    row.className='utility-actions quick-setting-row ui-button-group';
    start.className='ui-action-button';
    start.textContent=tool.button;
    const status=document.createElement('p');
    status.setAttribute('role','status');
    row.append(start);
    status.className='utility-messages';
    if (type==='tape') {
      showSource=sourceTrail(folder=>execute(false,()=>chooseTape(select.value,folder)));
      const browse=document.createElement('button');
      browse.className='ui-action-button';
      browse.textContent='TAP File';
      browse.onclick=()=>execute(false,()=>chooseTape(select.value));
      row.prepend(browse);
      tapeFolder=saveButton(configureTape);
      row.append(start);
      start.disabled=tapeFolder.disabled=true;
      select.onchange=()=>{
        resetTape();
        showSource();
        show('');
      };
      convertCheckedTape=async(item,input,action)=>{
        select.value=action;
        resetTape();
        showSource(item);
        await tape(action,input);
      };
      refreshPaths.push(renderTapePlan);
    } else if (['record','inspect','disk'].includes(type)) {
      showSource=sourceTrail(folder=>execute(false,()=>({record,inspect,disk})[type](select.value,folder)));
    }
    if (['tape','disk','decode'].includes(type)) {
      savePath=pathRow('destination');
      clearOutputs();
      if (type==='decode') updateSavePath();
      if (type==='disk') {
        const folder=saveButton(async()=>{
          const selected=required(await storage.pick({save:true,extension:select.value==='extract'?'prg':'d64,d71,d81',
            start:destination?.local?null:destination,computer:!!destination?.local}));
          setDestination(selected.local?{local:true}:selected.location);
        });
        row.append(start);
        const syncOperation=()=>{
          destination=null;
          folder.hidden=select.value==='verify';
          validateDestination();
          clearOutputs();
          box.querySelector('[data-field=sourcePath]').hidden=select.value==='blank';
          savePath.hidden=select.value==='verify';
        };
        select.addEventListener('change',syncOperation);
        syncOperation();
      }
    }
    if (outputName || type==='encode' || type==='decode') refreshPaths.push(updateSavePath);
    validateDestination();
    box.append(paths,status,row);
    card.append(box);
    const show=text=>{status.textContent=text;};
    show('');
    const progress=(n,t)=>{if (t) show('Transferring '+Math.floor(n*100/t)+'%');};
    const ask=async (note,fields,value,accept='Continue',destructive=false)=>required(await dialog.show({
      title:title.textContent,note,fields,value,accept,destructive,footerActions:true
    }));
    async function choose(note,items) {
      const {wrap,select}=dropdown(items);
      return ask(note,[wrap],()=>select.value);
    }
    async function name(labelText,initial) {
      const input=document.createElement('input');
      input.value=initial;
      return ask('',[field(labelText,input)],()=>input.value.trim());
    }
    async function read(extension,selected) {
      const item=selected ?? required(await storage.pick({extension,start:internalUSB()}));
      const filename=item.local?item.file.name:item.name;
      const kind=filename.split('.').pop().toLowerCase();
      if (!extension.split(',').includes(kind)) throw Error('Choose a '+extension.toUpperCase()+' file.');
      const limit=kind==='tap'?8*1024*1024:1024*1024;
      if ((item.local?item.file.size:item.size)>limit) throw Error('This image exceeds the size limit.');
      show('Reading '+filename+'…');
      const blob=item.local?item.file:(await backend.download(item.location,[filename],progress)).data;
      const bytes=new Uint8Array(await new Blob([blob]).arrayBuffer());
      if (!bytes.length || bytes.length>limit) throw Error('Check the input file size.');
      let text='';
      for (let i=0;i<bytes.length;i+=16384) text+=String.fromCharCode(...bytes.subarray(i,i+16384));
      return {file:btoa(text),kind,base:filename.replace(/\.[^.]+$/,'')};
    }
    async function run(action,args) {
      show(action==='scan'?'Reading tape programs…':'Checking image…');
      return backend.request('image-utilities',{...args,action});
    }
    async function save(result,ext,base,output,additional=false) {
      show(result.note);
      const filename=output?.filename ?? await name('Save as',base+'.'+ext);
      if (!filename.toLowerCase().endsWith('.'+ext) || filename.length<=4 || /[\\/:*?"<>|]/.test(filename))
        throw Error('Choose a valid filename ending in .'+ext+'.');
      const folder=output?.folder ?? outputFolder();
      if (!outputName && type!=='encode' && type!=='tape') {
        renderMediaSave(additional?extraPath('destination'):savePath,folder.local?{local:true}:folder.location,filename,storage);
      }
      const blob=result.blob ?? new Blob([Uint8Array.from(atob(result.data),c=>c.charCodeAt(0))]);
      if (folder.local) saveDownload(blob,filename,card);
      else {
        const approval=await storage.prepare(folder.location,filename);
        if (!approval) throw cancel;
        await storage.save(folder.location,filename,blob,approval,progress);
      }
      show(result.note+(folder.local?' Download prepared.':' File saved.'));
    }
    async function pickSource(extension,folder) {
      const selected=required(await storage.pick({extension,start:folder,computer:folder===null}));
      showSource(selected);
      return selected;
    }
    async function inspect(action,folder=internalUSB()) {
      const input=await read('tap,t64',await pickSource('tap,t64',folder));
      const info=await run('inspect-tape',{...input,mode:select.value});
      const list=document.createElement('div');
      list.className='image-programs';
      for (const e of info.entries) {
        const line=document.createElement('div');
        line.textContent=e.name+' · '+e.size+' bytes · '+e.address+(e.role?' · '+e.role:'');
        list.append(line);
      }
      show(info.summary);
      await dialog.show({title:input.base+'.'+input.kind,note:info.size.toLocaleString()+' bytes · '+info.summary+
        '\n\n'+info.entries.length+(info.entries.length===1?' program. ':' programs. ')+info.note,fields:[list],accept:'Close',dismissOnly:true});
    }
    async function record(action,folder=internalUSB()) {
      const item=await pickSource('tap',folder);
      const input=await read('tap',item);
      const info=await run('inspect-tape',{...input,mode:select.value});
      show(info.summary);
      if (!/^(usb[0-2]|sd)$/i.test(item.location?.volume))
        throw Error('Copy the TAP to C64U USB or SD storage in File Manager first. Then select that copy.');
      const path=[storage.label(item.location.volume),...item.location.path,item.name].join(' / ');
      await ask(info.summary+'\n\nOpen the C64U Disk File Browser and select '+path+
        '. Continue only if the menu explicitly offers writing to a physical cassette. Play Tape does not record. If the command is missing, cancel. Manager cannot control or monitor the recorder.',
        [],()=>true,'Recording Available');
      await ask('Use a blank writable cassette. Recording erases existing material. Confirm the file and side before proceeding. This button only opens instructions.',
        [],()=>true,'Show Instructions',true);
      await ask('Follow the physical recording prompts on the C64U. Press RECORD and PLAY only when prompted. Wait for the C64U to finish and stop the deck. Cancel closes this guide only.',
        [],()=>true,'I Finished Recording');
      show('Recording reported finished by you. Playback has not been verified.');
    }
    async function selectAudio() {
      const item=required(await (runtime.browserAudioPicker ? openRecording() : backend.request('audio-picker',{})));
      recording={...item,base:item.name.slice(0,-item.kind.length-1)};
      showSource(item);
      if (item.channels===1) options.channel.value='mono';
      for (const option of options.channel.options)
        option.disabled=item.channels===1 && option.value!=='mono';
      outputName=recording.base+'.tap';
      updateSavePath();
      validateDestination();
      show('');
    }
    async function pickAudioOutput() {
      const format=options.format.value;
      if (runtime.browserAudioPicker) {
        const suggestedName=audioName || 'cassette.'+format;
        const handle=window.showSaveFilePicker ? await window.showSaveFilePicker({
          suggestedName,types:[{description:format.toUpperCase(),accept:{['audio/'+format]:['.'+format]}}],
          excludeAcceptAllOption:true
        }).catch(error=>{if (error.name==='AbortError') throw cancel; throw error;}) : null;
        const filename=handle ? handle.name : await name('Filename',suggestedName);
        if (!filename.toLowerCase().endsWith('.'+format) || filename.length<=format.length+1 ||
            /[\\/:*?"<>|\x00-\x1f]/.test(filename))
          throw Error('Choose a filename ending in .'+format+'.');
        const original=handle ? await handle.getFile() : null;
        audioName=filename;
        setDestination({local:true,nativePath:filename,handle,original,exists:!!original?.size,browser:true});
        return;
      }
      const item=required(await backend.request('audio-picker',{format,name:audioName || 'cassette.'+format}));
      audioName=item.name;
      setDestination({local:true,nativePath:item.path,token:item.token,exists:item.exists});
    }
    async function encode() {
      const input=required(recording);
      const format=options.format.value, label=format.toUpperCase();
      if (!destination.token && !destination.browser) await pickAudioOutput();
      if (destination.exists && !await dialog.show({
        title:'Replace '+label+' File?',note:destination.nativePath+' already exists. Replace this recording?',
        accept:'Replace',destructive:true,focusCancel:true,footerActions:true
      })) return;
      const output=destination, token=output.token;
      delete destination.token;
      const params=new URLSearchParams({format,mode:select.value,rate:options.rate.value,polarity:options.polarity.value});
      show('Converting tape pulses…');
      const response=await fetch('api/render-wav?'+params,{
        method:'POST',headers:{'X-C64UE-Request':'1','Content-Type':'application/octet-stream',...(token ? {'X-64U-Audio-File':token,'X-64U-Replace':output.exists?'yes':'no'} : {})},
        body:Uint8Array.from(atob(input.file),c=>c.charCodeAt(0))
      });
      if (!response.ok) throw Error((await response.json().catch(()=>({}))).error || 'Could not create '+label+'. Check the TAP file.');
      if (output.browser) {
        const blob=await response.blob();
        if (!blob.size || blob.size!==Number(response.headers.get('Content-Length')))
          throw Error('The converted recording did not arrive completely.');
        if (!output.handle) {
          saveDownload(blob,output.nativePath,card);
          show('Download requested. Check your browser for the saved file.');
          return;
        }
        output.browser=false;
        await saveRecording(output,blob);
        show(label+' saved on Local PC.');
        return;
      }
      if (!(await response.json()).saved) throw Error('Check the local folder. Saving was not confirmed.');
      show(label+' saved on Local PC.');
    }
    async function recoverAudio() {
      const input=required(recording);
      clearOutputs();
      show('Recovering pulse timings…');
      const params=new URLSearchParams({kind:input.kind,mode:options.mode.value,
        channel:options.channel.value,polarity:options.polarity.value});
      const response=await fetch('api/recover-tap?'+params,{
        method:'POST',headers:{'X-C64UE-Request':'1',...(input.file ? {'Content-Type':'application/octet-stream'} : {'X-64U-Audio-File':input.token})},body:input.file || ''
      });
      if (!response.ok) {
        const problem=await response.json().catch(()=>({}));
        throw Error(problem.error||'Could not convert the recording. Check its format and size.');
      }
      const blob=await response.blob();
      if (!blob.size || blob.size!==Number(response.headers.get('Content-Length')))
        throw Error('The converted file did not arrive completely.');
      await save({blob,note:'Pulse structure checked. Inspect the TAP before relying on it.'},'tap',input.base,{filename:outputName,folder:outputFolder()});
    }
    async function datasette() {
      box.querySelector('[data-field=sourcePath]')?.remove();
      const filename=outputName;
      if (!/^[^\\/:*?"<>|\x00-\x1f]+\.tap$/i.test(filename))
        throw Error('Enter a filename ending in .tap without folder names.');
      const find=async()=> (await backend.list(destination)).find(e=>e.name.toLowerCase()===filename.toLowerCase());
      show('Checking destination…');
      if (await find()) throw Error('That name is already in use. Choose a new name to keep the existing file.');
      const path=[storage.label(destination.volume),...destination.path,filename].join(' / ');
      show('Waiting for manual capture.');
      await ask('Open the C64U menu and browse to the chosen folder. Continue only if the menu offers capture from a physical tape. Virtual playback and capturing a C64 SAVE are different functions. If capture is absent, cancel here.\n\nUse this new file on the C64U and decline any overwrite prompt.\n\n'+path+
        '\n\nStart capture on the C64U. Press PLAY on the Datasette when prompted, then start the timer here. Manager cannot start or stop the deck.',
        [],()=>true,'Start Timer');
      const clock=document.createElement('p'), began=performance.now();
      const tick=()=>{
        const elapsed=Math.floor((performance.now()-began)/1000);
        clock.textContent='Manual timer · '+[Math.floor(elapsed/3600),Math.floor(elapsed/60)%60,elapsed%60]
          .map(v=>String(v).padStart(2,'0')).join(':');
      };
      tick();
      show('Manual timer running. Recording status unavailable.');
      const timer=setInterval(tick,1000);
      try {
        await ask('When the tape finishes, press STOP on the Datasette. End capture on the C64U and wait for the file to close. Then choose Finish Recording to check the file. Cancel only closes this guide. Neither button controls the recorder.',
          [clock],()=>true,'Finish Recording');
      } catch (error) {
        if (error===cancel) {
          show('Guide closed. Stop the Datasette and end capture on the C64U if still running.');
          return;
        }
        throw error;
      } finally { clearInterval(timer); }
      show('Looking for the saved TAP…');
      const entry=await find();
      if (!entry || entry.directory) throw Error('No TAP found at '+path+'. Check the filename and folder on the C64U. Use Check TAP to open a saved recording.');
      await checkTape({location:destination,name:entry.name,size:entry.size});
    }
    async function checkTape(item) {
      item ??= required(await storage.pick({extension:'tap',start:internalUSB()}));
      let source=box.querySelector('[data-field=sourcePath]');
      if (!source) {
        source=pathRow('sourcePath');
        savePath.before(source);
      }
      renderMediaSource(source,item,storage);
      const input=await read('tap',item);
      const info=await run('validate-tap',input);
      const summary='TAP v'+info.version+' · '+info.pulses.toLocaleString()+' pulses. File structure checked.';
      show(summary);
      const action=await dialog.show({title:'TAP File Checked',note:summary+
        ' This does not confirm a complete recording or a working program. Keep the original tape and TAP file.',
        accept:'TAP to Disk Image',cancelLabel:'Close',footerActions:true});
      if (action) {
        await convertCheckedTape(item,input,await choose('Select the output.',tools.tape.actions));
      }
    }
    async function chooseTape(action,folder=internalUSB()) {
      const item=required(await storage.pick({extension:'t64,tap',start:folder,computer:folder===null}));
      resetTape();
      showSource(item);
      await tape(action,await read('t64,tap',item));
    }
    async function tape(action,input) {
      const {entries,note,capacities,incomplete}=await run('scan',input);
      if (entries.every(e=>e.role==='Possible bootstrap'))
        throw Error(note+' Check another recording. No output was created.');
      show(incomplete?'Incomplete extraction. Review the tape warnings.':entries.length+' recognized. Select programs to extract.');
      const list=document.createElement('div');
      list.className='image-programs';
      const checks=entries.map(e=>{
        const line=document.createElement('label'), check=document.createElement('input');
        check.type='checkbox';
        check.checked=entries.length===1;
        line.append(check,e.name+' · '+e.size+' bytes · '+e.address+(e.role?' · '+e.role:''));
        list.append(line);
        return check;
      });
      const all=document.createElement('button');
      all.type='button';
      all.className='ui-action-button';
      all.textContent='Select All';
      all.onclick=()=>checks.forEach(c=>{c.checked=true;});
      const programFields=document.createElement('div');
      programFields.className='ui-dialog-panel-menu ui-combined-fields';
      list.classList.add('physical-list');
      programFields.append(all,list);
      const selection=await ask(note||'Select programs to copy.',[programFields],
        ()=>checks.flatMap((c,i)=>c.checked?[i]:[]),incomplete?'Recover Selected Files':'Continue');
      if (!selection.length) throw Error('Select at least one program.');
      if (selection.every(i=>entries[i].role==='Possible bootstrap'))
        throw Error('Only a possible bootstrap loader is selected. Select a data program as well.');
      const blocks=selection.reduce((sum,i)=>sum+entries[i].blocks,0);
      const args={...input,selection};
      if (action==='append') {
        const disk=await secondaryInput('d64');
        const view=await run('verify',disk);
        if (blocks>view.free) throw Error('There is not enough room on this disk.');
        args.disk=disk.file;
      }
      tapeInput={args,entries,capacities,blocks};
      tapeFolder.disabled=false;
      show(selection.length+' selected. Choose Save to.');
    }
    function resetTape() {
      destination=tapeInput=tapePlan=null;
      start.disabled=tapeFolder.disabled=true;
      clearOutputs();
    }
    function renderTapePlan() {
      if (!tapePlan) return;
      const {names,ext}=tapePlan;
      box.querySelectorAll('[data-extra-path][data-field=destination]').forEach(n=>n.remove());
      names.forEach((filename,i)=>{
        renderMediaSave(i?extraPath('destination'):savePath,destination,filename,storage,folder=>{
          destination=folder;
          renderTapePlan();
        },()=>editMediaName(dialog,filename,ext,value=>{
          names[i]=value;
          renderTapePlan();
        }));
      });
      const unique=new Set(names.map(n=>n.toLowerCase())).size===names.length;
      validateDestination();
      show(unique?'':'Choose different filenames for each program.');
    }
    async function configureTape() {
      const {args:source,entries,capacities,blocks}=required(tapeInput);
      const {selection}=source;
      const args={...source};
      let ext='d64';
      if (!args.disk) {
        const choices=dropdown({auto:'Automatic',...formats,prg:'PRG · Individual programs'});
        const reasons=[];
        let smallest;
        for (const option of choices.select.options) {
          const cap=capacities[option.value];
          if (!cap) continue;
          const limits=[];
          if (blocks>cap.blocks) limits.push(cap.blocks+' usable blocks');
          if (selection.length>cap.slots) limits.push(cap.slots+' directory entries');
          if (limits.length) {
            option.disabled=true;
            reasons.push(option.value.toUpperCase()+' only has '+limits.join(' and ')+'.');
          } else smallest ??= option.value;
        }
        const auto=choices.select.options[0];
        auto.disabled=!smallest;
        if (smallest) auto.textContent+=' · '+smallest.toUpperCase();
        else choices.select.value='prg';
        const diskName=document.createElement('input');
        diskName.value=tapePlan?.args.name || 'MANAGER';
        if (tapePlan) choices.select.value=tapePlan.args.format;
        diskName.maxLength=16;
        const diskField=field('Disk Name',diskName);
        const hint=document.createElement('p');
        choices.select.onchange=()=>{
          diskField.hidden=choices.select.value==='prg';
          hint.textContent=diskField.hidden && selection.length>1 ?
            'Local PC downloads one ZIP containing separate PRGs. On C64U storage each PRG is saved separately.' : '';
          hint.hidden=!hint.textContent;
        };
        choices.select.onchange();
        const summary='Selected programs: '+selection.length+'. Blocks needed: '+blocks+'. Directory entries needed: '+
          selection.length+'. Automatic picks the smallest disk that fits.';
        const fields=document.createElement('div');
        fields.className='ui-dialog-panel-menu ui-combined-fields';
        fields.append(field('Output',choices.wrap),diskField,hint);
        args.format=await ask([summary,...reasons].join(' '),[fields],()=>choices.select.value);
        ext=args.format==='auto'?smallest:args.format;
        if (ext!=='prg') {
          args.name=diskName.value.trim();
          if (!/^[ -~]{1,16}$/.test(args.name)) throw Error('Enter a disk name of 1 to 16 printable characters.');
        }
      }
      const folder=required(await storage.pick({extension:ext,save:true,
        start:destination?.local?null:destination,computer:!!destination?.local}));
      const multi=ext==='prg' && selection.length>1;
      if (multi && folder.local) ext='zip';
      const names=[];
      const separate=multi && !folder.local;
      const stem=i=>entries[selection[i]].name.replace(/[^a-zA-Z0-9 _-]/g,'_').trim() || 'PROGRAM';
      for (let i=0;i<(separate?selection.length:1);i++) {
        const base=separate?String(i+1).padStart(3,'0')+'-'+stem(i):ext==='prg'?stem(i):args.base;
        const proposed=tapePlan?.ext===ext?tapePlan.names[i]:null;
        const filename=await name('Save as',proposed || base+'.'+ext);
        if (filename.length<=ext.length+1 || !filename.toLowerCase().endsWith('.'+ext) ||
            /[\\/:*?"<>|\x00-\x1f]/.test(filename)) throw Error('Choose a valid filename ending in .'+ext+'.');
        names.push(filename);
      }
      destination=folder.local?{local:true}:folder.location;
      tapePlan={args,ext,names};
      renderTapePlan();
    }
    async function convertTape() {
      if (start.disabled || !tapePlan || !tapeInput) return;
      const {args,ext,names}=tapePlan;
      const {entries}=tapeInput;
      const folder=outputFolder();
      const result=await run('transfer',{...args,archive:ext==='zip'});
      if (ext!=='prg') {
        if (ext!=='zip' && result.format!==ext) throw Error('The output format changed. Nothing saved.');
        return save(result,ext,args.base,{folder,filename:names[0]});
      }
      if (result.programs.length!==args.selection.length) throw Error('Incomplete extraction. Nothing saved.');
      for (const [i,program] of result.programs.entries()) {
        const raw=atob(program.data), entry=entries[args.selection[i]];
        if (raw.length!==entry.size+2 || raw.charCodeAt(0)+256*raw.charCodeAt(1)!==parseInt(entry.address.slice(1),16))
          throw Error('The program length or load address changed. Nothing saved.');
      }
      if (result.programs.length===1) {
        const program=result.programs[0];
        return save({...program,note:result.note},'prg',args.base,
          {folder,filename:names[0]});
      }
      let saved=0;
      try {
        for (const program of result.programs) {
          await save({...program,note:result.note},'prg',args.base,{folder,filename:names[saved]},saved>0);
          saved++;
        }
      } catch (error) {
        throw Error((error===cancel?'Save cancelled.':error.message)+' Confirmed saves: '+saved+' of '+result.programs.length+'. Check the destination folder.');
      }
      show(result.note+' Files saved.');
    }
    async function disk(action,folder=internalUSB()) {
      if (action!=='verify' && !storage.valid(destination)) throw Error('Select a writable folder with Save to.');
      if (action==='blank') {
        const kind=await choose('Choose the disk format.',formats);
        return save(await run(action,{kind,name:await name('Disk Name','UNTITLED')}),kind,'blank');
      }
      const input=await read('d64,d71,d81',await pickSource('d64,d71,d81',folder));
      const view=await run('verify',input);
      const summary=view.name+' · '+view.entries.length+' files · '+view.free+' blocks free';
      if (action==='verify') {
        show(summary+' · Image checked.');
        return;
      }
      let ext=input.kind, base=input.base+'-edited';
      if (action==='convert') {
        const options={...formats};
        delete options[input.kind];
        ext=input.format=await choose(summary,options);
      } else if (action==='import') {
        const prg=await secondaryInput('prg');
        input.program=prg.file;
        input.name=await name('Program Name',prg.base.slice(0,16));
      } else {
        const entries=view.entries.filter(e=>action!=='extract'||e.type==='PRG');
        if (!entries.length) throw Error('There are no matching files on this disk.');
        input.slot=Number(await choose(summary,Object.fromEntries(entries.map(e=>[e.slot,e.name+' · '+e.type+' · '+e.blocks+' blocks']))));
        const selected=entries.find(e=>e.slot===input.slot);
        if (action==='extract') { ext='prg'; base=selected.name; }
        if (action==='rename') input.name=await name('New Name',selected.name);
        if (action==='delete') await ask('Remove '+selected.name+' from the output image?',[],()=>true,'Delete',true);
      }
      await save(await run(action,input),ext,base);
    }
    async function chooseRom(folder=internalUSB()) {
      const selected=await pickSource('rom,bin',folder);
      romInput=null;
      validateRom();
      const input=await read('rom,bin',selected);
      const {size,profiles}=await run('profiles',input);
      input.kind=await choose(size/1024+' KB · Choose the original hardware and mapping.',profiles);
      romInput=input;
      show('');
      validateRom();
    }
    async function rom() {
      validateRom();
      if (start.disabled) return;
      const output={filename:outputName,folder:outputFolder()};
      await save(await run('wrap',romInput),'crt',romInput.base,output);
    }
    start.onclick=()=>{
      validateDestination();
      if (!start.disabled) return execute(false);
    };
    if (check) check.onclick=()=>execute(true);
    async function execute(checkOnly,operation=null) {
      setActive(card);
      show('');
      try {
        if (operation) await operation();
        else if (checkOnly) await checkTape();
        else await ({tape:convertTape,disk,rom,datasette,record,inspect,encode,decode:recoverAudio})[type](select.value);
      } catch (error) {
        show('');
        if (error!==cancel) await dialog.show({title:title.textContent,note:error.message,accept:'Close',dismissOnly:true});
      } finally { setActive(null); }
    };
  }
  return {refreshPaths:()=>refreshPaths.forEach(refresh=>refresh()),
    disabled:value=>{groups.forEach(g=>{g.disabled=value;});validators.forEach(validate=>validate());}};
}
