"""Build the separate Bentonville West High School survey patch in Centerton."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path

import laspy
import numpy as np
import osmium as osm
from PIL import Image
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from scipy.spatial import cKDTree
import shapely as sh

from georef import utm
from ground import ground
from limits import ORIGIN
from pass1_references import WEST_SHA, WEST_URL
from realtime_check import topology
from structures import refine


BOUNDS=(383104,4026144,384064,4027104)
SURVEY=Path('raw/west/383000_4026000.laz')
PHOTO=Path('raw/pass1photos/west_high_2025.tif')
IMAGE=Path('master/finishes/west.jpg')
PBF=Path('raw/arkansas.osm.pbf')
ORIGIN=np.array(ORIGIN,dtype=float)
BLOCK=np.array([383000.,4026000.])


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def ortho():
    """Resample the original NAIP directly onto the exact terrain bounds."""
    assert digest(PHOTO)==WEST_SHA
    rgb=np.empty((3,1600,1600),'uint8')
    with rasterio.open(PHOTO) as src:
        assert src.crs.to_epsg()==26915 and src.count==3 and src.res==(.6,.6)
        assert sh.box(*src.bounds).contains(sh.box(*BOUNDS))
        tr=from_bounds(*BOUNDS,1600,1600)
        reproject(rasterio.band(src,[1,2,3]),rgb,dst_transform=tr,
                  dst_crs=src.crs,resampling=Resampling.bilinear)
    assert rgb.std()>15 and not np.any((rgb==0).all(axis=0))
    Image.fromarray(rgb.transpose(1,2,0)).save(IMAGE,quality=95,subsampling=0,optimize=True)
    with Image.open(IMAGE) as img:
        assert img.size==(1600,1600) and img.mode=='RGB'
        img.verify()
    return dict(url=WEST_URL,sha256=WEST_SHA,output_sha256=digest(IMAGE),
                output_size=IMAGE.stat().st_size,resolution_m=.60)


def outline():
    # The named school way is a land-use perimeter. Use the building inside.
    source=osm.FileProcessor(str(PBF)).with_locations().with_filter(
        osm.filter.EntityFilter(osm.osm.WAY)).with_filter(osm.filter.IdFilter([651787776,651787802]))
    shapes={}
    records=[]
    for w in source:
        assert w.is_closed() and w.tags.get('amenity')=='school'
        ll=np.array([(n.lon,n.lat) for n in w.nodes])
        poly=sh.Polygon(np.column_stack(utm(*ll.T)))
        assert poly.is_valid
        shapes[w.id]=poly
        records.append(dict(id='w'+str(w.id),version=w.version,timestamp=w.timestamp.isoformat(),
                            building=w.tags.get('building'),area_m2=round(poly.area,3)))
    p=shapes[651787776]
    assert shapes[651787802].contains(p) and sh.box(*BOUNDS).contains(p)
    return p,records


def save(key,v,f,mat,names,colors,bodies=1):
    dest=Path('derived')/(key+'.npz')
    v=v.astype('f')
    f=f.astype('i')
    mat=np.asarray(mat,'i')
    assert len(mat)==len(f) and len(colors)==len(names)
    assert np.array_equal(np.unique(mat),np.arange(len(names)))
    assert topology(v,f)==bodies
    a,b,c=v[f].astype(float).transpose(1,0,2)
    cross=np.cross(b-a,c-a)
    area=.5*np.linalg.norm(cross,axis=1)
    volume=((a-v[0])*cross).sum()/6.
    assert volume>0 and area.min()>0
    np.savez_compressed(dest,v=v,f=f,mat=mat,names=names,colors=np.array(colors,'uint8'))
    with np.load(dest) as d:
        for field,ref in [('v',v),('f',f),('mat',mat),('names',names),('colors',colors)]:
            assert np.array_equal(d[field],ref)
    return dict(solids=bodies,vertices=len(v),triangles=len(f),minimum_area_m2=area.min(),
                volume_m3=round(volume,3),geometry_bytes_u16=v.nbytes+f.size*2)


def terrain(pitch,suffix):
    x0,y0,x1,y1=BOUNDS
    x,y=np.meshgrid(np.arange(x0,x1+1,pitch),np.arange(y0,y1+1,pitch))
    p=np.c_[x.ravel(),y.ravel()]
    z=ground(*p.T,pitch)
    top=np.c_[p,z]
    grid=np.arange(len(top)).reshape(x.shape)
    sw,se,ne,nw=[a.ravel() for a in (grid[:-1,:-1],grid[:-1,1:],grid[1:,1:],grid[1:,:-1])]
    faces=np.column_stack((sw,se,ne,sw,ne,nw)).reshape(-1,3)
    # Ascending SW–NE diagonals coincide with the city terrain interpolation.
    edge=np.r_[grid[0,:-1],grid[:-1,-1],grid[-1,:0:-1],grid[:0:-1,0]]
    prev=np.roll(edge,-1)
    below=top[edge].copy()
    below[:,2]=285.
    assert z.min()>285
    a=np.arange(len(edge))+len(top)
    b=np.roll(a,-1)
    side=np.column_stack((a,b,prev,a,prev,edge)).reshape(-1,3)
    center=np.array([[(x0+x1)*.5,(y0+y1)*.5,285.]])
    base=np.column_stack((b,a,np.full_like(b,a[-1]+1)))
    v=np.vstack((top,below,center))-ORIGIN
    f=np.vstack((faces,side,base))
    mat=np.repeat([0,1],[len(faces),len(side)+len(base)])
    report=save('west_ground'+suffix,v,f,mat,['West terrain','West cut earth'],
                [[255,255,255],[128,102,79]])
    sample=v.astype('f')[faces].astype(float).mean(axis=1)+ORIGIN
    error=np.abs(sample[:,2]-ground(*sample[:,:2].T,pitch))
    assert error.max()<.00001
    report.update(top_faces=len(faces),z_min=z.min(),z_max=z.max(),
                  centroid_max_height_error_m=error.max(),bounds=BOUNDS)
    return report


def cloud():
    from west_cloud import west_cloud
    if not SURVEY.exists():west_cloud()
    assert digest(SURVEY)=='f762f3eb09f10707c59d2b16983c805a7cd1564e0f30517edd299201cd273f26'
    x0,y0,x1,y1=(383410,4026430,383768,4026684)
    points=[]
    first,last=np.inf,-np.inf
    with laspy.open(SURVEY,laz_backend=laspy.LazBackend.Lazrs) as src:
        assert np.allclose(src.header.scales,.01) and not src.header.offsets.any()
        assert 'NAVD88' in src.header.parse_crs().to_wkt()
        count=src.header.point_count
        for p in src.chunk_iterator(500000):
            select=((p.X>=x0*100)&(p.X<x1*100)&(p.Y>=y0*100)&(p.Y<y1*100))
            if not select.any(): continue
            p=p[select]
            c=np.asarray(p.classification)
            valid=((c!=7)&(c!=18)&~np.asarray(p.withheld,bool)&
                   (np.asarray(p.number_of_returns)==1)&(p.Z>25000)&(p.Z<52000))
            first=min(first,p.gps_time.min())
            last=max(last,p.gps_time.max())
            points.append(np.c_[p.X,p.Y,p.Z][valid])
    epoch=datetime(1980,1,6)+timedelta(seconds=1_000_000_000-18)
    def day(t):return (epoch+timedelta(seconds=float(t))).date().isoformat()
    xyz=np.vstack(points)*.01
    above=xyz[:,2]-ground(*xyz[:,:2].T,8)
    hits=xyz[(above>2.3)&(above<35)]
    url=next(url for url in Path('raw/lidar-index.txt').read_text().splitlines()
             if url.endswith('15SUA830260.laz'))
    return hits,dict(tile=url,sha256=digest(SURVEY),count=int(count),start=day(first),end=day(last),
                     single_return=len(xyz),elevated=len(hits))


def validate_roof(model,tri,held):
    """Interpolate actual saved triangles at separately retained pulse locations."""
    pieces=model[tri].astype('d')+ORIGIN
    faces=sh.polygons(pieces[:,:,:2])
    point,face=sh.STRtree(faces).query(sh.points(held[:,:2]),predicate='intersects')
    point,unique=np.unique(point,return_index=True)
    assert len(point)==len(held)>100
    a,b,c=pieces[face[unique]].transpose(1,0,2)
    n=np.cross(b-a,c-a)
    assert n[:,2].min()>1e-6
    q=held[point]
    estimate=a[:,2]-(n[:,:2]*(q[:,:2]-a[:,:2])).sum(axis=1)/n[:,2]
    error=np.abs(estimate-q[:,2])
    return dict(held_out=len(q),median_abs_m=round(float(np.median(error)),3),
                p95_abs_m=round(float(np.percentile(error,95)),3),
                within_50cm=int((error<.50).sum()),within_1m=int((error<1).sum()))


def shell(pitch,suffix,footprint,roof_points,held):
    spacing=2.6 if pitch==32 else 1.12
    xy,roof,a,b=refine(footprint,spacing)
    n=len(xy)
    assert len(roof)>len(a)*2
    tree=cKDTree(roof_points[:,:2])
    dist,index=tree.query(xy,k=11)
    z=np.median(roof_points[index,2],axis=1)
    grade=ground(*xy.T,pitch)
    assert np.min(z-grade)>.35
    base=float(grade.min()-.65)
    model=np.vstack((np.c_[xy,z],np.c_[xy,np.full(n,base)]))-ORIGIN
    wall=np.stack((a+n,b+n,b,a+n,b,a),axis=1).reshape(-1,3)
    f=np.vstack((roof,roof[:,::-1]+n,wall))
    mat=np.repeat([0,1,2],[len(roof),len(roof),len(wall)])
    report=save('west'+suffix,model,f,mat,['West roof','West footing','West walls'],
                [[255,255,255],[131,119,105],[189,160,132]])
    saved=model.astype('f').astype('d')
    tri=saved[roof]+ORIGIN
    horizontal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]
    assert horizontal.min()>0 and abs(horizontal.sum()/2-footprint.area)<.15
    samples=np.concatenate([tri.reshape(-1,3),tri.mean(axis=1)])
    surface=ground(*samples[:,:2].T,pitch)
    clearance=samples[:,2]-surface
    assert clearance.min()>.35 and surface.min()-base>.35
    report.update(spacing_m=spacing,roof_faces=len(roof),grade_m=round(float(np.median(grade)),3),
                  max_roof_m=round(float(z.max()),3),min_roof_m=round(float(z.min()),3),
                  peak_above_median_grade_m=round(float(z.max()-np.median(grade)),3),
                  min_clearance_m=round(float(clearance.min()),3),base_m=round(base,3),
                  embedment_m=round(float(surface.min()-base),3),
                  nearest_p95_m=round(float(np.percentile(dist[:,0],95)),3),
                  nearest_max_m=round(float(dist[:,0].max()),3),test=validate_roof(saved,roof,held))
    return report,saved,roof


def additions(poly,xyz):
    """Trace two new wings identified in NAIP and supported by dense laser returns."""
    coords=np.array(poly.exterior.coords)
    records=[]
    for k,name in [(25,'north'),(51,'west')]:
        edge=coords[k+1]-coords[k]
        length=np.linalg.norm(edge)
        t=edge/length
        n=np.array([t[1],-t[0]])
        delta=xyz[:,:2]-coords[k]
        u,d=delta@t,delta@n
        valid=(d>4)&(d<27)&(u>-4)&(u<length+4)&(xyz[:,2]>418)
        lo,hi=np.percentile(u[valid],[.1,99.9])
        depth=np.percentile(d[valid],99.5)
        assert valid.sum()>10000 and abs(lo)<.6 and abs(hi-length)<.6
        assert 16<depth<21 and 40<length<51
        coords[k:k+2]+=n*depth
        records.append(dict(wing=name,returns=int(valid.sum()),observed_depth_m=depth,
                            attached_edge_m=length,side_residuals_m=[lo,hi-length]))
    result=sh.Polygon(coords)
    assert result.is_valid and result.area>poly.area
    return result,records


def samples(p,xyz):
    roof=xyz[sh.contains_xy(p.buffer(-.35),*xyz[:,:2].T)]
    validation=(np.arange(len(roof))%19==0)&sh.contains_xy(p.buffer(-1),*roof[:,:2].T)
    return roof[~validation],roof[validation]


def details(pitch,suffix,grade):
    """Illustrative trim mounted directly on the saved measured wall segments."""
    from clarendon_trim import TRI
    import facade_uv
    with np.load('derived/west'+suffix+'.npz') as mesh:
        v,f=mesh['v'].astype(float),mesh['f'][mesh['mat']==2]
    uv=facade_uv.chart(v,f,grade-ORIGIN[2])
    pairs=f.reshape(-1,6)
    walls=v[pairs]
    components=[]
    materials=[]
    contact=[]
    names=['West charcoal fascia','West cap flashing','West limestone base',
           'West bronze ribs','West pale trim']
    colors=[[53,64,70],[181,189,190],[156,148,132],[111,88,68],[217,210,197]]
    grade-=ORIGIN[2]

    def add(m,a,b,z0,z1,height,depth):
        # The back and front faces bracket the vertical wall. Test a segment
        # through each exported solid against that wall's actual 3D profile.
        assert 0<a<b<length
        coords=np.empty((8,3),'f')
        rear=-.026-.004*m
        xy=p[:2]+np.array([a,a,b,b])[:,None]*t+np.array([rear,depth,depth,rear])[:,None]*n
        coords[:4,:2]=xy
        coords[4:,:2]=xy
        coords[:4,2]=[z0,z0,z1,z1]
        coords[4:,2]=[z0+height,z0+height,z1+height,z1+height]
        pts=coords.astype(float)
        x=pts[[0,3,4,7]].mean(axis=0)
        y=pts[[1,2,5,6]].mean(axis=0)
        left=(x[:2]-p[:2])@n
        right=(y[:2]-p[:2])@n
        u=x-left*(y-x)/(right-left)
        along=(u[:2]-p[:2])@t
        roof=p[2]+(q[2]-p[2])*along/length
        assert left<-.015 and right>.015 and 0<along<length and base<u[2]<roof
        components.append(coords)
        materials.append(m)
        contact.append(-left)

    for pair,quad in zip(pairs,walls):
        p,q=quad[5],quad[2]
        base=quad[0,2]
        delta=q[:2]-p[:2]
        length=np.linalg.norm(delta)
        t=delta/length
        n=np.array([t[1],-t[0]])
        a,b=.011,length-.011
        if b-a<.07: continue
        l=p[2]+(q[2]-p[2])*a/length
        r=p[2]+(q[2]-p[2])*b/length
        add(0,a,b,l-.38,r-.38,.285,.218)
        add(1,a+.006,b-.006,l-.142,r-.142,.092,.27)
        z0,z1=ground(*(np.stack((p[:2],q[:2]))+ORIGIN[:2]).T,pitch)-ORIGIN[2]
        add(2,a,b,z0+.04,z1+.04,.45,.081)
        if pitch==8:
            add(4,a+.008,b-.008,z0+.491,z1+.491,.086,.125)
        # Fit thin string courses to the same chart used by both renderers.
        for level in range(1,6):
            h=grade+3.3*level-.082
            if min(l,r)-h>.66 and h>max(z0,z1)+1.4:
                add(4,a,b,h,h,.127,.099)
        # Use complete unbroken junctions on sufficiently long wall sections.
        ua,ub=uv[pair[[5,2]],0]
        for u in range(int(np.ceil(min(ua,ub))),int(np.floor(max(ua,ub)))+1):
            if ua==ub or u%2: continue
            s=(u-ua)*length/(ub-ua)
            if .21<s<length-.21:
                h=z0+(z1-z0)*s/length+.48
                cap=min(l,r)-.39
                if cap-h>2.7:
                    add(3,s-.143,s+.143,h,h,cap-h,.144)
                    if pitch==8:add(4,s-.072,s+.072,h+.045,h+.045,cap-h-.084,.177)
    faces=(TRI+np.arange(len(components))[:,None,None]*8).reshape(-1,3)
    result=save('west_details'+suffix,np.vstack(components),faces,
                np.repeat(materials,12),names,colors,len(components))
    result.update(wall_contacts=len(contact),minimum_inset_m=round(float(min(contact)),5),
                  parts=dict(zip(names,np.bincount(materials).tolist())))
    return result


def main():
    p,records=outline()
    xyz,data=cloud()
    p,wings=additions(p,xyz)
    training,testing=samples(p,xyz)
    result=dict(additions=wings,plan_area_m2=p.area,footprints=records,source=data,roof_returns=len(training),
                ortho=ortho(),bounds=BOUNDS,models={})
    for pitch,suffix in [(32,''),(8,'8')]:
        structure,_,_=shell(pitch,suffix,p,training,testing)
        trim=details(pitch,suffix,structure['grade_m'])
        result['models'][str(pitch)]=dict(ground=terrain(pitch,suffix),building=structure,details=trim)
        print(pitch,structure,trim,flush=True)
    Path('reports/west.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
