"""Supplement mapped water bodies with exposed, perennial mapped streams.

Use the same coordinate operation and terrain triangles as the water surface.
The narrow ribbons indicate mapped centerlines. Widths without a usable OSM
width tag and ALL depths are illustrative.
"""
import hashlib,json,sys
from pathlib import Path
import numpy as np
import trimesh

model=Path('realtime/Creeks.glb')
report=Path('reports/creeks.json')


def generate():
    import geopandas as gp
    import osmium
    import shapely as sh
    from limits import limits
    from georef import utm
    from roads import PBF, EXPECTED
    from water import solid
    assert hashlib.sha256(PBF.read_bytes()).hexdigest()==EXPECTED
    city=limits()
    sh.prepare(city)
    lines=[]
    class Streams(osmium.SimpleHandler):
        def way(self,w):
            kind=w.tags.get('waterway')
            if kind not in ('stream','river') or w.tags.get('tunnel','no')!='no': return
            if w.tags.get('intermittent')=='yes' or w.tags.get('seasonal','no')!='no':return
            pts=[(p.lon,p.lat) for p in w.nodes if p.location.valid()]
            if len(pts)<2 or not any(-94.55<x<-94.03 and 36.1<y<36.6 for x,y in pts):return
            line=sh.transform(sh.LineString(pts),utm,interleaved=False)
            if not city.intersects(line):return
            width=None
            try:
                value=float(w.tags.get('width','').strip().removesuffix('m'))
                if .2<value<60:width=value
            except ValueError:pass
            lines.append((w.id,kind,line,width,w.tags.get('name')))
    Streams().apply_file(str(PBF),locations=True,idx='flex_mem')
    shapes=[g.buffer((width or (3.2 if kind=='stream' else 10))/2,quad_segs=3)
            for _,kind,g,width,_ in lines]
    excluded=[]
    for key in ('water','buildings'):
        geoms=gp.read_parquet('derived/'+key+'.parquet').geometry.array
        candidates=sh.STRtree(geoms).query(shapes,predicate='intersects')[1]
        excluded.extend(geoms[np.unique(candidates)])
    region=sh.union_all(shapes).intersection(city).difference(sh.union_all(excluded).buffer(.12))
    region=sh.set_precision(region.simplify(.018),.003)
    chunks=[]
    fragments=0.
    for poly in sh.get_parts(region):
        if poly.area<1:fragments+=poly.area;continue
        try:
            v,f,*_=solid(poly,32)
        except AssertionError:
            v,f,*_=solid(sh.set_precision(poly,.01),32)
        chunks.append(trimesh.Trimesh(v[:,[0,2,1]]*[1.,1.,-1.],f,process=False))
    geo=trimesh.util.concatenate(chunks)
    mat=trimesh.visual.material.PBRMaterial(name='Creek surface',baseColorFactor=[49,153,151,164],
                                          metallicFactor=.03,roughnessFactor=.24,alphaMode='BLEND')
    geo.visual=trimesh.visual.TextureVisuals(material=mat)
    geo.metadata={'source':'© OpenStreetMap contributors, ODbL 1.0','group':'water'}
    model.write_bytes(trimesh.exchange.gltf.export_glb(geo,include_normals=True))
    data=dict(sha256=hashlib.sha256(model.read_bytes()).hexdigest(),source=EXPECTED,
              shells=len(chunks),triangles=len(geo.faces),line_ids=[r[0] for r in lines],
              names=sorted(set(r[4] for r in lines if r[4])),width_tags=sum(r[3] is not None for r in lines),
              display_width_m={'stream':3.2,'river':10},small_fragments_m2=fragments,area_m2=geo.volume/.125)
    report.write_text(json.dumps(data,indent=2)+'\n')


def check():
    d=json.loads(report.read_text())
    assert d['sha256']==hashlib.sha256(model.read_bytes()).hexdigest()
    mesh=trimesh.load(model,force='mesh',process=False)
    bits=mesh.split(only_watertight=False)
    assert mesh.is_volume and len(bits)==d['shells'] and all(b.is_volume for b in bits)
    assert len(mesh.faces)==d['triangles'] and mesh.area_faces.min()>0
    assert np.isclose(mesh.volume/.125,d['area_m2'])
    print('Verified creek supplement',len(d['line_ids']),'ways,',len(bits),'closed volumes,',len(mesh.faces),'triangles')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if '--check' not in sys.argv:generate()
    check()
