"""Build, link and verify the Blender and glTF companions for the swimming pass.

The city layer follows the existing OSM/terrain shoreline meshes. Lake and
pool studies have local origins, with illustrative bathymetry and organisms.
Run in Blender 4.3.2. See docs/aquatic.md for the command sequence.
"""
from pathlib import Path
import argparse
import hashlib
import json
from math import sin, cos, pi
from random import Random
import sys
import bpy
import numpy as np
from mathutils import Vector, Euler
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blend_interiors import render_settings, lighting, embedded, glb_faces

ROOT=Path(__file__).resolve().parents[1]
LIB='Aquatics.blend'
FILE=ROOT/'master'/LIB
OUT=ROOT/'realtime/aquatic'
CITY='Water · Mapped basins'
LAKE='Water · Lake Bentonville'
POOL='Water · Aquatics at the center'
LAYER='09   Clear water'
BED=-2.088
LAKE_ORIGIN=(-372.,-1316.,38.34501)
TAU=2*pi
rng=Random(390628)
styles={}


def color(hexcode):
    values=[int(hexcode[k:k+2],16)/255 for k in (0,2,4)]
    return tuple(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4 for v in values)+(1.,)


def finish(name,hexcode,rough=.56,metal=.0,alpha=1.):
    mat=bpy.data.materials.new('Water · '+name)
    mat.use_nodes=True
    mat.diffuse_color=(*color(hexcode)[:3],alpha)
    mat.roughness=rough
    mat.metallic=metal
    bs=mat.node_tree.nodes['Principled BSDF']
    for socket,value in [('Base Color',color(hexcode)),('Roughness',rough),('Metallic',metal),('Alpha',alpha)]:
        bs.inputs[socket].default_value=value
    bs.inputs['IOR'].default_value=1.333 if alpha<1 else 1.45
    styles[name]=mat
    return mat


def palette():
    for name,code in {
        'silt':'C9B58C','sand':'D9CDAC','dune':'D4BF90','river rock':'686965',
        'granite':'A5987C','shale':'495951','pebble':'C1A779',
        'branch':'69452D','bark':'463627','ring':'B2946A',
        'weed':'57792B','tip':'AED54D','stalk':'2C6D47','stem':'377747',
        'fir':'173F34','leaf':'638D2E','mint':'8DAB41','root':'4B551E',
        'blossom':'FEDFDF','pollen':'FFB435','reed':'969256',
        'shell':'374424','plate':'866436','scute':'B39449','belly':'CE9D4D',
        'skin':'536233','stripe':'DADE6B','iris':'EEBA45','pupil':'0B160E',
        'red':'CC5A2B','white':'FFFFFF','silver':'A6D4BD','sunfish':'CF8C35',
        'band':'345C48','dorsal':'668842','fin':'B98325','spot':'20413A',
        'tile':'DEECEB','border':'5DCAED','lane':'0A4D78','pool bed':'84DAEB',
        'deck':'E8DDC8','slip':'35454B','stone':'BCAA8C',
    }.items():
        finish(name,code,.31 if name in ('iris','pupil','skin','silver','tile','sunfish','pool bed','lane') else .59)
    finish('rail','B6D0D6',.139,.978)
    finish('ripple','54C6C3',.098,.06,.29)
    finish('lap','42CADD',.095,.025,.25)
    for i,c in enumerate(['4C9994','529D93','47AAB0','45B69E','528DA0','50AFBD','927F65']):
        finish('basin'+str(i),c,.145,.061,.43 if i<6 else .22)


def mesh(name,verts,faces,palette,ids,coll,smooth=False):
    data=bpy.data.meshes.new('Water · '+name)
    data.from_pydata(verts,[],faces)
    assert not data.validate(),name
    for style in palette:
        data.materials.append(styles[style])
    data.polygons.foreach_set('material_index',np.asarray(ids,'i'))
    if smooth:
        data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.update()
    o=bpy.data.objects.new(name,data)
    coll.objects.link(o)
    return o


class Batch:
    """Small closed mesh primitives batched per object and material."""
    def __init__(self):
        self.v=[]
        self.f=[]
        self.k=[]
        self.materials=[]

    def add(self,key,pts,faces):
        if key not in self.materials:
            self.materials.append(key)
        n=len(self.v)
        self.v.extend(pts)
        self.f.extend(tuple(i+n for i in f) for f in faces)
        self.k.extend([self.materials.index(key)]*len(faces))

    def rings(self,key,rings):
        n=len(rings[0])
        nc=n*(len(rings)-1)
        pts=[p for ring in rings for p in ring]
        faces=[tuple(reversed(range(n))),tuple(range(nc,nc+n))]
        faces.extend((i+j,i+(j+1)%n,i+n+(j+1)%n,i+n+j) for j in range(n) for i in range(0,nc,n))
        self.add(key,pts,faces)

    def oval(self,key,pos,r,rot=(0.,0.,0.),n=10,l=6):
        R=Euler(rot).to_matrix()
        mid=Vector(pos)
        ax=[R.col[i]*v for i,v in enumerate(r)]
        rings=[]
        for j in range(l):
            a=pi*((j+.25)/(l-.5)-.5)
            c=mid+ax[2]*sin(a)
            rings.append([c+ax[0]*(cos(i*TAU/n)*cos(a))+ax[1]*(sin(i*TAU/n)*cos(a)) for i in range(n)])
        self.rings(key,rings)

    def tube(self,key,a,b,r,r2=None,n=10):
        d=Vector(b)-Vector(a)
        R=d.to_track_quat('Z','Y').to_matrix()
        self.rings(key,[[Vector(pos)+R@Vector((rad*cos(i*TAU/n),rad*sin(i*TAU/n),0)) for i in range(n)]
                        for pos,rad in [(a,r),(b,r2 or r)]])

    def box(self,key,mid,dims):
        x,y,z=mid
        w,d,h=[v*.5 for v in dims]
        self.rings(key,[[(x-w,y-d,t),(x+w,y-d,t),(x+w,y+d,t),(x-w,y+d,t)] for t in (z-h,z+h)])

    def finish(self,name,coll,smooth=True):
        return mesh(name,self.v,self.f,self.materials,self.k,coll,smooth)


