// SPDX-License-Identifier: GPL-2.0-or-later
import {technicalDetails} from './user-messages.js';

const sections = ['Connection and firmware', 'Storage and volumes', 'Virtual and physical drives',
  'Video and display', 'Audio and SIDs', 'Input devices', 'Memory and expansion',
  'Compatibility and performance', 'Network and remote access', 'System assessment'];
const labels = {ready:'Ready', attention:'Needs attention', problem:'Confirmed problem', unknown:'Unknown or unavailable'};
const order = ['problem','attention','unknown','ready'];

function physicalDrives(assignments, active) {
  const declared = [];
  for (let number = 8; number <= 15; number++) {
    const entry = assignments[number];
    if (entry) declared.push({number, model:entry.model});
  }
  const conflicts = declared.filter(item => active.includes(item.number));
  return {level:conflicts.length ? 'attention' : 'unknown', title:'Physical drives',
    finding:declared.length ? 'Reserved on this PC · '+declared.map(d=>d.model+' #'+d.number).join(', ') :
      'No reservations. A physical drive may still be attached.',
    action:conflicts.length ? 'Check the switches on device '+conflicts.map(d=>d.number).join(', ')+
      '. A physical reservation shares a configured drive number. Review Drives.' : 'Compare the switches with Drives. Labels cannot verify a physical device.'};
}

