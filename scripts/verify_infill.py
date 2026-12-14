"""Read supplemental meshes independently and check ground contact and spans."""
from pathlib import Path
import json

import numpy as np
import trimesh

from ground import ground
from limits import ORIGIN

def check(layer, pitch, count):
    with np.load('derived/'+layer+'.npz') as src:
        mesh=trimesh.Trimesh(src['v'],src['f'],process=False)
    assert mesh.body_count==count and mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume
    # Check both endpoints of every vertical, exterior edge and every top
    # and base vertex, including the sampled central points on larger roofs.
    pts=np.asarray(mesh.vertices)+ORIGIN
    # Adjoining buildings can share wall coordinates but have distinct levels.
    from scipy.sparse.csgraph import connected_components
    bodies,ids=connected_components(mesh.edges_sparse,directed=False)
    assert bodies==count
    groups,index,n=np.unique(np.column_stack([ids,pts[:,:2]]),axis=0,return_inverse=True,return_counts=True)
    xy=groups[:,1:]
    assert np.all(n==2)
    heights=np.sort(pts[index.argsort(),2].reshape(-1,2),axis=1)
    surface=ground(*xy.T,pitch)
    depth=surface-heights[:,0]
    gap=heights[:,1]-surface
    assert depth.min()>.499 and gap.min()>.149
    return dict(closed_meshes=count,paired_vertices=len(xy),min_embedment_m=float(depth.min()),
                min_roof_clearance_m=float(gap.min()),volume_m3=float(mesh.volume))

if __name__=='__main__':
    count=json.loads(Path('reports/infill.json').read_text())['new']
    result={k:check(k,p,count) for k,p in [('infill',32),('infill8',8)]}
    Path('reports/infill_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
