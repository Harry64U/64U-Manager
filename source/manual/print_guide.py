# SPDX-License-Identifier: GPL-2.0-or-later
"""Typeset the offline edition from the same illustrated lessons and detailed Help."""
from controller_figures import plates,svg
from reportlab.graphics import renderPDF
import json, re, hashlib, math
from pathlib import Path
from bs4 import BeautifulSoup
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit, ImageReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
root=Path(__file__).resolve().parents[2]
app=root/'Development'
img=app/'manual'
out=img/'64U-Manager-1.1.2-Illustrated-User-Manual.pdf'
pages=[r for group in json.loads((app/'js/illustrations.js').read_text().split(' = ',1)[1].strip()[:-1]).values() for r in group]
source=(app/'js/help-manual.js').read_text()
refs=re.findall(r"id: '([^']+)',\s+title: '([^']+)',\s+html: `(.*?)`",source,re.S)
assert len(refs)==19 and refs[-1][0]=='tutorials'
for name,face in [('R','Sans'),('B','Sans-Bold'),('M','SansMono')]:
    fm.registerFont(TTFont(name,'/usr/share/fonts/truetype/dejavu/DejaVu'+face+'.ttf'))
drawings=plates()
for key,d in drawings.items():
    (app/'icons'/(key+'.svg')).write_text(svg(d))
projects=BeautifulSoup(refs[-1][2],'html.parser').select('details[id]')[:10]
navy='#101E34';ink='#182942';blue='#174CA0';mint='#57E1C9';muted='#475E79';line='#CBD9E8';paper='#F5F8FC';white='#FFFFFF';amber='#834100'
c=Canvas(str(out),pagesize=letter,pageCompression=1,invariant=1)
c.setTitle('64U Manager 1.1.2 | Illustrated User Manual')
c.setAuthor('64U Manager')
c.setKeywords('Management Suite for the Commodore 64 Ultimate.')
c.setSubject('Offline illustrated guide and detailed reference • Demonstration data')
def box(x,y,w,h,col,r=0):
    c.setFillColor(HexColor(col));c.roundRect(x,792-y-h,w,h,r,fill=1,stroke=0)
def text(x,y,s,z=11,f='R',col=ink,end=False,center=False):
    c.setFont(f,z);c.setFillColor(HexColor(col))
    ww=fm.stringWidth(s,f,z)
    if end:x-=ww
    if center:x-=ww/2
    assert x>=-0.1 and x+ww<612.1,(x,ww,s)
    c.drawString(x,792-y,s)
def link(x,y,w,h,dest):
    c.linkRect('',dest,(x,792-y-h,x+w,792-y),relative=0,thickness=0)
def pin(x,y,n,r=10,col=blue):
    c.setFillColor(HexColor(col));c.circle(x,792-y,r,fill=1,stroke=0);text(x,y+r*.34,str(n),r,'B',white,center=True)
def arrow(x,y,w,col=blue):
    box(x,y-1,w-6,2,col)
    p=c.beginPath();p.moveTo(x+w-7,792-y-4);p.lineTo(x+w,792-y);p.lineTo(x+w-7,792-y+4);p.close()
    c.setFillColor(HexColor(col));c.drawPath(p,fill=1,stroke=0)
def wrapped(s,w,z,f='R'):
    result=[]
    for row in simpleSplit(s,f,z,w):
        while fm.stringWidth(row,f,z)>w:
            cut=len(row)
            while fm.stringWidth(row[:cut],f,z)>w:cut-=1
            result.append(row[:cut]);row=row[cut:]
        result.append(row)
    return result
def para(x,y,lines,z=11,lead=16,f='R',col=ink):
    for a in lines:text(x,y,a,z,f,col);y+=lead
    return y
def bookmark(id,title,lvl=0):
    c.bookmarkPage(id);c.addOutlineEntry(title,id,level=lvl,closed=True)
