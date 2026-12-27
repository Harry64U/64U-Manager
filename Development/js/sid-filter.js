// SPDX-License-Identifier: GPL-2.0-or-later
import {filterHtml,filterFigures} from './diagnostic-report.js';
import {captureProfile,compareProfiles} from './sid-reference.js';
const colors = {LP:'#65e6b0', BP:'#ffca77', HP:'#7ccaff', Noise:'#ec97ff',Dry:'#c1c9ff',Null:'#999',Notch:'#ff8998','LP+BP':'#ce93ff','BP+HP':'#eee',All:'#ffa060'};
const ns = 'http://www.w3.org/2000/svg';
const number = v => v == null ? '—' : v.toFixed(1);
function responsePlots(rows) {
  const plots=new Map();
  function point(name,axis,r,x,gain) {
    if (!Number.isFinite(x) || (gain!=null && (!Number.isFinite(gain)||Math.abs(gain)>200))) return;
    if (!plots.has(name)) plots.set(name,[]);
    const rms=name==='Matched RMS'||name.endsWith(' · RMS');
    const referenceGainDb=rms?r.referenceGainDb:axis==='Band (Hz)'?null:
      name.endsWith(' · selection')?r.referenceSelectionDb:r.referenceToneDb;
    plots.get(name).push({...r,axis,x,referenceGainDb,lowDb:rms?r.lowDb:null,highDb:rms?r.highDb:null,gainDb:gain,confidence:gain==null?'Unresolved':r.confidence});
  }
  for (const r of rows) {
    const tag='FC '+r.cutoff+' · '+r.wave+' V'+r.voice+' S'+r.sustain+' #'+r.cycle;
    if (r.method==='loading' || r.method==='loading-focus') {
      if (r.step===4)
        point('Volume '+r.volume+' · routed tone','Sustain',r,r.sustain,r.toneGainDb);
      if (r.step===5)
        point('Volume '+r.volume+' · selection','Sustain',{...r,mode:r.selection},r.sustain,r.selectionDb);
    } else if (r.method==='switching') {
      point(r.phase+' · RMS','Step',r,r.step,r.gainDb);
      point(r.phase+' · tone','Step',r,r.step,r.toneGainDb);
    } else if (r.phase.startsWith('Resonance')) {
      point('Resonance '+r.cutoff,'Resonance',r,r.resonance,r.toneGainDb);
    } else if (r.wave==='Noise') {
      const bands=JSON.parse(r.spectrum);
      if (!Array.isArray(bands) || bands.length>9) throw Error('Invalid spectrum');
      for (const band of bands) point('Bands #'+r.cycle,'Band (Hz)',r,band[0],band[5]);
    } else {
      if (r.voice===1 && r.cycle===1 && r.stimulus===Number(r.frequency) && ['adaptive','control'].includes(r.method))
        point('Pilot · '+r.frequency+' Hz','Cutoff code',r,r.cutoff,r.toneGainDb);
      if (['adaptive','control','frequency'].includes(r.method))
        point(tag,'Tone (Hz)',r,r.stimulus,r.toneGainDb);
    }
    if (['levels','voices','waveforms','repeat','combined'].includes(r.method)) {
      const x=({levels:r.sustain,voices:r.voice,waveforms:['Triangle','Saw','Pulse'].indexOf(r.wave)+1,repeat:r.cycle,combined:1})[r.method];
      point('Matched RMS',r.method,r,x,r.gainDb);
      point('Fundamental',r.method,r,x,r.toneGainDb);
    }
  }
  return plots;
}
function chart(rows, height = 268) {
  const axis=rows[0]?.axis || 'Cutoff code';
  const ticks=({'Tone (Hz)':[55,110,220,440,880,1760,2640,3520],
    'Band (Hz)':[63,125,250,500,1000,2000,4000,8000,16000],
    Resonance:[0,2,4,6,8,10,12,14,15],levels:[4,8,15],voices:[1,2,3],
    Sustain:[4,8,15],Step:[1,2,3,4,5],repeat:[1,2,3],waveforms:[1,2,3],combined:[0,1,2]})[axis] || [0,256,512,768,1024,1280,1536,1792,2047];
  const scale=axis.endsWith('(Hz)')?Math.log2:v=>v;
  const pos=r=>r.x??r.cutoff;
  const svg = document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 760 '+height);
  const bottom = height-44, middle = (14+bottom)/2;
  svg.setAttribute('role','img');
  svg.setAttribute('aria-label','Relative gain in dB by '+axis);
  function add(tag, attrs, label) {
    const node = document.createElementNS(ns,tag);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    if (label !== undefined) node.textContent = label;
    svg.append(node);
    return node;
  }
  const gains = rows.flatMap(r => [r.gainDb,r.referenceGainDb,r.lowDb,r.highDb]).filter(Number.isFinite);
  const low = Math.floor(Math.min(-60,...gains)/20)*20;
  const high = Math.ceil(Math.max(10,...gains)/10)*10;
  const x = fc => 72+666*(scale(fc)-scale(ticks[0]))/(scale(ticks.at(-1))-scale(ticks[0])), y = db => 14+(bottom-14)*(high-db)/(high-low);
  const label = (x,y,t) => add('text',{x,y,fill:'#cad7e4','text-anchor':'middle','font-size':13},t);
  for (let db=low;db<=high;db+=10) {
    add('line',{x1:72,x2:738,y1:y(db),y2:y(db),stroke:db?'#8196ac':'#293c50'});
    label(49,y(db)+4,db);
  }
  for (const fc of ticks) {
    add('line',{x1:x(fc),x2:x(fc),y1:14,y2:bottom,stroke:'#293c50'});
    label(x(fc),bottom+18,axis==="waveforms"?["","Triangle","Saw","Pulse"][fc]:fc);
  }
  label(405,height-6,axis);
  label(16,middle,'Relative gain (dB)').setAttribute('transform','rotate(-90 16 '+middle+')');
  for (const [mode,color] of Object.entries(colors)) {
    const group = rows.filter(r => (r.phase==='Noise'?'Noise':r.mode)===mode)
      .sort((a,b)=>pos(a)-pos(b));
    let reference='', last=false;
    for (const r of group) {
      if(Number.isFinite(r.referenceGainDb)) {
        const cx=x(pos(r)),cy=y(r.referenceGainDb);
        if(Number.isFinite(r.lowDb)&&Number.isFinite(r.highDb))
          add('line',{x1:cx,x2:cx,y1:y(r.lowDb),y2:y(r.highDb),stroke:'#a78bfa','stroke-width':5,opacity:.35});
        reference+=(last?'L':'M')+cx+' '+cy;
        add('circle',{cx,cy,r:2,fill:'#fff'});
        last=!r.phase.startsWith('Resonance');
      } else last=false;
    }
    if(reference)add('path',{d:reference,fill:'none',stroke:'#fff','stroke-dasharray':'5 4'});
    let path = '', connected = false;
    for (const row of group) {
      const valid = row.confidence==='Resolved' && (row.axis || !row.phase.startsWith('Resonance'));
      if (row.gainDb != null) {
        const cx=x(pos(row)), cy=y(row.gainDb);
        if (valid) path += (connected?'L':'M')+cx+' '+cy;
        const dot = add('circle',{cx,cy,r:valid?2.6:3.6,stroke:color,
          fill:row.confidence!=='Resolved'?'none':valid?color:'#fff'});
        const tip = document.createElementNS(ns,'title');
        tip.textContent = [mode,axis+' '+pos(row),'FC '+row.cutoff,'R '+row.resonance,number(row.gainDb)+' dB',row.confidence].join(' · ');
        dot.append(tip);
      }
      if ((row.axis || !row.phase.startsWith('Resonance'))) connected = valid;
    }
    add('path',{d:path,fill:'none',stroke:color,'stroke-width':1.8,'pointer-events':'none'});
  }
  return svg;
}

