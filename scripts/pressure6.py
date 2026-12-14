"""Plan intersections from the delivered road triangles and tree instances."""
import json
import struct
from pathlib import Path

import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[1]


def glb(repairs=False, landscaping=False, landmark=False, ravine=False):
    """Read raw, untransformed GLB arrays. Reject changed layouts."""
    with (ROOT / 'realtime/Bentonville.glb').open('rb') as f:
        magic, version, _, length, kind = struct.unpack('<4sIII4s', f.read(20))
        assert (magic, version, kind) == (b'glTF', 2, b'JSON')
        data = json.loads(f.read(length))
        size, kind = struct.unpack('<I4s', f.read(8))
        assert kind == b'BIN\0'
        binary = f.read(size)
    assert set(data['scenes'][0]['nodes']) == set(range(len(data['nodes'])))

    def accessor(i):
        a = data['accessors'][i]
        b = data['bufferViews'][a['bufferView']]
        assert not b.get('byteStride') and not b['buffer']
        dtype = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']]
        n = {'VEC3': 3, 'SCALAR': 1}[a['type']]
        offset = b['byteOffset'] + a.get('byteOffset', 0)
        return np.frombuffer(binary, dtype, count=n*a['count'], offset=offset).reshape(-1, n)

    for ni, node in enumerate(data['nodes']):
        assert not any(node.get(k) for k in ('matrix', 'scale', 'rotation', 'translation'))
        mats = data['meshes'][node['mesh']]['primitives']
        group = node.get('extras', {}).get('group')
        if ravine:
            if group == 'terrain':
                for prim in mats:
                    xyz = accessor(prim['attributes']['POSITION']).astype(float)
                    tri = xyz[accessor(prim['indices']).reshape(-1, 3)]
                    up = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])[:, 1] > 0
                    if np.any(up):
                        yield tri[up]
            continue
        if landmark:
            if node['name'] == 'Crystal Bridges':
                for pi, prim in enumerate(mats):
                    xyz = accessor(prim['attributes']['POSITION']).astype(float)
                    f = accessor(prim['indices']).reshape(-1, 3)
                    yield ni, pi, xyz, f
            continue
        if landscaping:
            if group == 'bcc_site':
                for pi, prim in enumerate(mats):
                    name = data['materials'][prim['material']]['name']
                    if name not in ('Bark', 'Shade green', 'Leaf green', 'Tip green'):
                        continue
                    xyz = accessor(prim['attributes']['POSITION']).astype(float)
                    f = accessor(prim['indices']).reshape(-1, 3)
                    yield ni, pi, name, xyz, f
            continue
        if repairs:
            if group == 'buildings':
                points = accessor(mats[0]['attributes']['POSITION'])
                assert all(m['attributes']['POSITION'] == mats[0]['attributes']['POSITION'] for m in mats)
                yield ni, points.astype(float), [accessor(m['indices']).reshape(-1, 3) for m in mats]
            continue
        if group == 'trees':
            attrs = node['extensions']['EXT_mesh_gpu_instancing']['attributes']
            assert set(attrs) == {'TRANSLATION', 'SCALE'}
            pos = accessor(attrs['TRANSLATION']).astype(float)
            scale = accessor(attrs['SCALE']).astype(float)
            assert np.all(scale[:, 0] == scale[:, 2])
            bark = next(m for m in mats if data['materials'][m['material']]['name'] == 'Bark')
            pts = accessor(bark['attributes']['POSITION'])[accessor(bark['indices']).ravel()]
            radius = np.linalg.norm(pts[:, [0, 2]], axis=1).max()
            leaves = next(m for m in mats if m != bark)
            tri = accessor(leaves['attributes']['POSITION'])[accessor(leaves['indices']).reshape(-1, 3)]
            crown = sh.union_all(sh.polygons(tri[:, :, [0, 2]]))
            yield 'trees', (pos[:, [0, 2]], scale[:, 0], radius, crown)
        for pi, prim in enumerate(mats):
            material = data['materials'][prim['material']]['name']
            if group == 'bcc_site' and material == 'Bark':
                xyz = accessor(prim['attributes']['POSITION']).astype(float)
                yield 'siteTrees', (ni, pi, xyz[accessor(prim['indices']).reshape(-1, 3)])
            if group not in ('paving', 'clarendon_roads'):
                continue
            if material not in ('Street pavement', 'Clarendon access paving', 'Clarendon driveway apron',
                                'Walk and sidewalk', 'Natural trail', 'Bicycle path', 'Clarendon sidewalk'):
                continue
            assert list(prim['attributes']) == ['POSITION']
            pts = accessor(prim['attributes']['POSITION']).astype(float)
            tri = pts[accessor(prim['indices']).reshape(-1, 3)]
            assert (np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])[:, 1] > 0).all()
            yield dict(node=ni, prim=pi, material=material, count=3*len(tri)), tri