def head(section,title,back='toc',tag='ILLUSTRATED GUIDE',opening=False):
    box(0,0,612,792,white);box(0,0,612,6,blue)
    if opening:
        box(0,0,612,49,navy);box(0,46,612,3,mint)
        text(39,30,section.upper(),11,'B',white)
        text(573,30,'64U MANAGER    /    1.1.2',10,'B',mint,True)
    else:
        text(39,35,'64U MANAGER   /   1.1.2',10,'B',blue)
        text(573,35,tag,9,'B',muted,True)
        box(39,48,534,1,line)
    text(39,75,section.upper(),10,'B',blue)
    z=min(24,528/fm.stringWidth(title,'B',1))
    title_baseline=109
    text(39,title_baseline,title,z,'B')
    box(39,744,534,1,line)
    text(39,766,'‹  Contents',10,'B',blue);link(30,745,103,38,back)
    text(306,766,'Offline edition    /    Linux · Windows · macOS (Experimental)',9,'R',muted,center=True)
    text(573,767,str(c.getPageNumber()).zfill(2),12,'B',blue,True)
    return title_baseline+30
def shot(name,crop,x,y,w):
    l,t,b,h=crop;scale=w/b
    path_png=str(img/(name+'.png'))
    sw,sh=ImageReader(path_png).getSize()
    assert 0<=l<l+b<=sw and 0<=t<t+h<=sh,(name,crop,sw,sh)
    c.saveState();path=c.beginPath();path.rect(x,792-y-h*scale,w,h*scale);c.clipPath(path,stroke=0)
    c.drawImage(path_png,x-l*scale,792-y-(sh-t)*scale,width=sw*scale,height=sh*scale)
    c.restoreState()
def diagram(row,y):
    for i,node in enumerate(row['nodes']):
        x=39+i*186
        box(x,y,162,118,navy,9)
        a,b=node.split(' / ')
        pin(x+22,y+21,i+1,10)
        # Draw the three signal endpoints and a cable or network path.
        if a in ['Gamepad','Controller']:
            box(x+48,y+20,66,36,mint,12)
            box(x+57,y+35,17,5,navy);box(x+63,y+29,5,17,navy)
            box(x+89,y+36,7,7,navy,3);box(x+99,y+30,7,7,navy,3)
        elif a=='IEC':
            box(x+51,y+35,60,5,mint)
            for start in [x+46,x+100]:box(start,y+28,16,19,mint,3)
        elif a=='1541':
            box(x+41,y+18,80,39,mint,4)
            box(x+47,y+32,68,9,navy,2);box(x+51,y+46,8,5,navy)
            box(x+91,y+42,5,11,navy)
        elif a=='C64U':
            box(x+47,y+18,68,39,mint,5)
            box(x+52,y+24,58,26,navy,3)
            for j in range(3):
                for k in range(7):box(x+56+k*7,y+27+j*6,5,4,mint)
            box(x+65,y+45,35,3,mint)
        elif i==1:
            for j in range(3):box(x+57+j*18,y+32,11,8,mint,2)
            box(x+51,y+46,59,2,mint)
        elif i==2:
            box(x+53,y+20,56,33,mint,4);box(x+56,y+23,50,27,navy,2)
            for j in range(5):box(x+61+j*9,y+39,6,4,mint)
            box(x+63,y+30,18,3,mint)
        else:
            box(x+56,y+18,50,32,mint,3);box(x+59,y+21,44,26,navy);box(x+78,y+50,6,6,mint);box(x+65,y+55,32,2,mint)
        text(x+81,y+79,a,13,'B',white,center=True);text(x+81,y+99,b,10,'R',mint,center=True)
        if i<2:arrow(x+165,y+60,18)
