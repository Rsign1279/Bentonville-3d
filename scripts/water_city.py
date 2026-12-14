"""Assemble the closed city, surface film and creek GLBs without re-encoding their assets."""
from pathlib import Path
import struct,json,sys,hashlib
import trimesh

folder=Path('realtime')
output=folder/'BentonvilleWater.glb'


def parse(raw):
    magic,ver,size,n,kind=struct.unpack_from('<4sIII4s',raw)
    assert (magic,ver,size,kind)==(b'glTF',2,len(raw),b'JSON')
    doc=json.loads(raw[20:20+n])
    length,kind=struct.unpack_from('<I4s',raw,20+n)
    assert kind==b'BIN\0' and length==len(raw)-28-n
    assert length==doc['buffers'][0]['byteLength'] and len(doc['buffers'])==1
    return doc,raw[28+n:]


def assemble():
    original=(folder/'Bentonville.glb').read_bytes()
    assert hashlib.sha256(original).hexdigest()==json.loads(Path('reports/realtime.json').read_bytes())['readback']['sha256']
    city,binary=parse(original)
    for name,title,group in [('Creeks','Stream channels','water'),('aquatic/basins','Surface ripples','basins')]:
        doc,chunk=parse((folder/(name+'.glb')).read_bytes())
        assert not doc.get('images') and not doc.get('textures') and not doc.get('extensionsRequired')
        assert len(doc['meshes'])==1
        items=[item for item in doc['nodes'] if 'mesh' in item]
        assert len(items)==1 and {'matrix','translation','scale','rotation'}.isdisjoint(items[0])
        offsets={k:len(city[k]) for k in ['nodes','meshes','bufferViews','accessors','materials']}
        city['scenes'][0]['nodes'].append(offsets['nodes'])
        city['nodes'].append({'mesh':offsets['meshes'],'name':title,'extras':{'group':group,'source':name+'.glb'}})
        for view in doc['bufferViews']:
            view['byteOffset']=view.get('byteOffset',0)+len(binary)
        for data in doc['accessors']:
            assert 'sparse' not in data
            data['bufferView']+=offsets['bufferViews']
        for part in doc['meshes'][0]['primitives']:
            part['material']+=offsets['materials']
            part['indices']+=offsets['accessors']
            for k in part['attributes']:part['attributes'][k]+=offsets['accessors']
        for k in ['bufferViews','accessors','materials','meshes']:city[k].extend(doc[k])
        binary+=chunk
    city['buffers'][0]['byteLength']=len(binary)
    city['scenes'][0]['name']='Bentonville · mapped surface waters'
    meta=json.dumps(city,separators=(',',':'),ensure_ascii=False).encode()
    meta+=b' '*(-len(meta)%4)
    return struct.pack('<4sIII4s',b'glTF',2,len(meta)+len(binary)+28,len(meta),b'JSON')+meta+struct.pack('<I4s',len(binary),b'BIN\0')+binary


def verify():
    raw=output.read_bytes()
    assert raw==assemble() and len(raw)<100_000_000
    city,binary=parse(raw)
    trimesh.exchange.gltf.validate(city)
    assert len(city['nodes'])==len(city['meshes'])==330
    assert city['scenes'][0]['nodes']==list(range(330))
    for view in city['bufferViews']:
        assert view.get('byteOffset',0)+view['byteLength']<=len(binary)
    for part in city['meshes'][-2:]:
        for prim in part['primitives']:
            a,b=[city['accessors'][i] for i in [prim['indices'],prim['attributes']['POSITION']]]
            assert a['count']%3==0 and prim['material']<len(city['materials'])
            view=city['bufferViews'][a['bufferView']]
            fmt={5121:'B',5123:'H',5125:'I'}[a['componentType']]
            off=view['byteOffset']+a.get('byteOffset',0)
            assert max(memoryview(binary)[off:off+a['count']*struct.calcsize(fmt)].cast(fmt))<b['count']
    print('Verified 330-node combined water city',len(raw),'bytes',hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if '--check' not in sys.argv:output.write_bytes(assemble())
    verify()
