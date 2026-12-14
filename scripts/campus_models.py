"""Export registered architectural studies and a multi-buffer city at native scale."""
from pathlib import Path
import hashlib,json,struct,sys,importlib
from io import BytesIO
import numpy as np
from PIL import Image
from trimesh.exchange.gltf import validate
from landmark4.form import Model
from landmark4.finish import maps,attributes
from realtime_check import topology
from water_city import parse

SITES={'crystal':(16,'Crystal Bridges'), 'bcc':(17339,'Bentonville Community Center'),
       'bhs':(10,'Bentonville High School'), 'west':(17412,'Bentonville West High School')}
ASPECT=[1.5,1.5,1366/768,1366/768,1823/1367,864/648,2048/926]
FOLDER=Path('realtime/campuses')
REPORT=Path('reports/campuses.json')
def digest(data):return hashlib.sha256(data).hexdigest()
def pack(d):return json.dumps(d,ensure_ascii=False,separators=(',',':')).encode()
def glb(model,key):
    ident,title=SITES[key]
    doc={'asset':{'generator':'Bentonville Replica · Architectural studies','version':'2.0'},
         'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':title,'mesh':0,
            'extras':dict(group='campus',site=key,building=ident)}],
         'meshes':[{'name':title,'primitives':[]}],
         'accessors':[],'bufferViews':[],'materials':[],'textures':[],'images':[]}
    data=bytearray()
    def view(blob):
        idx=len(doc['bufferViews'])
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(blob)))
        data.extend(blob)
        data.extend(b'\0'*(-len(data)%4))
        return idx
    def add(a,kind,unit=5126):
        i=len(doc['accessors'])
        acc=dict(bufferView=view(a.tobytes()),componentType=unit,count=len(a),type=kind)
        if kind!='SCALAR':
            acc.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
        doc['accessors'].append(acc)
        return i
    textures={}
    def tex(pattern,channel):
        tag=(pattern,channel)
        if tag not in textures:
            i=len(doc['textures'])
            doc['textures'].append({'source':i})
            doc['images'].append(dict(name=f'{pattern} {channel}',mimeType='image/jpeg',bufferView=view(maps(pattern)[channel])))
            textures[tag]=i
        return dict(index=textures[tag])
    summary=dict(solids=0,triangles=0,materials=0,glow=0,details={})
    for name,v,f in model.batches():
        try:n=topology(v,f)
        except AssertionError:
            print('Topology error',key,name)
            for j,(sv,sf) in enumerate(model.parts[name]):
                try:topology(sv.astype('f'),sf)
                except Exception:
                    print('part',j,sv.min(axis=0),sv.max(axis=0))
                    raise
            raise
        info=model.materials[name]
        pattern=info['pattern']
        rgb=np.array(list(bytes.fromhex(info['color'])))/255
        color=np.minimum(1,np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)*(1.32 if pattern else 1.))
        pbr=dict(baseColorFactor=[*color,1.0],roughnessFactor=info['rough'],metallicFactor=info['metal'])
        mat=dict(name=key+' · '+name,pbrMetallicRoughness=pbr,extras=dict(**info,site=key))
        if info['glow']>0:
            mat['emissiveFactor']=(np.array([1.,.545,.196])*min(1,info['glow']*.30)).tolist()
            summary['glow']+=1
        if pattern:
            pbr['baseColorTexture']=tex(pattern,0)
            mat['normalTexture']=dict(**tex(pattern,1),scale=.60)
        doc['materials'].append(mat)
        a,remap=attributes(v,f,pattern)
        def y_up(p):return (p[:,[0,2,1]]*[1,1,-1]).astype('<f4')
        attrs={'POSITION':add(y_up(a[:,:3]),'VEC3'),'NORMAL':add(y_up(a[:,3:6]),'VEC3')}
        if pattern:attrs['TEXCOORD_0']=add(a[:,6:8],'VEC2')
        doc['meshes'][0]['primitives'].append(dict(attributes=attrs,indices=add(remap,'SCALAR',5123 if remap.itemsize==2 else 5125),
            material=summary['materials']))
        summary['details'][name]=[n,len(f)]
        summary['solids']+=n
        summary['triangles']+=len(f)
        summary['materials']+=1
    if not textures:del doc['images'],doc['textures']
    doc['buffers']=[{'byteLength':len(data)}]
    validate(doc)
    meta=pack(doc)
    meta+=b' '*(-len(meta)%4)
    raw=struct.pack('<4sIII4s',b'glTF',2,len(meta)+len(data)+28,len(meta),b'JSON')+meta+struct.pack('<I4s',len(data),b'BIN\0')+data
    return raw,dict(**summary,bytes=len(raw),sha256=digest(raw),building=ident,title=title)

