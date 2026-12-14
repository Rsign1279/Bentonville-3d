"""Bentonville High School campus. All dimensions are metres east, north, up.

The shell control points are local projections of the project's two school
outlines. The elevations in WINGS come from the existing lidar roof mesh.
See docs/bhs4.md for the interpretation of the photographed elevation.
"""
from math import sin, cos, pi, atan2, hypot, ceil
import numpy as np

VIEWS = [
    dict(id='bhs_aerial', eye=[1746,-1382,930], target=[1746.54,-1364,46], fov=41.1, light='day'),
    dict(id='bhs_entry', eye=[1708,-1363,47.7], target=[1723,-1385,51], fov=38, light='day'),
]

# Segment controls follow the anti-clockwise exterior rings of OSM
# w952075842 (including Arend Arts Center) and north wing w952075843.
# Roof edge, base course and classroom bay count for the long walls.
WINGS = [
    ((1651.919,-1504.881),(1651.141,-1531.443),56.15,46.45,4),
    ((1651.141,-1531.443),(1663.370,-1531.716),56.15,46.35,2),
    ((1663.327,-1536.697),(1736.426,-1538.855),56.15,46.30,12),
    ((1736.426,-1538.855),(1736.866,-1524.327),56.05,46.30,2),
    ((1753.956,-1524.871),(1753.625,-1539.279),51.60,46.18,2),
    ((1753.625,-1539.279),(1762.387,-1539.764),51.60,46.10,1),
    ((1762.250,-1542.858),(1774.171,-1543.416),51.60,46.00,2),
    ((1774.171,-1543.416),(1774.599,-1530.563),51.60,46.00,2),
    ((1774.599,-1530.563),(1794.781,-1531.467),51.60,46.00,2),
    ((1800.480,-1537.262),(1799.915,-1564.825),56.50,46.00,5),
    ((1799.915,-1564.825),(1871.329,-1566.850),56.25,45.95,13),
    ((1871.329,-1566.850),(1872.373,-1536.087),56.45,45.95,5),
    ((1858.358,-1519.771),(1859.811,-1467.545),56.50,45.85,10),
    ((1868.794,-1465.448),(1869.985,-1429.361),59.10,45.50,3),
    ((1869.985,-1429.361),(1852.597,-1428.969),60.36,45.50,2),
    ((1852.474,-1431.641),(1838.427,-1431.035),67.55,45.50,1),
    ((1838.364,-1431.777),(1815.803,-1430.999),59.37,45.50,3),
    ((1779.077,-1438.422),(1763.298,-1437.828),53.38,45.95,2),
    ((1763.298,-1437.828),(1762.544,-1469.782),53.30,46.00,4),
    ((1738.706,-1469.121),(1739.266,-1447.072),56.08,46.50,3),
    ((1739.266,-1447.072),(1666.465,-1444.851),56.09,46.45,13),
    ((1666.475,-1443.276),(1654.046,-1441.813),56.09,46.45,2),
    ((1654.046,-1441.813),(1650.051,-1475.258),56.11,46.40,5),
    ((1650.051,-1475.258),(1646.527,-1504.725),57.83,46.60,4),
    ((1716.579,-1322.266),(1724.563,-1322.476),58.85,46.00,1),
    ((1722.573,-1396.341),(1749.129,-1397.002),59.25,45.92,4),
    ((1751.483,-1395.367),(1756.686,-1395.542),58.83,45.90,1),
    ((1758.801,-1398.675),(1809.132,-1399.963),58.84,45.80,9),
    ((1809.608,-1405.072),(1822.079,-1405.337),59.04,45.50,2),
    ((1826.423,-1402.396),(1826.891,-1386.314),59.05,45.50,3),
    ((1819.445,-1386.111),(1820.653,-1339.196),58.95,45.50,8),
    ((1805.790,-1336.350),(1781.727,-1300.994),58.78,45.70,7),
    ((1780.740,-1300.982),(1768.161,-1309.480),58.76,45.65,2),
    ((1768.161,-1309.480),(1761.989,-1300.528),58.76,45.80,2),
    ((1761.989,-1300.528),(1717.222,-1299.309),58.78,45.90,8),
    ((1717.222,-1299.309),(1716.579,-1322.266),58.74,46.10,4),
]


