// SPDX-License-Identifier: GPL-2.0-or-later
import {presentProblem, technicalDetails, explainProblem} from './user-messages.js';
import {positionDropdown} from './dialog.js';
import {filterView} from './sid-filter.js';
import {restoreSid, sidSummary} from './configurations.js';
import {createSidReport} from './sid-report.js';

// Browser inactivity limits cover bounded REST reads, capture and recovery.
// The machine and server independently enforce sampler and transport health.
export function sidDeadline(phase, filter) {
  const seconds = {boot: 30, ready: 20, routing: 45, batch: 40, review: 45, recovery: 45};
  return 1000 * (seconds[phase] ?? (filter ? 40 : 20));
}

const voices = {triangle:'Triangle', sawtooth:'Sawtooth', pulse:'Pulse', noise:'Noise',
  sweep:'Frequency Sweep', pwm:'Pulse Width Modulation', attack:'Attack', decay:'Decay',
  sustain:'Sustain', release:'Release', octaves:'Octave Sweep', volume:'Volume Progression'};
const listening = {'cbm-saw':'Sawtooth', 'cbm-triangle':'Triangle', 'cbm-pulse':'Pulse', 'cbm-noise':'Noise bursts'};
const filters = {low:'Low-pass', band:'Band-pass', high:'High-pass', resonance:'Resonance', 'filter-sweep':'Filter Sweep'};

// Use one whole device-pixel pitch across all three screens, including at zoom.
function fitGraticules(host) {
  const screens = [...host.querySelectorAll('.sid-glass')];
  function fit() {
    const scale = window.devicePixelRatio || 1;
    const pitch = Math.floor(Math.min(...screens.map(screen =>
      Math.min((screen.clientWidth-4)/10, (screen.clientHeight-4)/8))) * scale);
    if (pitch>0) host.style.setProperty('--sid-division', (pitch/scale)+'px');
  }
  const observer = new ResizeObserver(fit);
  screens.forEach(screen => observer.observe(screen));
  window.addEventListener('resize',fit);
}

function scope(host, number, play) {
  const box = document.createElement('section');
  box.className = 'sid-instrument ui-button-group';
  box.innerHTML = `<h2>Voice ${number}</h2>
    <div class="sid-glass"><div class="sid-graticule">
      <svg viewBox="0 0 10 8" aria-hidden="true" shape-rendering="crispEdges">
        <path d="M0 0V8 M1 0V8 M2 0V8 M3 0V8 M4 0V8 M6 0V8 M7 0V8 M8 0V8 M9 0V8 M10 0V8
                 M0 0H10 M0 1H10 M0 2H10 M0 3H10 M0 5H10 M0 6H10 M0 7H10 M0 8H10"
              stroke="#31566D" vector-effect="non-scaling-stroke"/>
        <path d="M0 4H10 M5 0V8" stroke="#527C94" vector-effect="non-scaling-stroke"/>
      </svg>
      <svg viewBox="0 0 300 150" preserveAspectRatio="none" aria-label="Captured mixer audio">
        <polyline fill="none" stroke="#8dffab" stroke-width="2" vector-effect="non-scaling-stroke"/>
      </svg>
    </div></div>
    <div class="sid-values"><span><span>—</span> Hz</span><span><span>—</span> dBFS</span></div>
    <div class="sid-verdict">Not Tested</div>
    <button disabled>Test Voice</button>
    <span class="ui-select ui-field-group"><select aria-label="Listening check voice ${number}" disabled><option>Listening check</option><option>Sounds normal</option><option>Weak</option><option>Distorted</option><option>Wrong pitch</option><option>Stuck note</option><option>No sound</option></select></span>`;
  host.append(box);
  const [hz,db] = box.querySelectorAll('.sid-values span > span');
  const trace = box.querySelector('polyline');
  const result = box.querySelector('.sid-verdict');
  const button = box.querySelector('button');
  const heard = box.querySelector('select');
  button.onclick = () => play(number);
  function show(text, title='') {
    result.textContent = text.replace(/(Pass|Fail|Suspect)$/, value =>
      ({Pass:'Normal', Fail:'Abnormal', Suspect:'Inconclusive'})[value]);
    result.dataset.result = text.replace('Group · ','');
    result.title = title;
  }
  function draw(sample) {
    if (!sample) return;
    hz.textContent = sample.hz?.toFixed(1) ?? '—';
    db.textContent = sample.db?.toFixed(1) ?? '−∞';
    const scale = 62/Math.max(.0005,sample.peak);
    trace.setAttribute('points', sample.trace.map((v,i) => `${300*i/(sample.trace.length-1)},${75-v*scale}`).join(' '));
  }
  function reset() {
    trace.removeAttribute('points');
    hz.textContent = db.textContent = '—';
    show('Not Tested');
    heard.selectedIndex = 0;
    heard.disabled = true;
    heard.onchange = null;
  }
  return {button, heard, show, draw, reset};
}

function duration(seconds) {
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,Math.floor(seconds)%60]
    .map(n=>String(n).padStart(2,'0')).join(':');
}

