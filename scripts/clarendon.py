"""Reconstruct measured volumes in Clarendon Subdivision, Bentonville."""
import argparse
import concurrent.futures
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
import time

import geopandas as gpd
import laspy
import numpy as np
import rasterio
import requests
from rasterio.features import shapes
from rasterio.transform import from_origin
from scipy.ndimage import binary_closing, binary_fill_holes, convolve, label, map_coordinates
from scipy.spatial import cKDTree
import shapely as sh
from shapely.geometry import shape

from ground import ground
from structures import refine

CACHE=Path('raw/clarendon')
KEYS=['389000_4019000','390000_4019000']
ROOT='https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/LAZ/'
BASE='https://gis.bentonvillear.com/arcgis/rest/services/Planning/Community_Development23/MapServer/188/query'
REPORT=Path('reports/clarendon.json')


ORIGIN=np.array([391000.,4025000.,350.])
BOUNDS=(389790,4019440,390210,4019730)
STEP=.25
PARAMS=dict(f='geojson',geometryType='esriGeometryEnvelope',
            geometry='389795,4019453,390204,4019723',inSR=26915,spatialRel='esriSpatialRelIntersects',
            where='1=1',outFields='OBJECTID,STATUS,PERMIT_TYPE,PERMIT_SUBTYPE,ISSUED,FINALED',outSR=26915)


def url(key):
    a,b=map(int,key.split('_'))
    return ROOT+f'USGS_LPC_AR_Western_B24_15SUA{(a-300000)//100:03d}{(b-4000000)//100:03d}.laz'


def fetch(key):
    dest=CACHE/(key+'.laz')
    if dest.is_file():
        return dest
    assert shutil.disk_usage('.').free>1_000_000_000
    for i in range(4):
        try:
            print('Fetching',key,flush=True)
            r=requests.get(url(key),stream=True,timeout=75)
            if r.status_code==429:
                print('Waiting on throttled source',key,flush=True)
                time.sleep(float(r.headers.get('Retry-After','8')))
                continue
            r.raise_for_status()
            data=bytearray()
            for c in r.iter_content(512*1024):
                data.extend(c)
                if len(data)%(8*1024**2)==0:print('Transferred',key,len(data),flush=True)
            assert data[:4]==b'LASF' and len(data)==int(r.headers.get('Content-Length',len(data)))
            dest.write_bytes(data)
            print('Finished',key,len(data),flush=True)
            return dest
        except requests.RequestException as err:
            print('Retry',key,err,flush=True)
            time.sleep(3*(i+1))
    raise RuntimeError('3DEP tile unavailable '+key)


def download():
    CACHE.mkdir(exist_ok=True,parents=True)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(fetch,KEYS))

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def permits(offline):
    path=CACHE/'permits.geojson'
    if not path.exists() and not offline:
        r=requests.get(BASE,params=PARAMS,timeout=60)
        r.raise_for_status()
        assert r.json()['features']
        path.write_bytes(r.content)
    points=gpd.read_file(path)
    lots=gpd.read_file('derived/clarendon_lots.geojson')
    assert lots.crs.to_epsg()==points.crs.to_epsg()==26915
    assert len(lots)==74
    homes=points[(points.PERMIT_TYPE=='NEW RESIDENTIAL')&
                 (points.PERMIT_SUBTYPE=='SINGLE FAMILY DETACHED')&
                 (points.STATUS=='CO ISSUED')].sjoin(lots,predicate='within')
    assert homes.Lot_Number.is_unique
    dates={int(r.Lot_Number):datetime.fromtimestamp(float(r.FINALED)/1000, timezone.utc).date().isoformat()
           for r in homes.itertuples()}
    return lots,dates,dict(url=requests.Request('GET',BASE,params=PARAMS).prepare().url,
                            sha256=digest(path),occupancies=len(dates))