def palette(m):
    m.mat('Umber brick','824f3e',pattern='brick')
    m.mat('Clay courses','aa5b41',pattern='brick')
    m.mat('Rust brick','875044',pattern='brick')
    m.mat('Pilaster','66372b',pattern='brick')
    m.mat('Upper panel','ddd8c8',.52,.12,pattern='metal')
    m.mat('Hem','b9b6ad',.48,.22,pattern='metal')
    m.mat('Ivory','fff9e7',.46,.22)
    m.mat('Sill','ddbd92',pattern='concrete')
    m.mat('Atrium','365366',.19,.32,.12,'glass')
    m.mat('Windows','6f8f85',.17,.26,.09,'glass')
    m.mat('Warm light','ffe3ad',.28,.07,1.1,'glass')
    m.mat('Dark glass','314a43',.23,.29,.07,'glass')
    m.mat('Steel','282d32',.33,.68)
    m.mat('Tiger amber','e7a533',.41,.15)
    m.mat('Fire lane','b13f35',.85)
    m.mat('Concrete','c7b9a4',pattern='concrete')
    m.mat('Pavement','5b5b58',pattern='asphalt')
    m.mat('Parking paint','f8f5de',.83)
    m.mat('Accessibility','3f7db2',.78)
    m.mat('Galvanized','979b96',.54,.36,pattern='metal')
    m.mat('Tree bark','63492e')
    m.mat('Lawn','82914f',pattern='grass')
    m.mat('Boxwood','506331',.91)
    m.mat('Pale car','e9ebdf',.29,.34)
    m.mat('Silver car','8b949b',.28,.36)


class Wall:
    """Wall coordinates from the left jamb, positive depth towards viewer."""
    def __init__(self,m,p,q,grade):
        self.m=m
        self.x,self.y=p
        self.z=grade
        self.skin=0
        u,v=q[0]-p[0],q[1]-p[1]
        self.width=hypot(u,v)
        self.angle=atan2(v,u)
        self.c=u/self.width
        self.s=v/self.width

    def pos(self,u,h,d):
        d+=self.skin
        return (self.x+self.c*u+self.s*d,self.y+self.s*u-self.c*d,self.z+h)

    def box(self,mat,u,h,d,w,H,D):
        self.m.box(mat,self.pos(u,h,d),(w,D,H),self.angle)

    def text(self,s,u,h,d,size,finish='Ivory'):
        self.m.text(finish,s,self.pos(u,h,d),size,self.angle)

    def beam(self,mat,a,b,depth,w):
        self.m.beam(mat,self.pos(*a,depth),self.pos(*b,depth),w)


