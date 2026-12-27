// SPDX-License-Identifier: GPL-2.0-or-later
// Standalone exports. Only locally generated SVG is passed as markup.
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const css = `
*{box-sizing:border-box}body{margin:auto;max-width:1160px;padding:3%;color:#172b42;background:white;font:17px/1.52 system-ui,sans-serif;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.22;break-after:avoid}h1{font-size:2em}h2{margin-top:1.5em}header{border-bottom:3px solid #23496a}small{font-weight:bold;letter-spacing:.08em}
b{display:inline-block;padding:.2em .6em;border:1px solid;border-radius:.45em}
.pass{color:#076238;background:#e7f7ec}.fail{color:#aa1628;background:#ffebec}.review{color:#844900;background:#fff0cd}.none{color:#515b65;background:#eef0f2}
article,details,figure{border:1px solid #bdcbd7;padding:1em;margin:1em 0;border-radius:12px}article,figure,tr{break-inside:avoid}
article p:last-child{margin-bottom:0}table{width:100%;border-collapse:collapse;table-layout:fixed}th,td{padding:.6em;text-align:left;border-bottom:1px solid #cad6df;vertical-align:top}
th{background:#edf3f8}summary{cursor:pointer;font-weight:bold}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85em}
svg{display:block;width:100%;height:auto;background:#101922;border-radius:8px}figcaption{margin-bottom:.7em}
.key{display:inline-flex;align-items:center;margin:.3em .8em .3em 0}.key i{width:1em;height:1em;margin-right:.4em;border:1px solid #334;border-radius:50%}
.bar{display:flex;align-items:center;gap:.5em;margin:.5em 0}.bar span{width:7em}.bar div{flex:1;background:#ecf1f5}.bar i{display:block;background:#305d88;height:1em}
@media(max-width:600px){body{font-size:16px}table,tbody,tr,td{display:block}thead{display:none}td{border:0;padding:.2em}tr{border-bottom:1px solid #ccd;padding:.6em 0}}
@page{margin:14mm}@media print{body{padding:0;font-size:11pt}*{print-color-adjust:exact}details{border:0;padding:0}details:not([open]){display:none}figure{padding:.5em}summary{break-after:avoid}}`;
const label={pass:'Passed',fail:'Failed',review:'Needs review',none:'Untested'};
const badge=(state,text=label[state])=>'<b class="'+state+'">'+esc(text)+'</b>';
const status=result=>({Pass:'pass',Fail:'fail','Not tested':'none',Untested:'none'})[result] || 'review';
function sheet(title,data,assessment,explanation,configuration,summary,results,next,graphs='') {
  const {started,source={},restoration}=data;
  const date=Date.parse(started);
  const sid=source.name || source.socket;
  const recovery=restoration===true ? badge('pass','Verified')+' '+esc(data.recoveryScope) :
    restoration===false ? badge('review','Not verified')+' Check the original settings before testing again.' :
    badge('none','No verification recorded')+' This report cannot confirm that settings were restored.';
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>64U Manager · ${esc(title)}</title><style>${css}</style></head><body>
  <header><small>64U MANAGER · HARDWARE TESTS</small><h1>${esc(title)}</h1>
  <p>${esc(sid ? [sid,source.model || 'Model unknown'].join(' · ')+' · ' : '')}${esc(Number.isFinite(date)?new Date(date).toLocaleString():'Test date unavailable')}</p>
  <p>${esc(configuration)}</p></header>
  <h2>Overall assessment</h2><article>${badge(assessment)}<p>${esc(explanation)}</p></article>
  <h2>Test summary</h2><p>${esc(summary)}</p>${results}
  <h2>Original settings</h2><p>${recovery}</p><p>${esc(data.limit)}</p>
  <h2>What to do next</h2><p>${esc(next)}</p>${graphs}
  <details><summary>Technical Details</summary><p>Expand before printing to include the recorded data.</p><pre>${esc(JSON.stringify(data,null,2))}</pre></details></body></html>`;
}
const scope='Manager checked the audio mixer, cartridge setting and saved computer state against their starting values.';
const limit='This check does not cover every sound the SID was playing before the test.';
const table=items=>'<table><thead><tr><th>Check</th><th>Result</th><th>What it means</th></tr></thead><tbody>'+
  items.map(([name,state,meaning])=>'<tr><td>'+esc(name)+'</td><td>'+badge(state)+'</td><td>'+esc(meaning)+'</td></tr>').join('')+'</tbody></table>';
const follow='Check the selected sound chip and audio connections. Listen at low volume and compare the flagged checks before considering repairs.';
const description={pass:'The response met the test criteria.',fail:'The response fell outside the limits for this check. The cause is still unknown.',
  review:'The reading was unusual or unclear. A weak or noisy signal can affect the result.',none:'No result was recorded.'};
export function sidHtml(data) {
  const {rows,total=35,heard={}}=data;
  const items=rows.map(r=>[r.name,status(r.result),description[status(r.result)]]);
  const counts=Object.fromEntries(Object.keys(label).map(k=>[k,items.filter(r=>r[1]===k).length]));
  const missing=Math.max(0,total-rows.length);
  counts.none+=missing;
  if(missing) items.push([missing+' remaining checks','none','These checks did not finish.']);
  const concern=Object.values(heard).some(x=>['Something missing','Uncertain'].includes(x));
  const state=counts.fail?'fail':!rows.length?'none':counts.pass===total && data.state==='Completed' && !concern && !data.issue?'pass':'review';
  const bars=Object.keys(label).map(k=>'<div class="bar"><span>'+label[k]+'</span><div><i style="width:'+100*counts[k]/Math.max(total,rows.length,1)+'%"></i></div>'+counts[k]+'</div>').join('');
  const listening=Object.entries(heard).map(([k,v])=>'<p>'+esc(k)+' · '+esc(v)+'</p>').join('');
  return sheet('SID diagnostics',{...data,recoveryScope:scope,limit},state,
    {pass:'All measured responses met the test criteria. Listening checks are recorded separately.',
     fail:'At least one sound check failed. This alone does not establish that the chip is faulty.',
     review:concern?'Your listening observations need review, even if the automatic checks passed.':'Some checks were incomplete or uncertain. There is not enough evidence for an overall pass.',
     none:'There are no completed sound checks.'}[state],
    data.configuration || 'Full sound and filter checks',
    rows.length+' of '+total+' checks completed. '+rows.reduce((n,r)=>n+(r.readings?.length || 0),0)+' readings recorded. '+(data.state==='Completed'?'Test finished.':'Test incomplete.'),
    '<figure><figcaption>Checks by result · each bar shows a share of the planned checks</figcaption>'+bars+'</figure>'+listening+table(items),
    state==='pass'?'Keep this report as a reference. If you still hear a problem, check the speakers and audio cable.':follow);
}

export const modeNames={LP:'Low-pass · keeps lower sounds',HP:'High-pass · keeps higher sounds',BP:'Band-pass · keeps a middle range',Noise:'Noise response',Dry:'Unfiltered sound',Null:'Muted signal',Notch:'Middle range reduced','LP+BP':'Low and middle ranges','BP+HP':'Middle and high ranges',All:'All ranges'};
export function filterHtml(data,graphs='') {
  const {rows,source,outcome}=data;
  let assessment;
  try { assessment=JSON.parse(rows[0]?.details || 'null'); } catch { /* Retain unrecognized readings in the raw export. */ }
  const complete=outcome.startsWith('Characterization complete');
  const functional=assessment?.classification==='Functional' && complete;
  const control=source.method==='control' || source.socket?.startsWith('Virtual ');
  const modes=new Set(['LP','BP','HP',...rows.map(r=>r.phase==='Noise'?'Noise':r.mode)]);
  const items=Array.from(modes,mode=>{
    const group=rows.filter(r=>(r.phase==='Noise'?'Noise':r.mode)===mode);
    const clear=group.filter(r=>r.confidence==='Resolved').length;
    const result=group.length && group.every(r=>r.result==='Pass') && complete?'pass':
      group.some(r=>r.result==='Fail')?'fail':group.length?'review':'none';
    return [modeNames[mode] || mode,result,group.length ? clear+' of '+group.length+' readings clear. '+
      (result==='review'?'No separate verdict for this filter.':description[result]):'No measurements for this mode.'];
  });
  const failed=items.some(i=>i[1]==='fail');
  const state=failed?'fail':!rows.length?'none':functional && !control?'pass':'review';
  const message=failed?'An individual filter check failed. Confirm the cause before considering repairs.':
    !complete?'The sweep did not finish. These readings cover only part of the test.':
    control?'This test checks the digital reference. It cannot establish the health of a physical SID.':
    functional?'The filter responded consistently as its controls changed. This checks basic operation, not factory calibration.':
    assessment?.classification==='Atypical but functional'?'The filter responded, but the pattern differed from the usual response for this model.':
    'The sweep recorded how the sound changed. No conclusive hardware verdict is available.';
  const clear=rows.filter(r=>r.confidence==='Resolved').length;
  return sheet('SID filter diagnostics',{...data,recoveryScope:scope,limit},state,message,
    [data.methodName,Number(source.frequency)?source.frequency+' Hz':'Multiple frequencies',source.density==='dense'?'All 2048 cutoff positions selected':'Standard spacing'].join(' · '),
    (complete?'Sweep complete. ':'Partial sweep. ')+rows.length+' measurements, '+clear+' clear and '+(rows.length-clear)+' uncertain. Clear readings describe signal quality. They do not prove the filter is healthy.',
    table(items)+(data.comparison?'<h2>Reference comparison</h2><p>'+esc(data.comparison)+'</p>':''),state==='pass'?'Save the curves to compare with future checks on this chip.':follow,graphs);
}

export function filterFigures(options,subset,chart,colors) {
  const key=Object.entries(colors).map(([mode,color])=>'<span class="key"><i style="background:'+color+'"></i>'+esc(modeNames[mode] || mode)+'</span>').join('');
  let figures='';
  for (const option of options) {
    const points=subset(option.value);
    if (!points.length) continue;
    const svg=chart(points,365);
    for (const tip of svg.querySelectorAll('title')) tip.remove();
    figures+='<figure><figcaption>'+esc(option.text)+'</figcaption>'+svg.outerHTML+'</figure>';
  }
  return figures ? '<h2>How the sound changed</h2><p>Higher points mean louder sound compared with the unfiltered signal. Zero means the same level. Hollow points are uncertain. White centers mark resonance checks. Gaps can mean there was too little sound to measure.</p>'+key+figures : '';
}

const guidance={
  Keyboard:'Press each key and compare it with the highlighted keys. Check RESTORE separately.',
  Mouse:'Check movement in both directions and press each button.',
  Joystick:'Compare each direction and the fire button with the display for the selected port.',
  Paddles:'Turn each dial slowly from end to end and look for jumps or dead spots.',
  'Audio Output':'Listen to each side at low volume. A meter reading cannot confirm what reaches your speakers.',
  'Display Tests':'Compare the pattern on the actual display with the preview. Check edges, colors and motion.'
};
export function observationHtml(title,data) {
  const count=data.count || 0;
  const state=count || data.error?'review':'none';
  return sheet(title,data,state,data.error?'The test stopped early. The results may be incomplete.':
    count?'Manager recorded activity. This check also needs your observation before you can judge the hardware.':'No readings were recorded.',
    data.configuration || title,(data.finished?'Session ended. ':data.started?'Session incomplete. ':'')+count+' updates recorded.',
    table([[title,state,count?'Review the observed response against the expected behavior.':'No completed observations.']]),
    guidance[title] || 'Check the device and connection before testing again.');
}
export function saveHtml(download,title,html) {
  download(new Blob([html],{type:'text/html;charset=utf-8'}),'64U-'+title+'-'+new Date().toISOString().replace(/[:.]/g,'-')+'.html');
}