def cover():
    bookmark('cover','Cover')
    box(0,0,612,792,navy);box(0,0,612,8,mint)
    text(42,57,'64U MANAGER',16,'B',white);text(570,57,'VERSION  1.1.2',11,'B',mint,True)
    text(42,154,'Illustrated',54,'B',white);text(42,215,'User Manual',54,'B',white)
    text(44,260,'Management Suite for the Commodore 64 Ultimate.',14,'R',mint)
    box(42,306,528,314,'#213855',14)
    def tile(name,x,y,w,h):
        c.drawImage(str(Path(__file__).parent/'cover'/(name+'.png')),x,792-y-h,w,h,preserveAspectRatio=True)
    shot('drives',[261,65,649,160],53,318,265)
    tile('keys',53,392,265,80)
    tile('graph',53,481,265,98)
    tile('meters',326,318,232,66)
    shot('code',[480,78,510,189],326,393,232)
    shot('remote',[417,122,765,540],326,487,135)
    shot('joystick',[398,168,368,350],466,488,94)
    text(54,603,'64U MANAGER    /    DEMONSTRATION SCREENS',9,'B',mint)
    text(42,669,'Free and Open Source',18,'B',mint)
    text(570,669,'Linux · Windows · macOS (Experimental)',12,'R',white,True)
    text(42,705,'Demo inputs and software  •  Measured UltiSID filter sweep  •  Firmware 1.2.1',10,'R',white)
    box(42,730,171,35,mint,8);text(56,752,'Open contents   →',12,'B',navy);link(42,730,171,35,'toc')
    text(558,751,'Explore ten projects  →',11,'B',mint,True)
    link(363,730,206,35,'tour')
    c.showPage()
cover()
bookmark('tour','Getting the Most Out of Your C64U')
for part in range(2):
    head('Feature tour    /    '+str(part+1)+' of 2','Getting the Most Out of Your C64U',tag='SELECT A PROJECT')
    for j,topic in enumerate(projects[5*part:5*part+5]):
        n=5*part+j
        top=130+j*113
        box(39,top,534,105,paper,6)
        lesson=next(r for r in pages if r['title']==topic.select_one('[data-lesson]')['data-lesson'])
        src,x,y,w,h=lesson['image'],*lesson['crop']
        if n==0:src,x,y,w,h='filter',269,170,1288,440
        if n==1:src,x,y,w,h='remote',416,121,766,540
        if n==9:src,x,y,w,h='sid',270,148,1270,321
        width=min(174,88*w/h)
        shot(src,[x,y,w,h],47+(174-width)/2,top+(105-width*h/w)/2,width)
        title=topic.summary.get_text() if n else 'Build a 24-voice virtual SID map'
        yy=para(233,top+21,wrapped(str(n+1).zfill(2)+'   '+title,329,11,'B'),11,14,'B',blue)
        teasers=['Map eight virtual sound chips. Each has three voices. Playback needs compatible music and a player that addresses every part.',
        'Watch an animated program in Remote Control. The example uses a simulated stream from an original 6502 demo.',
        'Copy a program from a remote server into your own library. Keep your login private and check the resulting file.',
        'Recover a TAP file from a WAV or FLAC recording and compare the two channels before committing to a copy.',
        'Choose a disk that fits your programs or package a supported ROM. See which conversions preserve the original data.',
        'Follow the disk swap prompt and learn when it is safe to put the original away. This example uses simulated drives.',
        'Choose a folder for everyday programs or a disk partition image to carry a collection together.',
        'Compare resolutions, check the edges of the picture and return to the previous mode if the display loses sync.',
        'Group system files for a second setup and keep the standard startup available for older software.',
        'Follow a signal from an input to a reading. Separate a quiet source from an inconclusive test.']
        para(233,yy+8,wrapped(teasers[n],326,10),10,13)
        link(39,top,534,105,topic['id'])
    text(39,716,'Demonstrations   /   Filter graph measured on UltiSID 1',9,'R',muted)
    text(572,716,'Next projects  →' if not part else 'Open contents  →',10,'B',blue,True)
    link(427,697,150,33,'tour2' if not part else 'toc')
    c.showPage()
    if not part:c.bookmarkPage('tour2')
