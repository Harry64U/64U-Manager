// SPDX-License-Identifier: GPL-2.0-or-later
import {sidHtml} from './diagnostic-report.js';
const storageKey = '64u-manager.sid-full-report.v1';
const outcomes = ['Pass','Suspect','Fail','Inconclusive'];

function append(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}

function range(values, unit) {
  if (!values.length) return '—';
  const low = Math.min(...values), high = Math.max(...values);
  const format = value => value === -Infinity ? '−∞' : value.toFixed(1);
  return (low === high ? format(low) : format(low)+' to '+format(high))+' '+unit;
}

function listeningChecks(host, data, persist) {
  append(host,'h3','Commodore listening check');
  append(host,'p','586220 equivalent. The 781220 image omits the noise finale. Record what you heard separately from the 64U Manager measurements.');
  const fields = append(host,'div','');
  fields.className = 'sid-listening';
  for (const title of ['Three voices','Three volume levels','Three noise bursts']) {
    const label = append(fields,'label',title+' ');
    const frame = append(label,'span','');
    frame.className = 'ui-select ui-field-group';
    const select = append(frame,'select','');
    for (const text of ['Not confirmed','Heard all three','Something missing','Uncertain']) select.add(new Option(text));
    select.value = data.heard[title] || 'Not confirmed';
    select.onchange = () => {
      data.heard[title] = select.value;
      persist();
    };
  }
}

function render(host, data, persist) {
  host.replaceChildren();
  const {source, started, rows, state, issue, total=35} = data;
  append(host,'h3',[source.name, source.model ? source.model+(source.physical ? '' : ' curve') : 'Model unknown',
    source.address].join(' · '));
  append(host,'p',new Date(started).toLocaleString()+' · '+state+' · '+rows.length+'/'+total+' completed');
  if (source.original) append(host,'p','Original mapping · '+source.original+' · Temporary mapping · '+source.temporary);
  if (source.activeMapping) append(host,'p','Mapping at start · '+source.activeMapping);
  if (source.settings) append(host,'p','Socket settings · '+source.settings);
  const totals = outcomes.map(result => rows.filter(row => row.result === result).length);
  const summary = issue || (rows.length < total ? 'Partial run. Untested items are excluded from totals.'
    : totals[2] ? 'Failed tests recorded. Review the individual measurements and verify by ear.'
    : totals[1] || totals[3] ? 'Review flagged or inconclusive measurements before drawing conclusions.'
    : 'All '+total+' measured responses met the test criteria.');
  append(host,'p',summary);
  const counts = append(host,'p','');
  counts.className = 'sid-totals';
  outcomes.forEach((result,i) => {
    append(counts,'strong',result+' '+totals[i]).dataset.result = result;
  });
  const retries = rows.reduce((n,row) => n+(row.retries?.length || 0),0) + (data.pending?.reasons.length || 0);
  if (retries) append(host,'p',`Automatic retries · ${retries}. Totals count only final results.`);
  if (data.pending) append(host,'p',data.pending.name+' · Retry interrupted. '+data.pending.reasons.join(' '));
  if (data.heard && rows.some(r => r.test?.startsWith('cbm-'))) listeningChecks(host,data,persist);
  append(host,'p','Ranges show median readings across measured stages. A dash means no reliable reading. −∞ indicates digital silence.');
  const table = append(host,'table','');
  const head = table.createTHead().insertRow();
  for (const title of ['#','Test','Result','Frequency','RMS level','Observation']) append(head,'th',title);
  const body = table.createTBody();
  rows.forEach((entry,i) => {
    const row = body.insertRow();
    const {name,result,reason,readings} = entry;
    row.insertCell().textContent = i+1;
    const title = row.insertCell();
    if (!entry.test?.startsWith('cbm-')) append(title,'small','64U Manager');
    append(title,'div',name);
    const cell = row.insertCell();
    cell.textContent = result;
    cell.dataset.result = result;
    row.insertCell().textContent = range(readings.map(r => r.hz).filter(Number.isFinite),'Hz');
    row.insertCell().textContent = range(readings.map(r => r.db ?? -Infinity),'dBFS');
    const observation = row.insertCell();
    const retries = entry.retries || [];
    if (retries.length) {
      append(observation,'strong',`Attempts · ${retries.length+1}`);
      retries.forEach((why,j) => append(observation,'div',`Attempt ${j+1} · Inconclusive · ${why}`));
    }
    append(observation,'div',(retries.length ? 'Final · ' : '')+reason);
  });
}

export function createSidReport(saveDownload) {
  const panel = document.querySelector('#sid-report');
  const host = panel.querySelector('.ui-dialog-panel-scroll');
  let data;
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (saved?.source && Array.isArray(saved.rows)) data = saved;
  } catch { /* Browser storage is optional. */ }

  function persist() {
    try {
      if (data) localStorage.setItem(storageKey, JSON.stringify(data));
      else localStorage.removeItem(storageKey);
    } catch { /* Still available in this tab. */ }
  }

  panel.querySelector('[data-save-report]').onclick = () => {
    const html = sidHtml(data);
    saveDownload(new Blob([html],{type:'text/html;charset=utf-8'}),
      '64U-SID-'+data.started.replace(/[:.]/g,'-')+'.html',panel);
  };

  return {
    get available() { return Boolean(data); },
    clear() { data = null; persist(); },
    begin(source) {
      // A reload before recovery must never look like a completed test.
      data = {source:{...source},started:new Date().toISOString(),state:'Recovery unconfirmed',rows:[],total:45,heard:{}};
      persist();
    },
    recovery(verified) {
      data.restoration=verified;
      persist();
    },
    mapping(text) {
      data.source.activeMapping = text;
      persist();
    },
    retry(name, reason) {
      data.pending ??= {name,reasons:[]};
      data.pending.reasons.push(reason);
      persist();
    },
    add(name, {result,reason,readings=[],retries=[]}, model, test) {
      delete data.pending;
      data.source.model = model;
      data.rows.push({name,result,reason,readings,retries,test});
      persist();
    },
    finish(state,issue) {
      Object.assign(data,{state,issue});
      persist();
    },
    show() {
      if (!data || panel.open) return;
      render(host,data,persist);
      panel.showModal();
      host.scrollTop = 0;
    }
  };
}
