"""Recover observed crossing marks and parking activity from Arkansas ADOP 2023."""
import json
from pathlib import Path

import cv2
import geopandas as gpd
import numpy as np
import rasterio as rio
import shapely as sh
from rasterio.windows import Window, from_bounds
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks

from ground import ground
from limits import ORIGIN

COLORS = np.array([(242,239,218),(184,141,107),(30,38,48),(239,238,225),
                   (143,154,166),(117,47,37),(51,87,137),(24,37,46),(27,27,30),
                   (150,151,146),(237,185,42)],dtype=np.uint8)
NAMES = ['Crossing • thermoplastic','Crossing • pavers','Charcoal enamel','Ivory enamel',
         'Silver enamel','Red enamel','Blue enamel','Vehicle glazing','Tire rubber','Wheel hub','Crossing • yellow road marking']
ZERO=np.array([391000.,4025000.])


def crossing_bars(src, a, b):
    # Resampling improves peak localization, not the source's spatial resolution.
    L=np.linalg.norm(b-a)
    if not (4<=L<=60): return []
    u=(b-a)/L
    v=np.array([-u[1],u[0]])
    s=np.arange(0,L,.08)
    t=np.arange(-3.2,3.21,.08)
    xy=a+np.outer(s,u)+np.outer(t,v)[:,None,:]
    x,y=xy.transpose(2,0,1)
    x=(x-src.bounds.left)/src.res[0]-.5
    y=(src.bounds.top-y)/src.res[1]-.5
    j,i=int(x.min())-3,int(y.min())-3
    w=Window(j,i,int(x.max())+5-j,int(y.max())+5-i)
    rgb=src.read(window=w).transpose(1,2,0)
    val=cv2.remap(rgb,(x-j).astype('f'),(y-i).astype('f'),cv2.INTER_LINEAR)
    raw=val.min(axis=2).astype(float)
    best=[]
    for offset in (0,-.6,.6,-1.2,1.2):
        q=raw[abs(t-offset)<.55].mean(axis=0)
        # Find only bright bars with dark gaps in the expected direction.
        p,stat=find_peaks(q,prominence=17,width=(3,13),height=142,distance=8,wlen=31)
        if len(p)<3: continue
        for group in np.split(np.arange(len(p)),np.where(np.diff(p)>25)[0]+1):
            if len(group)<3 or np.std(np.diff(p[group]))>4: continue
            centers=p[group]
            good=(centers>7)&(centers<len(s)-8)
            group=group[good]
            if len(group)<3:continue
            centers=p[group]
            half=round(np.median(np.diff(centers))*.46)
            mid=np.median(raw[:,centers],axis=1)
            dark=np.median((raw[:,np.maximum(0,centers-half)]+raw[:,np.minimum(len(s)-1,centers+half)])/2,axis=1)
            support=gaussian_filter1d(mid-dark,1.25)>12
            i=np.argmin(abs(t-offset))
            if not support[i]:continue
            l=r=i
            while l>0 and support[l-1]:l-=1
            while r<len(t)-1 and support[r+1]:r+=1
            if not 1.32<t[r]-t[l]<5.6:continue
            candidate=[]
            for k in group:
                if (raw[l:r,p[k]]>135).mean()<.70:continue
                d=s[p[k]]
                h=stat['widths'][k]*.08*.5
                candidate.append(np.array([a+(d+sg*h)*u+bias*v for sg,bias in
                                 [(-1,t[l]),(1,t[l]),(1,t[r]),(-1,t[r])]]))
            if len(candidate)>len(best):best=candidate
    return best if len(best)>=3 else []


def crossing_footprints():
    paths=gpd.read_parquet('derived/roads.parquet')
    marked={}
    with rio.open('derived/ortho.tif') as src:
        for r in paths[paths.footway.eq('crossing') | paths.cycleway.eq('crossing')].itertuples():
            mode=json.loads(r.tags).get('crossing:markings')
            if mode not in ('yes','zebra','ladder','ladder:skewed','surface'):continue
            a,b=np.asarray(r.geometry.coords)[[0,-1],:2]
            if mode=='surface':
                # Only crossings verified as pavers around the central square.
                if r.surface!='paving_stones' or np.linalg.norm((a+b)/2-ZERO-[599,957])>100:continue
                u=(b-a)/np.linalg.norm(b-a)
                v=np.array([-u[1],u[0]])*1.18
                marked[r.osm_id]=(1,[np.array([a-v,b-v,b+v,a+v])-ZERO])
            else:
                bars=crossing_bars(src,a,b)
                if bars:marked[r.osm_id]=(0,[xy-ZERO for xy in bars])
    return marked