def classrooms(m):
    for i,(p,q,top,z,n) in enumerate(WINGS):
        wall=Wall(m,p,q,z)
        wall.skin=.106
        w=wall.width
        h=top-z
        two=h>7.65
        panels=3.55 if h>11 else (1.43 if two else .81)
        brick_top=h-panels
        # Carry the new skin down to the existing shell even on sloped sites.
        wall.box('Rust brick' if i%3 else 'Umber brick',w/2,(brick_top-1.45)/2,-.021,
                 w-.018,brick_top+1.45,.275)
        wall.box('Upper panel',w/2,h-panels/2,.009,w-.012,panels,.26)
        for a in (.55,brick_top-.53):
            wall.box('Clay courses',w/2,a,.123,w-.014,.32,.071)
        wall.box('Sill',w/2,brick_top,.144,w+.04,.125,.107)
        wall.box('Hem',w/2,h-.09,.173,w+.05,.215,.176)
        if two:
            wall.box('Clay courses',w/2,3.98,.124,w-.014,.55,.072)
        hall=h>15
        for j in range(n):
            u=(j+.5)*w/n
            ww=min(w/n*.71,3.7)
            if i in (13,14,15,16):
                ww=1.31
            if i==20:
                # West gym north wall is visible from the J St parking court.
                wall.box('Clay courses',u-w/(2*n)+.21,brick_top/2,.157,
                         .46,brick_top,.164)
            for k in range((2 if two else 1) if not hall else 1):
                sill=1.34+4.15*k
                hh=1.62
                mat='Warm light' if (i*19+j+k)%11==0 else ['Dark glass','Windows','Atrium'][(j+i+k)%3]
                center=sill+hh/2
                wall.box('Ivory',u,center,.154,ww+.105,hh+.10,.103)
                wall.box(mat,u,center,.201,ww,hh,.091)
                wall.box('Sill',u,sill-.103,.199,ww+.158,.137,.207)
                if ww>=2:
                    wall.box('Ivory',u,center,.255,.067,hh,.076)
                if i in (20,25,27):
                    wall.box('Ivory',u,center+.25,.257,ww,.046,.08)
            if two and j%3==0:
                wall.box('Hem',u-w/(2*n)+.125,h-panels/2,.157,.052,panels,.076)


def school_front(m):
    front=Wall(m,(1724.563,-1322.476),(1722.573,-1396.341),45.92)
    box=front.box
    front.skin=.106
    w=front.width
    # The west elevation, including the gray high bay above the upper ribbon.
    box('Umber brick',w/2,4.15,-.01,w,9.75,.291)
    box('Upper panel',w/2,10.95,-.01,w-.01,3.85,.318)
    for i in range(9):
        box('Hem',w/2,9.35+i*.402,.157,w-.012,.018,.022)
    for u in np.arange(.33,w-.1,4.62):
        box('Hem',u,10.95,.155,.024,3.8,.033)
    box('Ivory',w/2,9.012,.173,w+.013,.094,.171)
    for h,width in ((.27,.22),(3.73,.56),(8.55,.43)):
        box('Clay courses',w/2,h,.141,w-.01,width,.08)
    for x in np.arange(1,40,6):
        for h in (1.75,6.15):
            box('Ivory',x+2,h,.161,3.65,1.65,.11)
            box('Windows',x+2,h,.225,3.53,1.54,.085)
            box('Sill',x+2,h-.96,.184,3.73,.245,.214)
            for dx in (-.55,.55):
                box('Ivory',x+2+dx,h,.282,.072,1.64,.089)
        box('Clay courses',x-.22,4.5,.136,.46,8.92,.087)
    # Two pairs of separate windows at the left of reference 6.
    for x in (49.39,52.13):
        for h in (1.92,5.89):
            box('Dark glass',x,h,.163,1.44,1.59,.091)
            box('Windows',x,h,.228,1.22,1.45,.083)
            for dx in (-.636,.636):
                box('Ivory',x+dx,h,.264,.05,1.49,.079)
            box('Ivory',x,h+.746,.263,1.32,.054,.083)
            box('Sill',x,h-.889,.197,1.47,.25,.237)
    # Low relief metal letters fixed to a darker offset backplate.
    for s,x,h,size in [('BENTONVILLE',55.31,7.24,.362),('HIGH SCHOOL',55.35,6.824,.35),
                       ('1801',56.47,6.305,.365)]:
        front.text(s,x+.032,h-.042,.145,size,'Steel')
        front.text(s,x,h,.17,size)
    # Slightly projecting two-storey band of glazing. The two horizontal
    # bands have separate sill, fascia, mullions and setback depths.
    x0,x1=57.87,72.34
    dx=x1-x0
    c=(x0+x1)*.5
    box('Pilaster',c,1.88,.229,dx+.27,3.76,.282)
    box('Steel',c,1.812,.362,dx+.056,3.282,.096)
    box('Sill',c,7.03,.198,dx+.1,.331,.182)
    box('Steel',c,6.01,.203,dx,1.751,.112)
    def slots(h,hh,depth,n,door=False):
        step=dx/n
        for j in range(n):
            mid=x0+(j+.5)*step
            finish=['Windows','Dark glass','Windows','Atrium','Dark glass'][(j+(1 if door else 0))%5]
            box(finish,mid,h,depth,step-.061,hh,.064)
            if door:
                box('Ivory',mid,h-.168,depth+.059,step,.052,.071)
                box('Ivory',mid,h-hh*.5,depth+.068,step,.109,.071)
                if j in (6,7,8,9):
                    box('Steel',mid,h-.054,depth+.103,step-.068,.069,.088)
                    box('Hem',mid+(-.39 if j%2 else .39),h-.07,depth+.159,.037,.388,.057)
            if j==0 or j==n-1:
                for k in range(7):
                    box('Hem',mid,h+hh*(k-3)/8,depth+.048,step-.097,.024,.041)
        for j in range(n+1):
            box('Ivory',x0+j*step,h,depth+.049,.059,hh+.092,.063)
        for sign in (-1,1):
            box('Ivory',c,h+sign*hh*.5,depth+.062,dx+.032,.066,.076)
    slots(6.046,1.507,.258,14)
    slots(1.465,2.56,.421,14,True)
    box('Sill',c,5.163,.211,dx+.083,.196,.227)
    box('Ivory',c,3.061,.406,dx,.591,.098)
    # Match the entrance lettering without tracing any logo from the image.
    front.text('HOME OF THE TIGERS',65.77,3.074,.465,.317,'Steel')
    for x in (58.52,59.77,61.02,69.14,70.38,71.62):
        box('Windows',x,3.066,.466,1.154,.46,.052)
    for j in range(13):
        box('Steel',58.092+1.166*j,3.637,.435,.92,.143,.16)
    box('Clay courses',73.175,4.224,.157,.811,8.401,.141)
    for x,h in ((53.46,3.51),(72.99,3.4),(67.97,7.758)):
        box('Steel',x,h,.282,.307,.233,.297)
        box('Warm light',x,h-.126,.309,.231,.043,.201)
    for h in (1.072,1.63):
        box('Steel',50.76,h,.195,.267,.179,.11)


