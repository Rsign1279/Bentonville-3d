"""Produce closed, textured roof and foundation meshes from the fused inventory."""
import json
from pathlib import Path

import geopandas as gpd
import mapbox_earcut as ear
import numpy as np
import rasterio as rio
import shapely as sh
from scipy.spatial import Delaunay, cKDTree

from ground import ground
from limits import ORIGIN

OFFSET=np.array(ORIGIN)
TILE=1024
FRONTS={
    'w577226262': ('courthouse',(391651.035816,4025970.734153),(391650.308868,4025941.298111)),
    'w211198877': ('walmart_museum',(391553.832201,4025936.380731),(391553.647750,4025961.789738)),
}


def footprint(p,spacing):
    p=sh.orient_polygons(sh.remove_repeated_points(p,tolerance=.005))
    if spacing: p=sh.segmentize(p,spacing)
    rings=[np.asarray(r.coords)[:-1,:2] for r in [p.exterior,*p.interiors]]
    end=np.cumsum(list(map(len,rings)),dtype='uint32')
    xy=np.vstack(rings)
    a=np.arange(len(xy))
    b=a+1
    b[end-1]=np.r_[0,end[:-1]]
    return xy,end,a,b


def refine(p, spacing):
    xy,ends,a,b=footprint(p,spacing)
    if spacing:
        # An interior point must be far enough from each constrained edge that
        # neither its circumcircle nor a sliver can replace a boundary segment.
        lo=xy.min(axis=0)+spacing*.47
        hi=xy.max(axis=0)
        x,y=np.meshgrid(np.arange(lo[0],hi[0],spacing),np.arange(lo[1],hi[1],spacing))
        mask=sh.contains_xy(p.buffer(-.56*spacing),x,y)
        pts=np.vstack((xy,np.column_stack((x[mask],y[mask]))))
        t=Delaunay(pts-pts[0]).simplices
        t=t[sh.contains_xy(p,*pts[t].mean(axis=1).T)]
        if len(t)==2*len(pts)-len(a)-2+2*len(p.interiors):
            edges=np.sort(np.stack((t,np.roll(t,-1,axis=1)),axis=2).reshape(-1,2),axis=1)
            keys,cnt=np.unique(edges[:,0].astype('int64')*len(pts)+edges[:,1],return_counts=True)
            correct=np.minimum(a,b)*len(pts)+np.maximum(a,b)
            if np.array_equal(keys[cnt==1],np.sort(correct)) and cnt.max()<=2:
                return pts,t,a,b
        # A concave corner can invalidate an unconstrained Delaunay edge.
        # Retain all boundary edges using GEOS, inserting interior points
        # by conforming bisection of shared edges on the remaining long spans.
        tris=sh.orient_polygons(sh.get_parts(sh.constrained_delaunay_triangles(sh.segmentize(p,spacing))))
        tri=sh.get_coordinates(tris).reshape(-1,4,2)[:,:3].reshape(-1,2)
        dist,t=cKDTree(xy).query(tri)
        if dist.max()<.001:
            t=t.reshape(-1,3)
            for _ in range(15):
                other=np.roll(t,-1,axis=1)
                edges=np.sort(np.stack((t,other),axis=2).reshape(-1,2),axis=1)
                keys,rev=np.unique(edges[:,0].astype('int64')*len(xy)+edges[:,1],return_inverse=True)
                i,j=keys//len(xy),keys%len(xy)
                length=np.linalg.norm(xy[i]-xy[j],axis=1)
                winner=length[rev.reshape(-1,3)].max(axis=1)
                mask=(length>spacing*1.65)
                if not mask.any():break
                # Only bisect an edge that is longest on both incident faces.
                good=length[rev]>=np.repeat(winner,3)-1e-7
                mask[rev[~good]]=False
                if not mask.any():break
                lookup=np.full(len(i),-1)
                lookup[mask]=np.arange(mask.sum())+len(xy)
                mid=lookup[rev].reshape(-1,3)
                multi=(mid>=0).sum(axis=1)>1
                if multi.any():
                    mask[rev.reshape(-1,3)[multi,1:].ravel()]=False
                    lookup[:]=-1
                    lookup[mask]=np.arange(mask.sum())+len(xy)
                    mid=lookup[rev].reshape(-1,3)
                xy=np.vstack((xy,(xy[i[mask]]+xy[j[mask]])*.5))
                rows,cols=np.where(mid>=0)
                u,w,z=t[rows,cols],t[rows,(cols+1)%3],t[rows,(cols+2)%3]
                v=mid[rows,cols]
                t=np.vstack((t[(mid<0).all(axis=1)],np.column_stack((u,v,z)),np.column_stack((v,w,z))))
            return xy,t,a,b
        xy,ends,a,b=footprint(p,None)
    t=ear.triangulate_float64(xy,ends).reshape(-1,3).astype(int)
    return xy,t,a,b


