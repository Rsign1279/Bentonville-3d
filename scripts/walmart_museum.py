"""Draw the east elevation of OSM w211198877 on the measured stepped frontage.

Based on the project LiDAR and a 2026 oblique photograph by Brandonrush
(CC0). The texture contains original vector shapes and type only.
"""
from pathlib import Path
import os
import subprocess
from PIL import Image
from courthouse import Elevation


def draw():
    # 25.41 m east wall, from N=4025936.38 to 4025961.79. The three
    # elevation bands and relief use these same 1200 by 600 drawing units.
    p=Elevation(1200,600)
    brick=p.masonry('red',10,4,'#b79683',
                    ['#985039','#884131','#a2533d','#8f4033','#984733'])
    chalk,stone,iron='#eee8d5','#b5a690','#27343c'
    red,white,sign='#c8252e','#f5f1e6','#fffdf5'
    p.rect(0,0,548,600,brick)
    p.rect(548,0,652,600,white)
    p.ledge(0,578,1200,22,stone)

    # Terry Block cornice. Bracketed piers, recessed frieze, row of dentils
    # and dark inset text are visible above the two ranks of sash windows.
    p.rect(0,0,548,55,chalk)
    p.ledge(0,0,548,7)
    p.ledge(0,17,548,6)
    p.ledge(0,43,548,7)
    for x in range(5,542,12):
        p.rect(x,9,8,5,'#b4a48d')
        p.rect(x+1,9,6,3,'#d6cbbb')
        p.ledge(x,27,7,9,chalk)
    p.ledge(214,16,285,39,'#ede5d2')
    p.label(356,45,'TERRY BLOCK','DejaVu Serif',25,'#2e2522','bold',1.4)
    for x in (3,185,205,499,526):
        p.ledge(x,1,18,49,chalk)
        for j in (4,8,12):
            p.rect(x+j,23,2,19,'#af9d85')
        p.ledge(x-1,4,20,6,stone)
        p.ledge(x-1,46,20,9,chalk)
    for x in (4,529):
        p.rect(x,56,15,522,brick)
        for j in (123,277,440,519):
            p.ledge(x,j,15,10,chalk)
    for y in (184,328):
        p.ledge(12,y,521,6,chalk)

    # Adjacent light-colored storefront. A recessed blind round arch is
    # indicated on the center bay without moving the LiDAR parapet.
    for x,w in ((548,190),(738,462)):
        p.rect(x,0,w,5,'#8d3030')
        p.rect(x+2,5,w-4,3,'#c6bba8')
        for xx in (x+2,x+w-21):
            p.rect(xx,8,18,570,'#e7dfd0')
            p.rect(xx+1,8,3,570,'#fffdf5')
    p.ledge(574,36,138,157,'#ded4c2')
    p.rect(579,42,128,147,white)
    p.path('M594,188 V122 A49,49 0 0 1 692,122 V188 Z','#e3dbcd','#c4bba9',2)
    p.path('M599,188 V122 A44,44 0 0 1 687,122 V188 Z',white,sign,3)
    p.ledge(758,88,423,4,white)

    def sash(x,y,w,h,tint,arch=False):
        p.rect(x-3,y-4,w+7,h+8,'#837668')
        p.rect(x,y,w,h,tint)
        p.rect(x+5,y+6,w-10,h-12,'url(#pane)')
        p.rect(x+6,y+7,w-12,h*.40,'#747a7b','opacity=".62"')
        p.rect(x+5,y+h*.49,w-10,4,tint)
        p.rect(x+w/2-1.5,y+6,3,h-12,tint)
        p.ledge(x-5,y+h,w+10,7,stone)
        p.ledge(x-5,y-10,w+10,8,tint)
        if arch:
            p.path(f'M{x-8},{y-7} q{w/2+8},-19 {w+16},0 l-5,5 q{-w/2-3},-11 {-w-6},0 Z',
                   '#813d2d','#b38f72',1)
            p.path(f'M{x+w/2-7},{y-22} h14 l-2,15 h-10 Z',chalk,'#978571',.8)

    for y in [80,224]:
        for i in range(5):
            sash(49+i*96,y,63,103,chalk,True)
    p.rect(230,191,288,22,iron)
    p.label(374,207,'The Walmart Museum','DejaVu Sans',15,sign,'bold')
    sash(593,230,99,103,white)
    for i in range(4):
        sash(782+i*103,100,66,136,white)
    p.ledge(18,353,509,10)
    p.ledge(567,359,152,9,white)
    p.ledge(756,258,427,9,white)

    def storefront(x,w,y,tint):
        p.rect(x,y,w,590-y,tint)
        p.rect(x+6,y+7,w-12,579-y,'url(#pane)')
        p.rect(x+7,y+33,w-14,5,tint)
        for i in range(1,8):
            p.rect(x+i*w/8-2,y+6,4,579-y,tint)
        for i in [0,5]:
            p.rect(x+i*w/8+4,552,3*w/8-8,36,tint)
        p.rect(x+3*w/8-3,y+34,w/4+6,555-y,iron)
        for i in [3,4]:
            p.rect(x+i*w/8+4,y+43,w/8-8,540-y,'url(#fan)')
            p.rect(x+i*w/8+8,524,w/8-16,3,stone)
        p.rect(x+3*w/8-3,590,w/4+6,10,stone)

    storefront(26,496,409,'#d4c9b0')
    storefront(565,154,379,white)
    storefront(760,418,408,white)
    # Leaded colored transom lights at the café.
    for i in range(8):
        x=57+i*62
        p.rect(x-26,421,52,21,'#4a978f' if i%2 else '#dfa963')
        p.path(f'M{x-22},422 L{x-3},429 {x},421 {x+3},429 {x+22},422 '
               f'L{x+5},433 {x+22},442 {x+3},436 {x},442 {x-3},436 '
               f'{x-22},442 {x-5},433 Z','#ffebad' if i%2 else '#7dc6a5',iron,1.2)
    p.rect(24,365,500,48,iron)
    p.label(274,398,'THE SPARK CAFÉ','DejaVu Serif',25,chalk,'bold',3)
    p.ledge(24,410,500,7,'#b9a683')

    # Letter fields double as the relief masks. Keep all three inscriptions
    # well clear of the projected signboard edges.
    p.rect(743,274,452,94,sign)
    for y in (279,359):
        p.rect(747,y,444,2,'#baaa96')
    for x in (797,1141):
        p.label(x,333,'5-10','DejaVu Sans Condensed',29,red,'bold',.3)
    p.label(969,336,'WALTON’S','DejaVu Sans Condensed',37,red,'bold',1.3)
    for i in range(56):
        x=745+i*447/56
        p.rect(x,368,447/56+.12,42,red if i%2==0 else sign)
        p.rect(x,401,447/56+.12,3,'#6e392d','opacity=".30"')
    p.rect(745,410,447,4,'#924339')

    # Stream the authored SVG to Inkscape without saving a second artwork.
    target=Path('master/finishes/walmart_museum.png')
    svg='\n'.join(p.parts+['</svg>'])
    subprocess.run(['inkscape','--pipe','--export-width','2400','--export-background-opacity=1',
                    '--export-filename',str(target)],input=svg.encode(),check=True,
                   env=dict(os.environ,INKSCAPE_PROFILE_DIR=str(Path('derived/elevations').resolve())))
    with Image.open(target) as img:
        assert img.size==(2400,1200) and img.mode in ('RGB','RGBA')
        if img.mode=='RGBA':assert img.getextrema()[3]==(255,255)
        print(target,img.size,img.mode)


if __name__=='__main__':
    draw()