def subset(key):
    """Filter the original point records to a small rectangle, preserving coordinates."""
    path=CACHE/(key+'.laz')
    output=CACHE/(key+'.npz')
    h=digest(path)
    if output.exists():
        with np.load(output) as d:
            if str(d['sha256'])==h:
                return d['xyz'],d['branches'],json.loads(str(d['meta']))
    a,b,c,d=BOUNDS
    pieces=[]; branches=[]
    first,last=np.inf,-np.inf
    with laspy.open(path,laz_backend=laspy.LazBackend.Lazrs) as src:
        assert np.allclose(src.header.scales,.01) and not src.header.offsets.any()
        assert 'NAVD88' in src.header.parse_crs().to_wkt()
        for pts in src.chunk_iterator(800_000):
            mask=((pts.X>=100*a)&(pts.X<100*c)&(pts.Y>=100*b)&(pts.Y<100*d))
            if not mask.any(): continue
            p=pts[mask]
            code=np.asarray(p.classification)
            keep=((code!=7)&(code!=18)&~np.asarray(p.withheld,bool)&
                  (p.Z>25000)&(p.Z<52000))
            first=min(first,np.min(p.gps_time))
            last=max(last,np.max(p.gps_time))
            coords=np.column_stack((p.X,p.Y,p.Z))
            pieces.append(coords[keep&(np.asarray(p.number_of_returns)==1)])
            branches.append(coords[keep&(np.asarray(p.number_of_returns)>1)&(np.asarray(p.return_number)==1)])
        count=src.header.point_count
    xyz=np.vstack(pieces)
    epoch=datetime(1980,1,6)+timedelta(seconds=1_000_000_000-18)
    date=lambda sec:(epoch+timedelta(seconds=float(sec))).date().isoformat()
    meta=dict(url=url(key),sha256=h,points=int(count),selected_single=len(xyz),
              start=date(first),end=date(last))
    np.savez_compressed(output,xyz=xyz,branches=np.vstack(branches),sha256=h,meta=json.dumps(meta))
    return xyz,np.vstack(branches),meta


def collect():
    clouds=[]; canopy=[]; sources={}
    for key in KEYS:
        p,tree,meta=subset(key)
        canopy.append(tree)
        clouds.append(p)
        sources[key]=meta
        print('Observed',key,meta,flush=True)
    xyz=np.vstack(clouds)*.01
    a,b,c,d=BOUNDS
    with rasterio.open('derived/dem.tif') as dem:
        z=dem.read(1,window=dem.window(a,b,c,d))
    floor=map_coordinates(z,[d-.5-xyz[:,1],xyz[:,0]-a-.5],order=1,mode='nearest')
    h=xyz[:,2]-floor
    multi=np.vstack(canopy)*.01
    multi[:,2]-=map_coordinates(z,[d-.5-multi[:,1],multi[:,0]-a-.5],order=1,mode='nearest')
    return xyz[(h>2.05)&(h<16)],multi,sources


def outline(points,number):
    """Morphological outline at 25 cm, rejecting isolated returns before closing."""
    # Align to the common plat axis. Oblique corner houses have a separate
    # orientation obtained from the dominant edges of their elevated points.
    center=points[:,:2].mean(axis=0)
    angle=np.radians(-2.278)
    if number in (15,16,20,21,35,36):
        ring=sh.minimum_rotated_rectangle(sh.MultiPoint(points[:,:2]-center))
        edge=np.diff(np.array(ring.exterior.coords),axis=0)[0]
        angle=np.arctan2(edge[1],edge[0])
    c,s=np.cos(angle),np.sin(angle)
    rot=np.array([[c,-s],[s,c]])
    x,y=((points[:,:2]-center)@rot).T
    left,top=int(np.floor(x.min()))-2,int(np.ceil(y.max()))+2
    i,j=((top-y)/STEP).astype(int),((x-left)/STEP).astype(int)
    counts=np.zeros((i.max()+9,j.max()+9),'int32')
    np.add.at(counts,(i,j),1)
    footprint=(counts>0)&(convolve(counts,np.ones((7,7),int))>=3)
    radius=13 if len(points)<1200 else (9 if len(points)<1700 else 7)
    footprint=binary_fill_holes(binary_closing(footprint,structure=np.ones((radius,radius),bool)))
    tags,n=label(footprint)
    if n==0:return None
    mask=tags==np.argmax(np.bincount(tags.ravel())[1:])+1
    if mask.sum()*STEP**2<45: return None
    trans=from_origin(left,top,STEP,STEP)
    geom=shape(next(shapes(mask.astype('uint8'),mask=mask,transform=trans))[0])
    # Suppress jagged single-pixel perimeter steps while preserving roof setbacks.
    geom=geom.buffer(-.46,join_style='mitre').buffer(.46,join_style='mitre')
    if geom.geom_type!='Polygon': geom=max(sh.get_parts(geom),key=lambda p:p.area)
    local=sh.Polygon(geom.exterior).simplify(.54,preserve_topology=True)
    return sh.transform(local,lambda a:a@rot.T+center)


