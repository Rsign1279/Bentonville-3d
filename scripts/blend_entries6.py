"""Install the 8 m exterior supplement in the existing Blender master."""
from pathlib import Path
import bpy,sys,hashlib,json
ROOT=Path(__file__).resolve().parents[1]
LIB=ROOT/'master/Portals.blend'
MASTER=ROOT/'master/Bentonville.blend'
LAYER='08   Doorways and inferred buildings'

def save(path):
    bpy.context.preferences.filepaths.save_version=0
    assert bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)=={'FINISHED'}
    assert 0<path.stat().st_size<100000000
    print('Saved',path,path.stat().st_size)

def check(scene):
    c=scene.collection.children[LAYER]
    assert c['registry']==hashlib.sha256((ROOT/'reports/volume6.json').read_bytes()).hexdigest()
    assert c['count']==19367 and c['added']==1955
    if c.library: assert c.library.filepath=='//Portals.blend'
    meshes=[o.data for o in c.all_objects if o.type=='MESH']
    assert len(meshes)>=9
    assert all(len(m.polygons) and len(m.materials) and m.materials[0] for m in meshes)
    assert sum(len(m.color_attributes)>0 for m in meshes)>=9
    assert sum(len(m.polygons) for m in meshes)==c['faces']
    assert c['faces']>200000
    print('BLENDER ENTRIES PASS',len(meshes),'batches,',c['faces'],'faces,',c['count'],'doors')

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    c=bpy.data.collections.new(LAYER)
    scene.collection.children.link(c)
    assert bpy.ops.import_scene.gltf(filepath=str(ROOT/'derived/Portals8.glb'))=={'FINISHED'}
    for obj in list(scene.objects):
        for src in list(obj.users_collection):src.objects.unlink(obj)
        c.objects.link(obj)
    c['registry']=hashlib.sha256((ROOT/'reports/volume6.json').read_bytes()).hexdigest()
    c['count']=19367
    c['added']=1955
    c['faces']=sum(len(o.data.polygons) for o in c.all_objects if o.type=='MESH')
    c['basis']='Mapped exterior, estimated facade features and unmeasured heights'
    check(scene)
    save(LIB)

def attach():
    assert Path(bpy.data.filepath)==MASTER
    base=bpy.context.scene
    if LAYER not in base.collection.children:
        with bpy.data.libraries.load(str(LIB),link=True,relative=True) as (src,dst):
            assert LAYER in src.collections
            dst.collections=[LAYER]
        base.collection.children.link(dst.collections[0])
    for name in ['Street studies','Campus studies']:
        study=bpy.data.scenes[name]
        if LAYER not in study.collection.children:
            study.collection.children.link(base.collection.children[LAYER])
        check(study)
    check(base)
    save(MASTER)

if __name__=='__main__':
    {'build':build,'attach':attach}[sys.argv[-1]]()