def entrance_court(m):
    # Add the visible metalwork to the original Arend glazing instead of
    # replacing the lidar roof or its copper-colored framing.
    front=Wall(m,(1815.827,-1427.605),(1797.450,-1427.322),45.87)
    w=front.width
    b=front.box
    b('Steel',w/2,2.09,.223,w-.4,4.161,.217)
    for i in range(12):
        mid=(i+.5)*(w-.61)/12+.305
        b('Atrium',mid,1.69,.344,(w-.61)/12-.11,3.011,.124)
        b('Warm light' if i%3 else 'Dark glass',mid,3.68,.352,(w-.61)/12-.11,.734,.129)
        for z in (.26,1.295,3.19):
            b('Hem',mid,z,.42,(w-.61)/12-.01,.087,.093)
        b('Steel',mid-(w-.61)/24,2.146,.421,.118,3.968,.102)
        b('Hem',mid+.454*(-1)**i,1.53,.516,.047,.568,.045)
    b('Steel',w/2,4.21,1.188,w+.243,.291,2.62)
    b('Hem',w/2,4.262,2.504,w+.408,.151,.133)
    for j in range(5):
        b('Warm light',1.82+j*3.674,4.059,2.503,2.092,.053,.103)
    for h in (5.58,7.413,10.1,11.851):
        b('Steel',w/2,h,.19,w,.102,.175)
    # Three rounded returns. Roof samples measured along the original facade.
    returns=[(1797.45,-1427.322),(1794.84,-1427.72),(1792.62,-1428.64),
             (1791.56,-1429.19),(1787.53,-1429.47),(1784.2,-1429.74),
             (1782.8,-1432.39),(1780.4,-1431.5),(1779.43,-1434.74),(1779.08,-1438.42)]
    for p,q in zip(returns,returns[1:]):
        f=Wall(m,p,q,45.83)
        if 1.4<f.width<3.32:
            f.box('Hem',f.width/2,6.73,.135,.121,12.47,.198)
            f.box('Warm light',f.width/2,1.55,.177,.037,1.742,.068)

    # Rooftop plant is registered to the same ADOP / NAIP control points
    # used in scripts/places.py, fitted over existing vent caps.
    for x,y,h in [(240,209,56.65),(364,213,56.66),(345,241,56.66),
                  (290,256,56.57),(290,282,56.63),(235,330,56.65),
                  (357,333,56.63),(476,218,53.61),(469,236,55.43),
                  (471,319,55.49),(528,218,53.56),(666,253,57.44),
                  (666,314,57.47),(586,380,56.80),(665,382,56.79),
                  (604,346,57.35),(563,218,59.46),(589,362,57.31)]:
        px,py=1580+x*390/950,-1380-y*390/950
        m.box('Galvanized',(px,py,h-.127),(3.01,1.684,1.442),-.03)
        m.box('Hem',(px,py,h+.625),(3.09,1.78,.111),-.03)
        for u in (-.74,.74):
            m.rod('Steel',(px+u,py,h+.67),(px+u,py,h+.76),.555,10)
            m.rod('Galvanized',(px+u,py,h+.75),(px+u,py,h+.786),.114,7)
        for a in (-1,1):
            m.box('Steel',(px+1.498*a,py-.0449*a,h+.163),(.064,1.381,.421),-.03)