def suppressions(sites):
    """Remove complete trunk/crown assemblies only in the derived view."""
    from collections import defaultdict
    counts = {'Bark': 24, 'Shade green': 80, 'Leaf green': 160, 'Tip green': 80}
    selected = [2500, 2501, 2509]
    all_ids = json.loads((ROOT / 'reports/bcc_site.json').read_bytes())['tree_object_ids']
    inventory = defaultdict(int)
    patches = []
    centres = {}
    footprint = sites[18953-1]
    assert footprint['key'] == 'AGIO1575833'
    shell = sh.Polygon(footprint['rings'][0], footprint['rings'][1:])
    for n, pi, name, xyz, f in glb(landscaping=True):
        stride = counts[name]
        assert len(f) % stride == 0
        count = len(f)//stride
        if name == 'Bark':
            stems = xyz[f.reshape(-1, stride, 3)].mean(axis=(1, 2))
        start = inventory[name]
        inventory[name] += count
        drop = []
        for j, ident in enumerate(all_ids[start:start+count]):
            if ident not in selected:
                continue
            ix = np.arange(j*stride, (j+1)*stride)
            block = f[ix]
            # All lobes and trunks are separate closed indexed solids.
            edges = np.concatenate((block[:, :2], block[:, 1:], block[:, [2, 0]]))
            _, mult = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
            assert np.all(mult == 2)
            p = xyz[block]
            mid = p.mean(axis=(0, 1))
            if name == 'Bark':
                assert sh.contains_xy(shell, mid[0], mid[2])
                centres[ident] = mid
            else:
                # Each icosphere contributes exactly 80 faces. Verify both
                # Leaf green lobes independently against the trunk centre.
                for lobe in p.reshape(-1, 80, 3, 3):
                    m = lobe.mean(axis=(0, 1))
                    assert m[1] > centres[ident][1]
                    distance = np.linalg.norm((stems-m)[:, [0, 2]], axis=1)
                    assert np.argmin(distance) == j
                    if name == 'Tip green':
                        assert distance[j] < .05
            drop.extend(ix.tolist())
        if drop:
            assert len(np.intersect1d(f[drop], np.delete(f, drop, axis=0))) == 0
            patches.append(dict(node=n, prim=pi, material=name, count=3*len(f), drop=drop, add=[]))
    assert set(inventory.values()) == {len(all_ids)}
    assert len(patches) == 4 and len(centres) == 3
    return dict(site=18953, municipalTreeIDs=selected, patches=patches)


