"""Open the saved Blender master with factory settings and verify linked data."""
import bpy
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

scene=bpy.context.scene
folder=Path(bpy.data.filepath).resolve().parent
report=folder.parent/'reports/master.json'
assert folder.name=='master' and bpy.data.filepath.endswith('Bentonville.blend')
assert tuple(scene['origin'])==(391000.,4025000.,350.)
assert scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1
assert scene.render.engine=='CYCLES'
assert sorted(x.name for x in bpy.data.libraries)==['Aquatics.blend','Architecture.blend','Campuses.blend','Interiors.blend','Ozarks.blend','Portals.blend','Relief.blend','Streets.blend']
for lib in bpy.data.libraries:
    assert lib.filepath.startswith('//') and (folder/lib.filepath[2:]).is_file()
images=set()
for im in bpy.data.images:
    if im.source!='FILE' or not im.filepath:continue
    assert im.filepath.startswith('//'), im.filepath
    p=Path(bpy.path.abspath(im.filepath,library=im.library)).resolve()
    assert folder in p.parents and p.is_file(), p
    if p not in images:
        assert min(im.size)>0, p
        im.buffers_free()
    images.add(p)
assert len(images)>=305 and len([p for p in images if p.suffix=='.exr'])==1
assert not any(x.is_missing for x in bpy.data.objects)
assert scene.camera is not None
cam=sorted(o.name for o in scene.objects if o.type=='CAMERA')
assert cam==sorted(i['id'] for i in json.loads((report.parent/'cameras.json').read_text()))
assert sum(o.type=='LIGHT' for o in scene.objects)>=1
stats=dict(cameras=len(cam),images=len(images),geometry={},trees=0)
names={'Ground':'ground8','Buildings':'standing','Furniture':'furniture',**{f'Crown {i}':f'tree{i}' for i in range(5)}}
for key in json.loads((report.parent/'depth.json').read_text()):
    if key.endswith('8') and key not in ('paving8','grove8'): names[key]=key
names.update(streets8='streets8',paths8='paths8')
for mesh in bpy.data.meshes:
    if mesh.name.startswith('Canopy sites'):
        stats['trees']+=len(mesh.vertices)
    if mesh.name not in names: continue
    model=names[mesh.name]
    expected=json.loads((report.parent/f'mesh_{model}.json').read_text())
    count=len(mesh.vertices)
    nf=len(mesh.polygons)
    assert count==expected['vertices'] and nf==expected['faces']
    assert all(m is not None for m in mesh.materials)
    v=np.empty((count,3),'f')
    f=np.empty((nf,3),'i')
    ids=np.empty(nf,'i')
    mesh.vertices.foreach_get('co',v.ravel())
    mesh.loops.foreach_get('vertex_index',f.ravel())
    mesh.polygons.foreach_get('material_index',ids)
    assert np.isfinite(v).all() and f.min()>=0 and f.max()<count
    assert ids.min()>=0 and ids.max()<len(mesh.materials)
    if '--reference' in sys.argv:
        src=np.load('derived/'+model+'.npz')
        assert np.array_equal(src['v'],v) and np.array_equal(src['f'],f),model
        assert np.array_equal(src['mat'],ids),model
    dig=hashlib.sha256(v.tobytes())
    dig.update(f.tobytes())
    dig.update(ids.tobytes())
    stats['geometry'][model]=dict(vertices=count,faces=nf,sha256=dig.hexdigest())
assert len(stats['geometry'])==len(names)
plants=json.loads((report.parent/'plantings.json').read_text())
assert plants['base_stems']==json.loads((report.parent/'refresh.json').read_text())['forest']['stems']
assert stats['trees']==plants['stems']==plants['base_stems']+plants['added']
assert plants['added']>0
for o in scene.objects:
    if o.name.startswith('Canopy sites'):
        assert o.modifiers[0].show_render
        graph=o.modifiers[0].node_group
        proto=next(n for n in graph.nodes if n.type=='OBJECT_INFO').inputs['Object'].default_value
        assert proto and proto.data.name.startswith('Crown')
sys.path.insert(0,str((folder.parent/'scripts').resolve()))
import blend_grove
import blend_interiors
import blend_water
import blend_landmark4
import blend_world5
import blend_entries6
blend_entries6.check(scene)
blend_world5.check(scene)
blend_landmark4.check(scene)
blend_water.check(scene)
blend_interiors.check(folder.parent,scene)
stats['understory']=blend_grove.verify(folder.parent, reference='--reference' in sys.argv)
lamps=[o.data for o in scene.objects if o.type=='LIGHT' and o.data.type=='POINT']
assert len(lamps)==len(json.loads((report.parent/'streetscape.json').read_text())['lights8'])==8
sun=next(o.data for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN')
scene.frame_set(2)
assert sun.energy<.4 and min(l.energy for l in lamps)>450
scene.frame_set(1)
assert sun.energy>5. and max(l.energy for l in lamps)==0.
stats['night_lamps']=len(lamps)
print('Verified',len(images),'images',stats['trees'],'tree sites',len(cam),'cameras',flush=True)
if '--reference' in sys.argv:
    report.write_text(json.dumps(stats,indent=2,sort_keys=True)+'\n')
else:
    assert stats==json.loads(report.read_text())
print('MASTER PASS')
