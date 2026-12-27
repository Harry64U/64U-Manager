// SPDX-License-Identifier: GPL-2.0-or-later
export const isRemote = id => typeof id === 'string' && id.startsWith('remote:');
const ports = {ftps:21,sftp:22,ftp:21};

export async function remoteRequest(action,args={},file) {
  const headers={'X-C64UE-Request':'1'};
  if (file) headers['X-Remote-File']=encodeURIComponent(JSON.stringify(args));
  else headers['Content-Type']='application/json';
  const response=await fetch('api/remote-'+action,{method:'POST',headers,body:file || JSON.stringify(args)});
  const name=response.headers.get('Content-Disposition');
  if (response.ok && name) return {name:decodeURIComponent(name.split("''")[1]),data:await response.blob()};
  if (!response.headers.get('Content-Type')?.includes('application/json')) throw Error('Remote locations require the updated Manager service.');
  const result=await response.json();
  if (result.error) throw Error(result.error);
  return result.value;
}

export async function remoteOperation(action,args,progress,signal,file) {
  const token=crypto.randomUUID();
  let finished=false;
  async function poll() {
    while (!finished) {
      await new Promise(resolve=>setTimeout(resolve,250));
      if (finished) return;
      try {
        const state=await remoteRequest(signal?.aborted?'cancel':'status',{token});
        if (!finished && state && action!=='search-tree') progress?.(...state);
      } catch { /* The operation response is authoritative. */ }
    }
  }
  signal?.throwIfAborted();
  if (progress || signal) void poll();
  try {
    const result=await remoteRequest(action,{...args,token},file);
    if (action==='search-tree') for (const batch of result) progress(...batch);
    return result;
  } finally { finished=true; }
}

function button(name,click) {
  const el=document.createElement('button');
  el.type='button';
  el.className='ui-action-button';
  el.textContent=name;
  el.onclick=click;
  return el;
}

