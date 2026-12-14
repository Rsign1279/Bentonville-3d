"""Blender 4.3 city library writer. Run from the repository root."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path('scripts').resolve()))
import facade_uv
ROOT=Path('master').resolve()
FINISH=ROOT/'finishes'
ORIGIN=np.array([391000.,4025000.,350.])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
scene['CRS']='EPSG:26915 • NAD83 / UTM 15N'
scene['vertical']='NAVD88 metres • see docs/elevation.md'
scene['origin']=tuple(ORIGIN)
scene['credit']='© OpenStreetMap contributors • USGS • AGIO • Microsoft • Meta & WRI • see SOURCES.md'
scene.render.engine='CYCLES'
scene.cycles.samples=16
scene.cycles.max_bounces=3
scene.cycles.diffuse_bounces=1
scene.cycles.glossy_bounces=1
scene.cycles.use_denoising=False
scene.cycles.sample_clamp_indirect=3
scene.render.resolution_x=1600
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=94
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.87
scene.render.use_persistent_data=True
# The Debian Blender build has no OpenImageDenoise. Apply an edge-aware
# compositor filter guided by diffuse albedo, preserving detail on the maps.
scene.use_nodes=True
scene.view_layers[0].use_pass_diffuse_color=True
nt=scene.node_tree
rl=nt.nodes.get('Render Layers')
output=nt.nodes.get('Composite')
output.location=(620,240)
flt=nt.nodes.new('CompositorNodeBilateralblur')
flt.location=(220,170)
flt.sigma_space=1.65
flt.sigma_color=.085
flt.iterations=1
nt.links.new(rl.outputs['Image'],flt.inputs['Image'])
nt.links.new(rl.outputs['DiffCol'],flt.inputs['Determinator'])
nt.links.new(flt.outputs[0],output.inputs[0])
bpy.context.preferences.filepaths.save_version=0


def group(name):
    coll=bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll


def add(name,data,coll):
    obj=bpy.data.objects.new(name,data)
    coll.objects.link(obj)
    return obj


def color(code):
    channels=[int(code[k:k+2],16)/255 for k in [1,3,5]]
    return tuple(x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4 for x in channels)+(1,)


def bitmap(tree,path,x,y,srgb=True):
    assert path.exists(),path
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(path),check_existing=True)
    if not srgb: node.image.colorspace_settings.name='Non-Color'
    node.location=(x,y)
    return node


def cycle(socket,day,night,attr='default_value'):
    for t,value in ((1,day),(2,night)):
        setattr(socket,attr,value)
        socket.keyframe_insert(data_path=attr,frame=t)
    setattr(socket,attr,day)


def material(name,code='#b5b5b5',rough=.7,metal=0,tex=None,mask=None,repeat=True,tint=False,bump=0):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=color(code)
    mat.use_nodes=True
    tree=mat.node_tree
    p=tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=color(code)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if tex:
        im=bitmap(tree,tex,-930,540)
        if not repeat: im.extension='EXTEND'
        socket=im.outputs['Color']
        if tint:
            # Preserve the neutral window reflections in the roughness mask.
            mix=tree.nodes.new('ShaderNodeMixRGB')
            mix.blend_type='MULTIPLY'
            mix.location=(-500,510)
            mix.inputs[0].default_value=.88
            tree.links.new(socket,mix.inputs[1])
            mix.inputs[2].default_value=color(code)
            socket=mix.outputs[0]
        tree.links.new(socket,p.inputs['Base Color'])
    if mask:
        m=bitmap(tree,mask,-930,110,False)
        if not repeat: m.extension='EXTEND'
        tree.links.new(m.outputs['Color'],p.inputs['Roughness'])
        if tint:tree.links.new(m.outputs['Color'],mix.inputs[0])
    glass=('glazing' in name.lower() and 'Vehicle' not in name) or name in ('Diffuser','Lamp glass','Window glass')
    if (tint and mask) or glass:
        p.inputs['Emission Color'].default_value=color('#ffc37d')
        strength=p.inputs['Emission Strength']
        if glass:
            cycle(strength,0.,6. if name in ('Diffuser','Lamp glass') else .86)
        else:
            windows=tree.nodes.new('ShaderNodeMath')
            windows.operation='LESS_THAN'
            windows.inputs[1].default_value=.42
            windows.location=(-670,-100)
            tree.links.new(m.outputs['Color'],windows.inputs[0])
            level=tree.nodes.new('ShaderNodeMath')
            level.operation='MULTIPLY'
            level.location=(-460,-120)
            tree.links.new(windows.outputs[0],level.inputs[0])
            cycle(level.inputs[1],0.,1.25)
            tree.links.new(level.outputs[0],strength)
    if bump:
        relief=tree.nodes.new('ShaderNodeBump')
        relief.location=(-240,-270)
        relief.inputs['Strength'].default_value=.24
        relief.inputs['Distance'].default_value=bump
        if not tex:
            noise=tree.nodes.new('ShaderNodeTexNoise')
            noise.location=(-770,-230)
            noise.inputs['Scale'].default_value=17
            socket=noise.outputs['Fac']
        tree.links.new(socket,relief.inputs['Height'])
        tree.links.new(relief.outputs['Normal'],p.inputs['Normal'])
    if name=='Porcelain sign':
        p.inputs['Emission Color'].default_value=color('#ffdfbd')
        cycle(p.inputs['Emission Strength'],0.,1.8)
    return mat


def make_mesh(name,v,f,materials,mat,uv=None,smooth=False):
    mesh=bpy.data.meshes.new(name)
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set('co',np.ascontiguousarray(v,'f').ravel())
    mesh.loops.add(f.size)
    mesh.loops.foreach_set('vertex_index',np.ascontiguousarray(f,'i').ravel())
    mesh.polygons.add(len(f))
    mesh.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    for m in materials: mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',np.ascontiguousarray(mat,'i'))
    mesh.update(calc_edges=True)
    if uv is not None:
        layer=mesh.uv_layers.new(name='Survey UV')
        layer.data.foreach_set('uv',np.ascontiguousarray(uv,'f').ravel())
    if smooth:
        mesh.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    assert not mesh.validate(verbose=False), name
    assert len(mesh.polygons)==len(f)
    print(name,'vertices',len(v),'faces',len(f),flush=True)
    return mesh


def ground_materials(tiles):
    mats=[]
    for x,y in tiles:
        key=f'{x}_{y}'
        mats.append(material('USDA NAIP 2025 · '+key,'#727657',tex=ROOT/'tiles'/(key+'.jpg'),
                             mask=ROOT/'tiles'/(key+'_r.png'),repeat=False,bump=.014))
    return mats


def relief():
    coll=group('01   Ground')
    d=np.load('derived/ground8.npz')
    v,f,mat,tiles,nf=[d[k] for k in ('v','f','mat','tiles','nf')]
    mats=ground_materials(tiles)
    mats.append(material('Section · soil','#725142'))
    uv=np.zeros((len(f),3,2),'f')
    for i in range(0,int(nf),100000):
        z=slice(i,min(i+100000,int(nf)))
        uv[z]=(v[f[z],:2]+ORIGIN[:2]-tiles[mat[z],None,:])/1024
    assert uv.min()>=0 and uv.max()<=1
    add('3DEP · 8 m TIN',make_mesh('Ground',v,f,mats,mat,uv),coll)
    return 'Relief'


def buildings():
    coll=group('02   Architecture')
    data=np.load('derived/standing.npz')
    v,f,mat,uv,labels=[data[k] for k in ('v','f','mat','uv','labels')]
    mats=ground_materials(np.load('derived/ground8.npz')['tiles'])
    facade_uv.rechart(v,f,uv,mat,labels,len(mats))
    styles=json.loads(Path('derived/styles.json').read_text())
    kinds={'siding':('siding','#d1c6b4'),'brick':('brick','#bc8166'),
           'industrial':('metal','#b9b6ab'),'sandstone':('concrete','#d4c9b8')}
    for key,style in styles.items():
        kinds[key]=(style['facade'].split('_')[0],style['hex'])
    colors={'white':'#dddcd2','grey':'#878787','peel':'#c47f77','copper':'#c1c3bd','silver':'#a3a7a6',
            'glass':'#567789','dark':'#494a4b','gravel':'#aa9e8d'}
    for label in labels.tolist():
        if label=='base':
            m=material('Footing','#64564a')
        elif label.startswith('roof_'):
            k=label[5:]
            m=material('Roof · '+k,colors[k],.24 if k=='glass' else .57,.46 if k=='silver' else .23 if k=='copper' else 0,bump=.018)
        elif label in ['walmart_museum','courthouse']:
            m=material('Front · '+label,tex=FINISH/(label+'.png'),repeat=False,bump=.04)
        else:
            kind,code=kinds[label]
            kind={'limestone':'concrete'}.get(kind,kind)
            m=material('Wall · '+styles.get(label,{}).get('name',label),code,tex=FINISH/(kind+'.jpg'),
                       mask=FINISH/(kind+'_r.png'),tint=True,bump=.055)
        mats.append(m)
    obj=add('Roof survey & envelopes',make_mesh('Buildings',v,f,mats,mat,uv),coll)
    obj['count']=json.loads(Path('reports/refresh.json').read_text())['architecture']['retained']
    details(extra=True)
    return 'Architecture'


def guides():
    coll=group('05   Survey guides   ·   toggle to inspect')
    coll.hide_render=True
    coll.hide_viewport=True
    for name in ('routes','remaining'):
        data=np.load('derived/'+name+'.npz')
        v,n=data['v'],data['counts']
        ends=n.cumsum()-1
        line=np.repeat(data['group'],n) if name=='routes' else np.full(len(v),3)
        valid=np.ones(len(v),bool)
        valid[ends]=False
        for i in np.unique(line):
            a=np.flatnonzero((line==i)&valid)
            use=np.flatnonzero(line==i)
            edge=np.searchsorted(use,np.column_stack((a,a+1))).astype('i')
            title=['Street axes','Cycle routes','Footpaths & trails','Heights unresolved'][i]
            m=bpy.data.meshes.new(title)
            m.vertices.add(len(use))
            m.vertices.foreach_set('co',v[use].ravel())
            m.edges.add(len(edge))
            m.edges.foreach_set('vertices',edge.ravel())
            m.update()
            obj=add(title,m,coll)
            obj.display_type='WIRE'
            obj.show_in_front=True
            obj.hide_render=True
            obj.color=color(['#c85726','#00984b','#9136bb','#ff2727'][i])
            obj['lines']=int((line[ends]==i).sum())


def furniture():
    data=np.load('derived/furniture.npz')
    palette=[material('Steel','#2c3839',.38,.6),material('Timber','#94623f'),material('Galvanized','#999a92',.45,.45),
             material('Diffuser','#e8e6cf',.21),material('Rubber','#171a1a'),
             material('Square · bed','#697046',bump=.04),material('Square · coping','#c3bfa9',bump=.012),
             material('Square · winter profile','#35492e',bump=.05),
             material('Signal green','#22604a',.22),material('Signal amber','#7b501f',.22),
             material('Signal red','#9e3022',.22)]
    add('OSM · street assets',make_mesh('Furniture',data['v'],data['f'],palette,data['mat']),group('03   Streetscape'))


def forest():
    trees=group('04   Canopy')
    data=np.load('derived/full_trees.npz')
    points,h,r,c=[data[k] for k in ('v','h','r','c')]
    rng=np.random.default_rng(123)
    species=np.where(c,4,rng.integers(0,4,len(c)))
    bark=material('Bark','#4a392a',bump=.05)
    for k in range(5):
        proto=np.load('derived/tree%d.npz'%k)
        palette=[bark]
        for j,s in enumerate(['#415326','#667238','#7b873e','#536a28'] if k!=4 else ['#284b38','#305532','#456636','#35582e']):
            m=material(f'Leaves {k}.{j}',s,rough=.68,bump=.02)
            m.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value=.04
            nodes=m.node_tree.nodes
            noise=next(n for n in nodes if n.type=='TEX_NOISE')
            noise.inputs['Scale'].default_value=76
            noise.inputs['Detail'].default_value=3
            ramp=nodes.new('ShaderNodeValToRGB')
            ramp.location=(-450,275)
            ramp.color_ramp.elements[0].position=.29
            ramp.color_ramp.elements[0].color=color('#1f300f')
            ramp.color_ramp.elements[1].position=.72
            ramp.color_ramp.elements[1].color=tuple(x*1.7 for x in color(s)[:3])+(1,)
            m.node_tree.links.new(noise.outputs['Fac'],ramp.inputs[0])
            m.node_tree.links.new(ramp.outputs['Color'],nodes['Principled BSDF'].inputs['Base Color'])
            palette.append(m)
        tree_mesh=make_mesh(f'Crown {k}',proto['v'],proto['f'],palette,proto['mat'],smooth=True)
        original=bpy.data.objects.new(f'Tree prototype {k}',tree_mesh)
        # An unlinked source object is referenced by Geometry Nodes as an instance.
        select=species==k
        if not select.any():continue
        m=bpy.data.meshes.new(f'Canopy sites · {k}')
        obj=add(m.name,m,trees)
        obj['count']=int(select.sum())
        m.vertices.add(int(select.sum()))
        m.vertices.foreach_set('co',np.ascontiguousarray(points[select],'f').ravel())
        m.update()
        scale=np.column_stack([r[select],r[select],h[select]])
        rotation=np.zeros_like(scale)
        rotation[:,2]=rng.uniform(0,math.tau,size=len(rotation))
        for name,values in [('size_m',scale),('rotation',rotation)]:
            attr=m.attributes.new(name,'FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',np.ascontiguousarray(values,'f').ravel())
        mod=obj.modifiers.new('LiDAR crowns','NODES')
        graph=mod.node_group=bpy.data.node_groups.new('Crown placement '+str(k),'GeometryNodeTree')
        graph.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
        graph.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
        src=graph.nodes.new('NodeGroupInput')
        src.location=(-480,320)
        inst=graph.nodes.new('GeometryNodeInstanceOnPoints')
        ref=graph.nodes.new('GeometryNodeObjectInfo')
        ref.location=(-480,70)
        ref.inputs['Object'].default_value=original
        ref.inputs['As Instance'].default_value=True
        out=graph.nodes.new('NodeGroupOutput')
        out.location=(330,0)
        graph.links.new(src.outputs[0],inst.inputs['Points'])
        graph.links.new(ref.outputs['Geometry'],inst.inputs['Instance'])
        for i,(name,dst) in enumerate([('size_m','Scale'),('rotation','Rotation')]):
            attr=graph.nodes.new('GeometryNodeInputNamedAttribute')
            attr.location=(-480,-200-i*180)
            attr.data_type='FLOAT_VECTOR'
            attr.inputs['Name'].default_value=name
            graph.links.new(attr.outputs['Attribute'],inst.inputs[dst])
        graph.links.new(inst.outputs[0],out.inputs[0])
        mod.show_viewport=False
        mod.show_render=True


def light():
    world=scene.world=bpy.data.worlds.new('Ozark late afternoon')
    world.use_nodes=True
    tree=world.node_tree
    env=tree.nodes.new('ShaderNodeTexEnvironment')
    env.image=bpy.data.images.load(str(FINISH/'ozark.exr'))
    env.location=(-660,290)
    tree.links.new(env.outputs['Color'],tree.nodes['Background'].inputs['Color'])
    cycle(tree.nodes['Background'].inputs['Strength'],.28,.024)
    sun=bpy.data.lights.new('42° elevation','SUN')
    cycle(sun,5.1,.34,'energy')
    sun.angle=math.radians(.54)
    cycle(sun,(1,.88,.72),(.41,.57,1.),'color')
    lights=group('09   Mapped streetlights')
    for i,center in enumerate(json.loads(Path('reports/streetscape.json').read_text())['lights8']):
        lamp=bpy.data.lights.new(f'Lamp {i+1}','POINT')
        lamp.color=(1,.63,.29)
        lamp.shadow_soft_size=.30
        cycle(lamp,0.,490.,'energy')
        add(lamp.name,lamp,lights).location=Vector(center)+Vector((.24,.19,-.25))
    scene.frame_end=2
    scene.timeline_markers.new('Afternoon',frame=1)
    scene.timeline_markers.new('Blue hour',frame=2)
    scene.frame_set(1)
    obj=add('Southwest daylight',sun,scene.collection)
    obj.rotation_euler=Vector((.65,.715,-.87)).to_track_quat('-Z','Y').to_euler()
    obj.location=(0,0,1000)


def cameras():
    coll=group('06   Camera atlas')
    for site in json.loads(Path('reports/cameras.json').read_text()):
        camera=bpy.data.cameras.new(site['name'])
        camera.lens=site['lens']
        camera.clip_start=.15
        camera.clip_end=25000
        camera.display_size=3
        obj=add(site['id'],camera,coll)
        obj.location=site['position']
        obj.rotation_euler=(Vector(site['target'])-obj.location).to_track_quat('-Z','Y').to_euler()
        obj['title']=site['name']
        obj['view']=site['view']
        if site['id']=='square': scene.camera=obj


def details(roads=False,extra=False):
    coll=group('06   Streets' if roads else '07   Paths, water and architectural relief')
    names=['streets8'] if roads else ['paths8']+[
        k for k in json.loads(Path('reports/depth.json').read_text()) if k.endswith('8') and k!='paving8']
    expansion=['corridors8','streetscape8','places8','west_ground8','west8','west_details8']
    if extra:
        coll.name='08   Districts & details'
        names=expansion
    else:
        names=[n for n in names if n not in expansion and n!='grove8']
    for key in names:
        with np.load('derived/'+key+'.npz') as src:
            mats=[]
            for label,rgb in zip(src['names'],src['colors']):
                code='#'+bytes(rgb.astype('uint8')).hex()
                glossy=str(label).startswith('Water tone') or 'glazing' in str(label).lower()
                if label in ('Canvas','Striped shade'):
                    mats.append(material(str(label),tex=FINISH/'canvas.png',repeat=False,bump=.003))
                elif label in ('Shade green','Leaf green','Tip green','Grass bed','Topiary'):
                    leaf=material(str(label),code,rough=.77,bump=.021)
                    tree=leaf.node_tree
                    noise=next(n for n in tree.nodes if n.type=='TEX_NOISE')
                    geometry=tree.nodes.new('ShaderNodeNewGeometry')
                    geometry.location=(-1070,-170)
                    tree.links.new(geometry.outputs['Position'],noise.inputs['Vector'])
                    noise.inputs['Scale'].default_value=14 if label=='Grass bed' else 6.
                    ramp=tree.nodes.new('ShaderNodeValToRGB')
                    ramp.location=(-420,260)
                    for e,bound,factor in zip(ramp.color_ramp.elements,(.28,.73),(.32,1.58)):
                        e.position=bound
                        e.color=tuple(c*factor for c in color(code)[:3])+(1.,)
                    tree.links.new(noise.outputs['Fac'],ramp.inputs[0])
                    tree.links.new(ramp.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
                    mats.append(leaf)
                elif label in ('West roof','West terrain'):
                    mats.append(material(str(label),tex=FINISH/'west.jpg',repeat=False,bump=.012))
                elif label=='West walls':
                    mats.append(material(str(label),code,tex=FINISH/'brick.jpg',mask=FINISH/'brick_r.png',tint=True,bump=.046))
                elif label=='Infill walls':
                    mats.append(material(str(label),code,tex=FINISH/'siding.jpg',mask=FINISH/'siding_r.png',tint=True,bump=.05))
                else:
                    mats.append(material(str(label),code,.19 if glossy else .84,.12 if glossy else 0.))
            coords=None
            if key=='facade_depth8':
                tex=facade_uv.canvas(src['v'],json.loads(Path('reports/facade_depth.json').read_text()))
                coords=tex[src['f']]
            if key in ('west8','west_ground8'):
                vertices,faces=src['v'],src['f']
                coords=((vertices[:,:2]+[7896.,-1144.])/960.)[faces]
                if key=='west8':
                    select=src['mat']==2
                    uv=facade_uv.chart(vertices,faces[select],63.799)
                    uv[:,1]=1.-uv[:,1]
                    coords[select]=uv[faces[select]]
            if key=='infill8':
                tex=facade_uv.chart(src['v'],src['f'])
                tex[:,1]=1.-tex[:,1]
                coords=tex[src['f']]
            m=make_mesh(key,src['v'],src['f'],mats,src['mat'],coords)
            add(key[:-1].replace('_',' ').title(),m,coll)


def pavement():
    details(roads=True)
    return 'Streets'


def main():
    details()
    for part in ['Relief','Architecture','Streets']:
        with bpy.data.libraries.load(str(ROOT/(part+'.blend')),link=True) as (src,dst):
            dst.collections=src.collections
        for coll in dst.collections: scene.collection.children.link(coll)
    guides()
    furniture()
    forest()
    import blend_grove
    blend_grove.build()
    light()
    cameras()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.clip_start=.1
                space.clip_end=30000
                space.region_3d.view_perspective='CAMERA'
                space.overlay.show_overlays=False
                space.shading.color_type='TEXTURE'
    scene.render.filepath='//../gallery/'
    return 'Bentonville'


if __name__=='__main__':
    job=sys.argv[-1]
    name={'relief':relief,'buildings':buildings,'pavement':pavement,'main':main}[job]()
    dest=ROOT/(name+'.blend')
    for lib in bpy.data.libraries:
        lib.filepath='//'+Path(lib.filepath).name
    for im in bpy.data.images:
        if im.filepath and not im.library:
            im.filepath='//'+str(Path(im.filepath).relative_to(ROOT))
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    print('WROTE',dest,dest.stat().st_size)
    assert dest.stat().st_size<100000000
