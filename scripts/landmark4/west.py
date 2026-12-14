"""Bentonville West, south courtyard and bus loop. All units are metres.

The survey geometry is the authority for the plan and roof. Local XY origin
is the point (900,900) of the project's 60 cm NAIP sheet. Image 7 was used
for the relative arrangement of materials and props only.
"""
from math import atan2, cos, pi, sin
from pathlib import Path

import numpy as np
import shapely as sh

VIEWS = [dict(id='west_court', eye=[-7440,1460,87.7],
              target=[-7361.64,1550.98,59.8], fov=24.23, light='day')]
ORIGIN = np.array([-7356., 1564.])
ROT = -.0357
ROOT = Path(__file__).resolve().parents[2]


def shell():
    # Collapse the straight wall subdivisions in the delivered 32 m version.
    with np.load(ROOT / 'derived/west.npz') as data:
        walls = data['v'][data['f'][data['mat'] == 2].reshape(-1, 6)]
    xy = walls[:, 5, :2].astype(float) - ORIGIN
    outline = sh.Polygon(xy).simplify(.002)
    assert outline.is_valid and outline.exterior.is_ccw
    points = np.array(outline.exterior.coords)
    # Start on the southern tip to make the edge register deterministic.
    points = np.roll(points[:-1], -np.argmin(points[:-1, 1]), axis=0)
    assert len(points) == 58 and np.linalg.norm(points[45]-[.07,23.56]) < .02
    return np.vstack((points, points[0]))


def palette(m):
    # Original colours selected by eye. Exposed panel finish differs from
    # both the cooler shaded soffits and the galvanized roof flashing.
    return {k:m.mat(k, '#'+c, r, mt, e, p) for k,c,r,mt,e,p in [
        ('clay', 'b35638', .84,0,0,'brick'),
        ('zinc', '94909a', .5,.22,0,'metal'),
        ('reveal', '47474c', .58,.22,0,None),
        ('sill', 'c4bbb3', .48,.21,0,None),
        ('porcelain', 'e3e3e4', .53,.17,0,'metal'),
        ('membrane', 'ded7c9', .8,.02,0,'roof'),
        ('glazing', '87aba1', .18,.29,.08,'glass'),
        ('shade', '213444', .22,.32,.035,'glass'),
        ('frame', '262933', .54,.42,0,None),
        ('paving', 'c2bcb4', .87,0,0,'concrete'),
        ('tar', '55545b', .84,0,0,'asphalt'),
        ('stripe', 'f1ead7', .77,0,0,None),
        ('yellow', 'eeb347', .68,0,0,None),
        ('bus', 'ffaa1b', .4,.12,0,None),
        ('emergency', 'b9352e', .34,.15,.05,None),
        ('blue', '264d77', .51,.2,0,None),
        ('plant', '425736', .95,0,0,None),
        ('linden', '7d8d43', .92,0,0,None),
        ('bark', '604839', .88,0,0,None),
        ('lamp', 'ffdfa9', .35,0,.65,None),
        ('unit', '969988', .68,.1,0,'metal'),
        ('turf', '808847', .96,0,0,'grass'),
        ('deep', '5a723b', .95,0,0,None)
    ]}


def _p(x,y,z):
    return (ORIGIN[0]+x, ORIGIN[1]+y, z)


def _frame(m, o, angle):
    c,s=cos(angle),sin(angle)
    def point(u, v, z):
        return _p(o[0]+u*c-v*s, o[1]+v*c+u*s,z)
    def box(mat, u, v, z, a, b, h):
        m.box(mat, point(u,v,z), (a,b,h), angle)
    return point, box


