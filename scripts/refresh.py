"""Apply measured replacements without modifying the earlier survey cache."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from audit import check

BCC = 'w751973534'


def architecture():
    base=pd.read_parquet('derived/modeled.parquet', columns=['identifier','v0','n_roof'])
    index=base[base.identifier==BCC]
    assert len(index)==1
    first=int(index.v0.iloc[0])
    last=first+int(index.n_roof.iloc[0])*2
    with np.load('derived/structures.npz') as data:
        v,f=data['v'],data['f']
        keep=(f[:,0]<first)|(f[:,0]>=last)
        assert np.all(((f<first)|(f>=last))==keep[:,None])
        tri=f[keep]
        tri[tri>=last]-=last-first
        # The red roof of Peel Mansion is distinct from the dark roof
        # on the Compton building. Preserve the survey's original indexing.
        row=base[base.identifier=='w1002587034'].iloc[0]
        materials=data['mat'].copy()
        labels=data['labels'].tolist()
        start=int(row.v0)
        stop=start+int(row.n_roof)
        k=len(np.load('derived/ground8.npz')['tiles'])
        red=(f[:,0]>=start)&(f[:,0]<stop)&(materials==k+labels.index('roof_dark'))
        assert red.sum()==2052
        materials[red]=k+len(labels)
        labels.append('roof_peel')
        np.savez('derived/standing.npz',v=np.concatenate([v[:first],v[last:]]),f=tri,
                 mat=materials[keep],uv=data['uv'][keep],labels=np.asarray(labels))
    check('standing')
    return dict(original_count=len(base),retained=len(base)-1,removed=BCC)


def canopy():
    records=json.loads(Path('reports/clarendon.json').read_text())['trees']
    with np.load('derived/trees.npz') as data:
        mask=np.ones(len(data['h']),bool)
        for row in records:
            if row['exclude']:mask[row['index']]=False
        assert len(mask)==json.loads(Path('reports/forest.json').read_text())['stems']
        np.savez('derived/current_trees.npz',**{k:data[k][mask] for k in data.files})
        return dict(stems=int(mask.sum()),removed=int((~mask).sum()),examined=len(records))


if __name__=='__main__':
    result=dict(architecture=architecture(),forest=canopy())
    Path('reports/refresh.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