def measured(xy,poly,dsm,ref,features,style):
    x0,y0,x1,y1=poly.bounds
    l,r=int(x0),int(x1)+1
    s,n=int(y0),int(y1)+1
    z=dsm.read(1,window=dsm.window(l,s,r,n))
    i,j=np.where(np.isfinite(z))
    x=l+j+.5
    y=n-i-.5
    vals=z[i,j]
    valid=sh.contains_xy(poly.buffer(-.75),x,y)
    q25,q90=features.p25,features.p90
    if np.isfinite(q25) and not style:
        valid &= (vals>ref+q25-1.35)&(vals<ref+q90+1.25)
    else:
        valid &= (vals>ref+1.8)&(vals<ref+36)
    if valid.sum()<8:return None
    tree=cKDTree(np.column_stack((x[valid],y[valid])))
    distance,idx=tree.query(xy,k=5)
    values=vals[valid][idx]
    roof=np.median(values,axis=1)
    if np.median(distance[:,0])>6:return None
    # Discard local tree spikes without changing the closure of the mesh.
    if style:
        lim=np.percentile(vals[valid],99.5)
        roof=np.clip(roof,ref+1.8,lim)
    return roof


def wall_uv(xy,a,b,z,floor,grade,tag):
    # Four vertices per wall edge in a metric material chart.
    u0=np.zeros(len(a))
    u1=np.linalg.norm(xy[b]-xy[a],axis=1)/3.8
    v0=np.full(len(a),(floor-grade)/3.3)
    va=(z[a]-grade)/3.3
    vb=(z[b]-grade)/3.3
    custom=np.zeros(len(a),bool)
    if tag in FRONTS:
        image,pt,end=FRONTS[tag]
        axis=np.subtract(end,pt)
        p=xy[:len(a)]-pt
        u=p@axis/np.dot(axis,axis)
        on=(np.abs(p[:,0]*axis[1]-p[:,1]*axis[0])<.3*np.linalg.norm(axis)) & (u>=-.02) & (u<=1.02)
        custom=on[a]&on[b]
        u0[custom]=u[a[custom]]
        u1[custom]=u[b[custom]]
        # Chart each planar bay at constant scale, independently of its neighbors.
        band_z=np.maximum(z[a[custom]],z[b[custom]])-grade
        v0[custom]=(floor-grade)/band_z
        va[custom]=(z[a[custom]]-grade)/band_z
        vb[custom]=(z[b[custom]]-grade)/band_z
    uv=np.stack((u0,v0,u1,v0,u1,vb,u0,v0,u1,vb,u0,va),axis=1).reshape(-1,3,2)
    return uv,custom.repeat(2)


