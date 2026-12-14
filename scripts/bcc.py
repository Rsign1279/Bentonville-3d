"""Measured Bentonville Community Center shell, entry and roof assemblies."""
import hashlib
import json
from pathlib import Path
import shutil
import time

import laspy
import numpy as np
import requests
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
import shapely as sh
import trimesh as tm

from ground import ground
from limits import ORIGIN
from realtime_check import topology


CACHE=Path('raw/bcc')
BASE='https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/LAZ/'
SOURCE={
    389000:'a9c53de59da885d72bdfeb7923ed31f836df13ebe4343b370fb93bb302d4a4b5',
    390000:'b544ede58ace22c849fc8956e959125b18d32f48aa878592ab1f57dbde1b7de4',
}
C=(390000,4021300)
angle=np.deg2rad(1.98)
R=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]])
REPORT={'origin_utm_m':C,'rotation_cw_deg':1.98,'sources':[]}


def world(xy):
    return np.asarray(xy)@R.T + C


def fetch():
    CACHE.mkdir(exist_ok=True)
    paths=[]
    for x,sha in SOURCE.items():
        path=CACHE/f'{x}_4021000.laz'
        url=BASE+f'USGS_LPC_AR_Western_B24_15SUA{(x-300000)//100:03d}210.laz'
        if not path.exists():
            if shutil.disk_usage('.').free<500_000_000:
                raise RuntimeError('BCC source and processing require 500 MB of free space.')
            for _ in range(5):
                r=requests.get(url, timeout=120)
                if r.status_code!=429:
                    break
                time.sleep(int(r.headers.get('Retry-After','10')))
            r.raise_for_status()
            assert hashlib.sha256(r.content).hexdigest()==sha
            path.write_bytes(r.content)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
        REPORT['sources'].append(dict(url=url,sha256=sha,bytes=path.stat().st_size))
        paths.append(path)
    return paths


def cloud():
    from datetime import datetime,timedelta
    samples=[]
    for path,rec in zip(fetch(),REPORT['sources']):
        first,last=np.inf,-np.inf
        with laspy.open(path) as src:
            assert 'NAVD88' in src.header.parse_crs().to_wkt()
            for batch in src.chunk_iterator(500000):
                x,y,z=map(np.asarray,(batch.x,batch.y,batch.z))
                use=((x>389922)&(x<390094)&(y>4021280)&(y<4021422)&
                     ~np.isin(batch.classification,[7,18])&~np.asarray(batch.withheld,dtype=bool))
                if not use.any():
                    continue
                stamps=batch.gps_time[use]
                first=min(stamps.min(),first)
                last=max(stamps.max(),last)
                xy=(np.column_stack((x[use],y[use]))-C)@R
                samples.append(np.column_stack((xy,z[use])))
        epoch=datetime(1980,1,6)+timedelta(seconds=1e9-18)
        rec['dates']=[(epoch+timedelta(seconds=float(v))).date().isoformat() for v in (first,last)]
    points=np.vstack(samples)
    REPORT['survey_window_returns']=len(points)
    return points


COLORS={
    'BCC buff masonry':'b99e79','BCC dark masonry':'725343','BCC limestone':'d8ccb5',
    'BCC copper patina':'70998f','BCC sage roof':'89aca3','BCC zinc seam':'80a89f',
    'BCC joint':'546762','BCC white metal':'d5d7ce','BCC soffit':'c4c6b9',
    'BCC steel':'34464a','BCC glazing':'355363','BCC daylight glazing':'668591',
    'BCC louvre':'697274','BCC fan':'465154','BCC screen':'c0b49f',
    'BCC mechanical':'979f9c','BCC teal fascia':'436d69',
}


