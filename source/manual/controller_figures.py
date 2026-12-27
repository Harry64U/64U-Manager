# SPDX-License-Identifier: GPL-2.0-or-later
"""Original controller drawings. Shared coordinates for SVG and PDF, in points."""
from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Rect, Circle, PolyLine, Polygon, String, Path
from reportlab.lib.colors import HexColor as color

ink='#12263e'
blue='#125599'
signal='#006a68'
power='#a6381a'
steel='#99adbf'
light='#e1eaf2'
paper='#f6f9fc'
white='#ffffff'
gold='#f3bc55'


class Plate:
    def __init__(self, height, title):
        self.d=Drawing(840,height)
        self.h=height
        self.box(0,0,840,height,paper)
        self.box(0,0,840,48,ink)
        self.label(22,32,title,22,white)

    def label(self,x,y,text,size=17,fill=ink,center=False,bold=True):
        self.d.add(String(x,self.h-y,text,fontName='B' if bold else 'R',
                          fontSize=size,textAnchor='middle' if center else 'start',fillColor=color(fill)))

    def box(self,x,y,w,h,fill,edge=None,r=0):
        self.d.add(Rect(x,self.h-y-h,w,h,rx=r,ry=r,fillColor=color(fill),
                        strokeColor=color(edge) if edge else None,strokeWidth=1.7))

    def dot(self,x,y,r,fill,edge=None):
        self.d.add(Circle(x,self.h-y,r,fillColor=color(fill),
                          strokeColor=color(edge) if edge else None,strokeWidth=1.6))

    def wire(self,*coords,stroke=ink,width=3,solid=False):
        points=[self.h-v if i%2 else v for i,v in enumerate(coords)]
        shape=Polygon if solid else PolyLine
        self.d.add(shape(points,strokeColor=color(stroke),strokeWidth=width,
                         **({'fillColor':color(stroke)} if solid else {})))

    def shell(self,x,y,w,h,fill,edge):
        p=Path(fillColor=color(fill),strokeColor=color(edge),strokeWidth=2)
        top=self.h-y
        b=top-h
        p.moveTo(x+16,top)
        p.lineTo(x+w-16,top)
        p.curveTo(x+w-4,top,x+w,top-7,x+w-2,top-17)
        p.lineTo(x+w-15,b+13)
        p.curveTo(x+w-17,b+4,x+w-21,b,x+w-31,b)
        p.lineTo(x+31,b)
        p.curveTo(x+21,b,x+17,b+4,x+15,b+13)
        p.lineTo(x+2,top-17)
        p.curveTo(x,top-7,x+4,top,x+16,top)
        p.closePath()
        self.d.add(p)


def contacts(female,rear):
    for first,count in [(1,5),(6,4)]:
        row=list(range(first,first+count))
        yield row[::-1] if female != rear else row


def connector():
    a=Plate(514,'DE-9    /    Hold the wider, five-contact edge at the top')
    for female in (False,True):
        for rear in (False,True):
            x=215+410*rear
            y=167+212*female
            name='Female   ·   cable sockets' if female else 'Male   ·   computer pins'
            a.label(x,y-81,name,19,blue,True)
            a.label(x,y-57,'Solder side   /   rear' if rear else 'Mating face   /   front',17,ink,True,False)
            a.box(x-191,y-41,382,124,steel,ink,12)
            a.box(x-188,y-39,376,120,light,white,10)
            for side in (-1,1):
                cx=x+side*164
                a.dot(cx,y+15,17,steel,white)
                a.dot(cx,y+15,12,paper,ink)
            a.shell(x-133,y-38,266,114,white,steel)
            a.shell(x-128,y-34,256,106,ink,ink)
            for j,row in enumerate(contacts(female,rear)):
                cy=y+37*j
                for i,n in enumerate(row):
                    cx=x+(i-(len(row)-1)/2)*46
                    a.dot(cx,cy,13,'#455e75',steel)
                    if rear:
                        a.box(cx-8,cy-9,16,18,gold,ink,3)
                        a.box(cx-5,cy-7,10,11,'#66451d',None,2)
                    elif female:
                        a.dot(cx,cy,9,ink,gold)
                    else:
                        a.dot(cx,cy,8,gold,ink)
                        a.dot(cx-2,cy-2,4,'#fff1b5')
                    a.label(cx,cy+(-16 if j==0 else 31),str(n),16,white,True)
    a.label(420,497,'Front and rear are mirror images. Check the tiny numbers on your connector.',17,ink,True,False)
    return a.d


