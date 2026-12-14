"""Extend the pass 4 city in place in memory. Emit a linked glTF and an optional packed download."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

import numpy as np
from trimesh.exchange.gltf import validate
from water_city import parse

ROOT = Path(__file__).resolve().parents[1]
FILES = ROOT / 'realtime'
MODEL = FILES / 'BentonvilleWorld.gltf'
FINISHES = FILES / 'Finishes.bin'
PACK = ROOT / 'packages/BentonvilleWorld.glb'
INSTANCE = 'EXT_mesh_gpu_instancing'


def encode(data):
    return json.dumps(data, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def write(path, content, check):
    if not check:
        path.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as tmp:
            f = Path(tmp)/path.name
            f.write_bytes(content)
            assert f.read_bytes() == content
            f.replace(path)
    assert path.read_bytes() == content
    print(path.relative_to(ROOT), len(content), 'bytes, SHA-256', sha256(content).hexdigest(), flush=True)


def previous():
    scene = (FILES/'BentonvilleCampuses.gltf').read_bytes()
    inventory = json.loads((ROOT/'reports/campuses.json').read_bytes())
    assert sha256(scene).hexdigest() == inventory['assembly']
    data = json.loads(scene)
    sources = ['BentonvilleWater.glb']+[f'campuses/{name}.glb' for name in inventory['sites']]
    assert [b['uri'] for b in data['buffers']] == sources
    buffers = [(FILES/name).read_bytes() for name in sources]
    for i, blob in enumerate(buffers):
        assert len(blob) == data['buffers'][i]['byteLength']
        if i:
            assert sha256(blob).hexdigest() == inventory['sites'][Path(sources[i]).stem]['sha256']
    # The 115,000 trees have new canopy prototypes at unchanged sites. Remove
    # the old draw nodes but keep their backing files immutable for prior users.
    keep = []
    trees = 0
    for i, node in enumerate(data['nodes']):
        assert node['mesh'] == i and 'children' not in node
        if INSTANCE in node.get('extensions', {}):
            assert node['name'].startswith('Canopy ')
            index = node['extensions'][INSTANCE]['attributes']['TRANSLATION']
            trees += data['accessors'][index]['count']
        else:
            keep.append(i)
    assert trees == 115000 and len(keep) == 330
    data['nodes'] = [dict(data['nodes'][i], mesh=j) for j, i in enumerate(keep)]
    data['meshes'] = [data['meshes'][i] for i in keep]
    data['scenes'] = [{'name':'Bentonville · Ozark streets and woodland', 'nodes':list(range(len(keep)))}]
    return data, buffers


def join(data, buffers, source='Ozarks.glb'):
    blob = (FILES/source).read_bytes()
    layer, binary = parse(blob)
    assert len(layer['scenes']) == 1 and not any(layer.get(k) for k in ['skins','animations','cameras'])
    if source=='Ozarks.glb':
        assert INSTANCE in layer['extensionsUsed']
    else:
        assert source=='Portals.glb' and len(layer['scenes'][0]['nodes'])==2
    keys = ('nodes','meshes','materials','accessors','bufferViews','images','samplers','textures')
    offset = {k:len(data[k]) for k in keys}
    for k in ['extensionsUsed','extensionsRequired']:
        data[k] = list(dict.fromkeys(data.get(k, [])+layer.get(k, [])))
    for node in layer['nodes']:
        if 'mesh' in node:
            node['mesh'] += offset['meshes']
        if 'children' in node:
            node['children'] = [v+offset['nodes'] for v in node['children']]
        if INSTANCE in node.get('extensions', {}):
            attr = node['extensions'][INSTANCE]['attributes']
            for k in attr:
                attr[k] += offset['accessors']
    for m in layer['meshes']:
        for prim in m['primitives']:
            assert not prim.get('targets')
            if 'material' in prim:
                prim['material'] += offset['materials']
            if 'indices' in prim:
                prim['indices'] += offset['accessors']
            for k in prim['attributes']:
                prim['attributes'][k] += offset['accessors']
    for view in layer['bufferViews']:
        assert view['buffer'] == 0
        view['buffer'] = len(buffers)
        view['byteOffset'] = view.get('byteOffset', 0)+len(blob)-len(binary)
    for acc in layer['accessors']:
        assert 'sparse' not in acc
        acc['bufferView'] += offset['bufferViews']
    for image in layer.get('images', []):
        assert 'uri' not in image
        image['bufferView'] += offset['bufferViews']
    for texture in layer.get('textures', []):
        texture['source'] += offset['images']
        if 'sampler' in texture:
            texture['sampler'] += offset['samplers']

    def rebind(obj):
        for name, val in obj.items():
            if isinstance(val, dict):
                if name.endswith('Texture') and 'index' in val:
                    val['index'] += offset['textures']
                else:
                    rebind(val)

    for mat in layer['materials']:
        rebind(mat)
    for key in keys:
        data[key].extend(layer.get(key, []))
    data['buffers'].append(dict(uri=source, byteLength=len(blob)))
    buffers.append(blob)
    data['scenes'][0]['nodes'].extend(i+offset['nodes'] for i in layer['scenes'][0]['nodes'])


def family(name):
    s = name.casefold().split(' · ')[-1]
    if s in ['street pavement','bicycle path','parking surface','clarendon access paving','pavement','tar']:
        return 'asphalt'
    if re.search(r'curb|sidewalk|walk edge|driveway|pavement edge|concrete|paving|plaza stone|entry stair|pavers',s):
        return 'walk'
    if re.search(r'galvanized|steel|iron|aluminum|zinc|bronze|metal|powder coat|vent grille|mullion|flashing|wheel hub',s):
        return 'metal'
    if re.search(r'facade|masonry|walls|plaster|brick|limestone|sandstone|coping|foundation|pilaster|fence timber|bridge edge barrier',s):
        return 'stucco'


def finish(data, buffers):
    payload = bytearray()
    projected = {}
    maps = {}
    counts = {}
    # Embedded JPGs and attribute arrays share one aligned standalone buffer.
    def append(raw, **kwargs):
        idx = len(data['bufferViews'])
        data['bufferViews'].append(dict(buffer=len(buffers), byteOffset=len(payload),
                                       byteLength=len(raw), **kwargs))
        payload.extend(raw)
        payload.extend(b'\0'*(-len(payload)%4))
        return idx

    sampler = next(i for i, s in enumerate(data['samplers']) if s.get('wrapS')==s.get('wrapT')==10497)
    for kind in ['asphalt','walk','stucco','metal']:
        maps[kind] = {}
        counts[kind] = 0
        for channel in ['color','normal','orm']:
            name = f'{kind}-{channel}.jpg'
            raw = (FILES/'finishes'/name).read_bytes()
            assert raw[:2] == b'\xff\xd8'
            maps[kind][channel] = len(data['textures'])
            data['textures'].append(dict(sampler=sampler, source=len(data['images'])))
            data['images'].append(dict(name=name, mimeType='image/jpeg', bufferView=append(raw)))

    def projection(index, kind):
        # Metric oblique projection. Retain XZ for flat roads and add a Y
        # component for vertical returns sharing the same position stream.
        period = dict(asphalt=8., walk=3., metal=2., stucco=3.)[kind]
        key = (index,period)
        if key not in projected:
            acc = data['accessors'][index]
            assert acc['componentType'] == 5126 and acc['type'] == 'VEC3'
            view = data['bufferViews'][acc['bufferView']]
            p = np.ndarray((acc['count'],3), dtype='<f4', buffer=buffers[view['buffer']],
                           offset=view.get('byteOffset',0)+acc.get('byteOffset',0),
                           strides=(view.get('byteStride',12),4))
            uv = (p[:,[0,2]] + p[:,1:2]*np.array([.655,-.756],dtype='f'))/period
            assert np.isfinite(uv).all()
            projected[key] = len(data['accessors'])
            data['accessors'].append(dict(bufferView=append(uv.astype('<f4').tobytes(),target=34962),
                                          count=len(p), componentType=5126, type='VEC2'))
        return projected[key]

    applied = {}
    for mesh in data['meshes']:
        for prim in mesh['primitives']:
            material = prim['material']
            mat = data['materials'][material]
            kind = family(mat['name'])
            if not kind:
                continue
            if material not in applied:
                tex = maps[kind]
                pbr = mat['pbrMetallicRoughness']
                # Keep all previous facade, roof and campus base-color maps.
                pbr.setdefault('baseColorTexture',dict(index=tex['color']))
                pbr.setdefault('metallicRoughnessTexture',dict(index=tex['orm']))
                if pbr['metallicRoughnessTexture']['index'] == tex['orm']:
                    pbr['roughnessFactor'] = 1.
                    pbr['metallicFactor'] = .95 if kind == 'metal' else 0.
                mat.setdefault('normalTexture',dict(index=tex['normal'],scale=.65))
                mat.setdefault('occlusionTexture',dict(index=tex['orm'],strength=.72))
                counts[kind] += 1
                applied[material] = kind
            attr = prim['attributes']
            if 'TEXCOORD_0' not in attr:
                attr['TEXCOORD_0'] = projection(attr['POSITION'], kind)
    assert min(counts.values())>0 and len(payload)<100_000_000
    data['buffers'].append(dict(uri=FINISHES.name, byteLength=len(payload)))
    buffers.append(payload)
    print('finish families',counts,'projected UV arrays',len(projected))


def pack(data, buffers):
    offsets, payload = [], bytearray()
    for spec, buf in zip(data['buffers'], buffers, strict=True):
        if spec['uri'].endswith('.glb'):
            _, binary = parse(buf)
        else:
            binary = buf
        assert len(binary)%4 == 0
        offsets.append((len(payload),len(buf)-len(binary),len(binary)))
        payload.extend(binary)
    for view in data['bufferViews']:
        start, header, length = offsets[view['buffer']]
        pos = view.get('byteOffset',0)-header
        assert 0 <= pos <= length-view['byteLength']
        view.update(buffer=0, byteOffset=start+pos)
    data['buffers'] = [dict(byteLength=len(payload))]
    validate(data)
    txt = encode(data)
    txt += b' '*(-len(txt)%4)
    prefix = struct.pack('<4sIII4s',b'glTF',2,len(txt)+len(payload)+28,len(txt),b'JSON')
    return prefix+txt+struct.pack('<I4s',len(payload),b'BIN\0')+payload


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='compare without replacing outputs')
    cli.add_argument('--pack', action='store_true', help='also emit or check the local single-file GLB')
    args = cli.parse_args()
    data, buffers = previous()
    # The new layer already has its own atlas and original procedural finishes.
    join(data,buffers)
    first = data['meshes'][330:]
    data['meshes'] = data['meshes'][:330]
    finish(data,buffers)
    data['meshes'].extend(first)
    validate(data)
    assert not any('uri' in i for i in data['images'])
    assert all(v['byteOffset']+v['byteLength']<=len(buffers[v['buffer']]) for v in data['bufferViews'])
    write(FINISHES, buffers[-1], args.check)
    write(MODEL, encode(data), args.check)
    if args.pack:
        blob = pack(data,buffers)
        write(PACK,blob,args.check)
        doc,binary = parse(blob)
        assert len(binary) == doc['buffers'][0]['byteLength']
    print('WORLD PASS',len(data['nodes']),'nodes,',len(data['images']),'embedded images')


if __name__ == '__main__':
    main()
