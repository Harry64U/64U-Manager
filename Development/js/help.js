// SPDX-License-Identifier: GPL-2.0-or-later
import {settingTopic,topicLink} from './setting-help.js';
import {formatSettingValue} from './model.js';
import {manualSections} from './help-manual.js';
import {illustrations} from './illustrations.js';
const connections = {
  Computer:'M4 4h32v21H4zM20 25v5m-8 0h16',
  Router:'M4 16h32v12H4zM8 16V4m24 12V4M9 22h2m5 0h2m5 0h2',
  C64U:'M6 6h28l4 22H2zM9 12h22M8 17h24M8 21h24m-18 4h12',
  IEC:'M8 18h24M4 13h6v10H4zm26 0h6v10h-6zM1 16h3m-3 4h3m32-4h3m-3 4h3',
  '1541':'M2 6h36v22H2zM6 13h28v5H6zM8 23h3m16-4v5',
  Gamepad:'M9 9h22q4 0 6 15t-12-2H15Q1 35 3 24T9 9zM8 16h8m-4-4v8m13-2h1m3-4h1',
  Manager:'M3 4h34v26H3zM3 11h34m-24 0v19m5-13h12m-12 6h8',
  Storage:'M3 8h13l4 4h17v16H3zM3 15h34',
};
function deviceIcon(device) {
  const ns = 'http://www.w3.org/2000/svg';
  const icon = document.createElementNS(ns,'svg');
  const path = document.createElementNS(ns,'path');
  icon.setAttribute('viewBox','0 0 40 34');
  icon.setAttribute('aria-hidden','true');
  path.setAttribute('d',connections[device] || (device === 'Controller' ? connections.Gamepad : connections.Manager));
  icon.append(path);
  return icon;
}

// The source is bundled with the app. The screenshot itself is never redrawn.
function visualGuide(items) {
  const guide = document.createElement('div');
  guide.className = 'manual-lessons';
  for (const [index, lesson] of items.entries()) {
    const {title,steps,nodes,crop,image,aside,warning} = lesson;
    const topic = document.createElement('details');
    topic.className = 'manual-topic';
    topic.open = index === 0;
    const label = document.createElement('summary');
    label.textContent = title;
    topic.append(label);
    const content = document.createElement('div');
    const figure = document.createElement('figure');
    figure.className = 'manual-figure';
    if (nodes) {
      figure.classList.add('manual-wiring');
      nodes.forEach((part,i) => {
        const box = document.createElement('span');
        const [device,port] = part.split(' / ');
        const strong = document.createElement('strong');
        strong.textContent = (i+1)+' · '+device;
        box.append(deviceIcon(device),strong,port);
        figure.append(box);
      });
    } else {
      const [x,y,w,h] = crop;
      const frame = document.createElement('div');
      frame.className = 'manual-shot';
      frame.style.maxWidth = w+'px';
      frame.style.aspectRatio = w+'/'+h;
      const link = document.createElement('a');
      link.href = 'manual/'+image+'.png';
      link.target = '_blank';
      link.rel = 'noopener';
      link.title = 'Open full screenshot in a new tab';
      const pic = document.createElement('img');
      pic.loading = 'lazy';
      pic.alt = title+' — demonstration screenshot, open full view';
      pic.src = link.href;
      pic.style.width = 160000/w+'%';
      pic.style.left = -100*x/w+'%';
      pic.style.top = -100*y/h+'%';
      link.append(pic);
      frame.append(link);
      steps.forEach(([row],i) => {
        const tag = document.createElement('span');
        tag.style.top = 100*(row-y)/h+'%';
        tag.textContent = i+1;
        tag.setAttribute('aria-hidden','true');
        frame.append(tag);
      });
      const caption = document.createElement('figcaption');
      caption.textContent = (image==='filter' ? 'Measured UltiSID 1 · 8580 Lo' : 'Demonstration data')+' · Select the picture for the full screen';
      figure.append(frame,caption);
    }
    const list = document.createElement('ol');
    for (const [,step] of steps) {
      const line = document.createElement('li');
      line.textContent = step;
      list.append(line);
    }
    content.append(figure,list);
    if (aside) {
      const note = document.createElement('p');
      note.className = warning ? 'manual-caution' : 'manual-check';
      note.textContent = aside;
      content.append(note);
    }
    topic.append(content);
    guide.append(topic);
  }
  return guide;
}

