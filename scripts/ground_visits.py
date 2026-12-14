"""Ground-only visits to the GIS footprints without a supported roof height."""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely as sh

from coverage import complete_model
from limits import ORIGIN

TARGET = Path('reports/ground_visits.json')
GRID = .001


def local(coordinates):
    return (coordinates-ORIGIN[:2])*[1,-1]


def inventory(model):
    fused=gpd.read_parquet('derived/buildings.parquet')
    assert fused.identifier.is_unique and model.identifier.is_unique
    assert fused.crs.to_epsg()==model.crs.to_epsg()==26915
    todo=fused[~fused.identifier.isin(model.identifier)]
    ids=todo.identifier.tolist()
    outlines=todo.geometry.tolist()
    # Reproduce the acquisition cutoff used by structures.py. The new
    # footprint north of the seam is absent from the historical roof mesh.
    styles=json.loads(Path('derived/styles.json').read_text())
    wings=[]
    for key,style in sorted(styles.items()):
        if 'north_limit_2015' in style:
            shape=fused.loc[fused.identifier==key,'geometry'].item().simplify(.008)
            retained=sh.box(391000,4026000,393000,style['north_limit_2015'])
            wing=shape.difference(retained)
            assert wing.is_valid and wing.area>0
            wings.append((key+'-north',wing))
    # Verify identity and ordering against the model's original guide paths
    # before subtracting any overlaps. These paths lack interior rings.
    with np.load('derived/remaining.npz') as guides:
        # A later acquisition may recover all missing heights for this wing.
        if len(guides['counts'])>len(ids):
            for name,wing in wings:
                ids.append(name)
                outlines.append(wing)
        assert len(ids)==len(set(ids))==len(guides['counts'])
        if not ids:
            assert len(guides['v'])==0
            return ids,np.empty(0,dtype=object)
        xyz,group=sh.get_coordinates(sh.get_exterior_ring(outlines),return_index=True)
        assert np.array_equal(np.bincount(group),guides['counts'])
        assert np.array_equal((xyz-ORIGIN[:2]).astype('f'),guides['v'][:,:2])
    return ids,np.asarray(outlines)


def subtract(outlines,buildings):
    tree=sh.STRtree(buildings)
    i,j=tree.query(outlines,predicate='intersects')
    changed=0
    output=[]
    for n,original in enumerate(outlines):
        polygon=original
        neighbors=buildings[j[i==n]]
        if len(neighbors):
            overlap=sh.union_all(neighbors)
            if polygon.intersection(overlap).area>0:
                polygon=polygon.difference(overlap)
                changed+=1
        pieces=[s for s in sh.get_parts(polygon) if s.geom_type=='Polygon' and s.area>0]
        output.append(max(pieces,key=lambda s:s.area))
    print('Clipped',changed,'footprints, subtracted m²',round(sum(sh.area(outlines)-sh.area(output)),3))
    return np.asarray(output)


def serialize(ids,outlines):
    # Keep full precision for areas. Round only coordinates and final display
    # values. Compute clearance on the polygon the visitor will actually use.
    polygons=sh.transform(outlines,lambda xy:local(xy).round(3))
    assert sh.is_valid(polygons).all()
    polygons=sh.orient_polygons(sh.remove_repeated_points(polygons,tolerance=0))
    poles=sh.get_point(sh.maximum_inscribed_circle(polygons,tolerance=.025),0)
    starts=sh.get_coordinates(poles).round(3)
    sites=[]
    for key,poly,start,area in zip(ids,polygons,starts,sh.area(outlines)):
        rings=[sh.get_coordinates(ring).tolist() for ring in (poly.exterior,*poly.interiors)]
        sites.append(dict(id=key,rings=rings,start=start.tolist(),area=round(float(area),3)))
    return {'sites':sites}


def verify(payload,ids,fragments,modeled):
    rows=payload['sites']
    assert [r['id'] for r in rows]==ids
    if not rows: return
    shapes=[]
    for row,original in zip(rows,fragments):
        outer,*holes=row['rings']
        assert all(ring[0]==ring[-1] and len(ring)>=4 for ring in row['rings'])
        assert all(a!=b for ring in row['rings'] for a,b in zip(ring,ring[1:]))
        p=sh.Polygon(outer,holes)
        assert p.is_valid and p.area>0 and len(holes)==len(original.interiors)
        assert abs(row['area']-original.area)<=.000501
        assert abs(p.area-original.area)<=.001*original.length
        shapes.append(p)
    points=sh.points([r['start'] for r in rows])
    assert sh.contains_properly(shapes,points).all()
    world=sh.transform(points,lambda xy:xy*[1,-1]+ORIGIN[:2])
    assert sh.contains_properly(fragments,world).all()
    tree=sh.STRtree(modeled)
    assert tree.query(world,predicate='intersects').size==0
    # Bound the effects of 1 mm coordinate rounding at shared edges.
    reverse=sh.transform(shapes,lambda xy:xy*[1,-1]+ORIGIN[:2])
    assert (sh.hausdorff_distance(fragments,reverse)<.00071).all()
    assert tree.query(sh.buffer(reverse,-GRID),predicate='intersects').size==0
    clearance=sh.distance(points,sh.boundary(shapes))
    print('Verified',len(rows),'sites, holes',sum(len(p.interiors) for p in shapes),
          'minimum clearance m',round(clearance.min(),4),'area m²',round(sum(sh.area(fragments)),3),
          'partial wings',sum(k.endswith('-north') for k in ids))


def main():
    model=complete_model()
    ids,raw=inventory(model)
    modeled=model.geometry.to_numpy()
    fragments=subtract(raw,modeled) if ids else raw
    data=serialize(ids,fragments) if ids else {'sites':[]}
    encoded=json.dumps(data,separators=(',',':'),allow_nan=False)+'\n'
    verify(json.loads(encoded),ids,fragments,modeled)
    TARGET.write_text(encoded)
    assert json.loads(TARGET.read_text())==data
    print('JSON bytes',TARGET.stat().st_size)


if __name__=='__main__':
    main()
