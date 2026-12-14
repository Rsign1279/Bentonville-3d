"""Compare all portal model triangles to the corresponding streamed geometry."""
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT/'.tmp/p6/export'
GROUPS = {'new_shells', 'frontages', 'landings'}


def triangles(path, groups=None):
    # Independent readback. Neither exporter is invoked by this test.
    with path.open('rb') as f:
        magic, version, size, length, kind = struct.unpack('<4sIII4s', f.read(20))
        assert (magic, version, size, kind) == (b'glTF', 2, path.stat().st_size, b'JSON')
        doc = json.loads(f.read(length))
        length, kind = struct.unpack('<I4s', f.read(8))
        data = f.read()
        assert kind == b'BIN\0' and len(data) == length

    def read(index):
        a = doc['accessors'][index]
        v = doc['bufferViews'][a['bufferView']]
        dtype = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']]
        width = {'VEC3': 3, 'SCALAR': 1}[a['type']]
        step = width*np.dtype(dtype).itemsize
        assert v.get('byteStride', step) == step
        offset = v.get('byteOffset', 0)+a.get('byteOffset', 0)
        return np.frombuffer(data, dtype, count=a['count']*width, offset=offset)

    for n in doc['nodes']:
        if 'mesh' not in n or (groups and n['extras']['group'] not in groups):
            continue
        assert not any(k in n for k in ('matrix', 'rotation', 'scale', 'translation'))
        for p in doc['meshes'][n['mesh']]['primitives']:
            pos = read(p['attributes']['POSITION']).reshape(-1, 3)
            index = read(p['indices']).reshape(-1, 3)
            # Sort 36-byte triangle records, preserving winding and multiplicity.
            yield pos[index].reshape(-1, 9).copy().view('V36').ravel()


def main():
    grid = json.loads((EXPORT/'tiles.json').read_bytes())
    portal = np.sort(np.concatenate(list(triangles(ROOT/'realtime/Portals.glb'))))
    tiled = np.sort(np.concatenate([x for tile in grid['tiles']
                                    for x in triangles(EXPORT/tile['near'], GROUPS)]))
    assert len(tiled) == sum(grid['nearLayers'][key] for key in GROUPS)
    np.testing.assert_array_equal(portal, tiled)
    print('PORTAL TILES PASS', len(tiled), 'triangles', sha256(tiled.tobytes()).hexdigest())


if __name__ == '__main__':
    main()