def elevations(m,mat,outline):
    # Height plateaux are the elevations of the finished roof lips, sampled
    # by wall group, in the project vertical datum (NAVD88 minus 350).
    for i,(a,b) in enumerate(zip(outline,outline[1:])):
        ang=atan2(*(b-a)[::-1])
        length=np.linalg.norm(b-a)
        p,box=_frame(m,a,ang)
        L=length*.5
        roof=73.4
        if i in (0,1,6,10,11,12,13):roof=73.86
        if i in (15,16):roof=68.55
        if i in (29,30,31,33):roof=74.95
        if i==32:roof=69.8
        if i==54:roof=76.0
        if i==55:roof=69.55
        z0=min(m.ground(*p(u,0,0)[:2]) for u in (0,L,length))-.46
        # The old thin wall courses project as far as 177 mm. The new
        # rainscreen and brick veneer cover those courses without removing
        # the underlying measured geometry or changing the visitor index.
        box(mat['clay'],L,-.091,(roof+z0)/2,length+.04,.218,roof-z0)
        box(mat['sill'],L,-.130,roof+.04,length+.12,.34,.096)
        box(mat['reveal'],L,-.183,roof-.06,length+.09,.215,.100)
        if i in (45,46,47,48,49):
            if i==45:
                # Main canopy and recessed glazed vestibule, supported by
                # six structural columns. The parapet contains four lights.
                box(mat['reveal'],16.2,-1.5,68.15,32.4,3.07,.28)
                box(mat['zinc'],16.2,-1.5,70.76,32.4,3.08,5.03)
                box(mat['membrane'],16.2,-1.49,73.3,32.6,3.34,.21)
                box(mat['porcelain'],18.35,-3.088,70.82,26.03,.176,3.54)
                for j in range(4):
                    u=8.48+j*6.56
                    box(mat['reveal'],u,-3.20,71.0,3.24,.086,.56)
                    for s in (-1,1):
                        box(mat['glazing'],u+.799*s,-3.24,71.,1.525,.062,.43)
                for j in range(6):
                    u=1.05+j*6.
                    g=m.ground(*p(u,-2.67,0)[:2])
                    box(mat['sill'],u,-2.70,(g+67.98)*.5,.255,.258,68.1-g)
                    box(mat['reveal'],u,-2.70,67.85,.4,.38,.32)
                    if j<5:
                        box(mat['lamp'],u+3,-1.8,68.0,1.2,.25,.05)
                for j in range(24):
                    u=.854+j*1.32
                    box(mat['frame'],u,-.249,65.73,1.32,.144,4.8)
                    box(mat['shade'],u,-.331,65.33,1.226,.039,3.19)
                    box(mat['glazing'],u,-.334,67.47,1.23,.056,.93)
                    box(mat['sill'],u,-.36,63.93,1.255,.048,.3)
                    if j%6 in (2,3):
                        box(mat['sill'],u,-.37,64.93,.99,.09,.046)
                        box(mat['sill'],u+(.52 if j%6==2 else -.52),-.37,65.03,.053,.075,.75)
            elif i==46:
                for j in range(4):
                    box(mat['shade'],1.7+j*1.03,-.214,69,1.0,.05,.65)
            continue
        if i in (35,39,43,52,8,3,4):
            # Short connecting glazed bridges and low doors.
            upper=i in (35,39,43,52)
            for j in range(max(1,int(length/1.26))):
                u=.68+j*1.26
                box(mat['frame'],u,-.235,65.59,1.24,.12,3.84)
                box(mat['shade'],u,-.32,65.69,1.15,.07,3.35)
                box(mat['sill'],u,-.347,66.32,1.24,.070,.07)
                if upper:
                    box(mat['shade'],u,-.281,70.,1.215,.185,2.73)
            continue
        if length < 14:continue
        if i in (16,32):continue
        hero=i in (37,41,50,54)
        # Wide grey ribbed siding with exposed red end bays and a brick plinth.
        w=min(length*.71,length-5)
        if i==41:w=30.6
        if i==50:w=27.0
        if i==54:w=38.
        mid=L+(.6 if i==50 else 0)
        skin_low=64.44
        box(mat['reveal'],mid,-.224,(skin_low+roof)/2,w+.12,.083,roof-skin_low)
        box(mat['zinc'],mid,-.262,(skin_low+roof)/2,w,.122,roof-skin_low-.082)
        box(mat['sill'],mid,-.303,roof+.044,w+.08,.155,.1)
        if hero:
            # Just the panel joints get relief. Narrow corrugation is shaded.
            for j in range(1,int(w/2.75)):
                u=mid-w/2+w*j/int(w/2.75)
                box(mat['reveal'],u,-.321,(skin_low+roof)/2,.025,.03,roof-skin_low-.11)
        count=5 if i==41 else (4 if i==50 else max(1,int(w/6.2)))
        spaces=np.linspace(mid-w*.38,mid+w*.38,count) if count>1 else [mid]
        for j,u in enumerate(spaces):
            for k,z in enumerate((65.51,70.05)):
                if z+1>roof:continue
                box(mat['frame'],u,-.337,z,2.21,.15,1.70)
                box(mat['glazing'] if (j+k)%4 else mat['shade'],u,-.411,z,2.115,.046,1.59)
                if hero:
                    box(mat['reveal'],u,-.437,z,.042,.063,1.63)
                    box(mat['reveal'],u,-.441,z+.405,2.135,.06,.046)
                    box(mat['sill'],u,-.408,z-.860,2.268,.239,.065)
                    box(mat['reveal'],u,-.405,z+.845,2.279,.2,.095)
        for u in (mid-w/2-1.1,mid+w/2+1.1):
            if .4<u<length-.4:
                box(mat['frame'],u,-.239,66.99,.15,.178,.29)
                box(mat['lamp'],u,-.326,66.91,.135,.123,.13)
        if hero:
            for u in (mid-w/2-3,mid+w/2+2.5):
                if 1.4<u<length-1.4:
                    for z in (65.4,70.05):
                        box(mat['frame'],u,-.212,z,2.04,.13,1.625)
                        box(mat['shade'],u,-.28,z,1.97,.054,1.547)
                        box(mat['sill'],u,-.305,z-.81,2.115,.169,.079)
                        box(mat['frame'],u,-.307,z,.049,.05,1.57)