def swimmer(s,name,geo,position,size,rotation,travel,offset=0):
    o=geo.finish(name,s.collection)
    o.scale=(size,)*3
    o['swim']='Slow current, 10 seconds'
    tail=None
    if name.startswith('Sunfish'):
        fins=Batch()
        for sign in (-1,1):
            fins.oval('fin',(-.023,0,.014*sign),(.05,.006,.016),(0,.52*sign,0))
        tail=fins.finish('Tail · '+name,s.collection)
        tail.parent=o
        tail.location=(-.113,0,0)
    # Tangential headings follow a closed orbit with a small vertical bob.
    handed=-1 if rotation>2 else 1
    for frame in range(1,242,3):
        t=(frame-1)/240*TAU
        azimuth=rotation+handed*t
        x=handed*travel*(sin(azimuth)-sin(rotation))
        y=handed*travel*(cos(rotation)-cos(azimuth))
        o.location=Vector(position)+Vector((x,y,.041*sin(3*t+offset)))
        o.rotation_euler=(.053*cos(t*4+offset),-.052*sin(t*3+offset),azimuth+.058*sin(t*8+offset))
        if tail:
            tail.rotation_euler.z=.42*sin(t*16+offset)
            tail.keyframe_insert(data_path='rotation_euler',frame=frame)
        o.keyframe_insert(data_path='location',frame=frame)
        o.keyframe_insert(data_path='rotation_euler',frame=frame)
    return o


def slider():
    # Body length axis runs toward local +X.
    g=Batch()
    g.oval('belly',(-.022,0,-.039),(.175,.123,.045),n=22,l=10)
    g.oval('shell',(-.022,0,.0),(.19,.14,.086),n=24,l=12)
    g.oval('plate',(-.023,0,-.016),(.197,.145,.024),n=26,l=6)
    for i in range(-2,3):
        x=.07*i
        a=.42*i
        g.oval('plate',(x-.021,0,.087*cos(a)),(.041,.043,.01),(0,.33*i,0),n=7)
        g.oval('scute',(x-.021,0,.091*cos(a)+.005),(.027,.031,.006),(0,.33*i,0),n=6)
    g.oval('skin',(.153,0,.001),(.082,.038,.04),(0,-.26,0),n=18)
    g.oval('skin',(.229,0,.03),(.068,.042,.044),(0,.104,0),n=20,l=12)
    g.oval('belly',(.242,0,.008),(.052,.039,.022),n=18)
    g.oval('silt',(.288,0,.022),(.011,.031,.009))
    for sign in (-1,1):
        p=sign
        for i in range(-2,3):
            x=.066*i
            a=i*.39
            g.oval('plate',(x-.022,p*.076*cos(a),.067*cos(a)),(.039,.04,.014),(-p*.4,.31*i,0),n=7)
            g.oval('scute',(x-.02,p*.078*cos(a),.074*cos(a)+.004),(.022,.024,.006),(-p*.4,.31*i,0),n=6)
        g.oval('red',(.206,p*.038,.046),(.019,.005,.01),(0,-.2,-.3*p))
        g.oval('stripe',(.172,p*.036,.007),(.049,.004,.005),(0,-.13,0))
        g.oval('stripe',(.18,p*.033,.022),(.033,.004,.004),(0,-.23,0))
        g.oval('stripe',(.248,p*.035,.027),(.036,.007,.005),(0,.08,-.3*p))
        g.oval('iris',(.255,p*.035,.043),(.013,.011,.013))
        g.oval('pupil',(.258,p*.04,.044),(.009,.009,.009))
        g.oval('white',(.261,p*.047,.047),(.0023,.0023,.0023))
        g.oval('pupil',(.291,p*.013,.038),(.0029,.0026,.0026))
        for front in (-1,1):
            g.oval('skin',(front*.104,p*.135,-.023),(.047,.109,.024),(p*-.24,0,-p*front*.43))
            for i in range(-1,2):
                g.oval('stripe',(front*.104+i*.014,p*.163,-.01),(.0038,.049,.0032),(-p*.24,0,-p*front*.43))
                g.oval('stripe',(front*.107+i*.014,p*.163,-.04),(.0038,.049,.0032),(-p*.24,0,-p*front*.43))
                g.oval('belly',(front*.149+i*.015,p*.23,-.051),(.004,.013,.005),(0,0,-p*front*.32))
    return g


