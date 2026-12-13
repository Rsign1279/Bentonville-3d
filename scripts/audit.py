"""Exact directed edge census and geometric checks of indexed triangle solids."""
import json
from pathlib import Path
import sys
import numpy as np


def check(key):
    data=np.load('derived/'+key+'.npz')
    v,f=data['v'],data['f']
    assert np.isfinite(v).all() and 0==f.min() and f.max()+1==len(v)
    # Sort a directed key for each edge, including the orientation bit.
    edges=np.empty((len(f),3),dtype=np.int64)
    for j in range(3):
        a,b=f[:,j],f[:,(j+1)%3]
        edges[:,j]=2*(np.minimum(a,b).astype('int64')*len(v)+np.maximum(a,b))+(a>b)
    edges=edges.ravel()
    edges.sort()
    assert len(edges)%2==0
    bad=((edges[1::2]-edges[::2]!=1)|(edges[::2]%2!=0)).sum()
    duplicates=(edges[::2][1:]==edges[::2][:-1]).sum()
    volume=0.
    min_area=np.inf
    for k in range(0,len(f),100000):
        a,b,c=np.transpose(v[f[k:k+100000]].astype(float),(1,0,2))
        cross=np.cross(b-a,c-a)
        min_area=min(min_area,np.linalg.norm(cross,axis=1).min()*.5)
        volume+=(a*cross).sum()/6
        if key.startswith('ground') and k<int(data['nf']):
            assert np.all(cross[:int(data['nf'])-k,2]>0)
    stats=dict(asset=key,vertices=len(v),faces=len(f),unpaired_edges=int(bad),
               repeated_pairs=int(duplicates),min_area_m2=float(min_area),signed_m3=float(volume))
    print(stats,flush=True)
    assert volume>0 and min_area>0 and bad==0 and duplicates==0
    Path(f'reports/mesh_{key}.json').write_text(json.dumps(stats,indent=2)+'\n')


if __name__=='__main__':
    for name in sys.argv[1:]:
        check(name)