def roof_samples(xy,points):
    """Fit a local roof plane at each vertex, rejecting isolated height outliers."""
    tree=cKDTree(points[:,:2])
    dist,ids=tree.query(xy,k=min(17,len(points)))
    local=points[ids]
    z=local[:,:,2]
    dz=np.abs(z-np.median(z,axis=1,keepdims=True))
    weights=np.exp(-dist**2/.70**2)*(dz<1.15)
    a=np.concatenate((local[:,:,:2]-xy[:,None,:],np.ones((*z.shape,1))),axis=2)
    lhs=np.einsum('ijk,ijl,ij->ikl',a,a,weights)
    rhs=np.einsum('ijk,ij,ij->ik',a,z,weights)
    plane=np.linalg.solve(lhs+np.eye(3)[None,:,:]*1e-11,rhs[:,:,None])[:,:,0]
    valid=(weights.sum(axis=1)>1)&(np.linalg.norm(plane[:,:2],axis=1)<1.7)
    fitted=np.where(valid,plane[:,2],np.median(z,axis=1))
    fitted=np.clip(fitted,np.percentile(points[:,2],.5),np.percentile(points[:,2],99.85))
    return fitted,dist[:,0]


def mesh(poly,points,spacing,frame=False):
    xy,t,a,b=refine(poly,spacing)
    n=len(xy)
    roof,nearest=roof_samples(xy,points)
    if frame:
        # The second-storey frame existed on 2 January, before CO issuance.
        # Avoid treating a handful of raised end members as the ridge.
        roof[:]=np.percentile(points[:,2],95)
    wall=np.stack((a+n,b+n,b,a+n,b,a),axis=1).reshape(-1,3)
    f=np.vstack((t,t[:,::-1]+n,wall)).astype('i')
    planar=(xy-ORIGIN[:2]).astype('f').astype('d')
    q,r,s=planar[t].transpose(1,0,2)
    area=(r[:,0]-q[:,0])*(s[:,1]-q[:,1])-(r[:,1]-q[:,1])*(s[:,0]-q[:,0])
    assert (area>1e-6).all() and np.min(np.linalg.norm(planar[a]-planar[b],axis=1))>.001
    models=[]
    for pitch in (32,8):
        surface=ground(*xy.T,pitch)
        if (roof-surface).min()<.15:
            raise ValueError('Some measured roof heights intersect the terrain')
        base=surface.min()-.50
        verts=np.vstack((np.c_[xy,roof],np.c_[xy,np.full(n,base)]))
        v=(verts-ORIGIN).astype('f')
        a3,b3,c3=(v.astype(float)-v[0])[f].transpose(1,0,2)
        assert (a3*np.cross(b3,c3)).sum()>0
        models.append(v)
    metrics=dict(roof_z_min_m=float(roof.min()),roof_z_max_m=float(roof.max()),
                 nearest_p95_m=float(np.percentile(nearest,95)),nearest_max_m=float(nearest.max()),
                 height_from_median_grade_m=float(roof.max()-np.median(ground(*xy.T,8))))
    return np.stack(models),f,len(t),metrics


def trees(lots,footprints,returns):
    with np.load('derived/trees.npz') as source:
        pos=source['v'].astype(float)+ORIGIN
        heights=source['h']; radii=source['r']
    area=lots.geometry.union_all()
    inside=np.flatnonzero(sh.contains_xy(area,*pos[:,:2].T))
    roof=footprints.geometry.union_all()
    result=[]
    for idx in inside:
        cx,cy=pos[idx,:2]
        # Test the local modeled site against recent multi-return observations.
        dist=np.hypot(returns[:,0]-cx,returns[:,1]-cy)
        sample=returns[(dist<=3)&(returns[:,2]>=2.5)&(returns[:,2]<=45)]
        sample=sample[~sh.contains_xy(roof.buffer(.5),*sample[:,:2].T)]
        count=len(np.unique(np.floor(sample[:,:2]),axis=0))
        measured=round(float(np.percentile(sample[:,2],90)),3) if count>=4 else None
        close=roof.distance(sh.Point(cx,cy))<radii[idx]
        reason='crown overlaps measured envelope' if close else ('too few elevated return cells' if measured is None else 'supported crown')
        result.append(dict(index=int(idx),current_height_m=round(float(heights[idx]),3),
                           lidar_height_m=measured,multi_cells=count,
                           exclude=bool(close or measured is None),reason=reason))
    return result


def roof_values(polys):
    # Quantize the local aerial measurements into five shared roof materials.
    from rasterio.features import geometry_mask
    colors=[]
    with rasterio.open('derived/clarendon_2025.tif') as src:
        assert src.count>=3 and src.crs.to_epsg()==26915
        a=src.read([1,2,3]).transpose(1,2,0)
        for p in polys:
            inner=p.buffer(-1.4)
            valid=geometry_mask([inner],src.shape,src.transform,invert=True)
            assert valid.sum()>=10
            colors.append(np.median(a[valid],axis=0))
    colors=np.array(colors)
    intensity=colors.mean(axis=1)
    groups=np.digitize(intensity,np.percentile(intensity,[20,40,60,80]))
    palette=[np.median(colors[groups==i],axis=0).round() for i in range(5)]
    return colors,groups,np.array(palette,dtype='uint8')


