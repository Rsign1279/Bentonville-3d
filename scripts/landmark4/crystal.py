"""Crystal Bridges. Coordinates in the existing local ENU frame.

Control rails were redrawn over the project's July 2025 NAIP sheet and
existing OSM shell. See docs/crystal4.md for limits of the reconstruction.
"""
from math import pi, sin, cos, atan2
import numpy as np
from scipy.interpolate import CubicSpline

VIEWS = [
    dict(id='crystal_dusk', eye=[1058,2286.59,83.04], target=[1068,2116.88,12.81], fov=46.64, light='dusk'),
    dict(id='crystal_day', eye=[1111.56,2186.45,111.03], target=[1036.46,2033.94,9.46], fov=45.52, light='day'),
]


def rail(points):
    """Arc-length controls on a roof edge or the center of a walkway."""
    a=np.asarray(points,float)
    t=np.r_[0,np.linalg.norm(np.diff(a,axis=0),axis=1).cumsum()]
    return CubicSpline(t/t[-1],a,bc_type='natural')


def build(m):
    stone=m.mat('Ozark limestone','#d4cdbb',pattern='concrete')
    fair=m.mat('Gallery concrete','#abaeaa',pattern='concrete')
    joint=m.mat('Panel reveals','#656d70',pattern='metal')
    gravel=m.mat('Ballast','#9da3a3',pattern='roof')
    cash=m.mat('Copper standing seam','#82675e',.49,.48,pattern='metal')
    cool=m.mat('Patinated ribs','#48626b',.38,.57,pattern='metal')
    patina=m.mat('Weathered copper','#696366',.46,.41,pattern='metal')
    zinc=m.mat('Rolled flashing','#c1c7c7',.35,.37)
    sun=m.mat('Rooflight baffles','#f6dfbe',.34,.2,.65)
    skylit=m.mat('Gallery skylight','#aac3cb',.28,.08,1.0,pattern='glass')
    timber=m.mat('Laminated pine','#ae7035',.62)
    bronze=m.mat('Bronze mullion','#49372e',.41,.52)
    shadow=m.mat('Shaded undercroft','#34494d',pattern='concrete')
    glass=[m.mat('Gallery glass '+str(k),col,.21,.15,g,'glass')
           for k,(col,g) in enumerate([('#52646b',.96),('#38454a',.51),('#555b5a',1.38)])]
    warm=m.mat('Path lanterns','#ebd69e',.29,.1,1.5)
    brick=m.mat('Weathering steel','#8b4f32',.6,.25)
    lawn=m.mat('Planted embankment','#618044',pattern='grass')
    pine=[m.mat('Canopy '+str(k),col) for k,col in enumerate(
          ('#244d36','#486a30','#627e3f','#334f23','#345d39','#78934e'))]

    def solid(mat,points,faces):
        """Use right handed winding even where rail stations run in reverse."""
        x=np.asarray(points)
        tri=np.asarray(faces,dtype=int)
        a,b,c=(x-x[0])[tri].transpose(1,0,2)
        if (a*np.cross(b,c)).sum()<0:
            tri=tri[:,::-1]
        m.mesh(mat,x.tolist(),tri.tolist())

    def patch(mat,func,n,k,depth):
        # Closed thickened skin with a shared tessellation across all four returns.
        grid=[func(i/n,j/k) for i in range(n+1) for j in range(k+1)]
        top=np.array(grid)
        h=len(grid)
        v=np.vstack([top,top-[0,0,depth]])
        f=[]
        def face(a,b,c,d):
            f.extend(((a,b,c),(a,c,d)))
        w=k+1
        for i in range(n):
            for j in range(k):
                a=i*w+j
                face(a,a+w,a+w+1,a+1)
                face(a+h,a+h+1,a+w+h+1,a+w+h)
        for j in range(k):
            a=n*w+j
            face(j,j+1,j+1+h,j+h)
            face(a,a+h,a+1+h,a+1)
        for i in range(n):
            a=i*w
            b=a+k
            face(a,a+h,a+h+w,a+w)
            face(b,b+w,b+h+w,b+h)
        solid(mat,v,f)

    def skin(mat,p,q,low,high,w=.16):
        x,y=(p+q)*.5
        d=q-p
        m.box(mat,(x,y,(low+high)*.5),(np.linalg.norm(d)+.01,w,high-low),atan2(d[1],d[0]))

    def support(xy,start,end,axis,sizes,finish=stone):
        # End walls taper above the service deck.
        across=np.array([-axis[1],axis[0]])
        def ring(z,s):
            a,b=s
            return [[*(xy+i*axis*a+j*across*b),z] for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        verts=ring(start,sizes[0])+ring(end,sizes[1])
        faces=[[0,2,1],[0,3,2],[4,5,6],[4,6,7]]
        for j in range(4):
            k=(j+1)%4
            faces.extend([[j,k,k+4],[j,k+4,j+4]])
        solid(finish,verts,faces)

    def vault(n,a,b,base,edge,rise,roof,trim,sag=0,abut=True,open_water=False):
        """Barrel vault over a lens-shaped bridge, with a bowed curtain wall."""
        first,last=rail(a),rail(b)
        def xy(u,v):
            return (1-v)*first(u)+v*last(u)
        def shell(u,v):
            z=edge+sag*(2*u-1)**2+rise*(4*v*(1-v))**.79
            return np.r_[xy(u,v),z]
        def crown(u,v):
            return shell(u,v)+[0,0,.17]
        patch(roof,shell,n,8,.54)
        # Full-depth standing seams follow the arched section on both sides.
        for j in range(n+1):
            d=.095/n if j in (0,n) else .053/n
            off=j/n
            patch(trim,lambda u,v:crown(off+(u*2-1)*d,v),1,8,.29)
        # Recessed plinth and bright trim lines under the perimeter.
        patch(fair,lambda u,v:[*xy(u,v),base],n,1,.68)
        if abut:
            for t in (0,1):
                p=xy(t,.5)
                axis=xy(1,.5)-xy(0,.5)
                axis/=np.linalg.norm(axis)
                wide=np.linalg.norm(xy(t,0)-xy(t,1))*.5
                p=p+(t*2-1)*axis*2.2
                support(p,min(m.ground(*p)-1,base-6),edge+rise-.6,axis,
                    ((4.8,wide+.95),(2.4,wide-.6)),fair)
                for side in (-1,1):
                    q=p+side*wide*.64*np.array([-axis[1],axis[0]])
                    m.box(stone,(*q,edge+rise-.38),(5.0,1.35,.62),atan2(axis[1],axis[0]))
                m.box(gravel,(*p,edge+rise-.44),(4.62,wide*1.4,.38),atan2(axis[1],axis[0]))
        for side in (0,1):
            # Glass planes lie just inside the lip of the roof.
            v=.025+.95*side
            for j in range(n):
                u,t=j/n,(j+1)/n
                p,q=xy(u,v),xy(t,v)
                h=shell((u+t)/2,v)[2]-.19
                skin(glass[(5*j+side+j//4)%3],p,q,base-.01,h,.28)
                # Visible timber frames, transoms and deck nosings.
                r,s=xy(u,side),xy(t,side)
                skin(bronze,r,s,base+1.04,base+1.1,.089)
                skin(timber,r,s,base-.21,base-.02,.24)
                top=shell(u,side)[2]-.16
                m.beam(bronze,(*r,base-.23),(*r,top),.15,.18)
                if side==0 and j%2==0:
                    m.beam(timber,(*r,base-.3),(*r,top-.22),.20,.23)
                    m.beam(sun,(*((p+q)*.5),h-.88),(*((p+q)*.5),h-.40),.15,.09)
                if open_water and side==0:
                    # Suspended gallery lights and timber banquettes behind the
                    # inside edge of the projecting roof. No human figures.
                    mid=(r+s)*.5
                    if j%3:
                        m.beam(timber,(*((r*2+s)*.3333333),base+.36),
                               (*((r+s*2)*.3333333),base+.36),.41,.47)
                    if j%4==1:
                        m.rod(bronze,(*mid,base+.18),(*mid,base+2.08),.09,5)
                        m.ball(cash,(*mid,base+2.23),(.24,.18,.35),5)
            # The northern addition can span open space. At the old bridges
            # mask the existing foundation with a recessed, dark shadow course.
            for j in range(2,n,4):
                p=xy(j/n,.021+.958*side)
                foot=min(m.ground(*p)-.32,base-.83)
                m.rod(fair,(*p,foot),(*p,base-.31),.37,8)
                m.box(stone,(*p,base-.71),(1.1,1.1,.46))
                if open_water and side==0:
                    m.rod(warm,(p[0],p[1]+.40,base-1.48),
                          (p[0],p[1]+.40,base-.77),.093,6)
            if not open_water:
                t=.031+.938*side
                for j in range(10):
                    p,q=xy(j/10,t),xy((j+1)/10,t)
                    foot=min(m.ground(*p),m.ground(*q),base-1.8)
                    skin(shadow,p,q,foot-.36,base-.66,.29)
                    skin(joint,p,q,base-1.25,base-.82,.34)

    # Control rails run west to east. Use the OSM plan to adjust the
    # north extension for displacement in the July 2025 orthophoto.
    vault(31,[(1016,2116.5),(1034,2115.9),(1054,2114.0),(1073,2110.1)],
          [(1013.4,2099.3),(1031,2093.1),(1052,2090.3),(1070.4,2090.3)],
          15.6,20.4,4.6,patina,skylit,.66)
    vault(22,[(1009.6,2019.3),(1024,2019.8),(1039,2017.9),(1055.1,2012.6)],
          [(1007.7,2004.3),(1022,1999.5),(1038,1997.2),(1052.4,1997.6)],
          17.2,23.4,3.85,cash,skylit,.44)
    vault(15,[(1009,1944.8),(1021,1945.5),(1031,1943.2)],
          [(1009.1,1917.4),(1019,1917.0),(1030.6,1916.6)],
          16.2,22.55,4.7,patina,zinc,0,False)
    # The newest gallery bridges the north court, beyond the old survey limit.
    vault(28,[(1027.2,2201.8),(1049.8,2201.4),(1068.6,2199.1),(1087.5,2192.8)],
          [(1029.2,2190.4),(1044.1,2190.7),(1060.9,2188.4),(1070.2,2186.8),(1084.2,2182.2)],
          18.72,23.00,3.05,cool,zinc,.35,True,True)

    def fan(a,b,n,z0,z1,finish=patina,wall=False,base=14.6,slope=0):
        # The inner rails of these galleries are much shorter than the outer.
        # Draw each seam between matched normalized stations, including the
        # convex western walls and the narrower pairs of east-wing arcs.
        outer,inner=rail(a),rail(b)
        def shell(u,v):
            p=(1-v)*outer(u)+v*inner(u)
            return np.r_[p,(1-v)*z0+v*z1-1.14*sin(pi*v)+slope*u]
        patch(finish,shell,n,5,1.28)
        for j in range(n+1):
            patch(zinc,lambda u,v:shell((j+(u-.5)*.072)/n,v)+[0,0,.135],1,5,.34)
        if wall:
            patch(fair,lambda u,v:[*shell(u,v)[:2],base],n,1,base-5.1)
            patch(stone,lambda u,v:[*shell(u,v)[:2],base+.36],n,1,.51)
            for s in (0,1):
                for j in range(n):
                    p=shell(j/n,s)
                    q=shell((j+1)/n,s)
                    skin(glass[(j//2+s)%3] if s else stone,p[:2],q[:2],base+.15,p[2]-.34,.33)
                    m.beam(bronze if s else joint,(*p[:2],base+.07),p,.18,.38)
                    h=base+(p[2]-base)*.67
                    skin(bronze if s else joint,p[:2],q[:2],h,h+.088,.41)
                    skin(stone,p[:2],q[:2],p[2]-1.35,p[2]-.91,.52)
            for t in (0,1):
                p,q=shell(t,0),shell(t,1)
                skin(fair,p[:2],q[:2],base-.02,min(p[2],q[2])-.32,.5)

    # North extension, west bank. Fan-shaped southern skylight and bowstring roof.
    fan([(1013.5,2192),(1006.5,2175),(1003.2,2156.9),(1003,2141.1),(1004,2118.9)],
        [(1029.9,2191.5),(1026.1,2159),(1020.4,2124.3),(1018.1,2117.7)],29,26.7,22.85,cool,True,15.7)
    fan([(1043.1,2185),(1046.7,2176.8),(1054,2173.15),(1061.8,2175.0),(1068.1,2181.1)],
        [(1050.8,2190.8),(1053,2189.7),(1055,2188.82),(1057,2189.2),(1061.8,2189.5)],
        17,17.1,22.9,cool,True,10.8)
    # Older wings. Leave a central lightwell between the two west roof runs.
    fan([(1001.4,2093.7),(996.1,2080),(994.1,2065.8)],
        [(1017.4,2092.8),(1017.1,2066.6)],13,23.7,21.3)
    fan([(994.1,2054.4),(995.1,2039.3),(998.9,2027.2)],
        [(1016.9,2056.1),(1013.8,2024.9)],14,23.4,21.4)
    for x,z,w in ((996.9,22.96,5.7),(1013.7,21.63,6.45)):
        m.box(patina,(x,2060.5,z-.6),(w,12,1.2))
        for y in np.arange(2055.35,2066,2.02):
            m.box(zinc,(x,y,z+.05),(w,.14,.18))
    m.box(shadow,(1004.97,2060.5,20.91),(10.2,11.0,.52))
    for x in (999.82,1010.31):
        m.box(fair,(x,2060.5,21.65),(.46,11.7,1.5))
    fan([(1071.5,2087),(1088,2081.1),(1099.9,2066),(1104.3,2049)],
        [(1067.8,2069.8),(1076,2065.3),(1081.2,2058.2),(1083.6,2049.5)],
        22,24.4,22.7)
    fan([(1102.9,2041.4),(1099,2031.6),(1087.2,2019.2),(1072,2011.8),(1062.9,2010.8)],
        [(1089.3,2041.2),(1077,2036.9),(1068,2028.9),(1064,2021.1),(1062.1,2015.1)],
        16,23.85,22.8)
    fan([(1056.5,1989),(1053.1,1968),(1056,1949),(1065,1925),(1076.9,1908.6)],
        [(1073,1985),(1071.6,1968),(1074.2,1948),(1079.9,1933),(1088.5,1918.3)],
        28,33.5,35.7,cash,False,14.6,-3.8)

    def hall(origin,heading,dx,dy,bottom,roof,rows=1,clerestory=False):
        angle=np.deg2rad(heading)
        c,s=cos(angle),sin(angle)
        i=np.array([c,s])
        j=np.array([-s,c])
        def point(x,y,z):
            return (*((x*i+y*j)+origin),z)
        def block(mat,x,y,z,w,d,h):
            m.box(mat,point(x,y,z),(w,d,h),angle)
        block(fair,0,0,(bottom+roof)/2,dx,dy,roof-bottom)
        block(gravel,0,0,roof+.12,dx-.48,dy-.48,.31)
        # Board-formed courses on the two short walls and the pond elevation.
        for k in range(1,int((roof-bottom)/1.36)+1):
            z=roof-k*1.36
            block(joint,0,0,z,dx+.12,dy+.12,.109)
        for side in (-1,1):
            block(stone,0,side*dy*.5,roof+.14,dx+.39,.31,.78)
            block(stone,side*dx*.5,0,roof+.14,.31,dy+.39,.78)
        for level in range(rows):
            z=roof-3.64-5.19*level
            for k in range(3):
                y=dy*((k+.5)/3-.5)
                block(glass[1 if k==1 else 0],-dx*.5,y,z,.57,dy*.243,2.68)
                block(stone,-dx*.5-.17,y,z-1.56,1.38,dy*.248,.26)
                block(joint,-dx*.5-.17,y,z+1.43,1.21,dy*.248,.19)
                for t in np.linspace(-dy*.121,dy*.121,1+max(2,round(dy*.243/1.47))):
                    block(bronze,-dx*.5-.32,y+t,z,.16,.12,2.8)
        if clerestory:
            block(skylit,0,0,roof+1.09,dx-1.93,dy-1.62,1.86)
            for k in range(20):
                y=(dy-1.16)*((k+.5)/20-.5)
                block(fair,0,y,roof+1.9,dx-1.51,1.12,1.42)
                block(zinc,0,y,roof+2.69,dx-1.28,1.18,.18)
                block(sun,0,y+.605,roof+2.25,dx-1.93,.11,.15)
            for side in (-1,1):
                for x in np.arange(-dx*.5+1.12,dx*.5-.84,1.73):
                    block(joint,x,side*(dy/2-.73),roof+1.21,.095,.19,1.94)
                block(bronze,0,side*(dy/2-.73),roof+1.85,dx-1.91,.21,.14)

    # Recent expansion to the east. The clerestories are separate solids.
    hall((1091.78,2150.1),-8.25,25.38,64.72,4.1,27.1,2,True)
    hall((1098.3,2191.5),-8.25,22.76,21.62,3.9,23.53)
    hall((1098.41,2193.1),-8.25,15.10,12.39,23.17,26.0,0)
    hall((1105.10,2197.5),-8.25,10.7,10.18,8.2,20.1,0)
    hall((1020.84,2198.4),-3.8,14.26,15.51,7.21,21.88,0)
    hall((1020.42,2214.86),-3.8,15.91,20.38,7.28,20.95,0)
    hall((1087.98,2112.64),-8.25,24.15,17.71,12.5,28.58,1)
    hall((1095.1,2115.07),-8.25,7.68,7.36,28.2,35.18,0)
    hall((1005.5,2104.8),-8.25,15.78,24.73,11.1,20.7,0)
    hall((1003.6,2017.3),-8.25,19.08,19.9,11.4,21.34,0)
    hall((1090.65,1970.2),-8.25,25.8,22.93,20,35.42,1)
    hall((1078.3,1994.6),-8.25,10.05,9.1,23,36.62,0)
    # Glass tower to the south, facing the pond and access court.
    m.rod(skylit,(1079.7,1996,19.4),(1079.7,1996,37.45),5.68,24)
    for t in np.linspace(0,2*pi,24,endpoint=False):
        x,y=1079.7+5.66*cos(t),1996+5.66*sin(t)
        m.rod(joint,(x,y,19.8),(x,y,37.73),.105,6)
    for z in [24.64,28.7,32.74,37.28]:
        m.rod(fair,(1079.7,1996,z),(1079.7,1996,z+.39),5.88,24)

    # Walks follow OSM ways 1538472252–55, 1539609917–18 and 1538472251.
    # Use the same surface interpolator as the local rendering grid. At the
    # two trusses, lift the grade between bank endpoints to span the water.
    def walk(xy,width,steps,truss=False,lights=False,finish=stone):
        c=rail(xy)
        df=c.derivative()
        def curve(u,side=0):
            x,y=df(u)
            return c(u)+np.array([-y,x])*(side*width/np.hypot(x,y))
        def z(u,side=0):
            if truss:
                p=(1-u)*m.ground(*c(0))+u*m.ground(*c(1))
                return p+.43+sin(pi*u)*.82
            return m.ground(*curve(u,side))+.195
        patch(finish,lambda u,v:[*curve(u,v-.5),z(u,v-.5)],steps,1,.52)
        for s in (-.48,.48):
            for k in range(steps):
                u,v=k/steps,(k+1)/steps
                a,b=curve(u,s),curve(v,s)
                za,zb=z(u,s),z(v,s)
                if truss:
                    m.beam(brick,(*a,za-.28),(*a,za+1.38),.125)
                    m.beam(brick,(*a,za+1.31),(*b,zb+1.31),.15)
                    m.beam(brick,(*a,za-.16),(*b,zb-.16),.21,.38)
                    m.beam(brick,(*a,za+1.25*(k%2)),(*b,zb+1.25*(1-k%2)),.12)
                if lights and k%2==0:
                    h=1.43 if truss else .44
                    if not truss:
                        m.rod(joint,(*a,za-.17),(*a,za+h),.065,5)
                    m.ball(warm,(*a,za+h),(.146,.146,.185),5)
    walk([(1041.4,2226.7),(1041.2,2204),(1032.8,2168.6),(1032,2152.6),
          (1036.7,2142.4),(1049,2134.6)],3.6,34,lights=True)
    walk([(1049,2134.6),(1063.9,2122.2)],2.81,10,True,True,timber)
    walk([(1063.9,2122.2),(1074.2,2115.8)],2.98,6)
    walk([(1041.3,2205.5),(1055.2,2209.9),(1068.6,2220.2)],3.3,13,lights=True)
    walk([(1068.6,2220.2),(1082.2,2236.7)],3.6,11,True,False,timber)
    walk([(1085.3,2240.5),(1093.5,2219.9),(1095.3,2204.5)],4.2,17)
    walk([(1044,2152),(1052,2149),(1057,2160),(1050,2168),(1033,2166)],2.6,14)
    walk([(1102,2060.2),(1098.9,2072),(1108.7,2076.6),(1109.9,2080.2),
          (1108.4,2090.1),(1109.1,2110.1),(1117.3,2116.2)],2.76,28)
    walk([(1000.2,2005.9),(999.7,1984.5),(996.5,1966.3),(986.2,1944.2),(970,1917.2)],
         2.63,29)
    # Low terraced garden. Concentric courses and a slender podium at the
    # point selected from the circular pattern visible in the 2025 sheet.
    x,y=1051.5,2157.9
    g=m.ground(x,y)
    for i,(r,f) in enumerate([(11.26,fair),(10.1,stone),(9.4,gravel),(3.2,fair)]):
        m.rod(f,(x,y,g-2),(x,y,g+.28+i*.13),r,32)
    for a in np.arange(16)*pi/8:
        i,j=cos(a),sin(a)
        m.beam(fair,(x+3*i,y+3*j,g+.55),(x+9.3*i,y+9.3*j,g+.55),.18,.07)
    m.rod(bronze,(x,y,g+.43),(x,y,g+1.51),.73)
    m.ball(cash,(x,y,g+2.47),(.98,.54,1.31))
    # Lanterns and stone edging in the landscaped court.
    for i,(x,y) in enumerate([(1034,2134),(1047,2130),(1031,2179),(1049,2178),
                              (1081,2221),(1092,2207),(1082,2157),(1077,2130),
                              (1084,2183),(1108,1983),(1098,1940),(1092,2144)]):
        g=m.ground(x,y)
        m.rod(joint,(x,y,g-.15),(x,y,g+4.8),.097,6)
        m.ball(warm,(x,y,g+4.81),(.29,.29,.34),5)
        m.box(bronze,(x,y,g+5.15),(.53,.53,.12))
    # Lower court and colonnade centered on Museum Way. The raised horseshoe
    # reaches over the approach, separated from the retained traffic surface.
    arc=rail([(1118.1,1949.1),(1108.2,1956.3),(1104.9,1968.5),
              (1109.1,1980.3),(1120.1,1986.9),(1132.1,1986.6)])
    velocity=arc.derivative()
    def canopy(u,v,z):
        i,j=velocity(u)
        return [*(arc(u)+np.array([-j,i])*((v-.5)*5.87/np.hypot(i,j))),z]
    shade=max(m.ground(*arc(t)) for t in np.linspace(0,1,20))+5.51
    patch(stone,lambda u,v:canopy(u,v,shade),30,1,.74)
    patch(gravel,lambda u,v:canopy(u,v*.93+.035,shade+.08),30,1,.16)
    for t in np.linspace(0,1,11):
        x,y=canopy(t,.94,0)[:2]
        m.rod(fair,(x,y,m.ground(x,y)-.5),(x,y,shade-.24),.42,8)
    # Pavers on the parking side. Do not replace the mapped traffic lane.
    for j in range(11):
        x,y=1112.7+1.89*j,1936.9-2.18*j
        h=m.ground(x,y)
        m.box(stone,(x,y,h+.185),(5.08,.101,.07),.714)

    # Inlaid field of pale paving on each apron and retained planting islands.
    # Controls bound existing paths, leaving the original north channel open.
    def terrace(a,b,finish):
        p,q=rail(a),rail(b)
        def pt(u,v):
            x,y=p(u)*(1-v)+q(u)*v
            return x,y,m.ground(x,y)+.089
        patch(finish,pt,11,3,.35)
    terrace([(1025,2123),(1028,2146),(1031,2162),(1035,2183)],
            [(1039,2127),(1050,2145),(1054,2164),(1050,2182)],lawn)
    terrace([(1043,2200),(1042,2211),(1043,2224),(1041,2235)],
            [(1063,2206),(1066,2218),(1061,2227),(1058,2234)],lawn)
    terrace([(1075,2178),(1073,2155),(1072,2132)],
            [(1083,2181),(1080,2154),(1079,2133)],stone)
    terrace([(1094,2210),(1090,2223),(1089,2229)],
            [(1106,2211),(1103,2224),(1095,2233)],stone)
    # Broad stair and alternating plane joints below the gallery.
    for k in range(9):
        x,y=1088.42+.41*k,2196.05+1.13*k
        z=m.ground(x,y)
        m.box(fair,(x,y,z+.08),(7.1,.9,.38),-.152)
    # Riverbank talus and new low planting. Keep additions small and
    # distributed irregularly along the planted rather than paved margins.
    rng=np.random.default_rng(8240824)
    for k in range(85):
        f=rng.uniform()
        if k<41:
            x,y=1061.1+f*10.1+rng.normal(0,.78),2201.7+f*14.1+rng.normal(0,.61)
            r=rng.uniform(.18,.66)
            m.ball(stone if k%4==0 else fair,(x,y,m.ground(x,y)+r*.11),
                   (r*1.25,r*.84,r*.77),5)
        else:
            x,y=1035.2+f*8.54+rng.normal(0,1.05),2134.1+f*11.2+rng.normal(0,.71)
            r=rng.uniform(.25,.76)
            m.ball(pine[k%6],(x,y,m.ground(x,y)+r*.64),(r,r*.87,r),5)
    # Canopy detail is anchored to a sample of the existing forest instances.
    # Each lobe is a low-poly extension of an individual tree's lower foliage.
    rng=np.random.default_rng(8240824)
    with np.load('derived/full_trees.npz') as trees:
        v=trees['v']
        keep=(np.abs(v[:,0]-1050)<173)&(v[:,1]>1735)&(v[:,1]<2220)&(trees['h']>8)
        stems=np.c_[v[keep],trees['r'][keep],trees['h'][keep]]
    for x,y,z,r,h in stems:
        if (997<x<1116 and 2116<y<2210) or (1013<x<1073 and 1980<y<2118):
            continue
        # More lobes along the ravine shoulders than in the far background.
        if abs(x-1050)<121 and 1875<y:
            n=2
        else:
            n=1
        a=rng.uniform(0,pi)
        kind=rng.integers(0,len(pine))
        for j in range(n):
            dx,dy=cos(a+j*pi),sin(a+j*pi)
            d=r*rng.uniform(.42,.92)
            size=min(h*.31,r*rng.uniform(.98,1.44))
            zh=z+min(h-size,h*rng.uniform(.5,.77))
            m.ball(pine[(kind+j)%len(pine)],(x+d*dx,y+d*dy,zh),
                   (size,size*rng.uniform(.77,1.25),size*1.04),5)