def roofs(m,mat):
    # Photographic roof-light ridges and equipment rows fitted to the peaks
    # of the 8 m survey shell (1.12 m roof spacing).
    p,box=_frame(m,(0,0),ROT)
    for x,y,w,h in [(-74,49,9.4,15),(-55,49,9.6,15),(-16,49,10.5,15),
                    (4,49,10.8,15),(34,49,10.6,15),(44,24,10.72,14.8),
                    (59,36,22,37),(26.65,-31.84,14.65,12.82)]:
        box(mat['porcelain'],x,y,74.55,w,h,3.29)
        box(mat['membrane'],x,y,76.28,w+.35,h+.34,.24)
        box(mat['sill'],x,y-h/2-.05,75.98,w+.4,.15,.20)
    box(mat['unit'],25.45,-22.24,74.79,3.68,10.86,3.11)
    box(mat['membrane'],25.45,-22.24,76.39,3.87,11,.176)
    for x,y,angle in [(-93.,36.0,0),(-34.3,36.2,0),(25.5,36.0,0),
                      (51.05,-17.4,pi/2),(51.35,24.,pi/2)]:
        q,unit=_frame(m,np.array(p(x,y,0)[:2])-ORIGIN,ROT+angle)
        # The sparse perimeter samples of the ventilation plant are
        # interpolated into the roof. Enclose that envelope in a stepped curb.
        unit(mat['membrane'],0,0,73.85,20.78,9.76,1.92)
        unit(mat['reveal'],0,0,74.77,19.39,8.45,1.14)
        unit(mat['unit'],0,0,75.57,18.44,7.22,2.53)
        unit(mat['sill'],0,0,76.89,18.76,7.466,.175)
        for j in range(8):
            u=2.265*(j-3.5)
            unit(mat['reveal'],u,-3.63,75.93,.035,.09,1.913)
            unit(mat['sill'],u+.19,-3.67,75.89,.108,.123,.345)
            if j%2:
                unit(mat['reveal'],u-.71,-3.645,75.94,1.2,.084,.985)
                for f in range(4):
                    unit(mat['unit'],u-.71,-3.684,75.54+.229*f,1.18,.084,.108)
        for j in range(5):
            u=2.85*(j-2)
            m.rod(mat['frame'],q(u,0,76.92),q(u,0,77.05),1.06,10)
            m.rod(mat['reveal'],q(u,0,77.01),q(u,0,77.095),.938,10)


