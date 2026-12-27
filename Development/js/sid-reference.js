// SPDX-License-Identifier: GPL-2.0-or-later
// Observed envelopes are descriptive. Never turn an emulation into chip limits.
const family=model=>({'6581':'6581','6581 Alt':'6581','8580':'8580','8580 Lo':'8580','8580 Hi':'8580'})[model];
const common=['clockHz','firmware','master','pan','testVolume','method','fixed','frequency','density'];
const stimulus=['phase','mode','stimulus','cutoff','resonance','routing','modeVol','wave','voice','sustain','cycle','step','volume','writeOrder','channel'];
const metrics=['gainDb','toneGainDb','filteredDb','floorDb','beforeDb','afterDb','settledMs','selectionDb'];
const fields=[...common,...stimulus,...metrics,'confidence','deviceType','deviceName','model','address','audioBus','originalVolume','filterSettings','started','stage','state','windows','gaps','bypassRms','floorRms'];
const key=(row,keys)=>JSON.stringify(keys.map(k=>row[k]??null));
const usable=r=>r.confidence==='Resolved' && Number.isFinite(r.gainDb) && r.stage===8 && r.state===2 &&
  r.windows>=8 && r.gaps===0 && r.bypassRms>=Math.max(.00035,5*r.floorRms);
function check(rows) {
  const a=rows?.[0];
  if (!Array.isArray(rows)||!a||rows.length>40000||!['Virtual','Physical'].includes(a.deviceType)||
      !['6581','8580'].includes(family(a.model))||![985248,1022727].includes(a.clockHz)||
      !a.firmware||!a.pan||!a.master||!a.audioBus||!a.filterSettings||!a.started||!a.method||
      !a.deviceName?.startsWith(a.deviceType+' ')||a.testVolume!=='-12 dB'||!rows.some(usable))
    throw Error('Use a completed test with identified hardware, verified routing and a measurable signal.');
  const stable=[...common,'deviceType','deviceName','model','filterSettings','audioBus','address','started'];
  const signature=key(a,stable);
  for(const r of rows) {
    if(key(r,stable)!==signature||!Number.isInteger(r.cutoff)||r.cutoff<0||r.cutoff>2047||
       !Number.isInteger(r.resonance)||r.resonance<0||r.resonance>15||!r.mode||!r.phase||
       fields.some(k=>r[k]!=null && !['number','string'].includes(typeof r[k]))||
       metrics.some(k=>r[k]!=null && (!Number.isFinite(r[k])||Math.abs(r[k])>10000)))
      throw Error('Inconsistent reference data. Choose an original Manager reference.');
  }
  return a;
}

export function captureProfile(rows,restored,completed,knownGood=false) {
  const a=check(rows);
  if(!restored||!completed||rows.some(r=>r.priorOutcome)||a.deviceType==='Physical'&&!knownGood)
    throw Error('Finish a complete test and verify restoration before saving a reference.');
  return {format:'64UM SID reference 1',restored:true,completed:true,knownGood:a.deviceType==='Physical',
    provenance:a.deviceType==='Physical'?'Owner identified known-good chip':'Measured UltiSID emulation',
    rows:rows.map(r=>Object.fromEntries(fields.map(k=>[k,r[k]])))};
}

export function compareProfiles(rows,profiles) {
  const current=check(rows);
  if(!profiles.length||profiles.length>8) throw Error('Choose one to eight reference profiles.');
  const names=[],seen=new Set();
  const references=profiles.map(p=>{
    if(p?.format!=='64UM SID reference 1'||p.restored!==true||p.completed!==true)
      throw Error('Choose a completed Manager reference with verified restoration.');
    const ref=check(p.rows);
    if(ref.deviceType==='Physical' && p.knownGood!==true) throw Error('Physical reference lacks a known-good declaration.');
    if(family(ref.model)!==family(current.model)||key(ref,common)!==key(current,common)||
       (ref.deviceType===current.deviceType && (ref.filterSettings!==current.filterSettings||ref.model!==current.model)))
      throw Error('Match the SID family, clock, firmware, test settings, filter configuration and mixer levels.');
    const id=[ref.deviceName,ref.model,ref.started].join(' · ');
    if(seen.has(id)||ref.started===current.started&&ref.deviceName===current.deviceName)
      throw Error('Choose a different capture for each reference.');
    seen.add(id);
    names.push(id);
    const map=new Map();
    for(const row of p.rows) {
      const k=key(row,stimulus);
      if(!map.has(k))map.set(k,[]);
      map.get(k).push(row);
    }
    return map;
  });
  let compared=0,outside=0,bounded=0;
  const points=rows.map(row=>{
    const k=key(row,stimulus);
    const matches=references.map(m=>m.get(k)?.shift());
    if(!usable(row)||!matches.every(r=>r&&usable(r)))return {comparison:'Inconclusive'};
    compared++;
    const point={referenceGainDb:matches[0].gainDb,referenceToneDb:matches[0].toneGainDb,
      referenceSelectionDb:matches[0].selectionDb,comparison:'Inconclusive'};
    for(const metric of metrics) {
      if(Number.isFinite(row[metric])&&Number.isFinite(matches[0][metric]))
        point['delta'+metric[0].toUpperCase()+metric.slice(1)]=Number((row[metric]-matches[0][metric]).toFixed(4));
    }
    const physical=matches.filter(r=>r.deviceType==='Physical').map(r=>r.gainDb);
    if(current.deviceType==='Physical' && physical.length>=2) {
      point.lowDb=Math.min(...physical);
      point.highDb=Math.max(...physical);
      bounded++;
      const different=row.gainDb<point.lowDb||row.gainDb>point.highDb;
      if(different)outside++;
      point.comparison=different?'Outside Reference Range':'Normal';
    }
    return point;
  });
  if(!compared)throw Error('No matching points with a clear signal. Check the test settings.');
  const verdict=outside?'Outside Reference Range':bounded===rows.length?'Normal':'Inconclusive';
  const summary=(outside?'Abnormal comparison · ':'')+verdict+' · '+compared+'/'+rows.length+' matched · '+outside+' outside '+bounded+
    ' observed physical ranges. Differences use the first reference. Imported capture and restoration claims are unverified. No factory limits or chip verdict. '+names.join(' / ');
  return {points,summary,names};
}
