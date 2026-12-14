"""Assemble the complete Pass 6 city, retaining the Pass 5 package and checks."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import world_glb as w
from water_city import parse
from trimesh.exchange.gltf import validate

def adjust(g,parts,trim):
    # Faces refer to the source primitives, before the original tree draw nodes
    # were removed. Match original mesh names and verify every index stream.
    source,raw=parse((w.FILES/'Bentonville.glb').read_bytes())
    stream=bytearray()
    # Detailed campus meshes reuse some source names. Match the base
    # primitive by name, material and index stream before modifying it.
    by_name={}
    for node in g['nodes']:
        if 'mesh' in node:
            by_name.setdefault(node['name'],[]).append(g['meshes'][node['mesh']])
    def read(doc,buffers,i):
        a=doc['accessors'][i]
        v=doc['bufferViews'][a['bufferView']]
        dt=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']])
        n={'VEC3':3,'SCALAR':1}[a['type']]
        return np.ndarray((a['count'],n),dtype=dt,buffer=buffers[v['buffer']],offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                          strides=(v.get('byteStride',n*dt.itemsize),dt.itemsize))
    def fetch(t):
        n=source['nodes'][source['scenes'][0]['nodes'][t['node']]]
        old=source['meshes'][n['mesh']]['primitives'][t['prim']]
        found=[]
        for mesh in by_name[n['name']]:
            if t['prim']>=len(mesh['primitives']):continue
            p=mesh['primitives'][t['prim']]
            if g['materials'][p['material']]['name']!=source['materials'][old['material']]['name']:continue
            f=read(g,parts,p['indices'])
            if np.array_equal(f,read(source,[raw],old['indices'])):
                found.append((p,f.ravel()))
        assert len(found)==1,(n['name'],t['prim'])
        return found[0]
    def write(a,kind):
        is_index=kind=='SCALAR'
        values=a.astype('<u4' if is_index else '<f4',copy=False)
        g['bufferViews'].append(dict(buffer=len(parts),byteLength=values.nbytes,byteOffset=len(stream),
                                    target=34963 if is_index else 34962))
        stream.extend(values.tobytes())
        spec=dict(bufferView=len(g['bufferViews'])-1,count=len(a),type=kind,componentType=5125 if is_index else 5126)
        if kind=='VEC3':
            spec.update(min=values.min(0).tolist(),max=values.max(0).tolist())
        g['accessors'].append(spec)
        return len(g['accessors'])-1
    def position(p,xyz,road=False):
        att=p['attributes']
        att['POSITION']=write(xyz,'VEC3')
        if road and 'TEXCOORD_0' in att:
            material=g['materials'][p['material']]['name']
            uv=(xyz[:,[0,2]]+xyz[:,1:2]*np.array([.655,-.756],dtype='f'))/(8 if w.family(material)=='asphalt' else 3)
            att['TEXCOORD_0']=write(uv,'VEC2')
        for a in att.values():assert g['accessors'][a]['count']==len(xyz)
    for t in trim['patches']+json.loads((w.ROOT/'reports/treecuts6.json').read_bytes())['patches']:
        p,indices=fetch(t)
        assert len(indices)==t['count'] and g['materials'][p['material']]['name']==t['material']
        old=read(g,parts,p['attributes']['POSITION'])
        add=np.array(t['add'],dtype='<f4').reshape(-1,3)
        surviving=np.delete(indices.reshape(-1,3),t['drop'],axis=0)
        p['indices']=write(np.r_[surviving.ravel(),np.arange(len(add))+len(old)],'SCALAR')
        if len(add):position(p,np.vstack([old,add]),True)
    changes={}
    for t in trim.get('heights',[]):
        p,_=fetch(t)
        i=p['attributes']['POSITION']
        if i not in changes:changes[i]=read(g,parts,i).copy()
        changes[i][t['vertex'],1]=t['y']
    replacements={i:write(a,'VEC3') for i,a in changes.items()}
    for mesh in g['meshes']:
        for prim in mesh['primitives']:
            a=prim['attributes']
            if a['POSITION'] in replacements:a['POSITION']=replacements[a['POSITION']]
    g['buffers'].append(dict(uri='Thresholds.bin',byteLength=len(stream)))
    parts.append(stream)
    return stream

def make(check=False,packed=False):
    g=json.loads(w.MODEL.read_bytes())
    buffers=[(w.FILES/r['uri']).read_bytes() for r in g['buffers']]
    assert len(g['nodes'])==511
    trim=json.loads((w.ROOT/'reports/trim6.json').read_bytes())
    adjustments=adjust(g,buffers,trim)
    w.join(g,buffers,'Portals.glb')
    g['scenes'][0]['name']='Bentonville • Street entrances'
    records=g['nodes'][511]['extras']
    assert records['registry']==hashlib.sha256((w.ROOT/'reports/volume6.json').read_bytes()).hexdigest()
    assert records['added']==1955 and records['buildings']==19367
    validate(g)
    w.write(w.FILES/'Thresholds.bin',adjustments,check)
    w.write(w.FILES/'BentonvilleEntries.gltf',w.encode(g),check)
    if packed:
        path=w.ROOT/'packages/BentonvilleEntries.glb'
        path.parent.mkdir(exist_ok=True)
        payload=w.pack(g,buffers)
        w.write(path,payload,check)
        decoded,body=parse(path.read_bytes())
        assert len(decoded['buffers'])==1 and len(body)==decoded['buffers'][0]['byteLength']
    print('ENTRIES GLTF PASS',len(g['nodes']),'nodes,',len(g['images']),'embedded images and',len(trim['patches']),'road repairs')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--pack',action='store_true')
    args=parser.parse_args()
    make(args.check,args.pack)