def fixture():
    a=Plate(265,'Mechanical coupling    /    Side view')
    a.box(40,218,760,20,steel,ink,3)
    a.wire(55,148,785,148,stroke=blue,width=1)
    a.box(175,135,490,26,steel,ink,3)
    a.box(177,139,487,5,white)
    for x in (205,635):
        a.box(x-11,90,22,128,light,ink,2)
        a.box(x-37,208,74,10,steel,ink,2)
        a.box(x-28,122,56,52,steel,ink,5)
    for x,title,desc in [(68,'Pot 1','Reference'),(655,'Pot 2','CX30')]:
        a.box(x,98,117,100,ink,ink,10)
        a.box(x+5,103,107,7,steel,None,3)
        a.label(x+58,146,title,20,white,True)
        a.label(x+58,171,desc,16,white,True,False)
    a.box(346,106,148,84,light,ink,6)
    for x in (368,472):
        a.dot(x,124,8,ink)
        a.wire(x-5,124,x+5,124,stroke=white,width=2)
    a.wire(420,106,420,190,stroke=steel,width=2)
    a.label(420,82,'Shaft coupler   ·   1 to 1',19,blue,True)
    a.label(420,257,'Fixed base',16,ink,True)
    return a.d


def schematic():
    a=Plate(490,'Paddle fixture    /    Two independent resistance measurements')
    a.label(80,83,'Pin 7',19,power,True)
    a.label(80,106,'+5 V',18,power,True)
    a.wire(62,119,98,119,stroke=power)
    a.wire(80,119,80,282,230,282,stroke=power)
    a.wire(80,150,230,150,stroke=power)
    a.dot(80,150,5,power)
    for y,title,pin,axis in [(150,'RV1   ·   Linear reference   ·   470 kΩ nominal',5,'Y'),
                             (282,'RV2   ·   CX30   ·   Measure your part',9,'X')]:
        a.label(188,y-36,title,18,blue)
        a.wire(230,y,248,y,*[v for i in range(12) for v in (254+i*12,y+(-13 if i%2==0 else 13))],392,y,435,y)
        a.dot(230,y,5,white,ink)
        a.dot(435,y,5,white,ink)
        a.label(456,y+6,'Unused end',16,ink,False,False)
        a.wire(320,y+19,320,y+56,652,y+56,stroke=signal)
        a.wire(320,y+1,313,y+21,327,y+21,stroke=signal,width=1,solid=True)
        a.dot(652,y+56,5,white,signal)
        a.label(342,y+46,'Wiper',16,signal,False,False)
        a.label(670,y+63,f'Pin {pin}   ·   POT {axis}',19,signal)
    a.wire(22,378,818,378,stroke=steel,width=1)
    a.label(24,406,'Symbol key   ·   Separate from the wiring above',18,ink)
    a.wire(26,450,44,450,51,438,65,462,79,438,93,462,107,438,114,450,132,450)
    a.label(148,456,'Fixed resistor',17,ink)
    a.wire(360,428,360,452)
    for w,y in [(20,452),(13,460),(6,468)]:
        a.wire(360-w,y,360+w,y)
    a.label(396,456,'Pin 8   ·   Ground   ·   Leave disconnected',17,ink)
    return a.d


def routing():
    a=Plate(346,'Multi-SID    /    Eight addresses, two independently mixed groups')
    for i,(label,x) in enumerate([('Player addresses',123),('Sound engine',404),('Audio Mixer',690)]):
        a.label(x,82,label,19,blue,True)
    for i in range(2):
        y=102+103*i
        for x,w in ((22,220),(310,186),(570,248)):
            a.box(x,y,w,86,white,steel,9)
        for row in range(2):
            base=0xd400+i*0x20+row*0x100
            a.label(132,y+34+row*29,f'${base:X}    ${base+128:X}',19,ink,True)
        a.label(403,y+34,'UltiSID '+str(i+1),20,blue,True)
        a.label(403,y+62,'4 × 3 voices',18,ink,True,False)
        a.label(694,y+34,'Pan '+('right' if i else 'left'),20,signal,True)
        a.label(694,y+62,'One shared level',17,ink,True,False)
        for x in (250,505):
            a.wire(x,y+43,x+42,y+43,stroke=signal)
            a.wire(x+35,y+35,x+50,y+43,x+35,y+51,solid=True,stroke=signal)
    a.label(420,326,'Example split A7 / A8   ·   Stereo output   ·   The built-in speaker cannot separate sides',16,ink,True,False)
    return a.d


def plates():
    return {'sid-routing':routing(),'de9-views':connector(),'paddle-coupler':fixture(),'paddle-wiring':schematic()}


def svg(drawing):
    # Use the browser’s sans-serif fallback when DejaVu is not installed.
    data=renderSVG.drawToString(drawing)
    data=data[data.index('<svg '):].replace('font-family: B;', 'font-family: DejaVu Sans,sans-serif;font-weight:bold;')
    data=data.replace('font-family: R;', 'font-family: DejaVu Sans,sans-serif;')
    title=next(obj.text for obj in drawing.contents if isinstance(obj,String))
    return '<!-- SPDX-License-Identifier: GPL-2.0-or-later -->\n'+data.replace('<title>...</title>',f'<title>{title}</title>').replace('<desc>...</desc>','')