def grade(m,x,y):
    return m.ground(x+ORIGIN[0],y+ORIGIN[1])


def sheet(m,mat,rows,up=.055,thick=.16):
    # Closed ribbon evaluated at each station on the selected terrain mesh.
    # Use the same diagonal on the underside to avoid terrain folds.
    top=[]
    for a,b in rows:
        for x,y in (a,b):
            top.append(_p(x,y,grade(m,x,y)+up))
    n=len(top)
    points=np.vstack((np.asarray(top),np.asarray(top)-[0,0,thick]))
    faces=[]
    for i in range(0,n-2,2):
        faces.extend([
                        (i,i+1,i+3,i+2),(i+n+2,i+n+3,i+n+1,i+n),
                        (i,i+2,i+n+2,i+n),(i+3,i+1,i+n+1,i+n+3)])
    faces.extend([(0,n,n+1,1),(n-2,n-1,n+n-1,n+n-2)])
    m.mesh(mat,points,faces)


def densify(path,step=4):
    path=np.asarray(path)
    out=[]
    for a,b in zip(path,path[1:]):
        n=int(np.ceil(np.max(np.abs(b-a))/step))
        out.extend(np.linspace(a,b,n,endpoint=False))
    return np.vstack((out,path[-1][None]))


def surface(m,mat,rows,up=.058,lanes=12):
    rows=densify(rows)
    cells=np.linspace(rows[:,0],rows[:,1],lanes+1)
    for j in range(lanes):
        sheet(m,mat,zip(cells[j],cells[j+1]),up,up+.17)


def paint(m,mat,path,width=.10,up=.112,thick=.075,step=4):
    path=densify(path,step)
    d=np.diff(path,axis=0)
    d/=np.linalg.norm(d,axis=1)[:,None]
    d=np.vstack((d[:1],d[:-1]+d[1:],d[-1:]))
    v=np.column_stack((-d[:,1],d[:,0]))
    v*=width*.5/np.linalg.norm(v,axis=1)[:,None]
    sheet(m,mat,zip(path+v,path-v),up,thick)


