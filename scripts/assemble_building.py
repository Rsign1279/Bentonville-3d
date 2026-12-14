"""Join the packaged room studies for one building. Python 3.9+, standard library.

Examples (from project root)
    python scripts/assemble_building.py 10 --cutaway
    python scripts/assemble_building.py 17412 -o .tmp/west.glb

The source GLBs remain byte-for-byte intact. Only glTF metadata and scene
nodes change. This reader targets the specific static assets in this project.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


ROOT = Path(__file__).resolve().parents[1]
TABLES = ('accessors', 'bufferViews', 'images', 'samplers', 'textures',
          'materials', 'meshes', 'nodes', 'cameras')


def report(name):
    return json.loads((ROOT / 'reports' / f'interior_{name}.json').read_bytes())


def load_room(slug, meta):
    raw = (ROOT / 'realtime' / 'interiors' / f'{slug}.glb').read_bytes()
    if len(raw) != meta['bytes'] or hashlib.sha256(raw).hexdigest() != meta['sha256']:
        raise ValueError(f'{slug}.glb does not match the manifest. Check git lfs pull.')
    magic, version, size, n, tag = struct.unpack_from('<4sIII4s', raw)
    if (magic, version, size, tag) != (b'glTF', 2, len(raw), b'JSON'):
        raise ValueError(f'Invalid GLB header for {slug}')
    doc = json.loads(raw[20:20+n])
    length, tag = struct.unpack_from('<I4s', raw, 20+n)
    data = memoryview(raw)[28+n:]
    buffer, = doc['buffers']
    if (tag != b'BIN\0' or len(data) != length or length % 4 or
            'uri' in buffer or not 0 <= length - buffer['byteLength'] <= 3):
        raise ValueError(f'Invalid GLB binary chunk for {slug}')
    if (len(doc['scenes']) != 1 or len(doc['cameras']) != 1 or
            any(k in doc for k in ('skins', 'animations', 'extensions')) or
            set(doc.get('extensionsUsed', [])) - {'KHR_materials_emissive_strength'}):
        raise ValueError(f'Unsupported room format for {slug}')
    return doc, data


def merge(out, binary, room, data):
    """Rebase the references in a room onto shared glTF tables and a single BIN."""
    offsets = {key: len(out[key]) for key in TABLES}
    for view in room['bufferViews']:
        view['byteOffset'] = len(binary) + view.get('byteOffset', 0)
    for item in room['accessors'] + room['images']:
        item['bufferView'] += offsets['bufferViews']
    for tex in room['textures']:
        tex['source'] += offsets['images']
        tex['sampler'] += offsets['samplers']
    for mat in room['materials']:
        for container in (mat, mat.get('pbrMetallicRoughness', {})):
            for key, value in container.items():
                if key.endswith('Texture'):
                    value['index'] += offsets['textures']
    for mesh in room['meshes']:
        for prim in mesh['primitives']:
            prim['material'] += offsets['materials']
            prim['indices'] += offsets['accessors']
            for key in prim['attributes']:
                prim['attributes'][key] += offsets['accessors']
    for node in room['nodes']:
        if 'mesh' in node:
            node['mesh'] += offsets['meshes']
        if 'camera' in node:
            node['camera'] += offsets['cameras']
        if 'children' in node:
            node['children'] = [i + offsets['nodes'] for i in node['children']]
    for key in TABLES:
        out[key].extend(room[key])
    binary.extend(data)
    return [i + offsets['nodes'] for i in room['scenes'][0]['nodes']]


def overview(rows, types, sizes):
    """Center an orthographic north-up camera on the rotated room bounds."""
    points, top = [], 0
    for index, x, z, angle, scale in rows:
        width, depth, height, _ = sizes[types[index]]
        top = max(top, height)
        c, s = math.cos(angle), math.sin(angle)
        for u in (-width / 2 - .03, width / 2 + .03):
            for v in (-depth / 2 - .03, depth / 2 + .03):
                points.append((x + scale * (u*c + v*s), z + scale * (v*c - u*s)))
    xs, zs = zip(*points)
    x, z = (max(xs)+min(xs))/2, (max(zs)+min(zs))/2
    # Half extents include a border around all wall faces.
    camera = dict(type='orthographic', name='Plan',
                  orthographic=dict(xmag=.55*(max(xs)-min(xs)),
                                    ymag=.55*(max(zs)-min(zs)), znear=.05, zfar=top+15))
    return x, z, top, camera


def assemble(number, cutaway=False):
    uses, layouts, models = report('uses'), report('layouts'), report('models')
    if not 1 <= number <= len(layouts['layout']):
        raise ValueError(f"Choose a building number from 1 to {len(layouts['layout'])}.")
    rows = layouts['layout'][number-1]
    types, sizes = layouts['types'], layouts['sizes']
    name = uses['names'].get(str(number), f'Building {number}')
    school = uses['heroes']['west'] == number
    x0, z0, top, plan_camera = overview(rows, types, sizes)
    extras = dict(building=number, interpretation='Furnished study', units='metres',
                  city_origin_xz_m=[x0, z0], crs='EPSG:26915',
                  easting_m=391000+x0, northing_m=4025000-z0,
                  axes='east, up from study floor, south', cutaway=cutaway,
                  exterior_sha256=uses['checks']['glb'])
    scene = dict(name=name, nodes=[], extras=extras)
    out = {k: [] for k in TABLES}
    out.update(asset=dict(version='2.0', generator='Bentonville room assembler'),
               scene=0, scenes=[scene])
    if cutaway:
        out['cameras'].append(plan_camera)
        scene['nodes'].append(0)
        out['nodes'].append(dict(name='Plan', camera=0, translation=[0, top+10, 0],
                                 rotation=[-math.sqrt(.5), 0, 0, math.sqrt(.5)]))
    binary, used = bytearray(), set()
    for ordinal, (index, x, z, angle, scale) in enumerate(rows, 1):
        kind = types[index]
        slug = 'west-' + kind if school else kind
        meta = models[slug]
        if [meta[k] for k in ('w', 'd', 'h', 'title')] != sizes[kind]:
            raise ValueError(f'Mismatched dimensions or title for {slug}')
        room, data = load_room(slug, meta)
        root, lens = (room['nodes'][i] for i in room['scenes'][0]['nodes'])
        if root['name'] != slug or lens['camera'] != 0 or root['extras']['id'] != meta['id']:
            raise ValueError(f'Mismatched template for {slug}')
        if cutaway:
            # Only detach the ceiling. Keep its mesh and the exact source bytes.
            ceiling, = (i for i in root['children'] if room['nodes'][i]['name'] == 'ceiling')
            root['children'].remove(ceiling)
            root['extras']['ceilingHidden'] = True
        title = f"{ordinal:02} · {meta['title']}"
        root['extras'].update(id=number, template_id=meta['id'], room=ordinal)
        # The viewer's plan-fit factor only changes the horizontal axes.
        # Scaling the camera's translation separately keeps its basis orthonormal.
        root['scale'] = [scale, 1, scale]
        lens['matrix'][12] *= scale
        lens['matrix'][14] *= scale
        lens['name'] = room['cameras'][0]['name'] = title + ' · Entry'
        used.update(room.get('extensionsUsed', []))
        roots = merge(out, binary, room, data)
        scene['nodes'].append(len(out['nodes']))
        out['nodes'].append(dict(
            name=title, children=roots, translation=[x-x0, 0, z-z0],
            rotation=[0, math.sin(angle/2), 0, math.cos(angle/2)],
            extras=dict(building=number, room=ordinal, source=slug, source_id=meta['id'],
                        city_xz_m=[x, z], plan_scale=scale, yaw_rad=angle)))
    if used:
        out['extensionsUsed'] = sorted(used)
    out['buffers'] = [dict(byteLength=len(binary))]
    header = json.dumps(out, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    size = 28 + len(header) + len(binary)
    if size >= 100_000_000:
        raise ValueError('Assembly exceeds the project size limit.')
    raw = (struct.pack('<4sIII4s', b'glTF', 2, size, len(header), b'JSON') + header
           + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    return raw, out



def check():
    """Exercise the complete inventory and inspect a selection of assembled binaries."""
    if not __debug__:
        raise RuntimeError('Enable Python assertions to run checks')
    layouts, models, uses = report('layouts'), report('models'), report('uses')
    rows, types = layouts['layout'], layouts['types']
    assert len(rows) == len(uses['kinds']) == 17412 and all(rows)
    seen, count = set(), 0
    for number, rooms in enumerate(rows, 1):
        for k, x, z, yaw, scale in rooms:
            assert 0 <= k < len(types) and 0 < scale <= 1
            assert all(map(math.isfinite, (x, z, yaw)))
            kind = types[k]
            slug = 'west-' + kind if number == uses['heroes']['west'] else kind
            assert [models[slug][i] for i in ('w','d','h','title')] == layouts['sizes'][kind]
            seen.add(slug)
            count += 1
    assert count == layouts['total'] and len(seen) == 37 and seen == set(models)
    for slug, info in models.items():
        src, _ = load_room(slug, info)
        assert src['nodes'][0]['name'] == slug and src['nodes'][0]['extras']['id'] == info['id']
        assert sum(n['name'] == 'ceiling' for n in src['nodes']) == 1
    print(f'Checked {count:,} assignments, {len(rows):,} buildings and {len(seen)} room model hashes')
    cases = [10, 17412, 17339, 17397, 2952, 406]
    for number in cases:
        for cut in (False, True):
            raw, _ = assemble(number, cut)
            magic, ver, total, n, chunk = struct.unpack_from('<4sIII4s', raw)
            assert (magic, ver, total, chunk) == (b'glTF', 2, len(raw), b'JSON')
            doc = json.loads(raw[20:20+n])
            assert struct.unpack_from('<I4s', raw, 20+n) == (len(raw)-28-n, b'BIN\0')
            scene = doc['scenes'][0]
            assert scene['extras']['building'] == number
            x0, z0 = scene['extras']['city_origin_xz_m']
            rooms = rows[number-1]
            assert len(scene['nodes']) == len(doc['cameras']) == len(rooms) + cut
            assert doc['cameras'][0]['type'] == ('orthographic' if cut else 'perspective')
            offset = n+28
            for j, (k, x, z, yaw, scale) in enumerate(rooms):
                wrapper = doc['nodes'][scene['nodes'][j+cut]]
                room, camera = (doc['nodes'][i] for i in wrapper['children'])
                dx, _, dz = wrapper['translation']
                angle = 2 * math.atan2(wrapper['rotation'][1], wrapper['rotation'][3])
                assert max(abs(yaw-angle), abs(dx+x0-x), abs(dz+z0-z)) < 1e-9
                assert room['scale'] == [scale, 1, scale] and room['extras']['id'] == number
                assert camera['camera'] == j+cut
                children = [doc['nodes'][i] for i in room['children']]
                assert sum(o['name'] == 'ceiling' for o in children) == 1-cut
                assert {'floor', 'wall', 'Lettering'} <= {o['name'] for o in children}
                slug = ('west-' if number == 17412 else '') + types[k]
                src, data = load_room(slug, models[slug])
                assert raw[offset:offset+len(data)] == data
                matrix = src['nodes'][src['scenes'][0]['nodes'][1]]['matrix']
                matrix[12] *= scale
                matrix[14] *= scale
                assert camera['matrix'] == matrix
                for node in children:
                    for prim in doc['meshes'][node['mesh']]['primitives']:
                        indices = [prim['indices'], *prim['attributes'].values()]
                        views = [doc['accessors'][i]['bufferView'] for i in indices]
                        surface = doc['materials'][prim['material']]['pbrMetallicRoughness']
                        if 'baseColorTexture' in surface:
                            tex = doc['textures'][surface['baseColorTexture']['index']]
                            views.append(doc['images'][tex['source']]['bufferView'])
                        for i in views:
                            view = doc['bufferViews'][i]
                            start = 28 + n + view['byteOffset']
                            assert offset <= start < start + view['byteLength'] <= offset + len(data)
                offset += len(data)
            assert offset == len(raw)
    print('Verified 12 assemblies, including both schools, the center, a home and a scaled room')


def main():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('number', nargs='?', type=int, help='Sandbox building number, 1 through 17412')
    cli.add_argument('--cutaway', action='store_true', help='Hide ceilings and add a north-up plan camera')
    cli.add_argument('-o', '--output', type=Path, help='New .glb file, default under .tmp/assembled/')
    cli.add_argument('--check', action='store_true', help='Verify assignments and test both modes in memory')
    args = cli.parse_args()
    if args.check:
        if args.number is not None or args.output or args.cutaway:
            cli.error('Use --check by itself')
        check()
        return
    if args.number is None:
        cli.error('Supply a building number or --check')
    suffix = '-plan' if args.cutaway else ''
    dest = args.output or ROOT / '.tmp' / 'assembled' / f'building-{args.number}{suffix}.glb'
    if dest.suffix.lower() != '.glb' or not dest.resolve().is_relative_to(ROOT):
        cli.error('Choose a .glb path inside this project.')
    try:
        raw, doc = assemble(args.number, args.cutaway)
        dest.parent.mkdir(exist_ok=True, parents=True)
        with dest.open('xb') as stream:
            stream.write(raw)
    except (ValueError, OSError, KeyError) as error:
        cli.error(str(error))
    scene = doc['scenes'][0]
    print(f"{scene['name']} · {len(doc['cameras'])-int(args.cutaway)} rooms · {len(raw):,} bytes")
    print('First camera:', doc['cameras'][0]['name'])
    for index in scene['nodes']:
        source = doc['nodes'][index].get('extras', {})
        if source.get('source_id', args.number) != args.number:
            print(f"Shared {source['source']} example from building {source['source_id']}. "
                  "Finishes and signage are illustrative.", file=sys.stderr)
    print(dest)


if __name__ == '__main__':
    main()
