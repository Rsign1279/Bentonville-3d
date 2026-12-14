"""Check the four delivered campus models and their complete glTF bindings.

Run from any directory after Git LFS pull. Requires no Blender, browser or GIS
cache. Each closed form is recovered from the exported draw order, even
where its vertices were split by texture charts or shared by adjacent forms.
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from trimesh.exchange.gltf import validate

from landmark4.finish import maps, PITCH
from realtime_check import topology

ROOT = Path(__file__).resolve().parents[1]
RT = ROOT / 'realtime'
# East, up, south limits in the glTF metre frame. Independent of the report.
SITES = {
    'crystal': (16, 'Crystal Bridges', (775,-30,-2400), (1350,140,-1660)),
    'bcc': (17339, 'Bentonville Community Center', (-1200,20,3400), (-780,110,3890)),
    'bhs': (10, 'Bentonville High School', (1220,15,930), (2250,120,1700)),
    'west': (17412, 'Bentonville West High School', (-7896,20,-2104), (-6936,116,-1144)),
}
VIEWS = [
    ('crystal_dusk','crystal',1.5), ('crystal_day','crystal',1.5),
    ('bcc_entry','bcc',1366/768), ('bcc_pool','bcc',1366/768),
    ('bhs_aerial','bhs',1823/1367), ('bhs_entry','bhs',864/648),
    ('west_court','west',2048/926)
]
GROUPS = ('nodes', 'meshes', 'materials', 'textures', 'images', 'accessors', 'bufferViews')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def model(blob):
    header, version, length, n, kind = struct.unpack_from('<4sIII4s',blob)
    assert (header,version,length,kind) == (b'glTF',2,len(blob),b'JSON')
    assert length < 100_000_000 and n % 4 == 0
    doc = json.loads(blob[20:20+n])
    validate(doc)
    size, tag = struct.unpack_from('<I4s',blob,20+n)
    start = 28+n
    assert tag == b'BIN\0' and size+start == length and size % 4 == 0
    assert doc['buffers'] == [dict(byteLength=size)]
    views = []
    for item in doc['bufferViews']:
        offset = item.get('byteOffset',0)
        end = offset+item['byteLength']
        assert item['buffer'] == 0 and offset % 4 == 0 and 0 <= offset < end <= size
        views.append(memoryview(blob)[start+offset:start+end])
    return doc, views, start


def arrays(doc, views):
    result = []
    for a in doc['accessors']:
        assert 'sparse' not in a and not a.get('normalized',False)
        size = {'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        dtype = np.dtype({5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']])
        assert (dtype.kind == 'u') == (size == 1)
        view = views[a['bufferView']]
        assert len(view) == a['count']*size*dtype.itemsize and not a.get('byteOffset',0)
        assert 'byteStride' not in doc['bufferViews'][a['bufferView']]
        v = np.frombuffer(view,dtype).reshape(-1,size)
        assert np.isfinite(v).all()
        if size > 1:
            assert np.array_equal(a['min'],v.min(0)) and np.array_equal(a['max'],v.max(0))
        result.append(v)
    return result


def forms(p, f):
    # Every form is contiguous. Use its balanced oriented edge set to find
    # its last triangle. Reset the weld map there, so touching boxes never
    # collapse into a falsely non-manifold component. The project topology
    # check independently checks connectivity, spans, area and signed volume.
    coords, back = np.unique(p,axis=0,return_inverse=True)
    faces = back.reshape(-1)[f].tolist()
    ids, edges, indices = {}, set(), []
    count = 0
    for face in faces:
        for v in face:
            if v not in ids:
                ids[v] = len(indices)
                indices.append(v)
        for x,y in zip(face,face[1:]+face[:1]):
            if (y,x) in edges:
                edges.remove((y,x))
            else:
                assert x != y and (x,y) not in edges
                edges.add((x,y))
        face[:] = [ids[v] for v in face]
        if not edges:
            count += 1
            ids.clear()
    assert not edges and count > 0
    assert topology(coords[indices],np.array(faces)) == count
    return count


def check_maps(doc, views):
    images = doc['images']
    assert doc['textures'] == [dict(source=i) for i in range(len(images))]
    names = []
    for img in images:
        assert 'uri' not in img and img['mimeType'] == 'image/jpeg'
        label, channel = img['name'].split()
        assert label in PITCH and channel in ('0','1')
        names.append(img['name'])
        actual = views[img['bufferView']]
        # Decode each embedded JPEG and compare with its procedural source.
        # RGB comparison accommodates tiny differences between JPEG encoders.
        with Image.open(BytesIO(actual)) as im, Image.open(BytesIO(maps(label)[int(channel)])) as ref:
            assert im.format == 'JPEG' and im.mode == 'RGB' and im.size == ref.size
            px = np.asarray(im,dtype=np.float32)
            assert px.std() > 1 and np.mean((px - np.asarray(ref))**2) < 1.
    assert len(names) == len(set(names)) >= 8
    return names


def verify_site(site, rec, doc, views):
    number, title, low, high = SITES[site]
    assert rec['building'] == number and rec['title'] == title
    assert doc['scene'] == 0 and doc['scenes'] == [dict(nodes=[0])]
    assert doc['nodes'] == [dict(mesh=0,name=title,extras=dict(group='campus',site=site,building=number))]
    mesh, = doc['meshes']
    assert mesh['name'] == title
    assert len(mesh['primitives']) == len(doc['materials']) == rec['materials'] == len(rec['details'])
    values = arrays(doc,views)
    maps_in_file = check_maps(doc,views)
    used, texture_ids, names = [], set(), set()
    solids = triangles = glow = 0
    for i, (prim, mat) in enumerate(zip(mesh['primitives'],doc['materials'])):
        assert prim.get('mode',4) == 4 and prim['material'] == i
        info = mat['extras']
        prefix, name = mat['name'].split(' · ',1)
        assert prefix == info['site'] == site and name not in names
        names.add(name)
        pbr = mat['pbrMetallicRoughness']
        assert pbr['roughnessFactor'] == info['rough'] and pbr['metallicFactor'] == info['metal']
        assert len(bytes.fromhex(info['color'])) == 3
        assert np.isfinite([*pbr['baseColorFactor'],info['rough'],info['metal'],info['glow']]).all()
        assert info['glow'] >= 0
        if info['glow']:
            assert max(mat['emissiveFactor']) > 0
            glow += 1
        attrs = prim['attributes']
        pattern = info['pattern']
        assert set(attrs) == {'POSITION','NORMAL'} | ({'TEXCOORD_0'} if pattern else set())
        used.extend([prim['indices'],*attrs.values()])
        p = values[attrs['POSITION']].astype(float)
        n = values[attrs['NORMAL']].astype(float)
        assert p.shape == n.shape == (len(p),3)
        assert (p >= low).all() and (p <= high).all(), (site,name,p.min(0),p.max(0))
        assert np.max(np.abs(np.linalg.norm(n,axis=1)-1)) < 2e-5
        if pattern:
            uv = values[attrs['TEXCOORD_0']]
            assert uv.shape == (len(p),2) and np.all(np.ptp(uv,axis=0)>0)
            for channel, ref in enumerate((pbr['baseColorTexture'],mat['normalTexture'])):
                idx = ref['index']
                assert maps_in_file[idx] == f'{pattern} {channel}'
                texture_ids.add(idx)
        else:
            assert 'normalTexture' not in mat and 'baseColorTexture' not in pbr
        f = values[prim['indices']].reshape(-1,3)
        assert f.max() < len(p) and len(np.unique(f)) == len(p)
        a,b,c = p[f].transpose(1,0,2)
        normals = np.cross(b-a,c-a)
        area = np.linalg.norm(normals,axis=1)
        assert area.min() > 0
        assert np.einsum('ij,ikj->ik',normals/area[:,None],n[f]).min() > .9999, (site,name)
        count = forms(p,f)
        assert [count,len(f)] == rec['details'][name],(site,name,count,len(f))
        triangles += len(f)
        solids += count
    assert sorted(used) == list(range(len(values)))
    assert texture_ids == set(range(len(maps_in_file)))
    bindings = [p['bufferView'] for k in ('accessors','images') for p in doc[k]]
    assert sorted(bindings) == list(range(len(views)))
    assert (solids,triangles,glow) == (rec['solids'],rec['triangles'],rec['glow'])
    assert solids > 500 and triangles > 10000 and glow > 0
    print('Verified',site,solids,'closed solids,',triangles,'triangles,',len(names),
          'materials,',len(maps_in_file),'embedded procedural images')


def check_bindings(city, source, offset, index, start):
    """Resolve the assembled scene's indices back to individual GLB records."""
    for group in GROUPS:
        for i, original in enumerate(source[group]):
            joined = city[group][offset[group]+i]
            if group == 'bufferViews':
                assert joined['buffer'] == index
                joined['buffer'] = 0
                joined['byteOffset'] -= start
                if 'byteOffset' not in original:
                    assert joined.pop('byteOffset') == 0
            elif group in ('images','accessors'):
                joined['bufferView'] -= offset['bufferViews']
            elif group == 'nodes':
                joined['mesh'] -= offset['meshes']
            elif group == 'textures':
                joined['source'] -= offset['images']
            elif group == 'materials':
                for record in (joined,joined.get('pbrMetallicRoughness',{})):
                    for key, value in record.items():
                        if key.endswith('Texture'):
                            value['index'] -= offset['textures']
            elif group == 'meshes':
                for prim in joined['primitives']:
                    prim['indices'] -= offset['accessors']
                    prim['material'] -= offset['materials']
                    for key in prim['attributes']:
                        prim['attributes'][key] -= offset['accessors']
            assert joined == original,(group,index,i)
    for group in GROUPS:
        offset[group] += len(source[group])