def works(m,mat):
    # Northern bend stationing from the July 2025 NAIP, then the straight
    # runs south on either side of the marked bus apron.
    apron=[
        [(-38.8,-135.1),(10.7,-136.6)],[(-35.7,-40.7),(13.86,-42.3)],
        [(-30,-35),(14.0,-36)],[(-24,-29),(14.18,-30)],
        [(-19,-24),(14.4,-25)],[(-17.5,-21.0),(14.4,-22.5)],
        [(-17.6,-17.5),(13.8,-19)],[(-18.45,-15.0),(13.,-16.55)],
        [(-19.85,-12.9),(11.4,-14.25)],[(-23.3,-11.2),(9.45,-12.15)],
        [(-27.6,-10.9),(7.4,-10.6)],[(-27.6,-8.3),(4.5,-8.3)],
        [(-27.5,-5.5),(1.5,-6.1)],[(-27.35,-3.4),(-4.,-4.19)]]
    surface(m,mat['tar'],apron)
    road=[[(-27.6,-10.9),(-27.35,-3.4)],[(-53,-10.4),(-53.,-3.)],
          [(-91,-9.1),(-91,-1.35)],[(-133,-7.55),(-132.8,-.24)]]
    surface(m,mat['tar'],road,.061,3)
    surface(m,mat['tar'],[[(-53,-10.46),(-60,-10.20)],
                           [(-53.15,-18),(-60.4,-17.6)],
                           [(-57.1,-129),(-64.3,-128.62)]],.066,3)
    bend=[p[0] for p in apron[:-3]]+[(-43,-10.65),(-49,-10.5),(-51.35,-11.2),
                                      (-52.6,-12.7),(-53.1,-15.3),(-54.13,-44),(-56.9,-121.)]
    rhs=[p[1] for p in apron]
    paint(m,mat['paving'],bend,.37,.192,.29)
    paint(m,mat['paving'],rhs,.38,.194,.29)
    paint(m,mat['paving'],[(-44,-2.98),(-27.35,-3.4),(-4.,-4.19)],.36,.185,.28)
    # Forecourt, walk to classroom wings and curving front edge walk.
    surface(m,mat['paving'],[[(-9.3,-3.7),(-9.,25.0)],[(13.8,-4.65),(15.1,23.7)],
                               [(17.7,2.95),(18.53,23.4)],[(31.4,2.7),(32.2,22.6)],
                               [(39.4,2.4),(40.1,22.6)]],.117,8)
    paint(m,mat['paving'],[(-9.27,8.3),(-25.,7.66),(-44.,6.95),(-54.07,5.8)],2.2,.112,.27)
    paint(m,mat['paving'],[(18,2),(16,-2.55),(15.44,-6),(15.29,-21.0),
                           (14.72,-38),(14.54,-42.02),(36.6,-42.74)],1.62,.14,.29)
    paint(m,mat['paving'],rhs[2:]+[(-9.5,-4.1),(-43.4,-3.)],1.04,.165,.31)
    for i in range(6):
        x=-5.3+3.20*i
        paint(m,mat['sill'],[(x,-3.0),(x+.60,17.6)],.035,.135,.065)
    for i in range(6):
        y=-1.9+3.32*i
        paint(m,mat['sill'],[(-9.,y),(15.,y-.927)],.037,.138,.073)
    # Green islands. Their edge runs meet the surveyed curb tangents.
    lawn=[ [(-56.2,-96.),(-37.75,-96.)],[(-54.2,-43),(-36.25,-42.75)],
           [(-53.8,-35),(-30.7,-35.58)],[(-53.5,-28),(-23.8,-28.8)],
           [(-53.32,-22.0),(-18.47,-23.)],[(-53.08,-17.5),(-17.9,-18.65)],
           [(-52.5,-13.58),(-18.6,-15.68)],[(-50.,-11.75),(-21.6,-12.46)],
           [(-47.5,-10.78),(-24.2,-11.4)] ]
    surface(m,mat['turf'],lawn,.057,8)
    surface(m,mat['turf'],[[(-44.,-2.70),(-9.65,-3.25)],[(-45.,.5),(-9.52,.33)],
                           [(-46.,4.7),(-9.43,4.1)],[(-46.3,19.1),(-9.18,17.88)],
                           [(-46.,25.5),(-9.07,24.0)]],.04,9)
    surface(m,mat['turf'],[[(14.1,-40.3),(18.18,-40.7)],[(14.72,-20.6),(18.61,-20.6)],
                           [(14.65,-6.2),(18.95,-6.6)],[(14.44,3.3),(19.69,3.07)]],.063,3)
    surface(m,mat['paving'],[[(-5,-4.19),(14.77,-5.37)],[(1.52,-6.03),(14.63,-6.32)],
                             [(4.55,-8.26),(14.63,-8.47)],[(9.48,-12.26),(14.72,-12.44)],
                             [(13.01,-16.57),(14.94,-16.85)]],.079,4)
    # Marked stalls run across the bus park. Keep white bay dividers,
    # amber curb-side diagonals and dashed center paint separate.
    for j in range(22):
        x=-35.6-.149*j
        y=-43.-4.34*j
        paint(m,mat['stripe'],[(x,y),(x+48.97,y-1.63)],.118,.1,.10)
        paint(m,mat['yellow'],[(x+.12,y-4.15),(x+4.3,y-.21)],.113,.114,.105)
        for k in range(3):
            u=x+12.8+k*11.97
            v=y-.033*(u-x)-.08
            paint(m,mat['stripe'],[(u,v),(u-.12,v-2.15)],.136,.106,.096)
    paint(m,mat['yellow'],[(-31.43,-42.94),(-34.46,-136.05)],.116,.123,.107)
    # Diagonal yellow bus noses are visible at the turn in the reference.
    for j in range(6):
        x=-35.45+4.2*j
        y=-43.2-.145*j
        paint(m,mat['yellow'],[(x,y),(x+13.40,y+12.93)],.145,.116,.115)
    # Keep paint on the apron and off the grass.
    for i in range(13):
        x=-93+i*3.06
        paint(m,mat['stripe'],[(x,3.7-.035*(x+93)),(x+.23,10.3-.035*(x+93))],.115,.036,.094)


