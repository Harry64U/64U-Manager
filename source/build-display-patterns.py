# SPDX-License-Identifier: CC0-1.0
"""Build fixed VIC-II hires frames shared by the local preview and C64."""
from pathlib import Path
import sys

# Color Bars uses the C64 uppercase screen-code rows (901225-01).
BAR_LABELS = 'BLK WHT RED CYN PUR GRN BLU YEL ORG BRN LRD GR1 GR2 LGN LBL GR3'.split()
BAR_GLYPHS = {
    '1': bytes.fromhex('1818381818187e00'),
    '2': bytes.fromhex('3c66060c30607e00'),
    '3': bytes.fromhex('3c66061c06663c00'),
    'B': bytes.fromhex('7c66667c66667c00'),
    'C': bytes.fromhex('3c66606060663c00'),
    'D': bytes.fromhex('786c6666666c7800'),
    'E': bytes.fromhex('7e60607860607e00'),
    'G': bytes.fromhex('3c66606e66663c00'),
    'H': bytes.fromhex('6666667e66666600'),
    'K': bytes.fromhex('666c7870786c6600'),
    'L': bytes.fromhex('6060606060607e00'),
    'N': bytes.fromhex('66767e7e6e666600'),
    'O': bytes.fromhex('3c66666666663c00'),
    'P': bytes.fromhex('7c66667c60606000'),
    'R': bytes.fromhex('7c66667c786c6600'),
    'T': bytes.fromhex('7e18181818181800'),
    'U': bytes.fromhex('6666666666663c00'),
    'W': bytes.fromhex('6363636b7f776300'),
    'Y': bytes.fromhex('6666663c18181800'),
}


def sample(n,x,y):
    # Return foreground, background and the bitmap bit. Every tile uses
    # one color pair, including tiles cut by a bar or the central seam.
    col,row = x//8,y//8
    if n==1:
        return col*8//20,(col*8+7)//20,x%8<4
    if n==0:
        block = col//5 + (8 if y>=100 else 0)
        # Each 24-pixel legend has 8 pixels on each side. The top
        # legend crosses a tile boundary, so keep both tiles two-color.
        if 1 <= col%5 <= 3 and row in (10,11,23):
            ink = {11:15,12:11,15:11}.get(block,12)
            glyph = BAR_GLYPHS[BAR_LABELS[block][col%5-1]]
            line = y%100-84
            return ink,block,0<=line<8 and glyph[line] & (128>>(x%8))
        return col//5,col//5+8,y<100
    if 5<=n<=9:
        return 0,(0,1,2,5,6)[n-5],False
    if n in (2,3,12,13):
        # Pixel aspect ratios 663750/709379 (PAL) and 3/4 (NTSC).
        # Use a constant integer pitch, centered on the 320 x 200 image.
        w,h = (31,29) if n<12 else (28,21)
        u,v = x-(320%w)//2,y-(200%h)//2
        width,height = (320//w)*w,(200//h)*h
        if n in (2,12):
            on = (0<=u<=width and 0<=v<=height and (u%w==0 or v%h==0))
        else:
            # The even PAL grid needs two corner overrides after inversion.
            cx,cy = u//w,v//h
            corner = cx in (0,width//w-1) and cy in (0,height//h-1)
            on = 0<=u<width and 0<=v<height and ((cx+cy)%2==0 or corner)
    elif n==4:
        return col//5+(8 if y>=104 else 0),0,not 96<=y<104
    elif n in (10,14):
        w,h = (31,29) if n==10 else (28,21)
        on=x%w==(320%w)//2 or y%h==(200%h)//2
    else:
        raise ValueError(n)
    return 1,0,on


def frame(n):
    if n==11:
        # Solid field and border both use temporary RGB palette slot 8.
        return bytes([8])+bytes([0x88])*1000+bytes(8000)
    border = (0,1,2,5,6)[n-5] if 5<=n<=9 else (12 if n==0 else 0)
    screen = bytearray()
    bits = bytearray(8000)
    for i in range(1000):
        tile = []
        for row in range(8):
            for j in range(8):
                fg,bg,on = sample(n,i%40*8+j,i//40*8+row)
                tile.append((fg*16+bg,on))
        assert all(pair==tile[0][0] for pair,_ in tile)
        screen.append(tile[0][0])
        for k,(_,on) in enumerate(tile):
            if on:
                bits[i*8+k//8] |= 128>>(k%8)
    return bytes([border])+screen+bits


if __name__ == '__main__':
    frames = [frame(i) for i in range(15)]
    Path(sys.argv[1]).write_bytes(b''.join(frames))