def make(key,pitch=32):
    module=importlib.import_module('landmark4.'+key)
    model=Model(pitch)
    module.build(model)
    raw,summary=glb(model,key)
    if pitch==8:
        # The Blender importer can weld chart seams using source indices,
        # keeping adjacent architectural solids topologically separate.
        dest=Path('derived/campuses')
        dest.mkdir(parents=True,exist_ok=True)
        verts,faces=[],[]
        offset=0
        for _,v,f in model.batches():
            verts.append(v)
            faces.append(f+offset)
            offset+=len(v)
        np.savez_compressed(dest/(key+'.npz'),v=np.concatenate(verts),f=np.concatenate(faces))
    views=[dict(v,site=key,building=SITES[key][0]) for v in module.VIEWS]
    print(key,summary['solids'],'solids,',summary['triangles'],'triangles,',summary['materials'],'batches,',len(raw),'bytes',flush=True)
    return raw,summary,views

def assemble():
    # The existing self-contained GLBs also serve as relative external
    # buffers. Point bufferViews past each GLB header and JSON chunk.
    root=Path('realtime')
    base='BentonvilleWater.glb'
    raw=(root/base).read_bytes()
    city,chunk=parse(raw)
    city['buffers']=[dict(uri=base,byteLength=len(raw))]
    for b in city['bufferViews']:b['byteOffset']=b.get('byteOffset',0)+len(raw)-len(chunk)
    for site in SITES:
        uri=f'campuses/{site}.glb'
        raw=(root/uri).read_bytes()
        doc,chunk=parse(raw)
        assert len(doc['meshes'])==len(doc['nodes'])==1
        keys=['nodes','meshes','bufferViews','accessors','materials','images','textures']
        offset={k:len(city.setdefault(k,[])) for k in keys}
        for b in doc['bufferViews']:
            b['buffer']=len(city['buffers'])
            b['byteOffset']=b.get('byteOffset',0)+len(raw)-len(chunk)
        city['buffers'].append(dict(uri=uri,byteLength=len(raw)))
        for a in doc['accessors']+doc.get('images',[]):a['bufferView']+=offset['bufferViews']
        for t in doc.get('textures',[]):t['source']+=offset['images']
        for m in doc['materials']:
            pbr=m['pbrMetallicRoughness']
            if 'baseColorTexture' in pbr:pbr['baseColorTexture']['index']+=offset['textures']
            if 'normalTexture' in m:m['normalTexture']['index']+=offset['textures']
        for part in doc['meshes'][0]['primitives']:
            part['material']+=offset['materials']
            part['indices']+=offset['accessors']
            for k in part['attributes']:part['attributes'][k]+=offset['accessors']
        doc['nodes'][0]['mesh']=offset['meshes']
        city['scenes'][0]['nodes'].append(offset['nodes'])
        for k in keys:city[k].extend(doc.get(k,[]))
    city['scenes'][0]['name']='Bentonville · Architecture and water'
    validate(city)
    return pack(city)

def export(layers_only=False):
    data={'views':[],'sites':{},'sites8':{}}
    FOLDER.mkdir(exist_ok=True)
    for key in SITES:
        raw,d,views=make(key)
        (FOLDER/(key+'.glb')).write_bytes(raw)
        data['views'].extend(views)
        data['sites'][key]=d
        master,details,_=make(key,8)
        (Path('derived/campuses')/(key+'.glb')).write_bytes(master)
        data['sites8'][key]=details
    assert len(data['views'])==7
    for v,r in zip(data['views'],ASPECT):v['aspect']=r
    if not layers_only:
        whole=assemble()
        Path('realtime/BentonvilleCampuses.gltf').write_bytes(whole)
        data['assembly']=digest(whole)
    elif REPORT.exists():
        # Master builds may precede the water layer. Keep the previous
        # assembly digest for subsequent consistency checks, if available.
        data['assembly']=json.loads(REPORT.read_bytes()).get('assembly')
    REPORT.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if len(sys.argv)==1:export()
    elif sys.argv[1:]==['--layers']:export(layers_only=True)
    else:
        for site in sys.argv[1:]:
            raw,summary,views=make(site)
            Path('.tmp/p4/'+site+'.glb').write_bytes(raw)
