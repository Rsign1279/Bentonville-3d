"""Assess physical coverage of the saved scene separately from input inventory."""
import json
from pathlib import Path
import numpy as np
import geopandas as gpd
import shapely as sh

from limits import limits, ORIGIN


def streets():
    city=limits()
    routes=np.load('derived/routes.npz')
    xy=routes['v'][:,:2].astype('d')+ORIGIN[:2]
    lines=sh.linestrings(xy,indices=np.repeat(np.arange(len(routes['group'])),routes['counts']))
    classes=routes['group']
    t=sh.STRtree(lines[classes==0])
    municipal=gpd.read_parquet('derived/centerlines.parquet').clip(city)
    geo=municipal.explode(index_parts=False)
    g=geo[geo.geom_type=='LineString'].geometry.array
    length=sh.length(g)
    counts=np.ceil(length/5).astype(int).clip(min=1)
    index=np.repeat(np.arange(len(g)),counts)
    fraction=(np.arange(len(index))+.5-(counts.cumsum()-counts)[index])/counts[index]
    probes=sh.line_interpolate_point(g[index],fraction,normalized=True)
    i,d=t.query_nearest(probes,return_distance=True,all_matches=False)
    assert len(i[0])==len(index)
    weights=(length/counts)[index[i[0]]]
    return dict(records=len(municipal),length_m=length.sum(),sample_count=len(index),
                max_spacing_m=5,street_lines=int((classes==0).sum()),paths=int((classes!=0).sum()),
                within_m={str(k):round(100*weights[d<=k].sum()/weights.sum(),3) for k in (2,5,10,20)})


def footprints():
    model=gpd.read_parquet('derived/modeled.parquet')
    fused=gpd.read_parquet('derived/buildings.parquet')
    assert model.identifier.is_unique and fused.identifier.is_unique
    assert set(model.identifier)<=set(fused.identifier)
    unknown=np.load('derived/unresolved.npz')
    assert len(unknown['counts'])>=len(fused)-len(model)
    detail={}
    t=sh.STRtree(model.geometry.array)
    for key in ['osmbuildings','ms','agio']:
        ref=gpd.read_parquet('derived/'+key+'.parquet')
        if key=='osmbuildings':ref=ref[ref.building!='proposed']
        g=ref.geometry.array
        i,j=t.query(g,predicate='intersects')
        area=sh.area(sh.intersection(g[i],model.geometry.array[j]))
        a,b=sh.area(g[i]),sh.area(model.geometry.array[j])
        ratio=area/(a+b-area)
        detail[key]=dict(reference_count=len(g),
                         any_positive_overlap=len(np.unique(i[area>0])),
                         iou_ge_50pct=len(np.unique(i[ratio>=.5])),
                         iou_ge_80pct=len(np.unique(i[ratio>=.8])))
    return dict(merged=len(fused),solid_count=len(model),count_pct=100*len(model)/len(fused),
                area_pct=100*model.area.sum()/fused.area.sum(),unknown=len(fused)-len(model),
                guide_rings=len(unknown['counts']),reference=detail)


if __name__=='__main__':
    result=dict(centerlines=streets(),footprints=footprints())
    print(result)
    Path('reports/coverage.json').write_text(json.dumps(result,indent=2)+'\n')
