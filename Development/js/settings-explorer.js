// SPDX-License-Identifier: GPL-2.0-or-later
import {renderBreadcrumb} from './breadcrumb.js';
import {presentProblem, technicalDetails} from './user-messages.js';

import {factoryRomAliases} from './config-editor.js';
import {storageKind,FileManager,formatSize,formatSettingValue,typeOf} from './model.js';

export function bindExplorer(backend, dialog, showDrive, runAction, editPanel, {editors, prepare, fastReset, id}) {
  const panel = id('settings-index'), list = id('index-results'), keys = id('index-keys');
  const read = id('index-read'), status = panel.querySelector('[role=status]');
  let rows = [], navigating = false;
  // Keep verified display-only values in memory for the current refresh.
  const observed = new Map();
  const reported = (page,label,fallback) => observed.get(page)?.[label] ?? fallback;
  const node = (tag,text,cls) => {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const path = m => (m.mapped ? 'Disk File Browser → F2 → '+m.section+' → ' : 'Firmware settings → ')+m.page+(m.heading?' → '+m.heading:'')+(m.label?' → '+m.label:'');
  async function native(meta) {
    if (navigating || dialog.active) return;
    navigating = true;
    panel.setAttribute('aria-busy','true');
    try {
      if (meta.close) {
        const result=await backend.request('settings-navigate',{close:true});
        if (!result?.verified || !result.closed || !(result.video || result.alreadyClosed))
          throw Error('Closure was not confirmed.');
        return;
      }
      const {page,label='',heading='',via='',help='',browser=false}=meta;
      const result=await backend.request('settings-navigate',{page,label,heading,via,help,browser,allowParent:true});
      if (result?.verified!==true || result.video!==true)
        throw Error('The menu position was not confirmed.');
      if (result.fallback===true && result.requestedPage===(help || page) && result.page && result.highlight==='') {
        status.textContent=page.startsWith('action:') && result.page===page ?
          'The menu is open. This command could not be highlighted in the current view.' :
          'Opened '+result.page.replace(/^action:/,'')+' on the C64U. Choose the remaining item there.';
      } else if (result.page!==(help || page) || result.highlight!==label) {
        throw Error('The menu position was not confirmed.');
      } else {
        if (result.observed && !help && current()?.name===page) {
          observed.set(page,result.observed);
          const top=list.scrollTop;
          measureColumns();
          render();
          list.scrollTop=top;
        }
        status.textContent=meta.folder ?
          'Highlighted '+label+' on the C64U. Open the remaining folder or file there.' : '';
      }
    } catch (error) {
      const details=node('div','','menu-navigation-result');
      const text=node('p','');
      text.dataset.tone='warning';
      const detail=error.message;
      const next=/diagnostic|hardware test|operation.*active|busy|remote streams|remote controls/i.test(detail)
        ? 'Wait for active tests to finish and close the remote viewer before trying again.'
        : /fresh video|video start|video service/i.test(detail)
        ? 'Check the wired network connection. Manager needs live video to confirm the menu.'
        : /automatic saving/i.test(detail)
        ? 'To avoid saving any changes, please return to the main menu on the C64U first.'
        : 'Check the C64U display for a question or another open menu. Return to the main menu when ready, or follow the path above by hand.';
      text.textContent='Manager could not confirm the requested screen. '+next;
      details.append(text,technicalDetails(error.message));
      await dialog.show({title:meta.close?'Close C64U Menu':'Use C64U Menu',note:meta.path || path(meta),
        fields:[details],dismissOnly:true,panelChrome:true,accept:'Close'});
    } finally {
      navigating=false;
      panel.removeAttribute('aria-busy');
    }
  }
  const editorMenus = {
    'cartridge-expansion-panel':['System Settings','Cartridge and ROM','Cartridge'],
    'rom-selection-panel':['System Settings','Memory','Kernal ROM'],
    'reu-page':['System Settings','Memory','RAM Expansion Unit']
  };
  for (const [key,[section,page,label]] of Object.entries(editorMenus)) {
    const button = node('button','Use C64U Menu','ui-action-button');
    button.type='button';
    button.dataset.c64uMenu='';
    button.onclick=()=>native({section,page,label,mapped:true});
    id(key).querySelector('header').append(button);
  }
  const groups = {'video-output':'Video',cpu:'Turbo',input:'Joystick',mixers:'Audio Mixer',
    sid:'SID Sockets','system-bus':'Machine Tweaks',hardware:'Power','native-menu':'User Interface',
    modem:'Modem',streams:'Data Streams',network:'Network',lighting:'LEDs'};
  const menuButton = id('config-open-native');
  menuButton.onclick = () => {
    // A shared editor can serve several firmware pages (e.g. both mixers).
    // Use the originating row, including its path and heading, while it is open.
    if (editors.fromExplorerRow() && panel.open && current() && pages().includes(current().name)) return native(destination());
    const page = groups[menuButton.dataset.group];
    const section = page==='Video'?'Video Settings':
      ['Audio Mixer','SID Sockets','LEDs'].includes(page)?'Audio Settings':
      ['Network','Data Streams'].includes(page)?'Network Settings':
      ['Joystick','Modem'].includes(page)?'Peripheral Settings':'System Settings';
    if (page) native({section,page,mapped:true});
  };
  menuButton.available = group => Object.hasOwn(groups,group);
  function focus(el) {
    el.tabIndex=-1;
    el.scrollIntoView({block:'center'});
    el.focus({preventScroll:true});
  }
  const printerFields={
    'IEC printer':'enabled','Bus ID':'device','Output file':'output','Output type':'format',
    'Ink density':'density','Page top margin (default is 5)':'margin','Page height (default is 60)':'height',
    Emulation:'emulation','Commodore charset':'commodore','Epson charset':'epson','IBM table 2':'ibm'
  };
  // Keep the Explorer stack intact while a Manager control owns the interaction.
  async function interact(work, refresh) {
    if (busy || navigating) return;
    const state=current(), top=list.scrollTop;
    busy=panel.inert=read.disabled=true;
    panel.setAttribute('aria-busy','true');
    try {
      const confirmed=await work();
      if (confirmed?.drive) {
        devices=devices.map(d=>d.id===confirmed.drive.id?confirmed.drive:d);
        // Repaint on the command's verified readback, before fetching other settings.
        if (state.action) {render();list.scrollTop=top;}
      } else if (refresh==='drive' || refresh==='all') devices=await backend.request('drive-status');
      if (refresh==='printer' || refresh==='all') {
        const printer=await backend.request('printer-status');
        printerPower=({Enabled:true,Disabled:false})[printer.enabled.current];
      }
      if (refresh) {
        const updated=await backend.request('settings-index');
        if (!Array.isArray(updated) || !updated.some(r=>r[4]?.mapped)) throw Error('Choose Refresh to check the current settings.');
        rows=updated;
        measureColumns();
      }
    } catch(error) {
      await dialog.show({title:'Unable to complete this action',note:error.message,accept:'Close',dismissOnly:true,panelChrome:true});
    } finally {
      busy=panel.inert=false;
      read.disabled=!!current()?.file;
      panel.removeAttribute('aria-busy');
      if (panel.open && state && current()===state) {
        render();
        list.scrollTop=top;
      }
    }
  }
  panel.addEventListener('cancel',event=>{if (busy || navigating) event.preventDefault();});
  // Use the same guarded action as F1. Unsaved form drafts never enter the flash request.
  const flashButton = id('settings-overlay').querySelector('[data-config-action=flash]');
  const saveFlash = async () => {
    if (busy || navigating || dialog.active || !panel.open) return;
    if (!id('settings-overlay').open) return interact(()=>runAction({action:'flash'}),'all');
    if (flashButton.disabled) return;
    try { await runAction({action:'flash'}); }
    catch (error) {
      await dialog.show({title:'Unable to save settings',note:error.message,accept:'Close',dismissOnly:true,panelChrome:true});
    }
  };
  flashButton.onclick=saveFlash;
  id('index-flash').onclick=saveFlash;
  id('settings-overlay').addEventListener('close',()=>{
    if (panel.open && !busy) void interact(()=>{},'drive');
  });
  function edit(row) {
    const [,key,,group,m] = row;
    const drive = {'drive-a-options':'a','drive-b-options':'b','iec-diagnostics':'softiec'}[group];
    if (drive) return interact(()=>showDrive(drive,key),'drive');
    if (group==='printer' || group==='video-mode')
      return interact(()=>editPanel(group,printerFields[key]),group);
    if (!editors.open(group,m.focus)) status.textContent = 'This control is unavailable. '+path(m);
  }
  // Physical C64U 1.2.1 (31687dbd). See C64U-1.2.1-Physical-Menu-Map.html.
  // Captured commands describe the hierarchy only. Only explicit device requests send menu keys.
  const mainItems = {
    "DISK FILE BROWSER": "Disk File Browser",
    "COMMOSERVE FILE SEARCH": "CommoServe File Search",
    "MEMORY & ROMS": "Memory",
    "TURBO BOOST": "Turbo",
    "VIDEO SETUP": "Video",
    "AUDIO SETUP": "Audio Setup",
    "JOYSTICK & CONTROLLERS": "Joystick",
    "LED LIGHTING": "LEDs",
    "NETWORK SERVICES & TIMEZONE": "Network",
    "WIRED NETWORK SETUP": "Ethernet",
    "WI-FI NETWORK SETUP": "Wi-Fi",
    "MODEMS": "Modem",
    "PRINTERS": "Printer",
    "USER INTERFACE": "User Interface",
    "BUILT-IN DRIVE A": "Drive A",
    "BUILT-IN DRIVE B": "Drive B",
    "SYSTEM INFORMATION": "System Information"
  };
  const audioItems = {
    "Audio Mixer": "Audio Mixer",
    "Speaker Mixer": "Speaker Mixer",
    "SID Sockets Configuration": "SID Sockets",
    "UltiSID Configuration": "UltiSID",
    "SID Addressing": "SID Addressing",
    "SID Player Behavior": "SID Player"
  };
  const commands = {
    "Power & Reset": [
      "Reset C64",
      "Reboot C64",
      "Reboot (Clr Mem)",
      "Power OFF",
      "Power Cycle",
      "Save C64 Memory",
      "Save REU Memory"
    ],
    "Built-in Drive A": [],
    "Built-in Drive B": [],
    "Software IEC": [
      "Turn Off",
      "Reset",
      "Show Partitions",
      "Set Partition here",
      "Save Partitions"
    ],
    "Printer": [
      "Flush/Eject",
      "Reset",
      "Turn On"
    ],
    "Configuration": [
      "Save to Flash",
      "Save to File",
      "Reset from Flash",
      "Reset to Defaults",
      "Clear Flash Config"
    ],
    "Streams": [
      "VIC Stream",
      "Audio Stream"
    ],
    "Developer": [
      "Machine Code Monitor",
      "Clear Debug Log",
      "Save Debug Log",
      "Save EDID to file",
      "Debug Stream"
    ]
  };
  const driveGroups={'Built-in Drive A':'a','Built-in Drive B':'b','Software IEC':'softiec'};
  let devices=[], printerPower;
  function actionRows(group) {
    const drive=devices.find(d=>d.id===driveGroups[group]);
    const power=group==='Printer'?printerPower:drive?.id==='softiec'?
      ({Enabled:true,Disabled:false})[drive.mode]:drive?.enabled;
    const toggle=typeof power==='boolean' ? (power?'Turn Off':'Turn On') : null;
    const floppy=group.startsWith('Built-in Drive');
    if (floppy && (!toggle || (power && !['1541','1571','1581'].includes(drive?.type)))) return [];
    const media=drive?.image?['Remove Disk',...(drive.type==='1581'?[]:['Save as Binary','Save as GCR'])]:drive?.type==='1581'?[]:['Insert Blank'];
    const labels=floppy?[toggle,...(power===false?[]:['Reset']),...['1541','1571','1581']
      .filter(t=>!power || t!==drive?.type).map(t=>'Switch to '+t),...(power===false?[]:media)]:
      commands[group].map(t=>/^Turn (On|Off)$/.test(t)?toggle:t);
    return labels.filter(Boolean).map(label=>{
      let action,reason='';
      if (group==='Power & Reset') action={'Reset C64':'reset','Reboot C64':'reboot','Power OFF':'poweroff','Save C64 Memory':'memory'}[label];
      const stream={'VIC Stream':'video','Audio Stream':'audio','Debug Stream':'debug'}[label];
      if (stream) action='stream';
      if (group==='Printer' && label===toggle) action='printer';
      if (driveGroups[group]) {
        action=label===toggle?'power':label.startsWith('Switch to ')?'type':
          {'Reset':'resetDrive','Remove Disk':'eject','Insert Blank':'blank','Show Partitions':'partitions',
            'Set Partition here':'map','Save Partitions':'save'}[label];
        if (!drive) reason='Refresh to check this drive';
        else if (['type','blank','resetDrive'].includes(action) && !drive.enabled) reason='Turn on the drive first';
        else if (drive.image && ['type','blank','power'].includes(action)) reason='Eject the disk first';
        else if (action==='type' && !drive.types?.includes(label.slice(-4))) reason='Model unavailable';
        else if (action==='save' && !drive.partitions?.length) reason='No partitions to save';
      }
      if (label==='Save to Flash') action='flash';
      if (['Reset from Flash','Reset to Defaults'].includes(label))
        reason='Drive numbers cannot be checked before reset';
      const target=stream && value('Data Streams','Stream '+label.split(' ')[0]+' to');
      return {label,action,reason,drive,on:!power,model:label.slice(-4),stream,target:target==='—'?'':target};
    });
  }
  function rowCells(line,label,value,access) {
    if (access) line.dataset.access=access;
    line.append(node('span',label),node('span',String(value ?? '—'),value==='C64U Menu Only'?'menu-only':''));
    list.append(line);
  }
  function actionRow(label,value,access,{heading='',open,edit,run,guide}) {
    const line=node('div','','explorer-item explorer-setting setting-columns');
    line.dataset.heading=heading;
    rowCells(line,label,value,access);
    const select=()=>highlight(entries().indexOf(line),false);
    line.onfocusin=select;
    function actionButton(title,handler) {
      const button=control(line,title,()=>{select();return handler();});
      button.setAttribute('aria-label',title+' · '+label);
      return button;
    }
    const menu=actionButton('Use C64U Menu',open);
    menu.dataset.c64uMenu='';
    if (guide) actionButton('FTP Help',guide).classList.add('setting-edit');
    if (edit || run) actionButton(edit?'Edit Setting':'Run in Manager',edit || run).classList.add('setting-edit');
  }
  function actionInfo({reason,action}) {
    return reason || (!action?'C64U Menu Only':
        ({stream:'Start or stop',memory:'Download 64 KB',map:'Choose a folder',blank:'Create and load an image'})[action] || '');
  }
  function actionPage(group) {
    const available=actionRows(group);
    if (!available.length) note('Refresh to check which commands this drive supports.');
    for (const item of available) {
      const {label,action,reason}=item;
      actionRow(label,actionInfo(item),action && !reason?'manager':'device',{
        open:()=>{
          const target=destination();
          return native({...target,label,path:target.path+' → '+label});
        },
        run:action && !reason ? ()=>interact(()=>runAction(item),item.drive?'drive':action==='printer'?'printer':
          ['flash','stream'].includes(action)?'settings':null) : null
      });
    }
  }
  const main='Main Menu', setup='Advanced Settings', browser='Disk File Browser';
  const info='System Information', search='CommoServe File Search', actions='Action Menu';
  const sections={F1:actions,F2:setup,F4:info,F6:search};
  const keyLabels={...sections,F3:'Page up',F5:'Page down',F7:'Help',F8:'Exit'};
  const help={
    'Browser Help':[
      'Use ↑ and ↓ to move, → or Return to enter, and ← or Esc to go back. Click a row to open it.',
      'F1 shows actions. Use C64U Menu highlights the command. Run in Manager uses the matching control and any required confirmation.',
      'From any page, F1 opens Action Menu, F2 Advanced Settings, F4 System Information and F6 CommoServe File Search. Back returns to your previous selection.',
      'On the C64U, Space selects a file. Use File Manager for file operations in Manager.'
    ],
    'Setup Menu Help':[
      'Use ↑ and ↓ to highlight a setting. Tab moves between actions. Return or Space activates the focused button. Left or Esc returns to the previous screen.',
      'F3 moves up a page and F5 moves down. F7 opens Help on firmware 1.2.1, even though the built-in Help lists F3.',
      'Apply changes the current session. Cancel discards unapplied edits. Save to Flash stores all pending C64U settings after confirmation.',
      'Browsing does not change any settings. Choose Edit Setting to make changes in Manager or Use C64U Menu to open the menu on your C64U.',
      'If the parent page opens, finish the selection there. See Settings · Explorer and Categories in the manual for choices, dependencies and firmware defaults. A reported default can differ from your saved value.'
    ],
    'CommoServe Help':[
      '1. Query Screen · On the C64U, use ↑ and ↓ to choose a field. Return edits it. Clear resets all fields and Delete clears one field. Submit sends the search.',
      '2. Query Result Screen · Select a title and press Return or → to view the entries. Left returns to the query screen.',
      '3. Result Entries · The C64U downloads the selected items. This local guide does not send searches or download files.'
    ]
  };
  const stack=[];
  const current=()=>stack.at(-1);
  const pages=()=>[...new Set(rows.filter(r=>r[4].mapped).map(r=>r[4].page))];
  const entries=()=>Array.from(list.querySelectorAll('button.explorer-item, .explorer-setting:has(button:enabled)'));
  let busy=false, fields={}, volumes=[];
  function enter(name,options={}) {
    stack.push({name,index:0,...options});
    render();
  }
  function back() {
    if (stack.length===1) return panel.close();
    stack.pop();
    render();
  }
  function highlight(index,focus=true) {
    const items=entries();
    if (!items.length) return;
    const pos=Math.max(0,Math.min(items.length-1,index));
    current().index=pos;
    items.forEach((b,i)=>{
      if (b.matches('button')) b.tabIndex=i===pos?0:-1;
      b.setAttribute('aria-current',String(i===pos));
    });
    if (!focus) return;
    const target=items[pos].querySelector('.setting-edit:enabled') || items[pos].querySelector('button:enabled') || items[pos];
    target.focus({preventScroll:true});
    items[pos].scrollIntoView({block:'nearest'});
  }
  function control(host,text,click,cls='ui-action-button') {
    const button=node('button',text,cls);
    button.type='button';
    button.onclick=()=>{if (!busy && !navigating) click();};
    host.append(button);
    return button;
  }
  function item(label,value='',action='›',click,access) {
    const enabled=click && access!=='unavailable';
    const b=enabled?control(list,'',()=>{
      highlight(entries().indexOf(b));
      click();
    },'explorer-item setting-columns'):node('div','','explorer-item setting-columns');
    if (access==='unavailable') b.setAttribute('aria-disabled','true');
    rowCells(b,label,value,access);
    if (action) b.append(node('span',action,'local-action'));
  }
  function menu(items) {
    for (const [label,name] of Object.entries(items)) item(label,'','›',()=>enter(name,{label}));
  }
  function divider() {
    if (list.lastElementChild && !list.lastElementChild.matches('hr, .setting-head')) {
      list.append(node('hr',''));
    }
  }
  function heading(text) {
    divider();
    list.append(node('h3',text));
  }
  const note=text=>list.append(node('p',text,'explorer-note'));
  const reference=label=>{
    if (current().name==='Wi-Fi') {
      actionRow(label,'','device',{open:()=>native({...destination(),label})});
    } else actionRow(label,'','device',{open:()=>native(destination())});
  };
  const reading=(label,value)=>item(label,value ?? 'Not reported','',null,'information');
  async function folder(volume,path,label,refresh=false) {
    if (busy) return;
    const origin=current(), files=new FileManager(backend);
    busy=read.disabled=openNative.disabled=closeNative.disabled=true;
    status.textContent='Reading folder…';
    try {
      await files.go(volume,path);
      if (origin!==current() || !panel.open) return;
      if (refresh) {
        origin.files=files;
        render();
      } else enter(browser,{label,files});
    } catch (error) {
      presentProblem(status,error.message,'files','Unable to read this folder. Check the storage connection and try again.');
    } finally {
      busy=read.disabled=closeNative.disabled=false;
      openNative.disabled=false;
    }
  }
  // Manager's partition shortcut is not a native volume. The FTP client
  // belongs to the firmware, separate from the server used to list local files.
  const nativeVolumes=()=>volumes.filter(v=>storageKind(v)==='c64u');
  const hasRemoteFTP=()=>['C64 Ultimate','Commodore 64 Ultimate'].includes(fields.product) && fields.firmware_version==='1.2.1' &&
    fields.git_commit_hash?.startsWith('31687dbd');
  function storage(s) {
    if (!s.files) {
      const roots=nativeVolumes();
      for (const v of roots) {
        item(v.id,v.label===v.id?v.detail:v.label,'›',()=>folder(v.id,[],v.id));
      }
      if (hasRemoteFTP()) {
        divider();
        actionRow('FTP','Remote FTP Servers','device',{
          open:()=>native(destination()),
          guide:()=>dialog.show({title:'Remote FTP Servers',dismissOnly:true,panelChrome:true,accept:'Close',
            note:'A remote FTP location is a folder on another computer. Use C64U Menu highlights FTP on the C64U. It does not sign you in. For separate connections saved on this PC, open File Manager → Remote Locations. These connections do not change the C64U menu.'})
        });
      }
      if (!roots.length) note('No local storage found. Check the connection and choose Refresh.');
      return;
    }
    const {volume,path}=s.files.location;
    if (s.file) {
      reading('Name',s.file.name);
      reading('Type',typeOf(s.file).label);
      reading('Size',formatSize(s.file.size ?? null));
      reading('Folder',[volume,...path].join('/'));
      return;
    }
    for (const entry of s.files.ordered) {
      if (entry.directory || entry.browseDnp)
        item(entry.name,entry.displayName || (entry.browseDnp?'Partition':'Folder'),'›',()=>folder(volume,[...path,entry.name],entry.name));
      else item(entry.name,formatSize(entry.size ?? null),'File details',()=>enter(browser,{label:entry.name,files:s.files,file:entry}));
    }
    if (!s.files.entries.length) note('This folder is empty.');
  }
  const value=(page,key)=>rows.find(r=>r[4].page===page && r[4].label===key)?.[2];
  function systemReport(readingRow=reading,section=heading) {
    const visible=(label,fallback)=>readingRow(label,reported(info,label,fallback));
    visible('Date'); visible('Time');
    section('Version Information');
    for (const [name,key] of Object.entries({'Software version':'firmware_version','Build date':'','Build machine':'',
      'Ultimate FPGA core':'fpga_version','C64U FPGA version':'core_version','Flash Type':'','Git tag':'','Git branch':'',
      'Git hash':'git_commit_hash','Git date':''})) visible(name,fields[key]);
    section('Drive Status');
    for (const drive of ['Drive A','Drive B']) {
      const device=devices.find(d=>d.id===drive.slice(-1).toLowerCase());
      const image=device?.image;
      const split=image?.lastIndexOf('/');
      readingRow(drive,typeof device?.enabled==='boolean' ? (device.enabled?'Enabled':'Disabled') : value(drive,'Drive'));
      readingRow('Drive Bus ID',device?.number ?? value(drive,'Drive Bus ID'));
      readingRow('Drive type',device?.type || value(drive,'Drive Type'));
      readingRow('Drive ROM');
      readingRow('Mounted disk',image ? image.slice(split+1) : image===''?'No Disk Loaded':undefined);
      readingRow('Path',image && split>=0 ? image.slice(0,split+1) : undefined);
    }
    section('SoftwareIEC');
    readingRow('IEC Drive (Bus ID)',value('SoftIEC','Soft Drive Bus ID'));
    readingRow('Error string'); readingRow('Partition'); readingRow('Printer Emulation',value('Printer','IEC printer'));
    section('Cartridge Information');
    readingRow('Cartridge',value('Cartridge and ROM','Cartridge'));
    readingRow('Filename'); readingRow('Now Enabled');
    readingRow('RAM Expansion Unit',value('Memory','RAM Expansion Unit'));
    readingRow('Ultimate Command Intf.',value('Memory','Command Interface'));
    readingRow('Audio Sampler');
    section('Storage Devices');
    for (const v of nativeVolumes()) readingRow(v.id,v.label);
  }
  function accessFor(row) {
    const [,key,,group,m]=row;
    if (m.confirmedUnavailable) return 'unavailable';
    const verified=m.requiresKernalCheck && row[2]===fastReset();
    if (m.access!=='manager' && !m.stageOnly && !verified) return 'device';
    if (group==='printer') {
      const field=printerFields[key], mode=value('Printer','Emulation');
      if (!field) return 'device';
      if (['epson','ibm','commodore'].includes(field)) {
        const active=mode?.startsWith('Epson')?'epson':mode?.startsWith('IBM')?'ibm':
          mode?.startsWith('Commodore')?'commodore':null;
        if (field!==active) return active?'unavailable':'device';
      }
    } else if (!['drive-a-options','drive-b-options','iec-diagnostics'].includes(group)) {
      if (group==='video-mode' ? id('video-mode-panel').hidden : !editors.available(group)) return 'device';
    }
    return 'manager';
  }
  const wifiActions=['Enable','Disable','Disconnect','Connect to last AP','Select AP from list','Enter AP manually','Forget APs'];
  const searchFields=['Name','Group','Handle','Event','Category','Date','Type','Sort','Order','Submit'];
  const displayValue=([,key,raw,group,meta])=>group==='rom' && raw===''
    ? factoryRomAliases[key] : formatSettingValue(key,raw ?? '—',meta.format).replace(/^\s+([+-]?\d+ dB)\s*$/, '$1');
  // Measure the complete menu model together, never the current page or folder.
  // DOM measurements include the actual font, zoom, padding and button borders.
  function measureColumns() {
    if (!panel.open || !rows.length) return;
    const names=new Set([...Object.keys(mainItems),...Object.keys(audioItems),...pages(),
      ...Object.keys(commands),...wifiActions,...searchFields,'Return to Main Menu',
      'Folder','Size','Connected to','Active IP address','Interface MAC']);
    const values=new Set(['Not reported','C64U Menu Only','Partition','Folder']);
    function include(name,value) {
      names.add(name);
      if (value!=null) values.add(String(value));
    }
    for (const row of rows) {
      const meta=row[4];
      if (meta.mapped && !(meta.page==='LEDs' && row[0]==='Keyboard Lighting'))
        include(meta.label,displayValue(row));
    }
    for (const group of Object.keys(commands))
      for (const item of actionRows(group)) include(item.label,actionInfo(item));
    systemReport(include,()=>{});
    for (const snapshot of observed.values()) for (const [name,value] of Object.entries(snapshot)) include(name,value);
    for (const v of nativeVolumes()) include(v.id,v.detail);
    if (hasRemoteFTP()) include('FTP','Remote FTP Servers');
    for (const mac of [fields.wifi_mac,fields.ethernet_mac]) include('Interface MAC',mac);

    const probe=node('div','','explorer-item explorer-measure');
    probe.setAttribute('aria-hidden','true');
    function sample(text,button=false) {
      const el=node(button?'button':'span',text,button?'ui-action-button':'');
      probe.append(el);
      return el;
    }
    const samples=[[...names].map(t=>sample(t)),[...values].map(t=>sample(t)),
      [sample('Use C64U Menu',true)],['Edit Setting','Run in Manager'].map(t=>sample(t,true)),
      [sample(' '.repeat(5))]];
    list.append(probe);
    try {
      // Long paths and device-provided strings wrap in their cell. Exclude
      // outliers rather than letting one such value enlarge every page.
      const limit=30*parseFloat(getComputedStyle(probe).fontSize);
      const widths=samples.map((group,i)=>group.reduce((max,el)=>{
        const width=el.getBoundingClientRect().width;
        return i<2 && width>limit ? max : Math.max(max,width);
      },0));
      ['name','value','device','manager','gap'].forEach((key,i)=>
        list.style.setProperty('--explorer-'+key,widths[i]+'px'));
    } finally { probe.remove(); }
  }
  // Browser zoom can change border rounding even when the CSS font size is unchanged.
  window.addEventListener('resize',measureColumns);
  document.fonts.addEventListener('loadingdone',measureColumns);
  function settings(page) {
    const columns=node('div','','setting-columns setting-head');
    for (const title of ['Setting Name','Current Value']) columns.append(node('span',title));
    list.append(columns);
    if (page==='Wi-Fi') {
      for (const name of wifiActions) reference(name);
      divider();
    }
    let previous;
    for (const row of rows.filter(r=>r[4].mapped && r[4].page===page)) {
      const m=row[4];
      // The 1.2.1 REST index also includes keyboard lighting on the
      // reference unit. Only the LED strip was present in its menu.
      if (page==='LEDs' && row[0]==='Keyboard Lighting') continue;
      const group=page==='LEDs' ? (row[0]==='LED Strip Settings'?'LED Strip (if installed)':'Power LED') : m.heading;
      if (group && group!==previous) heading(previous=group);
      else if (m.divider) divider();
      if (m.information) {
        reading(m.label,reported(page,m.label,displayValue(row)));
      } else if (m.label==='Visual SID Address Editor') {
        actionRow(m.label,'C64U Menu Only','device',{open:()=>native(destination())});
      } else {
        const access=accessFor(row);
        actionRow(m.label,displayValue(row),access,{
          heading:m.heading,
          open:()=>native(destination()),
          edit:access==='manager'?()=>edit(row):null
        });
      }
      for (const text of m.notes || []) note(text);
    }
    if (page==='Wi-Fi' || page==='Ethernet') {
      heading('Status');
      if (page==='Wi-Fi') reading('Connected to',reported(page,'Connected to'));
      reading('Active IP address',reported(page,'Active IP address'));
      reading('Interface MAC',reported(page,'Interface MAC',fields[page==='Wi-Fi'?'wifi_mac':'ethernet_mac']));
    }
  }
  // Shortcut history belongs to Back, never to a physical menu route.
  function menuPath() {
    const start=stack.findLastIndex(page=>page.shortcut);
    return start<0?stack:[stack[0],...stack.slice(start)];
  }
  function renderPath() {
    const route=menuPath();
    const crumbs=[];
    route.forEach((entry,i)=>{
      // Advanced Settings sections are headings on one page, not extra stack frames.
      if (entry.section) crumbs.push({label:entry.section,target:route[i-1],section:true});
      crumbs.push({label:entry.label || entry.name,target:entry});
    });
    renderBreadcrumb(id('index-path'),crumbs.map(c=>c.label),index=>{
      const {target,label,section}=crumbs[index];
      const depth=stack.indexOf(target);
      if (busy || navigating || depth<0) return;
      stack.length=depth+1;
      if (target.name===setup && !section) target.index=0;
      render();
      if (section) {
        const group=Array.from(list.querySelectorAll('h3')).find(el=>el.textContent===label);
        const first=entries().indexOf(group?.nextElementSibling);
        if (first>=0) highlight(first);
        group?.scrollIntoView({block:'start'});
      }
    },'→');
  }
  function contextKeys(s) {
    const labels={...sections,F8:s.name===main || (s.name===browser && !s.files)?'Exit':'Back'};
    if (!help[s.name] && s.name!==info && s.name!==actions && !s.action) labels.F7=keyLabels.F7;
    if (entries().length>1 || list.scrollHeight>list.clientHeight+1) {
      labels.F3=keyLabels.F3;
      labels.F5=keyLabels.F5;
    }
    return labels;
  }
  const keyButtons=['F1','F3','F5','F7','F2','F4','F6','F8'].map(key=>{
    const button=control(keys,key,()=>command(key));
    button.dataset.key=key;
    return button;
  });
  const backButton=id('index-back');
  backButton.onclick=()=>command('ArrowLeft');
  function updateKeys(labels={}) {
    for (const button of keyButtons) {
      const key=button.dataset.key;
      button.disabled=!labels[key];
      button.textContent=key+' · '+(key==='F6' ? 'CommoServe Search' : labels[key] || keyLabels[key]);
    }
    backButton.disabled=stack.length<2;
  }
  function command(key) {
    if (key==='Escape' && !stack.length) return panel.close();
    if (busy || navigating || !stack.length) return;
    const s=current(), page=s.name;
    if (['Escape','ArrowLeft','Backspace'].includes(key)) return back();

    if (key==='ArrowRight' && pages().includes(page)) return;
    if (key==='Enter' || key===' ' || key==='ArrowRight') return entries()[s.index]?.click();
    if (Object.hasOwn(sections,key)) {
      if (page===sections[key]) {
        s.index=0;
        return render();
      }
      return enter(sections[key],{shortcut:page!==main && (page!==browser || !!s.files)});
    }
    if (/^F\d$/.test(key)) {
      const labels=contextKeys(s);
      if (!labels[key]) return;
      if (key==='F8') return labels.F8==='Exit'?panel.close():back();
      if (key==='F7') return enter(page===search?'CommoServe Help':page===main || page===browser?'Browser Help':'Setup Menu Help');
    }
    const delta={ArrowDown:1,ArrowUp:-1,F3:-10,F5:10}[key];
    if (delta && entries().length>1) highlight(s.index+delta);
    else if (delta) list.scrollBy(0,delta*32);
  }
  function render() {
    const s=current(),page=s.name;
    list.replaceChildren();list.scrollTop=0;
    openNative.disabled=false;
    read.disabled=!!s.file;
    renderPath();
    if (help[page]) list.tabIndex=0; else list.removeAttribute('tabindex');
    status.textContent='';
    if (help[page]) {
      for (const text of help[page]) note(text);
    } else if (page===main) menu(mainItems);
    else if (page==='Audio Setup') menu(audioItems);
    else if (page===setup) {
      let section;
      for (const name of pages()) {
        const meta=rows.find(r=>r[4].mapped && r[4].page===name)[4];
        if (section!==meta.section) heading(section=meta.section);
        item(name,'','›',()=>enter(name,{section:meta.section}));
      }
    } else if (page===actions) {
      for (const name of Object.keys(commands)) item(name,'','›',()=>enter(name,{action:true}));
      item('Return to Main Menu','','›',()=>{stack.length=1;render();});
    } else if (s.action) {
      actionPage(page);
    } else if (page===browser) {
      storage(s);
    } else if (page===info) systemReport();
    else if (page===search) {
      for (const label of searchFields) reference(label);
      note('Only download software you have the necessary rights or licenses to use.');
    } else {
      settings(page);
    }
    updateKeys(contextKeys(s));
    if (entries().length) highlight(s.index);
    else {list.tabIndex=0;list.focus();}
    if (!s.index) list.scrollTop=0;
  }
  function destination() {
    const tip=help[current().name] ? current().name : '';
    const entry=tip ? stack.at(-2) : current();
    const route=menuPath();
    const parent=route[route.indexOf(entry)-1];
    const page=entry.action?'action:'+entry.name:entry.name;
    const meta={page,help:tip,path:id('index-path').title,via:parent?.name,
      browser:route.some(v=>v.name===browser)};
    if (tip) return meta;
    if (page===browser && entry.files) {
      const volume=entry.files.location.volume;
      if (nativeVolumes().some(v=>v.id===volume)) {
        meta.label=volume;
        meta.folder=true;
      }
      return meta;
    }
    if ([main,setup,'Audio Setup',actions].includes(page) || pages().includes(page) && !entry.action ||
        page===browser && !entry.files && entries()[entry.index]?.matches('.explorer-setting')) {
      const selected=entries()[entry.index];
      if (selected) {
        meta.label=selected.firstElementChild.textContent;
        meta.heading=selected.dataset.heading || '';
        meta.path+=' → '+meta.label;
      }
    }
    return meta;
  }
  const openNative=id('index-open-native');
  const closeNative=id('index-close-native');
  closeNative.onclick=()=>{if (!busy) void native({close:true,path:'Return to the previous C64 screen without saving.'});};
  openNative.onclick=()=>{
    if (!busy && stack.length && rows.length) void native(destination());
  };
  async function load() {
    if (busy) return;
    busy=read.disabled=openNative.disabled=closeNative.disabled=true;
    status.textContent='Reading current values…';
    try {
      const data=await backend.request('settings-index');
      if (!Array.isArray(data) || !data.some(r=>r[4]?.mapped)) throw Error('Unverified firmware menu');
      observed.clear();
      rows=data;
      const [report,storage,drives,printer]=await Promise.allSettled([backend.systemInfo(),backend.volumes(),
        backend.request('drive-status'),backend.request('printer-status'),prepare()]);
      devices=Array.isArray(drives.value)?drives.value:[];
      printerPower=({Enabled:true,Disabled:false})[printer.value?.enabled?.current];
      fields=report.value?.fields || {};
      volumes=storage.value || [];
      if (panel.open) {measureColumns();render();}
    } catch (error) {
      rows=[];fields={};volumes=[];list.replaceChildren();stack.length=0;updateKeys();
      presentProblem(status,error.message,'settings','Manager could not verify the 1.2.1 menu. Check the connection and choose Refresh.');
    } finally {busy=read.disabled=closeNative.disabled=false;openNative.disabled=!stack.length;}
  }
  new ResizeObserver(()=>{
    if (panel.open && !busy && current()) updateKeys(contextKeys(current()));
  }).observe(list);
  panel.addEventListener('keydown',event=>{
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    const key=event.key;
    if (['Enter',' '].includes(key) && !event.target.matches('button.explorer-item')) return;
    if (!(Object.hasOwn(keyLabels,key) || ['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Escape','Backspace','Enter',' '].includes(key))) return;
    event.preventDefault();event.stopPropagation();
    if (!event.repeat || ['ArrowUp','ArrowDown'].includes(key)) command(key);
  });
  read.onclick=()=>{
    if (!panel.open || busy || navigating) return;
    if (current()?.files) {
      const {volume,path}=current().files.location;
      return folder(volume,path,current().label,true);
    }
    if (!stack.length) stack.push({name:main,index:0});
    void load();
  };
  panel.querySelector('[data-close]').onclick=()=>panel.close();
  function open() {
    if (panel.open) return;
    const show = () => {
      if (panel.closest('#explorer-workspace')) return panel.show();
      // Standalone Explorer has no page title bar. Use the same control in its dialog.
      const home=read.parentElement;
      panel.querySelector('[data-close]').before(read);
      panel.addEventListener('close',()=>home.append(read),{once:true});
      panel.showModal();
    };
    if (busy) {show();return;}
    stack.length=0;stack.push({name:main,index:0});
    renderPath();
    list.replaceChildren();updateKeys();
    show();void load();
  }
  return open;
}