def main():
    manifest = json.loads((ROOT/'reports/campuses.json').read_bytes())
    whole = (RT/'BentonvilleCampuses.gltf').read_bytes()
    assert sha(whole) == manifest['assembly']
    city = json.loads(whole)
    validate(city)
    assert len(city['scenes']) == 1 and city['scene'] == 0
    assert city['scenes'][0]['nodes'] == list(range(334))
    assert len(city['nodes']) == len(city['meshes']) == 334
    assert len(city['buffers']) == 5
    assert set(manifest['sites']) == set(manifest['sites8']) == set(SITES)
    assert len(manifest['views']) == len(VIEWS)
    for v,(name,site,ratio) in zip(manifest['views'],VIEWS):
        assert (v['id'],v['site'],v['aspect'],v['building']) == (name,site,ratio,SITES[site][0])
        assert v['light'] == ('dusk' if name == 'crystal_dusk' else 'day')
        assert 5 < v['fov'] < 110 and np.isfinite([v['eye'],v['target']]).all()
        assert np.linalg.norm(np.subtract(v['eye'],v['target'])) > 1
    offset = dict.fromkeys(GROUPS,0)
    for index, site in enumerate([None,*SITES]):
        uri = f'campuses/{site}.glb' if site else 'BentonvilleWater.glb'
        path = RT / uri
        assert path.resolve().is_relative_to(RT.resolve()) and not path.is_symlink()
        data = path.read_bytes()
        assert city['buffers'][index] == dict(uri=uri,byteLength=len(data))
        doc, views, start = model(data)
        if site:
            rec = manifest['sites'][site]
            assert rec['bytes'] == len(data) and rec['sha256'] == sha(data)
            verify_site(site,rec,doc,views)
            master = manifest['sites8'][site]
            for key in ('title','building','materials','glow'):
                assert rec[key] == master[key],(site,key)
            assert set(rec['details']) == set(master['details'])
        else:
            assert len(doc['nodes']) == 330 and doc['scenes'][0]['nodes'] == list(range(330))
            for key in ('extras','samplers','extensionsUsed','extensionsRequired'):
                assert city.get(key) == doc.get(key)
        check_bindings(city,doc,offset,index,start)
    assert offset == {key:len(city[key]) for key in GROUPS}
    print('Verified seven camera records, five buffers and 334 nodes in the campus assembly')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    main()
