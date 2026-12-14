"""Build local city materials and a Geometry Nodes library from the Pass 5 GLB.
Usage, camera reference and tuning notes in docs/world_blender.md.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tempfile

import bpy
from mathutils import Quaternion, Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import blend_landmark4 as four
import blend_grove

SCENE = 'Street studies'
LAYER = '12   Ozark streets and crowns'
OPTICS = '13   Street cameras'
ROAD = 'Wheel path atlas'
ORIGIN = four.ORIGIN
LIB = ROOT/'master/Ozarks.blend'
MASTER = ROOT/'master/Bentonville.blend'
INPUT = ROOT/'derived/Ozarks8.glb'
MODEL = ROOT/'realtime/Ozarks.glb'
OUT = ROOT/'docs/world/cycles'
CAMERAS = ('twining', 'central', 'interstate', 'square', 'yards', 'hills')
DEFAULTS = ('twining', 'central', 'square', 'hills')
# Far trees retain the original city prototypes. Only one canopy is active per site.
TREE_RADIUS = 650.


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def read_xyz(mesh):
    a = np.empty((len(mesh.vertices), 3), dtype='<f4')
    mesh.vertices.foreach_get('co', a.ravel())
    return a


def road_axis(verts, faces):
    """Fit a tangent plane to the nearest drivable segment of each pavement face.

    The first two components are its horizontal normal. The third is the
    constant term in n dot position + c = 0. Zero marks a non-driving surface.
    This analytical field lets Cycles evaluate tread stripes between vertices.
    """
    grid = 24
    bucket = {}
    a, b = [], []
    for rec in json.loads((ROOT/'reports/drive.json').read_bytes())['ways']:
        nodes = np.array(rec[4:]).reshape(-1, 2)*[.01, -.01]
        for p, q in zip(nodes, nodes[1:]):
            if np.array_equal(p, q):
                continue
            ix = len(a)
            a.append(p)
            b.append(q)
            low = np.floor((np.minimum(p,q)-8)/grid).astype(int)
            high = np.floor((np.maximum(p,q)+8)/grid).astype(int)
            for x in range(low[0], high[0]+1):
                for y in range(low[1], high[1]+1):
                    bucket.setdefault(x*65536+y, []).append(ix)
    p = np.asarray(a)
    dp = np.asarray(b)-p
    l2 = np.square(dp).sum(axis=1)
    normal = dp[:, ::-1]*[-1., 1.]/np.sqrt(l2[:, None])
    plane = np.column_stack([normal, -np.sum(p*normal,axis=1)])
    centers = verts[faces, :2].mean(axis=1).astype(float)
    key = np.floor(centers/grid).astype(np.int64)@[65536, 1]
    order = key.argsort()
    out = np.zeros((len(faces), 3), dtype='<f4')
    for rows in np.split(order, np.nonzero(np.diff(key[order]))[0]+1):
        indices = bucket.get(key[rows[0]])
        if not indices:
            continue
        idx = np.array(indices)
        v = centers[rows, None, :]-p[idx]
        t = np.clip(np.sum(v*dp[idx], axis=2)/l2[idx], 0., 1.)
        d2 = np.sum(np.square(v-t[..., None]*dp[idx]), axis=2)
        choice = d2.argmin(axis=1)
        selected = d2[np.arange(len(choice)), choice] < 6.5**2
        out[rows[selected]] = plane[idx[choice[selected]]]
    return out


def wheel_source():
    # One point per top face, only three floats per face. The corresponding
    # object is a non-rendered source for the material attribute modifier.
    with np.load(ROOT/'derived/streets8.npz') as sf:
        m = sf['mat']
        n = np.count_nonzero(m==0)
        assert n > 0 and not m[:n].any()
        xyz = road_axis(sf['v'],sf['f'][:n])
    used = np.count_nonzero(np.any(xyz, axis=1))
    assert used > 10000 and np.isfinite(xyz).all()
    mesh = bpy.data.meshes.new(ROAD)
    mesh.vertices.add(n)
    mesh.vertices.foreach_set('co', xyz.ravel())
    mesh.update()
    source = bpy.data.objects.new(ROAD, mesh)
    source['field_hash'] = digest(xyz.tobytes())
    source.use_fake_user = True
    source['faces'] = int(n)
    source['matched'] = int(used)
    print('Wheel paths matched', used, 'of', n, 'top faces', flush=True)
    return source


def graph_for(ob,name):
    mod = ob.modifiers.new(name,'NODES')
    g = mod.node_group = bpy.data.node_groups.new(name,'GeometryNodeTree')
    for side in ('INPUT','OUTPUT'):
        g.interface.new_socket(name='Geometry',in_out=side,socket_type='NodeSocketGeometry')
    src = g.nodes.new('NodeGroupInput')
    src.location = (-710,320)
    out = g.nodes.new('NodeGroupOutput')
    out.location = (300,320)
    return g,src,out


def lane_field(ob,source):
    g,src,out = graph_for(ob, ROAD)
    ref = g.nodes.new('GeometryNodeObjectInfo')
    ref.inputs['Object'].default_value = source
    ref.location = (-740,80)
    pos = g.nodes.new('GeometryNodeInputPosition')
    pos.location = (-730,-215)
    index = g.nodes.new('GeometryNodeInputIndex')
    index.location = (-730,-285)
    lookup = g.nodes.new('GeometryNodeSampleIndex')
    lookup.location = (-430,60)
    lookup.data_type = 'FLOAT_VECTOR'
    lookup.domain='POINT'
    lookup.clamp = False
    put = g.nodes.new('GeometryNodeStoreNamedAttribute')
    put.data_type = 'FLOAT_VECTOR'
    put.domain='FACE'
    put.inputs['Name'].default_value='lane_plane'
    put.location = (-75,330)
    for a,b in [(ref.outputs['Geometry'], lookup.inputs['Geometry']),
                (pos.outputs[0],lookup.inputs['Value']), (index.outputs[0],lookup.inputs['Index']),
                (src.outputs[0],put.inputs['Geometry']), (lookup.outputs['Value'],put.inputs['Value']),
                (put.outputs[0],out.inputs[0])]:
        g.links.new(a,b)


class Weather:
    """Reusable metre-based finish, with linked colour, normal and response maps."""

    def __init__(self, kind):
        g = self.graph = bpy.data.node_groups.new('Surface • '+kind, 'ShaderNodeTree')
        for name,socket in [('Color','Color'),('Roughness','Float'),('Normal','Vector'),('Metallic','Float')]:
            for direction in ['INPUT','OUTPUT']:
                g.interface.new_socket(name=name,in_out=direction,socket_type='NodeSocket'+socket)
        self.cols = {}
        self.src = self.make('NodeGroupInput', -1)
        self.pos = self.make('ShaderNodeNewGeometry', 0).outputs['Position']
        self.dst = self.make('NodeGroupOutput', 23)
        # Both texture projections and noise fields live in the city's metre frame.
        broad = self.noise(.32,1,4,.6)
        rough = self.noise(36.,2,2.8,.59)
        tone = self.map(rough, .2,.8,.73,1.22,3)
        mottling = self.map(broad,.27,.74,.72,1.21,3)
        tint = self.math('MULTIPLY',tone,mottling,4)
        height = self.math('MULTIPLY',rough,.50,4)
        metal = self.src.outputs['Metallic']
        base_color = self.src.outputs['Color']
        gloss = self.map(rough,.23,.78,.83,1.15,5)
        distance = .012
        if kind == 'asphalt':
            gravel = self.noise(145.,2,2.5,.59)
            pigment = self.map(gravel,.22,.78,.65,1.4,4)
            tint = self.math('MULTIPLY',tint,pigment,5)
            # Edge distance in a distorted Voronoi diagram gives fine joined
            # cracks. Suppress most of the network with a second octave.
            cracks = self.edge(.8,2,.53)
            line = self.map(cracks,.0009,.0059,1.,0.,4)
            line = self.math('MULTIPLY',line,self.map(broad,.42,.57,0.,1.,4),5)
            patches = self.map(self.edge(.255,2,.07),.013,.035,0.,1.,4)
            patch = self.math('MULTIPLY',patches,self.map(self.noise(.21,2,1.3),.57,.65,0.,1.,4),5)
            worn = self.math('ADD',self.math('MULTIPLY',line,.69,6),
                             self.math('MULTIPLY',patch,.37,6),7)
            # Sample the fitted centreline in world coordinates.
            axis = self.make('ShaderNodeAttribute',1)
            axis.attribute_name = 'lane_plane'
            vec = self.make('ShaderNodeCombineXYZ', 2)
            xyz = self.make('ShaderNodeSeparateXYZ',1)
            self.feed(self.pos,xyz.inputs[0])
            self.feed(xyz.outputs['X'],vec.inputs['X'])
            self.feed(xyz.outputs['Y'],vec.inputs['Y'])
            vec.inputs['Z'].default_value = 1.
            dot = self.make('ShaderNodeVectorMath',3)
            dot.operation = 'DOT_PRODUCT'
            self.feed(vec.outputs[0],dot.inputs[0])
            self.feed(axis.outputs['Vector'],dot.inputs[1])
            dist = self.math('ABSOLUTE',dot.outputs['Value'],None,4)
            d1 = self.math('SUBTRACT',dist,.90,5)
            d2 = self.math('SUBTRACT',dist,2.48,5)
            track = self.math('MINIMUM',self.math('ABSOLUTE',d1,None,6),
                              self.math('ABSOLUTE',d2,None,6),7)
            fine = self.map(track,.016,.105,.145,0.,8)
            soft = self.map(track,.053,.42,.15,0.,8)
            rubber = self.math('MULTIPLY',self.math('ADD',fine,soft,9),mottling,10)
            worn = self.math('ADD',worn,rubber,11)
            tint = self.math('MULTIPLY',tint,self.math('SUBTRACT',1.,worn,12),13)
            height = self.math('SUBTRACT',self.math('MULTIPLY',gravel,.39,7),line,8)
            gloss = self.math('SUBTRACT',gloss,rubber,11)
            distance = .008
        elif kind in {'concrete','stone','stucco'}:
            aggregate = self.noise(113.,2,2.1,.51)
            height = self.math('ADD',height,self.math('MULTIPLY',aggregate,.57,4),5)
            distance=.009 if kind=='stucco' else .014
        elif kind in {'metal','car','glass','paint'}:
            tint = self.map(rough,.2,.8,.92,1.08,5)
            if kind=='paint':
                tint=self.map(rough,.3,.66,.59,1.08,6)
            distance={'metal':.002,'car':.00039,'glass':.00008,'paint':.0025}[kind]
            if kind=='metal':
                metal=self.map(broad,.2,.8,.61,.88,6)
            if kind=='car':
                metal=self.map(broad,.2,.8,.36,.59,6)
                gloss=self.map(rough,.25,.71,.27,.45,6)
        elif kind=='wood':
            scale = self.make('ShaderNodeVectorMath',1)
            scale.operation = 'MULTIPLY'
            self.feed(self.pos, scale.inputs[0])
            scale.inputs[1].default_value = (28.,28.,2.4)
            grain = self.noise(1.,2,4,.62,scale.outputs[0])
            tint = self.map(grain,.24,.7,.35,1.38,4)
            height = grain
        elif kind=='ground':
            # Resolve fine grass texture only where visible green response in
            # the source orthoimage is stronger than the red and blue mix.
            rgb=self.make('ShaderNodeSeparateXYZ',1)
            self.feed(base_color,rgb.inputs[0])
            rb=self.math('ADD',self.math('MULTIPLY',rgb.outputs[0],.44,2),
                         self.math('MULTIPLY',rgb.outputs[2],.56,2),3)
            green=self.math('SUBTRACT',rgb.outputs[1],rb,4)
            grass=self.map(green,.0004,.015,0.,1.,5)
            terrain=self.map(self.src.outputs['Roughness'],.64,.77,0.,1.,5)
            mask=self.math('MULTIPLY',grass,terrain,6)
            blades=self.noise(98.,4,2.8,.71)
            height=self.math('ADD',height,self.math('MULTIPLY',blades,mask,7),8)
            green_tint=self.vector('MULTIPLY',base_color,(.58,1.08,.30),9)
            graded=self.make('ShaderNodeMixRGB',10)
            self.feed(mask,graded.inputs[0])
            self.feed(base_color,graded.inputs[1])
            self.feed(green_tint,graded.inputs[2])
            base_color=graded.outputs[0]
            distance=.034
        elif kind=='roof':
            lines=self.make('ShaderNodeTexBrick',4)
            axis=self.make('ShaderNodeSeparateXYZ',1)
            self.feed(self.pos,axis.inputs[0])
            uv=self.make('ShaderNodeCombineXYZ',3)
            self.feed(self.math('ADD',axis.outputs[0],axis.outputs[1],2),uv.inputs['X'])
            self.feed(axis.outputs[2],uv.inputs['Y'])
            self.feed(uv.outputs[0],lines.inputs['Vector'])
            for label,value in [('Scale',1.),('Brick Width',.36),('Row Height',.098),
                                ('Mortar Size',.003),('Mortar Smooth',.20)]:
                lines.inputs[label].default_value=value
            cut=lines.outputs['Fac']
            dark=self.map(cut,0.,1.,.93,.39,5)
            tint=self.math('MULTIPLY',tint,dark,6)
            height=self.math('SUBTRACT',height,cut,7)
            distance=.005
        elif kind=='walls':
            # Retain all the original facade maps and glazing masks.
            tint = self.map(broad,.22,.69,.78,1.12,6)
            distance=.004
        normal = self.src.outputs['Normal']
        family = {'asphalt':'asphalt','metal':'metal','concrete':'walk',
                  'stucco':'stucco','walls':'stucco','stone':'stucco'}.get(kind)
        if family:
            tint,gloss,normal,metal = self.atlas(family,tint,gloss,normal,metal)
        mul = self.make('ShaderNodeMixRGB',21)
        mul.blend_type='MULTIPLY'
        mul.inputs[0].default_value=1.
        self.feed(base_color,mul.inputs[1])
        self.feed(tint,mul.inputs[2])
        bump = self.make('ShaderNodeBump',21)
        bump.inputs['Distance'].default_value=distance
        bump.inputs['Strength'].default_value=.64
        self.feed(height,bump.inputs['Height'])
        self.feed(normal,bump.inputs['Normal'])
        self.feed(bump.outputs[0],self.dst.inputs['Normal'])
        self.feed(mul.outputs[0],self.dst.inputs['Color'])
        self.feed(self.math('MULTIPLY',gloss,self.src.outputs['Roughness'],21),self.dst.inputs['Roughness'])
        self.feed(metal,self.dst.inputs['Metallic'])
        for node in tuple(g.nodes):
            if node.type=='GROUP_OUTPUT':
                continue
            if not any(o.links for o in node.outputs):
                g.nodes.remove(node)

    def atlas(self,family,tint,gloss,normal,metal):
        # UV-free triplanar sampling preserves authored building UVs, and
        # leaves the registered road mesh byte-identical to the survey mesh.
        spacing={'asphalt':9., 'walk':3., 'metal':1.4, 'stucco':2.4}[family]
        uv=self.vector('MULTIPLY',self.pos,(1./spacing,)*3,9)
        maps={}
        for part in ('color','normal','orm'):
            path=ROOT/'realtime/finishes'/f'{family}-{part}.jpg'
            im=bpy.data.images.get(path.name)
            if not im:
                im=bpy.data.images.load(str(path))
                im.colorspace_settings.name='sRGB' if part=='color' else 'Non-Color'
                im.pack()
                im['source_sha256']=digest(path.read_bytes())
                im['atlas']=path.name
                im.filepath=''
            image=self.make('ShaderNodeTexImage',10)
            image.image=im
            image.projection='BOX'
            image.projection_blend=.16
            self.feed(uv,image.inputs['Vector'])
            maps[part]=image.outputs['Color']
        orm=self.make('ShaderNodeSeparateXYZ',11)
        self.feed(maps['orm'],orm.inputs[0])
        tint=self.math('MULTIPLY',tint,self.math('MULTIPLY',orm.outputs[0],
                       {'asphalt':1.52,'walk':1.32,'metal':1.2,'stucco':1.16}[family],13),14)
        tint=self.vector('SCALE',maps['color'],tint,15)
        gloss=self.math('MULTIPLY',gloss,
                        self.math('MULTIPLY',orm.outputs[1],1.45 if family=='metal' else 1.22,12),13)
        if family=='metal':
            metal=self.math('MULTIPLY',metal,self.math('MULTIPLY',orm.outputs[2],1.35,12),13)
        # Tangent frames follow the vertical walls or the horizontal road,
        # retaining the pre-existing shading normal as the basis.
        xyz=self.make('ShaderNodeSeparateXYZ',11)
        self.feed(normal,xyz.inputs[0])
        flat=self.math('GREATER_THAN',self.math('ABSOLUTE',xyz.outputs[2],None,12),.70,13)
        axis=self.make('ShaderNodeCombineXYZ',15)
        self.feed(flat,axis.inputs['Y'])
        self.feed(self.math('SUBTRACT',1.,flat,14),axis.inputs['Z'])
        tangent=self.vector('NORMALIZE',self.vector('CROSS_PRODUCT',axis.outputs[0],normal,16),None,17)
        bitangent=self.vector('CROSS_PRODUCT',normal,tangent,18)
        xy=self.make('ShaderNodeSeparateXYZ',12)
        self.feed(maps['normal'],xy.inputs[0])
        delta=[]
        for key,vec in enumerate((tangent,bitangent)):
            amount=self.math('MULTIPLY',self.math('SUBTRACT',xy.outputs[key],.5,13),.89,14)
            delta.append(self.vector('SCALE',vec,amount,18))
        perturb=self.vector('ADD',delta[0],delta[1],19)
        return tint,gloss,self.vector('NORMALIZE',self.vector('ADD',normal,perturb,19),None,20),metal

    def vector(self,op,a,b,col):
        n=self.make('ShaderNodeVectorMath',col)
        n.operation=op
        self.feed(a,n.inputs[0])
        if b is not None:
            self.feed(b,n.inputs['Scale' if op=='SCALE' else 1])
        return n.outputs[0]

    def make(self, kind, col):
        node = self.graph.nodes.new(kind)
        node.location = (200*(col-8),340-450*self.cols.get(col,0))
        self.cols[col] = self.cols.get(col,0)+1
        return node

    def feed(self,v,dst):
        if hasattr(v,'node'):
            self.graph.links.new(v,dst)
        else:
            dst.default_value = v

    def math(self,op,a,b,col):
        n=self.make('ShaderNodeMath', col)
        n.operation=op
        self.feed(a,n.inputs[0])
        if b is not None:
            self.feed(b,n.inputs[1])
        return n.outputs[0]

    def noise(self,freq,col,detail=3,rough=.64,vector=None):
        n=self.make('ShaderNodeTexNoise',col)
        self.feed(self.pos if vector is None else vector,n.inputs['Vector'])
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']

    def edge(self,freq,col,distortion):
        n=self.make('ShaderNodeTexVoronoi',col)
        n.feature='DISTANCE_TO_EDGE'
        warped=self.make('ShaderNodeTexNoise',0)
        self.feed(self.pos,warped.inputs['Vector'])
        warped.inputs['Scale'].default_value=12.
        warped.inputs['Detail'].default_value=2.6
        shift=self.vector('SCALE',warped.outputs['Color'],.065,1)
        self.feed(self.vector('ADD',self.pos,shift,1),n.inputs['Vector'])
        n.inputs['Scale'].default_value=freq
        n.inputs['Randomness'].default_value=distortion
        return n.outputs['Distance']

    def map(self,fac,lo,hi,a,b,col):
        n=self.make('ShaderNodeMapRange',col)
        n.interpolation_type = 'SMOOTHSTEP'
        self.feed(fac,n.inputs[0])
        n.inputs[1].default_value=lo
        n.inputs[2].default_value=hi
        n.inputs[3].default_value=a
        n.inputs[4].default_value=b
        return n.outputs[0]


def select_kind(label):
    low=label.lower()
    if low.startswith(('wall · ','front · ')) or low in ('west walls','infill walls'):
        return 'walls'
    if 'roof' in low and low!='west roof':
        return 'roof'
    if low in ('street pavement', 'parking surface', 'clarendon access paving'):
        return 'asphalt'
    if 'crossing' in low or low.endswith('sign face'):
        return 'paint'
    if any(w in low for w in ('sidewalk','apron','curb','concrete','walk edge')):
        return 'concrete'
    if any(w in low for w in ('steel','iron','silver','galvanized','copper','metal','rail','bollard','flashing','vent grille','zinc')):
        if not (low.startswith('vehicle ') or 'enamel' in low):
            return 'metal'
    if any(w in low for w in ('glazing','glass')):
        return 'glass'
    if 'enamel' in low or low.startswith('vehicle ') or low=='wheel hub':
        return 'car'
    if any(w in low for w in ('timber','oak','wood','spruce','cedar')):
        return 'wood'
    if any(w in low for w in ('foundation','brick','stone','masonry','base','pavement edge','plinth','footing','coping','trail','bicycle path','soil','bed','stairs')):
        return 'stone'
    if any(w in low for w in ('walls','plaster','trim','pilaster')):
        return 'stucco'


def cover(mat,kind):
    name='Surface • '+kind
    group=bpy.data.node_groups.get(name) or Weather(kind).graph
    tree=mat.node_tree
    p=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    n=tree.nodes.new('ShaderNodeGroup')
    n.node_tree=group
    n.location=p.location.x-240,p.location.y
    g=tree.nodes.new('ShaderNodeNewGeometry')
    g.location=n.location.x-270,n.location.y-560
    mat['surface']=kind
    if kind=='car':
        p.inputs['Coat Weight'].default_value=.83
        p.inputs['Coat Roughness'].default_value=.14
    if kind=='glazing' or kind=='glass':
        p.inputs['Roughness'].default_value=.13
        p.inputs['IOR'].default_value=1.51
    for key,socket in [('Color','Base Color'),('Normal','Normal'),('Roughness','Roughness'),('Metallic','Metallic')]:
        old=p.inputs[socket]
        linked=old.links
        if linked:
            tree.links.new(linked[0].from_socket,n.inputs[key])
        elif key=='Normal':
            tree.links.new(g.outputs['Normal'],n.inputs[key])
        else:
            n.inputs[key].default_value=old.default_value
        tree.links.new(n.outputs[key],old)


def weather_city(base,source):
    """Local object slots keep linked meshes intact, including their UV and material IDs."""
    all_scenes = list(bpy.data.scenes)
    cache={}
    for c in list(base.collection.children):
        if c.name in (LAYER,OPTICS) or c.hide_render:
            continue
        if c.library:
            if c.library.filepath not in ('//Architecture.blend','//Streets.blend','//Relief.blend'):
                continue
            local=bpy.data.collections.new(c.name)
            for ob in c.objects:
                copy=ob.copy()
                local.objects.link(copy)
                assert copy.data==ob.data
            assert len(c.objects)==len(local.objects) and not len(c.children)
            for sc in all_scenes:
                if c in sc.collection.children[:]:
                    sc.collection.children.unlink(c)
                    sc.collection.children.link(local)
            c=local
        for ob in c.objects:
            if ob.type!='MESH':
                continue
            if ob.data.name=='streets8':
                lane_field(ob,source)
            for slot in ob.material_slots:
                mat=slot.material
                if mat is None or not mat.use_nodes:
                    continue
                clean=mat.name.split('.0')[0]
                kind='ground' if ob.data.name=='Ground' and clean.startswith(('USDA NAIP','ADOP ·')) else select_kind(clean)
                if not kind:
                    continue
                if mat not in cache:
                    derived=mat.copy()
                    derived.name='Weathered · '+clean
                    cover(derived,kind)
                    cache[mat]=derived
                slot.link='OBJECT'
                slot.material=cache[mat]
    print('Weathered',len(cache),'original material bindings',flush=True)


def lod(obj, near):
    # The far representation is retained even on machines with little GPU
    # memory. Equal distances belong to the near side to avoid boundary holes.
    g=obj.modifiers[0].node_group
    scatter=next(n for n in g.nodes if n.type=='INSTANCE_ON_POINTS')
    camera=g.nodes.new('GeometryNodeInputActiveCamera')
    camera.location=(-1410,540)
    location=g.nodes.new('GeometryNodeObjectInfo')
    location.location=(-1180,540)
    pos=g.nodes.new('GeometryNodeInputPosition')
    pos.location=(-1180,205)
    d=g.nodes.new('ShaderNodeVectorMath')
    d.operation='DISTANCE'
    d.location=(-925,510)
    far=g.nodes.new('ShaderNodeMath')
    far.operation='GREATER_THAN'
    far.inputs[1].default_value=TREE_RADIUS
    far.location=(-735,510)
    g.links.new(camera.outputs[0],location.inputs['Object'])
    g.links.new(location.outputs['Location'],d.inputs[0])
    g.links.new(pos.outputs[0],d.inputs[1])
    g.links.new(d.outputs['Value'],far.inputs[0])
    out=far
    if near:
        out=g.nodes.new('FunctionNodeBooleanMath')
        out.operation='NOT'
        out.location=(-525,535)
        g.links.new(far.outputs[0],out.inputs[0])
    g.links.new(out.outputs[0],scatter.inputs['Selection'])
    obj['range']='near' if near else 'far'


def accessor(doc,buf,index):
    a=doc['accessors'][index]
    v=doc['bufferViews'][a['bufferView']]
    n={'VEC3':3,'VEC4':4}[a['type']]
    assert a['componentType']==5126 and v['buffer']==0 and a['count']>0
    offset=v.get('byteOffset',0)+a.get('byteOffset',0)
    stride=v.get('byteStride',4*n)
    data=np.ndarray((a['count'],n),'<f4',buf,offset,(stride,4))
    assert offset+data.nbytes<=v.get('byteOffset',0)+v['byteLength']
    assert np.isfinite(data).all()
    return data


def placements(doc,buf,ext):
    attrs=ext['attributes']
    pos=accessor(doc,buf,attrs['TRANSLATION'])
    scale=accessor(doc,buf,attrs['SCALE'])
    q=accessor(doc,buf,attrs['ROTATION'])
    assert len(q)==len(pos)==len(scale) and np.min(scale)>0
    assert np.max(np.abs(np.linalg.norm(q,axis=1)-1.))<.001
    xyz=pos[:,[0,2,1]]*[1.,-1.,1.]
    size=scale[:,[0,2,1]]
    rotation=np.zeros_like(pos)
    rotation[:,2]=2*np.arctan2(q[:,1],q[:,3])
    for i in np.flatnonzero(np.any(q[:,[0,2]],axis=1)):
        x,y,z,w=q[i]
        rotation[i]=Quaternion((w,x,-z,y)).to_euler('XYZ')
    return tuple(np.ascontiguousarray(a,dtype='<f4') for a in (xyz,size,rotation))


def sway(obj):
    # Unit crown templates bend gently in the prevailing wind. The rooted
    # base has zero displacement. Extend the street timeline to animate.
    g,src,out=graph_for(obj,'Canopy breeze · '+obj.name)
    def new(name,x,y):
        n=g.nodes.new(name)
        n.location=x,y
        return n
    clock=new('GeometryNodeInputSceneTime',-1280,10)
    phase=new('ShaderNodeMath',-1060,10)
    phase.operation='MULTIPLY_ADD'
    phase.inputs[1].default_value=1.86
    phase.inputs[2].default_value=.73*obj['world5_id']
    cycle=new('ShaderNodeMath',-840,10)
    cycle.operation='SINE'
    pos=new('GeometryNodeInputPosition',-1280,-270)
    xyz=new('ShaderNodeSeparateXYZ',-1060,-270)
    ramp=new('ShaderNodeMath',-840,-270)
    ramp.operation='MULTIPLY'
    amplitude=new('ShaderNodeMath',-580,-80)
    amplitude.operation='MULTIPLY'
    amount=new('ShaderNodeVectorMath',-360,-80)
    amount.operation='SCALE'
    amount.inputs[0].default_value=(.044,.017,0)
    setpos=new('GeometryNodeSetPosition',20,320)
    for a,b in [(src.outputs[0],setpos.inputs[0]),(setpos.outputs[0],out.inputs[0]),
                (clock.outputs['Seconds'],phase.inputs[0]),(phase.outputs[0],cycle.inputs[0]),
                (pos.outputs[0],xyz.inputs[0]),(xyz.outputs['Z'],ramp.inputs[0]),
                (xyz.outputs['Z'],ramp.inputs[1]),(cycle.outputs[0],amplitude.inputs[0]),
                (ramp.outputs[0],amplitude.inputs[1]),(amplitude.outputs[0],amount.inputs['Scale']),
                (amount.outputs[0],setpos.inputs['Offset'])]:
        g.links.new(a,b)


def point_mesh(proto,arrays,trees):
    name=proto.name
    proto.name='Template · '+name
    m=bpy.data.meshes.new('Sites · '+name)
    sites=bpy.data.objects.new('Sites · '+name,m)
    xyz,scale,rotation=arrays
    m.vertices.add(len(xyz))
    m.vertices.foreach_set('co',xyz.ravel())
    m.update()
    for key,a in [('size_m',scale),('rotation',rotation)]:
        attr=m.attributes.new(key,'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',a.ravel())
    blend_grove.placement(sites,proto,name)
    mod=sites.modifiers[0]
    mod.node_group.name='Placement · '+name
    mod.name=mod.node_group.name
    mod.show_viewport=not trees and len(xyz)<800
    sites['instances']=len(xyz)
    if trees:
        sway(proto)
        lod(sites,True)
    return sites


def mesh_signature(obj):
    mesh=obj.data
    xyz=read_xyz(mesh)
    assert len(xyz) and np.isfinite(xyz).all()
    sha=hashlib.sha256(xyz.tobytes())
    if obj.get('instances'):
        assert obj['instances']==len(xyz)
        for attr in ('size_m','rotation'):
            data=np.empty_like(xyz)
            mesh.attributes[attr].data.foreach_get('vector',data.ravel())
            assert np.isfinite(data).all()
            if attr=='size_m':
                assert data.min()>0
            sha.update(data.tobytes())
    else:
        tri=np.empty(len(mesh.loops),'i')
        mesh.loops.foreach_get('vertex_index',tri)
        assert tri.min()>=0 and tri.max()<len(xyz)
        assert len(mesh.polygons)*3==len(tri)
        sha.update(tri.tobytes())
        mat=np.empty(len(mesh.polygons),'i')
        mesh.polygons.foreach_get('material_index',mat)
        assert mat.min()>=0 and mat.max()<len(mesh.materials)
        sha.update(mat.tobytes())
        if mesh.uv_layers:
            uv=np.empty((len(tri),2),'f')
            mesh.uv_layers.active.data.foreach_get('uv',uv.ravel())
            assert np.isfinite(uv).all()
            sha.update(uv.tobytes())
        for attr in mesh.color_attributes:
            color=np.empty((len(attr.data),4),'f')
            attr.data.foreach_get('color',color.ravel())
            assert np.isfinite(color).all()
            sha.update(color.tobytes())
    return sha.hexdigest()


def extract(path):
    # Native import is used for all mesh, material, UV and texture data.
    # Remove just the extension to avoid the creation of 100k+ scene objects.
    raw=path.read_bytes()
    magic,version,size,n,kind=struct.unpack('<4sIII4s',raw[:20])
    assert magic==b'glTF' and version==2 and size==len(raw) and kind==b'JSON'
    doc=json.loads(raw[20:20+n])
    buf=memoryview(raw)[28+n:]
    key='EXT_mesh_gpu_instancing'
    for k in ('extensionsUsed','extensionsRequired'):
        if key in doc.get(k,[]):
            doc[k].remove(key)
            if not doc[k]:
                del doc[k]
    inst={}
    for i,node in enumerate(doc['nodes']):
        node.setdefault('extras',{})['world5_id']=i
        if key in node.get('extensions',{}):
            inst[i]=node['extensions'].pop(key)
            if not node['extensions']:
                del node['extensions']
    assert inst
    chunk=json.dumps(doc,separators=(',',':')).encode()
    chunk+=b' '*(-len(chunk)%4)
    tmp=ROOT/'.tmp'
    tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as workspace:
        file=Path(workspace)/'prototypes.glb'
        with file.open('wb') as stream:
            stream.write(struct.pack('<4sIII4s',magic,version,28+len(chunk)+len(buf),len(chunk),kind))
            stream.write(chunk)
            stream.write(raw[20+n:28+n])
            stream.write(buf)
        assert bpy.ops.import_scene.gltf(filepath=str(file),import_pack_images=True,
                                          merge_vertices=False)=={'FINISHED'}
    return doc,buf,inst,digest(raw)


def world_layer(scene):
    before=set(scene.objects)
    doc,buf,inst,checksum=extract(INPUT)
    layer=bpy.data.collections.new(LAYER)
    scene.collection.children.link(layer)
    layer['source_sha256']=checksum
    layer['game_sha256']=digest(MODEL.read_bytes())
    layer['triangles']=0
    layer['instances']=0
    layer['trees']=0
    mats=set()
    seen=set()
    groups={}
    for obj in sorted(set(scene.objects)-before,key=lambda o:o.name):
        assert obj.type in {'EMPTY','MESH'}
        if obj.type=='EMPTY':
            continue
        i=obj['world5_id']
        node=doc['nodes'][i]
        seen.add(i)
        obj.data.name='Detail · '+node['name']
        obj['world5_sha256']=mesh_signature(obj)
        primitives=doc['meshes'][node['mesh']]['primitives']
        count=sum(doc['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3
                  for p in primitives)
        assert count==len(obj.data.polygons)
        mats.update(obj.data.materials)
        layer['triangles']+=count
        group=node['extras'].get('group','Details')
        if group not in groups:
            groups[group]=bpy.data.collections.new('World · '+group)
            layer.children.link(groups[group])
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        if i in inst:
            assert max(abs(obj.matrix_world[c][r]-int(c==r))
                       for c in range(4) for r in range(4))<.000001
            forest=group=='woodland' or node['name'].startswith('Forest ')
            arrays=placements(doc,buf,inst[i])
            sites=point_mesh(obj,arrays,forest)
            sites['world5_sha256']=mesh_signature(sites)
            layer['instances']+=sites['instances']
            if forest:
                layer['trees']+=sites['instances']
            obj=sites
        groups[group].objects.link(obj)
    assert seen=={i for i,node in enumerate(doc['nodes']) if 'mesh' in node}
    for mat in mats:
        assert mat and mat.use_nodes
        p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        if mat.name.startswith(('Coupe paint','Coupe glass')):
            p.inputs['Coat Weight'].default_value=.87
            p.inputs['Coat Roughness'].default_value=.065
        for label,levels in (('Coupe head',[1.,5.,14.]),('Coupe tail',[1.,1.8,3.]),
                             ('Verge • glow',[.06,5.,13.])):
            if mat.name.startswith(label):
                four.keyframes(p.inputs['Emission Strength'],levels)
                mat['timed_light']=True
        for n in mat.node_tree.nodes:
            if n.type=='TEX_IMAGE':
                im=n.image
                assert im and im.packed_file and min(im.size)>0
                im['source_sha256']=digest(im.packed_file.data)
                assert not im.filepath
    layer['batches']=len(seen)
    print('Shared art',dict(layer.items()),flush=True)
    return layer


def records():
    # ENU positions of the camera and target. All light and weather options
    # remain editable in the .blend. No raster composition of external images.
    shots={
        'twining':((-1044.460,-5461.456,40.481),(-1044.234,-5455.062,39.663)),
        'central':((1136.407,866.248,42.224),(1130.019,866.496,41.367)),
        'interstate':((3252.548,2196.873,42.806),(3257.23,2192.51,42.032)),
        'square':((581.,956.,46.857),(553.5,949.,49.14)),
        'yards':((-1044.3,-5404.,38.632),(-1025.,-5377.,40.355)),
        'hills':((860.,4290.,71.),(747.,5660.,-165.)),
    }
    for i,key in enumerate(CAMERAS):
        eye,target=shots[key]
        yield dict(id=key,eye=eye,target=target,fov=48 if i<3 else 58,
                   aspect=16/9,light='day',focus=(7.,7.,7.,22.,21.,195.)[i])


def render_settings(s):
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    s['origin']=ORIGIN
    s['CRS']='EPSG:26915 · NAD83 / UTM 15N'
    s['vertical']='NAVD88 metres · docs/elevation.md'
    s['camera_guide']='docs/world_blender.md'
    s.render.engine='CYCLES'
    s.render.resolution_percentage=100
    s.render.use_persistent_data=True
    s.render.image_settings.file_format='JPEG'
    s.render.image_settings.quality=95
    s.render.filepath='//../docs/world/cycles/'
    s.cycles.samples=16
    s.cycles.max_bounces=4
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=2
    s.cycles.transparent_max_bounces=10
    s.cycles.sample_clamp_indirect=3.6
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.04
    import _cycles
    s.cycles.use_denoising=_cycles.with_openimagedenoise
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    four.keyframes(s.view_settings,[-.91,.13,.32],'exposure')
    s.frame_start=1
    s.frame_end=3
    for time,idx in four.LIGHT.items():
        s.timeline_markers.new(time.title(),frame=idx)
    four.atmosphere(s)
    sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN')
    sun.rotation_euler=Vector((.95,.33,-.76)).to_track_quat('-Z','Y').to_euler()
    four.keyframes(sun.data,[6.45,.78,.16],'energy')
    s.world.node_tree.nodes['Background'].inputs['Strength'].default_value=1.44
    s.world.mist_settings.start=38.
    s.world.mist_settings.depth=2650.
    s.world.mist_settings.falloff='LINEAR'
    s.world.light_settings.distance=1.5
    layer=s.view_layers[0]
    layer.use_pass_diffuse_color=True
    layer.use_pass_mist=True
    layer.use_pass_ambient_occlusion=True
    s.use_nodes=True
    tree=s.node_tree
    link=tree.links.new
    def add(kind,x,y):
        n=tree.nodes.new('CompositorNode'+kind)
        n.location=x,y
        return n
    src=tree.nodes['Render Layers']
    src.location=-1010,120
    occ=add('MixRGB',-750,310)
    occ.blend_type='MULTIPLY'
    occ.inputs[0].default_value=.18
    link(src.outputs['Image'],occ.inputs[1])
    link(src.outputs['AO'],occ.inputs[2])
    denoise=add('Bilateralblur',-510,350)
    denoise.sigma_space=1.5
    denoise.sigma_color=.055
    denoise.iterations=1
    link(occ.outputs[0],denoise.inputs[0])
    link(src.outputs['DiffCol'],denoise.inputs[1])
    haze=add('Math',-510,90)
    haze.operation='MULTIPLY'
    haze.inputs[1].default_value=.245
    link(src.outputs['Mist'],haze.inputs[0])
    mix=add('MixRGB',-255,280)
    link(haze.outputs[0],mix.inputs[0])
    link(denoise.outputs[0],mix.inputs[1])
    four.keyframes(mix.inputs[2],[(1.12,1.39,1.6,1),(.27,.45,.59,1),(.019,.036,.095,1)])
    bloom=add('Glare',-15,280)
    bloom.glare_type='FOG_GLOW'
    bloom.quality='HIGH'
    bloom.size=7
    bloom.threshold=2.0
    bloom.mix=-.83
    link(mix.outputs[0],bloom.inputs[0])
    output=tree.nodes['Composite']
    output.location=220,280
    link(bloom.outputs[0],output.inputs[0])
    cam=next(o for o in s.objects if o.get('reference_view')==CAMERAS[0])
    four.frame(s,cam,1200)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.name=SCENE
    wheel_source()
    world_layer(s)
    optics=bpy.data.collections.new(OPTICS)
    s.collection.children.link(optics)
    for view in records():
        cam=four.camera(view,optics)
        cam.data.clip_end=64000.
        cam.data.dof.use_dof=True
        cam.data.dof.aperture_fstop=3.2
        cam.data.dof.focus_distance=view['focus']
    render_settings(s)
    check()
    four.save(LIB)


def attach(persist=True):
    assert Path(bpy.data.filepath).resolve()==MASTER
    base=bpy.context.scene
    assert tuple(base['origin'])==ORIGIN and base.name!=SCENE
    if SCENE not in bpy.data.scenes:
        with bpy.data.libraries.load(str(LIB),link=True,relative=True) as (src,dst):
            assert {LAYER,OPTICS}<=set(src.collections)
            dst.collections=[LAYER,OPTICS]
            dst.objects=[ROAD]
        layer,optics=dst.collections
        weather_city(base,dst.objects[0])
        for ob in base.objects:
            if ob.name.startswith('Canopy sites'):
                lod(ob,False)
        base.collection.children.link(layer)
        bpy.data.scenes[four.STUDY].collection.children.link(layer)
        s=bpy.data.scenes.new(SCENE)
        s.use_fake_user=True
        for c in base.collection.children:
            if not c.hide_render and not c.name.startswith('06   Camera atlas'):
                s.collection.children.link(c)
        s.collection.children.link(optics)
        bpy.context.window.scene=s
        render_settings(s)
        bpy.context.window.scene=base
        base[SCENE]=s
    check(base)
    if persist:
        four.save(MASTER)


def check_lod(obj,near):
    assert obj.get('range')==('near' if near else 'far')
    mod=obj.modifiers[0]
    assert mod.type=='NODES' and mod.show_render
    g=mod.node_group
    assert any(n.bl_idname=='GeometryNodeInputActiveCamera' for n in g.nodes)
    cull=next(n for n in g.nodes if n.type=='MATH' and n.operation=='GREATER_THAN')
    assert cull.inputs[1].default_value==TREE_RADIUS
    selection=next(n for n in g.nodes if n.type=='INSTANCE_ON_POINTS').inputs['Selection']
    linked=selection.links[0].from_node
    if near:
        assert linked.bl_idname=='FunctionNodeBooleanMath' and linked.operation=='NOT'
        linked=linked.inputs[0].links[0].from_node
    assert linked==cull


def check_reference(layer):
    """Compare every pose to the rebuild GLB in its native coordinate frame."""
    raw=INPUT.read_bytes()
    assert layer['source_sha256']==digest(raw)
    n=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+n])
    buf=memoryview(raw)[28+n:]
    transform=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]],dtype=float)
    checked=set()
    for obj in layer.all_objects:
        prototype=obj
        if obj.get('instances'):
            graph=obj.modifiers[0].node_group
            node=next(n for n in graph.nodes if n.type=='OBJECT_INFO' and n.inputs['As Instance'].default_value)
            prototype=node.inputs['Object'].default_value
        index=prototype['world5_id']
        assert index not in checked
        checked.add(index)
        origin=doc['nodes'][index]
        if 'matrix' in origin:
            matrix=np.array(origin['matrix']).reshape(4,4).T
            expected=transform@matrix@transform.T
            assert np.allclose(np.array(obj.matrix_world),expected,rtol=0,atol=.00055),obj.name
        if obj.get('instances'):
            ext=origin['extensions']['EXT_mesh_gpu_instancing']
            pos,size,rot=placements(doc,buf,ext)
            assert np.array_equal(read_xyz(obj.data),pos)
            for key,expected in [('size_m',size),('rotation',rot)]:
                actual=np.empty_like(expected)
                obj.data.attributes[key].data.foreach_get('vector',actual.ravel())
                assert np.allclose(actual,expected,rtol=0,atol=1.e-6)
        else:
            assert 'EXT_mesh_gpu_instancing' not in origin.get('extensions',{})
    assert checked=={i for i,node in enumerate(doc['nodes']) if 'mesh' in node}
    print('Verified all object and instance transforms against',INPUT.name,flush=True)


def check_placements(scene,cameras,sites):
    """Evaluate the modifier stacks in two disjoint views, with both LODs on."""
    original=bpy.context.window.scene
    active=scene.camera
    trees={o:o.modifiers[0].show_viewport for o in scene.objects if o.get('range') in ('near','far')}
    bpy.context.window.scene=scene
    try:
        for o in trees:
            o.modifiers[0].show_viewport=True
        for key in ('twining','hills'):
            scene.camera=cameras[key]
            counts={'near':0,'far':0}
            graph=bpy.context.evaluated_depsgraph_get()
            for instance in graph.object_instances:
                if instance.is_instance and instance.parent and instance.parent.original in trees:
                    counts[instance.parent.original['range']]+=1
            distance=np.linalg.norm(sites-np.array(scene.camera.location),axis=1)
            near=int(np.count_nonzero(distance<=TREE_RADIUS))
            assert 0<near<len(sites) and counts['near']==near and counts['far']==len(sites)-near
            print('Evaluated',key,counts['near'],'near and',counts['far'],'far crowns',flush=True)
    finally:
        for o,enabled in trees.items():
            o.modifiers[0].show_viewport=enabled
        scene.camera=active
        bpy.context.window.scene=original


def check(base=None):
    s=bpy.data.scenes[SCENE]
    assert s.render.engine=='CYCLES' and s.unit_settings.system=='METRIC'
    assert tuple(s['origin'])==ORIGIN and s.unit_settings.scale_length==1
    assert s.world.use_nodes and any(n.type=='TEX_SKY' and n.sky_type=='NISHITA'
                                     for n in s.world.node_tree.nodes)
    assert s.use_nodes and {'GLARE','BILATERALBLUR','MIX_RGB'}<={n.type for n in s.node_tree.nodes}
    assert s.view_layers[0].use_pass_mist and s.view_layers[0].use_pass_ambient_occlusion
    assert s.frame_start==1 and s.frame_end==3 and s.view_settings.view_transform=='AgX'
    assert s.camera
    cameras={o['reference_view']:o for o in s.objects if o.type=='CAMERA'}
    assert set(cameras)==set(CAMERAS)
    for view in records():
        c=cameras[view['id']]
        assert c.data.dof.use_dof and abs(c.data.dof.focus_distance-view['focus'])<.0001
        assert (c.location-Vector(view['eye'])).length<.001
        assert (-c.rotation_euler.to_matrix().col[2]).dot((Vector(view['target'])-c.location).normalized())>.99999
        assert abs(math.degrees(c.data.angle_y)-view['fov'])<.0001
    layer=s.collection.children[LAYER]
    assert layer['game_sha256']==digest(MODEL.read_bytes())
    if '--reference' in sys.argv:
        check_reference(layer)
    atlases=set()
    lights=set()
    trees=[]
    batches=instances=triangles=0
    for obj in layer.all_objects:
        assert obj.type=='MESH' and not obj.is_missing and not obj.hide_render
        assert obj['world5_sha256']==mesh_signature(obj),obj.name
        batches+=1
        if obj.get('instances'):
            instances+=len(obj.data.vertices)
            mod=obj.modifiers[0]
            assert mod.show_render and mod.type=='NODES'
            if obj.get('range'):
                check_lod(obj,True)
                trees.append(read_xyz(obj.data))
            ref=next(n for n in mod.node_group.nodes if n.type=='OBJECT_INFO' and n.inputs['As Instance'].default_value)
            obj=ref.inputs['Object'].default_value
            assert obj and not obj.is_missing
            if obj.get('group')=='woodland':
                assert any(n.bl_idname=='GeometryNodeInputSceneTime' for n in obj.modifiers[0].node_group.nodes)
            assert obj['world5_sha256']==mesh_signature(obj),obj.name
        triangles+=len(obj.data.polygons)
        for mat in obj.data.materials:
            assert mat and mat.use_nodes and not mat.is_missing
            if mat.get('timed_light'):
                assert mat.node_tree.animation_data and mat.node_tree.animation_data.action
                lights.add(mat)
            for n in mat.node_tree.nodes:
                if n.type!='TEX_IMAGE' or n.image in atlases:
                    continue
                im=n.image
                assert im and im.packed_file and min(im.size)>0
                assert im['source_sha256']==digest(im.packed_file.data)
                atlases.add(im)
                im.buffers_free()
    assert atlases and len(lights)>=7
    assert batches==layer['batches'] and instances==layer['instances'] and triangles==layer['triangles']
    trees=np.concatenate(trees)
    expected=json.loads((ROOT/'reports/plantings.json').read_bytes())['stems']
    assert len(trees)==layer['trees']==expected
    source=bpy.data.objects[ROAD]
    xyz=read_xyz(source.data)
    assert source['field_hash']==digest(xyz.tobytes())
    assert int(np.count_nonzero(np.any(xyz,axis=1)))==source['matched']>10000
    assert len(xyz)==source['faces']
    if base:
        assert base.collection.children[LAYER]==layer
        assert base[SCENE]==s and s.collection.children[OPTICS].library.filepath=='//'+LIB.name
        assert source.library==layer.library and layer.library.filepath=='//'+LIB.name
        assert all(s.collection.children.get(c.name)==c for c in base.collection.children
                   if not c.hide_render and not c.name.startswith('06   Camera atlas'))
        road=next(o for o in base.objects if o.type=='MESH' and o.data.name=='streets8')
        field=road.modifiers[ROAD]
        assert field.show_render and any(n.type=='OBJECT_INFO' and n.inputs['Object'].default_value==source
                                         for n in field.node_group.nodes)
        indices=np.empty(len(road.data.polygons),'i')
        road.data.polygons.foreach_get('material_index',indices)
        assert np.count_nonzero(indices==0)==len(xyz) and not indices[:len(xyz)].any()
        far=[o for o in base.objects if o.name.startswith('Canopy sites')]
        for obj in far:
            check_lod(obj,False)
        far=np.concatenate([read_xyz(o.data) for o in far])
        def sorted_sites(a):
            return a[np.lexsort((a[:,2],a[:,1],a[:,0]))]
        assert np.allclose(sorted_sites(trees),sorted_sites(far),rtol=0,atol=.001)
        if '--reference' in sys.argv:
            check_placements(s,cameras,trees)
        finishes={m.material for o in base.objects if o.type=='MESH'
                  for m in o.material_slots if m.material and m.material.get('surface')}
        kinds={m['surface'] for m in finishes}
        assert {'ground','asphalt','concrete','paint','car','metal','stucco','glass','wood','walls','roof','stone'}<=kinds
        maps=set()
        for m in finishes:
            shader=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            for name in ('Normal','Roughness','Metallic','Base Color'):
                src=shader.inputs[name].links[0].from_node
                assert src.type=='GROUP' and src.node_tree.name=='Surface • '+m['surface']
            for n in src.node_tree.nodes:
                if n.type=='TEX_IMAGE':
                    assert n.image
                    maps.add(n.image)
        assert len(maps)==12
        for im in maps:
            assert im.packed_file and min(im.size)>0
            assert digest(im.packed_file.data)==im['source_sha256']==digest((ROOT/'realtime/finishes'/im['atlas']).read_bytes())
            im.buffers_free()
        print('Verified',len(finishes),'PBR bindings,',len(maps),'packed channels,',
              source['matched'],'lane planes and canopy LOD pairs',flush=True)
    print('WORLD PASS',batches,'batches,',triangles,'source faces,',instances,'instances,',
          len(atlases),'packed textures,',len(lights),'lamp finishes,',len(cameras),'cameras',flush=True)


def render(args):
    assert Path(bpy.data.filepath).resolve()==MASTER
    if args.preview:
        attach(persist=False)
    else:
        check(bpy.context.scene)
    scene=bpy.data.scenes[SCENE]
    bpy.context.window.scene=scene
    scene.cycles.samples=args.samples
    args.out.mkdir(exist_ok=True,parents=True)
    cameras={o['reference_view']:o for o in scene.objects if o.type=='CAMERA'}
    for key in (args.views or DEFAULTS):
        path=(args.out/(key+'.jpg')).resolve()
        if args.resume and path.is_file():
            continue
        four.frame(scene,cameras[key],args.width,args.light)
        scene.render.filepath=str(path)
        print('STREET VIEW',key,args.width,scene.frame_current,flush=True)
        assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
        assert path.is_file() and path.stat().st_size>1500
        print('STREET CAPTURED',key,path.stat().st_size,'bytes',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['build','attach','check','render'])
    parser.add_argument('--samples',type=int,default=16)
    parser.add_argument('--width',type=int,default=1200)
    parser.add_argument('--views',nargs='+',choices=CAMERAS)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--light',choices=list(four.LIGHT))
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--reference',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.action=='render':
        render(args)
    elif args.action=='check':
        check(bpy.context.scene if Path(bpy.data.filepath).resolve()==MASTER else None)
    else:
        {'build':build,'attach':attach}[args.action]()
