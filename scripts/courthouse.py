"""Draw the Benton County Courthouse elevation as a procedural base color map.

The frontage of OSM w577226262 is 29.445 m in plan. Relative elevations and
bay counts follow the oblique architectural reference in docs/landmarks.md.
No reference image is downloaded, resampled or used as a texture.
"""
from html import escape
from math import cos, pi, sin
from pathlib import Path
import os
import subprocess

from PIL import Image


class Elevation:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.parts = [
            f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
            '''<defs>
            <linearGradient id="pane" x2="0.1" y2="1"><stop stop-color="#27313a"/>
            <stop offset="0.52" stop-color="#455565"/><stop offset="1" stop-color="#222a2a"/></linearGradient>
            <linearGradient id="fan" x2="0.12" y2="1"><stop stop-color="#798898"/>
            <stop offset="0.62" stop-color="#485566"/><stop offset="1" stop-color="#23302e"/></linearGradient>
            </defs>''',
        ]

    def rect(self, x, y, w, h, color, extra=''):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" {extra}/>')

    def path(self, d, color, stroke='none', weight=1):
        self.parts.append(f'<path d="{d}" fill="{color}" stroke="{stroke}" stroke-width="{weight}"/>')

    def line(self, x0, y0, x1, y1, color, w=1):
        self.path(f'M{x0},{y0} L{x1},{y1}', 'none', color, w)

    def label(self, x, y, text, font, size, color, weight='normal', tracking=0):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
                          f'fill="{color}" text-anchor="middle" font-weight="{weight}" '
                          f'letter-spacing="{tracking}">{escape(text)}</text>')

    def masonry(self, key, width, height, mortar, colors):
        self.parts.append(f'<defs><pattern id="{key}" width="{width*5}" height="{height*8}" '
                          'patternUnits="userSpaceOnUse">')
        self.rect(0, 0, width*5, height*8, mortar)
        for j in range(8):
            for i in range(-1, 6):
                color = colors[((i%5)*13 + j*3 + (i%5)*j) % len(colors)]
                self.rect((i+0.5*(j%2))*width, j*height, width-.45, height-.5, color)
        self.parts.append('</pattern></defs>')
        return f'url(#{key})'

    def ledge(self, x, y, w, h, color='#ddd5c6'):
        self.rect(x, y, w, h, color)
        self.rect(x, y, w, 1.4, '#f8f0de')
        self.rect(x, y+h-1.5, w, 1.5, '#8e8172')
        self.rect(x, y+h, w, 3.8, '#4b392d', 'opacity=".36"')

    def save(self, stem):
        tmp = Path('derived') / 'elevations'
        tmp.mkdir(exist_ok=True, parents=True)
        output = Path('master/finishes')
        output.mkdir(exist_ok=True, parents=True)
        source = tmp / f'{stem}.svg'
        texture = output / f'{stem}.png'
        source.write_text('\n'.join(self.parts + ['</svg>']))
        subprocess.run(['inkscape', str(source), '--export-width', str(self.w*2),
                        '--export-background-opacity=1', '--export-filename', str(texture)],
                       check=True, env=dict(os.environ, INKSCAPE_PROFILE_DIR=str(tmp.resolve())))
        with Image.open(texture) as img:
            assert img.size == (self.w*2, self.h*2) and img.mode in ['RGB', 'RGBA']
            if img.mode == 'RGBA':
                assert img.getextrema()[3] == (255, 255)
            print(texture, img.mode, img.size)