splits=[0,14,28,46,62,len(pages)]
for g in range(5):
    key='toc' if not g else 'toc'+str(g)
    title=['Setup and drives','Files and storage','Media Utilities','Settings and workshops','Hardware and recovery'][g]
    bookmark(key,title)
    head('Contents    /    '+str(g+1)+' of 5',title,'toc','SELECT A TOPIC')
    for j,label in enumerate(['Drives','Files','Media','Settings','Tests','Reference']):
        x=39+89*j
        box(x,131,85,33,blue if j==g else paper,5)
        text(x+42,152,label,10,'B',white if j==g else blue,center=True);link(x,131,85,33,['toc','toc1','toc2','toc3','toc4','ref'][j])
    for pos,i in enumerate(range(splits[g],splits[g+1])):
        row=pages[i];y=192+pos*23.5
        text(39,y,row['section'],8.4,'B',muted);text(166,y,row['title'],10.6,'R',ink)
        text(571,y,str(i+9).zfill(2),10.6,'B',blue,True);box(39,y+8,534,.55,line);link(39,y-14,534,22,'v'+str(i))
    c.showPage()
old=''
for i,row in enumerate(pages):
    sec=row['section']
    opening=sec!=old
    if opening:bookmark('chapter'+str(i),sec);old=sec
    bookmark('v'+str(i),row['title'],1)
    head(sec,row['title'],'toc' if i<14 else 'toc1' if i<28 else 'toc2' if i<46 else 'toc3' if i<62 else 'toc4',opening=opening)
    data=row['steps'];aside=row.get('aside','')
    stepLines=[wrapped(t,487,11.5) for _,t in data]
    endLines=wrapped(aside,500,10.6)
    space=sum(len(v)*16.3+16 for v in stepLines)+(41+len(endLines)*15 if aside else 0)
    limit=min(335,734-191-space)
    if 'nodes' in row:
        diagram(row,150);bottom=287
        text(39,bottom,'CONNECTION GUIDE    /    Follow the numbered path',9,'B',blue)
    else:
        x,y,w,h=row['crop']
        scale=min(490/w,limit/h,1.08)
        assert scale>0
        top=139;left=39+(534-w*scale+37)/2
        box(left-5,top-5,w*scale+10,h*scale+10,navy,6)
        shot(row['image'],row['crop'],left,top,w*scale)
        spots=sorted((top+(cy-y)*scale,n+1) for n,(cy,_) in enumerate(data))
        for j,(sy,n) in enumerate(spots):
            r=min(9,min([abs(ty-sy)*.44 for ty,m in spots if m!=n]+[10]))
            pin(left-30,sy,n,r);arrow(left-19,sy,13)
        bottom=top+scale*h+23
        text(39,bottom,'DEMONSTRATION',9,'B',blue)
        text(144,bottom,'Measured UltiSID response' if row['image']=='filter' else 'Actual interface with demonstration data',9.5,'R',muted)
    # A larger detail below wide screens keeps the small controls readable on paper.
    details={
      'workflow-folder':(1290,651,263,51),'workflow-write':(1290,651,263,51),
      'index':(270,122,637,40),'search':(971,279,390,34),'amber':(452,379,321,42),
      'settings':(700,225,420,145),'remote':(1200,19,382,51),
      'analyzer':(986,135,264,34),'audio-output':(519,545,501,47),
      'mouse':(696,548,343,45),'keyboard':(603,644,608,49),'running':(11,364,204,40),
      'finished':(887,642,162,41),'display-tests':(592,578,639,50),
      'guided':(323,77,334,64),'recommend':(322,77,400,39),'backups':(742,13,759,52),
    }
    focus=details.get(row.get('image'))
    if focus and bottom+space+123<724:
        fw=min(388,focus[2]*1.14)
        dh=fw*focus[3]/focus[2]
        if bottom+space+dh+67<730:
            text(39,bottom+32,'DETAIL',9,'B',muted)
            shot(row['image'],focus,113,bottom+14,fw)
            bottom+=dh+21
    base=bottom+34
    for n,lines in enumerate(stepLines):
        pin(51,base-4,n+1,10)
        base=para(76,base,lines,11.5,16.3)+16
    if aside:
        warn=row['warning'];ink2=amber if warn else blue
        box(39,base-8,534,len(endLines)*15+38,'#FFF3E1' if warn else '#EDF5FC',7)
        text(53,base+9,'CAUTION' if warn else 'GOOD TO KNOW',9,'B',ink2)
        base=para(53,base+28,endLines,10.6,15,'R',ink2 if warn else ink)
    assert base<=742,(i,base)
    c.showPage()
