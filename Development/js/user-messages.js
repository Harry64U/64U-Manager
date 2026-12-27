// SPDX-License-Identifier: GPL-2.0-or-later
// Presentation only. Callers keep the original error for validation and recovery.
export const driveRecovery = {
  title: 'Cannot Access Drive, Click for Info',
  explanation: 'A previous disk operation was interrupted. Manager cannot confirm that it finished safely, so physical disk operations are disabled to protect your disks.',
  steps: [
    'Wait until the drive stops and its activity light goes out. Leave the disk in place while it is busy.',
    'Is the drive present, plugged in and switched on?',
    'Is the cable secure at both ends? Switch both units off before reconnecting it.',
    'Does the number on the physical drive match its assignment in Manager?'
  ],
  reminder: 'Try Again checks whether it is safe to use the drive. It will not repeat the disk operation.'
};

// Only a successful backend check followed by an independent reread of the
// pause record updates subscribers. Views never release a lock themselves.
const listeners=new Set();
export function onDriveAccessRestored(fn) {
  listeners.add(fn);
  return ()=>listeners.delete(fn);
}
let pendingResume;
async function resumeAccess(backend) {
  if (!pendingResume) {
    pendingResume=(async()=>{
      const checked=await backend.request('physical-floppy',{action:'resume'});
      if (checked?.locked!==false) return checked;
      const state=await backend.request('physical-floppy',{action:'status'});
      if (state?.locked===false) for (const notify of listeners) notify(state);
      return state;
    })().finally(()=>{pendingResume=null;});
  }
  return pendingResume;
}
export async function driveGuidance(dialog, numbers, paused, detail, refresh, backend) {
  const content = recoveryContent(detail, numbers, paused);
  const label=node('strong',numbers.map(n=>'Drive '+n).join(' → ') || 'Physical drives');
  label.dataset.tone='warning';
  if (numbers.length>1) content.prepend(label);
  const button=node('button','Try Again');
  button.type=paused?'button':'submit';
  button.value='refresh';
  button.className='ui-action-button';
  if (paused) {
    const feedback=node('p');
    feedback.setAttribute('role','status');
    const extra=content.querySelector('details');
    extra.before(feedback);
    button.onclick=async()=>{
      if (button.disabled) return;
      button.disabled=true;
      feedback.textContent='Checking drive access…';
      let state;
      try {
        state=await resumeAccess(backend);
      } catch (error) {
        state={locked:true,reason:'connection',detail:error.message};
      }
      if (state?.locked===false) {
        feedback.textContent='Drive access is available again. Check the disk contents before continuing.';
        button.hidden=true;
        return;
      }
      feedback.textContent={
        'not-ready':'The drive or C64U is still busy. Wait for the activity light to go out and the C64 to show READY, then choose Try Again.',
        unsupported:'Manager cannot confirm that the previous operation ended safely. Physical disk operations remain disabled. Contact support and share the Technical Details below.',
        changed:'The drive status changed during the check. Wait for all disk activity to stop, then choose Try Again.',
        connection:'Manager could not finish the check. Check the C64U connection and wait for any running tests to finish.'
      }[state?.reason] || 'Manager could not verify the drive connection. Physical disk operations remain disabled. Check the steps above. If the problem continues, share the Technical Details with support.';
      extra.querySelector('pre').textContent=[detail,state?.detail].filter(Boolean).join('\n');
      feedback.scrollIntoView({block:'nearest'});
      button.disabled=false;
    };
  }
  const result=await dialog.show({title:'Unable to Access '+(numbers.length===1?label.textContent:'Drives'),fields:[content],
    accept:'Close',dismissOnly:true,panelChrome:true,footerActions:true,choices:[button],value:key=>key});
  if (result==='refresh') await refresh();
}

