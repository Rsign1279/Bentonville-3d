"""Bake an illustrative 155-site subset of the instanced understory into the GLB.

No new sites are inferred. Anchors, procedural poses, geometry and attribution
are unchanged from the understory build described in docs/understory.md.
"""
from pathlib import Path
import hashlib
import json
import numpy as np

from depth import pack, read
from limits import ORIGIN
from realtime import Glb
from realtime_check import topology

COUNT=155


def select(data,landmarks):
    xy=data['sites'][:,:2].astype(float)
    kind=data['kind']
    cat=kind//3
    used=np.zeros(len(xy),bool)
    order=[]
    nearest=np.full(len(xy),np.inf)
    def add(i):
        assert not used[i]
        order.append(int(i))
        used[i]=True
        delta=xy-xy[i]
        np.minimum(nearest,np.einsum('ij,ij->i',delta,delta),out=nearest)

    # Three distinct observations per landmark, favoring local diversity.
    # In dense downtown blocks several landmarks share the same green edges.
    anchors={}
    for row in landmarks:
        q=np.array([row['x'],row['y']])-ORIGIN[:2]
        distance=np.linalg.norm(xy-q,axis=1)
        chosen=[]
        for k,cap in ((0,210),(1,210),(2,125)):
            ok=(cat==k)&~used&(distance<=cap)
            if not ok.any():ok=~used
            i=np.argmin(np.where(ok,distance,np.inf))
            add(i)
            chosen.append([int(i),round(float(distance[i]),2)])
        anchors[row['id']]=chosen
    # Farthest-point sampling within the source observations spreads the
    # rest through town. Reserve a slot for any absent prototype first.
    for k in range(9):
        if not np.any(kind[used]==k):
            add(np.argmax(np.where((kind==k)&~used,nearest,-1)))
    while len(order)<COUNT:
        add(np.argmax(nearest))
    ids=np.array(order)
    assert len(ids)==len(np.unique(ids))==COUNT
    assert set(kind[ids])==set(range(9))
    return ids,anchors


def assemble(data,ids,pitch):
    sites=data['sites32' if pitch==32 else 'sites']
    parts=[];faces=[];mats=[]
    colors=[];names=[];offset=[]
    for k in range(9):
        tint=data[f'colors{k}']
        label=('Grass','Shrub','Stone')[k//3]
        offset.append(len(colors))
        colors.extend(tint)
        names.extend(f'{label} cover {1+k%3} tone {i+1}' for i in range(len(tint)))
    n=0
    for i in ids:
        k=int(data['kind'][i])
        a=float(data['angle'][i])
        c,s=np.cos(a),np.sin(a)
        r=np.array([[c,s,0],[-s,c,0],[0,0,1]])
        v=(data[f'v{k}']*data['scale'][i])@r+sites[i]
        parts.append(v)
        faces.append(data[f'f{k}']+n)
        mats.append(data[f'mat{k}'].astype(int)+offset[k])
        n+=len(v)
    v=np.vstack(parts).astype('f')
    f=np.vstack(faces).astype('i')
    mat=np.concatenate(mats).astype('uint8')
    solids=topology(v,f)
    _,rev=np.unique(v,axis=0,return_inverse=True)
    assert len(np.unique(np.sort(rev.ravel()[f],axis=1),axis=0))==len(f)
    key='grove' if pitch==32 else 'grove8'
    np.savez_compressed('derived/'+key+'.npz',v=v,f=f,mat=mat,
                        names=np.array(names),colors=np.array(colors,'uint8'))
    saved=read(key)
    assert all(np.array_equal(a,b) for a,b in zip(saved,(v,f,mat,names,colors)))
    # Pack this layer in memory using the real writer, allowing for its
    # material table, JSON overhead, binary alignment and GLB headers.
    model=Glb()
    pack(model,key)
    model.doc['buffers']=[dict(byteLength=len(model.data))]
    doc=json.dumps(model.doc,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    total=len(model.data)+len(doc)+(-len(doc)%4)+28
    assert total<1_400_000
    return dict(vertices=len(v),faces=len(f),closed_positive_solids=solids,
                packed_layer_bytes_with_headers=total)


def main():
    source=Path('derived/understory.npz')
    with np.load(source) as file:
        data=dict(file)
    landmarks=json.loads(Path('derived/landmarks.json').read_text())
    ids,anchors=select(data,landmarks)
    kind=data['kind'][ids]
    report=dict(count=len(ids),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                prototypes=np.bincount(kind).tolist(),grass=int((kind<3).sum()),
                shrubs=int(((kind>=3)&(kind<6)).sum()),rock_candidates=int((kind>=6).sum()),
                landmark_count=len(anchors),landmark_site_index_and_distance_m=anchors,
                distributed_site_indices=ids[3*len(anchors):].tolist(),
                occupied_km_cells=len(np.unique(np.floor(data['sites'][ids,:2]/1000),axis=0)))
    for pitch in (32,8):
        report[str(pitch)]=assemble(data,ids,pitch)
        print(pitch,report[str(pitch)])
    Path('reports/grove.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