function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text],{type}));
  a.download = 'SID-Filter-'+name;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}

// Read only the quoted format exported by this panel. Never parse an HTML report as code.
const meta = ['socket','model','address','started','originalAddresses','temporaryAddresses','settings','activeAddresses'];
const numeric = new Set(('cutoff fcLo fcHi resonance routing modeVol rms floorRms bypassRms floorDb beforeDb afterDb '+
  'filteredDb gainDb aboveFloorDb windows spreadDb gaps clockHz maxWriteMs maxRenewIntervalMs minLease sinceRenewMs '+
  'stage lease state maxReadMs lastWriteMs missingAcks toneGainDb toneHz toneFloorDb toneBeforeDb toneFilteredDb toneAfterDb cycle sustain voice settledMs fixed step volume selectionDb').split(' '));
const checkpointKey = '64u.sid.partial.v1';
function parseCsv(text) {
  const invalid = () => { throw Error('Invalid SID measurement CSV. Choose the original Manager export.'); };
  const lines=text.trim().split(/\r?\n/);
  if (lines.length<2 || lines.length>31001) invalid();
  function fields(line) {
    const values=[];
    const field=/"((?:[^"]|"")*)"(?=,|$)/y;
    for (let i=0;i<line.length;) {
      field.lastIndex=i;
      const m=field.exec(line);
      if (!m || m[1].length>4096 || values.length>=96) invalid();
      values.push(m[1].replaceAll('""','"'));
      i=field.lastIndex+1;
    }
    return values;
  }
  const keys=fields(lines.shift());
  if (new Set(keys).size!==keys.length || keys.some(k=>!(/^[A-Za-z][A-Za-z0-9]*$/).test(k) || k in Object.prototype)) invalid();
  const rows=lines.map(line=>{
    const values=fields(line);
    if (values.length!==keys.length) invalid();
    const row=Object.fromEntries(keys.map((k,i)=>{
      let v=values[i];
      if (numeric.has(k) || (k==='stimulus' && v!=='Noise $0900')) {
        v=v===''?null:Number(v);
        if (v!==null && !Number.isFinite(v)) invalid();
      }
      return [k,v];
    }));
    if (row.details) {
      const result=JSON.parse(row.details);
      if (!Array.isArray(result?.brackets) || !Array.isArray(result?.resonance) ||
          !(result.longestRepeatDeltaDb==null || Number.isFinite(result.longestRepeatDeltaDb))) invalid();
    }
    if (!row.phase || !Object.hasOwn(colors,row.mode) || !Number.isInteger(row.cutoff) ||
        row.cutoff<0 || row.cutoff>2047 || row.fcLo!==(row.cutoff&7) || row.fcHi!==(row.cutoff>>3) ||
        row.stage!==8 || row.state!==2 || ![985248,1022727].includes(row.clockHz) ||
        !(row.gainDb===null || (Number.isFinite(row.gainDb) && Math.abs(row.gainDb)<=200)) ||
        (row.confidence==='Resolved' && row.gainDb===null) || !row.confidence) invalid();
    return row;
  });
  const first=rows[0];
  if (meta.some(k=>!first[k]) || !first.outcome || ![55,110,220,440,880,1760,2640,3520,"Noise $0900"].includes(first.stimulus) ||
      rows.some(r=>[...meta,'clockHz','outcome','frequency','density','method','fixed'].some(k=>r[k]!==first[k]))) invalid();
  return rows;
}