export function bindGuidedSetup(panel, openers, backend, element, address) {
  const part = key => panel.querySelector('[data-guide="'+key+'"]');
  const nav = panel.querySelector('nav'), heading = panel.querySelector('h3');
  const findings = part('findings'), summary = sections.length;
  const results = new Map(), skipped = new Set();
  let current = 1, target, ticket = 0, queue = Promise.resolve(), pending;
  const buttons = sections.map((name,i) => {
    const button = element('button');
    button.type = 'button';
    button.onclick = () => visit(i+1);
    nav.append(button);
    return button;
  });

  function storageKey() { return '64u.guided.step.'+(target || 'offline'); }
  function remember() {
    try {
      sessionStorage.setItem(storageKey(), JSON.stringify({current,skipped:[...skipped]}));
    } catch { /* Keep in-memory navigation when browser storage is unavailable. */ }
  }
  function resume(host) {
    target = host;
    results.clear();
    skipped.clear();
    current = 1;
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey()));
      if (Number.isInteger(saved?.current) && saved.current >= 1 && saved.current <= summary) current = saved.current;
      for (const step of saved?.skipped || []) if (Number.isInteger(step) && step > 0 && step < summary) skipped.add(step);
    } catch { /* A corrupt navigation record cannot affect assessment results. */ }
  }
  const rows = step => results.get(step)?.rows || [];
  function state(step) {
    const items = rows(step);
    return order.find(key => items.some(r=>r.level===key)) || 'unknown';
  }
  function badge(level, text = labels[level]) {
    const tag = element('span',text,'guided-status');
    tag.dataset.level = level;
    return tag;
  }
  function render() {
    const overall = current === summary;
    const counts = {ready:0, attention:0, problem:0, unknown:0};
    for (let i=1;i<summary;i++) counts[state(i)]++;
    const worst = order.find(key=>counts[key]);
    buttons.forEach((button,i)=>{
      const step = i+1;
      if (step === current) button.setAttribute('aria-current','step');
      else button.removeAttribute('aria-current');
      const level = step===summary ? worst : state(step);
      const label = pending===step ? 'Checking…' : skipped.has(step) ? 'Skipped' :
        step!==summary && !results.has(step) ? 'Not checked' : labels[level];
      button.replaceChildren(element('span',step+' · '+sections[i]),badge(level,label));
    });
    heading.textContent = sections[current-1];
    part('notice').textContent = 'Read-only · '+(target || 'Address unavailable')+
      ' · Ready describes reported settings. Hardware function is unverified.'+
      (!overall && results.has(current) ? ' Checked '+results.get(current).time+'.' : '');
    part('progress').textContent = 'Step '+current+' of '+summary+' · '+results.size+' checked · '+skipped.size+' skipped';
    panel.querySelector('[data-advice=guided]').disabled = Boolean(pending);
    part('back').disabled = current===1;
    part('next').textContent = overall ? 'Finish' : 'Next';
    part('skip').hidden = overall;
    part('refresh').textContent = overall ? 'Refresh included sections' : skipped.has(current) ? 'Include and check' : 'Refresh';
    part('refresh').disabled = Boolean(pending) || (overall && skipped.size===summary-1);
    findings.replaceChildren();
    if (overall) {
      const totals = element('div',undefined,'guided-counts');
      for (const [key,n] of Object.entries(counts)) totals.append(badge(key,n+' '+labels[key]));
      findings.append(totals,element('p','Highest priority finding per section. Skipped and unchecked sections count as unknown. Select a section for advice.'));
      const list = sections.slice(0,-1).map((name,i)=>{
        const step=i+1, level=state(step);
        const first = rows(step).find(row=>row.level===level);
        const detail = first ? first.title+' · '+first.finding :
          skipped.has(step) ? 'Skipped. Open to include.' : 'Not checked. Open or refresh included sections.';
        return {name, level, detail};
      });
      list.sort((a,b)=>order.indexOf(a.level)-order.indexOf(b.level));
      for (const item of list) {
        const line = element('div',undefined,'guided-line');
        line.append(badge(item.level),element('strong',item.name),element('span',item.detail));
        findings.append(line);
      }
    } else if (pending) {
      findings.append(element('p','Checking reported settings… You can skip or exit now.'));
    } else if (skipped.has(current)) {
      findings.append(badge('unknown'),element('p','This section is skipped. Choose Include and check to review it.'));
    } else {
      for (const row of rows(current)) {
        const card = element('article'), title = element('div');
        title.append(element('strong',row.title),badge(row.level));
        card.append(title,element('p',row.finding),element('p',row.action));
        if (row.detail) card.append(technicalDetails(row.detail));
        findings.append(card);
      }
    }
  }

  async function check(step, id) {
    if (ticket !== id || !panel.open) return;
    pending = step;
    render();
    try {
      const result = await backend.request('guided-setup',{step});
      const assignments = step===3 ? await backend.request('physical-drives') : null;
      if (ticket !== id || !panel.open) return;
      if (result.step !== step || !Array.isArray(result.rows) || !result.rows.length) throw Error('No assessment returned.');
      if ((result.host || '') !== target) {
        results.clear();
        skipped.clear();
        target = result.host || '';
        remember();
      }
      if (step===3) result.rows.push(physicalDrives(assignments, [...(result.activeIds || []), ...(result.assignedIds || [])]));
      results.set(step,{...result,time:new Date().toLocaleTimeString()});
    } catch (error) {
      if (ticket !== id || !panel.open) return;
      results.set(step,{time:new Date().toLocaleTimeString(),rows:[{level:'unknown', title:'Read unavailable', finding:'Manager could not read the information needed for this check.', detail:error.message,
        action:'Check the connection or wait for active operations to finish, then refresh.'}]});
    } finally {
      if (ticket === id && panel.open) {
        pending = null;
        render();
      }
    }
  }

  function visit(step, refresh=false) {
    current = step;
    const id = ++ticket;
    pending = null;
    if (refresh) skipped.delete(step);
    remember();
    const checks = step===summary ? (refresh ? sections.slice(0,-1).map((_,i)=>i+1).filter(n=>!skipped.has(n)) : [])
      : skipped.has(step) || (results.has(step) && !refresh) ? [] : [step];
    for (const n of checks) results.delete(n);
    pending = checks[0];
    render();
    panel.querySelector('section').scrollTop = 0;
    heading.focus({preventScroll:true});
    buttons[step-1].scrollIntoView({block:'nearest',inline:'nearest'});
    // One read at a time. A late result cannot repopulate a skipped or closed section.
    for (const n of checks) queue = queue.then(()=>check(n,id));
  }
  panel.querySelector("[data-advice=guided]").addEventListener("advice-applied", () => {
    results.clear();
    if (panel.open) visit(current,!skipped.has(current));
  });
  for (const button of openers) button.onclick = () => {
    if (panel.open) return;
    const host = address() || '';
    if (target !== host) resume(host);
    panel.showModal();
    visit(current, current!==summary && !skipped.has(current));
  };
  part('back').onclick = () => visit(current-1);
  part('skip').onclick = () => {
    skipped.add(current);
    results.delete(current);
    visit(current+1);
  };
  part('next').onclick = () => current===summary ? panel.close() : visit(current+1);
  part('refresh').onclick = () => visit(current,true);
  part('exit').onclick = () => panel.close();
  panel.addEventListener('close',()=>{ ticket++; pending=null; remember(); });
}