def write_mesh(blocks,colors,suffix):
    v,f,mat=(np.concatenate(part) for part in zip(*blocks))
    assert np.isfinite(v).all() and len(v)==f.max()+1 and f.min()==0
    edges=np.sort((f.astype('int64')*len(v)+np.roll(f,-1,axis=1)).ravel())
    rev=np.sort((np.roll(f.astype('int64'),-1,axis=1)*len(v)+f).ravel())
    assert np.array_equal(edges,rev) and np.min(np.diff(edges))>0
    a,b,c=v[f].astype(float).transpose(1,0,2)
    areas=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
    assert areas.min()>0 and len(mat)==len(f)
    import trimesh
    obj=trimesh.Trimesh(v,f,process=False)
    assert obj.is_volume and obj.body_count==len(blocks)
    names=['Clarendon roof '+str(i+1) for i in range(len(colors))]+['Clarendon base','Clarendon walls']
    np.savez_compressed(f'derived/clarendon{suffix}.npz',v=v,f=f,mat=mat,names=names,
                         colors=np.vstack((colors,[[108,102,90],[199,185,165]])).astype('uint8'))
    return dict(count=len(blocks),vertices=len(v),triangles=len(f),volume_m3=round(obj.volume,3),
                min_triangle_area_m2=float(areas.min()),unpaired_edges=0)


def main(offline):
    if not offline:download()
    lots,dates,permit_source=permits(offline)
    xyz,canopy,meta=collect()
    blocks=[];missing=[]
    for lot in sorted(lots.itertuples(),key=lambda t:int(t.Lot_Number)):
        number=int(lot.Lot_Number)
        if number not in dates: continue
        polygon=lot.geometry
        inside=sh.contains_xy(polygon.buffer(-.5),*xyz[:,:2].T)
        hits=xyz[inside]
        if len(hits)<200:
            missing.append(number);continue
        if number==37:
            # The elevated wall lines match the July outline. Exclude returns
            # on the western fence and the southwest corner of the parcel.
            hits=hits[(hits[:,0]>389822)&(hits[:,1]>4019526)]
            p=sh.minimum_rotated_rectangle(sh.MultiPoint(hits[:,:2]))
            assert 175<p.area<225 and np.ptp(hits[:,2])>4
        else:
            p=outline(hits,number)
        if p is None:
            missing.append(number);continue
        p=p.intersection(polygon.buffer(-.20))
        assert p.geom_type=='Polygon' and p.is_valid
        hits=hits[sh.contains_xy(p.buffer(.25),*hits[:,:2].T)]
        print('Lot',number,len(hits),round(p.area,1),flush=True)
        assert len(hits)>200 and 45<p.area<900
        blocks.append((number,p,hits))
    assert blocks
    observed,group,palette=roof_values([b[1] for b in blocks])
    details=[]; meshes={};records=[]
    for pitch,spacing,suffix in [(32,1.40,''),(8,.72,'8')]:
        solids=[];offset=0
        for i,(number,p,hits) in enumerate(blocks):
            v,f,n,metrics=mesh(p,hits,spacing,frame=number==37)
            model=v[0 if pitch==32 else 1]
            mats=np.repeat([group[i],5,6],[n,n,len(f)-2*n]).astype('i')
            solids.append((model,f+offset,mats))
            offset+=len(model)
            if pitch==8:
                records.append(dict(Lot_Number=number,geometry=p))
                details.append(dict(lot=number,occupancy_date=dates[number],samples=len(hits),
                                    basis='standing frame, planar upper cap' if number==37 else 'measured roof',
                                    footprint_m2=round(p.area,2),roof_median_rgb=observed[i].tolist(),
                                    **{k:round(val,3) for k,val in metrics.items()}))
        meshes[str(pitch)]=write_mesh(solids,palette,suffix)
    footprint=gpd.GeoDataFrame(records,crs=26915)
    assert abs(footprint.area.sum()-footprint.geometry.union_all().area)<.001
    original=gpd.read_parquet('derived/buildings.parquet')
    assert not original.intersects(footprint.geometry.union_all()).any()
    footprint.to_file('derived/clarendon_footprints.geojson',driver='GeoJSON')
    canopy_check=trees(lots,footprint,canopy)
    summary=dict(survey=meta,permits=permit_source,lots=len(lots),homes=len(blocks),
                 measured_plan_m2=round(footprint.area.sum(),3),unresolved=missing,
                 meshes=meshes,buildings=details,trees=canopy_check)
    REPORT.write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print(len(blocks),'homes',len(canopy_check),'trees checked',
          sum(r['exclude'] for r in canopy_check),'tree removals. Unsupported lots',missing)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--offline',action='store_true')
    main(ap.parse_args().offline)