export async function locationsDialog(dialog,update,open,current) {
  let state=await remoteRequest('profiles');
  function field(host,label,key,value='',type='text') {
    const row=document.createElement('label');
    row.textContent=label;
    const input=document.createElement(type==='select'?'select':'input');
    if (type!=='select') input.type=type;
    input.autocomplete='off';
    input.value=value;
    input.id='remote-'+key;
    row.append(input);
    host.append(row);
    return input;
  }
  const container=()=>{
    const box=document.createElement('div');
    box.className='remote-fields';
    return box;
  };
  const error=document.createElement('p');
  error.setAttribute('role','status');
  error.className='remote-response';
  const show=(title,fields,accept,note)=>dialog.show({title,fields:[fields,error],note,accept,footerActions:true});
  const byName=new Intl.Collator(undefined,{sensitivity:'accent'});
  function sync(edited) {
    // Both selectors consume this order, before adding protocol labels.
    state.items.sort((a,b)=>byName.compare(a.name,b.name));
    update(state.items.filter(item=>item.ready),edited);
  }
  async function vault() {
    while (state.locked) {
      const box=container();
      const phrase=field(box,'Passphrase','phrase','','password');
      const repeat=state.exists?null:field(box,'Repeat passphrase','repeat','','password');
      if (!await show('Remote Locations',box,state.exists?'Unlock':'Create',
          state.exists?'Unlock your saved connections.':'Choose at least 12 characters to protect saved connections. Keep this passphrase safe. Manager cannot recover it.')) return;
      try {
        if (repeat && repeat.value!==phrase.value) throw Error('The passphrases do not match.');
        state=await remoteRequest('unlock',{phrase:phrase.value});
        error.textContent='';
      } catch(e) {error.textContent=e.message;}
    }
    sync();
  }
  sync();
  async function edit(item={}) {
    const box=container();
    const name=field(box,'Connection name','name',item.name);
    const protocol=field(box,'Protocol','protocol','','select');
    for (const [id,title] of Object.entries({ftps:'FTPS · Explicit TLS',sftp:'SFTP · SSH',ftp:'FTP · Unencrypted'}))
      protocol.add(new Option(title,id));
    protocol.value=item.protocol || 'ftps';
    const host=field(box,'Server address','host',item.host);
    const port=field(box,'Port','port',item.port || 21,'number');
    const login=field(box,'Sign in','login','','select');
    login.add(new Option(state.locked?'Ask when connecting':'Save in encrypted vault','user'));
    login.add(new Option('Anonymous','anonymous'));
    if (state.locked) login.add(new Option('Save in system password store','system'));
    if (item.system) login.value='system';
    if (item.protocol!=='sftp' && item.user?.toLowerCase()==='anonymous') login.value='anonymous';
    const user=field(box,'Username','user',login.value==='anonymous'?'':item.user);
    const password=field(box,'Password','password','','password');
    password.placeholder=item.id?'Blank keeps saved password':'Enter a password';
    const folder=field(box,'Starting folder','folder',item.folder || '/');
    const fingerprint=field(box,'SSH fingerprint','fingerprint',item.fingerprint);
    const hint=document.createElement('p');
    box.append(hint);
    const describe=()=>{
      login.options[1].disabled=protocol.value==='sftp';
      if (protocol.value==='sftp' && login.value==='anonymous') login.value='user';
      const guest=login.value==='anonymous';
      user.parentElement.hidden=password.parentElement.hidden=guest;
      if (state.locked) password.placeholder=login.value==='user'?'Only used by Test Connection':
        item.system?'Blank keeps saved password':'Enter password to save';
      fingerprint.parentElement.hidden=protocol.value!=='sftp';
      hint.textContent={ftp:'FTP sends passwords and files without encryption. Use only on a trusted network.',
        ftps:'Manager checks the server certificate and encrypts files and sign-in details.',
        sftp:'Ask the server owner for the SHA256: fingerprint. Manager checks it before signing in.'}[protocol.value];
    };
    login.onchange=describe;
    protocol.onchange=()=>{port.value=ports[protocol.value];describe();};
    describe();
    const data=()=>({id:item.id,vault:!state.locked,profile:{name:name.value,protocol:protocol.value,host:host.value,
      port:Number(port.value),user:login.value==='anonymous'?'anonymous':user.value,
      password:login.value==='anonymous'?'':password.value,folder:folder.value,
      system:state.locked && login.value==='system',
      fingerprint:protocol.value==='sftp'?fingerprint.value:''}});
    const test=button('Test Connection',async()=>{
      test.disabled=true;
      dialog.accept.disabled=true;
      error.textContent='Checking the starting folder…';
      try {
        await remoteRequest('test',data());
        error.textContent='Connected. Manager could read the starting folder.';
      } catch(e) {error.textContent=e.message;}
      finally {
        test.disabled=false;
        if (box.isConnected) dialog.accept.disabled=false;
      }
    });
    box.append(test);
    box.oninput=()=>{error.textContent='';};
    while (await show(item.id?'Edit Remote Location':'Add Remote Location',box,'Save')) {
      try {
        const args=data();
        if (state.locked && !args.profile.system) args.profile.password='';
        state=await remoteRequest('save',args);
        sync(state.sameConnection ? undefined : item.id);
        if (!current) current=state.items[0]?.id;
        break;
      } catch(e) {error.textContent=e.message;}
    }
    password.value='';
  }
  for (;;) {
    const box=container();
    const select=field(box,'Saved connection','location','','select');
    for (const item of state.items) select.add(new Option(item.name+' · '+item.protocol.toUpperCase(),item.id));
    if (state.items.some(i=>i.id===current)) select.value=current;
    const tools=document.createElement('div');
    tools.className='remote-tools';
    box.append(tools);
    let choice;
    const vaultAction=state.exists?'Unlock':'Create Vault';
    const actions=['Add','Edit','Remove'];
    if (state.locked) actions.push(vaultAction);
    if (!state.locked || state.items.some(i=>i.ready && (i.protocol==='sftp' || i.user.toLowerCase()!=='anonymous'))) actions.push('Lock');
    for (const label of [...actions,'Help']) {
      const action=button(label,()=>{choice=label;dialog.dialog.close('cancel');});
      action.disabled=!state.items.length && ['Edit','Remove'].includes(label);
      tools.append(action);
    }
    error.textContent='';
    const connect=await dialog.show({title:'Remote Locations',note:state.locked?
      'Choose Add to save a location. A separate encrypted vault is optional.':
      'Encrypted vault open. Lock to return to the regular list.',
      fields:[box],accept:'Connect',acceptDisabled:!state.items.length,footerActions:true});
    current=select.value;
    if (connect) {
      const item=state.items.find(i=>i.id===current);
      if (state.locked && (item.protocol==='sftp' || item.user.toLowerCase()!=='anonymous')) {
        const form=container();
        const password=field(form,'Password','login-password','','password');
        if (!item.system && !await show('Connect to '+item.name,form,'Connect',
            item.user+' at '+item.host+'. Manager keeps the password in memory until Lock or service restart.'+
            (item.protocol==='ftp'?' FTP sends it without encryption.':''))) continue;
        try {
          state=await remoteRequest('sign-in',{id:current,vault:false,password:password.value,identity:item.identity});
          sync();
        } catch(e) {
          await dialog.show({title:'Cannot sign in',note:e.message,accept:'Close',dismissOnly:true});
          continue;
        } finally {password.value='';}
      }
      return open(current);
    }
    if (choice===vaultAction) {await vault();current=null;continue;}
    if (!choice) return;
    if (choice==='Lock') {state=await remoteRequest('lock');sync();return;}
    if (choice==='Help') {
      await dialog.show({title:'Remote Locations',note:'Choose Add. Select FTP and Anonymous for a public server. For private servers, choose Ask when connecting or save in the system password store. Use Lock to forget session passwords. Create Vault is optional and keeps a separate encrypted list. Use Upload Files, File → Download to PC or Copy File. Refresh reconnects. See Help → File Manager for examples.',accept:'Close',dismissOnly:true,panelChrome:true});
    } else if (choice==='Remove') {
      if (await dialog.show({title:'Remove saved connection?',note:'Remove '+select.selectedOptions[0].text+' from Manager? Files on the server will stay in place.',destructive:true,accept:'Remove'})) {
        const index=select.selectedIndex;
        state=await remoteRequest('remove-profile',{id:current});
        sync();
        current=(state.items[index] ?? state.items.at(-1))?.id;
      }
    } else await edit(choice==='Add'?{}:state.items.find(i=>i.id===current));
  }
}
