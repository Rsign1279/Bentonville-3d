"""Reclip mapped creek triangles at the eight-metre master terrain grid."""
from pathlib import Path
import hashlib
import json
import numpy as np
import shapely as sh
import trimesh
from water import solid


def extract():
    source=Path('realtime/Creeks.glb')
    meta=json.loads(Path('reports/creeks.json').read_text())
    assert hashlib.sha256(source.read_bytes()).hexdigest()==meta['sha256']
    mesh=trimesh.load(source,force='mesh',process=False)
    chunks=[]
    for part in mesh.split(only_watertight=False):
        upward=part.triangles[part.face_normals[:,1]>0]
        projected=upward[:,:,[0,2]]*[1,-1]+[391000.,4025000.]
        poly=sh.coverage_union_all(sh.polygons(projected))
        assert poly.geom_type=='Polygon' and poly.is_valid
        try:
            verts,faces,*_=solid(poly,8)
        except AssertionError:
            verts,faces,*_=solid(sh.set_precision(poly,.002),8)
        chunks.append(trimesh.Trimesh(verts,faces,process=False))
    water=trimesh.util.concatenate(chunks)
    assert len(chunks)==meta['shells'] and water.is_volume
    area=water.volume/.125
    assert np.isclose(area,meta['area_m2'],rtol=.0001)
    print('Verified',len(chunks),'closed creek shells on the master terrain,',len(water.faces),'triangles,',area,'square metres')
    np.savez_compressed('derived/creeks8.npz',v=water.vertices.astype('f'),f=water.faces.astype('i'),source=meta['sha256'])


if __name__=='__main__':
    extract()