class Assembly:
    def __init__(self):
        self.parts=[]
        self.labels=[]
        self.categories=[]

    def add(self,mesh,label,category):
        assert mesh.is_volume and mesh.area>0 and label in COLORS, (label,category)
        self.parts.append(mesh)
        self.labels.append(label)
        self.categories.append(category)

    def prism(self,ring,z0,z1,label,cat):
        obj=tm.creation.extrude_polygon(sh.Polygon(ring),height=1,engine='earcut')
        pts=obj.vertices.copy()
        top=pts[:,2]>.5
        for mark,h in ((top,z1),(~top,z0)):
            pts[mark,2]=h(*pts[mark,:2].T) if callable(h) else h
        obj.vertices=pts
        self.add(obj,label,cat)

    def box(self,x0,y0,x1,y1,z0,z1,label,cat):
        assert x0<x1 and y0<y1
        self.prism([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],z0,z1,label,cat)

    def save(self,name,indicator=None):
        offsets=np.cumsum([0]+[len(obj.vertices) for obj in self.parts])
        v=np.concatenate([obj.vertices for obj in self.parts])
        v[:,:2]=world(v[:,:2])
        v=(v-ORIGIN).astype('f')
        f=np.concatenate([part.faces+start for part,start in zip(self.parts,offsets)]).astype('i')
        ids=np.concatenate([np.full(len(part.faces),list(COLORS).index(label),dtype=int)
                            for part,label in zip(self.parts,self.labels)])
        if indicator is not None:
            ids=indicator(ids,v,f)
        keys,mat=np.unique(ids,return_inverse=True)
        names=np.array(list(COLORS))[keys]
        colors=np.array([list(bytes.fromhex(COLORS[key])) for key in names],dtype='uint8')
        p=Path(f'derived/{name}.npz')
        np.savez(p,v=v,f=f,mat=mat.astype('i'),names=names,colors=colors)
        with np.load(p) as a:
            assert topology(a['v'],a['f'])==len(self.parts)
            assert a['colors'].shape==(a['mat'].max()+1,3)
            assert a['mat'].shape==(len(a['f']),)
        area=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)*.5
        assert np.min(area)>0
        for part in self.parts:
            assert (part.extents>0).all()
        return dict(solids=len(self.parts),vertices=len(v),triangles=len(f),
                    min_area_m2=float(area.min()), volume_m3=float(sum(part.volume for part in self.parts)),
                    categories={key:self.categories.count(key) for key in sorted(set(self.categories))})


def roof_fit(points,bounds,lo,hi,title):
    x0,y0,x1,y1=bounds
    x,y,z=points.T
    use=(x>x0)&(x<x1)&(y>y0)&(y<y1)&(z>lo)&(z<hi)
    assert np.count_nonzero(use)>25
    def error(v):
        return v[0]+v[1]*x[use]+v[2]*y[use]-z[use]
    fit=least_squares(error,[np.median(z[use]),0.,0.],loss='soft_l1',f_scale=.06)
    a,b,c=fit.x
    resid=np.abs(fit.fun)
    REPORT.setdefault('roofs',{})[title]=dict(box=bounds,interval=[lo,hi],count=len(resid),
        median_absolute_residual_m=float(np.median(resid)),p95_absolute_residual_m=float(np.quantile(resid,.95)),
        plane=[a,b,c])
    return lambda x,y:a+b*x+c*y


def follow(h,dz):
    return lambda x,y: (h(x,y) if callable(h) else h)+dz


def standing_seam(parts,box,roof,top,key,pitch=.61):
    """Closed roofing sheet and raised parallel folds on a surveyed extent."""
    x0,y0,x1,y1=box
    parts.box(x0,y0,x1,y1,follow(roof,-.26),roof,top,key+' deck')
    for y in np.arange(y0+.21,y1-.08,pitch):
        parts.box(x0+.021,y,x1-.021,y+.051,follow(roof,-.03),follow(roof,.056),
                  'BCC zinc seam',key+' standing seam')
    for y in (y0-.025,y1-.025):
        parts.box(x0-.021,y,x1+.021,y+.05,follow(roof,-.29),follow(roof,.07),
                  'BCC teal fascia',key+' edge')
    for x in (x0-.025,x1-.025):
        parts.box(x,y0+.015,x+.05,y1-.015,follow(roof,-.285),follow(roof,.067),
                  'BCC teal fascia',key+' edge')


