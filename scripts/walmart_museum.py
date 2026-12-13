"""Illustrative east facade material for OSM w211198877, in meter-wide bands.

The 2025 AR Western lidar survey shows three distinct frontage heights.
Finer fenestration and lettering are an interpretation. No logos, photographs
or third-party artwork are embedded. See docs/landmarks.md for provenance.
"""
from courthouse import Elevation


def draw():
    # 25.41 m of frontage from N=4025936.38 to N=4025961.79.
    # Measured changes near N=4025948 and 4025952 yield U=0.457 and 0.615.
    p = Elevation(1200, 600)
    brick = p.masonry('red', 10, 4, '#b69581',
                      ['#a96147', '#995941', '#a65740', '#924736', '#a95643'])
    sienna = p.masonry('sienna', 11, 4, '#ba9b86',
                       ['#af614e', '#b36451', '#ba6f53', '#b87759', '#a35540'])
    chalk, grey, dark = '#eee8d5', '#a29178', '#2e3335'
    red = '#b92b29'
    p.rect(0, 0, 1200, 600, brick)
    p.rect(548, 0, 190, 600, sienna)
    p.rect(738, 0, 462, 600, brick)
    for x, w, finish in [(0,548,brick), (548,190,sienna), (738,462,brick)]:
        p.ledge(x, 2, w, 13, grey)
        p.ledge(x, 16, w, 5, chalk)
        for j in range(x+11, x+w-11, 19):
            p.rect(j,24,11,13,'#733b30')
            p.rect(j+2,24,9,11,finish)
        p.ledge(x, 39, w, 6, '#945039')
        for pos in [x+2, x+w-21]:
            p.rect(pos, 47, 18, 552, '#6c392f')
            p.rect(pos+1, 47, 15, 552, finish)
        p.ledge(x+2, 578, w-4, 22, grey)

    def sash(x, y, w, h, tint):
        p.rect(x-3,y-4,w+7,h+8,'#62392f')
        p.rect(x,y,w,h,tint)
        p.rect(x+5,y+6,w-10,h-12,'url(#pane)')
        p.rect(x+5,y+h*.49,w-10,4,tint)
        p.rect(x+w/2-1.5,y+6,3,h-12,tint)
        p.ledge(x-5, y+h, w+10, 7, grey)
        p.ledge(x-5, y-10, w+10, 8, '#d9c4aa')

    # The two-storey northern portion has a lower parapet and a continuous
    # canopy at ~3 m. The south wing is over 14 m at the top of the parapet.
    for y in [80, 224]:
        for i in range(5):
            sash(49+i*96,y,63,103,chalk)
    for y in [83, 230]:
        sash(593,y,99,103,dark)
    for i in range(4):
        sash(782+i*103,100,66,136,chalk)
    p.ledge(18, 353, 509, 10)
    p.ledge(567, 359, 152, 9)
    p.ledge(756, 258, 427, 9)

    def storefront(x, w, y, tint):
        p.rect(x,y,w,590-y,tint)
        p.rect(x+6,y+7,w-12,579-y,'url(#pane)')
        p.rect(x+7,y+33,w-14,5,tint)
        for i in range(1,8):
            p.rect(x+i*w/8-2,y+6,4,579-y,tint)
        for i in [0,5]:
            p.rect(x+i*w/8+4,552,3*w/8-8,36,tint)
        p.rect(x+3*w/8-3,y+34,w/4+6,555-y,dark)
        for i in [3,4]:
            p.rect(x+i*w/8+4,y+43,w/8-8,540-y,'url(#fan)')
            p.rect(x+i*w/8+8,524,w/8-16,3,grey)
        p.rect(x+3*w/8-3,590,w/4+6,10,grey)

    storefront(26,496,409,'#425359')
    storefront(565,154,379,'#393631')
    storefront(760,418,408,red)
    p.rect(24,365,500,48,'#344248')
    p.label(274,398,'THE SPARK CAFÉ','DejaVu Serif',25,chalk,'bold',3)
    p.ledge(24,410,500,7,'#b9a683')
    p.rect(743,274,452,94,red)
    for y in [279,359]:
        p.rect(747,y,444,3,'#f1d6ad')
    p.label(969,338,'WALTON’S  5-10','DejaVu Sans Condensed',50,'#fff8de','bold',1.4)
    for x in range(745,1190,23):
        p.rect(x,368,23,38,'#aa2623')
        p.rect(x,368,23,4,'#de5745')
        p.rect(x,372,2,33,'#8e191d')
    p.rect(745,406,447,9,'#702528')
    p.save('walmart_museum')


if __name__ == '__main__':
    draw()