def landings(sites):
    """Two short illustrative entrance slabs on the draped terrain."""
    from ground import ground
    from limits import ORIGIN

    result = []
    for key, half, stations in [
        (19313, .60, [(.008, .11), (1.82, .11), (2.66, .025)]),
        (8574, .91, [(.008, .184), (5.4, .184), (6.65, .026)]),
    ]:
        site = sites[key-1]
        x, _, z = site['door']
        nx, nz = site['normal']
        vertices, indices = [], [0, 1, 3, 0, 3, 2]
        for i, (d, rise) in enumerate(stations):
            for a in [-half, half]:
                u, v = x+nx*d+nz*a, z+nz*d-nx*a
                y = float(ground(u+ORIGIN[0], ORIGIN[1]-v, 32)-ORIGIN[2])
                vertices.extend([u, y+rise, v, u, y-.085, v])
            if i:
                # Ring order: top-left, bottom-left, bottom-right, top-right
                for a, b in [(0, 1), (1, 3), (3, 2), (2, 0)]:
                    j, k = (i-1)*4+a, (i-1)*4+b
                    indices.extend([k, j, j+4, k, j+4, k+4])
        n = len(vertices)//3-4
        indices.extend([n+3, n+1, n, n+2, n+3, n])
        xyz = np.array(vertices).reshape(-1, 3)
        # Orient the continuous shell outward regardless of site bearing.
        a, b, c = (xyz-xyz[0])[np.array(indices).reshape(-1, 3)].transpose(1, 0, 2)
        if (a*np.cross(b, c)).sum() < 0:
            indices.reverse()
        result.append(dict(id=key, name=f'Entrance landing {key}', position=vertices, index=indices))
    return result


def fit_ravine(site):
    """Raise only the low roof and its matching wall vertices in the ravine."""
    from ground import ground
    from limits import ORIGIN

    assert site['id'] == 16 and site['key'] == 'r8240824'
    meshes = list(glb(landmark=True))
    assert len(meshes) == 4
    # Weld the material seams by exact XYZ. The base has a separate
    # vertex set, even where its horizontal position matches the roof.
    raw = np.vstack([p for _, _, p, _ in meshes])
    points, inv = np.unique(raw, axis=0, return_inverse=True)
    inv = inv.ravel()
    parts = np.split(inv, np.cumsum([len(p) for _, _, p, _ in meshes])[:-1])
    f = np.vstack([key[tri] for key, (_, _, p, tri) in zip(parts, meshes)])
    roof = f[(points[f, 1] > site['base']+.01).all(axis=1)]
    a, b = np.unique(np.sort(np.column_stack((roof.ravel(), roof[:, [1, 2, 0]].ravel())), axis=1), axis=0).T
    count = np.ceil(np.linalg.norm(points[a][:, [0, 2]]-points[b][:, [0, 2]], axis=1)*20).astype(int)+1
    count = np.maximum(2, count)
    t = (np.arange(count.sum()) - np.repeat(count.cumsum()-count, count))/np.repeat(count-1, count)
    i, j = np.repeat(a, count), np.repeat(b, count)
    x, y, z = (points[i]+(points[j]-points[i])*t[:, None]).T
    g = ground(x+ORIGIN[0], ORIGIN[1]-z, 32)-ORIGIN[2]
    deficit = g-y
    # 12 cm is the minimum terrain clearance. At near-buried edges give
    # the walking capsule a full-height side contact above its foot arc.
    delta = np.zeros(len(points))
    pos = np.flatnonzero(deficit > -.125)
    # Only displace nearby low vertices. A long triangle may have a high
    # ridge well away from the measured conflict at its other end.
    ix, jx, u = i[pos], j[pos], t[pos]
    local = points[:, 1] - (ground(points[:, 0]+ORIGIN[0], ORIGIN[1]-points[:, 2], 32)-ORIGIN[2])
    a, b = (1-u)*(local[ix] < .75), u*(local[jx] < .75)
    weight = a*(1-u)+b*u
    assert np.all(weight > 0)
    shift = (deficit[pos]+.50)/weight
    np.maximum.at(delta, ix, a*shift)
    np.maximum.at(delta, jx, b*shift)
    adjusted = (points[:, 1]+delta).astype('f')
    assert np.min(y-g+delta[i]*(1-t)+delta[j]*t) >= .12
    assert np.max(adjusted) <= site['top']+.001
    patches = []
    for key, (n, pi, p, faces) in zip(parts, meshes):
        changed = np.flatnonzero(delta[key] > 0)
        if len(changed):
            patches.append(dict(id=site['id'], node=n, prim=pi, vertex=changed.tolist(),
                                y=adjusted[key[changed]].tolist(),
                                affectedFaces=int(np.any(delta[key[faces]] > 0, axis=1).sum())))
    assert not np.any(delta[parts[0]])
    # The original outer wall metadata uses four-decimal XY round trips.
    labels = {}
    for k in parts[-1]:
        if points[k, 1] > site['base']+.01:
            labels[round(float(points[k, 0]), 4), round(float(points[k, 2]), 4)] = k
    wall = [labels[tuple(p)] for p in site['rings'][0]]
    assert np.max(abs(points[wall, 1]-site['edgeY'])) < .0002
    profile = dict(id=site['id'], base=site['base'], top=site['top'], edgeY=adjusted[wall].tolist())
    return patches, profile


