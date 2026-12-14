"""Check independent metric glTF rooms against their saved camera and shell data.

Each merged mesh retains per-solid triangle counts. Restrict welding to a
single solid so that contacting desks or wall edges cannot close a hole in a
neighboring part. Run with --report to refresh the tracked verification file.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
import trimesh
from jsonschema.exceptions import ValidationError

MODELS = Path('realtime/interiors')
META = Path('reports/interior_models.json')
REPORT = Path('reports/interior_audit.json')
EPS = .000002  # 2 micrometres within one nominal solid


def open_glb(raw):
    magic, version, size, n, part = struct.unpack_from('<4sIII4s', raw)
    assert (magic, version, size, part) == (b'glTF',2,len(raw),b'JSON'), 'Bad GLB header'
    assert 0 < n < size < 100_000_000 and n%4 == 0, 'Invalid GLB or JSON size'
    doc = json.loads(raw[20:20+n])
    trimesh.exchange.gltf.validate(doc)
    assert doc['asset']['version'] == '2.0'
    m, tag = struct.unpack_from('<I4s', raw, 20+n)
    assert tag == b'BIN\0' and 28+n+m == size and m%4 == 0, 'Invalid BIN chunk'
    blob = memoryview(raw)[28+n:]
    buffer, = doc['buffers']
    total = buffer['byteLength']
    assert 'uri' not in buffer and 0 <= m-total <= 3 and not any(blob[total:]), 'External or invalid buffer'
    views = []
    for v in doc['bufferViews']:
        a = v.get('byteOffset',0)
        b = a + v['byteLength']
        assert v['buffer'] == 0 and a%4 == 0 and 0 <= a < b <= total, ('Bad buffer view', v)
        views.append(blob[a:b])
    arrays = []
    for i, a in enumerate(doc['accessors']):
        assert 'sparse' not in a and 'bufferView' in a, ('Unsupported accessor', i)
        j = a['bufferView']
        dtype = np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
        cols = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        size = dtype.itemsize * cols
        stride = doc['bufferViews'][j].get('byteStride', size)
        off = a.get('byteOffset',0)
        assert off%dtype.itemsize == stride%dtype.itemsize == 0 and stride >= size
        assert off + (a['count']-1)*stride + size <= len(views[j]), ('Out-of-range accessor',i)
        arr = np.ndarray((a['count'],cols), dtype, views[j], off, strides=(stride,dtype.itemsize))
        assert np.isfinite(arr).all(), ('Non-finite accessor',i)
        for key, fn in [('min',np.min), ('max',np.max)]:
            if key in a:
                assert np.array_equal(fn(arr,axis=0),np.array(a[key],dtype=dtype)), ('Bad extrema', i,key)
        arrays.append(arr)
    for tex in doc['textures']:
        assert 0 <= tex['source'] < len(doc['images'])
        if 'sampler' in tex:
            assert 0 <= tex['sampler'] < len(doc['samplers'])
    for i, image in enumerate(doc['images']):
        assert 'uri' not in image, ('External texture',i)
        with Image.open(io.BytesIO(views[image['bufferView']])) as im:
            im.load()
            assert im.format in ('PNG','JPEG') and im.get_format_mimetype() == image['mimeType']
            assert min(im.size) > 0
    return doc, arrays


def connected(a,b,n):
    graph = coo_matrix((np.ones(len(a), dtype=np.uint8),(a,b)), shape=(n,n))
    return connected_components(graph,directed=False)


def solids(vertices, normals, faces, counts):
    assert counts and sum(counts) == len(faces) and min(counts) >= 4, 'Bad solid face ranges'
    assert all(type(n) is int and n%2 == 0 for n in counts), 'Invalid triangle count for closed solids'
    group = np.repeat(np.arange(len(counts)), counts)
    assert (faces >= 0).all() and faces.max() < len(vertices), 'Index out of range'
    tri = vertices[faces]
    cross = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    length = np.linalg.norm(cross,axis=1)
    assert length.min() > 0, ('Zero-area triangle in solid', int(group[length.argmin()]))
    if normals is not None:
        assert np.allclose(np.linalg.norm(normals,axis=1),1.,atol=1e-5,rtol=0), 'Non-unit normals'
        dots = np.einsum('ij,ikj->ik',cross/length[:,None],normals[faces])
        assert dots.min() > 0, ('Reversed normal in solid', int(group[dots.argmin()//3]), dots.min())

    # Keep part ID as a fourth coordinate. The tolerance cannot bridge
    # different parts, even if neighboring vertices are exactly coincident.
    ids,inv = np.unique(group[:,None]*len(vertices)+faces,return_inverse=True)
    labels, idx = divmod(ids,len(vertices))
    xyz = vertices[idx]
    pairs = cKDTree(np.column_stack([xyz,labels])).query_pairs(EPS,output_type='ndarray')
    n, remap = connected(*pairs.T, len(xyz))
    _, first = np.unique(remap,return_index=True)
    weld = xyz[first]
    assert np.linalg.norm(weld[remap]-xyz,axis=1).max() <= EPS, 'Transitive weld exceeds tolerance'
    f = remap[inv].reshape(-1,3)
    a, b = f.ravel(),np.roll(f,-1,axis=1).ravel()
    assert np.all(a!=b), 'An edge collapsed while rejoining the seams'
    keys = 2*(np.minimum(a,b)*n + np.maximum(a,b)) + (a>b)
    order = keys.argsort()
    left,right = keys[order[::2]],keys[order[1::2]]
    bad = (left%2 != 0) | (right != left+1)
    bad[1:] |= (left[1:] == left[:-1])
    if bad.any():
        k = order[2*bad.argmax()]//3
        raise AssertionError(('Non-manifold edge or bad winding in solid',int(group[k]), 'face',int(k)))
    assert connected(a,b,n)[0] == len(counts), 'Disconnected mesh in a single solid range'

    # Translate before integrating so centimetre-thick parts in a large hall
    # retain precision. Every connected part must have positive signed volume.
    mins = np.minimum.reduceat(xyz,np.r_[0,np.flatnonzero(np.diff(labels))+1],axis=0)
    maxs = np.maximum.reduceat(xyz,np.r_[0,np.flatnonzero(np.diff(labels))+1],axis=0)
    spans = maxs - mins
    assert spans.min() > 0, 'Flat solid'
    def volumes(t):
        p = t - mins[group,None,:]
        c = np.cross(p[:,1]-p[:,0], p[:,2]-p[:,0])
        assert np.linalg.norm(c,axis=1).min() > 0, 'Degenerate triangle after seam weld'
        vol = np.bincount(group, weights=np.einsum('ij,ij->i',p[:,0],c)/6,minlength=len(counts))
        assert vol.min() > 0, ('Inverted solid', int(vol.argmin()),vol.min())
        return vol
    raw_min, welded_min = volumes(tri).min(), volumes(weld[f]).min()
    return mins, maxs, length.min()/2, min(raw_min,welded_min)


def nodes(doc):
    seen = set()
    def visit(i, parent):
        assert i not in seen, ('Repeated node or cycle',i)
        seen.add(i)
        obj = doc['nodes'][i]
        if 'matrix' in obj:
            local = np.asarray(obj['matrix']).reshape(4,4).T
        else:
            local = np.eye(4)
            if 'rotation' in obj:
                assert abs(np.linalg.norm(obj['rotation'])-1) < 1e-5
                local[:3,:3] = Rotation.from_quat(obj['rotation']).as_matrix()
            local[:3,:3] *= obj.get('scale',[1,1,1])
            local[:3,3] = obj.get('translation',[0,0,0])
        matrix = parent @ local
        assert np.isfinite(matrix).all() and np.linalg.det(matrix[:3,:3])>0, 'Mirrored or collapsed transform'
        if 'mesh' in obj:
            yield obj, matrix
        for child in obj.get('children',[]):
            yield from visit(child, matrix)
    for i in doc['scenes'][doc['scene']]['nodes']:
        yield from visit(i,np.eye(4))
    assert len(seen) == len(doc['nodes']), 'Unreachable nodes'


def calibration(doc, meta, slug):
    scene = doc['scenes'][doc['scene']]
    assert scene['name'] == slug
    top = [doc['nodes'][i] for i in scene['nodes']]
    root, = [n for n in top if n.get('name')==slug]
    extras = root['extras']
    assert extras['layout'] == 'Illustrative' and extras['units'] == 'metres'
    assert meta['kind'] == slug.removeprefix('west-')
    for k in ('w','h','d','camera','title','kind','solids','actors','signs','id','collision','draws','triangles'):
        assert extras[k] == meta[k], ('Mismatched file metadata',k)
    w,h,d = (meta[k] for k in ('w','h','d'))
    x,z,yaw,pitch,eye = meta['camera']
    assert np.isfinite([w,h,d,x,z,yaw,pitch,eye]).all() and abs(x)<w/2 and abs(z)<d/2 and 0<eye<h
    entry, = [n for n in top if 'camera' in n]
    camera, = doc['cameras']
    assert entry['camera'] == 0 and camera['type'] == 'perspective'
    assert 0 < camera['perspective']['yfov'] < np.pi
    pose = np.array(entry['matrix']).reshape(4,4).T
    assert np.allclose(pose[:3,3], [x,eye,z], atol=1e-6, rtol=0), 'Incorrect entry point'
    expected = Rotation.from_euler('YXZ', [yaw,pitch,0]).as_matrix()
    assert np.allclose(pose[:3,:3], expected, atol=1e-6, rtol=0), 'Incorrect entry view'
    for a,b,width,depth,angle in extras['collision']:
        assert width > 0 and depth > 0 and np.isfinite([a,b,width,depth,angle]).all()
        u,v = x-a,z-b
        c,s = np.cos(angle),np.sin(angle)
        assert abs(u*c-v*s)>=width/2+.16 or abs(v*c+u*s)>=depth/2+.16, 'Obstructed camera'
    actors = [n['extras']['activity'] for n in doc['nodes'] if 'activity' in n.get('extras',{})]
    assert len(actors)==meta['actors']>0, 'Missing ambient people'
    labels, = [n for n in doc['nodes'] if n.get('name')=='Lettering']
    assert len(labels['extras']['solidFaces']) == meta['signs'] > 0
    assert any(max(m.get('emissiveFactor',[0]))>0 for m in doc['materials']), 'No luminous finish'


def audit(path, meta):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert meta.get('sha256', digest) == digest and meta.get('bytes',len(raw)) == len(raw)
    doc, arr = open_glb(raw)
    calibration(doc, meta, path.stem)
    used_images, used_materials, used_meshes = set(), set(), set()
    lows, highs, areas, vols = [],[],[],[]
    count = 0
    for obj, mat in nodes(doc):
        mid = obj['mesh']
        mesh = doc['meshes'][mid]
        assert mid not in used_meshes, 'Expected baked mesh instances'
        used_meshes.add(mid)
        for prim in mesh['primitives']:
            attr = prim['attributes']
            assert prim.get('mode',4) == 4 and 'indices' in prim, 'Expected indexed triangles'
            idx = arr[prim['indices']]
            assert idx.shape[1] == 1 and idx.dtype.kind == 'u' and len(idx)%3 == 0
            f = idx.reshape(-1,3).astype(np.int64)
            count += len(f)
            pos = doc['accessors'][attr['POSITION']]
            assert 'min' in pos and 'max' in pos and pos['type'] == 'VEC3' and pos['componentType']==5126
            v = arr[attr['POSITION']].astype(float) @ mat[:3,:3].T + mat[:3,3]
            assert all(len(arr[i])==len(v) for i in attr.values()), 'Inconsistent vertex attribute counts'
            assert 'COLOR_0' in attr and 'NORMAL' in attr, 'Missing baked colors or normals'
            if 'NORMAL' in attr:
                n = arr[attr['NORMAL']].astype(float)
                assert np.allclose(np.linalg.norm(n,axis=1),1.,atol=1e-5,rtol=0), 'Invalid source normals'
                normals = n @ np.linalg.inv(mat[:3,:3])
                normals /= np.linalg.norm(normals,axis=1)[:,None]
            material = doc['materials'][prim['material']]
            used_materials.add(prim['material'])
            for props in [material,material.get('pbrMetallicRoughness',{})]:
                for key, val in props.items():
                    if key.endswith('Texture'):
                        texture = doc['textures'][val['index']]
                        image = texture['source']
                        assert 0 <= image < len(doc['images'])
                        used_images.add(image)
                        texcoord = 'TEXCOORD_'+str(val.get('texCoord',0))
                        assert arr[attr[texcoord]].shape == (len(v),2), 'Missing UV coordinates'
            ranges = next((q['extras']['solidFaces'] for q in (prim,mesh,obj)
                           if 'solidFaces' in q.get('extras',{})),None)
            try:
                lo,hi,area,volume = solids(v,normals,f,ranges)
            except AssertionError as e:
                raise AssertionError((mid,material.get('name'),str(e))) from e
            lows.append(lo)
            highs.append(hi)
            areas.append(area)
            vols.append(volume)
    assert len(used_images) == len(doc['images']) == 2
    assert len(used_meshes) == len(doc['meshes']) >= meta['draws'] > 0
    assert count >= meta['triangles'] > 0, 'Preview contains more triangles than the complete GLB'
    assert len(used_materials) == len(doc['materials']) > 0
    lows, highs = np.vstack(lows),np.vstack(highs)
    w,h,d = (meta[k] for k in ('w','h','d'))
    assert len(lows) == meta['solids']
    assert (lows.min(axis=0) >= np.array([-w/2-.03,-.15,-d/2-.03])-1e-5).all(), ('Low bound exceeded',lows.min(axis=0))
    assert (highs.max(axis=0) <= np.array([w/2+.03,h+.14,d/2+.03])+1e-5).all(), ('High bound exceeded',highs.max(axis=0))
    # Match the four wall boxes, ceiling and floor to the calibrated inner
    # dimensions. Decorative trim and foreground props may not set this scale.
    def box(lo,hi):
        err = np.max(np.abs(np.c_[lows,highs] - [*lo,*hi]),axis=1)
        assert err.min() < 1e-5, ('Missing calibrated surface',lo,hi,err.min())
    box([-w/2,-.15,-d/2],[w/2,0,d/2])
    box([-w/2,h,-d/2],[w/2,h+.14,d/2])
    for side in [-1,1]:
        u,v = sorted((side*w/2,side*(w/2+.03)))
        box([u,0,-d/2],[v,h,d/2])
        u,v = sorted((side*d/2,side*(d/2+.03)))
        box([-w/2-.03,0,u],[w/2+.03,h,v])
    # A second loader independently decodes the serialized geometry.
    scene = trimesh.load_scene(path,process=False)
    assert sum(len(g.faces) for g in scene.geometry.values()) == count
    lengths = highs-lows
    return dict(sha256=digest,bytes=len(raw),meshes=len(used_meshes),images=len(used_images),
                triangles=count,solids=len(lows),min_span_m=float(lengths.min()),
                min_area_m2=float(min(areas)),min_volume_m3=float(min(vols)))


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions to run the interior audit')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',action='store_true',help='Write the measured GLB audit after all rooms pass')
    args = parser.parse_args()
    meta = json.loads(META.read_text())
    layouts = json.loads(Path('reports/interior_layouts.json').read_text())
    assert set(meta)==set(layouts['types'])|{'west-'+k for k in ('classroom','hall','gym','cafeteria','stacks','office','lab')}
    for key,room in meta.items():
        index = layouts['types'].index(room['kind'])
        assert layouts['sizes'][room['kind']] == [room['w'],room['d'],room['h'],room['title']]
        assert any(row[0]==index and row[4]==1 for row in layouts['layout'][room['id']-1]), ('Missing full-size placement',key)
        assert key.startswith('west-') == (room['id']==17412)
    files = sorted(MODELS.glob('*.glb'))
    assert len(files)==37 and set(meta)=={f.stem for f in files}
    rows = {}
    errors = []
    for f in files:
        try:
            rows[f.stem] = audit(f,meta[f.stem])
        except (AssertionError, ValueError, KeyError, IndexError, ValidationError) as error:
            print(f.name,repr(error),flush=True)
            errors.append(f.name)
    assert not errors, ('Invalid room exports', errors)
    assert len({v['sha256'] for v in rows.values()}) == len(rows)
    totals = {k:sum(v[k] for v in rows.values()) for k in ('bytes','meshes','images','triangles','solids')}
    result = dict(count=len(files), totals=totals, weld_m=EPS, rooms=rows)
    if args.report:
        REPORT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    elif REPORT.exists():
        saved = json.loads(REPORT.read_text())
        assert saved['totals'] == totals and set(saved['rooms']) == set(rows)
        assert all(saved['rooms'][k]['sha256']==v['sha256'] for k,v in rows.items())
    print('Verified',len(files),'room files',totals)


if __name__ == '__main__':
    main()