function checkpoint(rows,src,hz,dense) {
  const first=rows[0];
  if (!first || first.socket!==src.name || first.model!==src.model || first.address!==src.address ||
      first.settings!==(src.settings||'Unknown') || first.originalAddresses!==src.original ||
      (first.frequency!=null && Number(first.frequency)!==hz) ||
      (first.density && first.density!==(dense?'dense':'standard')) ||
      (!first.method && hz && first.stimulus!==hz)) throw Error('Check the socket, SID model, mapping, frequency and density against the saved sweep.');
  const mapping=Object.fromEntries(first.activeAddresses.split(', ').map(entry=>entry.split('=')));
  if (Object.keys(mapping).length!==Object.keys(src.mapping).length ||
      Object.entries(mapping).some(([k,v])=>src.mapping[k]!==v)) throw Error('SID mapping differs from the saved sweep.');
  const identities=new Set(rows.map(r=>r.identity).filter(Boolean));
  if (identities.size>1) throw Error('This export contains different machine identifiers.');
  const identity=[...identities][0] || '';
  return {clock:first.clockHz,mapping,identity,legacyConfirmed:!identity,
    points:rows.map(r=>[r.stimulus==='Noise $0900'?0:r.stimulus,r.mode,r.phase,r.cutoff,r.resonance,
      r.confidence==='Resolved'?r.gainDb:null])};
}