def coach(m,mat):
    """Original school bus study in the west diagonal. Station +u to the nose."""
    a=.927
    x,y=-25.82,-47.85
    p,box=_frame(m,(x,y),a)
    z=grade(m,x,y)+.1
    box(mat['frame'],0.,0.,z+.64,11.2,2.29,.44)
    box(mat['bus'],-.48,0,z+1.77,10.56,2.45,2.42)
    box(mat['bus'],5.20,0,z+1.12,.99,2.28,1.3)
    box(mat['bus'],-.45,0,z+3.047,10.70,2.25,.215)
    box(mat['yellow'],-.43,0,z+3.156,10.43,1.74,.096)
    for s in [-1,1]:
        for j in range(12):
            u=-5.26+.846*j
            box(mat['frame'],u,1.226*s,z+2.08,.789,.041,1.084)
            box(mat['shade'],u,1.252*s,z+2.082,.723,.03,.939)
            box(mat['sill'],u,1.275*s,z+2.237,.751,.015,.024)
        for h in (.865,1.227,1.489):
            box(mat['frame'],-.429,1.234*s,z+h,10.56,.055,.078)
        box(mat['frame'],-5.76,.604*s,z+2.147, .092,.976,.937)
        box(mat['shade'],-5.812,.604*s,z+2.147,.05,.894,.856)
        for v in (.196,.425,.954):
            m.rod(mat['emergency'],p(-5.76,v*s,z+2.736),p(-5.86,v*s,z+2.736),.088,8)
        for u in (-3.54,4.071):
            m.rod(mat['frame'],p(u,s*.80,z+.513),p(u,s*1.299,z+.513),.542,16)
            m.rod(mat['unit'],p(u,s*1.283,z+.513),p(u,s*1.325,z+.513),.285,12)
            m.rod(mat['frame'],p(u,s*1.313,z+.513),p(u,s*1.364,z+.513),.157,10)
        for h in (.96,1.28):
            m.rod(mat['emergency'],p(-5.73,.965*s,z+h),p(-5.837,.965*s,z+h),.117,10)
        box(mat['shade'],4.801,s*.57,z+2.16,.085,1.05,1.17)
        box(mat['lamp'],5.68,s*.894,z+1.13,.174,.34,.214)
        box(mat['frame'],4.76,s*1.28,z+2.46,.08,.77,.064)
        box(mat['frame'],4.73,s*1.64,z+2.24,.152,.146,.471)
    box(mat['frame'],-5.807,0,z+.563,.185,2.47,.254)
    box(mat['frame'],-5.784,0,z+1.192,.096,.974,.945)
    box(mat['bus'],-5.836,0,z+1.192,.067,.912,.84)
    box(mat['stripe'],-5.93,-.537,z+.593,.040,.45,.186)
    box(mat['frame'],5.72,0,z+1.21,.076,1.08,.72)
    box(mat['frame'],5.72,0,z+.634,.186,2.40,.156)
    for h in range(5):
        box(mat['sill'],5.763,0,z+.989+.108*h,.049,1.025,.065)