bookmark('ref','Detailed reference')
head('Detailed reference','Find a specific setting or procedure','toc','SELECT A CHAPTER')
para(39,144,wrapped('The following chapters contain the expanded instructions from Help. For a shorter walkthrough, use the illustrated topics at the front of this manual.',526,11),11,16)
for j,(_,title,_) in enumerate(refs):
    y=204+27*j
    text(39,y,str(j+1).zfill(2),11,'B',blue);text(80,y,title,11,'R');text(566,y,'→',12,'B',blue,True)
    box(39,y+10,534,.5,line);link(39,y-13,534,25,'r'+str(j))
c.showPage()
def blocks(el):
    for node in el.find_all(recursive=False):
        tag=node.name
        if tag=='a' and 'technical-plate' in node.get('class',[]):
            yield 'plate',Path(node['href']).stem
            continue
        if tag=='table':
            yield 'table',node
            continue
        if tag=='p' and node.find('a',href=re.compile('^https://')) and (node.get_text().startswith('Technical sources') or node.get_text().startswith('Commodore C64 Ultimate User Guide')):
            for a in node.find_all('a'):yield 'external',(a.get_text(),a['href'])
            continue
        if tag=='dt':
            field=node.find_next_sibling('dd').select_one('[data-setting]')
            if field:
                label=node.parent.find_previous_sibling('summary').get_text()+' / '+node.get_text()
                yield 'anchor',(field['data-setting'],label)
                yield 'dt',label
                continue
        if tag=='details' and node.get('id'):
            yield 'anchor',(node['id'],node.summary.get_text())
        if tag=='dd' and node.find('p',recursive=False):
            yield from blocks(node)
            continue
        if node.get('data-lesson'):
            yield 'illustration',node['data-lesson']
            continue
        if tag=='p' and node.find('a',href=re.compile(r'^[?]help=')):
            for a in node.find_all('a',href=re.compile(r'^[?]help=')):
                yield 'topic',(a['href'][6:],a.get_text())
            continue
        if tag=='pre':
            yield ('pre',node.get_text().rstrip())
        elif tag in ['p','li','h3','summary','dt','dd','tr','caption','figure','span','label']:
            raw=' '.join(node.get_text(' ' if tag in ('tr','figure') else '').split())
            if tag=='li':
                number=len(node.find_previous_siblings('li'))+1
                raw=(str(number)+'.  ' if node.parent.name=='ol' else '•  ')+raw
            if tag in ['tr','figure']:raw='   /   '.join(' '.join(a.stripped_strings) for a in node.find_all(recursive=False))
            if raw:yield tag,raw
        else:yield from blocks(node)
