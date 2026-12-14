"""Community Center cladding and grounds in the January 2025 fitted roof frame.

The source frame and panels are documented in scripts/bcc.py and docs/bcc4.md.
All elevations below are relative to NAVD88 350 m. No photo data is embedded.
"""
from math import sin, cos, pi, radians
from random import Random
import numpy as np

VIEWS = [
    dict(id='bcc_entry',eye=[-922.824,-3690.65,48.22],target=[-949.622,-3668.137,52.43],fov=55.12,light='day'),
    dict(id='bcc_pool',eye=[-1090.029,-3583.487,41.879],target=[-1061.444,-3603.683,46.704],fov=33.90,light='day')
]
A = radians(-1.98)
C,S = cos(A),sin(A)


def at(x,y,z):
    return (x*C-y*S-1000, y*C+x*S-3700, z)


def build(m):
    rng = Random(20615)
    def dye(name,rgb,rough=.68,metal=0,glow=0,pattern=None):
        return m.mat('BCC '+name,'#'+rgb,rough=rough,metal=metal,glow=glow,pattern=pattern)

    brick=dye('Ozark brick','9b5041',pattern='brick')
    dark=dye('brick plinth','743c32',pattern='brick')
    tan=dye('upper panel','ccb18b',pattern='metal')
    cream=dye('stone courses','e1d5b9',pattern='concrete')
    teal=dye('patina','44796d',.42,.35)
    iron=dye('black steel','293336',.48,.48)
    steel=dye('satin rails','afaf9f',.34,.58)
    shadow=dye('entry shade','182328',.53)
    glass=dye('pool glazing','588290',.22,.38,.055,'glass')
    tint=dye('lobby glazing','304958',.21,.44,.09,'glass')
    gold=dye('light','ffe6b7',.32,0,1.4)
    paint=dye('painted curb','af382c')
    red=dye('flume','e51f25',.23,.075)
    seam=dye('flume flanges','98211b',.36,.19)
    cement=dye('plaza stone','c7c2b4',pattern='concrete')
    soil=dye('pine mulch','4a352b',pattern='grass')
    bark=dye('stems','766047')
    pine=dye('deep foliage','37512a')
    green=dye('fresh foliage','749735')
    lime=dye('leaf tips','a3b83f')
    yellow=dye('goldenrod','eabb38')
    rose=dye('flowers','ce5263')
    spray=dye('aerated water','e7f1f2',.25,.06,.12)
    blue=dye('glazed pots','23567c',.29,.12)
    lawn=dye('lawn','91a547',pattern='grass')

    def ground(x,y):
        return float(m.ground(*at(x,y,0)[:2]))
    def box(mat,x,y,z,sx,sy,sz,turn=0):
        m.box(mat,at(x,y,z),(sx,sy,sz),A+turn)
    def beam(mat,a,b,w,h=None):
        m.beam(mat,at(*a),at(*b),w,w if h is None else h)
    def rod(mat,a,b,r,n=8):
        m.rod(mat,at(*a),at(*b),r,n)
    def ell(mat,x,y,z,dx,dy,dz,n=6):
        m.ball(mat,at(x,y,z),(dx,dy,dz),n)
    def column(mat,x,y,z0,z1,sx,sy=None):
        box(mat,x,y,(z0+z1)*.5,sx,sx if sy is None else sy,z1-z0)
    def pole(mat,x,y,z0,z1,r,n=8):
        rod(mat,(x,y,z0),(x,y,z1),r,n)
    def quad_volume(mat,loop0,loop1):
        # Two CCW loops viewed from the end of the extrusion.
        faces=[(0,3,2,1),(4,5,6,7)]
        faces.extend((i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4))
        m.mesh(mat,[at(*p) for p in loop0+loop1],faces)

    # Deep reveals cover the earlier generalized ribbon glazing. The entrance
    # pair itself remains visible and the path to its handles remains clear.
    def panel(side,line,start,end,z0,z1,mat,d=.275,h=.13):
        center=(start+end)*.5
        L=end-start
        s=1 if side in 'EN' else -1
        if side in 'EW':
            column(mat,line+s*d,center,z0,z1,h,L)
        else:
            column(mat,center,line+s*d,z0,z1,L,h)

    def clad(side,line,a,b,base,top,beige,bands,split=None):
        # Profile follows the old measured roof plane, including changing eaves.
        def p(z,z1,mat,d=.19,h=.125):
            panel(side,line,a,b,z,z1,mat,d,h)
        p(base-2.4,base+.72,dark)
        p(base+.705,beige,brick,.196)
        if isinstance(top,tuple):
            def point(u,z,d):
                if side=='W': return (line-d,u,z)
                if side=='N': return (u,line+d,z)
                return (u,line-d,z)
            def loop(d):
                q=[point(a,beige-.02,d),point(b,beige-.02,d),point(b,top[1],d),point(a,top[0],d)]
                return list(reversed(q)) if side in 'WN' else q
            quad_volume(tan,loop(.114),loop(.25))
        else:
            p(beige-.02,top,tan,.185)
        for z,thick in bands:
            p(z,z+thick,cream,.267,.12)
        if split is not None:
            for x in split:
                panel(side,line,x-.023,x+.023,base,beige,shadow,.264,.015)

    def window(side,line,u,z0,z1,width,cols=2,transoms=(),metal=iron,door=False):
        lo=u-width*.5
        hi=u+width*.5
        def p(a,b,z,z2,mat,d,thick):
            panel(side,line,a,b,z,z2,mat,d,thick)
        p(lo-.078,hi+.078,z0-.064,z1+.064,shadow,.268,.07)
        p(lo,hi,z0,z1,glass if not door else tint,.304,.045)
        for i in range(cols+1):
            x=lo+width*i/cols
            p(x-.035,x+.035,z0-.026,z1+.027,metal,.337,.055)
        for z in (z0,*transoms,z1):
            p(lo-.03,hi+.03,z-.032,z+.032,metal,.3385,.063)
        if not door:
            p(lo-.092,hi+.092,z0-.12,z0-.021,cream,.328,.134)
        else:
            for t in (-.11,.11):
                p(u+t-.018,u+t+.018,z0+1,z0+1.44,steel,.406,.08)

    # Low approach elevation and drop-off.
    for x,y1,y2,eave in [(48.32,6.74,31.22,50.95),(45.27,48.13,92.28,51.275)]:
        clad('E',x,y1,y2,47.31,eave,49.94,[(47.93,.138),(49.875,.108)])
        groups=([8.2,13.7,18.3,23.4,25.02,26.64] if x>48 else
                [54.6,58.5,62.4,67.2,71.6,76.1,81.1,83.2,86.5,89.7])
        for j,t in enumerate(groups):
            if j in (0,2) and x>48:
                window('E',x,t,47.42,49.86,1.15,1,(48.08,49.34),cream)
            else:
                window('E',x,t,48.12,49.85,1.42 if j<2 else 1.17,1,(49.45,),cream)
        for y in ((9.82,19.1,28.88) if x>48 else (52,63.7,74.7,85.3,91.6)):
            down=x+.46
            pole(teal,down,y,ground(down,y),eave-.33,.073)
            rod(teal,(down,y,eave-.42),(x+.54,y,eave-.04),.095)
            for z in (47.84,49.78):box(iron,down,y,z,.18,.18,.043)
        for t in np.arange(y1+.4,y2,.83):
            column(cream,x+.263,t,50.02,eave-.02,.019,.018)
        box(teal,x+.42,(y1+y2)/2,eave-.095,.21,y2-y1,.18)

    # Short south and return walls.
    clad('S',6.9,13.25,48.5,47.07,(55.17,50.83),49.8,[(47.87,.135),(49.75,.10)])
    for x in (16.,19.5,23.,29.,32.5,36.,40.5,44.):
        window('S',6.9,x,48.04,49.7,2.36,2,(49.25,),cream)
    for y,a,b in [(31,45.3,48.52),(33.82,45.26,52.55)]:
        column(brick,(a+b)/2,y-.104,46.62,50.8,b-a,.21)
        for z in (48,49.9):
            box(cream,(a+b)/2,y-.188,z,b-a+.032,.09,.126)
    for y,sign in [(33.82,-1),(48.07,1)]:
        for j in range(5):
            x=45.6+j*1.57
            column(tint,x,y+sign*.088,50.74,53.07,1.57,.182)
            column(iron,x-.75,y+sign*.162,50.71,53.1,.054,.08)
    # The central entrance occupies the retained glazed doorway in the earlier
    # site inventory. Dark transoms and paired columns frame its handle axes.
    for y1,y2 in [(33.8,43.74),(46.89,48.12)]:
        panel('E',52.52,y1,y2,47.28,53.87,shadow,.146,.066)
        count=max(1,round((y2-y1)/1.31))
        w=(y2-y1)/count
        for j in range(count):
            column(tint,52.718,y1+w*(j+.5),47.4,51.09,.052,w-.045)
            column(iron,52.763,y1+w*j,47.26,53.83,.079,.077)
    for y in np.arange(34.34,47.8,1.33):
        column(tint,52.72,y,51.29,53.47,.07,1.27)
    for z,h in [(49.9,.14),(50.97,.21),(51.24,.12),(53.52,.11)]:
        box(steel if z==51.24 else iron,52.762,40.97,z,.157,14.22,h)
    for y in [31.94,37.65,43.15,49.0]:
        x=53.42
        column(brick,x,y,46.67,51.65,.87,.88)
        column(dark,x,y,47.16,47.48,.94,.96)
        column(cream,x,y,51.59,51.73,1.04,1.035)
        column(iron,x,y,51.72,54.3,.208,.225)
        column(iron,x,y,51.72,51.81,.34,.34)
        column(iron,x+.46,y,50.19,50.57,.12,.19)
        column(gold,x+.526,y,50.24,50.52,.027,.13)
        beam(iron,(45.5,y,53.21),(54.12,y,54.2),.14,.21)
    for j in range(19):
        x=41.38+j*.633
        box(cream,x,40.63,47.96694+.1236*x-.365,.661,21.25,.182)
    for j in (31.16,35.18,41.,46.12,50.14):
        for x in (46,51.25):
            box(gold,x,j,47.96694+.1236*x-.477,1.1,.195,.046)
    box(teal,54.18,40.62,54.39,.16,21.45,.41)
    box(cream,53.59,40.62,54.37,1.13,21.2,.225)
    box(teal,53.71,40.62,54.51,.95,21.31,.119)
    for y in (30.,51.25):
        beam(teal,(40.69,y,52.82),(54.25,y,54.46),.13,.35)
        beam(cream,(40.71,y,53.027),(54.27,y,54.662),.181,.064)

    # Natatorium and lower-storey sports elevations facing the pond.
    highbands=[(43.38,.17),(47.18,.159),(51.79,.12)]
    clad('N',58,-49.55,13.2,42.9,54.91,51.81,highbands,
         [-46.12,-40.33,-34.57,-28.72,-22.83,-17,-11.17,-5.41,.46,6.29,12.1])
    clad('W',-49.35,16,58.25,42.9,(49.57,54.9),47.18,highbands[:2])
    for z in (51.79,):
        panel('W',-49.35,33.95,58.25,z,z+.12,cream,.262,.104)
    for x in (-38.9,-35.6,-32.3,-29.,-25.7,-7.65,-2.1,3.8,9.8):
        window('N',58,x,47.52,51.65,2.19,3,(50.2,))
    for x in (-7.65,-2.1,3.8,9.8):
        window('N',58,x,43.26,46.92,1.81,2,(45.65,))
    for x in (-14.08,-10.85,-4.57):
        window('N',58,x,43.18,45.59,1.81,2,(45.,),door=True)
    for y in (18.4,24,30,36,42,49.6,54.8):
        window('W',-49.35,y,43.7,46.98,2.43,3,(45.4,))
    for t in np.arange(-49.,13.,.756):
        column(cream,t,58.26,51.92,54.86,.022,.024)
    for x in (-44.74,-34.65,-24.81,-15.22,-4.97,5.2,12.65):
        pole(teal,x,58.45,42.63,54.975,.081)
    box(teal,-18.72,58.63,54.889,62.9,.19,.31)
    beam(teal,(-50.1,15.57,49.54),(-50.1,58.6,54.96),.149,.3)
    # Upper fitness-room wing with paired windows, covered walkway and stair.
    for x in (20.2,):
        clad('W',x,59.26,92.24,43.48,54.24,51.79,highbands)
        for y in (65.1,71.04,77.16,83.23,89.1):
            for z1,z2 in ((43.86,46.94),(47.67,51.58)):
                window('W',x,y,z1,z2,2.71,3,(z1+(z2-z1)*.56,))
            column(brick,19.48,y-2.8,42.83,47.59,.66,.55)
    column(tan,15.84,59.44,43.43,55.33,4.93,.26)
    column(brick,15.84,59.57,43.19,52.1,4.96,.207)
    window('N',59.48,16.04,44.1,51.65,3.11,4,(47.21,49.83))
    box(teal,15.06,76.77,47.46,9.5,31.15,.31)
    for y in np.arange(61.57,92.2,4.95):
        column(brick,10.91,y,42.81,47.52,.52,.52)
        box(cream,10.91,y,47.22,.6,.6,.18)
    for y in np.arange(61.2,92.2,1.6):
        pole(teal,10.63,y,47.46,48.66,.035)
    for z in [47.615,48.03,48.67]:
        rod(teal,(10.63,61.22,z),(10.63,92.26,z),.047)
    for i in range(21):
        box(teal,13.9+i*.294,92.68,43.565+i*.193,.304,1.52,.137)
    for y in (91.93,93.43):
        beam(teal,(13.7,y,43.38),(19.93,y,47.41),.14,.23)
        beam(teal,(13.7,y,44.52),(19.93,y,48.55),.057,.059)
        for t in np.arange(0.,1.01,.20):
            x=13.7+t*6.23
            pole(teal,x,y,43.38+t*4.03,44.52+t*4.03,.029)

    # Finish the service and north elevations behind the fitted roof planes.
    clad('N',92.05,20.,45.47,46.96,(54.33,51.18),50.09,[(47.8,.13),(50,.14)])
    clad('S',13.15,-42.22,12.89,43.39,49.19,47.28,[(44.1,.123),(47.17,.16)])

    # Flume centerline. The exposed arc crowns are from the January 2025
    # return bands. Interpolate the shadowed portions near the wall.
    control=np.array([
        (-15.18,58.03,49.12),(-15.48,59.16,48.73),(-16.31,60.21,48.41),
        (-17.87,60.7,48.16),(-19.15,60.31,48.02),(-19.77,59.33,47.82),
        (-19.74,58.72,47.68),(-18.54,58.5,47.23),(-16.55,58.83,46.97),
        (-15.68,59.94,46.89),(-15.34,62.33,46.5),(-14.89,63.83,46.33),
        (-13.76,64.97,46.12),(-12.12,65.26,45.85),(-10.59,64.53,45.59),
        (-9.65,63.19,45.42),(-9.88,61.82,45.18),(-11.15,60.61,44.99),
        (-13.89,59.5,44.68),(-14.49,58.03,44.46)
    ])
    controls=np.vstack((2*control[0]-control[1],control,2*control[-1]-control[-2]))
    path=[]
    for i in range(1,len(controls)-2):
        a,b,c,d=controls[i-1:i+3]
        for t in np.arange(0,1,.2):
            path.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    path.append(control[-1])
    wall=[]
    faces=[]
    count=16
    for i,p in enumerate(path):
        f=path[min(i+1,len(path)-1)]-path[max(0,i-1)]
        f/=np.linalg.norm(f)
        u=np.array([-f[1],f[0],0.])
        u/=np.linalg.norm(u)
        v=np.cross(f,u)
        if i%5==2:
            rod(seam,p-.045*f,p+.045*f,.564,16)
        for j in range(count):
            t=j*2*pi/count
            wall.append(at(*(p+.519*(u*cos(t)+v*sin(t)))))
            if i:
                a=(i-1)*count+j
                b=(i-1)*count+(j+1)%count
                faces.append((a,b,b+count,a+count))
    faces.extend([tuple(reversed(range(count))),tuple(range(len(wall)-count,len(wall)))])
    m.mesh(red,wall,faces)
    for x,y,z in [(-19.2,60.16,47.95),(-10.19,63.4,45.37),(-14.86,63.59,46.23)]:
        base=ground(x,y)
        pole(cement,x,y,base-.26,base+.19,.31)
        pole(steel,x,y,base+.16,z-.45,.104)
        box(iron,x,y,z-.48,1.08,.27,.155)
        for d in (-.45,.45):
            rod(steel,(x,y,z-1.06),(x+d,y,z-.465),.04)
    # Launch and return collars on the pool elevation.
    for x,y,z in [control[0],control[-1]]:
        column(dark,x,58.32,z-.82,z+.79,1.67,.283)
        rod(shadow,(x,58.42,z),(x,58.596,z),.704,16)
        rod(red,(x,58.51,z),(x,58.66,z),.592,16)
    # Distinct stair tower enclosure read as the junction pier in view 4.
    column(tan,10.72,58.88,42.83,54.93,3.64,1.92)
    box(teal,10.72,58.88,55.012,3.94,2.08,.246)
    column(brick,10.72,59.89,43.06,51.85,3.49,.195)
    for z in (43.49,47.21,51.86):
        box(cream,10.72,59.995,z,3.61,.087,.145)
    window('N',59.82,10.74,44.12,51.65,1.07,1,(45.76,47.37,49.42))

    def lamp(x,y,high=4.56):
        z=ground(x,y)
        pole(iron,x,y,z-.173,z+.214,.181,10)
        pole(iron,x,y,z+.205,z+.482,.124,10)
        pole(iron,x,y,z+.44,z+high-.55,.064)
        pole(iron,x,y,z+high-.62,z+high-.53,.124)
        pole(gold,x,y,z+high-.565,z+high-.15,.104)
        pole(iron,x,y,z+high-.169,z+high-.112,.171)
        ell(iron,x,y,z+high-.108,.151,.151,.094)
        pole(iron,x,y,z+high-.103,z+high+.078,.034)
        for angle in range(4):
            a=angle*pi/2
            xx,yy=x+.111*cos(a),y+.111*sin(a)
            pole(iron,xx,yy,z+high-.54,z+high-.135,.014,5)

    def bench(x,y):
        z=ground(x,y)+.176
        for d in [-.72,.72]:
            for dx in [-.161,.16]:
                column(iron,x+dx,y+d,z-.22,z+.444,.065,.058)
            beam(iron,(x-.239,y+d,z+.405),(x+.233,y+d,z+.405),.048,.047)
            beam(iron,(x-.219,y+d,z+.39),(x-.335,y+d,z+.929),.049,.035)
            beam(iron,(x+.17,y+d,z+.412),(x+.142,y+d,z+.658),.042,.041)
            beam(iron,(x+.169,y+d,z+.638),(x-.275,y+d,z+.66),.058,.05)
        for t in range(7):
            box(iron,x-.19+.063*t,y,z+.441,.048,1.87,.043)
            box(iron,x-.226-.015*t,y,z+.525+.061*t,.036,1.87,.047)

    for x,y in [(60.27,21.46),(55.92,38.64),(57.,55.92),(60.68,67.85),
                (64.66,75.91),(76.93,86.41),(-26.06,80.63),(-50.19,70.91)]:
        lamp(x,y,4.8 if y<60 else 4.3)
    bench(57.16,28.46)
    bench(54.95,53.67)

    # Raised planters and pots on either side of the original door.
    for x,y in [(54.47,32.12),(54.47,42.39),(54.47,48.26)]:
        z=ground(x,y)+.168
        pole(blue,x,y,z-.022,z+.432,.303,12)
        pole(blue,x,y,z+.396,z+.517,.36,12)
        pole(soil,x,y,z+.49,z+.534,.337,12)
        for i in range(10):
            a=i*2.4
            r=.243
            ell(green if i%3 else pine,x+r*cos(a),y+r*sin(a),z+.596,.14,.149,.203,5)
            ell(rose if i%2 else yellow,x+r*cos(a),y+r*sin(a),z+.727,.079,.09,.091,5)
    for x,y in [(54.04,31.06),(54.6,49.15)]:
        base=ground(x,y)+.171
        for j in range(5):
            r=.46-.074*j
            ell(green if j%2 else pine,x,y,base+.3+j*.297,r,r,.48)

    # Re-sample the aerial chords for curb and planting runs, including
    # cut-outs for the two paths between drop-off and central flag court.
    approach=[(81.37,-4.39),(70.31,9.96),(64.1,22.87),(60.83,34.28),
              (59.44,46.72),(60.59,59.57),(64.96,72.21),(71.02,82.02),(77.48,89.61),(82.45,93.94)]
    def bend(y):
        return float(np.interp(y,[p[1] for p in approach],[p[0] for p in approach]))
    def ribbon(mat,rows,thickness):
        # Each row gives left and right X at a local Y, with height above
        # grade at both points. Joined strips maintain a closed volume.
        verts,faces=[],[]
        for i,(y,x0,x1,h0,h1) in enumerate(rows):
            z0=ground(x0,y)+h0
            z1=ground(x1,y)+h1
            verts.extend([at(x0,y,z0),at(x1,y,z1),at(x1,y,z1-thickness),at(x0,y,z0-thickness)])
            if i:
                k=i*4
                for j in range(4):
                    a=k+j
                    b=k+(j+1)%4
                    faces.append((a-4,b-4,b,a))
        n=len(verts)
        faces.extend([(3,2,1,0),(n-4,n-3,n-2,n-1)])
        m.mesh(mat,verts,faces)

    for s in (-1,1):
        for lo,hi in [(5.4,43.78),(46.58,81.96)]:
            yy=np.linspace(lo,hi,37)
            ribbon(paint,[(y,bend(y)+s*2.3-.112,bend(y)+s*2.3+.112,.274,.274) for y in yy],.35)
            if s<0:
                ribbon(cement,[(y,bend(y)-4.63,bend(y)-2.33,.185,.209) for y in yy],.283)
            else:
                ribbon(lawn,[(y,bend(y)+2.42,bend(y)+3.06,.266,.275) for y in yy],.37)

    # Lawn panels follow the existing front walk, the north path and the
    # circular arc of the pond-side walk. Keep below paving for crossings.
    def lawn_strip(left,right,ys,sections):
        for j in range(sections):
            rows=[]
            for y in ys:
                x0,x1=left(y),right(y)
                w=(x1-x0)/sections
                rows.append((y,x0+j*w,x0+(j+1)*w,.047,.047))
            ribbon(lawn,rows,.279)

    lawn_strip(lambda y:48.56,lambda y:bend(y)-4.52,np.linspace(8.65,26.19,10),4)
    lawn_strip(lambda y:45.61,lambda y:bend(y)-4.52,np.linspace(64.6,82.45,10),5)
    by=[58.9,68.,74.,80.,88.,98.,105.]
    bx=[-32.,-30.,-28.,-21.,-16.,-12.9,-11.8]
    def arc(y):
        return float(np.interp(y,by,bx))
    lawn_strip(lambda y:-49.15,lambda y:arc(y)-1.26,np.linspace(59.13,104.6,13),6)
    lawn_strip(lambda y:arc(y)+1.26,lambda y:10.44,np.linspace(60.19,92.12,10),5)

    # Mulch berms taper at path junctions. Color and spacing follow the
    # warm and cool flowering clusters in the entrance view.
    def shrub(x,y,z,r,flower):
        ell(pine,x,y,z+.24*r,r,r*.84,r*.68)
        for i in range(6):
            t=i*2.4
            rr=r*rng.uniform(.3,.71)
            dx=rr*cos(t)
            dy=rr*sin(t)
            h=r*rng.uniform(.17,.68)
            ell(green if i%4 else lime,x+dx,y+dy,z+h,r*.47,r*.45,r*.53,5)
            if flower and i%2:
                for k in range(2):
                    ell(flower,x+dx+k*.08,y+dy,z+h+r*.48,r*.225,r*.187,r*.177,5)
    def tuft(x,y,z,h,mat):
        for j in range(6):
            a=2.4*j
            t=h*rng.uniform(.34,.76)
            beam(mat,(x,y,z-.057),(x+t*cos(a),y+t*sin(a),z+h*rng.uniform(.44,1.11)),.042,.023)
    for lo,hi in ((10.,39.15),(52.63,73.9)):
        def berm(y,across):
            u=(y-lo)/(hi-lo)
            return (bend(y)+3.17+(.33+4.62*sin(pi*u))*across,.292+.32*sin(pi*u)*sin(pi*across))
        for j in range(4):
            rows=[]
            for y in np.linspace(lo,hi,31):
                x1,z1=berm(y,j*.25)
                x2,z2=berm(y,(j+1)*.25)
                rows.append((y,x1,x2,z1,z2))
            ribbon(soil,rows,.52)
        for j in range(14):
            y=lo+1.14+(hi-lo-2.4)*j/13
            x,h=berm(y,.18)
            shrub(x,y,ground(x,y)+h,rng.uniform(.28,.61),None if j%3 else rose)
            if 1<=j<=12:
                y+=.7
                x,h=berm(y,.69)
                z=ground(x,y)+h
                if j%4:
                    shrub(x,y,z,rng.uniform(.213,.52),yellow if j%2 else rose)
                else:
                    for t in range(4):tuft(x-.3+.23*t,y,z,.327,lime)
        for _ in range(62):
            y=rng.uniform(lo+.53,hi-.57)
            x,h=berm(y,rng.random()*.89+.03)
            tuft(x,y,ground(x,y)+h,.19+rng.random()*.21,rng.choice((green,pine,lime)))
    for x0,y0,x1,y1 in [(49.,8.2,49.07,27.35),(55.78,26.8,54.5,31.28),(48.38,62.83,46.8,85.04)]:
        for j in range(7):
            u=(j+.33)/7
            x=x0+(x1-x0)*u
            y=y0+(y1-y0)*u
            shrub(x,y,ground(x,y)+.025,.391,None)
    for x,y in [(54.74,23.61),(56.4,17.31),(57.04,66.97),(53.51,71.62),(46.84,91.96)]:
        pole(soil,x,y,ground(x,y)-.14,ground(x,y)+.074,.947,14)
        for i in range(6):
            t=i*2.4
            r=.45+.28*rng.random()
            rod(bark,(x,y,ground(x,y)+1.26),(x+r*cos(t),y+r*sin(t),ground(x,y)+2.29),.036,6)
            ell(green,x+r*cos(t),y+r*sin(t),ground(x,y)+2.39,.46,.49,.63,5)

    # Pond aerator visible in both sets of aerial imagery. Model each
    # stream as a closed thin solid. The jets are a frozen time sample.
    fx,fy=-81.8,94.8
    fz=ground(fx,fy)+.066
    pole(iron,fx,fy,fz-.152,fz+.072,.326,12)
    ell(spray,fx,fy,fz+.12,.42,.37,.14)
    for i in range(31):
        a=i*2.399
        h=rng.uniform(2.88,3.57) if i%4==0 else rng.uniform(1.21,2.23)
        span=rng.uniform(.23,.79) if i%4==0 else rng.uniform(1.81,3.24)
        v=[]
        for j in range(11):
            u=j/10
            d=.06+span*u
            x=fx+d*cos(a)
            y=fy+d*sin(a)
            z=fz+.015+4*h*u*(1-u)
            v.append(at(x,y,z))
        # Linear segments aligned to the jet and intersecting at elbows.
        for j in range(10):
            w=.034-j*.0019
            m.beam(spray,v[j],v[j+1],w,w)
        if i%2:
            ell(spray,x,y,fz-.004,.112,.113,.066,5)
    for x,y in [(-32.4,70.3),(1.66,78.38)]:
        z=ground(x,y)
        pole(bark,x,y,z-.146,z+2.264,.063,6)
        for j in range(7):
            a=j*2.4
            t=.694 if j>0 else .088
            u,v=x+t*cos(a),y+t*sin(a)
            rod(bark,(x,y,z+1.57),(u,v,z+2.34+.173*j),.034,6)
            ell(pine if j%2 else green,u,v,z+2.352+.173*j,.657,.56,.847,5)
        pole(soil,x,y,z-.147,z+.063,.716,9)