function sessionMeter(panel) {
  const box = panel.querySelector('.sid-progress');
  const line = (name,value) => { box.querySelector('[data-meter="'+name+'"]').textContent = value; };
  const bars = [...box.querySelectorAll('label')];
  function bar(index,label,value) {
    const fraction = Math.min(1, Math.max(0,value));
    bars[index].querySelector('span').textContent = label;
    bars[index].querySelector('progress').value = fraction;
    bars[index].querySelector('output').textContent = Math.floor(fraction*100)+'%';
  }
  let plan, totals, start, eta, timer, lastMeasurement;
  function clock() {
    const now = (performance.now()-start)/1000;
    const estimate = eta == null ? 'measuring' : duration(eta)+' · finish ≈ '+
      new Date(lastMeasurement+eta*1000).toLocaleTimeString();
    line('clock','Elapsed '+duration(now)+' · Remaining ≈ '+estimate);
  }
  function summary() {
    line('totals',totals.done+' measurements · '+
      totals.resolved+' resolved · '+(totals.done-totals.resolved)+' other');
  }
  function progress(verified=false) {
    const position = plan.preceding+plan.previous+totals.count;
    const total = plan.cyclePoints, done = position;
    const end = verified && plan.index+1===plan.methods;
    bar(0,'Overall',end ? 1 : Math.min(.999,done/total));
    bar(1,'Current test',verified?1:Math.min(.999,(totals.count+plan.previous)/plan.points));
    if (totals.done && totals.elapsed) {
      eta =
        Math.max(0,total-done)*totals.elapsed/totals.done;
      if (totals.count || !lastMeasurement) lastMeasurement=Date.now();
    }
    summary();
    clock();
  }
  return {
    sync(elapsed) {
      start=performance.now()-elapsed*1000;
      clock();
    },
    clear() {
      clearInterval(timer);
      box.hidden = true;
      bar(0,'Overall',0);
      bar(1,'Current test',0);
      for (const name of ['current','totals','clock','watch']) line(name,'');
    },
    begin() {
      box.hidden=false;
      plan=null; eta=null; lastMeasurement=null; start=performance.now();
      totals={count:0,done:0,resolved:0,elapsed:0};
      bar(0,'Overall',0); bar(1,'Current test',0);
      line('current','Preparing diagnostics'); summary(); clock();
      line('watch','Watchdog · Waiting for BASIC');
      timer=setInterval(clock,1000);
    },
    update(event) {
      if (event.filterPlan) {
        plan=event.filterPlan;
        if (plan.savedTotals) {
          totals=plan.savedTotals;
          start=performance.now()-plan.restored*1000;
          summary();
          clock();
        } else totals.count=0;
        line('current',plan.method+' · '+(plan.index+1)+' of '+plan.methods);
        progress();
      }
      if (!plan) return;
      const point=event.filterRows?.at(-1) || event.filterBatch;
      if (point) {
        const hz=point.stimulus ?? point.hz;
        line('current',plan.method+' ('+(plan.index+1)+'/'+plan.methods+') · '+point.mode+
          ' · '+(typeof hz==='number' && hz ? hz+' Hz':'Noise')+' · FC '+point.cutoff);
      }
      if (event.filterTotals) { totals=event.filterTotals; progress(); }
      if (event.filterVerified) progress(true);
      line('watch','Watchdog · '+(event.filterVerified?'Recovery verified':event.filterRows?'Batch received':
        event.filterBatch?'Measuring':event.phase || 'Monitoring'));
    },
    finish(state) {
      clearInterval(timer);
      line('clock','Elapsed '+duration((performance.now()-start)/1000));
      line('watch','Watchdog · '+state);
    }
  };
}

