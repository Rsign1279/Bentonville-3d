"""Add registered street trees and aerial-supported crowns to the retained city forest."""

import gzip
import hashlib
import json
from pathlib import Path
import resource

import cv2
import geopandas as gpd
import numpy as np
import rasterio as rio
from rasterio.features import rasterize
from rasterio.windows import from_bounds
from scipy.spatial import cKDTree
import shapely as sh

from ground import ground
from limits import ORIGIN, limits
from paving import routes, strips

HERE = Path('derived')
REPORT = Path('reports')
XY = np.array(ORIGIN[:2])
SIZE = (1000,1000)
RECORD = np.dtype([('x','<i2'),('y','<i2'),('kind','u1'),('extent','u1')])


def read(name):
    g = gpd.read_parquet(HERE/(name+'.parquet'))
    assert g.crs.to_epsg()==26915
    return g


def index(polygons):
    return sh.STRtree(np.asarray(polygons,dtype=object))


def layers():
    soil = read('landuse')
    no = soil.leisure.isin(['swimming_pool','pitch','playground','bleachers','outdoor_seating',
                             'track','fitness_station','construction','splash_pad;ice_rink'])
    no |= soil.landuse.isin(['construction','farmland','greenhouse_horticulture','farmyard'])
    no |= soil.natural.isin(['beach','wetland'])
    park = soil.leisure.isin(['park','garden','dog_park','golf_course'])
    # The two recently surveyed districts have separate site-specific work.
    clarendon = gpd.read_file(HERE/'clarendon_limits.geojson').to_crs(26915).geometry.union_all()
    forbidden = [*soil[no].geometry,sh.box(389840,4021080,390180,4021560),clarendon]
    roads = routes()
    deck = strips(roads)
    way = roads.deck.isin(['walk','bike','trail']).to_numpy()
    return dict(roof=index(read('buildings').geometry),water=index(read('water').geometry),
                restricted=index(forbidden),pavement=index(deck),path=index(deck[way]),
                street=index(deck[~way]),park=index(soil[park].geometry),
                rock=index(soil[soil.natural=='bare_rock'].geometry))


def gather_pins():
    city=read('trees')
    osm=read('pois')
    osm=osm.loc[osm.natural=='tree']
    xy=np.vstack([sh.get_coordinates(s.geometry) for s in [city,osm]])
    needle=np.r_[city.NAME.isin(['Eastern White Pine','Alaska-Cedar']),
                  osm.tags.str.contains('needleleaf',na=False)].astype('uint8')
    oid=np.r_[city.OBJECTID.to_numpy(),osm.osm_id.str[1:].astype('int64').to_numpy()]
    return xy,oid,needle,len(city)


def raster(tree,box,tr):
    sub=tree.query(box)
    if not len(sub):return np.zeros(SIZE,'uint8')
    return rasterize(tree.geometries[sub],out_shape=SIZE,transform=tr,dtype='uint8',all_touched=True)


def blur(a,n):
    return cv2.blur(a.astype('f'),(n,n))