def sunfish(gold):
    g=Batch()
    g.oval('sunfish' if gold else 'silver',(0,0,0),(.145,.036,.069),n=16,l=10)
    g.oval('dorsal',(-.02,0,.035),(.116,.031,.038),n=14,l=6)
    g.oval('belly',(.009,0,-.039),(.09,.03,.032),n=12)
    g.oval('fin',(-.069,0,.062),(.065,.008,.022),(0,.1,0))
    g.oval('spot',(.14,0,-.002),(.009,.014,.005))
    for side in (-1,1):
        g.oval('iris',(.09,side*.026,.018),(.014,.011,.014))
        g.oval('pupil',(.092,side*.032,.019),(.009,.009,.009))
        g.oval('white',(.096,side*.04,.023),(.002,.002,.002))
        g.oval('spot',(.057,side*.033,.004),(.01,.004,.013))
        for i in range(5):
            x=-i*.026
            g.oval('band',(x,side*(.034-.009*(x/.106)**2),.009),(.005,.004,.047-.024*(i/4)**2),(0,.063*i,0),n=7,l=4)
        g.oval('fin',(.018,.039*side,-.016),(.039,.008,.014),(0,-.42,-.18*side))
    return g


def bottom(x,y):
    return -2.6+.19*sin(x*.76+y*.38)+.13*cos(y*1.4-x*.81)+.051*sin(3.25*x-.43*y)


def grid(g,key,w,h,n,m,func,low):
    # A gridded top with vertical perimeter and a fully triangulated fan base.
    out=[(x,y,func(x,y)) for y in np.linspace(-h*.5,h*.5,m+1) for x in np.linspace(-w*.5,w*.5,n+1)]
    N=n+1
    faces=[]
    for j in range(m):
        for i in range(n):
            k=i+j*N
            faces.extend([(k,k+1,k+N),(k+N,k+1,k+N+1)])
    loop=[*range(n),*[n+i*N for i in range(m)],*[m*N+i for i in range(n,0,-1)],*[i*N for i in range(m,0,-1)]]
    count=len(loop)
    base=len(out)
    out.extend([(out[i][0],out[i][1],low) for i in loop])
    out.append((0,0,low))
    for i,a in enumerate(loop):
        j=(i+1)%count
        b=loop[j]
        faces.extend([(a,base+i,b),(base+i,base+j,b),(base+j,base+i,len(out)-1)])
    g.add(key,out,faces)


def reeds(g,x,y,n):
    base=bottom(x,y)-.058
    for j in range(n):
        angle=rng.random()*TAU
        dx,dy=cos(angle),sin(angle)
        x0,y0=x+.026*dx,y+.026*dy
        h=rng.uniform(.2,.92)
        color=rng.choice(['tip','weed','stalk','mint','leaf'])
        rings=[]
        for p in range(7):
            t=p/6
            drift=h*.25*t*t
            xx=x0+dx*drift+.056*sin(t*6+angle)*t+.1*t
            yy=y0+dy*drift+.049*sin(t*7+angle)*t
            w=.002+.022*sin(.4+t*(pi-.4))
            rings.append([(xx+dx*a-dy*b,yy+dy*a+dx*b,base+t*h) for a,b in [(w,0),(0,w*.21),(-w,0),(0,-w*.21)]])
        g.rings(color,rings)


def lens(s,name,origin,target,mm=25):
    cam=bpy.data.cameras.new('Lens · '+name)
    cam.lens=mm
    cam.clip_start=.018
    cam.clip_end=23000
    cam.display_size=.14
    o=bpy.data.objects.new('Study · '+name,cam)
    s.collection.objects.link(o)
    o.location=origin
    o.rotation_euler=(Vector(target)-Vector(origin)).to_track_quat('-Z','Y').to_euler()
    o['view']=name
    s.camera=o
    return o


def base_scene(s,title):
    s.name=title
    render_settings(s)
    s.cycles.transparent_max_bounces=16
    s.cycles.max_bounces=7
    s.view_settings.exposure=.02
    s.world=bpy.data.worlds.new(title)
    s.world.color=(.26,.53,.61)
    s.render.fps=24
    s.frame_start=1
    s.frame_end=241
    s.frame_set(1)