def courthouse():
    p = Elevation(1200, 660)
    cream, white, dark = '#d5cec0', '#eee7da', '#8a7864'
    brick = p.masonry('brick', 10, 3.6, '#b9a995',
                      ['#d4b990', '#d5bc93', '#ceb690', '#d6bf9e', '#cbb58e', '#d3ba96'])
    stone = p.masonry('stone', 46, 16, '#ada597',
                      ['#d8d1c7', '#d9d2c8', '#d4cdc2', '#ddd5cb', '#d9d3c9'])
    p.rect(0, 0, 1200, 660, brick)
    p.rect(0, 549, 1200, 111, stone)
    p.ledge(0, 543, 1200, 13)
    p.ledge(0, 637, 1200, 23)

    def window(x, y, w, h, count=3):
        p.rect(x-5, y-6, w+10, h+11, dark)
        p.rect(x-3, y-4, w+6, h+7, white)
        p.rect(x, y, w, h, 'url(#pane)')
        for k in range(1, count):
            p.rect(x + w*k/count - 2.5, y, 5, h, cream)

    # Wings with two sets of three divided lights over a rusticated basement.
    for left in [0, 930]:
        p.ledge(left, 87, 270, 18)
        p.ledge(left, 113, 270, 8)
        for base, h in [(143, 139), (360, 147), (574, 45)]:
            p.ledge(left+31, base-12, 208, 7)
            p.ledge(left+31, base+h+5, 208, 7)
            for k in range(3):
                x = left+43+k*66
                window(x, base, 50, h, 1)
                for f in ([.25,.63] if h > 50 else [.5]):
                    p.rect(x, base+h*f, 50, 3, white)

    p.rect(254, 0, 692, 660, dark)
    p.rect(260, 0, 680, 660, brick)
    p.rect(260, 331, 680, 329, stone)
    p.ledge(249, 42, 702, 13)
    p.rect(256, 58, 688, 57, stone)
    p.ledge(255, 108, 690, 8)
    p.ledge(255, 324, 690, 12)
    p.ledge(256, 635, 688, 25)
    for dx, dy, tint in [(1.4, 2, '#7d7465'), (0,0,'#f7f0df')]:
        p.label(600+dx, 91+dy, 'BENTON   COUNTY   COURT   HOUSE', 'DejaVu Sans', 23, tint, 'bold', 3.1)
        p.label(600+dx, 30+dy, '1928', 'DejaVu Serif', 16, tint, 'bold', 1.5)
    for cx in [270,402,534,666,798,930]:
        p.rect(cx-11, 117, 22, 205, dark)
        p.rect(cx-10, 117, 19, 205, cream)
        p.rect(cx-9, 117, 2, 205, white)
        p.ledge(cx-13, 116, 26, 9)
        p.ledge(cx-11, 316, 22, 7)
        if 270 < cx < 930:
            p.rect(cx-12, 3, 24, 39, stone)
            p.ledge(cx-15, 0, 30, 5)
    for cx in [336,468,600,732,864]:
        # Radial fanlight with a smaller arched centre and two transoms.
        y, radius = 188, 48
        p.path(f'M{cx-48},232 V188 a48,48 0 0 1 96,0 V232 Z','url(#fan)',white,4)
        for k in range(7):
            a = pi*k/6
            p.line(cx-16*cos(a),y-16*sin(a),cx-47*cos(a),y-47*sin(a),white,2.2)
        p.path(f'M{cx-16},232 V188 a16,16 0 0 1 32,0 V232','none',white,2.6)
        for x in [cx-32, cx+32]:
            p.line(x, 189, x, 232, cream, 1.8)
        p.ledge(cx-50, 233, 100, 6)
        if cx == 600:
            p.rect(552,243,96,76,stone)
            for j, text in enumerate(['SOVEREIGNTY','RESTS WITH','THE PEOPLE']):
                p.label(600,267+15*j,text,'DejaVu Serif',10.5,'#635f59','normal',.45)
        else:
            window(cx-46, 247, 92, 66)
    for cx in [336, 864]:
        window(cx-43,393,86,116)
        p.ledge(cx-49,514,98,6)
        window(cx-43,576,86,45)
    # Three recessed entrance arches. All detail stays on the envelope.
    for cx in [468,600,732]:
        p.path(f'M{cx-50},550 V442 a50,50 0 0 1 100,0 V550 Z','#544a40','#e7dfd0',6)
        p.path(f'M{cx-42},550 V442 a42,45 0 0 1 84,0 V550 Z','#2f2925')
        p.rect(cx-35,437,70,95,'url(#pane)')
        p.rect(cx-2,437,4,95,'#93897a')
        p.rect(cx-35,456,70,4,'#93897a')
        p.path(f'M{cx-10},382 h20 l-3,17 h-14 Z',white,'#b0a596',1.5)
        for k in [1,2,3,4,5,6,7,8]:
            a = pi*k/9
            p.line(cx-53*cos(a),442-53*sin(a),cx-65*cos(a),442-65*sin(a),'#a19789',1)
    for cx in [402,534,666,798]:
        p.ledge(cx-20,439,40,10)
        for k in range(5):
            p.ledge(cx-16,451+k*17,32,16)
    for k in range(14):
        w = 394 + 9*k
        p.ledge(600-w/2, 536+9*k, w, 9, '#c7bba5')
    for cx in [402,534,666,798]:
        dx = (cx-600)*.31
        for t in [0,.25,.5,.75,1]:
            p.line(cx+t*dx,491+122*t,cx+t*dx,536+122*t,'#4e4843',2)
        p.line(cx,491,cx+dx,613,'#353333',3)
    p.save('courthouse')


if __name__ == '__main__':
    courthouse()
