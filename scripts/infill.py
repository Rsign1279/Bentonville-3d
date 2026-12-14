"""Turn additional USGS 3DEP roof measurements into closed Bentonville solids."""
from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib
import io
import json
import shutil

import geopandas as gpd
import laspy
import numpy as np
import shapely as sh
import rasterio as rio

from ground import ground
import lidar

CACHE = Path('raw/infill')
REPORT = Path('reports/infill.json')
ORIGIN = np.array([391000., 4025000., 350.])


def inventory():
    all_b = gpd.read_parquet('derived/buildings.parquet')
    done = gpd.read_parquet('derived/modeled.parquet')
    missing = all_b.loc[~all_b.identifier.isin(done.identifier)].copy()
    return missing.reset_index(drop=True), done


def candidate_tiles():
    missing, _ = inventory()
    x = (missing.centroid.x//1000).astype(int)*1000
    y = (missing.centroid.y//1000).astype(int)*1000
    score = (1+missing.area.clip(upper=6000)/1300).groupby([x,y]).sum().sort_values(ascending=False)
    return [f'{e}_{n}' for e,n in score.index if not Path(f'raw/lidar/{e}_{n}.npz').exists()]


def reduce_laz(payload, target):
    """As in lidar.reduce_tile, with transient in-memory LAZ and no source file writes."""
    x,y = map(int,target.stem.split('_'))
    top = np.zeros(1_000_000, np.int32)
    multi = np.zeros(1_000_000, bool)
    first, last, count = np.inf, -np.inf, 0
    with laspy.open(io.BytesIO(payload), laz_backend=laspy.LazBackend.Lazrs) as src:
        assert np.allclose(src.header.scales,.01) and not src.header.offsets.any()
        assert 'NAVD88' in src.header.parse_crs().to_wkt()
        for p in src.chunk_iterator(500_000):
            col, row = p.X//100-x, y+999-p.Y//100
            c = np.asarray(p.classification)
            valid = ((c!=7)&(c!=18)&~np.asarray(p.withheld,bool)&
                     (col>=0)&(col<1000)&(row>=0)&(row<1000)&(p.Z>25000)&(p.Z<52000))
            idx = row[valid]*1000+col[valid]
            np.maximum.at(top,idx,p.Z[valid])
            multi[idx[np.asarray(p.number_of_returns)[valid]>1]]=True
            count+=len(p)
            first=min(first,p.gps_time.min())
            last=max(last,p.gps_time.max())
        assert count==src.header.point_count and top.any()
    epoch = datetime(1980,1,6)+timedelta(seconds=1_000_000_000-18)
    start = (epoch+timedelta(seconds=float(first))).date()
    end = (epoch+timedelta(seconds=float(last))).date()
    z = top.reshape((1000,1000)).astype('float32')*.01
    z[z==0]=np.nan
    tmp=target.with_suffix('.working')
    with tmp.open('wb') as fp:
        np.savez_compressed(fp,dsm=z,multiple=multi.reshape(z.shape),year=start.year,
                            start=start.isoformat(),end=end.isoformat(),points=count,
                            sha256=hashlib.sha256(payload).hexdigest())
    tmp.replace(target)


def urls():
    return {f'{x}_{y}':url for x,y,url in lidar.sources(verify_index=True)}


def fetch(keys):
    CACHE.mkdir(exist_ok=True,parents=True)
    links=urls()
    def download(key):
        dest=CACHE/f'{key}.npz'
        if dest.exists(): return
        if shutil.disk_usage('.').free < 5_000_000_000: raise RuntimeError('Insufficient space')
        from usgs_laz import fetch_tile
        # Four supplemental tiles also supply the detailed site processors.
        common={'389000_4021000':'bcc','390000_4021000':'bcc',
                '389000_4019000':'clarendon','390000_4019000':'clarendon'}
        site=Path('raw')/common[key]/(key+'.laz') if key in common else None
        digest=keys[key]['sha256'] if isinstance(keys,dict) else None
        if site and site.is_file():
            data=site.read_bytes()
            if digest:assert hashlib.sha256(data).hexdigest()==digest
        else:
            data=fetch_tile(links[key],digest)
            if site:
                site.parent.mkdir(parents=True,exist_ok=True)
                site.write_bytes(data)
        reduce_laz(data,dest)
        print('Reduced',key,len(data),dest.stat().st_size,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(download,keys))



def historic_samples(pixels, expected=None):
    """Rasterize newly chosen EPT nodes only inside the existing DEM grid."""
    import ept
    import pyproj
    index={}
    root=CACHE/'ept'
    keys=sorted(expected) if expected is not None else sorted(p.stem for p in root.glob('*.laz'))
    west,south,east,north=lidar.grid()
    y,x,_=pixels
    width=east-west
    ids=(y.astype('int64')*width+x)
    data={}
    for cx,cy,_ in lidar.sources():
        key=f'{cx}_{cy}'
        src=Path('raw/ept')/(key+'.npz')
        if not src.exists():continue
        with np.load(src) as tile:
            xx=x+west-cx
            yy=y-north+cy+1000
            i=np.where((xx>=0)&(xx<1000)&(yy>=0)&(yy<1000))[0]
            if i.size:
                data[key]=(i,tile['dsm'][yy[i],xx[i]],tile['multiple'][yy[i],xx[i]])
    z=np.zeros(len(x),dtype='float32')
    mult=np.zeros(len(x),bool)
    for i,high,m in data.values():
        z[i]=np.nan_to_num(high)
        mult[i]=m
    order=np.argsort(ids)
    ordered_ids=ids[order]
    tr=pyproj.Transformer.from_crs(3857,26915,always_xy=True)
    for key in keys:
        path=root/(key+'.laz')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if expected:assert expected[key]['sha256']==digest
        las=laspy.read(path,laz_backend=laspy.LazBackend.Lazrs)
        index[key]=dict(sha256=digest,points=int(las.header.point_count))
        # First filter to this node's XY bounds and skip unrelated points.
        xx,yy=tr.transform(np.asarray(las.x),np.asarray(las.y))
        h=np.asarray(las.z)
        cls=np.asarray(las.classification)
        hits=((cls!=7)&(cls!=18)&(~np.asarray(las.withheld,bool))&(h>250)&(h<520)
              &(xx>=west)&(xx<east)&(yy>=south)&(yy<north))
        p=(north-1-yy[hits].astype('int64'))*width+xx[hits].astype('int64')-west
        i=np.searchsorted(ordered_ids,p).clip(max=len(z)-1)
        keep=ordered_ids[i]==p
        j=order[i[keep]]
        np.maximum.at(z,j,h[hits][keep].astype('f'))
        mult[j[np.asarray(las.number_of_returns)[hits][keep]>1]]=True
    z[mult|(z==0)]=np.nan
    return z,index


def download_ept(index):
    import ept
    ept_dir=CACHE/'ept'
    ept_dir.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage('.').free<5e9:raise RuntimeError('Insufficient space')
    def get(key):
        p=ept_dir/(key+'.laz')
        if p.exists():return
        body=ept.request('ept-data/'+key+'.laz').content
        assert hashlib.sha256(body).hexdigest()==index[key]['sha256']
        p.write_bytes(body)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(get,index))


def observations(missing, keys, expected=None, ept_nodes=None):
    from buildings import lidar_pixels, sample_grid, surface_stats
    with rio.open('derived/dem.tif') as dem:
        transform, shape = dem.transform,dem.shape
        w,n=map(int,(transform.c,transform.f))
    pixels=lidar_pixels(missing.geometry.array,transform)
    y,x,starts=pixels
    terrain=sample_grid(Path('derived/dem.tif'),pixels,transform,shape)
    z=np.full(len(y),np.nan,dtype='float32')
    manifest={}
    links=urls()
    for key in keys:
        east,north=map(int,key.split('_'))
        path=CACHE/(key+'.npz')
        r,c=n-north-1000,east-w
        idx=np.where((y>=r)&(y<r+1000)&(x>=c)&(x<c+1000))[0]
        with np.load(path) as data:
            assert int(data['year'])>=2024
            if expected: assert str(data['sha256'])==expected[key]['sha256']
            mask=~data['multiple'][y[idx]-r,x[idx]-c]
            i=idx[mask]
            z[i]=data['dsm'][y[i]-r,x[i]-c]
            manifest[key]=dict(url=links[key],start=str(data['start']),end=str(data['end']),
                               points=int(data['points']),sha256=str(data['sha256']))
    stats,counts=surface_stats(z-terrain,starts,missing.area.values,True)
    history,ept_index=historic_samples(pixels,ept_nodes)
    past_stats,past_counts=surface_stats(history-terrain,starts,missing.area.values,False)
    old=(past_counts>=4)&np.isfinite(past_stats[:,2])&(counts==0)&(missing.lidar_cells.values==0)
    old &= (past_counts / np.maximum(1,np.diff(starts))) >= .10
    old &= (past_stats[:,2]>=1.95)&(past_stats[:,3]-past_stats[:,0]<5.5)
    stats[old]=past_stats[old]
    selector=np.repeat(old,np.diff(starts))
    z[selector]=history[selector]
    return manifest,starts,stats,old,z,terrain,np.column_stack((w+x+.5,n-y-.5)),ept_index


def make_solid(p, observed_xy, observed_z, high):
    from structures import refine
    from scipy.spatial import cKDTree
    poly=p.simplify(.008,preserve_topology=True)
    spacing=None if p.area<50 else (5 if p.area<1500 else 8)
    xy,roof,a,b=refine(poly,spacing)
    quality=False
    heights=np.full(len(xy),high)
    if spacing and len(observed_z)>=10:
        distances, indices=cKDTree(observed_xy).query(xy,k=5)
        if np.percentile(distances[:,0],90)<5:
            heights=np.median(observed_z[indices],axis=1)
            quality=True
    pts=sh.get_coordinates(sh.segmentize(poly,1.0))
    allxy=np.vstack((xy,pts))
    levels=np.stack([ground(*allxy.T,pitch) for pitch in [32,8]])
    # A footprint is withheld when low roof contours conflict with the ground.
    if heights.min()<=levels.max()+.15:
        if high<=levels.max()+.15: return None
        heights[:]=high
        quality=False
    floor=levels.min(axis=1)-.5
    n=len(xy)
    wall=np.column_stack((a+n,b+n,b,a+n,b,a)).reshape(-1,3)
    faces=np.vstack((roof,roof[:,::-1]+n,wall))
    materials=np.repeat([0,1,2],[len(roof),len(roof),len(wall)])
    vertices=np.stack([np.vstack((np.c_[xy,heights],np.c_[xy,np.full(n,h)]))-ORIGIN for h in floor]).astype('f')
    topxy=vertices[0,:n,:2].astype(float)
    q,r,s=topxy[roof].transpose(1,0,2)
    cross=(r[:,0]-q[:,0])*(s[:,1]-q[:,1])-(r[:,1]-q[:,1])*(s[:,0]-q[:,0])
    if cross.min()<=1e-7:return None
    sides=np.linalg.norm(topxy[a]-topxy[b],axis=1)
    if sides.min()<.001:return None
    for v in vertices:
        q,r,s=(v.astype(float)-v[0])[faces].transpose(1,0,2)
        assert (q*np.cross(r,s)).sum()>0
    return vertices,faces,materials,quality,float(heights.min()),float(heights.max())


def build(keys, expected=None, ept_nodes=None):
    missing, done=inventory()
    manifest,starts,stats,old,z,terrain,xy,ept_index=observations(missing,keys,expected,ept_nodes)
    styles=json.loads(Path('derived/styles.json').read_text())
    geom=missing.geometry.array
    valid=np.where(np.isfinite(stats[:,2]))[0]
    modeled=sh.STRtree(done.geometry.array)
    accepted=sh.STRtree(geom[valid])
    emitted=set()
    blocks=[]; records=[]; rejects={}; offset=0
    for idx in valid:
        row=missing.iloc[idx]; p=geom[idx]
        def skip(reason):
            rejects[reason]=rejects.get(reason,0)+1
        a,b=starts[idx:idx+2]
        q25,_,q75,q90=stats[idx]
        h=z[a:b]-terrain[a:b]
        mask=(h>=max(1.5,q25-1.35))&(h<=q90+1.25)
        if mask.sum()<4 or mask.sum()<(b-a)*(.075 if old[idx] else .25):
            skip('low_support');continue
        if row.identifier in styles and (old[idx] or mask.sum()<(b-a)*.48):
            skip('low_landmark_support');continue
        if row['type'] in ('construction','ruins','terrace','roof','pavilion'):
            skip('open_or_uncertain_structure');continue
        if any(p.intersection(done.geometry.iloc[k]).area>.001 for k in modeled.query(p)):
            skip('prior_overlap');continue
        if any(k in emitted and p.intersection(geom[k]).area>.001 for k in valid[accepted.query(p)]):
            skip('infill_overlap');continue
        pts=xy[a:b][mask]
        obs=z[a:b][mask]
        high=float(np.percentile(obs,75))
        obj=make_solid(p,pts,obs,high)
        if obj is None:
            skip('terrain_or_degeneracy');continue
        v,f,mat,measured,low,top=obj
        blocks.append((v,f+offset,mat))
        offset+=v.shape[1]
        emitted.add(idx)
        records.append(dict(id=row.identifier,name=row['name'],campaign=('2015' if old[idx] else 'B24'),area=round(p.area,3),samples=int(mask.sum()),
                            support=round(float(mask.mean()),4),q75_agl_m=round(float(q75),3),
                            z_min_m=round(low,3),z_max_m=round(top,3),relief=measured))
    assert blocks, 'No supported infill buildings'
    v=np.concatenate([b[0] for b in blocks],axis=1)
    f=np.concatenate([b[1] for b in blocks]).astype('i')
    mat=np.concatenate([b[2] for b in blocks]).astype('i')
    edge=np.sort((f.astype(np.int64)*v.shape[1]+np.roll(f,-1,axis=1)).ravel())
    opposite=np.sort((np.roll(f.astype(np.int64),-1,axis=1)*v.shape[1]+f).ravel())
    assert np.array_equal(edge,opposite) and (np.diff(edge)>0).all()
    metrics={}
    for model,target in zip(v,['infill','infill8']):
        q,r,s=model[f].astype('d').transpose(1,0,2)
        cross=np.cross(r-q,s-q)
        area_min=float(np.min(np.linalg.norm(cross,axis=1))*.5)
        assert area_min>0
        volume=float(np.sum(q*cross)/6)
        assert volume>0
        metrics[target]=dict(signed_volume_m3=round(volume,3),min_face_area_m2=area_min)
        np.savez_compressed('derived/'+target+'.npz',v=model,f=f,mat=mat,
                            names=np.array(['Survey roof','Foundation','Infill walls']),
                            colors=np.array([[148,147,144],[107,101,90],[202,192,178]],dtype='uint8'))
    report=dict(tiles=manifest,ept_nodes=ept_index,historical=sum(r['campaign']=='2015' for r in records),prior=len(done),inventory=len(done)+len(missing),new=len(records),
                total=len(records)+len(done),remaining=len(missing)-len(records),
                area_m2=round(sum(r['area'] for r in records),1),
                variable_roofs=sum(r['relief'] for r in records),vertices=v.shape[1],faces=len(f),
                rejected_after_height_screen=rejects,checks=metrics,buildings=records)
    print({k:v for k,v in report.items() if k not in ('tiles','buildings','ept_nodes')})
    REPORT.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--offline',action='store_true')
    ap.add_argument('--select-cache',action='store_true',help='Use only the tiles in raw/infill, replacing the selection manifest')
    args=ap.parse_args()
    if args.select_cache:
        build(sorted(p.stem for p in CACHE.glob('*.npz')))
    else:
        pinned=json.loads(REPORT.read_text())['tiles']
        pinned_ept=json.loads(REPORT.read_text())['ept_nodes']
        if not args.offline:
            fetch(pinned)
            download_ept(pinned_ept)
        build(sorted(pinned),pinned,pinned_ept)
