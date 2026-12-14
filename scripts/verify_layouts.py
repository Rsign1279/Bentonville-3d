"""Check the saved room rectangles independently against actual GLB roof edges.

Run node sandbox/shells.mjs first. Coordinates use local east X and south Z.
The test covers the full rotated floor plan of each room, including interior
holes and non-convex facades. It does not infer or verify a real floor plan.
"""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import shapely as sh

from interior_uses import validate as validate_uses


def read(path):
    return json.loads(Path(path).read_text())


def enclosures(shells):
    edges = np.array([edge[:4] for s in shells for edge in s['boundary']]).reshape(-1, 2, 2)
    assert np.isfinite(edges).all()
    ids = np.repeat(np.arange(len(shells)), [len(s['boundary']) for s in shells])
    segments = sh.multilinestrings(sh.linestrings(edges), indices=ids)
    # Build area from all rings together, preserving enclosed courtyards.
    # At BCC two wings share a slightly overlapping, nearly coincident edge.
    # All original edges including that seam are checked against rooms below.
    outlines = sh.build_area(segments)
    assert len(outlines) == len(shells)
    assert sh.is_valid(outlines).all() and (sh.get_type_id(outlines) == 3).all()
    assert sh.contains_properly(outlines, sh.points([s['start'] for s in shells])).all()
    missing = np.flatnonzero(~sh.equals(sh.boundary(outlines), segments))
    assert all(shells[i]['type'] == 'bcc_shell' for i in missing)
    errors = np.abs(sh.area(outlines) - np.array([s['area'] for s in shells]))
    assert errors.max() < .0003, (errors.argmax()+1, errors.max())
    holes = int(sh.get_num_interior_rings(outlines).sum())
    assert holes == 9, holes
    print(f'Polygonized {len(edges):,} GLB edges, {len(outlines):,} shells and {holes} courtyard holes')
    return outlines, segments


def rectangles(layouts):
    rooms = layouts['layout']
    types = layouts['types']
    sizes = layouts['sizes']
    assert set(types) == set(sizes) and len(types) == len(sizes)
    dims = np.array([sizes[k][:3] for k in types])
    assert dims.shape == (len(types), 3) and np.isfinite(dims).all() and (dims > 0).all()
    assert all(len(sizes[k])==4 and sizes[k][3] for k in types)
    rows = [r for group in rooms for r in group]
    assert len(rows) == layouts['total'] and all(rooms)
    assert all(len(row) == 5 and type(row[0]) is int and 0 <= row[0] < len(types) for row in rows)
    assert Counter(types[r[0]] for r in rows) == layouts['counts']
    assert set(layouts['counts']) == set(types)
    pos = np.asarray(rows, dtype=float)
    assert np.isfinite(pos).all()
    x, z, yaw, scale = pos[:,1:].T
    assert (scale > 0).all() and (scale <= 1).all()
    # Reconstruct room corners from the exported local transform, in float64.
    # Include the 30 mm wall beyond each nominal interior face. Using the
    # full 30 mm even on reduced-scale plans is conservative.
    dims2 = dims[pos[:,0].astype(int), :2] * scale[:,None] + .060
    half = dims2/2
    corners = half[:,None,:] * np.array([[-1,-1], [1,-1], [1,1], [-1,1]])
    u,v = corners.transpose(2,0,1)
    c,s = np.cos(yaw[:,None]),np.sin(yaw[:,None])
    axes = np.stack((u*c + v*s + x[:,None], v*c - u*s + z[:,None]), axis=-1)
    shapes = sh.polygons(axes)
    assert sh.is_valid(shapes).all()
    assert np.allclose(sh.area(shapes), dims2.prod(axis=1), rtol=1e-10, atol=1e-10)
    return shapes


def check():
    if not __debug__:
        raise RuntimeError('Enable assertions to run the layout audit')
    shells = read('.tmp/p2/shells.json')
    uses = read('reports/interior_uses.json')
    validate_uses(uses)
    payload = read('reports/interior_layouts.json')
    layout, types = payload['layout'], payload['types']
    assert len(shells) == len(layout) == len(uses['kinds'])
    assert [s['id'] for s in shells] == list(range(1, len(shells)+1))
    classrooms = {'classroom','hall','gym','cafeteria','stacks','office','lab'}
    wellness = {'welcome','pool','court','fitness','studio'}
    for slug, required in [('bhs',classrooms), ('west',classrooms), ('bcc',wellness)]:
        index = uses['heroes'][slug]-1
        assert len(layout[index]) == len(required)
        assert {types[r[0]] for r in layout[index]} == required, slug
    outlines, segments = enclosures(shells)
    rooms = rectangles(payload)
    owners = np.repeat(np.arange(len(shells)), list(map(len, layout)))
    # Require strict containment, not a centroid or four-corner sample. Testing
    # the edges separately also catches any room straddling the two BCC wings.
    sh.prepare(outlines)
    inside = sh.contains_properly(outlines[owners], rooms)
    gaps = sh.distance(segments[owners], rooms)
    failures = np.flatnonzero(~inside | (gaps <= 0))
    if len(failures):
        print('Containment failures by building', Counter(int(owners[i])+1 for i in failures).most_common(15))
    assert len(failures) == 0, len(failures)
    # Check all unordered pairs per shell, including one room enclosing another.
    offsets = np.cumsum([0]+list(map(len, layout)))
    pairs = [(a,b) for p,q in zip(offsets,offsets[1:]) for a,b in combinations(range(p,q),2)]
    a,b = np.asarray(pairs).T
    assert (owners[a]==owners[b]).all()
    separation = sh.distance(rooms[a], rooms[b])
    collisions = np.flatnonzero(separation <= 0)
    if len(collisions):
        print('Overlaps or contacts by building', Counter(int(owners[i])+1 for i in a[collisions]).most_common(15))
    assert len(collisions) == 0, len(collisions)
    print(f'Verified {len(rooms):,} rooms in {len(shells):,} shells and {len(pairs):,} room pairs')
    print(f'Minimum external or courtyard edge gap {gaps.min():.6f} m, minimum inter-room wall gap {separation.min():.6f} m')
    print('BHS and West each have all seven school room types and BCC has all five recreation room types')


if __name__ == '__main__':
    check()