export function bindSidTest(page, backend, dialog, saveDownload) {
  const fullReport = createSidReport(saveDownload);
  const panel = page.querySelector('#test-sid-diagnostics');
  const find = s => panel.querySelector(s);
  const button = key => find(`[data-sid="${key}"]`);
  const select = find('[name=sid]'), voice = find('[name=voice]'), filter = find('[name=filter]');
  const reboot = find('[name=sid-reboot]');
  const curve = filterView(panel,dialog);
  const meter = sessionMeter(panel);
  const session = key => find('[data-session="'+key+'"]');
  session('full').onclick = () => run(1,false,false,true,false,'full');
  let checkpoint, checkVersion=0;
  async function checkSavedTest() {
    const version=++checkVersion;
    checkpoint=null;
    controls();
    try {
      const saved=await backend.request('sid-checkpoint',{},undefined,AbortSignal.timeout(5000));
      if (version!==checkVersion || token || !saved) return;
      if (saved.active) {
        setTimeout(()=>{ if (version===checkVersion && !token && !panel.hidden) void checkSavedTest(); },1500);
        return;
      }
      // Old multi-pass logs remain available, but only recovery may use their state.
      if (!saved.blocked && (saved.config?.dense || saved.config?.hz===0 || (saved.config?.options?.mode ?? 'once') !== 'once')) {
        button('recover').hidden=true;
        return;
      }
      checkpoint=saved;
      button('recover').hidden=!saved.blocked;
      if (saved.blocked || saved.id) {
        if (saved.blocked) report('Recovery not confirmed · Continue Test unavailable','error');
        else if (!find('.sid-curve').hidden && !curve.count())
          report('Interrupted test saved · '+saved.done+' measurements · Select the original SID to continue');
        if (saved.blocked && saved.reason && !note.querySelector('details'))
          note.append(technicalDetails(saved.reason));
      }
    } catch (error) {
      if (version===checkVersion) {
        console.warn('SID checkpoint unavailable',error.message);
        if (!find('.sid-curve').hidden && !token)
          report('Could not check for a saved test. Reopen Filter Characterization when connected.','error');
      }
    } finally { controls(); }
  }
  session('continue').onclick=()=>{
    if (!checkpoint?.id || token || busy) return;
    const c=checkpoint.config;
    method.value=c.method;
    fixed.value=c.fixed;
    find('[data-curve=hz]').value=String(c.hz);
    void run(1,false,false,true,false,c.options.full?'full':'selected',checkpoint);
  };
  const method = find('[data-curve=method]'), fixed=find('[data-curve=fixed]');
  const descriptions = {
    standard:'Cutoff sweep · one tone, followed by resonance and filtered noise.',
    adaptive:'Physical SID · uses this chip’s own triangle response to select codes for frequency and resonance checks.',
    frequency:'Hold cutoff fixed and compare 55–3520 Hz in both directions.',
    'loading-focus':'Voice 1 triangle · LP at all nine level pairs and every output at sustain 15, volume 8. Confirm the same stimulus, cutoff, mixer and socket settings before comparing.',
    loading:'Voice 1 triangle · sustain and output volume 4, 8, 15 · seven selections per pair. Each has matched bypass and a no-output control. Allow about 10 minutes.',
    switching:'Compare HP, LP+HP, BP, bypass and a long LP hold. Includes reversed register order and unfiltered controls.',
    combined:'Compare routed silence, LP, BP, HP, notch and summed modes at the same cutoff.',
    spectrum:'Compare two broadband noise spectra against the same input in bypass.',
    waveforms:'Compare triangle, sawtooth and 50% pulse through the same filter.',
    voices:'Route each voice separately through the shared filter. No voice diagnostics.',
    levels:'Compare sustain 4, 8 and 15 with matched bypass. Output volume stays fixed.',
    repeat:'Repeat the selected filter comparison three times to measure stability.',
    control:'Mapped virtual SID only. Independent measurement control. Never used to grade physical chips.'
  };
  function methodDescription() {
    const experimental = method.selectedOptions[0]?.parentElement.label === 'Experimental engineering';
    return (experimental ? 'Experimental · ' : '') + descriptions[method.value];
  }
  const fileMenu = find('#sid-file-menu'), fileButton = find('#sid-file-actions');
  const log = find('#sid-log'), location = find('#sid-log-location');
  const logButton = document.createElement('button');
  logButton.popoverTargetElement = location;
  logButton.title = 'Show log location';
  function showLog(path,prefix) {
    location.querySelector('p').textContent = path;
    logButton.textContent = path.split(/[\\/]/).pop();
    log.replaceChildren(prefix,logButton);
    log.hidden = false;
  }
  for (const [popup,trigger] of [[fileMenu,fileButton],[location,logButton]]) {
    popup.addEventListener('toggle', () => {
      if (popup.matches(':popover-open')) positionDropdown(popup,trigger);
    });
  }
  fileMenu.addEventListener('click',e=>{
    if (e.target.closest('button')) fileMenu.hidePopover();
  },true);
  method.onchange=()=>{ controls(); report(''); };
  button('curve').onclick = () => {
    const show = find('.sid-curve').hidden;
    const mainActions = find('.sid-main-actions'), filterActions = find('.filter-session');
    if (show) {
      session('continue').before(button('stop'));
      filterActions.append(button('curve'));
    } else {
      mainActions.prepend(button('curve'));
      button('reset').before(button('stop'));
      fileMenu.hidePopover();
      location.hidePopover();
    }
    mainActions.hidden = show;
    find('.sid-curve').hidden = find('.sid-curve-actions').hidden = filterActions.hidden = !show;
    find('.sid-progress').hidden = log.hidden = true;
    find('.sid-scopes').hidden = find('.sid-standard').hidden = show;
    button('curve').textContent = show ? 'Back to Diagnostics' : 'Filter Characterization';
    controls();
    report(show ? '' : 'SID Diagnostics');
    if (show) void checkSavedTest();
  };
  function clearProgress() {
    meter.clear();
    location.hidePopover();
    log.hidden = true;
    log.replaceChildren();
    location.querySelector('p').textContent = '';
  }
  find('[data-curve=clear]').onclick = () => {
    if (token || busy || dialog.active) return;
    curve.clear();
    clearProgress();
    report('');
    controls();
  };
  find('[data-curve=start]').onclick = () => run(1,false,false,true);
  const file=find('[data-curve=file]');
  find('[data-curve=load]').onclick=()=>file.click();
  file.onchange=async()=>{
    const input=file.files[0];
    file.value='';
    if (!input || token || busy || dialog.active) return;
    busy=true;
    controls();
    try {
      if (input.size>48*1024*1024) throw Error('Select a Manager measurement CSV up to 48 MiB.');
      if (curve.count() && !await dialog.show({title:'Replace displayed sweep?',
        note:'Export the current results first if needed. Loading a CSV does not run a test.',
        accept:'Load CSV',focusCancel:true})) return;
      const count=curve.load(await input.text());
      clearProgress();
      report(count+' saved points loaded. '+(curve.canResume() ? 'Review the source before resuming.' : 'Review or export the results.'));
    } catch(error) { report('Unable to finish this check','error'); presentProblem(note, error.message, 'audio'); }
    finally { busy=false; controls(); }
  };
  find('[data-curve=resume]').onclick=()=>run(1,false,false,true,true);
  let rebooted = false;
  const note = find('.sid-info'), status = find('[role=status]');
  const scopes = [1,2,3].map(i => scope(find('.sid-scopes'), i, n => run(n,false)));
  fitGraticules(find('.sid-scopes'));
  for (const [field,labels] of [[voice,voices],[filter,filters]]) {
    for (const [value,label] of Object.entries(labels)) field.add(new Option(field===filter ? label.replace('-pass','-Pass') : label,value));
  }
  let found = [], token, pulse, controller, abortTimer, stopping, busy = false;
  const history = new Map();
  const selected = () => found[select.selectedIndex];
  function controls() {
    const active = busy || Boolean(token);
    const blocked = active || Boolean(checkpoint?.blocked) || selected()?.status !== 'Ready';
    button('curve').disabled = active;
    const control=method.value==='control';
    const standard=method.value==='standard';
    const stimulus=find('[data-curve=hz]');
    stimulus.closest('label').hidden=['frequency','spectrum'].includes(method.value);
    fixed.closest('label').hidden=standard || ['adaptive','control'].includes(method.value);
    fixed.disabled=method.disabled=active;
    const incompatible = control && selected()?.physical;
    fileButton.disabled = active;
    session('full').disabled = blocked || incompatible;
    curve.controls(active,blocked || incompatible || !!checkpoint?.blocked);
    session('continue').disabled = blocked || !checkpoint?.id || checkpoint.config.source!==selected()?.id ||
      checkpoint.config.address!==selected()?.address || checkpoint.config.model!==selected()?.model;
    if (checkpoint?.blocked) session('full').disabled=true;
    reboot.closest('label').hidden = !standard && !find('.sid-curve').hidden;
    reboot.disabled = active || reboot.closest('label').hidden;
    find('[data-curve=start]').title = incompatible ? 'Choose a separately mapped virtual SID' : '';
    select.disabled = active || !found.length;
    button('detect').disabled = voice.disabled = filter.disabled = button('reset').disabled = active;
    for (const s of scopes) s.button.disabled = blocked;
    button('full').disabled = button('all').disabled = button('filter').disabled = blocked;
    button('report').disabled = active || !fullReport.available;
    button('stop').disabled = !token || stopping;
    button('details').disabled = active || !history.size;
  }
  function report(text, state='') {
    status.textContent = text;
    status.dataset.state = state;
  }
  function details() {
    const lines = [...history.values()].map(item => `${item.name} · ${item.result} · ${item.reason}${item.heard ? ' · '+item.heard : ''}`);
    return dialog.show({actionsClass:'ui-button-group',title:'SID Results',note:lines.join('\n'),fields:history.get('error')?.diagnostic ? [technicalDetails(history.get('error').diagnostic)] : [],accept:'Close',dismissOnly:true,panelChrome:true});
  }
  function reset() {
    panel.observation=null;
    history.clear();
    scopes.forEach(s => s.reset());
    report('Not Tested');
    controls();
  }
  function choose() {
    scopes.forEach(s => s.reset());
    controls();
    const src = selected();
    if (!src) return;
    note.textContent = [src.address, src.physical ? src.model : src.model && src.model+' curve',
      src.volume, src.pan, src.shared && 'Shared bus'].filter(Boolean).join(' · ');
    report(src.status === 'Ready' ? 'Not Tested' : src.status);
  }
  select.onchange = choose;
  button('recover').onclick = async () => {
    if (busy || token || !checkpoint?.blocked) return;
    const reset=!checkpoint.exactAvailable;
    if (!await dialog.show({title:'Recover SID Diagnostics',focusCancel:true,destructive:reset,
        accept:reset?'Reset C64 and Verify':'Restore and Verify',
        note:reset?'The earlier test did not save a complete memory snapshot. Save your work first. This resets the C64 and discards unsaved work. Manager will check for a fresh BASIC screen and verify audio settings.':
        'Leave the C64 at READY. Manager will check that the sampler stopped, restore only verified test changes and check the saved memory and audio settings.'})) return;
    busy=true;
    button('recover').disabled=true;
    controls();
    try {
      const result=await backend.request('sid-recover',{confirmed:true,reset},undefined,AbortSignal.timeout(60000));
      await checkSavedTest();
      report(result+' · Detect SIDs again');
    } catch(error) {
      presentProblem(note,error.message,'audio');
    } finally {
      busy=false;
      button('recover').disabled=false;
      controls();
    }
  };
  button('detect').onclick = async () => {
    if (busy || token) return;
    busy = true;
    found = [];
    reset();
    report('Reading SID settings…');
    try {
      found = await backend.request('sid-sources',{},undefined,AbortSignal.timeout(sidDeadline('routing',true)));
      select.replaceChildren(...found.map(s => new Option(s.name+(s.status==='Ready'?'':' · '+s.status),s.id)));
      select.selectedIndex = Math.max(0,found.findIndex(s => s.status === 'Ready'));
      choose();
    } catch (error) {
      note.textContent = 'Detection unavailable';
      report('Unable to finish this check','error'); presentProblem(note, error.message, 'audio');
    } finally {
      busy = false;
      controls();
    }
  };
  const nav=document.querySelector('[data-page="hardware-tests"]');
  const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  let managed=false;
  function indicate(active) {
    nav.classList.toggle('sid-running',active);
    const connection=document.getElementById('connection');
    if (connection && connection.dataset.state!=='offline') {
      const title=document.getElementById('connection-title');
      if (active) title.textContent='SID test running';
      else if (title.textContent==='SID test running') {
        title.textContent='Check Connection';
        connection.dataset.state='waiting';
      }
    }
    if (active) nav.setAttribute('aria-label','Hardware Tests · SID diagnostics running');
    else nav.removeAttribute('aria-label');
  }
  function remember(id) {
    try {
      if (id) localStorage.setItem('64u.sid.job',id);
      else localStorage.removeItem('64u.sid.job');
    } catch { /* Active jobs can also be discovered without browser storage. */ }
  }
  async function discover() {
    if (token || busy || dialog.active || document.hidden) return;
    try {
      const info=await backend.request('sid-job',{summary:true},undefined,AbortSignal.timeout(4000));
      if (token || busy || dialog.active) return;
      indicate(!!info.active);
      if (!info.token) return;
      if (!info.active) {
        try { if (localStorage.getItem('64u.sid.job')!==info.token) return; }
        catch { return; }
      }
      const job=await backend.request('sid-job',{token:info.token,after:info.cursor},undefined,AbortSignal.timeout(6000));
      if (token || busy || dialog.active || job.token!==info.token || !job.source?.id) return;
      found=[job.source];
      select.replaceChildren(new Option(job.source.name,job.source.id));
      choose();
      if (job.filter===find('.sid-curve').hidden) button('curve').click();
      void run(1,false,false,true,false,
        job.options?.full?'full':'selected',null,job);
    } catch { /* A missing viewer connection cannot stop or restart a job. */ }
  }

  async function observe(args, update, attached) {
    let cursor=0, lost=false;
    if (!attached) {
      try {
        await backend.request('sid-job-start',args,undefined,AbortSignal.timeout(10000));
      } catch (error) {
        // A missing HTTP response may follow a successful start. Never replay it.
        const check=await backend.request('sid-job',{summary:true},undefined,AbortSignal.timeout(4000));
        if (check.token!==token) throw error;
      }
    }
    remember(token);
    indicate(true);
    for (;;) {
      let state;
      try {
        state=await backend.request('sid-job',{token,after:cursor},undefined,AbortSignal.timeout(15000));
      } catch {
        lost=true;
        report('Viewer disconnected · Checking the background test…');
        find('[data-meter=watch]').textContent='Waiting for Manager';
        await delay(1500);
        continue;
      }
      if (state.communicationLost && state.active)
        document.getElementById('connection-title').textContent='Checking SID connection';
      else if (state.active) indicate(true);
      if (state.token!==token) throw Error('Manager no longer has this test. Check recovery before continuing.');
      if (lost) {
        report('Reconnected to the background test');
        find('[data-meter=watch]').textContent='Monitoring';
        lost=false;
      }
      // Rebuild a large sweep in one graph redraw, not one per saved batch.
      const rows=[];
      for (const event of state.events) {
        if (event.filterRows) rows.push(...event.filterRows);
      }
      const lastRows=state.events.findLast(e=>e.filterRows);
      for (const event of state.events) {
        if (event.filterRows && event!==lastRows) continue;
        update(event===lastRows?{...event,filterRows:rows}:event);
      }
      cursor=state.cursor;
      meter.sync(state.elapsed);
      if (state.stopping && !stopping) { stopping=true; controls(); }
      if (!state.active) {
        remember(null);
        if (state.error) throw Error(state.error);
        return;
      }
      await delay(document.hidden?2000:450);
    }
  }
  function stop(reason='Stop Test') {
    if (!token || stopping) return;
    stopping = true;
    clearInterval(pulse);
    if (managed) {
      controls();
      report('Stopping · Checking recovery…');
      const id=token;
      void backend.request('sid-job-stop',{token:id},undefined,AbortSignal.timeout(5000))
        .then(ok=>{if (!ok) throw Error();})
        .catch(()=>{
          if (token!==id) return;
          stopping=false;
          controls();
          report('Stop could not be confirmed. Check the test and use Stop Test again.','error');
        });
      return;
    }
    controls();
    report('Stopping · Checking recovery…');
    if (!find('.sid-progress').hidden) find('[data-meter=watch]').textContent='Watchdog · Checking recovery';
    abortTimer = setTimeout(() => controller.abort(),sidDeadline('recovery'));
    void backend.request('sid-control',{token,stop:true,reason:typeof reason==='string'?reason:'Stop Test'},undefined,AbortSignal.timeout(4000)).catch(() => {});
  }
  async function preflight(src,resuming) {
    const slot = Number(src.id.split('-')[1]);
    const config = await backend.request('configurations-read',{group:'sid'},undefined,AbortSignal.timeout(sidDeadline('routing',true)));
    const snapshot = Object.entries(config.fields).filter(([key]) =>
      / Address$|Range Split|Mirroring|Autoconfig|^SID Socket [12]$/.test(key))
      .map(([key,field])=>key+'='+field.current).join(', ');
    src.original = snapshot;
    src.temporary = 'None · Mixer isolation only';
    if (!src.physical) {
      src.settings=JSON.stringify(src.deviceSettings || {});
      return true;
    }
    const model = config.fields['SID Detected Socket '+slot]?.current;
    if (model !== src.model) throw Error('Detected SID changed. Detect SIDs again.');
    let info = config.sidDefaults?.[slot];
    if (info?.different || !info) {
      const restore = document.createElement('button');
      restore.type = 'submit';
      restore.value = 'restore';
      restore.textContent = 'Restore SID Defaults';
      restore.className = 'ui-action-button';
      const choice = await dialog.show({title:'Physical SID settings',focusCancel:true,
        note:info ? sidSummary(info)+'\nRestore applies only these two settings for this session.' :
          'No verified defaults for '+model+'. The current configuration will be retained.',
        choices:info?.writable && !resuming ? [restore] : [], accept:'Continue as configured',value:key=>key});
      if (!choice) return false;
      if (choice==='restore') info = (await restoreSid(backend,info)).sidDefaults[slot];
    }
    src.settings = info ? Object.values(info.current).join(' · 1K resistor ') : 'Unknown';
    src.pair = info ? Object.values(info.current) : undefined;
    return true;
  }
  async function run(number, shared, full = false, characterize = false, resuming = false, scope = 'selected', continuation = null, attached = null) {
    if (token || busy || dialog.active || selected()?.status !== 'Ready') return;
    if (!attached && characterize && checkpoint?.blocked) return;
    const src = selected();
    const fullCycle = characterize && scope==='full';
    const filterRun = characterize ? {mode:'once',full:fullCycle,limit:1} : undefined;
    let resume;
    const advanced=characterize && method.value!=='standard';
    const code=fixed.closest('label').hidden?2047:fixed.valueAsNumber;
    if (advanced && (!Number.isInteger(code) || code<0 || code>2047)) return report('Use a cutoff code from 0 to 2047.','error');
    const dense = false;
    const hz = Number(find('[data-curve=hz]').value);
    if (!attached) {
      busy = true;
      controls();
      try {
        if (!await preflight(src,resuming || continuation) || document.hidden || page.hidden || panel.hidden) return;
        if (resuming) resume=curve.checkpoint(src,hz,dense);
      } catch (error) {
        report('Unable to finish this check','error'); presentProblem(note, error.message, 'audio');
        return;
      } finally {
        busy = false;
        controls();
      }
    }
    const requestTest = resuming ? 'characterize-resume' : advanced ? 'characterize-probe' : characterize ? 'characterize' : full ? 'full' : shared ? filter.value : voice.value;
    let currentTest = requestTest, progress = '', retry = '', currentModel = src.model;
    const name = n => listening[currentTest] ? 'Commodore · '+listening[currentTest] : filters[currentTest] ? 'Shared filter · '+filters[currentTest]
      : 'Voice '+n+' · '+voices[currentTest];
    const key = n => src.name+' '+src.address+' · '+name(n);
    const rebootConfirmed = !continuation && !fullCycle && !advanced && !resuming && reboot.checked && !rebooted;
    const ok = attached || await dialog.show({actionsClass:'ui-button-group',title:src.name+' · '+src.address,
      accept:continuation ? 'Continue Test' : resuming ? 'Resume sweep' : rebootConfirmed ? 'Reboot & Start Test' : full ? 'Run Full Diagnostics' : 'Start Test',
      destructive:rebootConfirmed,focusCancel:true,
      note:(characterize ? (scope==='full' ? (src.physical ?
        'Run all physical methods including experimental probes. Probes use one tone (440 Hz by default). ' :
        'Run the filter methods on the selected virtual SID. Socket electronics and chip detection are physical checks only. ') : '')+
        'Single pass'+
        '. Measurements will be saved to CSV on the Manager computer. '+(fullCycle?'No reboot. ':'') : '')+(rebootConfirmed ? 'Reboot C64 using Reboot Only? Unsaved C64 work will be lost and any active cartridge removed. Virtual floppy disks will stay mounted. Testing starts automatically after BASIC is ready. ' : '')+
        (continuation ? 'Keep '+continuation.done+' measurements and continue in '+continuation.file+'. No reboot. ' : resuming ? 'Keep '+resume.points.length+' points and start at the first unfinished batch. No reboot. '+
          (resume.legacyConfirmed?'This export has no machine identifier. Confirm the same machine, mixer and socket. ':'') :
          advanced ? methodDescription()+' No reboot. This replaces the previous view. Export it first. ' :
          characterize ? 'Record unscored filter curves and noise. Allow a few minutes for a sampled sweep. This replaces the last sweep. Keep the Manager computer awake. ' : '')+
        (src.physical ? 'Other sound chips may also be affected. ' : '')+
        (full ? 'Run 45 checks. Listen first for three voices at increasing levels in each waveform pass, then three noise bursts. Record your observations in Full Report. Allow several minutes. Keep this tab visible. This replaces the previous full report. ' : '')+
        'Save your work and lower the volume. Leave BASIC at READY with no conflicting cartridge or remote input. Previous sound settings cannot all be restored. Check the free memory requirements in Technical Details. Avoid reset and RESTORE. If disconnected, check the mixer and C64 before continuing.',
      fields:[technicalDetails((continuation?.reason ? 'Previous interruption · '+continuation.reason+'\n' : '')+(src.physical ? src.settings+' · ' : '')+'Save work and lower speaker volume. Use idle standard BASIC at READY with no conflicting cartridge or remote input. This test uses $9000–$90FF, silences SID registers at the selected address including mirrors, and temporarily isolates one mixer input. Previous voice settings cannot be read back. Avoid RESTORE and reset. A disconnect may leave mixer changes or scratch bytes.')]});
    if (!ok || (!attached && (document.hidden || page.hidden || panel.hidden)) || token) return;
    if (characterize) {
      find('#sid-log').hidden=true;
      meter.begin();
    }
    else find('.sid-progress').hidden = find('#sid-log').hidden = true;
    panel.observation=characterize || full ? null : {started:new Date().toISOString(),source:{...src},
      configuration:(shared ? filters : voices)[requestTest],rows:[],total:number?1:3,heard:{}};
    if (characterize && !continuation) curve.begin(src,hz,dense,resuming);
    if (characterize) ++checkVersion;
    if (full) {
      fullReport.begin(src);
      scopes.forEach(s => s.reset());
    }
    stopping = false;
    managed=characterize;
    token = attached?.token || crypto.randomUUID();
    controller = new AbortController();
    const pending = new Set(full || characterize ? [] : number ? [number] : [1,2,3]);
    for (const n of pending) {
      scopes[n-1].reset();
      scopes[n-1].show('Waiting');
      history.delete(key(n));
    }
    controls();
    report('Checking BASIC readiness…');
    let phase = rebootConfirmed ? 'boot' : 'ready';
    let deadline = performance.now() + sidDeadline(phase, characterize);
    let timedOut = false, planKey;
    let lastContact=performance.now(), timeoutReason='';
    if (!managed) pulse = setInterval(() => {
      const now=performance.now();
      if (now-lastContact>=8000 || now>=deadline) {
        timedOut=true;
        timeoutReason=now-lastContact>=8000?'Communication lost · no renewal response for 8 seconds':
          'Measurement stalled during '+phase;
        return stop(timeoutReason);
      }
      const current=token;
      void backend.request('sid-control',{token},undefined,AbortSignal.timeout(3000))
        .then(ok=>{ if (ok && token===current) lastContact=performance.now(); })
        .catch(error=>console.warn('[sid] renewal failed:',error.message));
    },1000);
    function update(event) {
      if (typeof event.recoveryVerified==='boolean') {
        if (characterize) curve.recovery(event.recoveryVerified);
        else if (full) fullReport.recovery(event.recoveryVerified);
        else if (panel.observation) panel.observation.restoration=event.recoveryVerified;
        return;
      }
      if (event.filterPlan) {
        const plan=event.filterPlan;
        const key=plan.completed+':'+plan.index;
        if (key===planKey) return;
        planKey=key;
        showLog(plan.log,'CSV · ');
        if (!resuming) {
          method.value=plan.method;
          find('[data-curve=hz]').value=String(plan.frequency);
          fixed.value=plan.fixed;
          controls();
          curve.begin(src,plan.frequency,plan.dense,false);
          if (plan.savedRows?.length) {
            curve.mapping(Object.entries(plan.savedMapping).map(([k,v])=>k+'='+v).join(', '));
            curve.append(plan.savedRows);
          }
        }
      }
      if (event.filterVerified) curve.finish('Characterization complete · Mixer restored');
      if (characterize) { curve.record(event); meter.update(event); }
      if (stopping && !managed && !event.filterRows) return;
      phase = event.phase || (event.activeMapping ? 'routing' : 'sample');
      if (!managed) deadline=performance.now()+sidDeadline(phase,false);
      if (event.rebooted) rebooted = true;
      if (event.status) return report(event.status);
      if (event.activeMapping) {
        const mapping = Object.entries(event.activeMapping).map(([k,v])=>k+'='+v).join(', ');
        if (characterize) curve.mapping(mapping);
        if (full) fullReport.mapping(mapping);
        return;
      }
      if (characterize) {
        if (event.filterRows) curve.append(event.filterRows);
        if (event.filterAssessment) curve.assess(event.filterAssessment);
        return;
      }
      const {voice:n,stage,sample,result,reason} = event;
      const s = scopes[n-1];
      if (full && event.begin) {
        currentTest = event.test;
        currentModel = event.model;
        progress = event.index+'/'+event.total+' · '+name(n);
        for (const i of listening[currentTest] ? [1,2,3] : [n]) {
          pending.add(i);
          scopes[i-1].reset();
          scopes[i-1].show('Waiting');
        }
        report(progress,'live');
        return;
      }
      if (event.retry) {
        retry = ' · Retry '+event.retry+'/'+event.limit;
        if (full) fullReport.retry(name(n),reason);
        for (const i of listening[currentTest] ? [1,2,3] : [n]) {
          scopes[i-1].reset();
          scopes[i-1].show('Retrying');
        }
        report((progress || name(n))+retry,'live');
        return;
      }
      if (!result || !listening[currentTest]) s.draw(sample);
      if (!result) {
        s.show('Testing');
        const phase = listening[currentTest] ? 'Voice '+n
          : currentTest === 'octaves' && stage <= 7 ? (55 * 2**(stage-1))+' Hz'
          : currentTest === 'volume' && stage <= 7 ? 'Level '+[4,4,8,8,15,15,15][stage-1]
          : stage === 1 ? 'Reference' : stage === 2 ? 'Release reference'
          : currentTest === 'release' ? (stage === 3 ? 'Gate on' : 'Measuring after gate off')
          : stage === 8 ? 'Gate off' : 'Measuring';
        report((progress || name(n))+retry+' · '+phase,'live');
        return;
      }
      retry = '';
      if (listening[currentTest]) {
        scopes.forEach((scope,i) => {
          pending.delete(i+1);
          scope.draw(event.traces?.[i]);
          scope.show('Group · '+result,reason);
        });
      } else {
        pending.delete(n);
        s.show(result,reason);
      }
      if (full) {
        fullReport.add(name(n),event,currentModel,currentTest);
        report(progress+' · '+result);
      } else {
        const attempts = (event.retries || []).map((why,i) => 'Attempt '+(i+1)+' · '+why);
        const entry = {name:key(n),result,reason:[...attempts,reason].join(' · ')};
        panel.observation.rows.push({...event,name:name(n)});
        history.set(entry.name,entry);
        s.heard.disabled = false;
        s.heard.onchange = () => { entry.heard = s.heard.selectedIndex ? s.heard.value : ''; };
        report('Verifying recovery…');
      }
    }
    try {
      const args={token,continueId:continuation?.id,filterRun,confirmed:true,rebootConfirmed,idleSid:true,source:src.id,address:src.address,
        voice:number,test:requestTest,resume,method:advanced?method.value:undefined,fixed:advanced?code:undefined,hz:characterize?hz:undefined,dense:dense||undefined,pair:src.pair,model:src.model};
      if (managed) await observe({...args,displaySource:src},update,attached);
      else await backend.request('sid-test',args,update,controller.signal);
      if (timedOut) throw Error(timeoutReason);
      if (characterize) meter.finish(stopping ? 'Stopped · recovery checked' :
        'Finished · recovery checked');
      const complete = characterize ? 'Characterization complete · Mixer restored' : full ? 'Full diagnostics · Mixer restored · See Full Report'
        : (shared ? filters : voices)[requestTest]+' · Mixer restored · See Results';
      report(stopping ? 'Stopped · Mixer restored' : complete);
      if (characterize) curve.finish(stopping ? 'Stopped · Partial' : complete);
      if (panel.observation) panel.observation.state=stopping?'Stopped':'Completed';
      if (full) fullReport.finish(stopping ? 'Stopped' : 'Completed');
    } catch (error) {
      if (characterize) meter.finish(timedOut ? timeoutReason :
        /contact|stream lost|communication|transport|read attempt/i.test(error.message) ?
          'Communication lost' : 'Interrupted · see status');
      if (managed && /contact|stream lost|communication|transport|read attempt|recovery not confirmed/i.test(error.message)) {
        document.getElementById('connection').dataset.state='waiting';
        document.getElementById('connection-title').textContent='SID communication interrupted';
      }
      const diagnostic = (controller.signal.aborted ? 'Recovery unconfirmed. Check BASIC and Audio Mixer. ' : '')+
        (timeoutReason && error.message!==timeoutReason ? timeoutReason+' · ' : '')+error.message;
      const text = explainProblem(diagnostic, 'audio');
      presentProblem(note, diagnostic, 'audio');
      if (characterize) {
        curve.finish('Interrupted · '+text);
        report('Test interrupted · See details','error');
      } else if (full) {
        report('Interrupted · See Full Report','error');
        fullReport.finish('Interrupted', (progress || 'Preflight')+' · '+text);
      } else {
        report('Inconclusive · See Results','error');
        history.set('error',{name:key(number || 1)+' interrupted',result:'Inconclusive',reason:text, diagnostic});
        if (!page.hidden && !panel.hidden && !dialog.active) void details();
      }
    } finally {
      for (const n of pending) scopes[n-1].show('Inconclusive');
      clearTimeout(abortTimer);
      clearInterval(pulse);
      token = null;
      if (managed) indicate(false);
      managed=false;
      void checkSavedTest();
      controls();
      if (full && !document.hidden && !page.hidden && !panel.hidden && !dialog.active) fullReport.show();
    }
  }
  button('details').onclick = details;
  button('reset').onclick = () => { find('.sid-progress').hidden = find('#sid-log').hidden = true; fullReport.clear(); reset(); };
  button('full').onclick = () => run(0,false,true);
  button('report').onclick = fullReport.show;
  button('stop').onclick = stop;
  button('all').onclick = () => run(0,false);
  button('filter').onclick = () => run(1,true);
  controls();
  new MutationObserver(() => { if (!panel.hidden && !token) void checkSavedTest(); })
    .observe(panel,{attributes:true,attributeFilter:["hidden"]});
  void discover();
  setInterval(discover,4000);
  document.addEventListener('visibilitychange',()=>{ if (!document.hidden) void discover(); });
  return () => { rebooted = false; if (!managed) stop('SID panel closed or browser hidden'); };
}
