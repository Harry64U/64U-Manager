// SPDX-License-Identifier: GPL-2.0-or-later
import {reviewHelp} from './setting-help.js';
import {formatSettingValue} from './model.js';
import {presentProblem} from './user-messages.js';
const tasks = {
  "everyday": [
    "Run ordinary C64 software",
    "Original timing helps older programs run predictably. Check logging and single-SID mirroring.",
    "Keep intentional turbo or custom routing for software that requires it."
  ],
  "games": [
    "Play a joystick game",
    "Restore standard port order and timing. Check for a forced paddle input.",
    "Keep swapped ports or keyboard controls if your game needs them."
  ],
  "disk": [
    "Load a multi-file disk",
    "Check the drive number for follow-up loads and review what happens when you mount a disk.",
    "Check physical device numbers first. Leave custom loaders and mounted disks alone."
  ],
  "music": [
    "Listen through a monitor or amplifier",
    "Check HDMI and unmute the primary SID at a reduced level when routing is clear.",
    "Lower the amplifier first. Master volume affects other channels. Keep stereo panning for multi-SID music."
  ],
  "speaker": [
    "Listen on the built-in speaker",
    "Check speaker enable and the primary SID channel to hear local sound.",
    "Review every speaker level first. Shared addresses need manual review."
  ],
  "virtual": [
    "Match a virtual SID sound",
    "Match combined waveforms to the mapped filter family for consistent emulation.",
    "Keep deliberate sound mixes. Physical components stay separate."
  ],
  "mouse": [
    "Use a mouse in an application",
    "Use mouse input and constant pointer speed for precise movement.",
    "Keep cursor emulation for keyboard-only programs."
  ],
  "tape": [
    "Load a tape image",
    "Match tape speed to known PAL or NTSC timing for more reliable loading.",
    "Check the recording region first. Hybrid video modes need manual review."
  ],
  "reu": [
    "Run a program requiring 512 KB of expansion RAM",
    "Review REU mode and capacity to meet the program requirement. Larger sizes are kept.",
    "Save expansion data first. Check cartridge conflicts and any GeoRAM requirement."
  ],
  "network": [
    "Manage files on a trusted network",
    "Review web and FTP access for settings and file transfers.",
    "Keep unused services off. Changes can disconnect Manager. Never expose services publicly."
  ],
  "print": [
    "Reset standard page margins and height",
    "Review the two documented page values for consistent printing with an enabled printer.",
    "Finish pending jobs and check custom paper sizes first."
  ],
  "development": [
    "Work with long filenames",
    "Keep both ends of filenames visible while preserving speed and logging choices.",
    "Test acceleration separately with compatible software. Check the result at original speed too."
  ]
};
const board='U64 Specific Settings', cart='C64 and Cartridge Settings';
const category=(...names)=>r=>names.includes(r.category);
const field=(name,pattern)=>r=>r.category===name && pattern.test(r.key);
const any=(...rules)=>r=>rules.some(rule=>rule(r));
const machine=pattern=>field(board,pattern);
const turbo=machine(/^Turbo Control$/);
const timing=machine(/^(Turbo Control|System Mode)$/);
const driveA=category('Drive A Settings');
const driveB=category('Drive B Settings');
const soft=category('SoftIEC Drive Settings');
const dma=field(cart,/^DMA Load Mimics ID:$/);
const bus=machine(/^(Serial Bus Mode|SpeedDOS Parallel Cable|Burst Mode Patch)$/);
const monitor=machine(/^(System Mode|HDMI |Analog Video|Digital Video|Palette Definition|Adjust Color Clock)/);
const audio=category('Audio Mixer'), speaker=category('Speaker Mixer');
const sockets=category('SID Sockets Configuration');
const routing=field('SID Addressing',/Address|Range Split/);
const virtual=category('UltiSID Configuration');
const joystick=any(machine(/^Joystick Swapper$/),field('SID Addressing',/^Paddle Override$/));
const mouse=machine(/Mouse/);
const reu=field(cart,/^(RAM Expansion Unit|REU )/);
const network=category('Network Settings','Ethernet Settings','WiFi settings');
const printer=category('Printer Settings');
const development=field('User Interface Settings',/^(Filename overflow squeeze|Auto Save Config)$/);
const everyday=any(turbo,field('User Interface Settings',/^Auto Save Config$/),
  field('SID Addressing',/^Auto Address Mirroring$/),field('SoftIEC Drive Settings',/^Log Every Operation$/));