def windows(parts,side,line,start,end,z0,z1,spacing,category):
    """Inferred curtain-wall relief, anchored on an exterior plane."""
    def panel(lo,hi,a,b,depth,label,detail):
        sign=1 if side in ('N','E') else -1
        x0,x1=sorted([line-sign*.08,line+sign*depth])
        box=(x0,lo,x1,hi) if side in ('E','W') else (lo,x0,hi,x1)
        parts.box(*box,a,b,label,category+' '+detail)
    count=max(1,round((end-start)/spacing))
    panel(start,end,z0,z1,.046,'BCC glazing','glazing')
    for k,t in enumerate(np.linspace(start,end,count+1)):
        panel(t-.038,t+.038,z0-.038,z1+.038,.145,'BCC steel','mullion')
    for z in np.linspace(z0,z1,max(2,round((z1-z0)/1.72)+1)):
        panel(start-.04,end+.04,z-.041,z+.041,.116,'BCC steel','transom')
    panel(start-.082,end+.082,z0-.165,z0-.025,.202,'BCC limestone','sill')


def unit(parts,box,bottom,top,kind):
    """Enclosed equipment with a perimeter frame on the visible casing."""
    x0,y0,x1,y1=box
    assert bottom<top-.13
    parts.box(*box,bottom,top-.076,'BCC mechanical',kind+' casing')
    parts.box(x0-.02,y0-.02,x1+.02,y1+.02,top-.09,top,'BCC white metal',kind+' cap')
    if x1-x0>1.5 and y1-y0>.65:
        parts.box(x0+.09,y0-.04,x1-.09,y0+.04,bottom+.05,top-.1,'BCC louvre',kind+' intake')


def shell_solids(blocks,base):
    parts=Assembly()
    for i,(ring,top) in enumerate(blocks):
        parts.prism(ring,base-.017*i,follow(top,-.105),'BCC buff masonry','enclosed wing')
    mesh=tm.boolean.union(parts.parts,engine='manifold')
    mesh.fix_normals()
    assert mesh.is_volume and mesh.body_count==1
    result=Assembly()
    result.add(mesh,'BCC buff masonry','Community Center')
    return result


def roof_color(ids,v,f):
    tri=v[f].astype(float)
    nz=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]
    ids[nz>1e-5]=list(COLORS).index('BCC joint')
    return ids


def ring(x0,y0,x1,y1):
    return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]


def halls(points):
    west=roof_fit(points,(-47,17,8,57),399.,406.,'west hall')
    east=roof_fit(points,(15,9,39,57),401.,406.,'east hall')
    north=roof_fit(points,(21,63,43,90),401.,406.,'north hall')
    entry=roof_fit(points,(42,31.5,52,50),402.,405.,'entry')
    # Orthophoto perimeter with insets along the eaves. Use separate slab
    # tops for the major roof planes, changing slope at the lobby junction.
    main=[(13.2,6.9),(48.32,6.9),(48.32,31.0),(45.27,31.0),(45.27,92.05),
          (20.2,92.05),(20.2,59.35),(13.2,59.35)]
    westside=[(-49.35,16.15),(-42.05,16.15),(-42.05,13.15),(13.81,13.15),
              (13.81,58.0),(-49.35,58.0)]
    blocks=[(main,east),(westside,west),
            (ring(41.25,33.82,52.52,48.07),entry)]
    return blocks,(west,east,north,entry)