def make_lake(s):
    base_scene(s,LAKE)
    s['origin']=[a+b for a,b in zip((391000.,4025000.,350.),LAKE_ORIGIN)]
    s['basis']='Lake Bentonville detail in metres. X east, Y north, Z above local water. Illustrative bed and freshwater fauna.'
    shell=Batch()
    grid(shell,'sand',40.,38.,155,150,bottom,-3.2)
    shell.finish('Sand waves',s.collection)
    cover=Batch()
    grid(cover,'ripple',40.,38.,176,171,lambda x,y:.013*sin(x*4.1+y*7)+.009*sin(x*14-y*3),-.035)
    cover.finish('Lake ripple',s.collection)
    plants=Batch()
    stone=Batch()
    rand=rng.uniform
    for _ in range(810):
        x,y=rand(-7,7),rand(-1.8,11)
        r=.016+.24*rng.random()**5
        stone.oval(rng.choice(['river rock','pebble','granite','shale','stone']),(x,y,bottom(x,y)-r*.12),(r,r*rand(.46,.83),r*rand(.36,.7)),(0,.14,rand(-pi,pi)),n=8,l=4)
    for _ in range(150):
        x,y=rand(-6,6),rand(-.6,9)
        if abs(x)<1.1 and y<2:continue
        reeds(plants,x,y,rng.randint(6,18))
    for x,y in [(-.96,.05),(.99,-.025),(-.75,-.1),(.81,.1),(-.65,.42)]:
        reeds(plants,x,y,13)
    for sign in (-1,1):
        for i in range(32):
            r=rand(.11,.32)
            x,y=sign*rand(1.08,2.3),rand(.4,4.6)
            stone.oval(rng.choice(['granite','shale','river rock']),(x,y,bottom(x,y)),(r,r*.8,r*.58),(0,sign*.21,rand(0,5)),n=10,l=6)
    stone.finish('Riffle gravel',s.collection)
    plants.finish('Ribbon leaves',s.collection,False)
    log=Batch()
    for loc,angle in [((-.92,1.18),.6),((2.1,4.7),-.31),((-3.4,2),1.47)]:
        x,y=loc
        a=Vector((x,y,bottom(x,y)+.106))
        b=Vector((x-1.86*cos(angle),y+1.86*sin(angle),bottom(x-1.86*cos(angle),y+1.86*sin(angle))+.095))
        axis=(a-b).normalized()
        log.tube('bark',b,a,.10,.15,16)
        log.tube('ring',a-.002*axis,a+.002*axis,.13,n=18)
        log.tube('branch',a+.001*axis,a+.003*axis,.062,n=18)
        for i in range(6):
            c=b.lerp(a,.086+i*.15)
            d=c+Vector((rand(-.26,.26),rand(-.24,.24),rand(.16,.59)))
            log.tube('branch',c,d,.048,.013)
    log.finish('Submerged timber',s.collection)
    swimmer(s,'Pond slider',slider(),(-.05,.28,-1.39),1.,-.53,.27)
    swimmer(s,'Second slider',slider(),(-1.7,3.6,-.99),.82,.54,.71,.72)
    for i in range(22):
        gold=i%3!=2
        x,y,z=rand(-3.4,3.4),rand(1.2,5.5),rand(-1.94,-.58)
        if i<4:
            x,y,z=[(-.59,.55,-1.73),(.57,.2,-1.86),(.87,.65,-1.62),(-.58,.68,-1.28)][i]
        swimmer(s,'Sunfish %02d'%(i+1),sunfish(gold),(x,y,z),rand(.69,1.12),rand(-.51,.5)+(0 if i%4 else pi),rand(.22,.63),rand(0,pi))
    sun=bpy.data.lights.new('High sun through ripples','SUN')
    sun.energy=3.5
    sun.angle=.08
    obj=bpy.data.objects.new(sun.name,sun)
    s.collection.objects.link(obj)
    obj.rotation_euler=(.29,-.57,.09)
    # Soft, warm bounce near the surface and a cool glint on the shells.
    for name,pos,power,size,code in [
        ('Golden shallows',(1.05,-1.22,-.52),49.,1.32,'FFE0A6'),
        ('Sky glint',(-1.14,.63,-.28),29.,1.02,'BAE6FF')]:
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='DISK'
        lamp.energy=power
        lamp.size=size
        lamp.color=color(code)[:3]
        light=bpy.data.objects.new(name,lamp)
        s.collection.objects.link(light)
        light.location=pos
        light.rotation_euler=(Vector((0,.4,-1.44))-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    lens(s,'turtle',(.349,-.513,-1.162),(.003,.32,-1.416),39)
    lens(s,'lake',(.0,-1.35,-1.69),(-.03,.93,-1.54),25)
    s.frame_set(1)


def make_pool(s):
    bpy.context.window.scene=s
    origin=ROOT/'realtime/interiors/pool.glb'
    assert bpy.ops.import_scene.gltf(filepath=str(origin),import_pack_images=True,merge_vertices=False)=={'FINISHED'}
    embedded(s,{})
    s['pool_hash']=hashlib.sha256(origin.read_bytes()).hexdigest()
    s['basis']='Bentonville Community Center, illustrative pool study. Depth 2.15 m. No surveyed pool registration.'
    for o in list(s.objects):
        if o.type=='CAMERA' or o.name in ('water','floor'):
            bpy.data.objects.remove(o,do_unlink=True)
    plain=s.objects['plain'].data
    xi=np.array([v.co[:] for v in plain.vertices])
    # Existing T markers are complete closed boxes. Move their bottom faces
    # to the new bed. Preserve the ropes, blocks and people at deck level.
    moving=np.isclose(xi[:,2],.0615,atol=.00007)|np.isclose(xi[:,2],.0705,atol=.00007)|np.isclose(xi[:,2],.060,atol=.00007)|np.isclose(xi[:,2],.072,atol=.00007)
    moving &= (np.abs(xi[:,0])<8.39)&(np.abs(xi[:,1])<10)&(np.abs(xi[:,0])%2.1>.32)&(np.abs(xi[:,0])%2.1<1.78)
    assert np.count_nonzero(moving)==8*3*24,np.count_nonzero(moving)
    for i in np.flatnonzero(moving):
        plain.vertices[i].co.z+=BED-.059
    plain.update()
    base_scene(s,POOL)
    g=Batch()
    for sign in [-1,1]:
        g.box('deck',(sign*9.47,0,-.087),(2.137,29,.174))
        g.box('deck',(0,sign*12.98,-.087),(16.79,3.089,.174))
        g.box('border',(sign*8.49,0,BED*.5),(.18,22.86,-BED))
        g.box('border',(0,sign*11.52,BED*.5),(16.8,.18,-BED))
        for j in range(8):
            x=-7.35+2.1*j
            g.box('lane',(x,sign*11.421,-.965),(.138,.016,1.7))
            g.box('lane',(x,sign*11.416,-.56),(.77,.023,.126))
    g.box('pool bed',(0,0,BED-.068),(16.8,22.86,.136))
    g.finish('Porcelain and lane targets',s.collection,False)
    rails=Batch()
    steps=Batch()
    for x in [-5.25,5.25]:
        for u in [-.36,.36]:
            rail=x+u
            rails.tube('rail',(rail,-11.17,-1.77),(rail,-11.17,.69),.035,n=16)
            rails.tube('rail',(rail,-11.83,0),(rail,-11.83,.69),.035,n=16)
            rails.tube('rail',(rail,-11.83,0),(rail,-11.83,.04),.085,n=24)
            for i in range(16):
                arc=lambda a:(rail,-11.50+.33*cos(a),.69+.33*sin(a))
                p,q=arc(pi*i/16),arc(pi*(i+1)/16)
                rails.tube('rail',p,q,.035,n=16)
                rails.oval('rail',q,(.035,)*3)
        for j in range(6):
            z=-.159-j*.292
            steps.box('rail',(x,-11.17,z),(.73,.136,.048))
            steps.box('slip',(x,-11.17,z+.025),(.61,.108,.010))
    rails.finish('Brushed steel ladders',s.collection)
    steps.finish('Nonslip rungs',s.collection,False)
    cover=Batch()
    grid(cover,'lap',16.795,22.85,132,182,lambda x,y:.062+.005*sin(x*9+y*8)+.006*cos(x*11-y*9),.04)
    cover.finish('Lap pool ripple',s.collection)
    record=json.loads((ROOT/'reports/interior_models.json').read_text())['pool']
    s["slug"]="Aquatics"
    lighting(s,record)
    s.camera['view']='entrance'
    lens(s,'pool',(-6.62,-13.27,1.86),(-3.78,-5.9,-.06),21)


def city(s):
    base_scene(s,CITY)
    s['origin']=(391000.,4025000.,350.)
    s['basis']='Original 177 closed display solids with a thin optical film at the mapped surface.'
    layer=bpy.data.collections.new(LAYER)
    s.collection.children.link(layer)
    lens(s,'basins',(-405,-1560,251),LAKE_ORIGIN,27)
    for pitch in [32,8]:
        key='water8' if pitch==8 else 'water'
        with np.load(ROOT/('derived/'+key+'.npz')) as src:
            v,f,m=[src[a].copy() for a in ('v','f','mat')]
        # Offset a closed optical layer by 7 to 16 mm above the reference.
        # Blender and glTF use different terrain grids. Keep both footprints.
        v[:,2]+=.016
        top=np.unique(f[m<7])
        below=np.ones(len(v),bool)
        below[top]=False
        v[below,2]+=.116
        assert np.sum(below)==len(top)
        artist=mesh('Mapped ripple %dm'%pitch,v.tolist(),f.tolist(),['basin'+str(i) for i in range(7)],np.minimum(m,6),layer)
        artist['terrain_pitch_m']=pitch
        artist['closed_components']=177
        artist['source']=key
        if pitch==32:
            export(s,'basins')
            bpy.data.objects.remove(artist,do_unlink=True)


def export(s,name):
    path=OUT/(name+'.glb')
    bpy.context.window.scene=s
    s.frame_set(1)
    result=bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_active_scene=True,
                                    export_cameras=True,export_extras=True,export_yup=True,export_normals=True,
                                    export_animations=(s.name==LAKE),export_animation_mode='SCENE',
                                    export_frame_range=True,export_force_sampling=True,export_anim_scene_split_object=False,
                                    export_apply=True)
    assert result=={'FINISHED'} and path.stat().st_size<40_000_000
    s['download']=path.name
    s['download_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    s['download_faces']=glb_faces(path)
    print('Water GLB',name,path.stat().st_size,'bytes',s['download_faces'],'triangles',flush=True)


def creeks(scene):
    layer=scene.collection.children[LAYER]
    with np.load(ROOT/'derived/creeks8.npz') as data:
        v,f=data['v'],data['f']
        assert str(data['source'])==hashlib.sha256((ROOT/'realtime/Creeks.glb').read_bytes()).hexdigest()
    node=mesh('Creeks 8m',v.tolist(),f.tolist(),['basin2'],np.zeros(len(f),'i'),layer)
    node['closed_components']=json.loads((ROOT/'reports/creeks.json').read_text())['shells']
    node['terrain_pitch_m']=8
    node['source']='creeks8'


def ripple(mat,dark=False):
    nt=mat.node_tree
    n=nt.nodes
    link=nt.links.new
    bs=n['Principled BSDF']
    geo=n.new('ShaderNodeNewGeometry')
    geo.location=(-900,300)
    tex=n.new('ShaderNodeTexNoise')
    tex.location=(-650,300)
    tex.inputs['Scale'].default_value=4.4
    tex.inputs['Detail'].default_value=3.
    tex.inputs['Roughness'].default_value=.61
    link(geo.outputs['Position'],tex.inputs['Vector'])
    bump=n.new('ShaderNodeBump')
    bump.location=(-380,300)
    bump.inputs['Strength'].default_value=.5
    bump.inputs['Distance'].default_value=.024
    link(tex.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])
    bs.inputs['Transmission Weight'].default_value=.64 if dark else .42
    bs.inputs['Roughness'].default_value=.092
    bs.inputs['Alpha'].default_value=.7 if dark else .48