const guidance = {
  connection: 'Manager could not reach the C64U. Check its power, network connection and address in Settings.',
  settings: 'Manager could not confirm the settings. Refresh the panel and check the current values before saving changes.',
  backup: 'Manager could not verify the backup or settings. Check Backup & Recovery and compare the current settings before continuing.',
  profile: 'Manager could not verify the profile. Check the selected profile and its storage location before continuing.',
  drive: 'Manager could not confirm the drive operation. Check the drive number and the disk in Drives before continuing.',
  media: 'Manager could not finish the disk operation. Check the disk and drive selection. If writing started, the destination may be incomplete.',
  cartridge: 'Manager could not read this cartridge layout. Check the selected cartridge type and size.',
  transfer: 'The transfer stopped before all files were confirmed. Compare both folders to see which files still need copying.',
  file: 'Manager could not complete the file operation. Check that the file and folder are available and that you have permission to use them.',
  printing: 'Manager could not complete the print request. Check the selected printer, job and output folder.',
  folder: 'Manager cannot find the print folder. Create it or use Browse to select an existing folder.',
  preview: 'Manager could not display the file. Check that it opens correctly in its original program.',
  basic: 'Manager could not finish the BASIC command. Check the program and the C64 screen before continuing.',
  audio: 'Manager could not confirm the sound test. Lower the volume and check the audio settings before continuing.',
  display: 'Manager could not confirm the display test. Check the C64 screen and display settings before continuing.',
  test: 'The test stopped before Manager could confirm the result. Wait for it to finish stopping and check the C64 before continuing.',
  remote: 'Remote control stopped because Manager could not confirm the connection. Check the C64 and the network connection.',
  search: 'The search stopped early. Some folders could not be checked. Check the selected location before searching again.',
  rom: 'Manager could not verify the selected system files. Check the selected files and current settings before continuing.',
  general: 'Manager could not confirm that the operation finished. Check the current result before making further changes.'
};

export function explainProblem(raw, area = 'general') {
  const text = String(raw ?? '');
  if (/Size inconclusive|No supported cartridge signature/i.test(text))
    return "Manager could not identify a standard cartridge. Check that virtual cartridges are off and the cartridge supports BASIC. Only choose a size manually if you know it.";
  if (/Virtual cartridge status/i.test(text))
    return "Manager cannot tell which cartridge is active. Disable virtual cartridges and choose Auto or External in Cartridge Settings.";
  if (/drive assignment timed out|drive move unconfirmed|check both drive numbers/i.test(text))
    return 'Manager could not confirm the move. Choose Refresh and check both drive numbers before making another change.';
  if (/previous assignment is unchanged/i.test(text))
    return 'Manager could not save the move. The drive kept its original number. Check the connection and available space on the local PC.';
  if (/IEC locked|IEC cleanup incomplete|external ATN|drive channel closure/i.test(text))
    return driveRecovery.explanation + ' ' + driveRecovery.steps.join(' ') + ' ' + driveRecovery.reminder;
  if (/same (?:drive|source and destination)|different (?:physical )?drives/i.test(text))
    return 'Select a Different Destination';
  if (/drive not detected|device not present|drive not available/i.test(text))
    return 'Drive Not Available. Check the power, cable and assigned drive number, then choose Refresh.';
  if (/recovery (?:not confirmed|unconfirmed|unverified)|restoration failed|restore failed|could not restore|rollback failed|ownership (?:lost|changed)/i.test(text))
    return 'Manager could not confirm that the previous settings were restored. Stop here and check the C64 and its settings before continuing.';
  if (/transfer complete.*refresh|program was saved.*refresh/i.test(text))
    return 'The files were saved, but the list could not be updated. Refresh the folder before saving anything again.';
  if (/saved .*could not be launched/i.test(text))
    return 'The file was saved, but the cartridge did not start. Check the cartridge type before launching the saved file.';
  if (/drive number changed.*failed/i.test(text))
    return 'The drive number changed, but some settings could not be saved. Open Options and check the remaining settings.';
  if (/another .*active|another .*progress|already in progress|device busy/i.test(text))
    return 'Another operation is still running. Wait for it to finish before starting this one.';
  if (/not enough (?:disk )?space|no space left|disk full|insufficient space/i.test(text))
    return 'There is not enough space to save the file. Choose a different location or free up space.';
  if (/read.only|write.protect|permission denied|not writable/i.test(text))
    return 'Manager cannot write to this location. Check write protection or choose a folder where you can save files.';
  if (/already exists|duplicate (?:file|name)/i.test(text))
    return 'That name is already in use. Choose a different name or check the existing file before replacing it.';
  if (/password|unauthori[sz]ed|authentication|HTTP 401/i.test(text))
    return 'The C64U did not accept the connection. Check the address and password in Settings.';
  if (/unmounted|eject .*first|eject .*before/i.test(text))
    return 'A disk is still loaded. Save your work and eject the disk in Drives before continuing.';
  if (/reserved|drive number.*use|bus id.*use/i.test(text) && /drive|IEC|bus id/i.test(text))
    return 'That drive number is already assigned. Open Options and choose a free number.';
  if (/stale|changed since|settings changed|no longer matches/i.test(text))
    return 'The information changed while you were working. Refresh and review the latest values before continuing.';
  if (/timeout|timed out|lost contact|failed to fetch|networkerror|connection (?:lost|refused)|unreachable/i.test(text))
    return 'Manager did not receive a reply in time. Check the connection and whether the operation finished before continuing.';
  if (/standard BASIC|BASIC (?:at )?READY|stock BASIC/i.test(text))
    return 'The C64 is not ready for this task. Save your work, finish any running program and return to the BASIC READY screen.';
  if (/unsupported|not supported|not available.*firmware/i.test(text) && /firmware|version|device/i.test(text))
    return 'This C64U does not offer the requested option. Check the available choices in Settings.';
  if (/cancelled|canceled/i.test(text))
    return 'The operation was cancelled. Check what finished before making further changes.';
  if (/^Line \d+\b/.test(text) && area === 'basic')
    return text.match(/^Line \d+/)[0] + ' could not be used. Check the line number, length and spelling of the BASIC commands.';
  if (/^Select a \.(d64|crt) file up to 1 MB\.$/i.test(text)) return 'A compatible file is required. ' + text;
  if (/CSV/i.test(text) && area === 'audio')
    return 'Manager could not use the results file. Check that it is a complete CSV export from the same test.';
  return guidance[area] || guidance.general;
}