def build_roofs(parts,roofs):
    west,east,north,entry=roofs
    footprint=[(-50.1,15.55),(-42.48,15.55),(-42.48,12.45),(12.78,12.45),
               (12.78,58.6),(-50.1,58.6)]
    parts.prism(footprint,follow(west,-.26),west,'BCC sage roof','west hall deck')
    for y,x0,x1 in [(12.45,-42.48,12.78),(15.55,-50.1,-42.5),(58.6,-50.1,12.78)]:
        parts.box(x0,y-.04,x1,y+.04,follow(west,-.32),follow(west,.055),
                  'BCC teal fascia','west fascia')
    for x,y0,y1 in [(-50.1,15.55,58.6),(-42.48,12.45,15.55)]:
        parts.box(x-.04,y0,x+.04,y1,follow(west,-.31),follow(west,.061),
                  'BCC teal fascia','west fascia')
    standing_seam(parts,(13,6.5,48.65,29.93),east,'BCC copper patina','south')
    standing_seam(parts,(13,29.945,45.68,59.91),east,'BCC copper patina','lobby')
    standing_seam(parts,(19.7,59.925,45.68,92.91),north,'BCC copper patina','north')
    standing_seam(parts,(40.75,30.01,53.28,51.25),entry,'BCC copper patina','entrance')


def make(points):
    blocks,roofs=halls(points)
    region=sh.union_all([sh.Polygon(poly) for poly,top in blocks])
    assert region.geom_type=='Polygon'
    pts=world(sh.get_coordinates(sh.segmentize(region,3)))
    REPORT.update(footprint_m2=region.area, bounds_utm_m=[pts.min(axis=0).tolist(),pts.max(axis=0).tolist()])
    parts=Assembly()
    build_roofs(parts,roofs)
    detail(parts,roofs,points)
    for pitch in (32,8):
        suffix='' if pitch==32 else '8'
        base=float(np.min(ground(*pts.T,pitch))-.61)
        shell=shell_solids(blocks,base)
        REPORT[f'shell_{pitch}']=shell.save('bcc_shell'+suffix,roof_color)
        REPORT[f'parts_{pitch}']=parts.save('bcc'+suffix)
    Path('reports/bcc.json').write_text(json.dumps(REPORT,indent=2)+'\n')
    print('Bentonville Community Center',REPORT['footprint_m2'],'m2',REPORT['parts_32'])


def detail(parts,roofs,points):
    west,east,north,entry=roofs
    # Facade proxy follows the registered glazing material in the city model.
    windows(parts,'E',52.52,34.62,43.77,397.76,403.78,1.51,'lobby')
    windows(parts,'E',52.52,46.83,47.91,397.76,403.78,1.37,'lobby')
    windows(parts,'E',52.52,43.83,46.77,400.01,403.78,1.47,'entrance clerestory')
    # Entrance axis at the end of the OSM sidewalk.
    for y in [43.82,45.30]:
        parts.box(52.46,y,52.638,y+1.46,397.45,399.99,'BCC glazing','entrance door')
        for k in (y+.03,y+1.43):
            parts.box(52.49,k-.032,52.711,k+.032,397.42,400.,'BCC steel','door stile')
        for height in (397.57,398.4,399.93):
            parts.box(52.47,y+.042,52.685,y+1.417,height-.05,height+.05,'BCC steel','door rail')
        handle=y+(1.29 if y<45 else .16)
        parts.box(52.607,handle-.026,52.786,handle+.026,398.18,398.74,'BCC white metal','entrance grip')
    parts.box(52.45,43.53,52.99,47.,399.96,400.12,'BCC teal fascia','entry header')
    for ya,yb in [(8.05,15.8),(17.1,23.88),(25.03,29.91)]:
        windows(parts,'E',48.32,ya,yb,398.,400.43,1.53,'east elevation')
    for ya,yb in [(63.9,72.41),(73.72,81.66),(83.09,90.6)]:
        windows(parts,'E',45.27,ya,yb,398.05,400.87,1.46,'north elevation')
    for xa,xb in [(-48.62,-31.8),(-30.53,-12.),(-10.91,8.75)]:
        windows(parts,'N',58.0,xa,xb,394.65,403.52,1.64,'west elevation')
    for ya,yb in [(18,28.4),(29.82,43.1),(44.56,56.85)]:
        windows(parts,'W',-49.35,ya,yb,394.02,399.2,1.5,'west elevation')
    for xa,xb in [(14.7,24.19),(25.47,35.2),(36.71,47.18)]:
        windows(parts,'S',6.9,xa,xb,397.88,400.28,1.58,'south elevation')
    mechanical(parts,points)