def add_caustics():
    # Distort a plane of Voronoi edges for a sun pattern on the bed and fish.
    group=bpy.data.node_groups.new('Water · dancing sunlight','ShaderNodeTree')
    group.interface.new_socket(name='Paint',in_out='INPUT',socket_type='NodeSocketColor')
    group.interface.new_socket(name='Color',in_out='OUTPUT',socket_type='NodeSocketColor')
    n,link=group.nodes,group.links.new
    def add(kind,x,y):
        o=n.new(kind)
        o.location=(x,y)
        return o
    inp=add('NodeGroupInput',-640,-280)
    out=add('NodeGroupOutput',570,-100)
    geo=add('ShaderNodeNewGeometry',-1320,210)
    warp=add('ShaderNodeTexNoise',-1100,210)
    warp.noise_dimensions='4D'
    warp.inputs['Scale'].default_value=1.75
    warp.inputs['Detail'].default_value=2.3
    warp.inputs['Roughness'].default_value=.48
    link(geo.outputs['Position'],warp.inputs['Vector'])
    for frame,w in [(1,.2),(121,1.1),(241,.2)]:
        warp.inputs['W'].default_value=w
        warp.inputs['W'].keyframe_insert(data_path='default_value',frame=frame)
    scale=add('ShaderNodeVectorMath',-870,210)
    scale.operation='SCALE'
    scale.inputs['Scale'].default_value=.39
    link(warp.outputs['Color'],scale.inputs[0])
    distort=add('ShaderNodeVectorMath',-650,210)
    distort.operation='ADD'
    link(geo.outputs['Position'],distort.inputs[0])
    link(scale.outputs[0],distort.inputs[1])
    cells=add('ShaderNodeTexVoronoi',-430,210)
    cells.feature='DISTANCE_TO_EDGE'
    cells.voronoi_dimensions='2D'
    cells.inputs['Scale'].default_value=2.87
    link(distort.outputs[0],cells.inputs[0])
    val=add('ShaderNodeValToRGB',-200,210)
    ramp=val.color_ramp
    ramp.elements[0].position=.003
    ramp.elements[0].color=(2.65,3.19,3.42,1.)
    ramp.elements[1].position=.06
    ramp.elements[1].color=(.58,.77,.85,1.)
    ramp.elements.new(.024).color=(.91,1.23,1.3,1.)
    link(cells.outputs['Distance'],val.inputs[0])
    product=add('ShaderNodeMixRGB',245,100)
    product.blend_type='MULTIPLY'
    product.inputs[0].default_value=.72
    link(inp.outputs[0],product.inputs[1])
    link(val.outputs[0],product.inputs[2])
    link(product.outputs[0],out.inputs[0])
    for key,mat in styles.items():
        if key in ['lap','ripple'] or key.startswith('basin'):
            ripple(mat,key in ['lap','ripple'])
            continue
        if key in ['deck','rail','slip']: continue
        tree=mat.node_tree
        bs=tree.nodes['Principled BSDF']
        group_node=tree.nodes.new('ShaderNodeGroup')
        group_node.node_tree=group
        group_node.location=(-450,340)
        group_node.inputs[0].default_value=bs.inputs['Base Color'].default_value
        tree.links.new(group_node.outputs[0],bs.inputs['Base Color'])
        if key in ['sand','stone','granite','shale','river rock','pebble','silt','bark','branch']:
            geo=tree.nodes.new('ShaderNodeNewGeometry')
            geo.location=(-940,-70)
            tex=tree.nodes.new('ShaderNodeTexNoise')
            tex.location=(-700,-70)
            tex.inputs['Scale'].default_value=166 if key=='sand' else 91
            tex.inputs['Detail'].default_value=2.8
            tree.links.new(geo.outputs['Position'],tex.inputs['Vector'])
            bump=tree.nodes.new('ShaderNodeBump')
            bump.location=(-440,-70)
            bump.inputs['Strength'].default_value=.54
            bump.inputs['Distance'].default_value=.004
            tree.links.new(tex.outputs['Fac'],bump.inputs['Height'])
            tree.links.new(bump.outputs[0],bs.inputs['Normal'])
            tint=tree.nodes.new('ShaderNodeMixRGB')
            tint.blend_type='MULTIPLY'
            tint.location=(-140,240)
            tint.inputs[0].default_value=.71
            tree.links.new(group_node.outputs[0],tint.inputs[1])
            tree.links.new(tex.outputs['Fac'],tint.inputs[2])
            tree.links.new(tint.outputs[0],bs.inputs['Base Color'])