def stripe(m,mat,p,q,w,lift,depth=.14,step=5):
    """Follow the terrain on both sides of a strip. The return joins the turf."""
    n=max(1,ceil(hypot(q[0]-p[0],q[1]-p[1])/step))
    d=np.subtract(q,p)
    off=np.array([-d[1],d[0]])*(.5*w/np.linalg.norm(d))
    xy=np.linspace(p,q,n+1)[:,None,:]+off[None,None,:]*np.array([-1,1])[None,:,None]
    z=np.array([m.ground(*v) for v in xy.reshape(-1,2)]).reshape(-1,2)+lift
    pts=[]
    faces=[(3,2,1,0)]
    for i,(pair,g) in enumerate(zip(xy,z)):
        for k in range(4):
            j=0 if k in (0,3) else 1
            pts.append((*pair[j],g[j]-(depth if k<2 else 0)))
            if i:
                a=4*i-4+k
                b=4*i-4+(k+1)%4
                faces.append((a,b,b+4,a+4))
    faces.append((4*n,4*n+1,4*n+2,4*n+3))
    m.mesh(mat,pts,faces)


def paving(m):
    wall=Wall(m,(1724.563,-1322.476),(1722.573,-1396.341),45.92)
    def strip(mat,d,w,lift,a=3.,b=76.8,step=5,depth=.16):
        stripe(m,mat,wall.pos(a,0,d)[:2],wall.pos(b,0,d)[:2],w,lift,depth,step)
    strip('Pavement',15.44,8.09,.081,3,81)
    strip('Concrete',9.39,4.08,.139,3,82)
    strip('Fire lane',11.408,.237,.194,3,82)
    for u in (27.7,50.2,66.3):
        x,y,_=wall.pos(u,0,11.526)
        m.text('Parking paint','FIRE LANE',(x,y,m.ground(x,y)+.138),.066,wall.angle)
    # Lawns, expansion joints and the door landing stop at the fire lane.
    strip('Lawn',3.735,7.394,.114,3,61.95)
    strip('Lawn',3.74,7.39,.114,72.68,77.17)
    strip('Concrete',3.862,7.459,.149,61.95,72.68)
    for u in np.arange(4,80.6,2.13):
        stripe(m,'Hem',wall.pos(u,0,7.42)[:2],wall.pos(u,0,11.29)[:2],.022,.15,.048)
    for u in (62.29,64.46,66.63,68.8,70.97):
        stripe(m,'Hem',wall.pos(u,0,.56)[:2],wall.pos(u,0,7.45)[:2],.022,.161,.048)
    # Street crossings in the J Street arrival court and the east garage lot.
    for x,y,n,a in [(1753.1,-1411.3,13,-.029),(1826.5,-1415.28,11,-.025),
                    (1663.7,-1405.7,10,pi/2-.028),(1702.9,-1405.9,9,pi/2-.028),
                    (1763.34,-1552.25,8,.49),(1914.52,-1519.26,8,pi/2-.027)]:
        for j in range(n):
            mid=np.array([x,y])+(j-(n-1)/2)*np.array([sin(a),cos(a)])*.945
            ax=1.62*np.array([cos(a),-sin(a)])
            stripe(m,'Parking paint',mid-ax,mid+ax,.423,.177,.179)
    stripe(m,'Concrete',(1752.86,-1395.89),(1752.26,-1408.51),4.92,.161,.248)
    stripe(m,'Concrete',(1751.72,-1419.78),(1751.02,-1467.72),3.88,.152,.228)
    stripe(m,'Concrete',(1797.99,-1424.531),(1816.43,-1424.92),4.66,.251,.361)
    # Lamp standards along the photographed curb and lot planting islands.
    for x,y,h in [(1714.76,-1350.62,5.04),(1727.55,-1401.4,4.25),
                  (1742.61,-1401.91,4.25),(1788,-1403.11,4.25),
                  (1704.61,-1432.1,5.7),(1758.64,-1423.8,5.7),
                  (1736.16,-1424.39,5.7),(1867.04,-1426.75,5.1),
                  (1661.65,-1382.81,7.56),(1664.55,-1261.42,7.56),
                  (1951.72,-1488.13,7.56),(1988.39,-1543.81,7.56)]:
        ground=m.ground(x,y)
        m.rod('Concrete',(x,y,ground-.255),(x,y,ground+.637),.251,8)
        m.rod('Steel',(x,y,ground+.622),(x,y,ground+h),.093,8)
        m.box('Steel',(x,y,ground+h),(.36,1.81,.201),-.035)
        for side in (-.602,.602):
            m.box('Warm light',(x,y+side,ground+h-.089),(.312,.55,.078),-.035)
    # Plantings occupy lawn beds behind the sidewalk.
    for x,y in [(1718,-1349.23),(1718.52,-1334.47),(1725,-1401.44),
                (1739.86,-1401.91),(1784.35,-1402.75),(1795.08,-1402.47),
                (1767.34,-1426.9),(1849.98,-1410.48),(1879.14,-1425.52)]:
        z=m.ground(x,y)
        m.rod('Tree bark',(x,y,z-.147),(x,y,z+2.44),.102,6)
        for c in range(5):
            a=2*pi*c/5
            m.ball('Boxwood',(x+.78*cos(a),y+.78*sin(a),z+2.71+.18*sin(2*a)),
                   (1.,1.09,1.32),5)
        m.ball('Lawn',(x,y,z+3.4),(1.37,1.41,1.09),5)