const profilesByTask={
  everyday, games:any(turbo,joystick), disk:any(driveA,dma,turbo),
  music:any(audio,routing,sockets,turbo,machine(/^Digital Video Mode$/)),
  speaker:any(speaker,routing,sockets,turbo),
  virtual:any(virtual,field('SID Addressing',/^UltiSID [12] Address$/)),
  mouse, tape:any(timing,category('Tape Settings')), reu, network, print:printer, development
};
const pageScopes={
  drives:[any(driveA,driveB,soft,dma,bus),'disk'],
  'drive-a-options':[driveA,'disk'], 'drive-b-options':[driveB], 'iec-diagnostics':[soft],
  storage:[field('User Interface Settings',/^Filename overflow squeeze$/),'development'],
  printer:[printer,'print'], mixers:[any(audio,speaker),'music','speaker'],
  input:[any(joystick,mouse),'games','mouse'], lighting:[any(category('LED Strip Settings','Keyboard Lighting'),machine(/^LED Select/))],
  hardware:[machine(/^(UserPort Power Enable|Power On After Power Loss|Wake On Wi-Fi)$/)],
  streams:[category('Data Streams')], modem:[category('Modem Settings')],
  network:[network,'network'], 'system-bus':[bus], 'native-menu':[category('User Interface Settings'),'development'],
  cpu:[machine(/^(Turbo Control|CPU Speed|Badline Timing|SuperCPU Detect)/),'everyday'],
  'video-output':[monitor], reu:[reu,'reu'], cartridge:[field(cart,/^(Cartridge|Bus |Map Ultimate Audio|RAM Expansion Unit|REU )/),'reu'],
  rom:[r=>(r.category===cart || driveA(r) || driveB(r)) && /ROM/.test(r.key) && !r.key.startsWith('Bus ')],
  sid:[any(sockets,routing,virtual,machine(/SID|UltiSid/)),'virtual','music','speaker'],
  audio:[any(audio,speaker,sockets,routing,virtual),'music','speaker','virtual'],
  memory:[category(cart),'reu'], compatibility:[any(timing,joystick,category('Tape Settings'),development),'everyday','games','tape','development'],
  connection:[field('Network Settings',/^(Host Name|Web Remote Control Service|FTP File Service)$/),'network'],
  manager:[field('Network Settings',/^Web Remote Control Service$/)],
  summary:[everyday,'everyday']
};
const steps=['connection','storage','drives','video-output','audio','input','memory','compatibility','network','summary'];

// Keep the server's original catalogue indices for comparisons and its signed
// review token for Apply. No unscoped rows enter the view or selection model.
export function scopeReview(source,context,intent) {
  const main=context==='settings';
  const storage=source.storageProfiles || {};
  const shared=any(dma,bus,turbo,field(cart,/^(Cartridge|Cartridge Preference|Kernal ROM)$/));
  const general=any(shared,field('Drive A Settings',/^(Drive|Drive Type|Drive Bus ID)$/),
    field('Drive B Settings',/^(Drive|Drive Type|Drive Bus ID)$/),soft);
  const rules={...profilesByTask};
  for(const [key,profile] of Object.entries(storage))
    rules[key]=key==='general-storage'?general:profile.category?any(category(profile.category),shared):shared;
  const locations={drives:Object.keys(storage),'drive-a-options':['disk'],'drive-b-options':['disk-b'],'iec-diagnostics':['hard']};
  const storagePage=Object.hasOwn(locations,context) && !!source.storageProfiles;
  const [page,...allowed]=storagePage?[()=>true,...locations[context]]:pageScopes[context] || [()=>false];
  const available=main?Object.keys(source.usages):allowed;
  const usages=Object.fromEntries(available.filter(k=>source.usages[k]).map(k=>[k,source.usages[k]]));
  if (main) usages.all='All Settings';
  else if (!storagePage && (!allowed.length || allowed.some(k=>source.rows.some(r=>page(r) && !rules[k](r)))))
    usages.page='Page settings';
  if (!Object.hasOwn(usages,intent)) throw Error('Choose a profile for this page.');
  const rows=[], alternatives={};
  const compare=available.filter(k=>k!==intent && source.alternatives?.[k]);
  for (const [index,row] of source.rows.entries()) {
    if (!main && !page(row)) continue;
    if (rules[intent] && !rules[intent](row)) continue;
    rows.push({...row,index});
    for (const key of compare) {
      if (!rules[key]?.(row)) continue;
      const alt=source.alternatives[key][index];
      (alternatives[key]??={})[index]=alt || {outcome:row.outcome};
    }
  }
  return {...source,rows,usages,alternatives,storage:context==='storage'||intent==='all'?source.storage:[]};
}