def water_volume(s):
    # A Cycles medium uses a short absorption length, a blue-green scattering
    # spectrum and anisotropic light diffusion. Retain clear foreground water.
    mat=finish('submersion','479FA5')
    nt=mat.node_tree
    n,link=nt.nodes,nt.links.new
    n.remove(n['Principled BSDF'])
    scatter=n.new('ShaderNodeVolumeScatter')
    scatter.location=(-650,260)
    scatter.inputs['Color'].default_value=(.163,.665,.78,1.)
    scatter.inputs['Density'].default_value=.128
    scatter.inputs['Anisotropy'].default_value=.36
    absorption=n.new('ShaderNodeVolumeAbsorption')
    absorption.location=(-650,60)
    absorption.inputs['Color'].default_value=(.18,.88,.96,1.)
    absorption.inputs['Density'].default_value=.235
    glow=n.new('ShaderNodeAddShader')
    glow.location=(-335,140)
    link(scatter.outputs[0],glow.inputs[0])
    link(absorption.outputs[0],glow.inputs[1])
    link(glow.outputs[0],n['Material Output'].inputs['Volume'])
    block=Batch()
    block.box('submersion',(0,0,-1.72),(39.99,37.99,3.369))
    vol=block.finish('Water column',s.collection,False)
    vol.display_type='WIRE'
    s.cycles.volume_bounces=1
    s.world.color=(.33,.64,.82)
    s.view_settings.look='AgX - Very High Contrast'
    s.view_settings.exposure=-.24
    bpy.data.scenes[POOL].view_settings.exposure=-.46
    s.objects['Lake ripple'].visible_shadow=False
    bpy.data.scenes[POOL].objects['Lap pool ripple'].visible_shadow=False
    bs=styles['lap'].node_tree.nodes['Principled BSDF']
    bs.inputs['Alpha'].default_value=.41
    bs.inputs['Transmission Weight'].default_value=.84


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    palette()
    lake=bpy.context.scene
    make_lake(lake)
    export(lake,'lake')
    pool=bpy.data.scenes.new(POOL)
    make_pool(pool)
    export(pool,'pool')
    cityscape=bpy.data.scenes.new(CITY)
    city(cityscape)
    creeks(cityscape)
    add_caustics()
    water_volume(lake)
    bpy.context.window.scene=lake
    for sc in [lake,pool,cityscape]:
        sc.use_fake_user=True
        sc.frame_set(1)
        sc.render.filepath='//../docs/tide/cycles/'+sc.camera['view']+'.jpg'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.clip_start=.015
            space.clip_end=23000
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
    check()
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True,relative_remap=False)
    print('Water library',FILE.name,FILE.stat().st_size,flush=True)


