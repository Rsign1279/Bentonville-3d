"""Join the five Git LFS buffers into an optional, single-file local download."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from trimesh.exchange.gltf import validate
from water_city import parse

ROOT = Path(__file__).resolve().parents[1]
FILES = ROOT/'realtime'
RESULT = ROOT/'packages/BentonvilleCampuses.glb'


def combine():
    scene = (FILES/'BentonvilleCampuses.gltf').read_bytes()
    inventory = json.loads((ROOT/'reports/campuses.json').read_bytes())
    assert sha256(scene).hexdigest() == inventory['assembly']
    data = json.loads(scene)
    sources = ['BentonvilleWater.glb']+[f'campuses/{name}.glb' for name in inventory['sites']]
    assert [b['uri'] for b in data['buffers']] == sources
    offsets, payload = [], bytearray()
    for i, name in enumerate(sources):
        buf = (FILES/name).read_bytes()
        assert len(buf) == data['buffers'][i]['byteLength']
        if i:
            assert sha256(buf).hexdigest() == inventory['sites'][Path(name).stem]['sha256']
        doc, binary = parse(buf)
        assert len(binary)%4==0 and len(doc['meshes'])==(330 if i==0 else 1)
        # Strip each GLB's header and JSON before joining the binary chunks.
        offsets.append((len(payload), len(buf)-len(binary), len(binary)))
        payload.extend(binary)
    joined = deepcopy(data)
    for view in joined['bufferViews']:
        base, header, size = offsets[view['buffer']]
        pos = view['byteOffset']-header
        assert 0 <= pos <= size-view['byteLength']
        view.update(buffer=0,byteOffset=base+pos)
    joined['buffers'] = [{'byteLength':len(payload)}]
    validate(joined)
    assert len(joined['nodes'])==334 and not any('uri' in i for i in joined['images'])
    text=json.dumps(joined,separators=(',',':'),ensure_ascii=False).encode()
    text+=b' '*(-len(text)%4)
    prefix=struct.pack('<4sIII4s',b'glTF',2,len(text)+len(payload)+28,len(text),b'JSON')
    return prefix+text+struct.pack('<I4s',len(payload),b'BIN\0')+payload


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('--check',action='store_true',help='compare the existing local file without replacing it')
    args=cli.parse_args()
    blob=combine()
    if not args.check:
        RESULT.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=RESULT.parent) as tmp:
            part=Path(tmp)/RESULT.name
            part.write_bytes(blob)
            assert part.read_bytes()==blob
            part.replace(RESULT)
    assert RESULT.read_bytes()==blob
    doc,binary=parse(blob)
    assert len(doc['buffers'])==1 and len(binary)==doc['buffers'][0]['byteLength']
    print('PACKED CITY PASS',len(blob),'bytes,',len(doc['images']),'images, SHA-256',sha256(blob).hexdigest())


if __name__=='__main__':
    main()