def main():
    styles=json.loads(Path('derived/styles.json').read_text())
    zones=gpd.read_file('derived/roofzones.geojson')
    df=gpd.read_parquet('derived/buildings.parquet')
    old=rio.open('derived/dsm2015.tif')
    modern=Path('derived/dsm.tif').exists()
    current=rio.open('derived/dsm.tif') if modern else old
    tilemap={tuple(t):k for k,t in enumerate(np.load('derived/ground8.npz')['tiles'])}
    ntiles=len(tilemap)
    labels=['base','siding','sandstone','brick','industrial','courthouse','walmart_museum']
    labels+=['roof_'+n for n in ('grey','dark','silver','copper','white','gravel','glass')]
    labels+=list(styles)
    def mid(key):return ntiles+labels.index(key)
    blocks=[]
    partial=[]
    rows=[]
    summary=[]
    missing=[]
    vi=0
    for k,row in enumerate(df.itertuples()):
        tag=row.identifier
        source=str(row.height_source)
        height=row.height
        style=styles.get(tag)
        poly=row.geometry.simplify(.008,preserve_topology=True)
        if style and 'north_limit_2015' in style:
            # Separate the undocumented height of the post-survey extension.
            area=sh.box(391000,4026000,393000,style['north_limit_2015'])
            partial.extend(sh.get_parts(poly.difference(area)))
            poly=poly.intersection(area)
            df.at[k,'geometry']=poly
        if style and style.get('min_year',2015)>2015 and source.startswith('lidar2015'):
            source='microsoft'
            height=row.ms_height if row.ms_height>=1.8 else np.nan
        probe=sh.get_coordinates(sh.segmentize(poly,6.0))
        grades=ground(*probe.T)
        grade=float(np.median(grades))
        floor=float(grades.min()-.5)
        special=bool(style)
        measure=source in ('lidar','lidar2015') and np.isfinite(height)
        if special and source!='lidar' and style['min_year']==2015 and not measure:
            measure=True
        if not np.isfinite(height) and not measure:
            missing.append(k)
            continue
        spacing=None
        if special:spacing=1.25 if poly.area<35000 else 2.0
        elif measure and poly.area>35:
            spacing=5.0 if poly.area<1000 else 9.
        xy,roof,a,b=refine(poly,spacing)
        floor=min(floor,float(ground(*xy.T).min())-.5)
        sample=None
        if spacing and measure:
            sample=measured(xy,poly,current if source=='lidar' or tag=='r8240824' else old,grade,row,style)
        if tag=='r8240824' and sample is not None:
            # Preserve both survey vintages around the pond. The northern
            # expansion was not present in the historical LiDAR.
            source='site_mixed'
            height=float(np.percentile(sample,75)-grade)
        if special and sample is not None and source not in ('lidar','lidar2015','site_mixed'):
            source='site_2015'
            height=float(np.percentile(sample,75)-grade)
        if not np.isfinite(height):
            missing.append(k)
            continue
        top=grade+height
        if sample is not None:
            roof_z=np.maximum(sample-np.percentile(sample,75)+top,grade+max(1.0,height*.24))
        else:roof_z=np.full(len(xy),top)
        if tag in FRONTS:
            # Rectify the street parapet bands from the surveyed front profile.
            _,pt,end=FRONTS[tag]
            axis=np.subtract(end,pt)
            rel=xy-pt
            u=rel@axis/np.dot(axis,axis)
            use=(np.abs(rel[:,0]*axis[1]-rel[:,1]*axis[0])<.1*np.linalg.norm(axis))&(u>=-.01)&(u<=1.01)
            if tag=='w577226262':
                roof_z[use]=409.65
            else:
                y=xy[use,1]
                roof_z[use]=grade+np.where(y<4025948,14.5,np.where(y<4025952,13,10))
            top=float(np.percentile(roof_z,75))
            height=top-grade
        if tag=='w912841368':
            # Nearby tree canopy is above the measured Compton roof. Use
            # only the highest single return in the 2 m inset as upper bound.
            with np.load('raw/lidar/391000_4026000.npz') as las:
                vals=las['dsm']
                jj,ii=np.where((las['multiple']==0)&np.isfinite(vals))
                inside=sh.contains_xy(poly.buffer(-2),391000.5+ii,4026999.5-jj)
                limit=float(vals[jj[inside],ii[inside]].max())
                print('Compton upper limit',limit)
                assert 394<limit<396
                roof_z=np.minimum(roof_z,limit)
        if tag=='r8240824':
            # Trim basement exposure at the hill exit, and preserve the site datum.
            roof_z=np.maximum(roof_z,ground(*xy.T)+.10)
            top=float(np.percentile(roof_z,75))
            height=top-grade
        # Reproduce the same vertices in reverse winding on the horizontal base.
        nv=len(xy)
        verts=np.vstack((np.column_stack((xy,roof_z)),np.column_stack((xy,np.full(nv,floor)))))
        side=np.column_stack((a+nv,b+nv,b,a+nv,b,a)).reshape(-1,3)
        faces=np.vstack((roof,roof[:,::-1]+nv,side))
        uv=np.zeros((len(faces),3,2),'f')
        idx=np.full(len(faces),mid('base'),'i')
        center=xy[roof].mean(axis=1)
        if special:
            idx[:len(roof)]=mid('roof_'+style['roof'])
            for z in zones[zones.identifier==tag].itertuples():
                idx[:len(roof)][sh.contains_xy(z.geometry,*center.T)]=mid('roof_'+z.material)
            uv[:len(roof)]=(xy[roof]-xy[0])/6
            facade=tag
        else:
            key=(center.mean(axis=0)//TILE*TILE).astype(int)
            idx[:len(roof)]=tilemap.get(tuple(key),mid('roof_grey'))
            uv[:len(roof)]=(xy[roof]-key)/TILE
            facade=('industrial' if poly.area>2100 or row.type in ['warehouse','industrial'] else
                    'sandstone' if height>9 else 'brick' if poly.area>325 else 'siding')
        wall,custom=wall_uv(xy,a,b,roof_z,floor,grade,tag)
        uv[-len(side):]=wall
        idx[-len(side):]=mid(facade)
        if custom.any():idx[-len(side):][custom]=mid(FRONTS[tag][0])
        if special:
            summary.append(dict(identifier=tag,name=style['name'],vertices=nv,source=source,
                                height_m=round(height,3),roof_min=round(float(roof_z.min()),2),
                                roof_max=round(float(roof_z.max()),2),front=int(custom.sum()),
                                surface=sample is not None))
        blocks.append(((verts-OFFSET).astype('f'),(faces+vi).astype('i'),idx,uv))
        rows.append((k,floor,top,grade,source,height,vi,nv,sample is not None))
        vi+=2*nv
    v,f,mat,uv=(np.concatenate(arrays) for arrays in zip(*blocks))
    out=df.iloc[[r[0] for r in rows]].copy()
    for col,values in zip(['base_z','top_z','grade_z','height_source','height','v0','n_roof','measured_roof'],
                          list(zip(*rows))[1:]):
        out[col]=values
    assert (out.base_z<out.grade_z).all() and out.height.gt(0).all()
    np.savez('derived/structures.npz',v=v,f=f,mat=mat,uv=uv,labels=labels)
    out.to_parquet('derived/modeled.parquet',index=False)
    misses=df.iloc[missing]
    xyz,ring=sh.get_coordinates(sh.get_exterior_ring(list(misses.geometry)+partial),return_index=True)
    np.savez('derived/unresolved.npz',v=(np.column_stack((xyz,ground(*xyz.T)))-OFFSET).astype('f'),
             counts=np.bincount(ring))
    report=dict(footprints=len(df),solids=len(out),unresolved=len(missing),
                sources=out.height_source.value_counts().to_dict(),shaped_roofs=int(out.measured_roof.sum()),
                area_m2=float(out.area.sum()),landmarks=summary,
                sites_without_heights=[styles[k]['name'] for k in styles if k not in set(out.identifier)])
    Path('reports/structures.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)
    print('Material histogram',dict(zip(labels,np.bincount(mat,minlength=ntiles+len(labels))[ntiles:].tolist())))


if __name__=='__main__':
    main()