export function bindHelpManual(page) {
  const search = page.querySelector('#help-search');
  const status = page.querySelector('#help-search-status');
  const contents = page.querySelector('#help-contents');
  const sections = page.querySelector('#help-sections');
  let openBeforeSearch;

  const entries = manualSections.map(({id, title, html}, index) => {
    const section = document.createElement('details');
    section.className = 'drive-card ui-help-section';
    section.id = 'manual-' + id;
    const summary = document.createElement('summary');
    summary.className = 'ui-help-summary';
    summary.textContent = title;
    const body = document.createElement('div');
    body.className = 'ui-panel-content ui-help-copy';
    body.innerHTML = html;
    indexReference(body,id);
    if (illustrations[id]) {
      const reference = document.createElement("details");
      const label = document.createElement("summary");
      label.textContent = "Detailed instructions and technical reference";
      const copy = document.createElement("div");
      copy.append(...body.childNodes);
      reference.append(label,copy);
      body.append(visualGuide(illustrations[id]),reference);
    }
    section.append(summary, body);
    sections.append(section);

    const item = document.createElement('li');
    const link = document.createElement('a');
    item.value = index + 1;
    link.href = '?help=' + section.id;
    link.textContent = title;
    item.append(link);
    if (id==='tutorials') {
      contents.parentElement.prepend(link);
      link.className='ui-help-heading';
    } else contents.append(item);
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      section.open = true;
      summary.focus({preventScroll: true});
      section.scrollIntoView({block: 'start'});
    });
    const topics = [...body.querySelectorAll('details')].map(node => ({
      node, text: node.textContent.toLowerCase()
    }));
    return {section, item:id==='tutorials'?link:item, topics, text: (title + ' ' + body.textContent).toLowerCase()};
  });

  const disclosures = [...sections.querySelectorAll('details')];
  search.addEventListener('input', () => {
    const terms = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (terms.length && !openBeforeSearch) openBeforeSearch = disclosures.map(node => node.open);
    let matches = 0;
    entries.forEach(({section, item, text, topics}) => {
      const visible = terms.every(term => text.includes(term));
      section.hidden = item.hidden = !visible;
      if (terms.length) {
        section.open = visible;
        // Different words may occur in separate topics. Parent text includes
        // descendants, so every path to a matching passage opens as well.
        for (const topic of topics) {
          topic.node.open = visible && terms.some(term => topic.text.includes(term));
        }
      }
      if (visible) matches++;
    });
    if (!terms.length && openBeforeSearch) {
      disclosures.forEach((node, index) => { node.open = openBeforeSearch[index]; });
      openBeforeSearch = undefined;
    }
    status.hidden = !terms.length;
    status.textContent = matches ? `${matches} matching ${matches === 1 ? 'section' : 'sections'}.` : 'No matching sections.';
  });

  function setExpanded(open) {
    for (const node of disclosures) {
      if (!node.closest('[hidden]')) node.open = open;
    }
  }
  page.querySelector('#help-expand').addEventListener('click', () => setExpanded(true));
  page.querySelector('#help-collapse').addEventListener('click', () => setExpanded(false));
}

// Resolve individual entries within the same manual that supplies the PDF.
function indexReference(body,id) {
  if (id==='settings') {
    for (const list of body.querySelectorAll('details > dl')) {
      const category=list.previousElementSibling?.textContent;
      if (!category || !list.querySelector('[data-setting]')) continue;
      const fields=document.createElement('div');
      for (const term of list.querySelectorAll('dt')) {
        const topic=document.createElement('details');
        topic.id=settingTopic(category,term.textContent);
        topic.dataset.category=category;
        const heading=document.createElement('summary');
        heading.textContent=term.textContent;
        const text=document.createElement('div');
        text.append(...term.nextElementSibling.childNodes);
        topic.append(heading,text);
        fields.append(topic);
      }
      list.replaceWith(fields);
    }
  }
  for (const frame of body.querySelectorAll('[data-lesson]')) {
    const lesson=Object.values(illustrations).flat().find(l=>l.title===frame.dataset.lesson);
    if (lesson) frame.replaceWith(visualGuide([lesson]));
  }
  for (const topic of body.querySelectorAll('details[id]')) {
    const link=topicLink(topic.id,'Open this topic separately');
    topic.append(link);
  }
}

function reviewContext(topic,body) {
  const name=location.hash.slice(1);
  if (!/^review-[a-f0-9-]{36}$/.test(name) || !globalThis.BroadcastChannel) return;
  const channel=new BroadcastChannel(name);
  const timer=setTimeout(()=>channel.close(),3000);
  channel.onmessage=({data})=>{
    if (data?.topic!==topic.id) return;
    clearTimeout(timer);
    channel.close();
    const panel=document.createElement('div');
    panel.className='manual-check';
    const heading=document.createElement('strong');
    heading.textContent=data.profile+' · '+(data.proposal==null?'Keep current':formatSettingValue(topic.querySelector('summary').textContent,data.proposal));
    const reason=document.createElement('p');
    reason.textContent=[data.reason,data.benefit,data.scope].filter(Boolean).join(' ');
    panel.append(heading,reason);
    body.prepend(panel);
  };
  channel.postMessage(topic.id);
}

// A Help tab must never initialize Manager, start polling or control hardware.
export function openManual(id) {
  const page=document.getElementById('help-page');
  const main=document.querySelector('main');
  main.replaceChildren(page);
  document.body.replaceChildren(document.querySelector('body > svg'),main);
  document.body.classList.add('manual-reader');
  page.hidden=false;
  bindHelpManual(page);
  if (id==='manual') return;
  const topic=document.getElementById(id);
  if (!topic || !page.contains(topic) || !topic.matches('details')) return;
  const heading=topic.querySelector('summary').textContent;
  document.title=heading+' · 64U Manager Help';
  const card=document.createElement('article');
  card.className='drive-card';
  const body=document.createElement('div');
  body.className='ui-panel-content ui-help-copy';
  const title=document.createElement('h2');
  title.className='ui-help-heading';
  title.textContent=heading;
  const back=topicLink('manual','Search the full manual');
  back.target='_self';
  const nav=document.createElement('p');
  nav.append(back);
  if (topic.dataset.category) nav.append(' · '+topic.dataset.category+' · Firmware 1.2.1');
  const content=topic.querySelector(':scope > div');
  if (content) body.append(...content.childNodes);
  if (topic.dataset.category) reviewContext(topic,body);
  body.prepend(nav,title);
  card.append(body);
  page.replaceChildren(page.querySelector('header'),card);
}