for j,(ident,title,html) in enumerate(refs):
    soup=BeautifulSoup(html,'html.parser')
    bookmark('r'+str(j),title,1)
    c.bookmarkPage('manual-'+ident)
    def fresh():
        return head('Reference   /   '+str(j+1).zfill(2),title,'ref','DETAILED INSTRUCTIONS')
    y=fresh()
    for tag,raw in blocks(soup):
        if tag=='plate':
            d=drawings[raw]
            scale=(465 if raw=='de9-views' else 534)/d.width
            h=scale*d.height
            if y+h+20>736:c.showPage();y=fresh()
            c.saveState();c.translate((612-scale*d.width)/2,792-y-h);c.scale(scale,scale)
            renderPDF.draw(d,c,0,0);c.restoreState();y+=h+22
            continue
        if tag=='external':
            if y>712:c.showPage();y=fresh()
            label,url=raw
            text(39,y,label,9,'B',blue);c.linkURL(url,(39,792-y-4,572,792-y+12))
            y+=18
            continue
        if tag=='table':
            entries=[[cell.get_text(' ',strip=True) for cell in tr.find_all(['td','th'])] for tr in raw.find_all('tr')]
            widths=[53,236,245] if raw.has_attr('data-pinout') else [534/len(entries[0])]*len(entries[0])
            def cells(i,row):
                face='B' if i==0 else 'R'
                lines=[wrapped(v,w-12,9.6,face) for w,v in zip(widths,row)]
                return face,lines,12*max(map(len,lines))+10
            if y+sum(cells(i,row)[2] for i,row in enumerate(entries))+48>732:c.showPage();y=fresh()
            if raw.caption:text(39,y,raw.caption.get_text(),10,'B',blue);y+=12
            for i,row in enumerate(entries):
                face,lines,h=cells(i,row)
                if y+h>732:c.showPage();y=fresh()
                box(39,y,534,h,navy if not i else paper if i%2 else white)
                x=39
                for w,ls in zip(widths,lines):
                    para(x+6,y+14,ls,9.6,12,face,white if not i else ink);x+=w
                y+=h
                box(39,y,534,.5,line)
            y+=18
            continue
        if tag=='anchor':
            if y>630 or (ident=='tutorials' and y>145):c.showPage();y=fresh()
            anchor,label=raw
            c.bookmarkHorizontalAbsolute(anchor,792-y+18)
            c.addOutlineEntry(label,anchor,level=2,closed=True)
            continue
        if tag=='topic':
            if y>715:c.showPage();y=fresh()
            target,label=raw
            text(39,y,'→  '+label,10,'B',blue)
            link(39,y-12,534,16,target)
            y+=18
            continue
        if tag=='illustration':
            lesson=next(r for r in pages if r['title']==raw)
            _,_,w,h=lesson['crop']
            width=min(520,w,220*w/h)
            height=width*h/w
            if y+height+35>740:c.showPage();y=fresh()
            shot(lesson['image'],lesson['crop'],39,y,width)
            y+=height+15
            text(39,y,('Measured UltiSID 1 · ' if lesson['image']=='filter' else 'Demonstration · ')+raw,9,'B',blue)
            y+=18
            continue
        heading=tag in ['summary','h3','dt','caption']
        if tag=='pre':
            if y+len(raw.splitlines())*11+20>731:c.showPage();y=fresh()
            width=max(fm.stringWidth(l,'M',1) for l in raw.splitlines())
            z=min(9,508/max(width,1))
            box(39,y-7,534,len(raw.splitlines())*11+17,paper,4)
            y=para(50,y+6,raw.splitlines(),z,11,'M')+16
            continue
        z=12 if heading else 10.6
        lead=16 if heading else 14.3
        f='B' if heading else 'R'
        x=54 if tag in ['dd','li','tr','span'] else 39
        lines=wrapped(raw,573-x,z,f)
        if y+len(lines)*lead+(64 if heading else 0)>740:
            c.showPage();y=fresh()
        if heading:y+=5
        y=para(x,y,lines,z,lead,f,blue if heading else ink)+6
        assert y<765,(tag,y)
    c.showPage()
bookmark('font-notice','Font attribution')
y=head('Attribution','DejaVu font terms',tag='FONT LICENSE')
notice=(app/'licenses/DejaVu.txt').read_text().split('Files: *')[1].strip()
for raw in notice.splitlines():
    lines=simpleSplit(raw.strip(), 'R', 9.5, 528) if raw.strip()!='.' else ['']
    y=para(40,y,lines,9.5,12)
assert y<=744,y
c.showPage()
c.save()
manifest=root/'release-files.json'
items=json.loads(manifest.read_text())
items['Development/js/illustrations.js']=None
for key in drawings:
    path=app/'icons'/(key+'.svg')
    items[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
for path in img.iterdir():
    if path==out or path.suffix=='.png':items[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
manifest.write_text(json.dumps(items,indent=2,sort_keys=True)+'\n')
print(out,out.stat().st_size)