export function filterView(root,dialog) {
  const find = name => root.querySelector('[data-curve="'+name+'"]');
  const plot = find('plot'), info = find('info'), view = find('view');
  const legend = find('legend');
  for (const [name,color] of Object.entries(colors)) {
    const span = document.createElement('span');
    span.style.color = color;
    span.textContent = name+' ';
    legend.append(span);
  }
  legend.append(' · White center = resonance · Hollow = uncertain');
  const visibility=find('visibility');
  const referenceKey=document.createElement('span');
  legend.append(referenceKey);
  let comparison, visible=false, measured=[];
  function resetComparison() {
    comparison=null;
    measured=[];
    referenceKey.textContent='';
    visible=false;
    visibility.disabled=true;
  }
  function overlay() {
    visibility.textContent=visible?'Hide References':'Show References';
    referenceKey.textContent=visible?' · White dashed = first reference · Violet = observed physical span':'';
    rows=measured.map((r,i)=>({...r,...comparison.points[i],referenceSources:comparison.names.join(' / ')}));
    const display=visible?rows:measured;
    plots=source.method==='standard'?new Map():responsePlots(display);
    draw();
  }
  visibility.onclick=()=>{ visible=!visible;overlay(); };
  let rows = [], source, restoration, session, outcome = '';
  let plots=new Map(), summary='';
  let partial=false, cached=true;
  function savePartial() {
    try {
      if (!partial) sessionStorage.removeItem(checkpointKey);
      else if (rows.length<=1000) sessionStorage.setItem(checkpointKey,JSON.stringify(rows));
      else {
        sessionStorage.removeItem(checkpointKey);
        cached=false;
      }
    } catch { cached=false; }
  }
  function clearMeasurements(hz) {
    resetComparison();
    restoration=session=undefined;
    rows = [];
    plots.clear();
    source = undefined;
    summary = outcome = '';
    partial = false;
    cached = true;
    savePartial();
    view.replaceChildren(...(hz ? [hz] : [110,220,440,880,1760]).map(f=>new Option(f+' Hz',f)));
  }
  function displayRows(data) {
    const advanced=data[0].method && data[0].method!=='standard';
    if (advanced && (data.length>1000 || !Array.from(find('method').options).some(o=>o.value===data[0].method))) throw Error('Unknown SID method or excessive rows.');
    const next=advanced?responsePlots(data):new Map();
    resetComparison();
    plots=next;
    summary=data[0].assessment||'';
    restoration=session=undefined;
    rows=data;
    const first=rows[0];
    source=Object.fromEntries(meta.map(k=>[k,first[k]]));
    find('method').value=first.method||'standard';
    find('fixed').value=first.fixed??2047;
    Object.assign(source,{method:first.method||'standard',fixed:first.fixed??2047});
    outcome=first.outcome || 'Interrupted · Browser checkpoint';
    partial=!outcome.startsWith('Characterization complete') && rows.at(-1).phase!=='Noise';
    const hz=Number(first.frequency ?? first.stimulus);
    find('hz').value=String(hz || 440);
    // Historical exhaustive exports are still viewable, but cannot start a test.
    if (!hz || first.density==='dense' || (!first.density && rows[8]?.cutoff===8)) partial=false;
    view.replaceChildren(...(hz?[hz]:[110,220,440,880,1760]).map(f=>new Option(f+' Hz',f)));
    draw();
  }
  const subset = hz => plots.get(hz) || (comparison&&!visible?measured:rows).filter(r => String(r.stimulus)===hz || r.phase==='Noise');
  // Keep the same horizontal scale and type size as the exported chart.
  // ResizeObserver also covers zoom and wrapping of the controls or readings.
  function fitPlot() {
    const {width,height} = plot.getBoundingClientRect();
    if (width && height) plot.replaceChildren(chart(subset(view.value),760*height/width));
  }
  new ResizeObserver(fitPlot).observe(plot);
  function draw() {
    if (plots.size && (view.options.length!==plots.size || !plots.has(view.value))) {
      const old=view.value;
      view.replaceChildren(...Array.from(plots.keys(),key=>new Option(key,key)));
      if (plots.has(old)) view.value=old;
    }
    fitPlot();
    const group = subset(view.value);
    const r = group.at(-1);
    info.textContent = comparison?.summary || (summary && source.socket+" · "+summary) || (r ? [source.socket,source.address,group.length+' points',r.phase,r.mode,'FC '+r.cutoff,
      'R '+r.resonance,number(r.gainDb)+' dB','Floor '+number(r.floorDb)+' dBFS',r.confidence].join(' · ')
      : '');
  }
  view.onchange = draw;
  const completed=()=>restoration===true && outcome.startsWith('Characterization complete');
  const problem=error=>dialog.show({title:'SID reference',note:error.message,accept:'Close',dismissOnly:true});
  find('save-reference').onclick=async()=>{
    try {
      const original=rows;
      const physical=rows[0].deviceType==='Physical';
      if(physical && !await dialog.show({title:'Known-good physical SID',focusCancel:true,
        note:'Use only a chip you have independently checked. Manager verifies signal quality and settings restoration. It cannot certify a chip.',accept:'I checked this chip'}))return;
      if(rows!==original)return;
      const profile=captureProfile(rows,restoration,completed(),physical);
      download(rows[0].deviceType+'-'+source.model+'-'+source.method+'-Reference.json',JSON.stringify(profile),'application/json');
    } catch(error){await problem(error);}
  };
  const profiles=find('profiles');
  find('compare').onclick=()=>profiles.click();
  profiles.onchange=async()=>{
    const files=Array.from(profiles.files),original=rows;
    profiles.value='';
    if(!files.length)return;
    try {
      if(files.length>8||files.reduce((total,f)=>total+f.size,0)>96*1024*1024) throw Error('Choose up to eight profiles totaling at most 96 MiB.');
      const inputs=await Promise.all(files.map(async f=>JSON.parse(await f.text())));
      if(original!==rows||!completed())return;
      const base=comparison?measured:rows;
      comparison=compareProfiles(base,inputs);
      measured=base;
      visibility.disabled=false;
      visible=true;
      overlay();
      await dialog.show({title:'Reference comparison',note:comparison.summary,accept:'Close',dismissOnly:true});
    } catch(error){await problem(error);}
  };
  find('csv').onclick = () => {
    const quote = v => {
      let s = String(v ?? '');
      if (typeof v==='string' && /^\s*[=+@-]/.test(s)) s="'"+s;
      return '"'+s.replaceAll('"','""')+'"';
    };
    const keys = [...new Set(rows.flatMap(r=>Object.keys(r)).filter(k=>k!=='outcome')),'outcome'];
    download('Measurements.csv',[keys,...rows.map(r=>keys.map(k=>k==='outcome'?outcome:r[k]))]
      .map(line=>line.map(quote).join(',')).join('\r\n'),'text/csv;charset=utf-8');
  };
  find('html').onclick = () => {
    const methodName=Array.from(find('method').options).find(o=>o.value===source.method)?.text || source.method;
    const html=filterHtml({rows,source,outcome,summary,restoration,methodName,session,comparison:comparison?.summary},
      filterFigures(view.options,subset,chart,colors));
    download('Report.html',html,'text/html;charset=utf-8');
  };
  draw();
  try {
    const data=JSON.parse(sessionStorage.getItem(checkpointKey));
    if (Array.isArray(data) && data.length && data.length<=1000) {
      const keys=[...new Set(data.flatMap(r=>Object.keys(r)).concat('outcome'))];
      const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';
      const lines=data.map(r=>keys.map(k=>quote(k==='outcome'?'Interrupted · Browser checkpoint':r[k])).join(','));
      displayRows(parseCsv([keys.map(quote).join(','),...lines].join('\n')));
    }
  } catch { /* A missing or invalid cache never starts a sweep. */ }
  return {
    clear() {
      clearMeasurements(Number(find('hz').value));
      draw();
    },
    load(text) {
      const data=parseCsv(text);
      displayRows(data);
      savePartial();
      return rows.length;
    },
    checkpoint(src,hz,dense) {
      if (!partial) throw Error('Load an interrupted sweep first.');
      if (source.method!==find('method').value || (source.method!=='standard' && source.fixed!==Number(find('fixed').value)))
        throw Error('Restore the original method and cutoff before resuming.');
      return checkpoint(rows,src,hz,dense);
    },
    canResume() { return partial; },
    count() { return rows.length; },
    recovery(verified) { restoration=verified; },
    record(event) {
      if (event.filterPlan) {
        const {savedRows,...plan}=event.filterPlan;
        session={plan};
      }
      if (session && event.filterTotals) session.totals=event.filterTotals;
    },
    begin(src,hz,dense,resuming) {
      restoration=session=undefined;
      summary='';
      if (resuming) {
        for (const row of rows) Object.assign(row,{method:source.method,fixed:source.fixed});
        source.segmentStarted=new Date().toISOString();
        source.frequency=String(hz);
        source.density=dense?'dense':'standard';
        for (const row of rows) {
          row.frequency=source.frequency;
          row.density=source.density;
          row.priorOutcome ||= row.outcome || outcome;
          delete row.outcome;
        }
        outcome='In progress';
        return;
      }
      clearMeasurements(hz);
      source = {method:find('method').value,fixed:find('fixed').closest('label').hidden?2047:Number(find('fixed').value),socket:src.name,model:src.model,address:src.address,started:new Date().toISOString(),
        frequency:String(hz),density:dense?'dense':'standard',
        originalAddresses:src.original, temporaryAddresses:src.temporary, settings:src.settings || 'Unknown'};
      outcome = 'In progress';
      draw();
    },
    mapping(text) { source.activeAddresses = text; },
    append(batch) {
      if (!plots.size && batch[0].stimulus !== rows.at(-1)?.stimulus && batch[0].phase!=='Noise') view.value=batch[0].stimulus;
      rows.push(...batch.map(r=>({...source,...r})));
      if (source.method!=='standard') plots=responsePlots(rows);
      partial=batch.at(-1).phase!=='Noise';
      savePartial();
      draw();
    },
    assess(result) {
      summary=[result.family,result.classification,result.reason,result.repeatPairs+' repeat pairs'].join(' · ');
      for (const row of rows) Object.assign(row,{assessment:summary,details:JSON.stringify(result)});
      draw();
    },
    finish(text) {
      if (text.startsWith('Characterization complete')) { partial=false; savePartial(); }
      outcome=text;
      if (partial) {
        for (const row of rows) row.outcome=text;
        savePartial();
        if (!cached) info.textContent+=' · Export CSV before leaving this tab';
      }
    },
    controls(active,blocked) {
      find('start').disabled = blocked;
      find('resume').disabled = blocked || !partial;
      find('resume').textContent = partial ? 'Resume ('+rows.length+')' : 'Resume';
      find('clear').disabled = find('load').disabled = active;
      find('hz').disabled = active;
      visibility.disabled=active||!comparison;
      find('save-reference').disabled=find('compare').disabled=active||!completed()||!rows.some(r=>r.confidence==='Resolved');
      find('csv').disabled = find('html').disabled = !rows.length || active;
    }
  };
}
