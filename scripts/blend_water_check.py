"""Validate the three self-contained water companions without Blender or raw GIS."""
from pathlib import Path
import hashlib
import io
import json
import struct

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import trimesh

ROOT=Path(__file__).resolve().parents[1]
PROJECTS={'basins':(27236,1),'lake':(347852,2),'pool':(101392,2)}


def storage(path):
    data=path.read_bytes()
    magic,version,size,n,part=struct.unpack_from('<4sIII4s',data)
    assert (magic,version,size,part)==(b'glTF',2,len(data),b'JSON')
    assert size<100_000_000
    gltf=json.loads(data[20:20+n])
    trimesh.exchange.gltf.validate(gltf)
    length,tag=struct.unpack_from('<I4s',data,20+n)
    assert tag==b'BIN\0' and len(data)==28+n+length
    buffer,=gltf['buffers']
    assert 'uri' not in buffer and 0<=length-buffer['byteLength']<4
    memory=memoryview(data)[28+n:]
    views=[]
    for part in gltf['bufferViews']:
        offset=part.get('byteOffset',0)
        end=offset+part['byteLength']
        assert part['buffer']==0 and offset%4==0 and 0<=offset<end<=length
        views.append(memory[offset:end])
    for image in gltf.get('images',[]):
        assert 'uri' not in image
        with Image.open(io.BytesIO(views[image['bufferView']])) as im:
            im.load()
            assert min(im.size)>0
    arrays=[]
    for a in gltf['accessors']:
        assert 'sparse' not in a
        dtype=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
        columns={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[a['type']]
        vi=a['bufferView']
        off=a.get('byteOffset',0)
        stride=gltf['bufferViews'][vi].get('byteStride',columns*dtype.itemsize)
        assert off%dtype.itemsize==0 and stride%dtype.itemsize==0
        arr=np.ndarray((a['count'],columns),dtype,views[vi],off,strides=(stride,dtype.itemsize))
        assert np.isfinite(arr).all()
        arrays.append(arr)
    return gltf,arrays


def topology(mesh,arrays):
    # Weld exact positions at glTF material boundaries. Coincident components
    # can touch at corners, so compare directed edge multisets with multiplicity.
    coords,triangles=[],[]
    base=0
    for prim in mesh['primitives']:
        assert prim.get('mode',4)==4
        p=arrays[prim['attributes']['POSITION']].astype(float)
        normals=arrays[prim['attributes']['NORMAL']].astype(float)
        assert np.allclose(np.linalg.norm(normals,axis=1),1.,atol=1e-5)
        f=arrays[prim['indices']].astype(np.int64).reshape(-1,3)
        assert 0<=f.min() and f.max()<len(p)
        a,b,c=p[f].transpose(1,0,2)
        cross=np.cross(b-a,c-a)
        assert np.linalg.norm(cross,axis=1).min()>0
        assert np.einsum('ij,ikj->ik',cross,normals[f]).min()>0,mesh['name']
        coords.append(p)
        triangles.append(f+base)
        base+=len(p)
    # The original lane cylinders evaluate sin(2*pi) at one seam.
    # Normalize its signed sub-femtometre values at coordinate zero.
    for positions in coords:
        positions[np.abs(positions)<1e-15]=0
    p,idx=np.unique(np.vstack(coords),return_inverse=True,axis=0)
    f=idx.reshape(-1)[np.vstack(triangles)]
    a,b=f.ravel(),np.roll(f,-1,axis=1).ravel()
    assert np.array_equal(np.sort(a*len(p)+b),np.sort(b*len(p)+a)),mesh['name']
    parts,labels=connected_components(coo_matrix((np.ones(len(a),'B'),(a,b)),shape=(len(p),)*2),directed=False)
    # Positive signed volume in local glTF coordinates. Float64 offsets keep
    # the 9 mm layer accurate kilometres from the UTM-relative origin.
    origins=np.zeros((parts,3))
    origins[labels]=p
    x,y,z=(p-origins[labels])[f].transpose(1,0,2)
    vols=np.bincount(labels[f[:,0]],np.einsum('ij,ij->i',x,np.cross(y,z))/6)
    assert len(vols)==parts and min(vols)>0,(mesh['name'],min(vols))
    return len(f),parts,sum(vols)


def audit(name):
    path=ROOT/'realtime/aquatic'/(name+'.glb')
    doc,arrays=storage(path)
    result=[topology(m,arrays) for m in doc['meshes']]
    n=sum(r[0] for r in result)
    components=sum(r[1] for r in result)
    assert (n,len(doc['cameras']))==PROJECTS[name]
    assert any(m.get('alphaMode')=='BLEND' for m in doc['materials'])
    nodes={o['name']:o for o in doc['nodes']}
    props=doc['scenes'][doc['scene']]['extras']
    if name=='basins':
        water=json.loads((ROOT/'reports/water.json').read_text())
        assert components==water['output_shells']==177
        assert np.isclose(result[0][2]/.009,water['clipped_plan_m2'],rtol=.0005)
        assert props['origin']==[391000,4025000,350]
    if name=='pool':
        assert hashlib.sha256((ROOT/'realtime/interiors/pool.glb').read_bytes()).hexdigest()==props['pool_hash']
        assert {'Brushed steel ladders','Nonslip rungs','Lap pool ripple'}<=nodes.keys()
        assert doc['images']
    if name=='lake':
        assert props['origin']==[390628.,4023684.,388.34501]
        assert {'Pond slider','Second slider','Riffle gravel','Ribbon leaves','Submerged timber'}<=nodes.keys()
        assert len([x for x in nodes if x.startswith('Sunfish')])==22
        clip,=doc['animations']
        channels=set()
        for track in clip['channels']:
            node=doc['nodes'][track['target']['node']]
            key=track['target']['path']
            sampler=clip['samplers'][track['sampler']]
            t=arrays[sampler['input']].ravel()
            x=arrays[sampler['output']].astype('d')
            assert len(t)==241 and np.allclose(t,np.arange(1,242)/24,atol=1e-6,rtol=0) and np.all(np.diff(t)>0)
            assert len(t)==len(x) and np.ptp(x,axis=0).max()>.01
            if key=='rotation':
                assert np.isclose(abs(x[0]@x[-1]),1.,atol=1e-5)
                assert np.allclose(np.linalg.norm(x,axis=1),1.,atol=1e-5)
            else:
                assert key=='translation' and np.allclose(x[0],x[-1],atol=2e-5)
            channels.add((node['name'],key))
        for node in doc['nodes']:
            if 'swim' in node.get('extras',{}):
                assert (node['name'],'rotation') in channels and (node['name'],'translation') in channels
        assert len(channels)==70
    print('Verified',path.name,n,'triangles,',components,'closed connected components,',len(doc['cameras']),'cameras')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    for name in PROJECTS:audit(name)
