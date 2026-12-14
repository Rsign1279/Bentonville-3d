"""Generate the spatial BTA sidecars and self-contained manifest from the replica.

Run at repository root. --extract refreshes the little pedestrian/lane source
from the same GIS cache as paving.py. The normal build uses tracked inputs.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess

import numpy as np

from water_city import parse

DEST = Path('.tmp/p6/export')
SOURCE = Path('reports/bta6_ways.json')
ODBL = '© OpenStreetMap contributors, ODbL 1.0 · https://www.openstreetmap.org/copyright'
LAYERS = ('roads', 'lanes', 'sidewalks', 'controls', 'doors', 'water')


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def extract():
    """Preserve all mapped street crossings and shared pedestrian vertices."""
    from paving import routes
    from limits import ORIGIN
    lanes, paths, classes = {}, [], {}
    drive = {r[0] for r in read('reports/drive.json')['ways']}
    for row in routes().itertuples():
        osm = int(row.osm_id.removeprefix('w'))
        if row.deck == 'road' and osm in drive:
            classes[osm] = row.highway
            if np.isfinite(row.lane_count):
                lanes[osm] = min(lanes.get(osm, 99), int(row.lane_count))
            continue
        if row.deck not in ('walk', 'trail') or row.highway == 'steps' or row.width_m < .9:
            continue
        tags = json.loads(row.tags)
        if tags.get('access') in ('private', 'customers', 'no') or tags.get('foot') == 'no' or tags.get('indoor') == 'yes':
            continue
        xy = np.rint((np.asarray(row.geometry.coords)[:, :2] - ORIGIN[:2]) * [100, -100]).astype(int)
        xy = xy[np.r_[True, np.any(xy[1:] != xy[:-1], axis=1)]]
        kind = row.footway or row.deck
        if len(xy) > 1:
            paths.append([osm, kind, round(100 * row.width_m), *xy.ravel().tolist()])
    write(SOURCE, dict(source=ODBL, laneCounts=lanes, classes=classes, walks=paths))
    print('Lane count observations', len(lanes), 'walks', len(paths))


def graphs():
    drive, traffic = read('reports/drive.json'), read('reports/traffic.json')
    ways = read(SOURCE)
    roads, lanes, walks = [], [], []
    outgoing = defaultdict(list)
    for osm, name, one_way, cap, *points in drive['ways']:
        width = traffic['widths'][str(osm)] / 100
        # One travel lane per permitted direction unless width and count support more.
        # Leave odd centre/turn lanes out of the through graph.
        count = ways['laneCounts'].get(str(osm), 1 if one_way else 2)
        n = max(1, min(count, int(width / 2.35)) // (1 if one_way else 2))
        spacing = min(3.65, width / (n if one_way else n * 2))
        for i in range(0, len(points)-2, 2):
            a, b, c, d = [v/100 for v in points[i:i+4]]
            road = dict(id=len(roads), way=osm, name=drive['names'][name], a=[a,b], b=[c,d],
                        width=width, oneWay=bool(one_way), limit=cap/100, kind=ways['classes'][str(osm)])
            roads.append(road)
            for reverse in range(1 if one_way else 2):
                start, end = (road['b'],road['a']) if reverse else (road['a'],road['b'])
                dx, dz = end[0]-start[0], end[1]-start[1]
                length = math.hypot(dx,dz)
                for k in range(n):
                    # Right-hand traffic: +X travel has right side +Z.
                    offset = 0 if width < 4.7 else spacing * (k-(n-1)/2 if one_way else k+.5)
                    def shift(p):
                        return [round(p[0]-offset*dz/length, 4),round(p[1]+offset*dx/length, 4)]
                    lane = dict(id=len(lanes), road=road['id'], reverse=bool(reverse), index=k,
                                a=shift(start), b=shift(end))
                    lanes.append(lane)
                    outgoing[tuple(start)].append(lane['id'])
    for lane in lanes:
        road = roads[lane['road']]
        end = road['a'] if lane['reverse'] else road['b']
        lane['next'] = [n for n in outgoing[tuple(end)] if lanes[n]['road'] != lane['road']]
    for osm, kind, width, *points in ways['walks']:
        for i in range(0, len(points)-2, 2):
            a, b, c, d = [v/100 for v in points[i:i+4]]
            walks.append(dict(id=len(walks), way=osm, kind=kind, width=width/100, a=[a,b], b=[c,d]))
    controls = [dict(id=oid, at=[x/100,z/100], kind='signal' if kind else 'stop',
                     mast=kind==2, direction=[dx/10000,dz/10000])
                for oid,x,z,kind,dx,dz in traffic['controls']]
    return dict(roads=roads, lanes=lanes, sidewalks=walks, controls=controls)


def water_volumes():
    """Each upward triangle gives the lid of a finite vertical trigger prism."""
    doc, binary = parse(Path('realtime/BentonvilleWater.glb').read_bytes())
    def array(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        assert not view.get('byteStride') and not view['buffer']
        return np.frombuffer(binary, {5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']],
                             count=a['count']*(3 if a['type']=='VEC3' else 1),
                             offset=view.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
    rows = []
    depths = {'creek':1.87, 'lake':3.84, 'seasonal':1.36, 'pool':1.92}
    kinds = {'Creek surface':'creek', 'Pool water tone':'pool', 'Intermittent basin':'seasonal'}
    for node in doc['nodes']:
        assert {'rotation','matrix','translation','scale'}.isdisjoint(node)
        for p in doc['meshes'][node['mesh']]['primitives']:
            name = doc['materials'][p['material']]['name']
            kind = 'lake' if name.startswith('Water tone') else kinds.get(name)
            if not kind:
                continue
            xyz = array(p['attributes']['POSITION']).astype(float)[array(p['indices'])]
            up = np.cross(xyz[:,1]-xyz[:,0], xyz[:,2]-xyz[:,0])[:,1] > 0
            for tri in xyz[up]:
                rows.append(dict(id=len(rows), kind=kind, top=tri.tolist(), depth=depths[kind]))
    assert {r['kind'] for r in rows} == depths.keys()
    return rows


def entrances(data):
    registry = read('reports/volume6.json')['buildings']
    rooms = json.loads(subprocess.check_output(['node','scripts/bta6_rooms.mjs']))
    names = read('reports/interior_uses.json')['names']
    names['19367'] = 'Crystal Bridges · North addition'
    assert len(rooms) == len(registry)
    doors = []
    for index, (site,entry) in enumerate(zip(registry,rooms), 1):
        assert index == site['id']
        door = dict(id=index, key=site['key'], kind=site['kind'], point=site['door'], normal=site['normal'],
                    width=site['width'], trigger=site.get('trigger',.8), entry=entry['entry'], rooms=entry['rooms'])
        if str(index) in names:
            door['name'] = names[str(index)]
        doors.append(door)
        if 'pool' in entry:
            for tri in entry['pool']:
                w = data['water']
                w.append(dict(id=len(w), kind='pool', top=tri, depth=2.15, interior=index))
    data['doors'] = doors


def support_height(dest, grid, x, z):
    """Vertical intersection with the same surface layers accepted by the loader."""
    highest = -math.inf
    for t in grid['tiles']:
        a, _, c, b, _, d = t['bounds']
        if not (a <= x <= b and c <= z <= d):
            continue
        raw = (dest/t['collision']).read_bytes()
        nv, nf = np.frombuffer(raw, '<u4', 2)
        xyz = np.frombuffer(raw, '<f4', nv*3, 8).reshape(-1,3)
        faces = np.frombuffer(raw, '<u4', nf*3, 8+12*nv).reshape(-1,3)
        for layer in ('terrain','roads'):
            offset, count = t['ranges'].get(layer,(0,0))
            if not count:
                continue
            tri = xyz[faces[offset:offset+count]].astype(float)
            a, b, c = tri.transpose(1,0,2)
            bx, by, bz = (b-a).T
            cx, cy, cz = (c-a).T
            dx, dz = x-a[:,0], z-a[:,2]
            det = bz*cx-bx*cz
            denom = np.where(det>0,det,1)
            u, v = (dz*cx-dx*cz)/denom, (dx*bz-dz*bx)/denom
            heights = a[:,1]+u*by+v*cy
            mask = (det>0)&(u>=0)&(v>=0)&(u+v<=1)
            if mask.any():
                highest = max(highest, float(heights[mask].max()))
    assert math.isfinite(highest), (x,z)
    return round(highest,4)


def spawns(data,dest,grid):
    """Choose road and sidewalk midpoints. Resolve ground Y on the exported .col files."""
    result = []
    def closest(seq,x,z):
        def distance(row):
            (a,b),(c,d) = row['a'], row['b']
            return math.hypot((a+c)/2-x,(b+d)/2-z)
        return min(seq, key=distance)
    def save(key,layer,segment):
        (a,b),(c,d) = segment['a'], segment['b']
        x,z = round((a+c)/2,5),round((b+d)/2,5)
        result.append(dict(id=key, kind='drive' if layer=='lanes' else 'walk',
                           at=[x,z], y=support_height(dest,grid,x,z), yaw=round(math.atan2(c-a,d-b),7),
                           segment=segment['id']))
    for key,x,z,name,sign in [('central',1130,-866,'East Central Avenue',(-1,0)),
                              ('interstate',3257,-2192,'I-49 / US 71',(1,1)),
                              ('twining',-1046,5455,'Southwest Twining Road',(0,-1))]:
        def suitable(lane):
            (x1,z1),(x2,z2) = lane['a'], lane['b']
            return (data['roads'][lane['road']]['name']==name and lane['next'] and
                    math.hypot(x2-x1,z2-z1)>10 and (x2-x1)*sign[0]+(z2-z1)*sign[1]>0)
        save(key,'lanes',closest(filter(suitable,data['lanes']),x,z))
    for key,x,z in [('square',562,-900),('museum',1050,-2088),('lake',-312,1421),
                     ('center',-1043,3662),('memorial',2558,-1060)]:
        valid = (s for s in data['sidewalks'] if s['kind'] in ('walk','sidewalk') and
                 s['width']>=1.2 and math.dist(s['a'],s['b'])>4)
        save(key,'sidewalks',closest(valid,x,z))
    return result


def partition(data, grid):
    """Repeat seam features in intersected cells. Shared IDs deduplicate them."""
    ox,oz = grid['origin']
    size = grid['size']
    tiles = {(t['i'],t['j']):t for t in grid['tiles']}
    chunks = {k:{name:[] for name in LAYERS} for k in tiles}
    for name,items in data.items():
        for item in items:
            if name == 'doors':
                # The actor can be standing in the next tile while interacting.
                x, _, z = item['point']
                points = [[x-3.5,z-3.5], [x+3.5,z+3.5], *[[r[1],r[3]] for r in item['rooms']]]
            elif name == 'water':
                points = [p[::2] for p in item['top']]
            elif name == 'controls':
                points = [item['at']]
            else:
                points = [item['a'],item['b']]
                if name == 'lanes':
                    r = data['roads'][item['road']]
                    points += [r['a'],r['b']]
                if name == 'roads':
                    # Cover any offset lane in a neighbouring cell with its parent road.
                    points += [[item['a'][0]-item['width'],item['a'][1]-item['width']],
                               [item['a'][0]+item['width'],item['a'][1]+item['width']],
                               [item['b'][0]-item['width'],item['b'][1]-item['width']],
                               [item['b'][0]+item['width'],item['b'][1]+item['width']]]
            xs,zs = zip(*points)
            def cells(coords,origin):
                return range(math.floor((min(coords)-origin)/size),math.floor((max(coords)-origin)/size)+1)
            keys = [(i,j) for i in cells(xs,ox) for j in cells(zs,oz) if (i,j) in chunks]
            if not keys:
                # A padded canopy or city-limit fragment may be grouped with its neighbour.
                keys = [k for k,t in tiles.items() if t['bounds'][0] <= max(xs) and t['bounds'][3] >= min(xs)
                        and t['bounds'][2] <= max(zs) and t['bounds'][5] >= min(zs)]
                assert keys, (name,item)
            for key in keys:
                chunks[key][name].append(item)
    return chunks


def build(dest):
    grid = read(dest/'tiles.json')
    for path, expected in grid['inputs'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f'Rebuild tiles for updated {path}')
    data = graphs()
    data['water'] = water_volumes()
    entrances(data)
    starts = spawns(data,dest,grid)
    chunks = partition(data,grid)
    (dest/'navigation').mkdir(exist_ok=True)
    for tile in grid['tiles']:
        tile['data'] = 'navigation/'+tile['id']+'.json'
        rows = chunks[tile['i'],tile['j']]
        tile['sha256']['data'] = write(dest/tile['data'],dict(id=tile['id'],**rows))
        tile['bytes']['data'] = (dest/tile['data']).stat().st_size
    manifest = dict(schema='bentonville-stream/1', size=grid['size'], origin=grid['origin'],
                    coordinates=dict(unit='metre',axes=['east','up','south'],epsg=26915,
                                     utm=['391000 + x','4025000 - z','350 + y'],
                                     yaw='radians, +Z toward +X',horizontal=['x','z']),
                    collision='little endian u32 vertices, u32 triangles, f32 xyz[], u32 abc[]. ranges [first triangle, count].',
                    near='Full GLB + collision + data',far='Simplified GLB only',
                    navigation=dict(deduplicate='layer + id', roadNode='equal a/b XZ, oneWay from a to b',
                                    laneNode='next[] lists candidate outgoing lane IDs',
                                    sidewalkNode='equal a/b XZ, bidirectional',
                                    door='point exterior XYZ, trigger offset in metres, rooms[] = [template,x,y,z,yaw]',
                                    spawn='at XZ, y ground height, yaw facing, segment in lanes or sidewalks',
                                    water='top XYZ triangle extruded down by depth, interior when scoped to building'),
                    attribution=ODBL, guide='BTA6.md', loader='loader/BentonvilleStream.ts',
                    counts={name:len(rows) for name,rows in data.items()},
                    rooms=sum(len(row['rooms']) for row in data['doors']),
                    landmarks=[dict(id=row['id'], name=row['name'], point=row['point'])
                               for row in data['doors'] if 'name' in row],
                    spawns=starts, tiles=grid['tiles'])
    manifest['id'] = 'bta6-'+hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:20]
    write(dest/'manifest.json',manifest)
    (dest/'loader').mkdir(exist_ok=True)
    for p in Path('streaming').iterdir():
        if p.is_file() and not p.name.startswith('.'):
            shutil.copyfile(p,dest/'loader'/p.name)
    for p in ['docs/BTA6.md','CREDITS.md','SOURCES.md']:
        shutil.copyfile(p,dest/Path(p).name)
    print(manifest['id'], manifest['counts'], len(chunks), 'tiles',len(starts),'spawns')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--extract', action='store_true')
    cli.add_argument('--dest', type=Path, default=DEST)
    args = cli.parse_args()
    if args.extract:
        extract()
    else:
        build(args.dest)