def adjustments(sites, polys):
    """Fit the affected eave and footing spans to the rendered 32 m lattice."""
    from ground import ground
    from limits import ORIGIN

    # These are the non-landmark exceptions from the raw GLB wall walk.
    fixes = {753, 2863, 7669, 4400, 6248, 11441, 13413}
    results, profiles = [], []
    for n, points, groups in glb(repairs=True):
        for key in sorted(fixes):
            site = sites[key-1]
            x, z = site['rings'][0][0]
            if not np.any(np.hypot(points[:, 0]-x, points[:, 2]-z) < .0001):
                continue
            picked = sh.contains_xy(polys[key-1].buffer(.0001), points[:, 0], points[:, 2])
            # The selected vertices must be complete, isolated components.
            faces = np.vstack(groups)
            assert np.all(picked[faces].all(axis=1) == picked[faces].any(axis=1))
            y = points[:, 1].copy()
            low = y[picked].min()
            floor = y == low
            q = points[:, [0, 2]]
            part = faces[picked[faces[:, 0]]]
            # Bottoms and roofs on these extrusions share an XY edge.
            for upper in (False, True):
                cap = part[(floor[part] != upper).all(axis=1)]
                a, b = cap.ravel(), cap[:, [1, 2, 0]].ravel()
                count = np.ceil(np.linalg.norm(q[a]-q[b], axis=1)*20).astype(int)+1
                t = np.concatenate([np.linspace(0, 1, n) for n in count])
                i, j = np.repeat(a, count), np.repeat(b, count)
                x, z = (q[i]+(q[j]-q[i])*t[:, None]).T
                g = ground(x+ORIGIN[0], ORIGIN[1]-z, 32)-ORIGIN[2]
                h = y[i]+(y[j]-y[i])*t
                direction = 1 if upper else -1
                diff = (g-h)*direction
                # Keep grade crossings closed. Preserve all unaffected
                # vertices and never move an original point horizontally.
                delta = np.zeros(len(points))
                for v in i, j:
                    np.maximum.at(delta, v, np.where(diff > 0, diff+.12, 0.))
                y += direction*delta
            edits = np.flatnonzero(y != points[:, 1])
            assert len(edits)
            for prim, group in enumerate(groups):
                v = np.intersect1d(group, edits)
                if len(v):
                    results.append(dict(id=key, node=n, prim=prim, vertex=v.tolist(), y=y[v].astype('f').tolist()))
            ring = np.array(site['rings'][0])
            labels = np.flatnonzero(picked & ~floor)
            ids = labels[np.argmin(np.linalg.norm(q[labels]-ring[:, None, :], axis=2), axis=1)]
            assert np.linalg.norm(q[ids]-ring, axis=1).max() < .0001
            profiles.append(dict(id=key, base=y[picked].min(), top=y[picked].max(), edgeY=y[ids].tolist()))
    assert {p['id'] for p in profiles} == fixes
    patches, profile = fit_ravine(sites[15])
    return results+patches, profiles+[profile]