export function bindRecommendations(panel, backend, element, dialog, openRecovery, launchers, profiles) {
  const helpLink=reviewHelp(panel);
  const get = name => panel.querySelector('[data-rec="'+name+'"]');
  const usage = get('usage'), filter = get('filter'), search = get('search');
  const other = get('other'), notes = get('notes'), recover = get('recover');
  let snapshot;
  const alternative = row => plan.alternatives?.[other.value]?.[row.index];
  const relevant = row => row.proposed!=null || alternative(row)?.proposed!=null;
  const nav = get('categories'), list = get('rows'), selected = new Set();
  let context, plan, group, launcher, busy = false, changed = false, visible = [];
  function message(text) { get('message').textContent = text; }

  function controls() {
    for (const n of panel.querySelectorAll('button,select,input')) n.disabled = busy;
    for (const n of [usage,other,filter,search]) n.disabled = busy || !plan;
    other.disabled ||= !plan?.alternatives;
    get('saved').disabled = busy || selected.size>0 || !profiles.available();
    get('saved').title = selected.size ? 'Clear selections before opening saved profiles.' :
      !profiles.available() ? 'Connect to the machine and finish other actions first.' : 'Open your saved profiles on the SD card.';
    get('switch').hidden = !plan || !other.value;
    get('apply').title = selected.size ? 'Check each selected setting before applying.' : 'Check at least one selectable change first.';
    get('category').title = visible.length ? 'Only selectable rows in this view are included.' : 'No selectable changes in this view.';
    const marked = visible.length && visible.every(r=>selected.has(r));
    get('category').textContent = (marked ? 'Deselect shown' : 'Select all shown')+' ('+visible.length+')';
    get('category').disabled = busy || !visible.length || !plan?.token;
    if (plan && !busy && !plan.blocked) {
      if (selected.size) message('Review selected includes hidden choices. Clear selection to start over.');
      else if (other.value) message('Only the active profile can be selected. Switching profiles clears your selection.');
      else if (plan.rows.some(row=>row.eligible)) message('Check a change to review it. Refresh or switch profiles to clear your selection.');
      else message('No selectable changes. Check Manual review for protected settings or choose another task.');
    }
    get('clear').disabled = busy || !selected.size;
    get('apply').disabled = busy || !selected.size || !plan?.token;
    get('apply').textContent = 'Review selected ('+selected.size+')';
  }

  function item(row) {
    const line = element('div'), box = element('input'), card = element('details');
    if (row.eligible && plan.token) {
      box.type = 'checkbox';
      box.setAttribute('aria-label',row.category+' · '+row.key);
      box.checked = selected.has(row);
      box.onchange = () => {
        if (box.checked) selected.add(row); else selected.delete(row);
        if (filter.value==='selected') render(); else controls();
      };
      line.append(box);
    }
    const alt = alternative(row);
    const head = element('summary'), name = element('span');
    const title=element('strong');
    title.append(helpLink(row,usage.selectedOptions[0]?.text || 'Recommended Settings'));
    name.append(title,element('small',row.category+' · '+row.kind));
    const target = row.proposed ?? (row.outcome==='Unknown'?'Unavailable':row.outcome==='Reported only'?'Read only':'Keep current');
    head.append(name,element('span',formatSettingValue(row.key,row.current ?? 'Hidden or unavailable')),
      element('span',formatSettingValue(row.key,target)),element('span',row.outcome));
    if (other.value) {
      const comparison = head.lastElementChild;
      comparison.textContent = formatSettingValue(row.key,alt?.proposed ?? (row.current==null?'Unavailable':'Keep current'));
      if (alt) comparison.append(element('small',alt.outcome));
      else comparison.textContent='Outside this profile';
      comparison.classList.toggle('usage-difference',!!alt && (alt?.proposed ?? row.current)!==(row.proposed ?? row.current));
      head.children[2].append(element('small',row.outcome));
    }
    if (!other.value) head.dataset.state = row.outcome;
    else head.setAttribute('aria-label',row.key+' · Current '+formatSettingValue(row.key,row.current ?? 'unavailable')+
      ' · '+usage.selectedOptions[0].text+' '+head.children[2].innerText+
      ' · '+other.selectedOptions[0].text+' '+head.children[3].innerText);
    card.append(head);
    const extra=element('details');
    extra.append(element('summary','Technical details and recovery limits'));
    for (const [label,value] of [['Reason',row.why],['Benefit',row.benefit],
      ['Comparison',alt?.proposed!=null ? alt.why+' '+alt.benefit : null],['Duration',row.scope],
      ['Purpose',row.purpose],
      ['Requires',row.needs],['Compatibility and conflicts',row.conflicts],['Default',row.factory],
      [row.status,row.reason]]) {
      if (!value) continue;
      const p = element('p');
      p.append(element('strong',label+' · '),String(value));
      (['Purpose','Default',row.status].includes(label) ? extra : card).append(p);
    }
    card.append(extra);
    line.append(card);
    return line;
  }

  function render() {
    if (!plan) return;
    const q = search.value.trim().toLowerCase(), mode = filter.value;
    if (group==='Storage' && (q || mode!=='all')) group='';
    const matches = plan.rows.filter(r =>
      (mode==='all' || (mode==='tasks' && relevant(r)) || (mode==='Verified factory default' && /^(Verified factory|Firmware-reported)/.test(r.factory)) ||
         r.kind===mode || r.outcome===mode || (mode==='eligible' && r.eligible)
        || (mode==='selected' && selected.has(r))) &&
      (r.category+' '+r.key+' '+r.purpose).toLowerCase().includes(q));
    const categories=[...new Set(matches.map(r=>r.category))];
    if (group!=='Storage' && !categories.includes(group)) group='';
    const rank=r=>r.outcome==='Suggested change'?0:r.outcome==='Manual review'?1:r.outcome==='Already correct'?2:3;
    const rows=matches.filter(r=>!group || group===r.category).sort((a,b)=>rank(a)-rank(b));
    visible = rows.filter(r=>r.eligible);
    const expanded = new Set([...notes.querySelectorAll('details[open]')].map(n=>n.dataset.intent));
    notes.replaceChildren();
    for (const id of [usage.value,other.value].filter(Boolean)) {
      const profile=plan.storageProfiles?.[id];
      if (!profile && (!tasks[id] || context!=='settings')) continue;
      const note = element('details');
      note.dataset.intent=id;
      note.open=expanded.has(id);
      const [task,action,limit] = profile ? [profile.label,
        id==='general-storage' ? Object.values(plan.storageProfiles).filter(p=>p!==profile).map(p=>p.label).join(' · ') :
          profile.ready ? 'Check drive emulation and the number for follow-up loads. The DMA setting affects every drive.' :
          profile.conflict ? 'Check the shared number in Drives. An offline physical drive keeps its reservation.' :
          id.startsWith('physical-') ? 'Check power, cable and the number on the drive. Manager has not tested the connection.' :
          'Check the assignment and power in Drives. No hardware will be enabled here.',
        'Keep your cartridge and KERNAL unless the software requires a different loader.'] : tasks[id];
      note.append(element('summary',(id===usage.value?'Active · ':'Compare · ')+task),
        element('p',action+' '+limit));
      notes.append(note);
    }
    const scroll = nav.scrollTop;
    nav.replaceChildren();
    const overview=usage.value==='all'?'All Settings':'Relevant settings';
    for (const c of ['',...categories,...(plan.storage?.length?['Storage']:[])]) {
      const button = element('button',c || overview);
      if (c!=='Storage') button.append(element('span',String(matches.filter(r=>!c || r.category===c).length)));
      button.setAttribute('aria-current',String(c===group));
      button.onclick = () => { group=c; render(); nav.querySelector('[aria-current=true]').focus(); };
      nav.append(button);
    }
    nav.scrollTop = scroll;
    const active = nav.querySelector('[aria-current=true]');
    if (active && (active.offsetTop < nav.scrollTop || active.offsetTop+active.offsetHeight > nav.scrollTop+nav.clientHeight)) {
      active.scrollIntoView({block:'nearest'});
    }
    list.replaceChildren();
    list.scrollTop = 0;
    get('category').hidden = group==='Storage';
    get('title').textContent = (group || overview)+' · '+rows.length+' shown';
    if (group==='Storage') {
      get('title').textContent = 'Storage · read-only checks';
      for (const r of plan.storage) list.append(element('strong',r.title),element('p',r.finding+' '+r.action));
    } else if (rows.length) {
      const header = element('div');
      const headings = other.value ? ['Setting · expand for details','Current','Active · '+plan.usages[usage.value],
        'Compare · '+plan.usages[other.value]] : ['Setting · expand for details','Current','Recommended','Assessment'];
      for (const title of headings) header.append(element('strong',title));
      list.append(header,...rows.map(item));
      if (!other.value) list.querySelector('details').open = true;
    } else list.append(element('p','No matching settings. Clear Find or change the filter.'));
    controls();
  }

  function reset() {
    plan=null;
    selected.clear();
    visible=[];
    notes.replaceChildren();
    other.value='';
    for (const el of [nav,list,get('title'),get('identity')]) el.replaceChildren();
    get('category').hidden=true;
  }

  async function review(intent) {
    if (busy) return;
    reset();
    snapshot=null;
    recover.textContent='Review previous settings';
    recover.hidden=true;
    busy=true;
    controls();
    message('Reading current settings and checking hardware…');
    try {
      const task=['all','page'].includes(intent)?'everyday':intent;
      plan=scopeReview(await backend.request('recommendations-review',{usage:task}),context,intent);
      usage.replaceChildren(...Object.entries(plan.usages).map(([k,v])=>new Option(v,k)));
      usage.value=intent;

      other.replaceChildren(new Option('Choose another profile',''),...Object.entries(plan.usages)
        .filter(([key])=>plan.alternatives[key]).map(([key,name])=>new Option(name,key)));
      other.closest('label').hidden=other.options.length<2;
      const count=plan.rows.filter(row=>row.eligible).length;
      get('identity').textContent=count===1?'1 recommended change':count+' recommended changes';
      render();
      if (plan.blocked) presentProblem(get('message'), plan.blocked, 'settings');
    } catch (error) { reset(); presentProblem(get('message'), error.message, 'settings'); }
    finally { busy=false; controls(); }
  }

  get('apply').onclick = async () => {
    if (busy || !plan?.token || !selected.size) return;
    busy=true;
    controls();
    const preview = element('div');
    preview.className='advice-confirm';
    preview.tabIndex=0;
    for (const r of selected) preview.append(element('p',r.category+' · '+r.key+' · '+formatSettingValue(r.key,r.current)+' → '+formatSettingValue(r.key,r.proposed)));
    try {
      const ok=await dialog.show({title:'Apply '+selected.size+' selected changes?',
        note:plan.device.model+' · '+plan.device.machine.slice(0,10)+' · '+usage.selectedOptions[0].text+
          '. A verified partial recovery snapshot will be saved first. Session only. Keep the machine idle during readback.',
        fields:[preview],accept:'Apply selected',focusCancel:true,destructive:true});
      if (!ok) return;
      changed=true;
      message('Checking the preview, saving recovery data and verifying changes…');
      const result=await backend.request('recommendations-apply',{usage:plan.usage,token:plan.token,
        selected:[...selected].map(r=>[r.category,r.key]),confirmed:true});
      reset();
      get('title').textContent='Verified session changes';
      list.append(preview,element('p','Review previous settings compares the saved values with this machine. Check for later edits before restoring.'));
      snapshot=result.snapshot;
      recover.hidden=false;
      message(result.verified+' verified. Recovery snapshot '+result.snapshot.slice(0,12)+' in Backup & Recovery. Refresh to reassess.');
    } catch (error) {
      reset();
      get('title').textContent='Check the current configuration';
      list.append(element('p','Refresh before retrying. If rollback is uncertain, compare the matching Before change snapshot in Backup & Recovery.'));
      recover.hidden=false;
      recover.textContent='Backup & Recovery';
      presentProblem(get('message'), error.message, 'backup');
    } finally { busy=false; controls(); }
  };
  get('category').onclick = () => {
    const clear=visible.every(r=>selected.has(r));
    for (const r of visible) if (clear) selected.delete(r); else selected.add(r);
    render();
  };
  get('clear').onclick = () => { selected.clear(); render(); };
  get('refresh').onclick = () => { filter.value='all'; review(usage.value || 'everyday'); };
  function activate(intent) {
    group='';
    filter.value='all';
    search.value='';
    review(intent);
  }
  usage.onchange = () => activate(usage.value);
  other.onchange = () => {
    group='';
    filter.value='all';
    search.value='';
    render();
  };
  get('switch').onclick=()=>activate(other.value);
  recover.onclick=()=>openRecovery(snapshot);
  document.getElementById('configuration-backups').addEventListener('configuration-restored',()=>{
    if (panel.open) {
      reset();
      recover.hidden=true;
      changed=true;
      controls();
      get('title').textContent='Configuration restored';
      message('Refresh to review current settings.');
    } else {
      document.querySelector('[data-advice=guided]').dispatchEvent(new Event('advice-applied'));
    }
  });
  filter.onchange=search.oninput=render;
  get('saved').onclick=()=>{
    if (busy || selected.size || !profiles.available()) return;
    panel.close();
    profiles.open();
  };
  get('close').onclick=()=>panel.close();
  panel.oncancel=e=>{ if (busy) e.preventDefault(); };
  panel.onclose=()=>{
    reset();
    if (changed) {
      panel.dispatchEvent(new Event('configuration-changed'));
      launcher.dispatchEvent(new Event('advice-applied'));
      if (launcher.dataset.advice!=='guided') {
        document.querySelector('[data-advice=guided]').dispatchEvent(new Event('advice-applied'));
      }
    }
  };
  for (const button of launchers) {
    const origin=button.dataset.advice;
    if (origin!=='panel') button.hidden=false;
    button.onclick=()=>{
      if (busy || panel.open) return;
      launcher=button;
      get('saved').hidden=origin!=='settings';
      panel.querySelector('.usage-help').open=false;
      changed=false;
      context=origin==='panel'?button.dataset.group:origin;
      if (origin==='guided') {
        const step=[...document.querySelectorAll('#guided-setup nav button')].findIndex(b=>b.matches('[aria-current=step]'));
        context=steps[step] || 'summary';
      }
      group=context==='storage'?'Storage':'';
      usage.replaceChildren();
      other.replaceChildren();
      panel.style.setProperty('--heading-color',getComputedStyle(button).getPropertyValue('--heading-color'));
      filter.value='all';
      search.value='';
      panel.showModal();
      review(({'settings':'everyday',drives:'general-storage','drive-b-options':'disk-b','iec-diagnostics':'hard'})[context] ||
        pageScopes[context]?.[1] || 'page');
    };
  }
}
