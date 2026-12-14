"""Sample the street edges and house fronts for both 3D exports.

The only inputs are the existing project sources. Positions and orientations are
packed in the same local ENU frame as terrain and converted to Y up on load.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct

import geopandas as gp
import numpy as np
import osmium
import rasterio
import shapely as sh

from clarendon_trim import driveways
from georef import utm
from limits import ORIGIN, limits
from paving import routes, strips

DEST = Path('reports/verges.bin')
REPORT = Path('reports/verges.json')
KINDS = ('pole','tower','wire','hydrant','lid','lamp','marker','mail',
         'hedge','stucco','stone','gate','apron','porch','garage','brow')
RECORD = struct.Struct('<Bii h H H B')
BASE = np.array(ORIGIN[:2])


def direction(u):
    return np.arctan2(u[1],u[0])


def normal(u):
    return np.array([u[1],-u[0]])


def axis(v):
    return v / max(np.linalg.norm(v),.00001)


def rect(p,u,w,d):
    long = u*(w*.5)
    wide = normal(u)*(d*.5)
    return sh.Polygon([p-long-wide,p+long-wide,p+long+wide,p-long+wide])


def lines(city,source):
    """Mapped supports and connections. No utility network interpolation."""
    sh.prepare(city)
    poles, spans, hydrate, gates = {},[],[],[]
    pbf=osmium.FileProcessor(str(source)).with_locations()
    for x in pbf.with_filter(osmium.filter.KeyFilter('power','emergency','barrier')):
        if x.is_node():
            tag=x.tags.get('power')
            tap=x.tags.get('emergency')=='fire_hydrant'
            gate=x.tags.get('barrier') in ('gate','swing_gate','lift_gate')
            if not(tap or gate or tag in ('pole','tower')):continue
            p=np.array(utm(x.location.lon,x.location.lat))
            if not sh.contains_xy(city,*p):continue
            if tap:hydrate.append(p)
            elif gate:gates.append(p)
            else:poles[x.id]=(tag,p)
        elif x.is_way() and x.tags.get('power') in ('line','minor_line'):
            ids=[n.ref for n in x.nodes]
            spans.extend((i,j) for i,j in zip(ids,ids[1:]) if i in poles and j in poles)
    return poles,spans,hydrate,gates


class Camera:
    """Cache only the aerial patches covering candidate drives."""
    def __init__(self):
        self.src=rasterio.open('derived/naip_2025.tif')
        t=self.src.transform
        assert np.isclose(t.a,.60) and np.isclose(t.e,-.60)
        self.corner=np.array([t.c,t.f])

    @lru_cache(maxsize=192)
    def tile(self,k):
        window=rasterio.windows.Window(k//256*512,k%256*512,512,512)
        return self.src.read(window=window,boundless=True)

    def colors(self,q):
        x,y=((q-self.corner)/[.60,-.60]).astype(int).T
        idx=(x//512)*256+y//512
        rgb=np.zeros((len(q),3),np.float32)
        for k in np.unique(idx):
            mask=idx==k
            rgb[mask]=self.tile(k)[:,y[mask]%512,x[mask]%512].T
        return rgb

    def drive(self,centre,u,n,length):
        # Compare runs of five strips perpendicular to the facade, excluding the
        # final 1.5 m at each end where eaves and walks dominate the signal.
        offsets=np.arange(-6,6.1,.5)
        rows=np.linspace(1.7,length-1.5,11)
        xy=(centre+offsets[:,None,None]*u+rows[None,:,None]*n)
        rgb=self.colors(xy.reshape(-1,2)).reshape(len(offsets),len(rows),3)
        brightness=rgb.mean(2)
        pale=(brightness>105)&(np.ptp(rgb,2)<35)&(rgb[:,:,1]<rgb[:,:,0]+9)
        score=pale.mean(axis=1)
        # Require continuous pale paving visible over most of the path.
        ok=np.convolve(score,np.ones(5)*.2,'valid')
        j=int(np.argmax(ok))
        if ok[j]<.62:return
        return offsets[j+2],ok[j]


class Survey:
    def __init__(self):
        self.city=limits()
        self.bytes=bytearray()
        self.counts=Counter()
        self.classes=Counter()
        self.rows=routes().reset_index(drop=True)
        cuts=strips(self.rows)
        self.route=sh.STRtree(cuts)
        self.road=sh.STRtree(cuts[self.rows.deck.eq('road')])
        near=self.rows[self.rows.highway.isin(['residential','tertiary','primary','secondary','unclassified'])].copy()
        self.near=near
        self.index=sh.STRtree(near.geometry.values)
        self.wet=sh.STRtree(gp.read_parquet('derived/water.parquet').geometry.values)
        self.mapped=gp.read_parquet('derived/modeled.parquet')
        self.extra=gp.read_file('derived/clarendon_footprints.geojson')
        self.builds=sh.STRtree(np.concatenate([gp.read_parquet('derived/buildings.parquet').geometry.values,
                                             self.extra.geometry.values]))
        # Keep set dressing away from the static camera origins.
        records=[row for key in ('tours','cameras') for row in json.loads(Path('reports/'+key+'.json').read_bytes())]
        cameras=[p['position'][:2] for p in records if p.get('position')]
        cameras.extend(p['eye'][:2] for p in json.loads(Path('reports/campuses.json').read_bytes())['views'])
        self.origins=sh.STRtree(sh.points(np.array(cameras)+BASE))
        with np.load('derived/full_trees.npz') as t:
            self.trunks=sh.STRtree(sh.points(t['v'][:,:2]+BASE))
        with np.load('derived/streetscape.npz') as t:
            fixtures=t['v'][:,:2]+BASE
        pts=gp.read_parquet('derived/pois.parquet')
        existing=pts.loc[pts.highway.eq('street_lamp') | pts.amenity.isin(
            ['bench','waste_basket','bicycle_parking'])]
        self.fixtures=sh.STRtree(np.concatenate([existing.geometry.values,sh.points(fixtures)]))
        self.reserved=defaultdict(list)
        for p in driveways().values():
            self.reserve(sh.MultiPoint(p+BASE).convex_hull)
        print(len(self.mapped),'houses and sites',flush=True)

    def reserve(self,shape):
        x,y=shape.centroid.coords[0]
        self.reserved[int(x//16),int(y//16)].append(shape)

    def overlaps(self,shape):
        x,y=shape.centroid.coords[0]
        return any(shape.distance(other)<.42
                   for i in range(int(x//16)-1,int(x//16)+2)
                   for j in range(int(y//16)-1,int(y//16)+2)
                   for other in self.reserved.get((i,j),()))

    def add(self,kind,p,a=0,w=1,d=1,source='OSM',flag=None):
        x,y=np.rint((p-BASE)*100).astype(int)
        assert 0<w<655 and 0<d<655 and abs(a)<=np.pi
        if flag is None:flag=((int(x)*7349)^(int(y)*1711))%251
        self.bytes.extend(RECORD.pack(KINDS.index(kind),x,y,round(a*32767/np.pi),round(w*100),round(d*100),flag))
        self.counts[kind]+=1
        self.classes[source]+=1
        if kind in ('lid','wire','brow','garage'):
            return
        u=np.array([np.cos(a),np.sin(a)])
        if kind=='porch':
            self.reserve(rect(p+normal(u)*.78,u,3.2,1.72))
        elif kind in ('apron','hedge','stone','stucco','gate'):
            self.reserve(rect(p,u,w,d))
        else:
            self.reserve(sh.Point(p).buffer(1.75 if kind=='tower' else .35))

    def open(self,shape,tree=.40,road=.30,house=.32):
        return not (len(self.route.query(shape,predicate='dwithin',distance=road))
                    or len(self.builds.query(shape,predicate='dwithin',distance=house))
                    or len(self.wet.query(shape,predicate='intersects'))
                    or len(self.trunks.query(shape,predicate='dwithin',distance=tree))
                    or len(self.origins.query(shape,predicate='dwithin',distance=3.))
                    or len(self.fixtures.query(shape,predicate='dwithin',distance=1.))
                    or self.overlaps(shape))

    def direction(self,p):
        point=sh.Point(p)
        idx=self.index.nearest(point)
        road=self.index.geometries[idx]
        s=road.project(point)
        q=np.array(road.interpolate(s).coords[0])
        u=axis(np.array(road.interpolate(min(road.length,s+1)).coords[0])-
               np.array(road.interpolate(max(0,s-1)).coords[0]))
        return q,u,self.near.width_m.iloc[idx]*.5

    def utilities(self,source):
        poles,spans,hydrate,gates=lines(self.city,source)
        adjacency={}
        for i,j in spans:
            adjacency[i]=j;adjacency.setdefault(j,i)
        keep={}
        for i,(kind,p) in poles.items():
            if not self.open(sh.Point(p),road=.40 if kind=='pole' else 2.3):continue
            u=axis(poles[adjacency[i]][1]-p) if i in adjacency else self.direction(p)[1]
            h=11.5 if kind=='pole' else 25.5
            keep[i]=(p,h)
            self.add(kind,p,direction(u),1,h)
        for i,j in spans:
            if i not in keep or j not in keep:continue
            p,h=keep[i];q,k=keep[j]
            span=np.linalg.norm(q-p)
            if not 4<span<500 or not self.city.covers(sh.LineString([p,q])):continue
            # Flags encode both end types, allowing the runtime to follow
            # the exact shape of the selected terrain at each endpoint.
            self.add('wire',p,direction(q-p),span,1,flag=int(h>20)+2*int(k>20))
        for p in hydrate:
            if self.open(sh.Point(p),road=.12):
                self.add('hydrant',p,direction(self.direction(p)[1]))
        for p in gates:
            # Leave a mapped opening free. A decorative wing stands to
            # the side of the gate wherever the right of way permits.
            q,u,r=self.direction(p)
            for sign in (1,-1):
                g=p+sign*u*2.8
                if self.open(rect(g,u,1.94,.28)):
                    self.add('gate',g,direction(u),1.94,1,'OSM gate side')
                    break
        print('OSM',self.counts,flush=True)

    def boulevards(self):
        # Fittings at regular stations along mapped streets. These are
        # illustrations of urban materials, not infrastructure records.
        for row in self.near.itertuples():
            l=row.geometry
            half=row.width_m*.5
            if l.length<30 or half<2.1 or row.bridge not in (None,'no'):continue
            major=row.highway in ('primary','secondary','tertiary')
            for j,s in enumerate(np.arange(17,l.length-7,41 if major else 61)):
                p=np.array(l.interpolate(s).coords[0])
                u=axis(np.array(l.interpolate(s+2).coords[0])-np.array(l.interpolate(s-2).coords[0]))
                n=normal(u)
                self.add('lid',p+n*min(half*.24,1.26),direction(u),source='station')
                k=(j+int(row.osm_id[1:]))%6
                if not major and k%3==1:continue
                kind='lamp' if major or k==0 else 'hydrant' if k%3==2 else 'marker'
                for side in (1 if k%2==0 else -1, -1 if k%2==0 else 1):
                    for reach in (.88,2.72,4.0):
                        q=p+side*n*(half+reach)
                        if not sh.contains_xy(self.city,*q):continue
                        if self.open(sh.Point(q),tree=1,house=1.8,road=.50):
                            self.add(kind,q,direction(-side*u),source='station')
                            break
                    else:continue
                    break
        print('roadside',self.counts,flush=True)

    def gardens(self,centre,u,n,w,length,dx,apron,clarendon=False):
        a=direction(u)
        # Front gardens along the house frontage. Leave a gap wider
        # than the approach to the door or the observed garage apron.
        sides=[(-1,-w*.5+.45,min(-1.65,dx-2.42 if apron else -1.65)),
               (1,max(1.65,dx+2.42 if apron else 1.65),w*.5-.45)]
        if apron:
            for sign in (1,-1):
                pos=centre+u*(dx+sign*2.39)
                for off in (1.32,3.30):
                    p=pos+n*(length-off)
                    if self.open(sh.Point(p),tree=.60,road=.47):
                        self.add('mail',p,a,source='apron accent')
                        break
                else:continue
                break
        if length<5.5:return
        for sign,x0,x1 in sides:
            width=min(x1-x0,5.4)
            if width<1.5:continue
            x=x0+.5*width if sign<0 else x1-.5*width
            t=centre+u*x
            station=length-3.55 if length>=8 else length/2
            q=t+n*station
            if not self.open(rect(q,u,width+.2,1.04),tree=.3,house=.6):continue
            rgb=self.camera.colors(q+np.array([-.35,0,.35])[:,None]*width*u)
            green=rgb[:,1]-rgb[:,0]
            if np.median(green)<1 and not clarendon:continue
            # The imagery supports a planted verge only. A low garden
            # wall or a clipped hedge is an illustrative treatment.
            kind=('hedge','stucco','hedge','stone','hedge')[int(t[0]*2+t[1])%5]
            self.add(kind,q,a,width,1,source='front garden')
            if clarendon or sign==1:break

    def residential(self):
        self.camera=Camera()
        d=self.mapped
        d=d[d.height.between(2.95,9.5) & d.area.between(60,430) &
            d['type'].isin(['yes','house','residential','detached','semidetached_house'])]
        for row in d.itertuples():
            poly=sh.orient_polygons(row.geometry)
            c=np.array(poly.centroid.coords[0])
            q,t,r=self.direction(c)
            if np.linalg.norm(c-q)>36:continue
            direction_out=axis(q-c)
            ring=np.array(poly.exterior.coords)
            edges=np.diff(ring,axis=0)
            lens=np.linalg.norm(edges,axis=1)
            dirs=edges/np.maximum(.001,lens[:,None])
            facing=dirs[:,1]*direction_out[0]-dirs[:,0]*direction_out[1]
            i=int(np.argmax((facing>.86)*lens))
            w=lens[i]
            if w<3.9 or w>29 or facing[i]<=.86:continue
            wall=ring[i]+edges[i]/2
            u=dirs[i]
            n=normal(u)
            facing_road=(-normal(t))@n
            if abs(facing_road)<.85:continue
            length=((q-wall)@(-normal(t)) - r*np.sign(facing_road))/facing_road
            if not 4.15<length<24:continue
            a=direction(u)
            point=wall+n*1.0
            porch=self.open(rect(point,u,3.2,1.62),tree=.65,house=.06)
            if w>6.5 and not row.measured_roof:
                # Keep the existing roof heights. A thin fascia attaches
                # just below the recorded top of the front wall.
                self.add('brow',wall,a,w,row.top_z-250,source='residential elevation')
            dx,has=0,False
            if length>5.5:
                found=self.camera.drive(wall,u,n,length)
                if found:
                    dx,score=found
                    p=wall+u*dx+n*(length*.5)
                    pav=rect(p,u,3.5,length-.32)
                    if (not self.overlaps(pav) and
                        not len(self.builds.query(pav,predicate='intersects')) and
                        not len(self.wet.query(pav,predicate='intersects')) and
                        not len(self.trunks.query(pav,predicate='dwithin',distance=.2)) and
                        not len(self.road.query(rect(p,u,3.25,length-1.5),predicate='intersects'))):
                        self.add('apron',p,a,3.5,length,source='NAIP inferred')
                        has=True
                        if abs(dx)+1.66<w/2:
                            self.add('garage',wall+u*dx,a,source='NAIP inferred')
            if porch and (not has or abs(dx)>3.5):
                self.add('porch',wall,a,1,1,source='residential elevation')
            self.gardens(wall,u,n,w,length,dx,has)
        aprons=driveways()
        for row in self.extra.itertuples():
            if row.Lot_Number not in aprons:continue
            p=aprons[row.Lot_Number]+BASE
            c=np.array(row.geometry.centroid.coords[0])
            s=np.argsort(np.linalg.norm(p-c,axis=1))
            back=p[s[:2]].mean(axis=0)
            front=p[s[2:]].mean(axis=0)
            n=axis(front-back)
            u=-normal(n)
            length=np.linalg.norm(front-back)
            dx=(back-c)@u
            self.gardens(back-u*dx,u,n,16,length,dx,True,True)
        self.camera.tile.cache_clear()
        self.camera.src.close()
        print('residential',self.counts,flush=True)


def main():
    if not __debug__:raise RuntimeError('Enable assertions')
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--pbf',type=Path,default=Path('raw/arkansas.osm.pbf'))
    args=parser.parse_args()
    s=Survey()
    s.utilities(args.pbf)
    s.boulevards()
    s.residential()
    assert len(s.bytes)==sum(s.counts.values())*RECORD.size
    assert len(s.bytes)<1_500_000 and min(s.counts[k] for k in KINDS)>0
    DEST.write_bytes(s.bytes)
    summary=dict(sha256=hashlib.sha256(s.bytes).hexdigest(),bytes=len(s.bytes),stride=RECORD.size,
                 kinds=KINDS,counts=s.counts,sources=s.classes)
    REPORT.write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)


if __name__=='__main__':main()