def pick_cells(mask,score,pitch,x,y,kind):
    """Select the strongest qualifying response per sampling cell, never an unmeasured offset."""
    u,v=np.where(mask)
    if not len(u):return np.empty((0,4))
    key=(u//pitch)*(1000//pitch+1)+v//pitch
    value=score[u,v]
    order=np.lexsort((-value,key))
    first=np.r_[True,np.diff(key[order])!=0]
    chosen=order[first]
    a,b=u[chosen],v[chosen]
    exposure=np.clip(blur(mask,5)[a,b],.1,1)
    extent={1:5+7*exposure,2:4+6*exposure,3:2+4*exposure}[kind]
    return np.c_[x+b+.5,y+999.5-a,np.full(len(a),kind),extent.round()]


def process_tile(key,source,dem,photo,city,trees,pins):
    x,y=map(int,key.split('_'))
    bounds=(x,y,x+1000,y+1000)
    box=sh.box(*bounds)
    w=from_bounds(*bounds,dem.transform)
    tr=dem.window_transform(w)
    mask=rasterize([city],out_shape=SIZE,transform=tr,dtype='uint8').astype(bool)
    rgb=photo.read(window=from_bounds(*bounds,photo.transform),out_shape=(3,*SIZE),
                   resampling=rio.enums.Resampling.bilinear,boundless=True)
    r,g,b=rgb.astype('f')
    valid=(g>18)&(r>13)&(b>10)
    value=(r+g+b)/3
    green=(2*g-r-b>11)&(g>r-4)&(g>b+4)&valid
    strong=(g>r+2)&(2*g-r-b>18)&(g>b+11)&valid
    shade=(value<119)&(value>34)&(g>=r-5)&(g>=b-6)
    foliage=green|shade
    light=blur(value,7)
    texture=np.sqrt(np.maximum(0,blur(value*value,7)-light*light))
    leaf=blur(foliage,5)
    green_fraction=blur(green,7)
    near_stalk=blur(shade,7)
    with np.load(source) as z:
        surf=z['dsm']-dem.read(1,window=w)
        multiple=z['multiple'].astype(bool)
        modern=int(z['year'])>2015
    # Prioritize well-supported multi-return maxima. A single tall return
    # over a lawn or utility line is not sufficient evidence.
    high=np.isfinite(surf)&(surf>2.2)&(surf<40)
    layer=np.where(high&multiple,surf,0).astype('f')
    spread=cv2.dilate(layer,np.ones((5,5),'uint8'))
    count=blur(layer>0,7)*49
    nearby=cv2.dilate(layer,np.ones((7,7),'uint8'))
    low=cv2.erode(np.where(layer>0,layer,50).astype('f'),np.ones((7,7),'uint8'))
    apex=(layer>=3.2)&(layer==nearby)&(count>= (5.8 if modern else 1.85))&((nearby-low)>.65)
    apex &= mask&(leaf>.31)&(green_fraction>.10)&(near_stalk>.12)&(texture>7)
    jj,ii=np.where(apex)
    active=np.flatnonzero((pins[:,0]>=x)&(pins[:,0]<x+1000)&(pins[:,1]>=y)&(pins[:,1]<y+1000))
    xy=np.vstack([pins[active],np.column_stack((x+ii+.5,y+999.5-jj))])
    codes=np.r_[active,np.full(len(jj),-1,dtype=int)]
    c=np.floor(xy[:,0]-x).astype(int)
    a=np.floor(y+1000-xy[:,1]).astype(int).clip(0,999)
    heights=spread[a,c]
    reliable=(heights>2.25)&(count[a,c]>=1.85)&(nearby[a,c]-low[a,c]>.42)
    # Inventory coordinates receive priority over offset canopy peaks. Confirm
    # present foliage and reject bare modern returns with no plant signature.
    spectral=(leaf[a,c]>.21)&(green_fraction[a,c]>.045)&(near_stalk[a,c]>.055)&(texture[a,c]>8)
    possible=(codes<0)|spectral|(reliable&(leaf[a,c]>.25)&(green_fraction[a,c]>.06))
    if modern:
        possible &= (reliable|(codes<0)|((blur(high,5)[a,c]>.15)&spectral))
    kind=np.where(reliable| (codes<0), 1 if modern else 2, 3)
    # Radius from local foliage support. Limit apparent width in dense stands
    # using observed tree height, footprint clearance and neighbor spacing.
    radius=np.sqrt(blur(foliage,7)[a,c]*49/np.pi)
    scores=np.c_[xy,codes,kind,heights,radius,leaf[a,c]]
    scores=scores[possible]
    # Low-cover samples, with padded rasterized building, water, athletics
    # and access masks. A separate vector test uses the exact sample points.
    wet=raster(trees['water'],box,tr)
    barred=wet.copy()
    for k in ['roof','restricted','pavement']:
        barred |= raster(trees[k],box,tr)
    clear=mask&(cv2.dilate(barred,np.ones((3,3),'uint8'))==0)
    grass=clear&strong&(leaf>.66)&(light>91)&(light<182)&(texture<13)&(nearby<2.3)
    shrub=clear&green&(green_fraction>.58)&(leaf>.64)&(near_stalk>.18)&(texture>10)&(texture<34)
    shrub &= (spread>2.2)&(spread<4.6)&(nearby<5.2)
    stony=(raster(trees['rock'],box,tr)>0)|(cv2.dilate(wet,np.ones((11,11),'uint8'))>0)
    stone=clear&stony&(np.abs(g-r)<11)&(np.abs(g-b)<19)&(value>111)&(value<204)&(texture>10)&(green_fraction<.32)
    habitats=np.vstack([pick_cells(grass,2*g-r-b,16,x,y,1),
                        pick_cells(shrub,texture*green_fraction,8,x,y,2),
                        pick_cells(stone,texture,5,x,y,3)])
    return scores,habitats


def nearest(tree,xy,maxd):
    ids,d=tree.query_nearest(sh.points(xy),return_distance=True,all_matches=False,max_distance=maxd)
    result=np.full(len(xy),float(maxd))
    result[ids[0]]=d
    return result


def scan(city,trees,pins):
    # Use the manifest selection, excluding unverified extra tiles in the cache.
    infile=json.loads((REPORT/'infill.json').read_text())['tiles']
    modern=json.loads((REPORT/'forest.json').read_text())['modern_tiles']
    paths={p.stem:p for p in Path('raw/ept').glob('*.npz')}
    paths.update({key:Path('raw/infill')/(key+'.npz') for key in infile})
    paths.update({key:Path('raw/lidar')/(key+'.npz') for key in modern})
    chosen=[]
    habitat=[]
    with rio.open(HERE/'dem.tif') as dem,rio.open(HERE/'naip_2025.tif') as photo:
        assert photo.crs.to_epsg()==dem.crs.to_epsg()==26915
        for i,(k,source) in enumerate(sorted(paths.items())):
            x,y=map(int,k.split('_'))
            if not city.intersects(sh.box(x,y,x+1000,y+1000)):continue
            cand,plants=process_tile(k,source,dem,photo,city,trees,pins)
            chosen.append(cand)
            habitat.append(plants)
            if i%20==0:print('tile',i,k,'trees',sum(map(len,chosen)),'habitat',sum(map(len,habitat)),flush=True)
    return np.vstack(chosen),np.vstack(habitat),len(chosen)


def without_intersections(xy,trees,margin,keys):
    p=sh.points(xy)
    good=np.ones(len(xy),bool)
    for key in keys:
        pairs=trees[key].query(p,predicate='dwithin',distance=margin)
        good[pairs[0]]=False
    return good


def select(samples,trees,city,old,pins,ids,needle,n_city):
    report={'base_stems':len(old['v']),'candidates':len(samples)}
    old_xy=old['v'][:,:2].astype(float)+XY
    base=cKDTree(old_xy)
    xy=samples[:,:2]
    good=sh.contains_xy(city,*xy.T)
    good &= base.query(xy)[0]>3.55
    good &= without_intersections(xy,trees,.63,['pavement','water','restricted'])
    report['after_center_exclusion']=int(good.sum())
    scores=samples[good]
    xy=scores[:,:2]
    roof=nearest(trees['roof'],xy,5.)
    keep=roof>1.
    scores,roof=scores[keep],roof[keep]
    xy=scores[:,:2]
    pin=scores[:,2].astype(int)
    kind=scores[:,3].astype(int)
    h=scores[:,4].copy()
    rad=scores[:,5].copy()
    proxy=(kind==3)
    assert np.all(pin[proxy]>=0)
    h[proxy]=rad[proxy]*np.median(old['h']/old['r'])
    # A new crown may not reach a building or overlap a retained crown.
    # Search all original crowns capable of reaching a new one.
    dist=roof-.22
    for i in range(0,len(xy),4096):
        segment=xy[i:i+4096]
        pairs=cKDTree(segment).sparse_distance_matrix(base,15.,output_type='ndarray')
        np.minimum.at(dist[i:i+4096],pairs['i'],pairs['v']-old['r'][pairs['j']]-.08)
    rad=np.minimum.reduce([rad,dist,.46*h])
    used=[]
    taken=cKDTree(xy)
    # Reject stale sparse peaks on weak 2025 foliage and implausibly thin crowns.
    minimum=np.maximum(.82,.15*h)
    keep=(rad>=minimum)&(h>2.55)&(h<40)
    keep &= (pin>=0)|(kind!=2)|((scores[:,6]>=.56)&(h>=4.0))
    # Reserve a first pass for spatially dispersed trees, preferring
    # inventoried sites and highly visible park, road and trail edges.
    eligible=np.flatnonzero(keep)
    urban=(nearest(trees['pavement'],xy[eligible],20.)<20.)|(nearest(trees['park'],xy[eligible],1.)==0)
    cell=(xy[eligible,0]//32).astype('i8')*1000000+(xy[eligible,1]//32).astype('i8')
    order=np.lexsort((-scores[eligible,6],kind[eligible],~urban,cell))
    i=np.arange(len(order))
    depth=np.empty_like(i)
    depth[order]=i-np.maximum.accumulate(np.where(np.r_[True,np.diff(cell[order])!=0],i,0))
    rank=eligible[np.lexsort((xy[eligible,0],-scores[eligible,6],kind[eligible],~urban,depth,pin[eligible]<0))]
    for i in rank:
        if not keep[i]:continue
        used.append(i)
        ix=taken.query_ball_point(xy[i],rad[i]+4.1)
        d=np.linalg.norm(xy[ix]-xy[i],axis=1)
        rad[ix]=np.where(d>0,np.minimum(rad[ix],d-rad[i]-.08),rad[ix])
        keep[ix]&=(d>3.5)&(rad[ix]>=minimum[ix])
        # Keep all input sites and stay below the GLB writer's reduction threshold.
        if len(used)+len(old['v'])>=115000:break
    ix=np.asarray(used)
    xy,h,rad,pin,kind=xy[ix],h[ix],rad[ix],pin[ix],kind[ix]
    classes=np.zeros(len(xy),dtype='uint8')
    classes[pin>=0]=needle[pin[pin>=0]]
    more=dict(v=np.column_stack([xy,ground(*xy.T)])-ORIGIN,h=h,r=rad,c=classes)
    result={k:np.concatenate([old[k],more[k].astype(old[k].dtype)]) for k in old}
    local=HERE/'full_trees.npz'
    np.savez(local,**result)
    with np.load(local) as data:
        for k in old:
            assert np.array_equal(data[k][:len(old[k])],old[k])
            assert np.array_equal(data[k],result[k])
        assert len(data['v'])<=115000
    merged=result['v'].astype(float)+ORIGIN
    all_xy=merged[:,:2]
    actual=all_xy[len(old_xy):]
    assert sh.contains_xy(city,*actual.T).all()
    zerr=np.abs(merged[len(old_xy):,2]-ground(*actual.T))
    assert zerr.max()<.001 and np.isfinite(h).all() and np.isfinite(rad).all()
    assert without_intersections(actual,trees,.60,['pavement','water','restricted']).all()
    assert (nearest(trees['roof'],actual,5.)>rad+.15).all()
    alltrees=cKDTree(all_xy)
    sep=alltrees.query(actual,k=2)[0][:,1]
    assert sep.min()>3.49
    min_gap=np.inf
    for i in range(0,len(actual),4096):
        pairs=cKDTree(actual[i:i+4096]).sparse_distance_matrix(alltrees,15.,output_type='ndarray')
        matches=pairs[pairs['v']>0]
        if len(matches):
            gap=matches['v']-rad[matches['i']+i]-result['r'][matches['j']]
            min_gap=min(min_gap,float(gap.min()))
    assert min_gap>.05 and np.min(rad/h)>=.14999
    city_pins=pins[:n_city]
    before,after=(idx.query(city_pins)[0] for idx in (base,alltrees))
    report.update(
        stems=len(merged),added=len(actual),needleleaf_added=int(classes.sum()),
        instance_limit_reached=bool(len(result['v'])==115000),
        city_trees=int(((pin>=0)&(pin<n_city)).sum()),osm_trees=int((pin>=n_city).sum()),
        airborne_peaks=int((pin<0).sum()),height_from_b24=int((kind==1).sum()),
        height_from_2015=int((kind==2).sum()),height_from_crown_proxy=int((kind==3).sum()),
        city_catalog_size=n_city,within_2m_before=int((before<2).sum()),
        within_2m_after=int((after<2).sum()),within_5m_after=int((after<5).sum()),
        within_15m_of_street=int((nearest(trees['street'],actual,15.)<15.).sum()),
        within_15m_of_trail_or_path=int((nearest(trees['path'],actual,15.)<15.).sum()),
        inside_park=int((nearest(trees['park'],actual,1.)==0).sum()),
        km_cells_with_additions=len(np.unique(np.floor(actual/1000),axis=0)),
        max_ground_error_m=float(zerr.max()),min_spacing_m=float(sep.min()),
        min_new_crown_gap_m=float(min_gap),trunk_exclusion_failures=0,roof_overlaps=0,
        height_p05_p50_p95_m=np.percentile(h,[5,50,95]).tolist(),
        radius_p05_p50_p95_m=np.percentile(rad,[5,50,95]).tolist(),
        city_ids_sha256=hashlib.sha256(ids[pin[(pin>=0)&(pin<n_city)]].astype('<i8').tobytes()).hexdigest())
    print('Trees',report,flush=True)
    return alltrees,report


def habitat(samples,trees,city,stems):
    pts=samples[:,:2]
    keep=sh.contains_xy(city,*pts.T)
    keep &= stems.query(pts)[0]>1.45
    keep &= without_intersections(pts,trees,1.28,['pavement','roof','water','restricted'])
    pts=samples[keep]
    # Remove neighboring cell-edge duplicates. Give the sparse shoreline
    # and shrub observations precedence over grass samples.
    rank=np.lexsort((pts[:,1],pts[:,0],-pts[:,3],-pts[:,2]))
    xy=pts[:,:2]
    keep=np.ones(len(xy),bool)
    index2=cKDTree(xy)
    for i in rank:
        if keep[i]:
            keep[index2.query_ball_point(xy[i],2.45)]=False
            keep[i]=True
    pts=pts[keep]
    loc=pts[:,:2]-XY
    n=len(pts)
    records=np.empty(n,dtype=RECORD)
    records['x'],records['y']=np.rint(loc*2).T
    records['kind'],records['extent']=pts[:,2:].T
    out=REPORT/'habitat.bin'
    records.tofile(out)
    assert out.stat().st_size==n*6
    saved=np.fromfile(out,dtype=RECORD)
    assert np.array_equal(saved,records)
    assert np.array_equal(np.c_[saved['x'],saved['y']]*.5,loc)
    assert set(saved['kind'])=={1,2,3}
    assert np.all((saved['extent']>0)&(saved['extent']<=12))
    np.savez_compressed(HERE/'habitat.npz',x=saved['x'].astype('f')*.5,
                        y=saved['y'].astype('f')*.5,kind=saved['kind'],
                        extent=saved['extent'].astype('f')*.1)
    compressed=gzip.compress(out.read_bytes(),compresslevel=5,mtime=0)
    assert gzip.decompress(compressed)==saved.tobytes()
    with np.load(HERE/'habitat.npz') as check:
        for k,factor in [('x',.5),('y',.5),('kind',1.),('extent',.1)]:
            assert np.allclose(check[k],saved[k]*factor,rtol=0,atol=1e-7)
    count=np.bincount(records['kind']).tolist()
    return {'samples':n, 'grass':count[1], 'shrubs':count[2], 'rock_candidates':count[3],
            'gzip_roundtrip_bytes':len(compressed),'bytes':out.stat().st_size, 'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
            'minimum_spacing_m':float(cKDTree(loc).query(loc,k=2)[0][:,1].min())}


def main():
    cv2.setNumThreads(1)
    with rio.Env(GDAL_CACHEMAX=64*1024**2):
        city=limits()
        sh.prepare(city)
        trees=layers()
        pins,ids,needle,n_city=gather_pins()
        samples,patches,n=scan(city,trees,pins)
        with np.load(HERE/'current_trees.npz') as data:
            old={k:data[k] for k in data.files}
        alltrees,report=select(samples,trees,city,old,pins,ids,needle,n_city)
        report['airborne_tiles']=n
        report['habitat']=habitat(patches,trees,city,alltrees)
        print('Habitat',report['habitat'],flush=True)
        (REPORT/'plantings.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Peak resident KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=='__main__':
    main()
