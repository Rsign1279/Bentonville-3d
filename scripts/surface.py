"""Construct the terrain as a single, closed, consistently wound solid."""
from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import rasterio
import shapely as sh
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin

from limits import limits, ORIGIN
from ground import ground

TILE=1024
CELL=64
FLOOR=285


def region():
    city=limits()
    x0,y0,x1,y1=city.bounds
    left=int(x0//CELL-5)*CELL
    top=int(y1//CELL+6)*CELL
    tr=from_origin(left,top,CELL,CELL)
    active=rasterize([city.buffer(64)],out_shape=(int((top-y0)/CELL)+6,int((x1-left)/CELL)+6),
                     transform=tr,all_touched=True)
    # Eliminate corner-only contacts so the vertical shell has no pinched edges.
    for _ in range(12):
        a,b,c,d=active[:-1,:-1],active[1:,:-1],active[:-1,1:],active[1:,1:]
        u=(a==d)&(b==c)&(a!=b)
        if not u.any():break
        a[u]=1
        b[u]=1
    footprint=sh.union_all([sh.geometry.shape(g) for g,val in shapes(active,transform=tr) if val])
    assert footprint.is_valid and city.difference(footprint).area<.001
    report={'area_m2':city.area,'terrain_plan_area_m2':footprint.area,
            'missing_m2':city.difference(footprint).area,'pitch_m':8, 'apron_min_m':64}
    return active[::-1].copy(),left,top-len(active)*CELL,footprint,report


def mesh(step):
    active,x0,y0,poly,report=region()
    m=active.repeat(CELL//step,axis=0).repeat(CELL//step,axis=1)
    n=len(m[0])+1
    # Ascend from south to north. Keep the same SW to NE diagonal in ground.py.
    j,i=np.nonzero(m)
    keys=np.flatnonzero(np.pad(m,((0,1),(0,1)))|np.pad(m,((1,0),(0,1)))|
                        np.pad(m,((0,1),(1,0)))|np.pad(m,((1,0),(1,0))))
    idx=np.full((m.shape[0]+1)*n,-1,dtype='i')
    idx[keys]=np.arange(len(keys))
    x=x0+step*(keys%n)
    y=y0+step*(keys//n)
    v=np.column_stack((x,y,ground(x,y,step)))
    sw=j*n+i
    f=np.column_stack((idx[sw],idx[sw+1],idx[sw+n+1],idx[sw],idx[sw+n+1],idx[sw+n])).reshape(-1,3)
    xt=(x0+step*i)//TILE*TILE
    yt=(y0+step*j)//TILE*TILE
    tile_key=xt*10000000+yt
    tiles,mid=np.unique(tile_key,return_inverse=True)
    tilexy=np.column_stack((tiles//10000000,tiles%10000000))
    mat=mid.repeat(2)
    # Triangulate a planar base from perimeter nodes only. Densification matches top edges.
    boundary=sh.segmentize(poly,step)
    rings=[np.asarray(r.coords)[:,:2] for p in sh.get_parts(boundary) for r in [p.exterior,*p.interiors]]
    def topid(xy):
        q=np.rint((xy-[x0,y0])/step).astype(int)
        return idx[q[:,1]*n+q[:,0]]
    # Normalize winding so the interior of the top is on the left.
    rings=[np.asarray(r.coords)[:,:2] for p in sh.get_parts(sh.orient_polygons(boundary))
           for r in [p.exterior,*p.interiors]]
    a=np.concatenate([topid(r[:-1]) for r in rings])
    b=np.concatenate([topid(r[1:]) for r in rings])
    assert a.min()>=0 and len(np.unique(a))==len(a)
    lowid=np.full(len(v),-1,dtype='i')
    lowid[a]=np.arange(len(a))+len(v)
    low=v[a].copy()
    low[:,2]=FLOOR
    side=np.column_stack((a,lowid[a],lowid[b],a,lowid[b],b)).reshape(-1,3)
    cap=sh.get_parts(sh.constrained_delaunay_triangles(boundary))
    pts=sh.get_coordinates(sh.get_exterior_ring(sh.orient_polygons(cap,exterior_cw=True))).reshape(-1,4,2)
    base=lowid[topid(pts[:,:3].reshape(-1,2))].reshape(-1,3)
    assert base.min()>=0 and (v[:,2]>FLOOR).all()
    assert len(base)==len(a)-2*sum(1-len(p.interiors) for p in sh.get_parts(poly))
    nv=len(v)
    v=np.vstack((v,low))-ORIGIN
    nf=len(f)
    f=np.vstack((f,side,base)).astype('i')
    mat=np.r_[mat,np.full(len(f)-nf,len(tiles))].astype('i')
    assert f.min()==0 and f.max()==len(v)-1
    print('surface',step,len(v),len(f),len(tiles),flush=True)
    np.savez(f'derived/ground{step}.npz',v=v.astype('f'),f=f,mat=mat,tiles=tilexy,nv=nv,nf=nf)
    report.update(vertices=len(v),faces=len(f),tiles=len(tiles),pitch_m=step)
    Path(f'reports/ground{step}.json').write_text(json.dumps(report,indent=2)+'\n')


def paths():
    df=gpd.read_parquet('derived/roads.parquet')
    kept=df[~df.highway.isin(['proposed','construction','corridor'])&df.tunnel.fillna('no').eq('no')]
    xy,part=sh.get_coordinates(sh.segmentize(kept.geometry.array,6),return_index=True)
    v=np.column_stack((xy,ground(*xy.T))) - ORIGIN
    counts=np.bincount(part)
    assert (counts>=2).all() and len(counts)==len(kept)
    group=np.select([kept.highway.eq('cycleway'),kept.highway.isin(['path','footway','steps','pedestrian'])],[1,2],0)
    np.savez('derived/routes.npz',v=v.astype('f'),counts=counts,group=group)
    report=dict(source_clipped=len(df),represented=len(kept),total_m=kept.length.sum(),
                widths=int(kept.width.count()),lane_tags=int(kept.lanes.count()),
                omitted=int(len(df)-len(kept)),vertices=len(v))
    print(report)
    Path('reports/routes.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    for spacing in (8,32):
        mesh(spacing)
    paths()
