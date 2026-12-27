// SPDX-License-Identifier: GPL-2.0-or-later
// Use the category too: both drives, both mixers and both networks share field names.
export function settingTopic(category,key) {
  return 'setting-'+[category,key].map(part=>part.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')).join('--');
}

export function topicLink(id,text) {
  const link=document.createElement('a');
  link.href='?help='+encodeURIComponent(id);
  link.textContent=text;
  link.target='_blank';
  link.rel='noopener noreferrer';
  return link;
}

export function settingHelpLink(category,key) {
  const link=topicLink(settingTopic(category,key),key);
  link.title='Open Help for '+key+' in a new tab';
  return link;
}

// Context is available only while the originating review is open. Never put
// machine values, credentials, tokens or review contents in a URL or storage.
export function reviewHelp(panel) {
  let channel;
  const tips=new Map();
  panel.addEventListener('close',()=>{
    channel?.close();
    channel=undefined;
    tips.clear();
  });
  return (row,profile)=>{
    const link=settingHelpLink(row.category,row.key);
    if (!globalThis.BroadcastChannel || !globalThis.crypto?.randomUUID) return link;
    if (!channel) {
      channel=new BroadcastChannel('review-'+crypto.randomUUID());
      channel.onmessage=({data})=>{
        if (panel.open && tips.has(data)) channel.postMessage(tips.get(data));
      };
    }
    const topic=settingTopic(row.category,row.key);
    tips.set(topic,{topic,profile,proposal:row.proposed,reason:row.why,benefit:row.benefit,scope:row.scope});
    link.href+='#'+channel.name;
    return link;
  };
}