def gate(m):
    # Dark pickets behind the arrival court, with two gate leaves. The
    # custom heraldic cat is drawn with separate, raised steel inlays.
    p,q=(1711.882,-1398.226),(1723.052,-1398.51)
    wall=Wall(m,p,q,m.ground(*p)+.159)
    for a,b in ((0,3.11),(3.11,5.6),(5.6,8.09),(8.09,wall.width)):
        for h in (.241,1.839,2.143):
            wall.box('Steel',(a+b)/2,h,0,b-a-.062,.074,.097)
        for u in np.arange(a+.128,b-.086,.142):
            wall.box('Steel',u,1.24,0,.033,2.047,.038)
        if a in (3.11,5.6):
            wall.beam('Steel',(a+.094,.284),(b-.094,1.787),.034,.043)
    for x in (0,3.11,5.60,8.09,wall.width):
        wall.box('Steel',x,1.093,.008,.136,2.631,.178)
        wall.box('Hem',x,2.431,.008,.192,.051,.201)
    x=4.31
    h=1.349
    def medal(mat,r,y):
        m.rod(mat,wall.pos(x,h,-y),wall.pos(x,h,-y-.021),r,16)
    medal('Steel',.486,.017)
    medal('Tiger amber',.451,.036)
    medal('Steel',.414,.056)
    for s in (-1,1):
        def stroke(a,b,r=.067,d=.107,mat='Tiger amber'):
            wall.beam(mat,(x+s*a[0],h+a[1]),(x+s*b[0],h+b[1]),-d,r)
        stroke((.023,.235),(.273,.291))
        stroke((.273,.291),(.223,.07))
        stroke((.225,.07),(.309,-.02))
        stroke((.309,-.02),(.073,-.27))
        stroke((.073,-.27),(0,-.288))
        stroke((.038,.117),(.18,.174),.061)
        stroke((.118,.101),(.18,.105),.024,.113,'Ivory')
        stroke((.105,.024),(.23,.014),.053)
        stroke((.012,-.123),(.125,-.097),.061,.106,'Ivory')
        stroke((.061,-.069),(.002,-.083),.05)
        stroke((.069,.188),(.056,.252),.021,.129,'Steel')
    for a,b in [((1722.799,-1398.544),(1723.026,-1396.11)),
                ((1711.882,-1398.226),(1711.899,-1408.981)),
                ((1711.51,-1418.582),(1711.08,-1423.51))]:
        t=Wall(m,a,b,m.ground(*a))
        for u in np.arange(.04,t.width,.182):
            t.box('Steel',u,1.112,0,.043,2.14,.048)
        for y in (.226,1.88,2.113):
            t.box('Steel',t.width*.5,y,.019,t.width,.074,.058)
        t.box('Steel',t.width,1.02,.005,.133,2.56,.142)


