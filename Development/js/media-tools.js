// SPDX-License-Identifier: GPL-2.0-or-later
import {imageTools, renderMediaSource, renderMediaSave, editMediaName} from './image-utilities.js';
import {unassigned,unavailable,mediaAvailability,suitable,unavailableReason,noteAbsence} from './drive-availability.js';
import {onDriveAccessRestored, driveGuidance, technicalDetails, presentProblem} from './user-messages.js';

export function mediaTools(backend, saveDownload, dialog, storage) {
  const byId = id => document.getElementById(id);
  const page = byId('media-utilities-page'), refresh = byId('advanced-refresh');
  const tabs = [...page.querySelectorAll('[role=tab]')];
  const tabKey = 'media-utilities-tab';
  function selectTab(selected) {
    for (const tab of tabs) {
      const current = tab === selected;
      tab.setAttribute('aria-selected', String(current));
      tab.tabIndex = current ? 0 : -1;
      byId(tab.getAttribute('aria-controls')).hidden = !current;
    }
    try { sessionStorage.setItem(tabKey, selected.id); } catch { /* Storage is optional. */ }
  }
  let savedTab;
  try { savedTab = sessionStorage.getItem(tabKey); } catch { /* Use Disk. */ }
  selectTab(tabs.find(tab=>tab.id===savedTab) || tabs[0]);
  tabs.forEach((tab,index)=>{
    tab.onclick = ()=>selectTab(tab);
    tab.onkeydown = event=>{
      const next = {ArrowLeft:index-1, ArrowRight:index+1, Home:0, End:tabs.length-1}[event.key];
      if (!Number.isInteger(next)) return;
      event.preventDefault();
      const target = tabs[(next+tabs.length)%tabs.length];
      selectTab(target);
      target.focus();
    };
  });
  let lockReason, driveState, assignmentsKnown=false;
  const output = panel => panel.querySelector('[role=status]');
  const status = (panel,text) => output(panel).textContent = text;
  let expected = {}, locked = true, active = null, loading = false;
  // A saved null used to route new exports to the PC without a fresh choice.
  for (const store of ['localStorage','sessionStorage']) {
    try { window[store].removeItem('media-folder-save'); } catch { /* Storage is optional. */ }
  }
  const internalUSB = () => ({volume:'USB2',path:[]});
  const panels = Array.from(page.querySelectorAll('[data-utility]'), setup);
  const images = imageTools(page,backend,saveDownload,dialog,storage,internalUSB,busy=>{active=busy;validateAll();});
  function validateAll() {
    refresh.disabled = loading || Boolean(active);
    images.disabled(loading || Boolean(active));
    for (const panel of panels) panel.validate();
  }
  function recovery(problem) {
    locked = Boolean(problem);
    lockReason = problem;
  }
  onDriveAccessRestored(state=>{
    driveState=state;
    recovery(false);
    for (const panel of panels) panel.restored();
    validateAll();
  });
  byId('drives-page').addEventListener('drive-assignments-read', ({detail}) => {
    // Preserve file and folder choices. Never replace a running job's inputs.
    if (active || loading) return;
    expected = detail.assignments;
    assignmentsKnown = true;
    driveState = detail.recovery;
    recovery(driveState?.locked !== false && 'IEC recovery lock recorded.');
    for (const panel of panels) panel.populate();
    validateAll();
  });

  async function open(newVisit = true) {
    if (active || loading) return;
    if (newVisit) for (const panel of panels) panel.resetDestination();
    images.refreshPaths();
    loading = true;
    validateAll();
    try {
      assignmentsKnown=false;
      expected = await backend.request('physical-drives');
      assignmentsKnown=true;
      driveState=undefined;
      const state = await backend.request('physical-floppy',{action:'status'});
      driveState=state;
      recovery(state.locked !== false && 'IEC recovery lock recorded.');

    } catch (error) { recovery(error); }
    finally { loading = false; for (const panel of panels) panel.populate(); validateAll(); }
  }
  refresh.onclick = () => open(false);

  function previous(key) {
    try {
      const raw = localStorage.getItem('media-folder-'+key);
      if (raw === 'null') return null; // Previously selected Local PC.
      const value = JSON.parse(raw);
      if (typeof value?.volume==='string' && Array.isArray(value.path) && value.path.every(x=>typeof x==='string')) return value;
    } catch { /* Optional browser preferences. */ }
    return null;
  }
  function remember(key,folder) {
    try { localStorage.setItem('media-folder-'+key,JSON.stringify(folder)); } catch { /* Optional. */ }
  }
  function setup(card) {
    const action = card.dataset.utility;
    const write = action === 'write', copy = action === 'copy', image = action === 'image';
    const extract = action === 'extract', capture = action === 'capture';
    const disk = write || copy || image, destructive = write || copy;
    const extension = write ? 'd64,d71,d81' : 'crt';
    let download = image ? 'd64' : capture ? 'crt' : 'rom';
    const label = {copy:'Copy Disk', image:'Save Image', write:'Write Disk', capture:'Dump Cartridge', extract:'Convert'}[action];
    const select = (key,title) => '<label class="ui-labeled-field"><span>'+title+'</span><span class="ui-select"><select data-field="'+key+'"></select></span></label>';
    const check = (key,title) => '<label class="utility-check"><input type="checkbox" data-field="'+key+'">'+title+'</label>';
    const input = (key,title) => '<label class="ui-labeled-field"><span>'+title+'</span><input autocomplete="off" spellcheck="false" data-field="'+key+'"></label>';
    const title = card.querySelector('h3');
    const header = document.createElement('header');
    header.className = 'ui-dialog-panel-header';
    title.replaceWith(header);
    const help = document.createElement('button');
    help.className = 'ui-action-button';
    help.textContent = 'Help';
    help.setAttribute('aria-label',title.textContent+' Help');
    header.append(title,help);
    help.onclick = () => {
      const instructions = {
        copy:'Choose two compatible drives, or select the same drive twice. For one drive, leave the original inserted until both reads match. Manager uses C64U Temp when available, otherwise Manager memory. Remove the original, insert the destination and confirm erasure. If writing fails, resolve any access warning and choose Copy Disk again. Discard Buffer releases the temporary copy. For a 1571 select D64 for one side or D71 for both. Insert the original in the source drive and a writable disk in the destination. Manager checks whether the destination needs formatting. Manager reads the source first and verifies the copy.',
        write:'Choose a standard D64, D71 or D81 file. Use matching, preformatted media with the same disk ID on 1571 and 1581 drives. For 1541 drives Manager checks the destination and formats it with the source ID only when necessary. Formatting requires two uppercase letters or digits for the disk ID. Cancel waits for an active format to finish.',
        image:'Use D64 for a 1541, D64 or D71 for a 1571 and D81 for a 1581. Manager reads all sectors without writing.',
        capture:'Choose Detect Size first, then review the result before dumping. Manual sizes are for known standard cartridges only. Repeated or hidden data may prevent detection. Manager checks the configured virtual cartridge, but the firmware may not report every active cartridge. Disable virtual cartridges and choose the size of the installed cartridge. Only standard 8 KB or 16 KB cartridges that leave BASIC available are supported. Manager compares two reads before saving.',
        extract:'Choose a supported CRT file up to 1 MB and a filename ending in .rom. Choose Local PC for both files to convert without a C64U connection.'
      };
      const note = [instructions[action]];
      if (destructive) {
        note.push(' ', {tone:'warning', text:'Writing erases the entire destination.'},
          ' ', {tone:'warning', text:'Cancelling can leave an incomplete disk.'});
      } else {
        note.push(' Select Save to, then choose a writable folder or Local PC. Click the filename in Save Path to rename the output.');
      }
      if (!extract) note.push(' Save your work, close open files and leave BASIC at READY. ',
        {tone:'warning', text:'Physical operations await hardware verification.'});
      return dialog.show({title:title.textContent, kind:'help', note,
        fields:extract ? [] : [technicalDetails('Keep $C000–$C7FF available and CIA2 timers idle. ' +
          (capture ? 'Static CBM80 only. Both ROM halves must be visible for 16 KB.' : 'Standard D64 images contain 174,848 bytes.'))],
        dismissOnly:true, panelChrome:true, accept:'Close'});
    };
    const confirmation = 'I checked the destination and agree to erase the entire disk.';
    // Only fixed application labels are used in this template.
    card.insertAdjacentHTML('beforeend', `
      <fieldset class="ui-panel-content">
        ${copy || image ? select('source','Source Drive') : ''}
        ${copy || image ? select('format','Image Format') : ''}
        ${write || extract ? `
          <input data-field="file" type="file" hidden accept=".${extension.replaceAll(',',',.')}">` : ''}
        ${destructive ? select('target','Destination Drive') : ''}
        ${capture ? select('size','Cartridge Size') : ''}
        ${write || extract ? '<nav aria-label="Source file location" data-field="sourcePath"></nav>' : ''}
        ${!destructive ? '<nav aria-label="Save destination" id="destination-'+action+'" data-field="destination"></nav>' : ''}
        <div class="utility-actions quick-setting-row ui-button-group">
          ${write || extract ? `<button class="ui-action-button" data-field="browse">${write?'Image File':'CRT File'}</button>` : ''}
          ${!destructive ? '<button class="ui-action-button" data-field="folder" aria-describedby="destination-'+action+'">Save to</button>' : ''}
          <button class="ui-action-button" data-field="start" disabled>${label}</button>
        </div>
        <p class="utility-hint" data-field="hint"></p>
      </fieldset>
      <div class="utility-result" hidden>
        <div class="utility-track" role="progressbar" aria-label="${label}" aria-valuenow="0"><span></span></div>
        <div role="status"></div>
      </div>
      <button class="ui-action-button ui-message-action utility-error" data-field="problem" aria-haspopup="dialog" hidden></button>
      <button class="ui-action-button" data-field="stop" hidden>Cancel</button>`);
    const f = Object.fromEntries(Array.from(card.querySelectorAll('[data-field]'),node=>[node.dataset.field,node]));
    const track = card.querySelector('.utility-track');
    const fields = card.querySelector('fieldset');
    let approvedFile, fileError = '', requestId, abort, checking = false;
    let detected;
    if (capture) {
      f.size.add(new Option('Automatic (Recommended)','auto'));
      const overrides = document.createElement('optgroup');
      overrides.label = 'Advanced override';
      overrides.append(new Option('8 KB','8'),new Option('16 KB','16'));
      f.size.append(overrides);
    }
    let saveName = destructive ? null : capture ? 'cartridge.crt' : image ? 'disk.d64' : 'cartridge.rom';
    const phrase = () => 'ERASE ' + f.target.value;
    const resultBox = card.querySelector('.utility-result');
    let failure, saveFailure, buffer;
    const single = () => copy && f.source.value && f.source.value === f.target.value;
    const swapTitle = 'Single-Drive Copy — Disk Swap Required';
    {
      const actions = f.start.parentElement;
      const messages = document.createElement('div');
      messages.className = 'utility-messages';
      const paths = document.createElement('div');
      paths.className = 'utility-paths';
      paths.append(...[f.sourcePath,f.destination].filter(Boolean));
      actions.before(paths,messages);
      messages.append(f.hint,resultBox,f.problem);
    }
    if (copy) {
      const actions = f.start.parentElement;
      f.discard = document.createElement('button');
      f.discard.dataset.field = 'discard';
      f.discard.className = 'ui-action-button';
      f.discard.textContent = 'Discard Buffer';
      actions.prepend(f.discard);
      f.discard.onclick = async () => {
        if (!buffer || active || !await dialog.show({title:'Discard buffered disk?',note:'You will need the original disk to copy it again.',accept:'Discard Buffer',focusCancel:true})) return;
        active = card;
        validateAll();
        try {
          const reply = await backend.request('media-tools',{action:'copy-discard',token:buffer.token,readId:crypto.randomUUID().replaceAll('-','')},()=>{});
          buffer = null;
          progress(0,1,reply.cleanupWarning || 'Ready');
        } catch (error) { showProblem(error); }
        finally { active=null; validateAll(); }
      };
    }
    function storageError(error) {
      saveFailure = failure = error;
      f.hint.textContent = 'Cannot save to this folder. Check the storage device or choose another destination.';
      showIssue();
    }
    const availability=()=>disk && assignmentsKnown ? mediaAvailability(expected,driveState,
      [...new Set([f.source,f.target].filter(Boolean).map(el=>el.value))]) : '';
    const accessDenied = () => disk && (locked || Boolean(availability()));
    function showIssue() {
      f.problem.hidden = !failure || (accessDenied() && failure !== saveFailure);
      f.problem.dataset.level = saveFailure && failure === saveFailure ? 'warning' : 'error';
      f.problem.textContent = saveFailure && failure === saveFailure ? 'Check destination' :
        capture ? 'Check cartridge' : 'Unable to finish '+title.textContent;
    }
    const selectedDrives = () => [f.source?.value, f.target?.value].filter(Boolean);
    function explainAccess() {
      const reason = availability();
      if (reason === unassigned) {
        return dialog.show({title:unassigned, note:copy ?
          'Assign at least one 1541, 1571 or 1581 drive on the Drives page, then choose Refresh.' :
          'Assign a physical 1541, 1571 or 1581 on the Drives page, then choose Refresh.',
          accept:'Close',dismissOnly:true,panelChrome:true});
      }
      if (reason && reason !== unavailable) {
        return dialog.show({title:reason,note:'Choose a different drive for the destination disk.',
          accept:'Close',dismissOnly:true,panelChrome:true});
      }
      if (!reason && lockReason instanceof Error) return showProblem(lockReason);
      const numbers = selectedDrives();
      const affected = numbers.filter(n=>unavailableReason(n,expected[n],driveState));
      return driveGuidance(dialog,affected.length ? affected : numbers,!reason && locked,
        [lockReason, failure?.message,...affected.map(n=>unavailableReason(n,expected[n],driveState))].filter(Boolean).join('\n'),()=>open(false),backend);
    }
    f.problem.onclick = () => showProblem(failure);
    function showProblem(problem) {
      const numbers = selectedDrives();
      const content = document.createElement('div');
      content.dataset.tone = 'error';
      presentProblem(content,problem.message,problem === saveFailure ? 'file' : disk ? 'media' : 'cartridge');
      dialog.show({title:title.textContent,
        note:numbers.length ? 'Drive '+numbers.join(' → Drive ') : undefined, fields:[content],
        accept:'Close',dismissOnly:true,panelChrome:true});
    }
    async function confirmWrite() {
      const required = phrase();
      const group = document.createElement('div');
      group.className = 'ui-dialog-panel-menu ui-combined-fields utility-confirm';
      group.innerHTML = check('confirm',buffer ? 'I removed the original and agree to erase the destination disk.' : confirmation) + input('erase','Type '+required);
      const [agree,typed] = group.querySelectorAll('input');
      const valid = () => agree.checked && typed.value === required && phrase() === required;
      group.oninput = () => { dialog.accept.disabled = !valid(); };
      return dialog.show({title:buffer ? swapTitle : 'Erase Drive '+f.target.value+'?',
        note:(buffer ? 'Source verified in '+buffer.location+'. Remove the original disk from Drive '+buffer.number+' and insert the writable destination disk. ' :
          'Copy '+(copy ? 'Drive '+f.source.value : approvedFile.name)+' to Drive '+f.target.value+'. ') +
          (expected[f.target.value].model.startsWith('Commodore 1541') ?
            'Manager will format the destination with the source disk ID if necessary. Cancel waits for formatting to finish. ' :
            'Use a preformatted '+imageKind().toUpperCase()+' disk with the matching disk ID. Verify the drive model and number. ') +
          'All destination data will be lost. Cancelling may leave an incomplete disk. Save your work and leave BASIC at READY.',
        fields:[group], destructive:true, accept:f.start.textContent, acceptDisabled:true, focusCancel:true,
        footerActions:true, value:() => valid() ? typed.value : null});
    }
    function progress(done,total,message) {
      failure = null;
      showIssue();
      resultBox.hidden = message === 'Ready';
      const percent = total ? Math.min(100,Math.round(done/total*100)) : 0;
      track.firstChild.style.width = percent+'%';
      track.setAttribute('aria-valuenow',String(percent));
      status(card,message);
    }
    const sizes={d64:174848,d71:349696,d81:819200};
    const formats=id=>({
      'Commodore 1541':['d64'],'Commodore 1541-II':['d64'],
      'Commodore 1571':['d71','d64'],'Commodore 1581':['d81']
    })[expected[id]?.model] || [];
    const imageKind=()=>write ? approvedFile?.name.toLowerCase().split('.').pop() : f.format?.value;
    function updateFormat() {
      if (!f.format) return;
      const options=formats(f.source.value), previous=f.format.value;
      f.format.replaceChildren(...options.map(k=>new Option(k.toUpperCase(),k)));
      if (options.includes(previous)) f.format.value=previous;
      if (image) {
        download=imageKind()||'d64';
        saveName=saveName.replace(/\.d(64|71|81)$/i,'.'+download);
      }
    }
    function validate() {
      if (f.format) f.format.disabled = Boolean(buffer) || f.format.options.length < 2;
      if (f.folder) {
        updateSavePath();
        f.folder.disabled = Boolean(active);
        for (const crumb of f.destination.querySelectorAll('button')) crumb.disabled = Boolean(active);
      }
      if (capture) f.start.textContent = f.size.value === 'auto' && !detected ? 'Detect Size' : 'Dump Cartridge';
      let hint = '';
      showIssue();
      const reason=availability();
      f.hint.dataset.level=[unassigned,unavailable].includes(reason)?'neutral':'warning';
      if (disk && !loading && reason) hint=reason;
      else if (disk && (locked || loading)) hint = '';
      else if ((f.source && !expected[f.source.value]) || (f.target && !expected[f.target.value])) hint = 'Assign a 1541, 1571 or 1581 in Drives.';

      else if (destructive && imageKind() && !formats(f.target.value).includes(imageKind())) hint='Choose a destination that supports '+imageKind().toUpperCase()+'.';
      else if (f.file && (!approvedFile || approvedFile !== f.file.files[0])) hint = fileError;
      else if (saveName && (!saveName.toLowerCase().endsWith('.'+download) || saveName.length <= 4 || /[\\/:*?"<>|]/.test(saveName))) hint = 'Enter a filename ending in .'+download+'.';
      if (copy) {
        f.discard.hidden = !buffer;
        f.discard.disabled = Boolean(active || loading);
        for (const control of [f.source,f.target]) control.disabled = Boolean(buffer || !control.value || !Array.from(control.options).some(o=>!o.disabled && o.value));
        if (buffer && (!single() || f.source.value!==String(buffer.number) || imageKind()!==buffer.kind)) hint='Restore the original drive assignment or discard the buffer.';
      }
      const duplicate = copy && hint === unassigned && !f.target.value;
      f.hint.textContent = hint === unavailable || duplicate ? '' : hint || (single() ? swapTitle+(buffer ? ' · Buffered in '+buffer.location : '') : '');
      // Write Disk requires a usable drive. Other blocked disk actions can explain access.
      const denied = accessDenied();
      f.start.disabled = Boolean(active || checking || (disk && loading) || (f.folder && !storage.valid(destination)) ||
        (write && (denied || !assignmentsKnown || !f.target.value || !expected[f.target.value] || f.target.selectedOptions[0]?.disabled)) ||
        (!denied && (hint || (f.file && (!approvedFile || approvedFile !== f.file.files[0])))));
      return !denied && !f.start.disabled;
    }
    function reset() {
      validate();
    }
    function populate() {
      if (!disk) return;
      for (const control of [f.source,f.target].filter(Boolean)) {
        const previous = control.value;
        control.replaceChildren();
        for (const [id,drive] of Object.entries(expected)) {
          if (!suitable(drive)) continue;
          const offline=Boolean(unavailableReason(id,drive,driveState));
          const option=new Option('Drive '+id+' · '+(offline?unavailable:drive.name || drive.model.replace('Commodore ', '')),id);
          option.disabled=offline;
          control.add(option);
        }

        if (!control.length) control.add(new Option(unassigned,''));
        const usable=Array.from(control.options).filter(o=>o.value && !o.disabled);
        control.disabled=!usable.length;
        control.value=usable.find(o=>o.value===previous)?.value ||
          usable.find(o=>control!==f.target || !copy || o.value!==f.source.value)?.value || control.options[0].value;
      }
      if (copy && driveState) {
        buffer = driveState.swapCopy;
        if (buffer) {
          f.source.value = f.target.value = String(buffer.number);
          updateFormat();
          f.format.value = buffer.kind;
        }
      }
      if (image && f.source.value && /^(disk|drive-\d+)\.d64$/.test(saveName)) saveName = 'drive-'+f.source.value+'.d64';
      updateFormat();
      reset();
    }
    for (const control of [f.source,f.target,f.size,f.format].filter(Boolean)) control.onchange = () => {
      if (capture) detected = undefined;
      if (image && f.source.value) saveName = 'drive-'+f.source.value+'.d64';
      updateFormat();
      progress(0,1,'Ready');
      reset();
    };
    let destination;
    function updateSavePath() {
      if (f.destination) renderMediaSave(f.destination,destination,saveName,storage,setDestination,filename=>{
        if (active || fields.disabled) return;
        return editMediaName(dialog,filename,download,value=>{
          saveName=value;
          progress(0,1,'Ready');
          validate();
        });
      });
    }
    resetDestination();
    function resetDestination() {
      destination = null;
      updateSavePath();
    }
    if (f.folder) {
      f.folder.onclick = async () => {
        const selected = await storage.pick({save:true,extension:download,start:destination?.local ? null : destination,computer:destination?.local === true});
        if (!selected || (!selected.local && !selected.location)) return;
        setDestination(selected.local === true ? {local:true} :
          {volume:selected.location.volume,path:[...selected.location.path]});
      };
    }
    function setDestination(folder) {
      destination = folder;
      if (saveFailure === failure) failure = null;
      updateSavePath();
      validateAll();
    }
    if (f.file) {
      const showSource=item=>renderMediaSource(f.sourcePath,item,storage,folder=>{
        if (!active) chooseFile(folder,folder===null);
      });
      showSource();
      f.browse.onclick = () => chooseFile(previous('open') || internalUSB());
      async function chooseFile(start,computer=false) {
        const selected = await storage.pick({extension,start,computer});
        if (!selected) return;
        if (selected.local) {
          const transfer = new DataTransfer();
          transfer.items.add(selected.file);
          f.file.files = transfer.files;
          remember('open',null);
          await f.file.onchange();
          return;
        }
        showSource(selected);
        remember('open',selected.location);
        checking = fields.disabled = true;
        approvedFile = undefined;
        f.file.value = '';
        validate();
        try {
          if (selected.size>1048576) throw Error('This file is too large.');
          progress(0,1,'Opening file…');
          const {data} = await backend.download(selected.location,[selected.name],(n,t)=>{if(t)progress(n,t,'Opening file…');});
          const transfer = new DataTransfer();
          transfer.items.add(new File([data],selected.name));
          f.file.files = transfer.files;
          await fileChanged(selected.location);
        } catch (error) {
          failure=error;
          resultBox.hidden=true;
        } finally { checking = fields.disabled = false; validate(); }
      }
      f.file.onchange = () => fileChanged();
      async function fileChanged(location) {
        const file = f.file.files[0];
        approvedFile = undefined;
        fileError = '';
        showSource(file && (location ? {location,name:file.name} : {local:true,file}));
        progress(0,1,'Ready');
        reset();
        if (!file) return;
        checking = true;
        try {
          const kind=file.name.toLowerCase().split('.').pop();
          if (!extension.split(',').includes(kind) ||
              (extract ? file.size < 80 || file.size > 1048576 : file.size !== sizes[kind])) throw Error();
          const offset = extract ? 0 : (kind==='d81'?1560:357)*256;
          const bytes = new Uint8Array(await file.slice(offset,offset+(extract?16:3)).arrayBuffer());
          if (file !== f.file.files[0]) return;
          const value = String.fromCharCode(...bytes);
          if (extract ? value !== 'C64 CARTRIDGE   ' : bytes[2] !== (kind==='d81'?0x44:0x41)) throw Error();
          approvedFile = file;
          if (extract) saveName = file.name.slice(0,-4)+'.rom';
        } catch {
          if (file === f.file.files[0]) fileError = extract ? 'Choose a valid CRT file up to 1 MB.' : 'Choose a standard D64, D71 or D81 file.';
        } finally {
          if (file === f.file.files[0]) { checking = false; validate(); }
        }
      }
    }
    f.stop.onclick = async () => {
      const id = requestId;
      f.stop.disabled = true;
      if (abort) { abort.abort(); return; }
      try {
        const ok = await backend.request('physical-floppy',{action:'cancel',readId:id});
        if (id === requestId) status(card,ok ? 'Stop requested. Wait for the operation to finish.' : 'Stop could not be confirmed. Wait for the operation to finish.');
      } catch (error) {
        if (id === requestId) presentProblem(output(card),error.message,'media');
      }
    };
    f.start.onclick = async () => {
      if (dialog.active) return;
      if (!validate()) {
        if (!f.start.disabled && accessDenied()) return explainAccess();
        return;
      }
      let approval;
      const outputName = saveName;
      const outputFolder = destination?.local === true ? null : destination;
      const automatic = capture && f.size.value === 'auto';
      const detecting = automatic && !detected;
      if (f.folder && outputFolder && !detecting) {
        try {
          approval = await storage.prepare(outputFolder,outputName);
          if (!approval || destination !== outputFolder || outputName !== saveName || !validate()) return;
        } catch (error) {
          storageError(error);
          return;
        }
      }
      if (capture && !await dialog.show({
        title:detecting ? 'Check Cartridge Size' : 'Dump '+(detected || f.size.value)+' KB cartridge?',
        note:detecting ? 'Insert a standard cartridge and disable any virtual cartridge. Save your work and leave the C64 at READY.\n\nManager will attempt to determine the cartridge size without modifying the cartridge.' :
          'Use a standard cartridge with virtual cartridges disabled. Save your work and leave BASIC at READY. Manager temporarily runs a reader in C64 memory and checks that the memory is restored. It does not write to the cartridge. Physical verification is pending.',
        accept:detecting ? 'Detect Size' : 'Dump Cartridge', focusCancel:true, footerActions:true
      })) return;
      if (single() && !buffer) {
        active = card;
        fields.disabled = true;
        f.stop.hidden = f.stop.disabled = false;
        validateAll();
        progress(0,1,'Reading original disk…');
        requestId = crypto.randomUUID().replaceAll('-','');
        let stopped = false;
        try {
          buffer = await backend.request('media-tools',{action:'copy-read',readId:requestId,expected,
            source:Number(f.source.value),target:Number(f.target.value),imageKind:imageKind()},
            (n,total,stage)=>progress(n,total,stage+' · '+n+' / '+total));
          if (!buffer?.token) throw Error('Disk buffer could not be verified.');
          stopped = f.stop.disabled;
          progress(1,1,'Source verified. Choose Copy Disk to continue.');
        } catch (error) {
          resultBox.hidden = true;
          failure = error;
          if (/IEC locked/i.test(error.message)) recovery(error.message);
          return;
        } finally {
          f.stop.hidden = true;
          try {
            driveState = await backend.request('physical-floppy',{action:'status'});
            if (driveState.locked !== false) recovery('IEC recovery lock recorded.');
          } catch (error) { recovery(error); }
          byId('drives-page').dispatchEvent(new CustomEvent('media-finished'));
          active = requestId = null;
          fields.disabled = false;
          validateAll();
        }
        if (stopped || !validate()) return;
      }
      const erase = destructive ? await confirmWrite() : '';
      if ((destructive && (!erase || erase !== phrase())) || !validate()) return;
      let completed;
      active = card;
      requestId = crypto.randomUUID().replaceAll('-','');
      fields.disabled = true;
      f.stop.hidden = f.stop.disabled = false;
      validateAll();
      progress(0,1,'Preparing…');
      try {
        let file = '';
        if (f.file) {
          abort = new AbortController();
          const bytes = new Uint8Array(await approvedFile.arrayBuffer());
          abort.signal.throwIfAborted();
          for (let i=0;i<bytes.length;i+=8192) file += String.fromCharCode(...bytes.subarray(i,i+8192));
          file = btoa(file);
          if (!extract) abort = null;
        }
        const confirmed = Boolean(erase || capture);
        const result = await backend.request('media-tools',{action:buffer ? 'copy-write' : detecting ? 'detect' : action,token:buffer?.token,swapped:Boolean(buffer),readId:requestId,expected,confirmed,file,automatic,
          imageKind:imageKind(),prepare:destructive,romKB:automatic ? detected : Number(f.size?.value || 8),static:confirmed,
          source:Number(f.source?.value || 0),target:Number(f.target?.value || 0),erase},
          (n,total,stage)=>progress(n,total,stage+' · '+n+' / '+total),abort?.signal);
        if (detecting) {
          if (![8,16].includes(result)) throw Error('Size inconclusive. No supported size was reported.');
          detected = result;
          progress(1,1,'Detected '+detected+' KB. Choose Dump Cartridge.');
          return;
        }
        if (!destructive) {
          if (!result) throw Error('No file received.');
          const data = Uint8Array.from(atob(result),c=>c.charCodeAt(0));
          if (image && data.length !== sizes[download]) throw Error('Incomplete source disk.');
          const blob = new Blob([data]);
          if (outputFolder) {
            f.stop.hidden = true;
            try {
              await storage.save(outputFolder,outputName,blob,approval,(n,t)=>{if(t)progress(n,t,'Saving file…');});
            } catch (error) {
              saveFailure = error;
              throw error;
            }
          } else saveDownload(blob,outputName,card);
        } else {
          if (result?.verified !== true || result.number !== Number(f.target.value)) throw Error('Write verification not confirmed.');
          completed = result;
          buffer = null;
        }
        progress(1,1,destructive ? 'Verified. The entire disk matches the source.' :
          (capture ? 'Both reads match.' : image ? 'All '+sizes[download]/256+' sectors read.' : 'Cartridge layout verified.')+(outputFolder ? ' File saved.' : ' Download prepared.'));
        if (completed?.cleanupWarning) status(card,'Disk verified. '+completed.cleanupWarning);
        if (completed?.directoryError) {
          status(card,'Disk verified. The directory could not be refreshed.');
          failure = Error(completed.directoryError);
        }
      } catch (error) {
        if (capture) detected = undefined;
        if (abort?.signal.aborted) status(card,'Cancelled.');
        else {
          if (disk) {
            const id=copy ? /(?:drive|IEC) (\d+)/i.exec(error.message)?.[1] : (f.source || f.target).value;
            if (id) noteAbsence(id,expected[id],error.message);
          }
          if (disk && /IEC locked/i.test(error.message)) recovery(error.message);
          failure = error;
          resultBox.hidden = true;
        }
      } finally {
        f.stop.hidden = true;
        if (disk) {
          try {
            const state = await backend.request('physical-floppy',{action:'status'});
            driveState=state;
            if (state.locked !== false && !locked) recovery('IEC recovery lock recorded.');
          } catch (error) { recovery(error); }
          byId('drives-page').dispatchEvent(new CustomEvent('media-finished',{detail:completed}));
        }
        abort = requestId = active = null;
        fields.disabled = false;
        reset();
        validateAll();
      }
    };
    reset();
    function restored() {
      if (disk && failure && /IEC locked|cleanup incomplete|external ATN|drive channel closure/i.test(failure.message)) failure=null;
    }
    return {populate,validate,resetDestination,restored};
  }

  return open;
}
