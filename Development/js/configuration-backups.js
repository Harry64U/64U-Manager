// SPDX-License-Identifier: GPL-2.0-or-later
import {formatSettingValue} from './model.js';
import {presentProblem} from './user-messages.js';
const limit = 128 * 1024;
const display = value => value ?? 'Unavailable';
const date = record => new Date(record.created).toLocaleString();
const machine = record => (record.machine?.slice(0,10) || 'unidentified');
const label = record => [date(record),record.kind,display(record.model),machine(record),record.id.slice(0,12)].join(' · ');

export function bindBackups(panel, backend, element, dialog, saveDownload, launchers) {
  const get = name => panel.querySelector('[data-backup="'+name+'"]');
  const source = get('source'), target = get('target'), categories = get('categories');
  const table = panel.querySelector('table'), body = table.tBodies[0];
  let archives = [], plan, busy = false;
  const selection = new Set();
  const selected = () => archives.find(item=>item.id===source.value);
  const eligible = () => plan?.rows.filter(row=>row.eligible && selection.has(row.category)) || [];

  function message(value, error=false) {
    if (error) presentProblem(get('message'), value, 'backup');
    else get('message').textContent = value;
    get('message').classList.toggle('backup-error',error);
  }

  function controls() {
    for (const node of panel.querySelectorAll('button,select,input')) node.disabled = busy;
    for (const key of ['compare','review','export','source','target']) get(key).disabled = busy || !selected();
    for (const box of categories.querySelectorAll('input')) box.disabled = busy || !box.dataset.available;
    get('filter').disabled = get('changes').disabled = busy || !plan;
    get('apply').disabled = busy || !plan?.token || !eligible().length;
    get('count').textContent = plan ? eligible().length+' selected · '+plan.rows.filter(r=>r.eligible).length+' eligible changes' : '';
  }

  function clear() {
    selection.clear();
    plan = null;
    categories.replaceChildren();
    body.replaceChildren();
    table.hidden = true;
    get('intro').hidden = false;
    get('filter').replaceChildren(new Option('All categories',''));
    get('changes').checked = false;
    const item = selected();
    get('identity').textContent = item ?
      'Partial · '+item.count+'/'+item.total+' recorded · '+display(item.product)+' · '+display(item.model)+
      ' · Firmware '+display(item.firmware)+' · API '+display(item.api)+' · Manager '+item.manager+
      ' · Reported SIDs '+item.sids.map(display).join(' / ')+' · Drive types '+item.drives.map(display).join(' / ') :
      'No local backup selected. Create one or import a Manager configuration backup.';
    message('No changes will be made without a fresh comparison and confirmation.');
    controls();
  }

  async function run(note, work) {
    if (busy) return;
    busy = true;
    controls();
    message(note);
    try { await work(); }
    catch (error) {
      clear();
      if (error.recovery) {
        try { await list(); } catch { /* Preserve the recovery message. */ }
      }
      message(error.message,true);
    } finally {
      busy = false;
      controls();
    }
  }

  async function list(preferred) {
    const result = await backend.request('backup-list');
    archives = result.backups;
    source.replaceChildren();
    target.replaceChildren(new Option('Current machine',''));
    for (const item of archives) {
      source.add(new Option(label(item),item.id));
      target.add(new Option(label(item),item.id));
    }
    if (archives.some(r=>r.id===preferred)) source.value = preferred;
    clear();
    if (result.damaged) message(result.damaged+' invalid local backups were skipped. Check the original files.',true);
  }

  function rows() {
    const fragment = document.createDocumentFragment();
    let category;
    for (const row of plan.rows) {
      if (get('filter').value && get('filter').value!==row.category) continue;
      const changed = row.current!==row.proposed;
      if (get('changes').checked && !changed) continue;
      if (category!==row.category) {
        category = row.category;
        const tr = element('tr'), title = element('th',category);
        title.colSpan = 4;
        title.scope = 'rowgroup';
        tr.append(title);
        fragment.append(tr);
      }
      const tr = element('tr');
      if (changed) tr.classList.add('backup-change');
      const status = element('td');
      status.append(element('strong',row.status+(row.eligible?' · eligible':'')),element('div',row.reason));
      const value = v => row.status==='Excluded' ? 'Excluded' : formatSettingValue(row.key,display(v));
      tr.append(element('td',row.key),element('td',value(row.current)),element('td',value(row.proposed)),status);
      fragment.append(tr);
    }
    if (!fragment.childNodes.length) {
      const tr = element('tr'), td = element('td','No differences in recorded values.');
      td.colSpan = 4;
      tr.append(td);
      fragment.append(tr);
    }
    body.replaceChildren(fragment);
    table.parentElement.scrollTop = 0;
  }

  async function compare(review) {
    if (review) target.value = '';
    clear();
    message('Comparing settings…');
    plan = await backend.request('backup-compare',{id:source.value,other:target.value});
    get('current').textContent = target.value ? 'Other backup' : 'Current machine';
    get('identity').textContent += ' · Compared with '+display(plan.current.model)+' ('+machine(plan.current)+')';
    get('changes').checked = review && plan.rows.some(row=>row.current!==row.proposed);
    get('intro').hidden = true;
    table.hidden = false;
    rows();
    categories.append(element('strong','Categories · eligible changes'));
    for (const category of new Set(plan.rows.map(r=>r.category))) {
      get('filter').add(new Option(category,category));
      const count = plan.rows.filter(r=>r.category===category && r.eligible).length;
      const line = element('label'), box = element('input');
      box.type = 'checkbox';
      if (count) box.dataset.available = 'yes';
      box.onchange = () => {
        if (box.checked) selection.add(category);
        else selection.delete(category);
        controls();
      };
      line.append(box,element('span',category),element('span',String(count)));
      categories.append(line);
    }
    message(plan.blocked || (plan.rows.some(row=>row.eligible)
      ? 'Check categories to restore. Only eligible differences will change. No flash save or reboot.'
      : 'No eligible differences. Review the status column for protected or unavailable values.'),Boolean(plan.blocked && !target.value));
  }

  async function apply() {
    const count = eligible().length;
    if (!plan?.token || !count) return;
    const args = {id:source.value,token:plan.token,categories:[...selection],confirmed:true};
    const preview = element('div');
    preview.className='advice-confirm';
    preview.tabIndex=0;
    for (const row of eligible()) {
      preview.append(element('p',row.category+' · '+row.key+' · '+formatSettingValue(row.key,row.current)+' → '+formatSettingValue(row.key,row.proposed)));
    }
    const ok = await dialog.show({title:'Restore selected settings?',fields:[preview],
      note:'Apply '+count+' changes to '+display(plan.current.model)+' ('+machine(plan.current)+') from '+
        date(plan.source)+'? Check for later edits in these categories. A verified partial recovery snapshot will be saved first. Session only. Keep the machine idle until verification finishes.',
      accept:'Restore selected',destructive:true,focusCancel:true});
    if (!ok) { message('Restore cancelled. No settings changed.'); return; }
    message('Saving recovery snapshot, restoring and checking readback…');
    const result = await backend.request('backup-restore',args);
    panel.dispatchEvent(new Event('configuration-restored'));
    clear();
    try { await list(result.snapshot); }
    catch { message('Restore verified. Reopen Backup & Recovery to find snapshot '+result.snapshot.slice(0,12)+'.'); return; }
    message(result.verified+' settings verified. Previous values saved in snapshot '+result.snapshot.slice(0,12)+'. Refresh other panels.');
  }

  function open(snapshot) {
    if (panel.open || busy) return;
    panel.showModal();
    void run('Reading local backups…',async()=>{
      await list(snapshot || source.value);
      if (!snapshot) return;
      if (source.value!==snapshot) {
        source.selectedIndex = -1;
        throw Error('That recovery snapshot is unavailable. Check local files or import a verified copy.');
      }
      await compare(true);
    });
  }
  for (const button of launchers) {
    button.onclick = () => open();
  }
  panel.addEventListener('cancel',event=>{ if (busy) event.preventDefault(); });
  get('close').onclick = () => panel.close();
  source.onchange = target.onchange = clear;
  get('filter').onchange = get('changes').onchange = rows;
  get('compare').onclick = () => run('Comparing…',()=>compare(false));
  get('review').onclick = () => run('Reading machine…',()=>compare(true));
  get('apply').onclick = () => run('Review selected changes.',apply);
  get('create').onclick = () => run('Reading the current configuration…',async()=>{
    const saved = await backend.request('backup-create');
    await list(saved.id);
    message('Partial backup saved on the Manager PC. '+saved.count+' of '+saved.total+' settings recorded.');
  });
  get('import').onclick = () => get('file').click();
  get('file').onchange = () => {
    const file = get('file').files[0];
    get('file').value = '';
    if (file) void run('Validating backup…',async()=>{
      if (file.size>limit) throw Error('Choose a backup up to 128 KiB.');
      const text = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      const saved = await backend.request('backup-import',{text});
      await list(saved.id);
      message('Partial backup imported. Compare before restoring. No machine settings changed.');
    });
  };
  get('export').onclick = () => run('Preparing export…',async()=>{
    const doc = await backend.request('backup-export',{id:source.value});
    saveDownload(new Blob([JSON.stringify(doc,null,2)],{type:'application/json'}),
      '64U-backup-'+machine(selected())+'-'+source.value.slice(0,12)+'.json',panel);
    message('Partial backup download started. Store the file privately.');
  });
  return open;
}
