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


def complete_model():
    import pandas as pd
    model=gpd.read_parquet('derived/modeled.parquet')
    fused=gpd.read_parquet('derived/buildings.parquet')
    data=json.loads(Path('reports/infill.json').read_text())
    ids=[r['id'] for r in data['buildings']]
    add=fused.set_index('identifier').loc[ids].reset_index()
    with np.load('derived/infill8.npz') as d:
        vertices=d['v']
    # Each mesh section begins with roof points and ends with a down-facing
    # foundation cap. Locate that section by its connected vertex labels.
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    f=np.load('derived/infill8.npz')['f']
    edges=coo_matrix((np.ones(f.size,dtype=np.uint8),(f.ravel(),np.roll(f,1,axis=1).ravel())),shape=(len(vertices),)*2)
    count,labels=connected_components(edges,directed=False)
    assert count==len(ids) and np.all(np.diff(labels)>=0)
    bottom=np.full(count,np.inf)
    np.minimum.at(bottom,labels,vertices[:,2])
    add['base_z']=bottom+ORIGIN[2]
    add['top_z']=[r['z_max_m'] for r in data['buildings']]
    assert (add.top_z>add.base_z).all()
    result=pd.concat((model[['identifier','base_z','top_z','geometry']],
                      add[['identifier','base_z','top_z','geometry']]),ignore_index=True)
    assert result.identifier.is_unique and len(result)==data['total']
    # Replace just the surveyed community center and add the new subdivision.
    with np.load('derived/bcc_shell8.npz') as data:
        v,t=data['v'].astype(float)+ORIGIN,data['f']
        tri=v[t]
        up=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]>0
        outline=sh.union_all(sh.polygons(tri[up,:,:2]))
        assert outline.geom_type=='Polygon' and outline.is_valid
        bcc=result.identifier=='w751973534'
        assert bcc.sum()==1
        result.loc[bcc,'geometry']=outline
        result.loc[bcc,'top_z']=v[:,2].max()
        result.loc[bcc,'base_z']=v[:,2].min()
    new=clarendon()
    with np.load('derived/clarendon8.npz') as data:
        v=data['v'].astype(float)+ORIGIN
        f=data['f']
        edges=coo_matrix((np.ones(f.size,dtype=np.uint8),(f.ravel(),np.roll(f,1,axis=1).ravel())),shape=(len(v),)*2)
        count,labels=connected_components(edges,directed=False)
        points=sh.points(v[:,:2])
        assert count==len(new)
        tree=sh.STRtree(new.geometry.array)
        group=np.array([tree.nearest(points[i]) for i in np.unique(labels,return_index=True)[1]])
        assert len(np.unique(group))==count
        base,peak=np.full(count,np.inf),np.full(count,-np.inf)
        np.minimum.at(base,group[labels],v[:,2])
        np.maximum.at(peak,group[labels],v[:,2])
        new['base_z'],new['top_z']=base,peak
        assert (peak>base).all()
    return pd.concat((result,new),ignore_index=True)


def clarendon():
    add=gpd.read_file('derived/clarendon_footprints.geojson')
    add['identifier']='CL-'+add['Lot_Number'].astype(str)
    return add[['identifier','geometry']]


def footprints():
    model=complete_model()
    fused=gpd.read_parquet('derived/buildings.parquet')
    import pandas as pd
    fused=pd.concat((fused,clarendon()),ignore_index=True)
    assert model.identifier.is_unique and fused.identifier.is_unique
    assert set(model.identifier)<=set(fused.identifier)
    unknown=np.load('derived/remaining.npz')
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