def patches(faces, xyz, extended):
    # Triangulate the complement of each building in the source triangle.
    # 2 mm clearance absorbs possible float32 rounding out at the city limits.
    i, j = extended.query(faces, predicate='intersects')
    if not len(i):
        return [], []
    order = np.argsort(i)
    i, j = i[order], j[order]
    drop, start, cnt = np.unique(i, return_index=True, return_counts=True)
    masks = extended.geometries[j[start]]
    for k in np.where(cnt > 1)[0]:
        masks[k] = sh.union_all(extended.geometries[j[start[k]:start[k]+cnt[k]]])
    remainder = sh.difference(faces[drop], masks)
    fragments, parent = sh.get_parts(sh.constrained_delaunay_triangles(remainder), return_index=True)
    assert np.allclose(np.bincount(parent, weights=sh.area(fragments), minlength=len(drop)),
                       sh.area(remainder), rtol=1e-7, atol=1e-8)
    new = sh.get_coordinates(fragments).reshape(-1, 4, 2)[:, :3]
    # The published street triangles follow the terrain. Recover elevation
    # by barycentric interpolation on each original plane, preserving slopes.
    original = xyz[drop[parent]]
    xz = original[:, :, [0, 2]]
    uv = (new-xz[:, :1]) @ np.linalg.inv(xz[:, 1:]-xz[:, :1])
    y = original[:, :1, 1:2] + uv @ (original[:, 1:, 1:2]-original[:, :1, 1:2])
    out = np.concatenate([new[:, :, :1], y, new[:, :, 1:]], axis=2).astype('f').astype(float)
    cross = np.cross(out[:, 1]-out[:, 0], out[:, 2]-out[:, 0])[:, 1]
    out[cross < 0] = out[cross < 0, ::-1]
    return drop.tolist(), np.round(out[cross != 0], 7).ravel().tolist()


def check_ravine(plan):
    """Check every roof/terrain intersection vertex over the museum."""
    meshes = list(glb(landmark=True))
    vertices = np.vstack([p for _, _, p, _ in meshes])
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    terrain = np.vstack(list(glb(ravine=True)))
    keep = np.all((terrain.max(axis=1) >= lo)[:, [0, 2]] & (terrain.min(axis=1) <= hi)[:, [0, 2]], axis=1)
    terrain = terrain[keep]
    grid = sh.STRtree(sh.polygons(terrain[:, :, [0, 2]]))
    fitted, offsets, materials = [], [], []
    for node, prim, xyz, faces in meshes:
        offset = sum(map(len, fitted))
        position = xyz.copy()
        for patch in plan['heights']:
            if (patch['node'], patch['prim']) == (node, prim):
                position[patch['vertex'], 1] = patch['y']
                assert np.count_nonzero(position[:, 1] != xyz[:, 1]) == len(patch['vertex'])
                materials.append(dict(primitive=prim, vertices=len(patch['vertex']),
                                      triangles=patch['affectedFaces']))
        fitted.append(position)
        offsets.append(faces.astype('i8')+offset)
    adjusted = np.vstack(fitted)
    # Independently weld across all material boundaries to check that roof,
    # foundation and walls still have reverse-oriented edge partners.
    _, inverse = np.unique(adjusted, axis=0, return_inverse=True)
    f = np.vstack(offsets)
    welded = inverse.ravel()[f]
    a, b = welded.ravel(), welded[:, [1, 2, 0]].ravel()
    assert np.array_equal(np.sort(a*len(vertices)+b), np.sort(b*len(vertices)+a))
    assert np.all(adjusted[:, 1] >= vertices[:, 1])
    assert np.array_equal(adjusted.max(axis=0), vertices.max(axis=0))
    assert np.array_equal(adjusted.min(axis=0), vertices.min(axis=0))
    v = adjusted[f]
    up = np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0])[:, 1] > 0
    roof = sh.polygons(v[up][:, :, [0, 2]])
    i, j = grid.query(roof, predicate='intersects')
    overlap = sh.intersection(roof[i], grid.geometries[j])
    assert np.isclose(sh.area(overlap).sum(), sh.area(roof).sum(), atol=1e-7, rtol=1e-10)
    xy, owner = sh.get_coordinates(overlap, return_index=True)
    # Within an intersection polygon both heights are linear. Their
    # greatest and least differences occur at polygon vertices.
    def elevation(tri):
        e = tri[:, 1:] - tri[:, :1]
        basis = e[:, :, [0, 2]].transpose(0, 2, 1)
        uv = np.linalg.solve(basis, (xy-tri[:, 0][:, [0, 2]])[:, :, None])
        return tri[:, 0, 1] + np.sum(uv[:, :, 0]*e[:, :, 1], axis=1)
    ground = elevation(terrain[j[owner]])
    before = elevation(vertices[f[up]][i[owner]]) - ground
    after = elevation(adjusted[f[up]][i[owner]]) - ground
    assert before.min() < 0 and after.min() >= .12
    return dict(site=16, node=meshes[0][0], materials=materials, roofTriangles=len(roof),
                samples=len(xy), minOriginal=before.min(), minAdjusted=after.min(),
                maxLift=(adjusted[:, 1]-vertices[:, 1]).max(), unchangedPeak=vertices[:, 1].max())