def mechanical(parts,points):
    # Roof ridge along the joint between the aquatic and lobby volumes.
    parts.box(12.63,12.2,13.25,58.72,399.22,406.23,'BCC joint','service spine')
    parts.box(12.605,12.185,13.275,58.74,406.21,406.265,'BCC zinc seam','spine cap')
    for x0,y0,x1,y1 in [(-42.8,3.65,12.45,3.94),(-42.8,3.8,-42.5,12.82),
                        (12.1,3.85,12.45,12.4)]:
        parts.box(x0,y0,x1,y1,391.75,396.9,'BCC screen','south plant court')
    # Trace paired long housings from the orthophoto and check top heights
    # using the 3DEP subset. Avoid inferring hidden service runs.
    x,y,z=points.T
    for bounds in [(-40.8,5.36,-29.1,8.67),(-14.88,5.5,-3.2,8.8),
                   (22.2,96.1,25.65,104.0),(29.1,96.3,32.6,104.2)]:
        x0,y0,x1,y1=bounds
        keep=(x>x0)&(x<x1)&(y>y0)&(y<y1)
        crest=float(np.quantile(z[keep],.88))
        base=min(float(ground(*world(ring(*bounds)).T,pitch).min()) for pitch in (8,32))-.52
        if crest>base+1:
            unit(parts,bounds,base,crest,'plant court')
            REPORT.setdefault('plant',[]).append(dict(box=bounds,samples=int(keep.sum()),top_m=crest))
    # Paired rectangular supply runs, sampled at roughly 398.7 m.
    for cx in (-38.1,-12.13):
        use=(abs(x-cx)<.9)&(y>5.45)&(y<12.11)&(z>398.3)&(z<399.15)
        assert use.sum()>20
        lo,hi=np.quantile(x[use],[.04,.96])
        lid=np.median(z[use])
        REPORT.setdefault('ducts',[]).append(dict(span=[lo,hi],top=lid,count=int(use.sum())))
        parts.box(lo,5.8,hi,8.1,395.8,lid-.16,'BCC mechanical','south supply')
        parts.box(lo-.03,5.76,hi+.03,13.29,lid-.82,lid,'BCC white metal','south supply')
        for k in range(5):
            ya=6.09+1.4*k
            parts.box(lo-.046,ya,hi+.046,ya+.058,lid-.838,lid+.02,'BCC louvre','supply flange')
    # The service enclosure on the high east ground rises above the low west ground.
    for x0,y0,x1,y1,top in [(21.25,92.0,21.65,107.12,396.46),
                             (34.4,91.95,34.87,107.17,400.14),
                             (21.54,106.83,34.56,107.23,396.6)]:
        parts.box(x0,y0,x1,y1,391.81,top,'BCC screen','north plant court')
        parts.box(x0-.04,y0-.03,x1+.04,y1+.03,top-.038,top+.056,
                  'BCC white metal','north screen cap')
    # The east coordinates of each extended wall are visible in the 3DEP cloud.
    parts.box(45.17,61.53,51.17,61.87,396.34,400.8,'BCC screen','east enclosure')
    parts.box(50.68,51.23,51.12,61.65,396.33,400.81,'BCC screen','east enclosure')


if __name__=='__main__':
    make(cloud())
