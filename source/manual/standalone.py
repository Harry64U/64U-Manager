# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the private, self-contained browser manual from the shipping Help sources."""
import base64, json, re, shutil, sys
from pathlib import Path
from html import escape
from bs4 import BeautifulSoup

app=Path(__file__).resolve().parents[2]/'Development'
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
version='1.1.2'
name=f'64U-Manager-{version}-Illustrated-User-Manual'
pdf=app/'manual'/(name+'.pdf')
shutil.copyfile(pdf,out/pdf.name)
def encode(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')
sections=re.findall(r"id: '([^']+)',\s+title: '([^']+)',\s+html: `(.*?)`",(app/'js/help-manual.js').read_text(),re.S)
lessons=json.loads((app/'js/illustrations.js').read_text().split(' = ',1)[1].strip()[:-1])
all_lessons={l['title']:l for ls in lessons.values() for l in ls}
images={}
def picture(path):
    if path not in images:
        mime='svg+xml' if path.endswith('.svg') else 'png'
        images[path]='data:image/'+mime+';base64,'+encode(app/path)
    return path
def crop(key,rect,alt):
    x,y,w,h=rect
    return f'<div class="photo" style="aspect-ratio:{w}/{h};max-width:{w}px"><img data-file="{picture("manual/"+key+".png")}" alt="{escape(alt)}" style="width:{160000/w}%;left:{-100*x/w}%;top:{-100*y/h}%"></div>'
def lesson(item):
    if 'nodes' in item:
        pic='<div class="route">'+' → '.join(escape(x) for x in item['nodes'])+'</div>'
    else:
        pic=crop(item['image'],item['crop'],item['title'])
        pic+='<small>'+('Measured UltiSID 1 · 8580 Lo' if item['image']=='filter' else 'Demonstration data')+' · Select to enlarge</small>'
    steps=''.join('<li>'+escape(v)+'</li>' for _,v in item['steps'])
    return pic+'<ol>'+steps+'</ol>'+('<aside>'+escape(item['aside'])+'</aside>' if item.get('aside') else '')
chapters=[]
toc=[]
tour=[]
for i,(key,title,raw) in enumerate(sections,1):
    soup=BeautifulSoup(raw,'html.parser')
    if key=='tutorials':
        for n,project in enumerate(soup.select('details[id]')[:10],1):
            item=all_lessons[project.select_one('[data-lesson]')['data-lesson']]
            src,bounds=item['image'],item['crop']
            if n==1:src,bounds='filter',[267,170,1293,436]
            if n==2:bounds=[418,122,764,540]
            if n==10:src,bounds='sid',[269,150,1294,347]
            tour.append(f'<a href="#{project["id"]}">'+crop(src,bounds,project.summary.get_text())+f'<b>{n:02}　{project.summary.get_text()}</b></a>')
    for p in soup.select('[data-lesson]'):
        p.replace_with(BeautifulSoup(lesson(all_lessons[p['data-lesson']]),'html.parser'))
    for dt in soup.select('dt'):
        dd=dt.find_next_sibling('dd')
        setting=dd and dd.select_one('[data-setting]')
        if setting:
            dt['id']=setting['data-setting']
            link=soup.new_tag('a',href='#'+dt['id'])
            link.string=dt.get_text()
            dt.clear();dt.append(link)
    for tag in soup.select('a[href^="?help="]'):tag['href']='#'+tag['href'][6:]
    for a in soup.select('.technical-plate'):
        img=a.img.extract()
        img['data-file']=picture(img.attrs.pop('src'))
        a.replace_with(img)
    body=''.join('<details><summary>'+escape(l['title'])+'</summary>'+lesson(l)+'</details>' for l in lessons.get(key,[]))
    toc.append(f'<a href="#manual-{key}">{i:02}　{escape(title)}</a>')
    chapters.append(f'<section id="manual-{key}"><small>64U MANAGER　 /　 {i:02}</small><h2>{escape(title)}</h2>'+body+str(soup)+'<a href="#contents">↑ Contents</a></section>')
css="""
*{box-sizing:border-box}body{margin:0;background:#101e34;color:#edf5ff;font:17px/1.6 system-ui,sans-serif}
main,header{max-width:1040px;margin:auto;padding:0 4%}header{padding-top:2rem}h1{font-size:clamp(2rem,5vw,4rem);line-height:1.05;margin:.4em 0}
h2,h3,dt,summary{line-height:1.35}h2{font-size:1.9rem;margin:.4em 0 1em}h3{margin-top:1.6em}
a,small{color:#70eddb}nav{background:#101e34;padding:12px 4%;display:flex;align-items:center;gap:20px;flex-wrap:wrap;border-bottom:1px solid #39546e;border-top:4px solid #57e1c9}
input,button{font:inherit;border-radius:6px;padding:.35em .7em;background:#071529;color:white;border:1px solid #9eb3cf;max-width:100%}
button,summary{cursor:pointer}section{background:#fff;color:#182942;border-radius:12px;border-top:5px solid #57e1c9;margin:2rem auto;padding:4%;overflow-wrap:anywhere}
section a,section small,section summary{color:#174ca0}
details{border-top:1px solid #c3d0de;padding:12px 0}summary,dt{font-weight:700}details[open]{margin-bottom:1em}
li+li{margin-top:.5em}dt{margin-top:2rem}dd{margin:0}aside,.route{padding:14px;background:#e6f1fc;margin:1em 0}
table{width:100%;border-collapse:collapse;font-size:.94em}td,th{padding:.5em;text-align:left;border-bottom:1px solid #c3d0de}th{background:#163453;color:white}tr:nth-child(even){background:#f0f5fa}
pre{white-space:pre-wrap}img{max-width:100%}img[data-file]{cursor:zoom-in}.photo{position:relative;overflow:hidden;margin:1.2em auto .4em}.photo img{position:absolute;max-width:none}
#tour,#contents{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:14px}
#tour a{padding:16px;background:#203753;text-decoration:none;border-radius:10px}#tour .photo{max-height:148px;margin:0 auto 12px}
#tour img{cursor:pointer}#tour a:hover{outline:2px solid #57e1c9}
dialog{max-width:98vw;max-height:96vh;background:#101e34;border:0}dialog::backdrop{background:#000b}dialog button{position:sticky;top:0}dialog img{display:block}
#results a{display:block}#results{max-height:42vh;overflow:auto}
"""
script=r"""
const $=id=>document.getElementById(id);
for(const img of document.querySelectorAll('img[data-file]')){
 img.src=files[img.dataset.file];
 if(!img.closest('a')){
  img.tabIndex=0;img.role='button';
  img.onclick=()=>{ $('zoom').src=img.src;$('zoom').alt=img.alt;$('lightbox').showModal() };
  img.onkeydown=e=>{if(e.key==='Enter')img.click()};
 }
}
function jump(){
 const node=$(location.hash.slice(1));if(!node)return;
 for(let p=node;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
 node.scrollIntoView({block:'start'});
}
window.addEventListener('hashchange',jump);window.addEventListener('load',jump);
const index=[...document.querySelectorAll('section,section details,dt[id]')].map(node=>{
 if(!node.id)node.id='topic-'+Array.prototype.indexOf.call(document.querySelectorAll('details'),node);
 const field=node.tagName==='DT';
 const title=field?node.closest('details').querySelector('summary').textContent+' / '+node.textContent:node.querySelector('summary,h2').textContent;
 return [node.id,title,(node.textContent+(field?node.nextElementSibling.textContent:'')).toLowerCase()];
});
$('search').oninput=e=>{
 const terms=e.target.value.toLowerCase().trim().split(/\s+/);$('results').replaceChildren();if(!terms[0])return;
 for(const [key,title,txt] of index)if(terms.every(t=>txt.includes(t))){
  const a=document.createElement('a');a.href='#'+key;a.textContent=title;a.onclick=()=>setTimeout(jump);$('results').append(a);
 }
 if(!$('results').children.length)$('results').textContent='No matches. Try a shorter search.';
};
let pdfLink;
function pdfURL(){
 return pdfLink ||= URL.createObjectURL(new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}));
}
$('viewpdf').onclick=()=>window.open(pdfURL(),'_blank','noopener');
$('download').onclick=()=>{
 const a=document.createElement('a');a.download=pdfName;a.href=pdfURL();a.click();
};
"""
doc=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>64U Manager {version} · Illustrated User Manual</title><style>{css}</style>
<nav><a href="#tour">Projects</a><a href="#contents">Contents</a><button id="viewpdf">View PDF</button><button id="download">Download PDF</button><input id="search" type="search" aria-label="Search the manual" placeholder="Search the manual"></nav>
<main><div id="results" aria-live="polite"></div><header><small>64U MANAGER　 /　 VERSION {version}　 /　 C64U FIRMWARE 1.2.1</small>
<h1>Illustrated User Manual</h1>Management Suite for the Commodore 64 Ultimate.<p><strong style="color:#70eddb">Free and Open Source</strong>　 ·　 Linux · Windows · macOS (Experimental)</p><p>Physical testing on Intel and Apple Silicon Macs is pending.</p></header>
<h2>Getting the Most Out of Your C64U</h2><p>Choose a project to begin. The pictures use demonstration inputs and devices. The filter graph shows measured UltiSID data. The remote picture is a simulated stream from a 6502 program.</p>
<div id="tour">{''.join(tour)}</div><h2>Contents</h2><div id="contents">{''.join(toc)}</div>
{''.join(chapters)}<p>All illustrations and instructions are available offline. External source references require a connection.</p></main>
<dialog id="lightbox"><form method="dialog"><button>Close</button></form><img id="zoom" alt=""></dialog>
<script>const files={json.dumps(images)},pdfName={json.dumps(pdf.name)},pdf="{encode(pdf)}";{script}</script></html>"""
soup=BeautifulSoup(doc.split('<script>')[0],'html.parser')
ids=[n['id'] for n in soup.select('[id]')]
assert len(set(ids))==len(ids)
assert all(a['href'][1:] in ids for a in soup.select('a[href^="#"]'))
assert len(soup.select('dt[id]'))==213
(out/(name+'.html')).write_text(doc)
(out/'index.html').write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>64U Manager · Illustrated manual</title><style>{css}</style><main><header><small>64U MANAGER　 /　 VERSION {version}　 /　 FIRMWARE 1.2.1</small>
<h1>Illustrated User Manual</h1>Management Suite for the Commodore 64 Ultimate.<p><strong style="color:#70eddb">Free and Open Source</strong>　 ·　 Linux · Windows · macOS (Experimental)</p><p>Physical testing on Intel and Apple Silicon Macs is pending.</p></header>
<h2>Choose your edition</h2><p><a href="{name}.html">Read in your browser</a> · <a href="{pdf.name}">View PDF</a> · <a download href="{pdf.name}">Download PDF</a></p>
<p>Both editions work offline. The browser edition includes a downloadable PDF.</p></main></html>''')
print(len(doc),len(images),len(ids))