def audit(sites, write=False):
    polys = np.array([sh.Polygon(s['rings'][0], s['rings'][1:]) for s in sites])
    assert np.all(sh.is_valid(polys)), np.where(~sh.is_valid(polys))
    index = sh.STRtree(polys)
    target = ROOT / 'reports/trim6.json'
    if write:
        extended = sh.STRtree(sh.buffer(polys, .002, join_style='mitre'))
        heights, profiles = adjustments(sites, polys)
        plan = dict(patches=[], heights=heights, profiles=profiles, landings=landings(sites))
    else:
        plan = json.loads(target.read_bytes())
    areas = {name: np.zeros(len(polys)) for name in ('roadAreaRaw', 'roadArea', 'pathAreaRaw', 'pathArea')}
    tree_hits, tree_centres = [], []
    nroad = ntrees = npath = bark_faces = retained = 0
    cuts = json.loads((ROOT / 'reports/treecuts6.json').read_bytes())
    assert cuts == suppressions(sites)
    before = set()
    crown_sites, crown_instances, site_tree_hits = set(), set(), set()
    for deck in plan['landings']:
        v = np.array(deck['position'], 'f').astype(float).reshape(-1, 3)
        triangles = v[np.array(deck['index']).reshape(-1, 3)]
        i, j, k = triangles.transpose(1, 0, 2)
        assert np.sum((i-i[0])*np.cross(j-i[0], k-i[0])) > 0
        walk = sh.polygons(triangles[np.cross(j-i, k-i)[:, 1] > 0][:, :, [0, 2]])
        assert len(walk) == 4 and not index.query(walk, predicate='intersects').size
    for source, part in glb():
        if source == 'siteTrees':
            n, pi, part = part
            bark_faces += len(part)
            # Include vertical bark faces, seen in plan as line segments.
            bark = sh.convex_hull(sh.multipoints(part[:, :, [0, 2]]))
            _, b = index.query(bark, predicate='intersects')
            before.update(b.tolist())
            for patch in cuts['patches']:
                if patch['node'] == n and patch['prim'] == pi:
                    assert patch['material'] == 'Bark' and patch['count'] == 3*len(part)
                    bark = np.delete(bark, patch['drop'])
            retained += len(bark)
            _, b = index.query(bark, predicate='intersects')
            site_tree_hits.update(b.tolist())
            continue
        if source == 'trees':
            positions, scale, radius, crown = part
            pts = sh.points(positions)
            i, j = index.query(pts, predicate='dwithin', distance=scale*radius)
            d = sh.distance(pts[i], polys[j])
            tree_hits.extend((int(b)+1, ntrees+int(k)) for b, k in zip(j, i))
            tree_centres.extend((int(b)+1, ntrees+int(k)) for b, k in zip(j[d == 0], i[d == 0]))
            # Actual source crown projections, not a radial approximation.
            # Overhang cannot establish vertical contact or a trunk clash.
            r = np.linalg.norm(sh.get_coordinates(crown), axis=1).max()
            i, j = index.query(pts, predicate='dwithin', distance=scale*r)
            for k, b in zip(i, j):
                projected = sh.transform(crown, lambda xy: xy*scale[k]+positions[k])
                if projected.intersects(polys[b]):
                    crown_sites.add(int(b)+1)
                    crown_instances.add(ntrees+int(k))
            ntrees += len(pts)
            continue
        road = source['material'] in ('Street pavement', 'Clarendon access paving', 'Clarendon driveway apron')
        if road:
            nroad += len(part)
        else:
            npath += len(part)
        dest = 'roadArea' if road else 'pathArea'
        faces = sh.polygons(part[:, :, [0, 2]])
        if write:
            drop, add = patches(faces, part, extended)
            if drop:
                plan['patches'].append(dict(source, drop=drop, add=add))
        patch = next((p for p in plan['patches'] if (p['node'], p['prim']) == (source['node'], source['prim'])), None)
        used = np.ones(len(faces), bool)
        i, j = index.query(faces, predicate='intersects')
        size = sh.area(sh.intersection(faces[i], polys[j]))
        np.add.at(areas[dest+'Raw'], j, size)
        if patch:
            assert source.items() <= patch.items()
            used[patch['drop']] = False
            xyz = np.array(patch['add'], 'f').astype(float).reshape(-1, 3, 3)
            assert np.all(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])[:, 1] > 0)
            fill = sh.polygons(xyz[:, :, [0, 2]])
            a, b = index.query(fill, predicate='intersects')
            np.add.at(areas[dest], b, sh.area(sh.intersection(fill[a], polys[b])))
        np.add.at(areas[dest], j[used[i]], size[used[i]])
    assert ntrees == 115000 and nroad > 200000
    i, j = index.query(polys, predicate='intersects')
    i, j = i[i < j], j[i < j]
    overlaps = sh.area(sh.intersection(polys[i], polys[j]))
    if write:
        target.write_text(json.dumps(plan, separators=(',', ':'))+'\n')
    return dict(museumTerrain=check_ravine(plan), roadTriangles=nroad, pathTriangles=npath, trees=ntrees,
                **{k: {int(i)+1: v for i, v in enumerate(vals) if v > 0} for k, vals in areas.items()},
                treeCentres=tree_centres, barkEnvelopes=tree_hits,
                siteBarkTriangles=bark_faces, siteBarkRemaining=retained,
                municipalTreeIDsSuppressed=cuts['municipalTreeIDs'],
                siteTreeHitsRaw=sorted(k+1 for k in before), siteTreeHits=sorted(k+1 for k in site_tree_hits),
                crownOverhangSites=sorted(crown_sites), crownOverhangTrees=len(crown_instances),
                pairs=[(int(a)+1, int(b)+1, ar) for a, b, ar in zip(i, j, overlaps) if ar > 0])


if __name__ == '__main__':
    import sys
    sites = json.loads((ROOT / 'reports/volume6.json').read_bytes())['buildings']
    if '--trees' in sys.argv or '--build' in sys.argv:
        cut = suppressions(sites)
        (ROOT / 'reports/treecuts6.json').write_text(json.dumps(cut, separators=(',', ':'))+'\n')
    if '--trees' not in sys.argv:
        print(json.dumps(audit(sites, '--build' in sys.argv)))