def check_layer(obj,key,total):
    """Read back each indexed component independently of the stored metadata."""
    v=np.empty((len(obj.data.vertices),3),'f')
    f=np.empty((len(obj.data.polygons),3),'i')
    obj.data.vertices.foreach_get('co',v.ravel())
    obj.data.loops.foreach_get('vertex_index',f.ravel())
    assert np.isfinite(v).all() and 0<=f.min() and f.max()<len(v)
    a=f.ravel().astype('i8')
    b=np.roll(f,-1,axis=1).ravel().astype('i8')
    pairs=np.sort(a*len(v)+b)
    assert np.all(pairs[1:]>pairs[:-1])
    assert np.array_equal(pairs,np.sort(b*len(v)+a))
    # Parallel label contraction for all disjoint wet regions.
    group=np.arange(len(v))
    while True:
        prev=group.copy()
        np.minimum.at(group,prev[a],prev[b])
        group=group[group]
        if np.array_equal(group,prev):
            break
    _,ids=np.unique(group,return_inverse=True)
    ids=ids.ravel()
    assert ids.max()+1==total
    # Center each shell before computing its volume, avoiding cancellation.
    local=v.astype('d')-v[group].astype('d')
    x,y,z=local[f].transpose(1,0,2)
    assert np.linalg.norm(np.cross(y-x,z-x),axis=1).min()>0
    volumes=np.bincount(ids[f[:,0]],np.einsum('ij,ij->i',x,np.cross(y,z))/6)
    assert len(volumes)==total and min(volumes)>0
    if key=='water8':
        water=json.loads((ROOT/'reports/water.json').read_text())
        assert len(f)==water['grid_8m']['triangles']
        assert np.isclose(volumes.sum()/.009,water['clipped_plan_m2'],rtol=.0005)
    else:
        creeks=json.loads((ROOT/'reports/creeks.json').read_text())
        assert hashlib.sha256((ROOT/'realtime/Creeks.glb').read_bytes()).hexdigest()==creeks['sha256']
        assert np.isclose(volumes.sum()/.125,creeks['area_m2'],rtol=.0001)
    if '--reference' in sys.argv:
        with np.load(ROOT/('derived/'+key+'.npz')) as ref:
            assert np.array_equal(ref['f'],f)
            assert np.array_equal(ref['v'][:,:2],v[:,:2])
            expected=ref['v'].copy()
            if key=='water8':
                top=np.unique(f[ref['mat']<7])
                lower=np.ones(len(v),bool)
                lower[top]=False
                expected[:,2]+=.016
                expected[lower,2]+=.116
            assert np.array_equal(expected,v)


