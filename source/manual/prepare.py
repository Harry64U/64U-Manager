# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the shared Help and print lesson index. Coordinates are CSS pixels at Firefox 120%."""
from pathlib import Path
import json,sys,shutil
root=Path(__file__).resolve().parents[2]
app=root/'Development'
sections={}
for line in Path(__file__).with_name('lessons.txt').read_text().splitlines():
    if not line:continue
    if line.startswith('@'):
        key,section=line[1:].split('|')
        entries=sections[key]=[]
    elif line[0] in '!=':
        row['aside']=line[1:]
        row['warning']=line.startswith('!')
    elif line[0].isdigit():
        y,text=line.split(' ',1)
        row['steps'].append([int(y),text])
    else:
        img,title,*nodes=line.split('|')
        name,*bounds=img.split()
        row=dict(section=section,title=title,steps=[])
        entries.append(row)
        if nodes:
            row['nodes']=nodes
        else:
            row['crop']=list(map(int,bounds))
            row['image']=name
            if len(sys.argv)>1:shutil.copyfile(Path(sys.argv[1])/(name+'.png'),app/'manual'/(name+'.png'))
            assert (app/'manual'/(name+'.png')).exists()
for group in sections.values():
    for row in group:
        if 'crop' in row:
            x,y,w,h=row['crop']
            assert x+w<=1600 and y+h<=737 and all(y<t<y+h for t,_ in row['steps']),row
(app/'js/illustrations.js').write_text('// SPDX-License-Identifier: GPL-2.0-or-later\n// Generated from source/manual/lessons.txt\nexport const illustrations = '+json.dumps(sections,ensure_ascii=False,indent=2)+';\n')
