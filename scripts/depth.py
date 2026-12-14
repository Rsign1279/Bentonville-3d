"""Transfer volumetric city features to indexed glTF and independently check both LODs."""
from pathlib import Path
import json
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

LAYERS=('paving','water','markings','facade_depth','infill','bcc_shell','bcc','bcc_site','clarendon','clarendon_roads','clarendon_trim','corridors','streetscape','places','west_ground','west','west_details','grove')


def layers():
    return LAYERS


def read(key):
    with np.load('derived/'+key+'.npz') as file:
        v=np.asarray(file['v'],dtype='f')
        f=np.asarray(file['f'],dtype='i')
        mat=np.asarray(file['mat'],dtype='i').ravel()
        names=list(map(str,file['names']))
        colors=file['colors'].astype('uint8')
    assert v.shape[1]==f.shape[1]==3 and len(mat)==len(f)
    assert colors.shape==(len(names),3) and mat.min()>=0 and mat.max()<len(names)
    assert f.min()==0 and f.max()==len(v)-1
    return v,f,mat,names,colors


def pack(model,key):
    # Group by complete topological solids so no material or spatial split
    # loses a closed edge. A single large solid may need 32-bit indices.
    v,f,mat,names,colors=read(key)
    mats=[]
    for name,rgb in zip(names,colors):
        reflect=name.startswith('Water tone') or 'glazing' in name.lower()
        if name in ('Canvas','Striped shade'):
            from PIL import Image
            if not hasattr(model,'canvas'):
                with Image.open('master/finishes/canvas.png') as image:
                    model.canvas=model.material('Striped canvas',(255,255,255),pixels=np.asarray(image))
            # Two independent GLB primitives share the same sheet and
            # position accessor. Give each a distinct named material.
            if name=='Canvas':
                mats.append(model.canvas)
            else:
                mats.append(model.append('materials',dict(model.doc['materials'][model.canvas],name=name)))
        elif name in ('West terrain','West roof'):
            if not hasattr(model,'west_image'):
                from PIL import Image
                with Image.open('master/finishes/west.jpg') as im:
                    model.west_image=model.material('West campus · USDA NAIP 2025',(255,255,255),
                        pixels=np.array(im.convert('RGB').resize((1024,1024),Image.Resampling.LANCZOS)))
            mats.append(model.west_image)
        elif name=='West walls':
            mats.append(model.cladding(name,rgb,'brick'))
        elif name=='Infill walls':
            mats.append(model.cladding(name,(232,221,207),'siding'))
        else:
            mats.append(model.material(name,rgb,.19 if reflect else .84,.12 if reflect else 0.))
    edges=f.ravel()
    graph=coo_matrix((np.ones(len(edges),dtype='uint8'),(edges,np.roll(f,-1,axis=1).ravel())),shape=(len(v),len(v)))
    n,labels=connected_components(graph,directed=False)
    _,first,counts=np.unique(labels,return_index=True,return_counts=True)
    xy=np.floor(v[first,:2]/1024).astype(int)
    order=np.lexsort((xy[:,0],xy[:,1]))
    batch=np.zeros(n,dtype=int)
    chunk=0
    total=0
    for k in order:
        if total and total+counts[k]>64000:
            chunk+=1
            total=0
        batch[k]=chunk
        total+=counts[k]
    mesh=batch[labels[f[:,0]]]
    for part in range(chunk+1):
        pick=mesh==part
        a,m=f[pick],mat[pick]
        idx,faces=np.unique(a.ravel(),return_inverse=True)
        faces=faces.reshape(-1,3)
        pos=model.array(v[idx][:,[0,2,1]]*[1.,1.,-1.])
        parts=[]
        for i in np.unique(m):
            attrs=dict(POSITION=pos)
            if names[i] in ('Canvas','Striped shade'):
                from facade_uv import canvas
                attrs['TEXCOORD_0']=model.array(canvas(v[idx],json.loads(Path('reports/facade_depth.json').read_text())))
            if names[i] in ('West terrain','West roof'):
                xy=(v[idx,:2]+[7896.,-1144.])/960.
                assert xy.min()>=-.001 and xy.max()<=1.001
                xy[:,1]=1.-xy[:,1]
                attrs['TEXCOORD_0']=model.array(np.clip(xy,0,1))
            if names[i] in ('Infill walls','West walls'):
                from facade_uv import chart
                attrs['TEXCOORD_0']=model.array(chart(v[idx],faces[m==i],63.654 if key=='west' else None))
            parts.append(dict(attributes=attrs,indices=model.array(faces[m==i],index=True),
                              material=mats[i],mode=4))
        model.add(key+' '+str(part+1),parts,key)
    return dict(solids=int(n),triangles=len(f),batches=int(chunk+1))


def separate_paving():
    """Keep the Blender libraries below 100 MB. Split only between whole solids."""
    from audit import check
    v,f,mat,names,colors=read('paving8')
    d=json.loads(Path('reports/paving.json').read_text())
    pieces=next(m for m in d['models'] if m['pitch']==8)['surfaces']
    assert pieces[0]['kind']=='road'
    pivot=pieces[0]['triangles']
    split=int(f[:pivot].max())+1
    assert f[pivot:].min()==split
    for key,pts,tri,index in [('streets8',v[:split],f[:pivot],mat[:pivot]),
                              ('paths8',v[split:],f[pivot:]-split,mat[pivot:])]:
        np.savez_compressed('derived/'+key+'.npz',v=pts,f=tri,mat=index,names=names,colors=colors)
        check(key)


def audit():
    from audit import check
    from realtime_check import topology
    import pandas as pd
    # Keep the historic baseline controls intact while the inspector shows
    # only remaining guides. Source polygon order follows structures.py.
    original=pd.read_parquet('derived/buildings.parquet',columns=['identifier'])
    done=pd.read_parquet('derived/modeled.parquet',columns=['identifier'])
    unresolved=original.loc[~original.identifier.isin(done.identifier),'identifier']
    new={row['id'] for row in json.loads(Path('reports/infill.json').read_text())['buildings']}
    assert new.issubset(set(unresolved))
    with np.load('derived/unresolved.npz') as d:
        v,counts=d['v'],d['counts']
    assert len(counts)>=len(unresolved)
    keep=np.ones(len(counts),bool)
    keep[:len(unresolved)]=~unresolved.isin(new)
    np.savez('derived/remaining.npz',v=v[np.repeat(keep,counts)],counts=counts[keep])
    separate_paving()
    result={}
    for name in layers():
        for suffix in ('','8'):
            k=name+suffix
            check(k)
            v,f,*_=read(k)
            dims=[]
            count=topology(v,f,dimensions=dims)
            spans=np.vstack(dims)
            result[k]=dict(solids=count,vertices=len(v),triangles=len(f),
                           min_xyz_span_m=spans.min(axis=0).tolist(),
                           max_xyz_span_m=spans.max(axis=0).tolist())
            print(k,result[k],flush=True)
    Path('reports/depth.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    audit()
