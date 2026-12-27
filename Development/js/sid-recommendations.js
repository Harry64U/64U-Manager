// SPDX-License-Identifier: CC0-1.0
import {settingHelpLink} from './setting-help.js';
// Render a read-only proposal. Only the caller can stage returned values.
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  return el;
}

const banks = ['UltiSID 1','UltiSID 2'];
const sockets = ['SID Socket 1','SID Socket 2'];
const label = key => key === 'Allow Autoconfig uses UltiSid' ? 'Allow UltiSID Autoconfig'
  : /^SID Socket [12]$/.test(key) ? key+' Enable' : key;
const hex = n => '$'+n.toString(16).toUpperCase().padStart(4,'0');

function instances(config, mixer) {
  const result = [];
  for (const name of [...sockets,...banks]) {
    const physical = sockets.includes(name), slot = name.at(-1);
    const bus = physical ? 'Socket '+slot : name;
    const volume = mixer['Vol '+bus.replace('UltiSID','UltiSid')], pan = mixer['Pan '+bus];
    const base = config[name+' Address'];
    const split = physical ? 'Off' : config['UltiSID Range Split'];
    const offsets = [0];
    for (const match of (split || '').matchAll(/A(\d)/g)) {
      offsets.push(...offsets.map(n=>n | (1<<Number(match[1]))));
    }
    const model = physical ? config['SID Detected Socket '+slot] : null;
    const inactive = physical && (model==='None' ? 'Empty' : !['6581','8580'].includes(model)
      ? 'Unverified' : config[name]!=='Enabled' ? 'Disabled' : '');
    const mask = offsets.at(-1);
    for (const offset of offsets) {
      const address = !inactive && /^\$D[4567EF][02468ACE]0$/.test(base)
        ? (parseInt(base.slice(1),16) & ~mask) | offset : null;
      const route = inactive || (address==null ? 'Unmapped' : '');
      result.push({name:bus+(mask?' '+String.fromCharCode(65+offsets.indexOf(offset)):''),
        address,route,volume,pan});
    }
  }
  for (const item of result) {
    item.shared = item.address!=null && result.some(other=>other!==item && item.address===other.address);
  }
  return result;
}

function map(data, config, mapHost) {
  const {mixer,physical,virtual,unsupported} = data;
  const rows = instances(config,mixer);
  const unique = rows.filter(r=>r.address!=null && !r.shared).length*3;
  const master = mixer['Vol Master'];
  mapHost.replaceChildren();
  const counts = node('div',null,'sid-capacity');
  for (const [key,value] of [
    ['Physical SIDs',physical+(unsupported.length?' + unknown':'')],['Virtual capacity',virtual],
    ['Potential voices',(physical+virtual)*3],['Unique voices¹',unique],['HW verified','Unknown']
  ]) {
    const box = node('div');
    box.append(node('strong',value),node('span',key));
    counts.append(box);
  }
  mapHost.append(counts,node('div','Master volume · '+(master || 'Unavailable')+
    ' · Volume and pan shared within each FPGA bank'));
  const grid = node('div',null,'sid-address-map');
  for (const r of rows) {
    const muted = master==='OFF' || r.volume==='OFF';
    const issue = r.route || (r.shared ? 'Overlap' : muted ? 'Muted' :
      !master || !r.volume || !r.pan ? 'Check mixer' : '');
    const tile = node('div',null,'sid-instance');
    const title = node('strong',r.name);
    const voices = node('span',null,'sid-voices');
    if (r.address!=null) {
      for (const v of [1,2,3]) voices.append(node('span','V'+v));
    }
    tile.append(title,voices,node('span',r.address==null ? r.route :
      hex(r.address)+'–'+hex(r.address+31)+(issue?' · '+issue:'')),
      node('span',(r.volume || '—')+' · '+(r.pan || '—')));
    if (issue) tile.classList.add('sid-warning');
    grid.append(tile);
  }
  mapHost.append(grid,node('div','¹ Three voices per unique mapped block, excluding collisions. Counts are estimates. No simultaneous hardware verification is recorded.'),
    node('div','Extra voices require software that writes to those addresses. Mirroring adds aliases. Player autoconfiguration may select a different layout. Check muted or one-sided buses in Audio Mixer.'));
}