# Local easting, northing and observed finish code, traced on the ADOP grid.
# Cars parked on each diagonal rank have a common long axis and similar extent.
PARK=[
    (-52,4.85,1.86,[(576.5,999.4,2),(580.2,998.8,2),(583.3,999.1,3),(586.8,999.1,3),
                    (589.9,998.9,3),(593.4,999.1,5),(596.7,999.2,3),(600.1,999.2,4),
                    (604,998.6,2),(607.4,998.6,2),(610.6,998.6,2),(613.8,998.5,3)]),
    (-60,4.95,1.88,[(582.2,984.9,3),(585.5,984.9,3),(588.7,984.8,3),(591.9,984.8,3),
                    (595.2,984.9,4),(598.2,984.9,3),(601.6,984.7,2),(604.7,984.7,4),
                    (607.9,984.6,3),(610.9,984.5,3),(614.4,984.5,2),(617.4,984.5,4),(620.5,984.5,2)]),
    (-58,4.9,1.86,[(576.9,934.7,3),(582.8,934.3,2),(586.0,934.4,4),(589.0,934.2,3),
                   (592.2,934.2,4),(595.4,934.1,4),(598.5,934.3,6),(601.9,934.4,2),
                   (605.1,933.9,2),(608.0,933.9,3),(611.4,933.8,2),(614.6,934,2)]),
    (89,4.78,1.82,[(561.1,978,3),(560.6,971.6,3),(560.3,964.3,5),(560.0,955.7,4),
                   (569.8,975.4,4),(569.8,967.4,3),(569.8,961.0,2),(569.6,938,2),
                   (635.6,908.4,2),(635.5,901.7,5),(568.8,1010.6,3),(627.6,981.4,2)]),
    (0,4.9,1.88,[(584.4,928.6,3),(593.1,928.4,3),(604.2,928.1,3),(633.9,991.6,4)])]


def vehicle_height():
    observed=[]
    with rio.open('derived/dsm.tif') as top,rio.open('derived/dem.tif') as terrain:
        for x,y,w,h in [(580,982,42,5),(575,996,41,5),(577,932,41,5)]:
            win=from_bounds(391000+x,4025000+y,391000+x+w,4025000+y+h,top.transform)
            dz=top.read(1,window=win)-terrain.read(1,window=win)
            observed.extend(dz[(dz>1.05)&(dz<2.20)])
    return round(float(np.median(observed)),3),len(observed)