def check(city_scene=None):
    counts=[]
    for name,glb,cams in [(LAKE,'lake',2),(POOL,'pool',2),(CITY,'basins',1)]:
        scene=bpy.data.scenes[name]
        if city_scene:
            assert scene.library and scene.library.filepath=='//'+LIB
            assert city_scene[name]==scene
        assert scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1
        assert scene.camera and sum(o.type=='CAMERA' for o in scene.objects)==cams
        assert scene.render.engine=='CYCLES' and scene['basis']
        path=OUT/(glb+'.glb')
        assert scene['download']==path.name
        assert scene['download_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
        assert scene['download_faces']==glb_faces(path)>0
        counts.append(scene['download_faces'])
        for o in scene.objects:
            if o.type!='MESH': continue
            assert len(o.data.polygons) and all(m and m.use_nodes for m in o.data.materials)
            assert all(x>0 for x in o.dimensions),o.name
        if name==LAKE:
            actors=[o for o in scene.objects if 'swim' in o]
            assert len(actors)==24
            assert all(o.animation_data and o.animation_data.action for o in actors)
            assert all(o.name in scene.objects for o in actors)
            assert 'Water column' in scene.objects
        elif name==POOL:
            assert scene['pool_hash']==hashlib.sha256((ROOT/'realtime/interiors/pool.glb').read_bytes()).hexdigest()
            assert 'Brushed steel ladders' in scene.objects
            assert abs(scene.objects['Porcelain and lane targets'].dimensions.z-2.224)<1e-4
            assert sum('activity' in o for o in scene.objects)==4
        else:
            assert tuple(scene['origin'])==(391000.,4025000.,350.)
            layer=scene.collection.children[LAYER]
            if city_scene:
                assert city_scene.collection.children[LAYER]==layer
            for o,total,key in [('Creeks 8m',91,'creeks8'),('Mapped ripple 8m',177,'water8')]:
                obj=layer.objects[o]
                assert obj['closed_components']==total and obj['terrain_pitch_m']==8
                check_layer(obj,key,total)
    print('Verified water studies, 177 mapped bodies, 91 creek volumes, 24 animated swimmers and',sum(counts),'GLB triangles',flush=True)


def attach():
    master=FILE.parent/'Bentonville.blend'
    assert Path(bpy.data.filepath).resolve()==master
    scene=bpy.context.scene
    assert tuple(scene['origin'])==(391000.,4025000.,350.)
    if not any(lib.filepath=='//'+LIB for lib in bpy.data.libraries):
        with bpy.data.libraries.load(str(FILE),link=True,relative=True) as (src,dst):
            dst.scenes=src.scenes
        for s in dst.scenes:
            assert s.library and s.name in [LAKE,POOL,CITY]
            scene[s.name]=s
        scene.collection.children.link(bpy.data.scenes[CITY].collection.children[LAYER])
    check(scene)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(master),compress=True,relative_remap=False)
    assert master.stat().st_size<100_000_000
    print('Linked',FILE.name,master.stat().st_size,'master bytes',flush=True)


def render(args):
    check()
    args.out.mkdir(parents=True,exist_ok=True)
    for key in args.views:
        scene=bpy.data.scenes[POOL if key=='pool' else LAKE]
        bpy.context.window.scene=scene
        scene.camera=next(o for o in scene.objects if o.type=='CAMERA' and o['view']==key)
        scene.render.resolution_x=args.width
        scene.render.resolution_y=round(args.width*.625)
        scene.cycles.samples=args.samples
        path=(args.out/(key+'.jpg')).resolve()
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        assert path.stat().st_size>1500
        print('Water view',key,path.stat().st_size,'bytes',flush=True)


if __name__=='__main__':
    c=argparse.ArgumentParser()
    c.add_argument('action',choices=['build','attach','render','check'])
    c.add_argument('--width',type=int,default=1120)
    c.add_argument('--samples',type=int,default=24)
    c.add_argument('--out',type=Path,default=ROOT/'docs/tide/cycles')
    c.add_argument('--views',nargs='+',default=['lake','turtle','pool'])
    args=c.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.action=='render':
        render(args)
    else:
        {'build':build,'check':check,'attach':attach}[args.action]()