# First and last stripe centers measured on the ADOP view. No claim is
# made that these approximate bay divisions or occupancies are current.
ROWS=[
    (1625,-1258,1621,-1376,42),(1636,-1258,1632,-1383,46),
    (1641,-1258,1637,-1383,46),(1654,-1258,1650,-1384,46),
    (1659,-1258,1655,-1384,46),(1675,-1258,1670,-1385,46),
    (1680,-1258,1675,-1385,46),(1699,-1258,1694,-1372,41),
    (1793,-1265,1859,-1345,37),(1800,-1265,1864,-1342,36),
    (1827,-1262,1858,-1300,18),(1819,-1262,1859,-1312,23),
    (1846,-1359,1845,-1399,14),(1856,-1370,1855,-1394,8),
    (1926,-1433,1968,-1434,15),(1926,-1449,1970,-1450,16),
    (1926,-1454,1978,-1455,19),(1926,-1468,1985,-1469,21),
    (1926,-1473,1991,-1474,23),(1926,-1487,1996,-1489,25),
    (1926,-1492,2008,-1494,29),(1926,-1506,2017,-1508,32),
    (1926,-1511,2028,-1513,36),(1926,-1524,2046,-1527,42),
    (1926,-1529,2057,-1532,46),(1926,-1543,2074,-1547,53),
    (1926,-1548,2080,-1552,54),(1926,-1565,2092,-1569,59),
    (1641,-1557,1740,-1560,35),(1641,-1573,1741,-1576,35),
    (1623,-1432,1621,-1532,36),(1609,-1432,1607,-1532,36),
]