def furnishings(m,mat):
    for i in range(1,13):
        x=-7.62+i*1.63
        y=-2.51-x*.036
        g=grade(m,x,y)
        m.rod(mat['sill'],_p(x,y,g+.02),_p(x,y,g+.93),.106,9)
        m.rod(mat['stripe'],_p(x,y,g+.895),_p(x,y,g+1.015),.109,9)
    for x,y in [(-54.5,-1.25),(-38.05,-44.4),(-39,-77),(-40.12,-108),
                (16.,-70.),(15.,-116.),(-96,4.7),(-61.,-18),(-108.,-4.)]:
        z=grade(m,x,y)
        p,box=_frame(m,(x,y),ROT)
        m.rod(mat['paving'],p(0,0,z-.12),p(0,0,z+.83),.29,10)
        m.rod(mat['unit'],p(0,0,z+.70),p(0,0,z+8.25),.090,8)
        box(mat['reveal'],0,0,z+8.145,.034,2.14,.085)
        for j in (-1,1):
            box(mat['reveal'],0,1.08*j,z+8.17,.45,.768,.143)
            box(mat['lamp'],0,1.067*j,z+8.075,.38,.657,.08)
    for k in range(3):
        x=11.72
        y=7.5+2.14*k
        z=grade(m,x,y)
        p,box=_frame(m,(x,y),ROT)
        m.rod(mat['sill'],p(0,0,z-.075),p(0,0,z+.31),.22,8)
        m.rod(mat['sill'],p(0,0,z+.23),p(0,0,z+9.8+.65*(k==1)),.065,8)
        m.ball(mat['unit'],p(0,0,z+9.79+.65*(k==1)),.12,5)
    # Tubular cobalt picnic tables in the shade of the overhang.
    for i in (4,10,16,22,28):
        x,y=i,18.4-.035*i
        z=grade(m,x,y)+.123
        p,box=_frame(m,(x,y),ROT)
        box(mat['blue'],0.,0.,z+.75,1.92,.675,.059)
        for side in (-1,1):
            box(mat['blue'],0.,.68*side,z+.44,1.92,.267,.068)
            box(mat['frame'],.68*side,0,z+.4,.060,1.47,.071)
            for end in (-1,1):
                m.rod(mat['blue'],p(.68*side,.53*end,z-.068),p(.68*side,.237*end,z+.741),.044,6)
    # Young trees on the planted strip in front of the south facade.
    for j,(x,y,h) in enumerate([(-63,12,4.8),(-44,14,4.2),(-32.6,13.4,4.03),
                              (-18.95,14.2,3.7),(-31.6,1.5,4.4),(-43.18,-19.9,4.1),
                              (17.63,-15.4,3.8),(17.35,-29.2,4.2)]):
        z=grade(m,x,y)
        m.rod(mat['bark'],_p(x,y,z-.11),_p(x,y,z+.085),.771,10)
        m.rod(mat['bark'],_p(x,y,z+.044),_p(x,y,z+.785*h),.082,7)
        for k in range(5):
            u=x+.538*cos(k*2*pi/5+j)
            v=y+.538*sin(k*2*pi/5+j)
            m.rod(mat['bark'],_p(x,y,z+h*.4),_p(u,v,z+h*.67),.046,6)
            m.ball(mat['linden' if k%2 else 'deep'],_p(u,v,z+h*(.693+.073*cos(k))),(.592,.570,.824),8)
        m.ball(mat['linden'],_p(x,y,z+h-.62),(.67,.623,.89),8)
    # Double paint marks made from original line segments, with digits
    # following the edge of the long transverse parking bays.
    seg=[((0,0),(1,0)),((1,0),(1,.5)),((1,.5),(1,1)),((1,1),(0,1)),
         ((0,1),(0,.5)),((0,.5),(0,0)),((0,.5),(1,.5))]
    lookup=['012345','12','01346','01236','1256','02356','023456','012','0123456','012356']
    for i in range(13):
        x=-22.-.147*i
        y=-45.4-4.34*i
        for k,digit in enumerate(str(10+2*i)):
            for j in lookup[int(digit)]:
                p,q=seg[int(j)]
                paint(m,mat['stripe'],[(x+1.12*b,y+1.04*k-.74*a) for a,b in (p,q)],.108,.114,.119)
    # Blue wayfinding panel at the tip of the median.
    x,y=-25.42,-20.47
    p,box=_frame(m,(x,y),ROT)
    z=grade(m,x,y)
    box(mat['paving'],0,0,z+.337,.45,1.8,.622)
    box(mat['reveal'],0,0,z+.979,.244,1.58,.856)
    box(mat['sill'],0,0,z+1.395,.281,1.59,.080)