export async function previewSid(dialog, state, draft, active) {
  const data = state.recommendations;
  const root = node('div',null,'sid-preview');
  const options = node('div',null,'sid-plan-options');
  function select(title) {
    const wrapper = node('label',title);
    const field = node('select');
    field.setAttribute('aria-label',title);
    wrapper.append(field);
    options.append(wrapper);
    return field;
  }
  const profile = select('Profile');
  for (const [i,plan] of data.plans.entries()) {
    const option = new Option(plan.title+(plan.title==='Maximum Voices'?' · experimental':'')+(plan.blocked?' · unavailable':''),i);
    option.disabled = Boolean(plan.blocked);
    option.title = plan.blocked;
    profile.add(option);
  }
  const models = banks.map(name=>{
    const field = select(name+' emulation');
    field.add(new Option('Keep custom',''));
    for (const curve of state.fields[name+' Filter Curve']?.values || []) {
      const model = curve.slice(0,4);
      if (state.fields[name+' Combined Waveforms']?.values?.includes(model)) field.add(new Option(curve,curve));
    }
    return field;
  });
  const mode = select('Address map');
  mode.add(new Option('Recommended','plan'));
  mode.add(new Option('Current','current'));
  const explanation = node('div');
  const summary = node('div',null,'sid-plan-summary');
  const body = node('div',null,'sid-plan-body');
  const scroll = node('div',null,'sid-plan-scroll');
  const table = node('table');
  const mapHost = node('div',null,'sid-map-panel');
  scroll.append(table);
  body.append(scroll,mapHost);
  root.append(options,explanation,body,summary);
  let staged, blocked;
  function draw() {
    const plan = data.plans[profile.value] || data.plans[0];
    const reasons = {...plan.reasons};
    staged = {...draft,...plan.values};
    blocked = Boolean(plan.blocked);
    explanation.textContent = plan.blocked || plan.description;
    banks.forEach((bank,i)=>{
      const choice = models[i];
      choice.disabled = plan.factory || staged[bank+' Address']==='Unmapped';
      if (!choice.disabled && choice.value) {
        const curve = bank+' Filter Curve', waves = bank+' Combined Waveforms';
        staged[curve] = choice.value;
        staged[waves] = choice.value.slice(0,4);
        reasons[curve] = 'Selected emulation curve';
        reasons[waves] = 'Match the chosen SID family';
      }
    });
    table.replaceChildren();
    const header = table.createTHead().insertRow();
    for (const title of ['Setting','Current','Recommended','Reason']) header.append(node('th',title));
    let count = 0;
    const tbody = table.createTBody();
    for (const [key,value] of Object.entries(data.current)) {
      const next = staged[key], changed = value!==next;
      const row = tbody.insertRow();
      const field = state.fields[key];
      const invalid = changed && (field?.readOnly || !field?.values?.includes(next));
      blocked ||= invalid;
      const why = invalid ? 'Unsupported setting' : reasons[key] ||
        (key.startsWith('SID Detected') ? 'Read-only detection' : changed ? 'Keep pending edit' :
        /Resonance|Digis/.test(key) ? 'Keep sound preference' : 'Keep current value');
      const category=/Autoconfig/.test(key) ? 'U64 Specific Settings'
        : /Address|Range Split|Paddle Override/.test(key) ? 'SID Addressing'
        : key.startsWith('UltiSID') ? 'UltiSID Configuration' : 'SID Sockets Configuration';
      const title=node('th');
      const help=settingHelpLink(category,key);
      help.textContent=label(key);
      title.append(help);
      row.append(title,node('td',value ?? 'Unavailable'),
        node('td',next ?? 'Unavailable'),node('td',why));
      if (changed) {
        count++;
        row.classList.add('sid-change');
      }
    }
    map(data,mode.value==='current'?data.current:staged,mapHost);
    summary.textContent = count+' changes · Apply fills the form. Save writes and verifies. '+
      (data.plans.at(-1).blocked || 'Factory metadata available.');
    dialog.accept.disabled = blocked || active();
  }
  options.onchange = draw;
  const result = dialog.show({title:'Recommended SID Settings',fields:[root],footerActions:true,
    focusCancel:true,accept:'Apply Recommendations',value:()=>blocked || active() ? null : staged});
  draw();
  return result;
}