def carpark(m):
    # Bond the paint to the same grade as the display paving. The
    # simplified parked silhouettes keep the wide overview affordable.
    for i,(x,y,x2,y2,n) in enumerate(ROWS):
        p,q=np.array([x,y]),np.array([x2,y2])
        stripe(m,'Pavement',p,q,5.29,.041,.209,8)
        dt=(q-p)/n
        u=dt/np.linalg.norm(dt)
        v=np.array([-u[1],u[0]])
        angle=atan2(v[1],v[0])
        for j in range(n+1):
            c=p+dt*j
            stripe(m,'Parking paint',c-2.53*v,c+2.53*v,.107,.09,.133,10)
            c=c+dt*.5
            if j>=n:continue
            if i in (7,12) and j>n-5:
                stripe(m,'Accessibility',c-2.28*v,c+2.28*v,2.35,.092,.139,10)
                if j%2:
                    for k in range(-3,4):
                        stripe(m,'Parking paint',c-u*.94+v*(k*.52-.31),
                               c+u*.94+v*(k*.52+.31),.117,.111,.083,10)
                else:
                    z=m.ground(*c)
                    m.rod('Parking paint',(*c,z+.041),(*c,z+.129),.612,14)
                    m.rod('Accessibility',(*c,z+.086),(*c,z+.146),.432,14)
                    b=c-.79*u+.67*v
                    m.rod('Parking paint',(*b,z+.039),(*b,z+.124),.195,9)
                    for a,b in [((-1,.43),(.073,.53)),((.073,.53),(.31,1.03)),
                                ((-.47,.51),(-.47,.96))]:
                        stripe(m,'Parking paint',c+u*a[0]+v*a[1],c+u*b[0]+v*b[1],.154,.167,.18,10)
                continue
            k=(i*113+j*37)%71
            if k>=10:continue
            z=m.ground(*c)
            color=['Dark glass','Pale car','Steel','Silver car','Pale car','Fire lane',
                   'Silver car','Pale car','Steel','Atrium'][k]
            length=[4.49,4.28,4.63,4.04][j%4]
            m.box(color,(*c,z+.441),(length,1.82,.94),angle)
            # Windscreen and rear glass slope between the belt and the roof.
            verts=[]
            for a,b,h in [(1.74,.859,.86),(1.034,.721,1.383)]:
                for xsign,ysign in ((-1,-1),(1,-1),(1,1),(-1,1)):
                    verts.append((*(c+v*(a*xsign)-u*(b*ysign)),z+h))
            m.mesh('Dark glass',verts,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                                       (2,3,7,6),(3,0,4,7)])
            m.box(color,(*c,z+1.401),(2.09,1.463,.094),angle)


def stadium(m):
    # ADOP yard-line registration using OSM pitch w493804031.
    p=np.array([1504.18,-1294.88])
    t=np.array([.032, .999488])
    u=np.array([t[1],-t[0]])
    for i in range(25):
        c=p+t*i*4.572
        stripe(m,'Parking paint',c-u*24.39,c+u*24.39,
               .179 if i%2 else .283,.092,.163,5)
        if i in (0,24):continue
        for sign in (-1,1):
            a=c+u*sign*6.41
            stripe(m,'Parking paint',a-.53*u,a+.53*u,.226,.092)
    for sign in (-1,1):
        a=p+u*sign*24.375
        stripe(m,'Parking paint',a,a+t*109.728,.318,.114,.163,5)
        # Tiered aluminum bench runs on the visible grandstand edges.
        for j in range(8):
            off=39.035+j*1.011
            a=p+u*sign*off+t*22.23
            b=a+t*65.3
            h=1.53+j*.54
            m.beam('Galvanized',(*a,m.ground(*a)+h),(*b,m.ground(*b)+h),1.04,.742)
            for s in (.03,.264,.5,.735,.975):
                c=a+(b-a)*s
                base=m.ground(*c)
                m.box('Steel',(*c,base+h*.5-.044),(.162,.162,h+.289),-.032)


def build(m):
    palette(m)
    classrooms(m)
    school_front(m)
    entrance_court(m)
    paving(m)
    gate(m)
    carpark(m)
    stadium(m)