def canopy():
    """Elevated first returns in the eastern woods and north street strip."""
    from ground import ground
    from scipy.ndimage import maximum_filter
    import laspy
    hits=np.zeros((451,370))
    with laspy.open(ROOT/'raw/west/383000_4026000.laz',laz_backend=laspy.LazBackend.Lazrs) as src:
        for q in src.chunk_iterator(500000):
            sel=((q.X>38372300)&(q.Y>402668100)&(q.X<38400000)&(q.Y<402696000))
            sel &= ((np.asarray(q.number_of_returns)>1)&(np.asarray(q.return_number)==1)&
                    (~np.asarray(q.withheld,bool))&~np.isin(q.classification,[7,18]))
            if not np.any(sel):continue
            x,y=q.X[sel]*.01,q.Y[sel]*.01
            h=q.Z[sel]*.01-ground(x,y,8)
            keep=(h>3.5)&(h<22.)
            np.maximum.at(hits,((y[keep]-4026564).astype(int),(x[keep]-383644).astype(int)),h[keep])
    centers=(maximum_filter(hits,size=11)==hits)&(hits>0)
    yy,xx=np.where(centers)
    assert 115<len(xx)<190
    return zip(xx+.5,yy+.5,hits[yy,xx])


def backdrop(m,mat):
    for j,(x,y,h) in enumerate(canopy()):
        z=grade(m,x,y)
        m.rod(mat['bark'],_p(x,y,z-.34),_p(x,y,z+h*.74),.02*h,5)
        for k in range(3):
            a=2.094*k+j
            c=mat[('plant','deep','linden')[(j+k//2)%3]]
            m.ball(c,_p(x+.133*h*sin(a),y+.133*h*cos(a),z+h*(.61+.055*k)),
                   (.237*h,.238*h,.28*h),5)
    # Roof massing of the northern streets. Traces are in the registered
    # project's west.jpg sheet, with simplified eaves and hip ridges.
    groups=[
        ([(191,254),(231,254),(277,254),(320,255),(363,253),(400,255),
          (445,257),(483,257),(525,261),(567,260),(607,253),(648,262),
          (688,264),(731,260),(768,255),(810,258),(848,265),(885,264),
          (928,268),(966,268),(1004,259),(1047,265),(1083,266),(1126,265)],18),
        ([(167,154),(208,152),(247,144),(284,145),(323,151),(362,150),
          (402,153),(444,153),(483,153),(520,158),(561,156),(601,158),
          (642,159),(680,159),(715,162),(759,155),(799,167),(838,162),
          (873,159),(916,162),(954,162),(990,162),(1033,163),(1062,164)],17),
        ([(1114,98),(1151,103),(1188,99),(1226,103),(1265,103),
          (1304,102),(1341,106),(1383,109),(1422,105),(1458,110)],17),
        ([(1534,y) for y in (601,647,689,722,765,807,859,904,943,979,1019)],16)]
    for group,w in groups:
        for i,(u,v) in enumerate(group):
            x,y=.60*(u-900),.60*(900-v)
            a=ROT+pi/2 if u>1500 else ROT
            p,box=_frame(m,(x,y),a)
            z=grade(m,x,y)
            eave=z+3.75
            h=w*(1.19-.077*(i%3))
            box(mat['clay' if i%3 else 'unit'],0.,0.,z+1.35,w-.72,h-.88,4.79)
            verts=[p(s*w,t*h,eave+d) for s,t,d in [
                (-.5,-.5,-.12),(.5,-.5,-.12),(.5,.5,-.12),(-.5,.5,-.12),
                (0,-.27,3.2),(0,.27,3.2)]]
            m.mesh(mat['reveal' if i%4 else 'zinc'],verts,[(0,3,2,1),(0,1,4),
                   (1,2,5,4),(2,3,5),(3,0,4,5)])


def build(m):
    mat=palette(m)
    elevations(m,mat,shell())
    roofs(m,mat)
    works(m,mat)
    coach(m,mat)
    furnishings(m,mat)
    backdrop(m,mat)
