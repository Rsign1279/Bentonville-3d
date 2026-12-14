"""Build 37 metric room studies, link them to the city, or render their cameras.

Run Blender from the repository root with --factory-startup --offline-mode
and --python-exit-code 1 -P scripts/blend_interiors.py -- build. The attach
command expects master/Bentonville.blend to be open. Render with the render
command from master/Interiors.blend. All source textures are embedded in GLB.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

HEROES=('classroom','west-gym','pool','living','gallery','cafe')
SCHOOL=('classroom','hall','gym','cafeteria','stacks','office','lab')
ROOMS=(*SCHOOL,*('west-'+k for k in SCHOOL),'welcome','pool','court',
       'fitness','studio','reading','cafe','shop','gallery','exhibit','garage',
       'hangar','market','work','workshop','discovery','living','kitchen',
       'bedroom','loft','nook','shed','micro')
PREFIX='Interior study · '
LIB='Interiors.blend'


def source(root):
    records=json.loads((root/'reports/interior_models.json').read_bytes())
    assert len(records)==37 and set(records)==set(ROOMS)
    return records


def glb_faces(path):
    # The frame report records visible triangles. Actors outside the entry
    # frustum remain in the GLB, so compare Blender to all index buffers.
    with path.open('rb') as f:
        magic,version,size,n,tag=struct.unpack('<4sIII4s',f.read(20))
        assert magic==b'glTF' and version==2 and size==path.stat().st_size and tag==b'JSON'
        doc=json.loads(f.read(n))
    faces=0
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4
            count=doc['accessors'][prim['indices']]['count']
            assert count>0 and count%3==0
            faces+=count//3
    return faces


def render_settings(s):
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    s.render.engine='CYCLES'
    s.cycles.samples=10
    s.cycles.max_bounces=4
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=2
    s.cycles.sample_clamp_indirect=3.5
    s.cycles.use_denoising=False
    s.render.resolution_x=960
    s.render.resolution_y=600
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='JPEG'
    s.render.image_settings.quality=95
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=-.68
    # Diffuse-guided smoothing is also used by the outdoor project. Blender's
    # Debian package omits OpenImageDenoise. Albedo edges protect labels.
    s.use_nodes=True
    s.view_layers[0].use_pass_diffuse_color=True
    graph=s.node_tree
    layer=graph.nodes['Render Layers']
    output=graph.nodes['Composite']
    output.location=(620,240)
    denoise=graph.nodes.new('CompositorNodeBilateralblur')
    denoise.location=(220,170)
    denoise.sigma_space=1.6
    denoise.sigma_color=.078
    denoise.iterations=1
    graph.links.new(layer.outputs['Image'],denoise.inputs['Image'])
    graph.links.new(layer.outputs['DiffCol'],denoise.inputs['Determinator'])
    graph.links.new(denoise.outputs[0],output.inputs[0])


def lighting(s,rec):
    w,h,d=(rec[k] for k in ('w','h','d'))
    # Coordinates in the game are east, up and south. In Blender the +Y
    # axis points toward the display wall. Camera angles are in radians.
    x,z,yaw,pitch,eye=rec['camera']
    camera=bpy.data.cameras.new(s.name)
    camera.lens=18/(1.6*math.tan(math.radians(29)))
    camera.sensor_fit='HORIZONTAL'
    camera.clip_start=.035
    camera.clip_end=150
    camera.display_size=.18
    o=bpy.data.objects.new('Eye · '+s['slug'],camera)
    s.collection.objects.link(o)
    o.location=(x,-z,eye)
    o.rotation_euler=(math.pi*.5+pitch,0,yaw)
    s.camera=o

    def area(name,location,target,sx,sy,power,rgb):
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='RECTANGLE'
        lamp.size=sx
        lamp.size_y=sy
        lamp.energy=power
        lamp.color=rgb
        obj=bpy.data.objects.new(name,lamp)
        s.collection.objects.link(obj)
        obj.location=location
        obj.rotation_euler=(Vector(target)-Vector(location)).to_track_quat('-Z','Y').to_euler()

    # Multiple rectangular emitters cover the wide rooms. The daylight source
    # sits just inside the transoms to avoid the closed outer wall.
    nx=max(1,round(w/(1.36*h)))
    ny=max(1,round(d/(1.36*h)))
    sx=w/nx
    sy=d/ny
    for ix in range(nx):
        for iy in range(ny):
            x=sx*(ix+.5)-w*.5
            y=sy*(iy+.5)-d*.5
            area('Warm diffuser',(x,y,h-.143),(x,y,0),
                 sx*.60,sy*.53,8*sx*sy,(1.,.872,.757))
    area('Daylight',(w*.08,-d*.5+.155,h*.64),(0,0,h*.27),
         w*.67,h*.49,6*w*h,(.708,.858,1.))


def embedded(sc,cache):
    # glTF files carry their own imagery. Preserve the exact byte streams and
    # share a single image for identical atlas content across imported rooms.
    for obj in sc.objects:
        if obj.type!='MESH':
            continue
        for mat in obj.data.materials:
            assert mat and mat.use_nodes
            for node in mat.node_tree.nodes:
                if node.type!='TEX_IMAGE':
                    continue
                im=node.image
                assert im and im.packed_file and min(im.size)>0
                digest=hashlib.sha256(im.packed_file.data).hexdigest()
                key=(digest,im.colorspace_settings.name)
                if key in cache and cache[key]!=im:
                    node.image=cache[key]
                else:
                    im['source_sha256']=digest
                    cache[key]=im
    for im in list(bpy.data.images):
        if im.users==0 and im.packed_file and im not in cache.values():
            bpy.data.images.remove(im)


def load_room(s,root,slug,rec,cache):
    path=root/'realtime/interiors'/(slug+'.glb')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest==rec['sha256'] and path.stat().st_size==rec['bytes']
    s.name=PREFIX+slug
    s['slug']=slug
    s['source_sha256']=digest
    s['dimensions_m']=[float(rec[k]) for k in ('w','d','h')]
    s['basis']='Metric study in local coordinates. Illustrative finishes and furnishings. No surveyed interior layout.'
    s.render.filepath='//../docs/inside/cycles/'+slug+'.jpg'
    assert bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True,
                                     merge_vertices=False)=={'FINISHED'}
    assert bpy.context.scene==s
    # Keep just the matched Blender-native camera below. The GLB camera is
    # useful in a standalone real-time viewer but duplicates this viewpoint.
    for obj in list(s.objects):
        if obj.type=='CAMERA':
            bpy.data.objects.remove(obj,do_unlink=True)
    for obj in s.objects:
        if obj.type=='MESH':
            obj.data.name='Room · '+slug+' · '+obj.data.name
            # The combination of vertex colors and base color maps from GLB
            # is preserved by Blender's importer. Restrict emission to lamps.
            for mat in obj.data.materials:
                if mat is None or not mat.use_nodes:
                    continue
                surface=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                if surface and mat.name.startswith('Luminous'):
                    links=surface.inputs['Base Color'].links
                    if links:
                        mat.node_tree.links.new(links[0].from_socket,surface.inputs['Emission Color'])
                    else:
                        surface.inputs['Emission Color'].default_value=surface.inputs['Base Color'].default_value
                    surface.inputs['Emission Strength'].default_value=3.
    embedded(s,cache)
    render_settings(s)
    lighting(s,rec)
    s['triangles']=sum(len(o.data.polygons) for o in s.objects if o.type=='MESH')
    assert s['triangles']==glb_faces(path)>=rec['triangles']>0
    print('Room',slug,s['triangles'],'triangles',flush=True)


def build(root):
    sources=source(root)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    start=bpy.context.scene
    cache={}
    for i,slug in enumerate(ROOMS):
        sc=bpy.data.scenes.new(PREFIX+slug) if i else start
        bpy.context.window.scene=sc
        load_room(sc,root,slug,sources[slug],cache)
    bpy.context.window.scene=start
    assert set(bpy.data.scenes.keys())=={PREFIX+k for k in ROOMS}
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.clip_start=.035
            space.clip_end=160
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False
            space.shading.color_type='TEXTURE'
    path=root/'master'/LIB
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
    print('Built',path,path.stat().st_size,'bytes,',len(cache),'packed texture variants')
    assert path.stat().st_size<90_000_000


def check(root,city=None):
    records=source(root)
    scenes={s['slug']:s for s in bpy.data.scenes if s.get('slug') in ROOMS}
    assert set(scenes)==set(ROOMS)
    seen=set()
    for slug,s in scenes.items():
        rec=records[slug]
        assert s.name==PREFIX+slug
        if city:
            assert s.library and s.library.filepath=='//'+LIB
            assert city[PREFIX+slug]==s
        assert s.unit_settings.system=='METRIC' and s.unit_settings.scale_length==1
        assert s.render.engine=='CYCLES' and s.use_nodes
        assert [o for o in s.objects if o.type=='CAMERA']==[s.camera]
        assert any(n.type=='BILATERALBLUR' for n in s.node_tree.nodes)
        x,z,yaw,pitch,eye=rec['camera']
        assert (s.camera.location-Vector((x,-z,eye))).length<1e-4
        assert s.render.resolution_x==960 and s.render.resolution_y==600
        assert sum(o.type=='LIGHT' and o.data.type=='AREA' and o.data.energy>0 for o in s.objects)>=2
        src=root/'realtime/interiors'/(slug+'.glb')
        assert hashlib.sha256(src.read_bytes()).hexdigest()==s['source_sha256']==rec['sha256']
        assert tuple(s['dimensions_m'])==tuple(float(rec[k]) for k in ('w','d','h'))
        assert sum('activity' in o for o in s.objects)==rec['actors']>0
        signs=False
        floor=False
        meshes=[o.data for o in s.objects if o.type=='MESH']
        assert meshes and sum(len(m.polygons) for m in meshes)==s['triangles']==glb_faces(src)>=rec['triangles']>0
        for mesh in meshes:
            assert len(mesh.vertices)>0 and len(mesh.materials)>0
            for mat in mesh.materials:
                assert mat and not mat.is_missing and mat.use_nodes
                for node in mat.node_tree.nodes:
                    if node.type!='TEX_IMAGE':
                        continue
                    im=node.image
                    assert im and im.packed_file and not im.is_missing
                    signs |= mat.name.startswith('Lettering')
                    floor |= mat.name.startswith('floor')
                    if im not in seen:
                        assert min(im.size)>0
                        assert hashlib.sha256(im.packed_file.data).hexdigest()==im['source_sha256']
                        im.buffers_free()
                        seen.add(im)
        assert signs and floor,slug
    assert seen
    print('Verified',len(scenes),'room studies and',len(seen),'packed textures',flush=True)


def attach(root):
    master=root/'master'/'Bentonville.blend'
    assert Path(bpy.data.filepath).resolve()==master
    city=bpy.context.scene
    assert not city.library and tuple(city['origin'])==(391000.,4025000.,350.)
    path=master.parent/LIB
    if not any(lib.filepath=='//'+LIB for lib in bpy.data.libraries):
        with bpy.data.libraries.load(str(path),link=True,relative=True) as (src,dst):
            dst.scenes=src.scenes
        # Retain all scene IDs across reopen. No interior mesh is placed at
        # the outdoor origin or added to the outdoor scene's view layers.
        for sc in dst.scenes:
            assert sc.library and sc.name==PREFIX+sc['slug']
            city[sc.name]=sc
    assert bpy.context.scene==city
    check(root,city)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(master),compress=True,relative_remap=False)
    print('Attached scenes to',master,master.stat().st_size,'bytes')
    assert master.stat().st_size<100_000_000


def render(root,args):
    assert Path(bpy.data.filepath).resolve()==root/'master'/LIB
    check(root)
    outdir=args.out or root/'docs/inside/cycles'
    outdir.mkdir(parents=True,exist_ok=True)
    for slug in args.rooms or HEROES:
        sc=bpy.data.scenes[PREFIX+slug]
        bpy.context.window.scene=sc
        sc.cycles.samples=args.samples
        sc.render.resolution_x=args.width
        sc.render.resolution_y=round(args.width*.625)
        out=outdir.resolve()/(slug+'.jpg')
        sc.render.filepath=str(out)
        bpy.ops.render.render(scene=sc.name,write_still=True)
        assert out.stat().st_size>1500
        print('Rendered',out,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['build','attach','render','check'])
    parser.add_argument('--root',default=Path('.'),type=Path)
    parser.add_argument('--width',default=960,type=int)
    parser.add_argument('--samples',default=10,type=int)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--rooms',nargs='+',choices=ROOMS)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    root=args.root.resolve()
    if args.action=='render':
        render(root,args)
    else:
        {'build':build,'attach':attach,'check':check}[args.action](root)