def yellow_lines():
    """Visible yellow features near arterial axes with long continuous support."""
    from paving import routes
    roads=routes()
    scores=[]
    rows=roads.loc[roads.highway.isin(['primary','secondary','tertiary','trunk','motorway'])]
    for r in rows.itertuples():
        geo=r.geometry
        if geo.length<10:continue
        stops=np.arange(.35,geo.length-.35,.56)
        pts,prev,nxt=[sh.get_coordinates(sh.line_interpolate_point(geo,stops+k))
                      for k in (0,-.30,.30)]
        tangent=nxt-prev
        normal=tangent[:,::-1]*[-1.,1.]
        normal/=np.maximum(1e-6,np.linalg.norm(normal,axis=1,keepdims=True))
        lateral=np.arange(-min(7.,r.width_m*.5-.2),min(7.,r.width_m*.5-.2),.12)
        if not len(lateral):continue
        for i in range(0,len(pts),340):
            q=pts[i:i+340]
            band=q[:,None,:]+normal[i:i+340,None]*lateral[None,:,None]
            scores.append((int(q[0,0]//300),int(q[0,1]//300),r.osm_id,band))
    lines=[]
    with rio.open('derived/ortho.tif') as src:
        for *_,oid,band in sorted(scores,key=lambda t:t[:2]):
            x,y=band.transpose(2,0,1)
            x=(x-src.bounds.left)/src.res[0]-.5
            y=(src.bounds.top-y)/src.res[1]-.5
            j,i=int(x.min())-2,int(y.min())-2
            w=Window(j,i,int(x.max())+4-j,int(y.max())+4-i)
            rgb=src.read(window=w).transpose(1,2,0)
            vals=cv2.remap(rgb,(x-j).astype('f'),(y-i).astype('f'),cv2.INTER_LINEAR)
            red,green,blue=vals.astype(float).transpose(2,0,1)
            hits=(red>125)&(red>blue+36)&(green>blue+18)&(red>green-5)&(red<green+65)
            strength=np.where(hits, np.minimum(red-blue,green-blue)*.75+(red-blue)*.25,-1)
            valid=(hits.sum(axis=1)>=1)&(hits.sum(axis=1)<14)
            k=np.where(valid)[0]
            if len(k)<13:continue
            peaks=strength[k].argmax(axis=1)
            centers=band[k,peaks]
            split=(np.diff(k)>2)|(np.linalg.norm(np.diff(centers,axis=0),axis=1)>1.24)
            for group in np.split(np.arange(len(k)),np.where(split)[0]+1):
                if len(group)<13:continue
                xy=centers[group]
                length=np.linalg.norm(xy[-1]-xy[0])
                if length<7 or len(group)*.56<length*.82:continue
                geo=sh.LineString(xy-ZERO).simplify(.27)
                if geo.length/length>1.05 or len(geo.coords)>max(3,length*.4):continue
                lines.append((oid,geo.buffer(.075,cap_style='flat',join_style='bevel')))
    return lines


class Builder:
    def __init__(self,pitch):
        from paving import grid_set
        self.pitch=pitch
        self.lines=grid_set(pitch)
        self.v,self.f,self.mat=[],[],[]
        self.count=0
        self.solids=0
        self.volumes=[]
        self.contacts=[]

    def add(self,v,f,mat):
        v=v.astype('f')
        a,b,c=v[f].transpose(1,0,2).astype(float)
        signed=np.einsum('ij,ij->i',a-v[0],np.cross(b-v[0],c-v[0])).sum()/6
        assert signed>1e-8,(signed,v[:3])
        self.volumes.append(float(signed))
        self.v.append(v)
        self.f.append(f+self.count)
        self.mat.append(np.broadcast_to(mat,len(f)))
        self.count+=len(v)
        self.solids+=1

    def overlay(self,poly,mat):
        from paving import TOP,triangulate
        from shapely.affinity import translate
        abs_poly=translate(poly,*ZERO)
        x,y=np.floor(np.array(abs_poly.bounds[:2])/self.pitch)*self.pitch
        tri=triangulate(sh.multipolygons([abs_poly]),x,y,self.lines)
        unique,idx=np.unique(np.rint((tri.reshape(-1,2)-ZERO)*1000).astype('i'),axis=0,return_inverse=True)
        xy=unique/1000.
        faces=idx.reshape(-1,3)
        if not len(faces):return False
        a,b,c=xy[faces].transpose(1,0,2)
        det=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(b[:,1]-a[:,1])
        if min(abs(det))<1e-6:return False
        faces[det<0]=faces[det<0,::-1]
        edges=faces[:,[[0,1],[1,2],[2,0]]].reshape(-1,2)
        _,ind,n=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True,return_index=True)
        i,j=edges[ind[n==1]].T
        if n.max()>2 or len(np.unique(i))!=len(i):return False
        k=len(xy)
        side=np.column_stack((i,i+k,j+k,i,j+k,j)).reshape(-1,3)
        f=np.vstack((faces,faces[:,::-1]+k,side))
        plane=ground(*(xy+ZERO).T,self.pitch)-350+TOP['road']
        top,under=(.016,.046) if mat==1 else (.004,.002)
        v=np.vstack((np.column_stack((xy,plane+top)),np.column_stack((xy,plane-under))))
        self.add(v,f,mat)
        return True

    def vehicle(self,x,y,theta,length,width,height,paint,decks):
        rad=np.deg2rad(theta)
        u=np.array([np.cos(rad),np.sin(rad)])
        n=np.array([-u[1],u[0]])
        def local(px,py):return [x,y]+np.outer(px,u)+np.outer(py,n)
        points=local(length*np.array([-.31,-.31,.31,.31]),width*np.array([-.433,.433,-.433,.433]))
        pads=ground(*(points+ZERO).T,self.pitch)-350+decks(points)
        base=np.linalg.lstsq(np.column_stack((points-[x,y],np.ones(4))),pads,rcond=None)[0]
        def emit(xy,z,f,mat):
            elevation=(xy-[x,y])@base[:2]+base[2]+z
            self.add(np.column_stack((xy,elevation)),f,mat)
        def shell(stations,color,roof):
            # Chamfered octagons, joined with a sealed floor and roof.
            perim=np.array([[-.83,-1],[.83,-1],[1,-.74],[1,.74],[.83,1],[-.83,1],[-1,.74],[-1,-.74]])
            p=np.vstack([np.column_stack((perim*[sx*length/2,sy*width/2]+[dx*length,0],np.full(8,dz*height)))
                         for sx,sy,dx,dz in stations])
            cap=np.array([[0,i,i+1] for i in range(1,7)])
            i=np.arange(len(p)-8)
            j=i//8*8+(i+1)%8
            f=np.vstack((cap[:,::-1],np.column_stack((i,j,j+8,i,j+8,i+8)).reshape(-1,3),cap+len(p)-8))
            m=np.full(len(f),color)
            m[-len(cap):]=roof
            emit(local(p[:,0],p[:,1]),p[:,2],f,m)
        shell([(.94,.91,0,.14),(1.,1.,0,.37),(.965,.96,0,.60)],paint,paint)
        shell([(.70,.93,-.044,.58),(.45,.78,-.077,.962),(.426,.756,-.076,1.)],7,paint)
        radius=width*.176
        for q,contact in zip(points,pads):
            # Ring axis points to the passenger side. The y axis and z cross
            # product determine winding of the two end caps.
            t=np.arange(12)*np.pi/6
            outer=np.outer(np.cos(t),u)*radius
            # Smaller hubs share the annular tire side edges exactly.
            rings=[(.58,-.155),(1.,-.139),(1.,.139),(.58,.155)]
            tire=np.vstack([q+outer*scale+delta*n for scale,delta in rings])
            z=contact+radius-.018+np.concatenate([scale*radius*np.sin(t) for scale,_ in rings])
            cap=np.array([[0,i,i+1] for i in range(1,11)])
            i=np.arange(36);j=i//12*12+(i+1)%12
            f=np.vstack((cap,np.column_stack((i,j+12,j,i,i+12,j+12)).reshape(-1,3),cap[:,::-1]+36))
            mat=np.full(len(f),8)
            mat[:10]=9;mat[-10:]=9
            self.add(np.column_stack((tire,z)),f,mat)
            self.contacts.append(float(z.min()-contact))

    def save(self):
        v=np.concatenate(self.v)
        f=np.concatenate(self.f).astype('i')
        mat=np.concatenate(self.mat).astype('i')
        edges=f[:,[[0,1],[1,2],[2,0]]].reshape(-1,2)
        directed=edges[:,0].astype(np.int64)*len(v)+edges[:,1]
        reverse=edges[:,1].astype(np.int64)*len(v)+edges[:,0]
        assert np.array_equal(np.sort(directed),np.sort(reverse))
        assert len(np.unique(directed))==len(directed)
        a,b,c=v[f].transpose(1,0,2).astype(float)
        area=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
        assert area.min()>0 and np.isfinite(v).all()
        assert mat.min()>=0 and mat.max()<len(COLORS)==len(NAMES)
        out=Path('derived/markings'+('8' if self.pitch==8 else '')+'.npz')
        np.savez(out,v=v,f=f,mat=mat,colors=COLORS,names=NAMES)
        with np.load(out) as r:
            for k,x in [('v',v),('f',f),('mat',mat)]:assert np.array_equal(x,r[k])
        return dict(pitch_m=self.pitch,vertices=len(v),faces=len(f),solids=self.solids,
                    smallest_face_m2=float(area.min()),least_volume_m3=min(self.volumes),
                    unmatched_edges=0,repeated_edges=0,wheel_contacts=len(self.contacts),
                    highest_wheel_above_support_m=max(self.contacts))


def check_deck(pitch):
    """Independent topology and height checks against serialized street faces."""
    import trimesh
    from paving import TOP
    suffix='' if pitch==32 else '8'
    with np.load('derived/markings'+suffix+'.npz') as data:
        v,f,mat=(data[k] for k in ('v','f','mat'))
    mesh=trimesh.Trimesh(vertices=v,faces=f,process=False)
    assert mesh.is_volume and mesh.is_winding_consistent and mesh.is_watertight
    with np.load('derived/paving'+suffix+'.npz') as deck:
        tri=deck['v'][deck['f'][deck['mat']==0],:2]
    roads=sh.STRtree(sh.polygons(tri))
    sel=(np.isin(mat,[0,1,10]))&(mesh.face_normals[:,2]>.1)
    p=mesh.triangles_center[sel]
    a,_=roads.query(sh.points(p[:,:2]),predicate='intersects')
    assert len(np.unique(a))==len(p)
    z=ground(*(p[:,:2]+ORIGIN[:2]).T,pitch)-350+TOP['road']
    expected=np.where(mat[sel]==1,.016,.004)
    error=max(abs(p[:,2]-z-expected))
    assert error<.001
    return dict(body_count=int(mesh.body_count),volume_m3=float(mesh.volume),
                supported_upper_centroids=len(p),max_height_error_m=float(error))


def main():
    from paving import routes,areas,TOP
    from shapely.affinity import translate
    marked=crossing_footprints()
    print('Candidate crossing ways',len(marked),flush=True)
    lines=yellow_lines()
    print('Yellow runs',len(lines),flush=True)
    polygons=[]
    vehicle_patches=[]
    for x,y,j,g in areas(routes()):
        if j==0:polygons.extend(sh.get_parts(translate(g,*-ZERO)))
        if g.intersects(sh.box(391545,4025895,391640,4026015)):
            vehicle_patches.append((list(TOP.values())[j],translate(g,*-ZERO)))
    print('Paving polygons',len(polygons),flush=True)
    def decks(xy):
        h=np.zeros(len(xy))
        for offset,g in vehicle_patches:
            h[sh.intersects_xy(g,*xy.T)]=offset
        return h
    index=sh.STRtree(polygons)
    shapes=[]
    marked_ids=set()
    def append(oid,shape,m):
        ids=index.query(shape,predicate='intersects')
        if not len(ids):return
        support=sh.union_all(index.geometries[ids])
        geom=sh.set_precision(shape.intersection(support).buffer(-.005,join_style='mitre'),.003)
        for p in sh.get_parts(geom):
            if p.area<.15 or (m==0 and p.area<.50*shape.area):continue
            shapes.append((oid,m,p))
    for oid,(m,bars) in marked.items():
        for xy in bars:append(oid,sh.Polygon(xy),m)
    for oid,shape in lines:append(oid,shape,10)
    others=sh.STRtree([p for _,_,p in shapes])
    used=set()
    builders=[Builder(32),Builder(8)]
    numbers=np.zeros(11,dtype=int)
    rejected=[]
    metadata=[]
    for i,(oid,m,p) in enumerate(shapes):
        if any(k in used for k in others.query(p,predicate='intersects')):continue
        used.add(i)
        ok=[b.overlay(p,m) for b in builders]
        assert all(ok) or not any(ok), "mixed precision across meshes"
        if not all(ok):
            rejected.append([oid,ok])
            continue
        numbers[m]+=1
        marked_ids.add(oid)
        metadata.append((oid,m,round(p.area,3)))
    height,samples=vehicle_height()
    from shapely.affinity import rotate
    building_index=sh.STRtree(gpd.read_parquet('derived/modeled.parquet').geometry.array)
    trees=sh.STRtree(sh.points(np.load('derived/trees.npz')['v'][:,:2]))
    vehicles=[]
    conflicts=[]
    boundaries=[]
    for angle,l,w,row in PARK:
        for x,y,color in row:
            envelope=translate(rotate(sh.box(-l*.5,-w*.5-.06,l*.5,w*.5+.06),angle),x,y)
            absolute=translate(envelope,*ZERO)
            if len(building_index.query(absolute,predicate='intersects')) or len(trees.query(envelope,predicate='intersects')):
                conflicts.append([x,y])
                continue
            assert not any(p.intersects(envelope) for p in boundaries)
            boundaries.append(envelope)
            for b in builders:b.vehicle(x,y,angle,l,w,height,color,decks)
            vehicles.append([x,y,angle,l,w,color])
    report=dict(white_segments=int(numbers[0]),paving_inset_segments=int(numbers[1]),
                yellow_segments=int(numbers[10]),processed_ways=len(marked_ids),
                parking_observations=len(vehicles),excluded_vehicle_centers=conflicts,
                yellow_total_clipped_m2=round(sum(area for _,m,area in metadata if m==10),3),
                white_total_clipped_m2=round(sum(area for _,m,area in metadata if m==0),3),
                vehicle_dimensions_m=[{"length":l,"width":w,"count":sum(1 for u in vehicles if u[3]==l and u[4]==w)}
                                      for _,l,w,_ in PARK],
                height_m=height,height_samples=samples,
                serialized=[b.save() for b in builders],precision_rejections=rejected,
                source_ids=sorted(marked_ids))
    for entry in report['serialized']:
        entry['support']=check_deck(entry['pitch_m'])
        assert entry['solids']==entry['support']['body_count']
    assert sum(v['count'] for v in report['vehicle_dimensions_m'])==len(vehicles)
    print({k:v for k,v in report.items() if k!='source_ids'},flush=True)
    Path('reports/markings.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
