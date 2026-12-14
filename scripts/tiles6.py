"""Partition the linked city into standalone glTF 2.0 chunks and Rapier meshes."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess

import mapbox_earcut as earcut
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely import Polygon, orient_polygons
from trimesh.exchange.gltf import validate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.tmp/p6/export'
SOURCE = ROOT / 'realtime'
SIZE = 1024
ORIGIN = (168, -344)  # Existing USDA aerial tile grid, in local east/south metres
GPU = 'EXT_mesh_gpu_instancing'
SIZE_OF = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
TYPE = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
GROUND = {'terrain', 'west_ground'}
SHELLS = {'buildings', 'infill', 'clarendon', 'west', 'bcc_shell', 'landmarks', 'new_shells'}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def material(name, rgb=(1., 1., 1.), rough=.85, metal=0.):
    return dict(name=name, pbrMetallicRoughness=dict(
        baseColorFactor=[*rgb, 1.], roughnessFactor=rough, metallicFactor=metal))


def normal(points):
    return np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])


def groups(points):
    """Single owner per triangle/instance. Actual AABBs span the shared edges."""
    ij = np.floor_divide(points[:, [0, 2]] - ORIGIN, SIZE).astype(int)
    key = ij[:, 0]*100 + ij[:, 1]
    order = np.argsort(key, kind='stable')
    for index in np.split(order, np.flatnonzero(np.diff(key[order]))+1):
        if len(index):
            yield tuple(ij[index[0]].tolist()), index


class World:
    def __init__(self):
        self.data = json.loads((SOURCE / 'BentonvilleWorld.gltf').read_bytes())
        self.buffers = [(SOURCE/b['uri']).read_bytes() for b in self.data['buffers']]
        assert [len(b) for b in self.buffers] == [b['byteLength'] for b in self.data['buffers']]
        self.tiles = defaultdict(list)
        self.sites = defaultdict(list)
        self.source_counts = Counter()
        # The linked World removed the four original tree draws preceding roads.
        trim = json.loads((ROOT/'reports/trim6.json').read_bytes())
        treecuts = json.loads((ROOT/'reports/treecuts6.json').read_bytes())['patches']
        assert all(p['node'] == 313 and 11 <= p['prim'] <= 14 and not p['add'] for p in treecuts)
        patches = trim['patches'] + treecuts
        self.trims = {(p['node']-4, p['prim']): p for p in patches}
        assert len(self.trims) == len(patches)
        self.profiles = trim['profiles']
        self.landings = trim['landings']
        # Repair shared buffers, not just the first referencing material.
        self.buffers[0] = bytearray(self.buffers[0])
        for h in trim['heights']:
            assert h['node'] < 294
            node = self.data['nodes'][h['node']]
            p = self.data['meshes'][node['mesh']]['primitives'][h['prim']]
            self.attr(p['attributes']['POSITION'])[h['vertex'], 1] = h['y']

    def view(self, i):
        v = self.data['bufferViews'][i]
        start = v.get('byteOffset', 0)
        return memoryview(self.buffers[v['buffer']])[start:start+v['byteLength']]

    def attr(self, i):
        a = self.data['accessors'][i]
        w, dt = SIZE_OF[a['type']], TYPE[a['componentType']]
        v = self.data['bufferViews'][a['bufferView']]
        assert v.get('byteStride', w*np.dtype(dt).itemsize) == w*np.dtype(dt).itemsize
        return np.frombuffer(self.view(a['bufferView']), dt, count=a['count']*w,
                             offset=a.get('byteOffset', 0)).reshape(-1, w)

    @lru_cache(None)
    def image(self, i, far):
        im = self.data['images'][i]
        raw = bytes(self.view(im['bufferView']))
        # Keep local imagery and unique campus maps. Thumbnail repeated finish
        # maps so a chunk needs no resident atlas, shared URL or network cache.
        if far:
            cap = 160
        elif i < 302 or i in (302, 305, 319) or 320 <= i < 366:
            cap = 1024
        elif i == 366:  # Ozark bark and leaf atlas
            cap = 352
        else:
            cap = 192
        src = Image.open(BytesIO(raw))
        src.load()
        if max(src.size) > cap:
            fmt = src.format
            src.thumbnail((cap, cap), Image.Resampling.LANCZOS)
            tmp = BytesIO()
            src.save(tmp, format=fmt, quality=82)
            raw = tmp.getvalue()
            Image.open(BytesIO(raw)).load()
        return raw, im['mimeType']

    def owners(self, node, layer, records):
        """Match rooms.js traversal so near/far/door never split across tiles."""
        primitives = self.data['meshes'][node['mesh']]['primitives']
        if layer == 'landmarks':  # One solid per node, with material seams.
            row = next(records)
            assert row['layer'] == layer
            return np.array([row['door']])
        positions = {p['attributes']['POSITION'] for p in primitives}
        assert len(positions) == 1
        xyz = self.attr(positions.pop())
        faces = np.vstack([self.attr(p['indices']).reshape(-1, 3) for p in primitives])
        graph = coo_matrix((np.ones(2*len(faces)), (np.repeat(faces[:, 0], 2), faces[:, 1:].ravel())),
                           shape=(len(xyz), len(xyz)))
        count, labels = connected_components(graph, directed=False)
        ids, first = np.unique(labels[faces[:, 0]], return_index=True)
        target = np.empty((count, 3))
        lo, hi = np.full((count, 3), np.inf), np.full((count, 3), -np.inf)
        np.minimum.at(lo, labels, xyz)
        np.maximum.at(hi, labels, xyz)
        for component in ids[np.argsort(first)]:
            row = next(records)
            assert row['layer'] == layer
            door = row['door']
            for i in (0, 2):
                assert lo[component, i]-.01 <= door[i] <= hi[component, i]+.01, row['key']
            target[component] = door
        return target[labels]

    def add(self, group, name, mat, attrs, faces, instances=None, owners=None):
        if not len(faces):
            return
        self.source_counts[group] += len(faces) * (1 if instances is None else len(instances['TRANSLATION']))
        if instances is not None:
            for ij, use in groups(instances['TRANSLATION']):
                inst = {k: v[use] for k, v in instances.items()}
                self.tiles[ij].append((group, name, mat, attrs, faces, inst))
        else:
            if owners is None:
                points = attrs['POSITION'][faces].mean(axis=1, dtype=np.float64)
            elif len(owners) == 1:
                points = np.broadcast_to(owners, (len(faces), 3))
            else:
                points = owners[faces[:, 0]]
            for ij, use in groups(points):
                keys, remap = np.unique(faces[use].ravel(), return_inverse=True)
                part = {k: v[keys] for k, v in attrs.items()}
                self.tiles[ij].append((group, name, mat, part, remap.reshape(-1, 3), None))

    def partition(self):
        records = iter(s for s in self.buildings if s['layer'] != 'visits')
        for node_idx, node in enumerate(self.data['nodes']):
            group = node['extras']['group']
            name = node['name']
            if group in ('street life', 'tour', 'relief', 'verges', 'grove'):
                continue
            # Exclude the underground base and its city-spanning triangles.
            if name == 'Terrain skirt and base':
                continue
            assert not any(k in node for k in ('matrix', 'children', 'scale', 'rotation', 'translation'))
            owners = self.owners(node, group, records) if group in SHELLS else None
            ext = node.get('extensions', {}).get(GPU)
            inst = {k: self.attr(v) for k, v in ext['attributes'].items()} if ext else None
            for pi, prim in enumerate(self.data['meshes'][node['mesh']]['primitives']):
                mid = prim['material']
                mname = self.data['materials'][mid]['name']
                if mname in ('West cut earth', 'Foundation', 'base'):
                    continue
                attrs = {k: self.attr(v) for k, v in prim['attributes'].items()}
                faces = self.attr(prim['indices']).reshape(-1, 3)
                patch = self.trims.pop((node_idx, pi), None)
                if patch:
                    assert patch['material'] == mname and patch['count'] == faces.size
                    p = np.array(patch['add'], '<f4').reshape(-1, 3)
                    start = len(attrs['POSITION'])
                    attrs['POSITION'] = np.vstack((attrs['POSITION'], p))
                    if 'TEXCOORD_0' in attrs:
                        # Same oblique metre projection as world_glb.finish.
                        period = 8. if mname in ('Street pavement', 'Bicycle path') else 3.
                        uv = (p[:, [0, 2]] + p[:, 1:2]*np.array([.655, -.756], 'f'))/period
                        attrs['TEXCOORD_0'] = np.vstack((attrs['TEXCOORD_0'], uv))
                    faces = np.vstack((np.delete(faces, patch['drop'], axis=0),
                                       np.arange(start, start+len(p)).reshape(-1, 3)))
                if group in SHELLS or group in ('paving', 'corridors', 'markings'):
                    # Footing caps, markings' undersides and other buried faces.
                    faces = faces[normal(attrs['POSITION'][faces])[:, 1] >= 0]
                self.add(group, name, mid, attrs, faces, inst, owners)

        assert not self.trims and next(records, None) is None
        mid = len(self.data['materials'])
        concrete = [((v/255+.055)/1.055)**2.4 for v in (184, 180, 170)]
        self.data['materials'].append(material('Walk and sidewalk', concrete, .88))
        for pad in self.landings:
            site = self.buildings[pad['id']-1]
            attrs = {'POSITION': np.array(pad['position'], '<f4').reshape(-1, 3)}
            faces = np.array(pad['index'], '<u4').reshape(-1, 3)
            self.add('landings', pad['name'], mid, attrs, faces, owners=np.array([site['door']]))

    def sites_by_tile(self):
        self.buildings = json.loads((ROOT/'reports/volume6.json').read_bytes())['buildings']
        for profile in self.profiles:
            self.buildings[profile['id']-1].update(profile)
        for site in self.buildings:
            x, _, z = site['door']
            self.sites[((x-ORIGIN[0])//SIZE, (z-ORIGIN[1])//SIZE)].append(site)

    def supplement(self):
        # Read the explorer's native shell/door meshes. No glTF round trip or
        # temporary duplication of the survey-sized input is needed.
        stream = subprocess.check_output(['node', 'sandbox/tiles6.mjs', str(SIZE), *map(str, ORIGIN)], cwd=ROOT)
        cursor = 0
        while cursor < len(stream):
            n, v, t = struct.unpack_from('<III', stream, cursor)
            cursor += 12
            spec = json.loads(stream[cursor:cursor+n])
            cursor += n
            xyz, rgb = (np.frombuffer(stream, '<f4', v*3, cursor+k*v*12).reshape(-1, 3) for k in (0, 1))
            cursor += v*24
            faces = np.frombuffer(stream, '<u4', t*3, cursor).reshape(-1, 3)
            cursor += t*12
            group = 'new_shells' if spec['shell'] else 'frontages'
            mid = len(self.data['materials'])
            m = material(spec['name'], spec['color'], spec['roughness'], spec['metalness'])
            m['doubleSided'] = spec['doubleSided']
            self.data['materials'].append(m)
            self.add(group, spec['name'], mid, {'POSITION': xyz, 'COLOR_0': rgb}, faces, owners=np.array([spec['door']]))
        assert cursor == len(stream) and self.source_counts['new_shells'] > 0


class Chunk:
    """An independent GLB, including remapped PBR texture and sampler indices."""
    def __init__(self, world, far):
        self.world, self.far = world, far
        self.data = {k: [] for k in ('meshes', 'nodes', 'bufferViews', 'accessors',
                                     'materials', 'textures', 'images', 'samplers')}
        self.blob = bytearray()
        self.refs = {}
        self.lo = np.full(3, np.inf)
        self.hi = -self.lo
        self.counts = Counter()

    def put(self, key, obj):
        self.data[key].append(obj)
        return len(self.data[key])-1

    def view(self, raw, **props):
        result = self.put('bufferViews', dict(buffer=0, byteLength=len(raw),
                                             byteOffset=len(self.blob), **props))
        self.blob.extend(raw)
        self.blob.extend(b'\0' * (-len(self.blob) % 4))
        return result

    def ref(self, table, key):
        if (table, key) in self.refs:
            return self.refs[table, key]
        obj = deepcopy(self.world.data[table][key])
        if table == 'materials':
            for entries in (obj, obj['pbrMetallicRoughness']):
                for k, info in entries.items():
                    if k.endswith('Texture'):
                        info['index'] = self.ref('textures', info['index'])
            for k in obj.get('extensions', {}):
                use = self.data.setdefault('extensionsUsed', [])
                if k not in use:
                    use.append(k)
        if table == 'textures':
            obj['source'] = self.ref('images', obj['source'])
            if 'sampler' in obj:
                obj['sampler'] = self.ref('samplers', obj['sampler'])
        if table == 'images':
            payload, mime = self.world.image(key, self.far)
            obj = dict(bufferView=self.view(payload), mimeType=mime)
        self.refs[table, key] = self.put(table, obj)
        return self.refs[table, key]

    def accessor(self, name, arr):
        meta = {}
        ctype = 5126
        if name == 'indices':
            arr = arr.reshape(-1, 1)
            ctype = 5123 if arr.max() < 65535 else 5125
        elif name == 'COLOR_0':
            # RGBA pads RGB to a 4-byte vertex stride for WebGL.
            ctype = 5121
            arr = np.column_stack((arr[:, :3], np.ones(len(arr))))
            arr = np.round(np.clip(arr, 0, 1)*255)
            meta.update(normalized=True)
        elif name == 'TEXCOORD_0' and arr.min() >= 0 and arr.max() <= 1:
            arr = np.round(arr*65535)
            ctype = 5123
            meta.update(normalized=True)
        arr = arr.astype(TYPE[ctype], copy=False)
        if name == 'POSITION':
            meta.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        target = 34963 if name == 'indices' else 34962
        return self.put('accessors', dict(bufferView=self.view(arr.tobytes(), target=target),
                                         componentType=ctype, type=list(SIZE_OF)[arr.shape[1]-1],
                                         count=len(arr), **meta))

    def mesh(self, group, name, mid, attrs, faces, instances=None):
        xyz = attrs['POSITION']
        mat = self.put('materials', mid) if isinstance(mid, dict) else self.ref('materials', mid)
        prim = dict(attributes={k: self.accessor(k, a) for k, a in attrs.items()},
                    indices=self.accessor('indices', faces), material=mat)
        node = dict(name=name, extras=dict(group=group), mesh=self.put('meshes', dict(primitives=[prim])))
        self.put('nodes', node)
        if instances is not None:
            use = self.data.setdefault('extensionsUsed', [])
            if GPU not in use:
                use.append(GPU)
                self.data['extensionsRequired'] = [GPU]
            node['extensions'] = {GPU: dict(attributes={k: self.accessor(k, v) for k, v in instances.items()})}
            t = instances['TRANSLATION']
            # Rotation-independent enclosing sphere per instance.
            radius = np.linalg.norm(instances['SCALE']*np.abs(xyz).max(0), axis=1, keepdims=True)
            self.lo = np.minimum(self.lo, (t-radius).min(0))
            self.hi = np.maximum(self.hi, (t+radius).max(0))
            self.counts[group] += len(faces)*len(t)
        else:
            self.counts[group] += len(faces)
            self.lo = np.minimum(self.lo, xyz.min(0))
            self.hi = np.maximum(self.hi, xyz.max(0))

    def bytes(self):
        doc = {k: v for k, v in self.data.items() if v}
        doc.update(asset=dict(version='2.0', generator='Bentonville streaming exporter'),
                   buffers=[dict(byteLength=len(self.blob))], scene=0,
                   scenes=[dict(nodes=list(range(len(doc['nodes']))))])
        validate(doc)
        info = encode(doc)
        info += b' ' * (-len(info) % 4)
        header = struct.pack('<4sIII4s', b'glTF', 2, 28+len(info)+len(self.blob), len(info), b'JSON')
        return header + info + struct.pack('<I4s', len(self.blob), b'BIN\0') + self.blob


def distant_buildings(chunk, sites):
    """Retain footprint holes and use a flat representative roof at distance."""
    positions, faces, colors = [], [], []
    for s in sites:
        shell, *holes = s['rings']
        polygon = orient_polygons(Polygon(shell, holes).simplify(1., preserve_topology=True))
        rings = [list(r.coords)[:-1] for r in [polygon.exterior, *polygon.interiors]]
        plan = np.array([p for r in rings for p in r], dtype='f8')
        ends = np.cumsum([len(r) for r in rings], dtype='u4')
        indices = earcut.triangulate_float64(plan, ends).reshape(-1, 3)
        assert len(indices), s['key']
        top = s['eave'] + (s['top'] - s['eave'])*.6
        n, offset = len(plan), len(positions)
        # Exterior CCW in x,z has its geometric normal facing down.
        faces.extend((offset+indices[:, ::-1]).tolist())
        positions.extend((x, top, z) for x, z in plan)
        positions.extend((x, s['base'], z) for x, z in plan)
        roof = [.19, .17, .16] if s['kind'] == 'home' else [.36, .34, .31]
        shade = .86+.04*(s['id'] % 7)
        colors.extend([roof]*n+[[.46*shade, .39*shade, .30*shade]]*n)
        for ring in rings:
            for j in range(len(ring)):
                a = offset+j
                b = offset+(j+1) % len(ring)
                faces.extend(((a, b, b+n), (a, b+n, a+n)))
            offset += len(ring)
    if faces:
        chunk.mesh('skyline', 'Simplified massing', material('Roof and wall tones'),
                   {'POSITION': np.array(positions), 'COLOR_0': np.array(colors)}, np.array(faces))


def distant_trees(chunk, stands):
    if not stands:
        return
    # One draw per tile for a faceted crown proxy at each actual tree location.
    points = [[0, .16, 0], [0, 1, 0]]
    faces = []
    for i in range(6):
        phi = i*np.pi/3
        a, b = i+2, (i+1) % 6+2
        points.append([np.cos(phi)*.89, .56, np.sin(phi)*.89])
        faces.extend(((0, a, b), (1, b, a)))
    attrs = {k: np.concatenate([s[k] for s in stands]) for k in ('TRANSLATION', 'SCALE')}
    chunk.mesh('woodland', 'Distant crowns', material('Mixed woodland', [.082, .148, .048]),
               {'POSITION': np.asarray(points)}, np.asarray(faces), attrs)


def tree_trunks(stand):
    """Triangular trunk prisms. Crown and leaf gaps stay permeable."""
    centers = stand['TRANSLATION']
    scales = stand['SCALE']
    r = np.clip(scales[:, 0]*.08, .105, .56)
    points = np.repeat(centers[:, None, :], 6, axis=1)
    points[:, :, 0] += r[:, None]*np.array([1, -.5, -.5]*2)
    points[:, :, 2] += r[:, None]*np.array([0, .866, -.866]*2)
    points[:, :3, 1] -= .45
    points[:, 3:, 1] += scales[:, 1:2]*.56
    faces = np.array([[0, 3, 4], [0, 4, 1], [1, 4, 5], [1, 5, 2], [2, 5, 3], [2, 3, 0], [3, 5, 4]])
    return points[:, faces].reshape(-1, 3, 3)


def collision(world, parts):
    buckets = defaultdict(list)
    for group, _, mid, attrs, faces, inst in parts:
        name = world.data['materials'][mid]['name']
        if name == 'Pavement edge':
            continue
        if group == 'woodland':
            buckets['trees'].append(tree_trunks(inst))
            continue
        if group in GROUND:
            layer = 'terrain'
        elif group in SHELLS:
            layer = 'buildings'
        elif group in ('paving', 'clarendon_roads', 'landings') or name in ('Bridge timber', 'Court blue', 'Entry stair'):
            layer = 'roads'
        elif group == 'bcc_site' and any(k in name.lower() for k in
                                       ('walk', 'paving', 'plaza', 'asphalt', 'parking', 'concrete')):
            layer = 'roads'
        elif (group in ('streetscape', 'furniture') or name.startswith(('Bridge edge', 'Vehicle '))
              or (group in ('bcc_site', 'markings') and 'enamel' in name)):
            layer = 'fixtures'
        else:
            continue
        buckets[layer].append(attrs['POSITION'][faces])
    assert 'terrain' in buckets
    xyz, ranges, offset = [], {}, 0
    for layer in ('terrain', 'roads', 'buildings', 'fixtures', 'trees'):
        if layer in buckets:
            pts = np.concatenate(buckets[layer])
            valid = np.linalg.norm(normal(pts.astype('f8')), axis=1) > 1e-8
            pts = pts[valid]
            ranges[layer] = [offset, len(pts)]
            offset += len(pts)
            xyz.append(pts.reshape(-1, 3))
    # Weld matching float triples *within* the tile, including material seams.
    raw = np.concatenate(xyz).astype('<f4')
    _, keys, index = np.unique(raw.view('V12').ravel(), return_index=True, return_inverse=True)
    return (struct.pack('<II', len(keys), offset) + raw[keys].tobytes()
            + index.astype('<u4').tobytes()), ranges


def emit(path, payload, check):
    if check:
        assert path.read_bytes() == payload, path
    else:
        path.write_bytes(payload)


def assemble(world, check):
    tiles = []
    totals = Counter()
    counts = Counter()
    for (i, j), parts in sorted(world.tiles.items()):
        near, far = Chunk(world, False), Chunk(world, True)
        trees = []
        for part in parts:
            near.mesh(*part)
            if part[0] in GROUND or part[0] == 'water':
                far.mesh(*part)
            if part[0] == 'woodland':
                trees.append(part[-1])
        sites = world.sites[i, j]
        distant_buildings(far, sites)
        distant_trees(far, trees)
        col, ranges = collision(world, parts)
        ident = f'{i}_{j}'
        a = np.minimum(near.lo, far.lo)
        b = np.maximum(near.hi, far.hi)
        tile = dict(id=ident, i=i, j=j, bounds=np.r_[a, b].tolist(), ranges=ranges, entries=len(sites),
                    bytes={}, sha256={}, nearTriangles=sum(near.counts.values()),
                    farTriangles=sum(far.counts.values()))
        for key, ext, payload in [('near', '.glb', near.bytes()), ('far', '.far.glb', far.bytes()),
                                  ('collision', '.col', col)]:
            tile[key] = 'tiles/'+ident+ext
            tile['bytes'][key] = len(payload)
            tile['sha256'][key] = sha256(payload).hexdigest()
            totals[key] += len(payload)
            emit(OUT/tile[key], payload, check)
        counts.update(near.counts)
        tiles.append(tile)
    assert counts == world.source_counts
    assert sum(t['entries'] for t in tiles) == 19367
    print('Bytes by tier', dict(totals), sum(totals.values()), 'total', flush=True)
    print('Expanded triangles', dict(counts), flush=True)
    return dict(version=1, size=SIZE, origin=ORIGIN, source='realtime/BentonvilleWorld.gltf',
                nearLayers=counts, tiles=tiles)


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='rebuild in memory and compare every byte')
    args = parser.parse_args()

    def inputs():
        return {path: sha256((ROOT/path).read_bytes()).hexdigest() for path in
                ('reports/volume6.json', 'reports/trim6.json', 'realtime/BentonvilleWorld.gltf',
                 'reports/treecuts6.json')}

    initial = inputs()
    world = World()
    world.sites_by_tile()
    world.partition()
    world.supplement()
    if not args.check:
        (OUT/'tiles').mkdir(exist_ok=True, parents=True)
    doc = assemble(world, args.check)
    assert initial == inputs(), 'Tile inputs changed during generation'
    doc['inputs'] = initial
    emit(OUT/'tiles.json', encode(doc), args.check)
    print(f"{len(doc['tiles'])} tiles under {OUT.relative_to(ROOT)}")


if __name__ == '__main__':
    main()