function node(tag, text) {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  return item;
}

export function technicalDetails(raw) {
  const box = node('details');
  box.className = 'manager-technical';
  box.append(node('summary', 'Technical Details'), node('pre', String(raw)));
  return box;
}

export function recoveryContent(raw, numbers=[], interrupted=true) {
  const body = node('div');
  body.className = 'drive-status-help';
  const steps = node('ol');
  const instructions=[...driveRecovery.steps];
  if (numbers.length===1) instructions[3]='Is the physical drive set to Drive '+numbers[0]+', as assigned in Manager?';
  for (const text of instructions) steps.append(node('li', text));
  body.append(node('p', interrupted ? driveRecovery.explanation : 'Manager cannot reach the assigned drive. Check the connection before continuing.'), node('strong', 'What should I do?'),
    steps, node('p', interrupted ? driveRecovery.reminder : 'Try Again refreshes the drive list without reading or writing a disk.'), technicalDetails(raw));
  return body;
}

const topics = {
  connection:'connect to C64U', settings:'open or update settings', backup:'verify the backup',
  profile:'use this profile', drive:'access the drive', media:'finish the disk operation',
  cartridge:'read the cartridge', transfer:'finish the transfer', file:'complete the file operation',
  printing:'complete the print request', folder:'open the folder', preview:'show the preview',
  audio:'finish the audio task', test:'finish the test', basic:'complete the BASIC task',
  search:'finish searching', remote:'connect to the remote display', rom:'use this ROM'
};

export function presentProblem(target, raw, area, explanation, retry) {
  target.replaceChildren();
  if (!raw) return;
  const text = explanation || explainProblem(raw, area);
  const recoverable = area==='connection' || /unavailable|not available|not present|busy|already in progress|not detected|not ready|write.protect|cancelled|unreachable/i.test(raw);
  const body=node('div');
  body.className='problem-help';
  body.append(node('p',text));
  if (area==='connection') {
    const steps=node('ol');
    for (const step of ['Check that the C64U is switched on.', 'Make sure the local PC and the C64U are on the same network.', 'Compare the address in Settings with the address shown on the C64U.'])
      steps.append(node('li',step));
    body.append(steps);
  }
  if (text !== raw) body.append(technicalDetails(raw));
  // Keep instructions visible inside existing dialogs and for safety notices.
  if (target.closest('dialog') || explanation || /restore|recovery|incomplete|may be|before|cancel|paused|previous|finished|locked/i.test(text)) {
    target.append(body);
    return;
  }
  const box=node('details');
  box.className='problem-notice';
  box.dataset.level=recoverable?'warning':'error';
  const summary=node('summary',area==='drive'?driveRecovery.title:'Unable to '+(topics[area] || 'complete this task')+'. Click here for more info.');
  const actions=node('div');
  const action=(label,fn)=>{
    const button=node('button',label);
    button.className='ui-action-button';
    button.type='button';
    button.onclick=fn;
    actions.append(button);
  };
  if (retry) action('Try Again',async event=>{
    const button=event.currentTarget;
    button.disabled=true;
    try { await retry(); } finally { button.disabled=false; }
  });
  action('Close',()=>{box.open=false;summary.focus();});
  body.append(actions);
  box.append(summary,body);
  target.append(box);
}
