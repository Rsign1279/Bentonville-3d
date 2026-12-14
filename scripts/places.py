"""Dimensional site details traced in NAIP over the city's measured building shells."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely as sh
from shapely.affinity import translate

from ground import ground
from limits import ORIGIN, limits
from realtime_check import topology
from water import solid as ground_solid
from depth import read

O=np.array(ORIGIN)
C={
    'Library brick':'a06049','Copper fold':'b5b4ae',
    'Entry glazing':'86a7af','Amazeum orange':'cb490d','Cedar louvre':'9f461d','Cedar slat':'c46732','Cool metal':'b8b9bc',
    'Light seam':'deded9','Zinc shadow':'696765','Timber arch':'9d6743',
    'Oak':'bf865a','Pond glazing':'46727d','Blue glazing':'577e90',
    'Clerestory glazing':'668694','Bronze mullion':'3e4647','Pearl frame':'ddd8cb',
    'Concrete':'afa99d','Pale limestone':'d9c5ab','Red metal':'a84948',
    'Sage seam':'8a966e','Slate coping':'485665','Vent grille':'62696b',
    'Court blue':'40799d','Court white':'ecebe0','Net':'3e4a51','Iron rail':'4c5554',
    'Rim':'cb582d','Screen':'59604e',
    'Pool water tone':'52bcca','Lane':'f9e7bc','Bridge timber':'8c6543',
    'Trail girder':'795040','School coping':'877261'
}
NAMES=list(C)
COLORS=np.array([list(bytes.fromhex(c)) for c in C.values()],'uint8')
Z=np.array([0.,0.,1.])
def unit(v):return v/np.linalg.norm(v)
def left(d):return np.array([-d[1],d[0]])
def elev(p,step):
    return ground(*(np.asarray(p)+O[:2]).T,step)-O[2]

@lru_cache(None)
def sweep(n,k):
    a=np.arange((n-1)*k).reshape(-1,k)
    b=np.roll(a,-1,axis=1)
    f=np.stack((a,b,b+k,a,b+k,a+k),axis=-1).reshape(-1,3)
    u=np.arange(1,k-1)
    cap=np.column_stack((u*0,u,u+1))
    return np.vstack((f,cap[:,::-1],cap+(n-1)*k))

class Layer:
    def __init__(self,pitch):
        self.pitch=pitch
        self.v=[];self.f=[];self.idx=[];self.offset=0
        self.counts={};self.sites={}
    def site(self,name,**facts):
        self.name=name
        self.counts[name]=Counter()
        self.sites[name]=facts
    def add(self,v,f,mat,kind):
        assert np.isfinite(v).all()
        self.v.append(v);self.f.append(f+self.offset)
        self.idx.append(np.full(len(f),NAMES.index(mat),dtype='i'))
        self.offset+=len(v)
        self.counts[self.name][kind]+=1
    def loft(self,rings,mat,kind):
        n,k,_=rings.shape
        f=sweep(n,k)
        v=rings.reshape(-1,3)
        a,b,c=(v-v[0])[f].transpose(1,0,2)
        if (a*np.cross(b,c)).sum()<0:f=f[:,::-1]
        self.add(v,f,mat,kind)
    def beam(self,p,q,w,d,mat,kind):
        p,q=np.asarray(p),np.asarray(q)
        axis=unit(q-p)
        u=unit(np.cross(axis,Z)) if abs(axis[2])<.9999 else np.array([1.,0.,0.])
        v=unit(np.cross(u,axis))
        u=u*w/2;v=v*d/2
        self.loft(np.array([p,q])[:,None,:]+np.array([-u-v,u-v,u+v,v-u]),mat,kind)
    def pad(self,p,mat,kind):
        v,f,*_=ground_solid(p,self.pitch)
        n=len(v)//2
        v[:n,2]=elev(v[:n,:2],self.pitch)+.056
        self.add(v,f,mat,kind)
    def line(self,p,q,mat,kind,w=.083):
        # Triangular ground lattice creases occur at X, Y and X-Y multiples.
        # Insert every crossing while dropping near-coincident stations.
        x,y=(p+O[:2])/self.pitch
        xx,yy=(q+O[:2])/self.pitch
        t=[0.,1.]
        for a,b in [(x,xx),(y,yy),(x-y,xx-yy)]:
            if abs(a-b)>.0001:
                t.extend((np.arange(np.ceil(min(a,b)),np.ceil(max(a,b)))-a)/(b-a))
        good=[0.]
        for x in sorted(t):
            if x-good[-1]>.002 and x<.998:good.append(x)
        xy=p+np.array(good+[1.])[:,None]*(q-p)
        cross=left(unit(q-p))*w/2
        g=elev(xy,self.pitch)
        a=np.c_[xy-cross,g]; b=np.c_[xy+cross,g]
        lift=.088+dict(zip(['service line','service divider','singles line','pool coping'],[.007,.014,.021,.028])).get(kind,0)
        self.loft(np.stack([a-.065*Z,b-.065*Z,b+lift*Z,a+lift*Z],axis=1),mat,kind)
    def save(self):
        key='places8' if self.pitch==8 else 'places'
        np.savez_compressed('derived/'+key+'.npz',v=np.vstack(self.v).astype('f'),
            f=np.vstack(self.f).astype('i'),mat=np.concatenate(self.idx),names=NAMES,colors=COLORS)
        v,f,idx,names,col=read(key)
        bounds=[]; volumes=[]
        solids=topology(v,f,dimensions=bounds,measure=lambda ctr,span,vol:volumes.append(vol))
        assert solids==sum(sum(count.values()) for count in self.counts.values())
        metrics=dict(grid_m=self.pitch,vertices=len(v),triangles=len(f),solids=solids,
             min_xyz_extent_m=np.vstack(bounds).min(axis=0).tolist(),
             minimum_volume_m3=float(np.concatenate(volumes).min()),
             estimated_glb_geometry_bytes=len(v)*12+len(f)*6)
        print(key,metrics,flush=True)
        return metrics

class Roof:
    def __init__(self,layer,tag,name):
        self.l=layer
        row=ROWS.loc[tag]
        a,n=int(row.v0),int(row.n_roof)
        lo,hi=np.searchsorted(LIMITS,[a,a+2*n])
        ff=F[lo:hi]-a
        self.v=v=V[a:a+n].astype(float)
        self.t=v[ff[ff.max(axis=1)<n]]
        self.index=sh.STRtree(sh.polygons(self.t[:,:,:2]))
        edge=ff[(ff[:,0]>=n)&(ff[:,1]>=n)&(ff[:,2]<n),:2]-n
        self.edges=v[edge]
        self.grade=float(row.grade_z)-O[2]
        self.poly=translate(row.geometry,*-O[:2])
        assert CITY.covers(row.geometry)
        layer.site(name,osm_id=tag,roof_source=row.height_source,roof_faces=len(self.t),
                   roof_z_navd88_m=np.round([v[:,2].min()+O[2],v[:,2].max()+O[2]],3).tolist())
    def z(self,p):
        pts=p.reshape(-1,2)
        i=self.index.nearest(sh.points(pts))
        a,b,c=self.t[i].transpose(1,0,2)
        e,f=b-a,c-a
        mat=np.stack((e[:,:2],f[:,:2]),axis=-1)
        u=np.linalg.solve(mat,(pts-a[:,:2])[:,:,None])[:,:,0]
        coeff=np.column_stack((1-u.sum(axis=1),u)).clip(0,1)
        return ((self.t[i,:,2]*coeff).sum(axis=1)/coeff.sum(axis=1)).reshape(p.shape[:-1])
    def rib(self,a,b,width,lift,mat,kind,stride=1.82):
        # Profile follows several actual roof samples along its entire length.
        segment=sh.intersection(sh.LineString([a,b]),self.poly)
        for part in sh.get_parts(segment):
            if part.length<.28 or part.geom_type!='LineString':continue
            a,b=np.asarray(part.coords)[[0,-1]]
            axis=unit(b-a)
            center=np.linspace(a,b,max(3,1+int(np.ceil(part.length/stride))))
            xy=center[:,None,:]+np.array([-.5,.5])[None,:,None]*left(axis)*width
            heights=self.z(xy)
            l=np.c_[xy[:,0],heights[:,0]];r=np.c_[xy[:,1],heights[:,1]]
            # Thick standing seam with a folded crown.
            cross=np.stack([l-.105*Z,r-.105*Z,r+lift*.38*Z,(l+r)/2+lift*Z,l+lift*.38*Z],axis=1)
            self.l.loft(cross,mat,kind)
    def cap(self,finish,glass=None,post='Bronze mullion',base='Concrete',offset=.18):
        # Side orientation is inherited from each validated outward wall.
        for a,b in self.edges:
            run=b[:2]-a[:2]
            length=np.linalg.norm(run)
            if length<.09:continue
            u=unit(run); norm=-left(u)
            face=np.r_[norm,0.]
            ctr=(a[:2]+b[:2])/2
            def band(low,high,d0,d1,mat,kind):
                p,q=np.broadcast_arrays(low,high)
                rings=[]
                for k,point in enumerate((a,b)):
                    c=np.r_[point[:2],p[k]]
                    d=np.r_[point[:2],q[k]]
                    rings.append([c+face*d0,c+face*d1,d+face*d1,d+face*d0])
                self.l.loft(np.array(rings),mat,kind)
            h=np.array([a[2],b[2]])
            band(h-.195,h+.083,-.061,offset,finish,'eave or coping')
            if not glass or not glass(*ctr) or length<.3:continue
            ground_z=elev(np.array([a[:2],b[:2]]),self.l.pitch)
            foot=np.maximum(ground_z+.13,self.grade-.45)
            if min(h-foot)<1.75:continue
            low=foot+.52;top=h-.31
            band(foot-.23,low+.08,-.06,.21,base,'plinth')
            band(low,top,-.05,.055,'Pond glazing' if post=='Timber arch' else 'Blue glazing','glazing')
            band(top-.069,h-.168,-.03,.16,post,'lintel')
            band(low-.05,low+.09,-.025,.18,post,'sill')
            for t in (.63,):
                z=low+(top-low)*t
                band(z-.035,z+.035,.024,.126,'Bronze mullion','transom')
            for t in np.arange(max(1,round(length/1.85)))/max(1,round(length/1.85)):
                p=a[:2]+run*t+norm*.094
                height=lambda z:z[0]*(1-t)+z[1]*t
                self.l.beam(np.r_[p,height(low)-.08],np.r_[p,height(top)+.085],
                            .168,.168,post,'mullion')
    def panel(self,a,b,width,n,mat,kind):
        # Curbed roof screen, monitor or skylight as observed in the ortho.
        a,b=np.array(a),np.array(b)
        perp=left(unit(b-a))
        self.rib(a,b,width,.17,mat,kind)
        for s in [-1,1]:
            self.rib(a+s*perp*width*.5,b+s*perp*width*.5,.13,.27,'Pearl frame','curb')
        for c in np.linspace(a,b,n+1):
            self.rib(c-perp*width*.51,c+perp*width*.51,.115,.24,'Cool metal','roof crossbar')

def crystal(layer):
    roof=Roof(layer,'r8240824','Crystal Bridges Museum of American Art')
    def water(x,y):
        return ((1013<x<1073 and 2090<y<2116) or (1010<x<1053 and 1997<y<2019)
          or (1012<x<1018 and 2026<y<2093) or (1009<x<1032 and 1919<y<1945)
          or (1052<x<1060 and 1948<y<1996) or (1064<x<1089 and 2012<y<2041)
          or (1066<x<1087 and 2049<y<2071))
    roof.cap('Zinc shadow',water,'Timber arch',offset=.34)
    # Paired edges and visible folds traced on the July 2025 sheet from
    # (391970,4027150) to (392150,4026870), 610 x 950 inspection pixels.
    def pt(p):return [970+p[0]*180/610,2150-p[1]*280/950]
    def series(name,n,outer,inner,width):
        edges=[sh.LineString([pt(k) for k in pts]) for pts in (outer,inner)]
        for j,t in enumerate(np.linspace(.01,.99,n)):
            a,b=[np.array(k.interpolate(t,normalized=True).coords[0]) for k in edges]
            roof.rib(a,b,width,.285,'Copper fold' if 'span' in name else 'Cool metal',name)

    series('north span',31,[(161,116),(251,122),(347,137)],[(153,168),(246,190),(338,196)],1.48)
    series('south span',22,[(144,441),(212,441),(281,460)],[(136,489),(212,511),(273,511)],1.52)
    series('west upper',13,[(110,197),(89,253),(84,288)],[(158,195),(158,285)],1.66)
    series('west lower',13,[(84,321),(96,411)],[(157,325),(148,418)],1.66)
    series('east fan',20,[(352,209),(386,225),(412,251),(439,288),(449,330)],
           [(337,271),(368,289),(384,311),(388,335)],1.33)
    series('oval fan',14,[(339,450),(372,450),(407,431),(437,400),(447,375)],
           [(326,422),(347,397),(367,382),(394,371),(422,367)],1.88)
    series('entry wing',26,[(290,549),(286,610),(295,665),(319,727),(367,808)],
           [(336,554),(335,611),(347,675),(367,733),(396,782)],1.96)
    series('great hall',14,[(146,698),(134,731),(140,787)],[(201,703),(207,742),(185,791)],1.65)

def buildings(layer):
    crystal(layer)
    r=Roof(layer,'w424950621','Bentonville Public Library')
    r.cap('Pale limestone',lambda x,y: (x<582 and y<410) or (x>640 and y>454),
        'Pearl frame','Pale limestone')
    library(r)
    for p,q,w,n in [((605.5,463.1),(605.7,475.7),6.35,6),((578.6,427.9),(588.4,427.9),3.25,5)]:
        r.panel(p,q,w,n,'Clerestory glazing','library skylight')
    r=Roof(layer,'w533182186','Scott Family Amazeum')
    r.cap('Slate coping',lambda x,y: x<1586 and y>1685,'Pearl frame')
    amazeum(r)
    for x in np.linspace(1580.8,1644.6,50):
        r.rib((x,1642),(x+.25,1670.9),.14,.119,'Light seam','south hall rib',2.2)
    r.panel((1628,1700.8),(1644,1700.7),6.3,5,'Cool metal','upper service bay')
    r=Roof(layer,'w896842909','8th Street Market')
    r.cap('Slate coping')
    r.panel((1335.7,87),(1352.8,86.8),3.35,11,'Clerestory glazing','market skylight')
    r=Roof(layer,'w896842916','The Momentary')
    r.cap('Concrete',lambda x,y:1123<x<1127 and 245<y<260)
    r.panel((1126,282),(1135,282),8.65,6,'Clerestory glazing','glazed link')
    for a,b,w in [((1109,261),(1115,261),1.4),((1149,288),(1153,288),1.6)]:
        r.panel(a,b,w,3,'Vent grille','plant screen')
    r=Roof(layer,'w952075842','Bentonville High School')
    r.cap('School coping',lambda x,y:1779<x<1814 and y>-1439)
    # Centers of the repeated bright roof vents, NW origin of 950px inspection crop.
    for x,y in [(240,209),(364,213),(345,241),(290,256),(290,282),(235,330),
                (357,333),(476,218),(469,236),(471,319),(528,218),(666,253),
                (666,314),(586,380),(665,382),(604,346),(563,218),(589,362)]:
        c=np.array([1580+x*390/950,-1380-y*390/950])
        r.panel(c-[1.78,0],c+[1.78,0],2.4,3,'Vent grille','roof vent')
    for tag,name in [('w912555497','Washington Junior High School'),('w967683316','Ruth Barker Middle School'),
                     ('w952075843','Bentonville High School north building')]:
        Roof(layer,tag,name).cap('School coping')
    r=Roof(layer,'w1002587034','Peel Mansion')
    r.cap('Pearl frame')
    peel(r)
    for a,b in [((-665.7,607),(-667.4,619.6)),((-670,591.3),(-637,586.8)),((-654,596.7),(-655.3,583))]:
        r.rib(a,b,.65,.17,'Red metal','roof fold')
    for tag,name in [('w1072902859','Thaden Library'),('w912503501','South Hall east'),
                     ('w1072902849','South Hall west'),('w912503502','Home Building'),
                     ('w1072902858','Great Hall')]:
        r=Roof(layer,tag,'Thaden School · '+name)
        r.cap('Pearl frame')
        x,y,x1,y1=r.poly.bounds
        axis=np.array([-.2,1.]) if tag=='w1072902858' else np.array([.03,1.])
        for i in np.arange(x-2,x1+10,1.02):
            a=np.array([i,y])
            r.rib(a,a+(y1-y+.08)*axis,.096,.082,
                 'Sage seam' if name.startswith('South') else 'Light seam','standing seam',5.5)

def col(layer,p,z,z1,r,mat,what,n=10):
    a=np.arange(n)*2*np.pi/n
    ring=p+r*np.column_stack((np.cos(a),np.sin(a)))
    layer.loft(np.stack([np.c_[ring,np.full(n,h)] for h in (z,z1)]),mat,what)

def library(r):
    # NAIP drum center and diameter, cap height from fitted roof.
    l=r.l
    center=np.array([575.65,406.05])
    ztop=np.median(r.v[np.linalg.norm(r.v[:,:2]-center,axis=1)<4.22,2])+.067
    assert ztop>51.15
    col(l,center,47.94,ztop,4.22,'Library brick','brick drum',48)
    col(l,center,ztop-.18,ztop+.07,4.34,'Red metal','drum crown',48)
    for angle in np.deg2rad([173,211,249,287]):
        u=np.array([np.cos(angle),np.sin(angle)])
        t=left(u)
        for radius,width,high,d,mat in [(4.24,.93,2.2,.19,'Pearl frame'),(4.34,.68,1.96,.105,'Blue glazing'),(4.42,.07,2,.072,'Pearl frame')]:
            p=center+u*radius
            l.beam(np.r_[p,48.721+high/2]-np.r_[t*width/2,0],np.r_[p,48.721+high/2]+np.r_[t*width/2,0],d,high,mat,'drum window')
    # Curved projecting lower fascia aligned with the SW footprint.
    arc=r.v[:23,:2]
    curve=np.vstack([arc,[[608,396.1]]])
    a=np.diff(curve,axis=0)
    norm=np.column_stack((a[:,1],-a[:,0]))/np.linalg.norm(a,axis=1)[:,None]
    norm=np.vstack([norm[0],(norm[1:]+norm[:-1])*.5,norm[-1]])
    def ring(off,h):
        return np.c_[curve+off*norm,np.full(len(curve),h)]
    for width,lo,hi,mat in [(1.25,47.77,48.17,'Concrete'),(1.36,48.13,48.29,'Pearl frame'),
                             (1.34,47.71,47.82,'Pale limestone')]:
        l.loft(np.stack([ring(-.15,lo),ring(width,lo),ring(width,hi),ring(-.15,hi)],axis=1),mat,'swept fascia')
    posts=list((curve+.88*norm)[[0,5,10,15,20]])+list(np.linspace(curve[-2]+norm[-2]*.88,curve[-1]+norm[-1]*.88,7)[1:])
    for p in posts:
        h=elev(p,l.pitch)
        col(l,p,h-.2,47.91,.157,'Pearl frame','arcade post')
        col(l,p,47.42,47.8,.23,'Pale limestone','post capital')

def amazeum(r):
    l=r.l
    # Modelled footprint already includes the roof footprint of the portico.
    # A shallow projected frame compensates for its closed west end.
    def bar(x,y1,y2,h,depth,height,mat,kind):
        l.beam([x,y1,h],[x,y2,h],depth,height,mat,kind)
    bar(1573.26,1696.9,1707.2,47.53,.45,10.079,'Entry glazing','atrium glass')
    for y in np.linspace(1697.06,1707.04,9):
        l.beam([1572.99,y,42.29],[1572.99,y,52.72],.1,.115,'Pearl frame','curtain mullion')
    for z in [45.71,47.85,49.9,51.99]:
        bar(1572.96,1696.91,1707.16,z,.103,.117,'Pearl frame','atrium rail')
    bar(1572.81,1699.3,1704.5,44.13,.42,3.86,'Amazeum orange','entry surround')
    for y in [1700.91,1702.89]:
        bar(1572.581,y-.965,y+.965,43.85,.14,3.05,'Pearl frame','door frame')
        for yc in [y-.472,y+.472]:
            bar(1572.505,yc-.414,yc+.414,43.9,.08,2.81,'Blue glazing','doors')
            l.beam([1572.453,yc,43.23],[1572.453,yc,43.81],.056,.081,'Cool metal','pull')
    for x in np.linspace(1569.67,1573.27,19):
        bar(x,1696.48,1707.64,52.328,.182,.216,'Cedar louvre','soffit board')
    bar(1571.46,1696.37,1707.74,52.574,4.09,.304,'Cool metal','overhang')
    for y in np.linspace(1697.03,1707.1,6):
        l.beam([1569.53,y,52.19],[1573.66,y,52.19],.132,.194,'Oak','joist')
    for x in [1570.11,1572.03]:
        for y in (1697.08,1707.05):
            p=np.array([x,y])
            col(l,p,elev(p,l.pitch)-.32,52.32,.125,'Cool metal','portico post',12)
    for a,b in r.edges:
        c=(a+b)/2
        if not (1685.4<c[1]<1691.6 and c[0]<1586.5):continue
        d=b[:2]-a[:2]
        u=unit(d); n=-left(u)
        l.beam(np.r_[a[:2]+n*.23,44.52],np.r_[b[:2]+n*.23,44.52],.37,3.94,'Cedar louvre','curved screen')
        count=max(2,round(np.linalg.norm(d)/.185))
        for p in a[:2]+(np.arange(count)[:,None]+.5)*d/count+n*.402:
            l.beam(np.r_[p,42.6],np.r_[p,46.55],.088,.105,'Cedar slat','cedar fin')

def peel(r):
    # East portico and cornice, attached at the short projecting bay.
    a=np.array([-634.87,583.27]);b=np.array([-634.12,588.6])
    d=b-a; t=unit(d);n=-left(t)
    l=r.l
    def pt(x,y,z):return np.r_[a+t*x+n*y,r.grade+z]
    width=np.linalg.norm(d)
    l.beam(pt(-.24,.815,4.05),pt(width+.24,.815,4.05),1.94,.32,'Pearl frame','balcony')
    for y in [1.63,.12]:
        for x in [-.082,width+.082]:
            p=pt(x,y,0)
            l.beam(np.r_[p[:2],elev(p[:2],l.pitch)-.21],pt(x,y,4.01),.16,.16,'Pearl frame','porch post')
    for h in (4.36,5.03):
        l.beam(pt(-.13,1.692,h),pt(width+.13,1.692,h),.11,.11,'Pearl frame','porch rail')
        for x in [-.102,width+.102]:
            l.beam(pt(x,-.03,h),pt(x,1.71,h),.1,.1,'Pearl frame','porch rail')
    for x in np.linspace(-.115,width+.115,22):
        l.beam(pt(x,1.682,4.194),pt(x,1.682,5.047),.067,.067,'Pearl frame','baluster')
    for j in range(15):
        for x in [0,width]:
            l.beam(pt(x-.168*(1+j%2),.025,.88+j*.51),pt(x+.168*(1+j%2),.025,.88+j*.51),.136,.328,'Pearl frame','corner quoin')

def park(layer):
    # OSM pitches are separate survey units. Verify park and city containment.
    land=gpd.read_parquet('derived/landuse.parquet')
    park=land[land.osm_id=='w254750618'].geometry.union_all()
    layer.site('Memorial Park',osm_id='w254750618',pitches={},inside_city=bool(CITY.covers(park)))
    pitches=layer.sites[layer.name]['pitches']
    for r in land[land.leisure.isin(['pitch','swimming_pool'])].itertuples():
        g=r.geometry
        if not park.covers(g.representative_point()) or not CITY.covers(g):continue
        sport=json.loads(r.tags).get('sport')
        if sport not in ('baseball','tennis','basketball','soccer','beachvolleyball') and r.osm_id!='w145170111':continue
        if g.area<200:continue
        pts=np.array(g.exterior.coords[:-1])-O[:2]
        tag=r.osm_id
        pitches[tag]=sport or 'pool'
        def floor(p):return elev(p,layer.pitch)
        if tag=='w145170111':
            layer.pad(g,'Pool water tone','swimming pool')
            for t in np.arange(1,9)/9:
                a=pts[2]*(1-t)+pts[3]*t
                # Parallel to the 50 m long axis.
                layer.line(a,a+unit(pts[4]-pts[3])*49.78,'Lane','lane separator',.11)
            for a,b in zip(pts,np.roll(pts,-1,axis=0)):
                layer.line(a,b,'Pearl frame','pool coping',.34)
            continue
        if sport=='baseball':
            # Field perimeter including the backstop and outfield arc.
            for a,b in zip(pts,np.roll(pts,-1,axis=0)):
                n=max(1,round(np.linalg.norm(a-b)/5.0))
                foot=np.linspace(a,b,n+1)
                z=floor(foot)
                for p,h in zip(foot[:-1],z[:-1]):
                    layer.beam(np.r_[p,h-.14],np.r_[p,h+1.5],.075,.075,'Screen','field post')
                for lift in [1.44]:
                    rad=.101
                    p=np.c_[foot,z+lift]
                    for x,y in zip(p,p[1:]):
                        layer.beam(x,y,rad,rad,'School coping','field rail')
            continue
        if len(pts)!=4:continue
        j=np.linalg.norm(np.roll(pts,-1,axis=0)-pts,axis=1).argmax()
        a,b,c,d=np.roll(pts,-j,axis=0)
        if sport in ('tennis','beachvolleyball'):
            if sport=='tennis':
                layer.pad(g,'Court blue','tennis court')
                for x,y in zip(pts,np.roll(pts,-1,axis=0)):
                    layer.line(x,y,'Court white','court line')
                for t in (.125,.875):layer.line(a*(1-t)+d*t,b*(1-t)+c*t,'Court white','singles line')
                for t in (.231,.769):
                    x=a*(1-t)+b*t;y=d*(1-t)+c*t
                    layer.line(x*.875+y*.125,y*.875+x*.125,'Court white','service line')
                x=(a+d)/2;y=(b+c)/2
                layer.line(x*.766+y*.234,y*.766+x*.234,'Court white','service divider')
            x=(a+b)/2;y=(d+c)/2
            center=(x+y)/2
            v=unit(y-x)
            half=5.9 if sport=='tennis' else 4.75
            p,q=center-half*v,center+half*v
            low,high=(.155,1.06) if sport=='tennis' else (1.48,2.44)
            h=max(floor(p),floor(q))
            for t in [p,q]:
                layer.beam(np.r_[t,floor(t)-.18],np.r_[t,h+high+.064],.092,.092,'Net','net post')
            for z in np.linspace(low,high,7):
                layer.beam(np.r_[p,h+z],np.r_[q,h+z],.034,.047,'Court white' if z==high else 'Net','net band')
            for t in np.linspace(.03,.97,21):
                k=p*(1-t)+q*t
                layer.beam(np.r_[k,h+low],np.r_[k,h+high],.023,.021,'Net','net mesh')
        if sport=='soccer':
            for p,q in ((a,d),(b,c)):
                center=(p+q)/2
                axis=unit(p-q)
                half=3.66 if g.area>5000 else 2.438 if g.area>2000 else 1.82
                h=max(floor(center-axis*half),floor(center+axis*half))+(2.44 if half>3 else 1.85)
                for k in [center-axis*half,center+axis*half]:
                    layer.beam(np.r_[k,floor(k)-.15],np.r_[k,h],.12,.12,'Court white','goal post')
                layer.beam(np.r_[center-axis*half,h],np.r_[center+axis*half,h],.134,.135,'Court white','goal bar')
        if sport=='basketball':
            for p,q,other in ((a,d,b),(b,c,a)):
                center=(p+q)/2
                t=unit(p-q); n=unit(other-p)
                h=floor(center)
                def at(x,y,z):return np.r_[center+t*x+n*y,h+z]
                layer.beam(at(0,-.69,-.18),at(0,-.69,3.53),.152,.152,'Net','basket support')
                layer.beam(at(0,-.71,3.45),at(0,1.23,3.45),.13,.13,'Net','basket support')
                layer.beam(at(-.91,1.22,3.43),at(.91,1.22,3.43),.117,1.06,'Court white','backboard')
                hoop=[at(.225*np.sin(s),1.48+.225*np.cos(s),3.05) for s in np.linspace(0,np.pi*2,13)]
                for u,v in zip(hoop,hoop[1:]):layer.beam(u,v,.035,.034,'Rim','basket rim')

def bridge(layer):
    from paving import routes
    frame=routes()
    row=frame[frame.osm_id=='w246638655'].iloc[0]
    assert row.bridge=='yes' and CITY.covers(row.geometry)
    layer.site('Bella Vista Lake Trail',osm_id=row.osm_id,length_m=row.geometry.length,
               width_m=row.width_m,width_source=row.width_source,inside_city=True)
    a,b=np.asarray(row.geometry.coords)-O[:2]
    n=left(unit(b-a));w=row.width_m/2
    k=np.linspace(a,b,33)
    z=elev(k,layer.pitch)
    deck=np.maximum(np.linspace(z[0],z[-1],len(k)),z)+.143
    def ring(off,h):return np.c_[k+n*off,deck+h]
    layer.loft(np.stack([ring(-w,-.19),ring(w,-.19),ring(w,0),ring(-w,0)],axis=1),'Bridge timber','trail deck')
    for s in [-1,1]:
        p=ring(s*(w-.074),0)
        for a,b in zip(p,p[1:]):
            layer.beam(a-.18*Z,b-.18*Z,.22,.22,'Trail girder','stringer')
        for a in p[::2]:
            layer.beam(a-.057*Z,a+1.25*Z,.109,.109,'Iron rail','rail post')
        for i,(a,b) in enumerate(zip(p[::2],p[2::2])):
            layer.beam(a+1.18*Z,b+1.18*Z,.124,.112,'Iron rail','handrail')
            layer.beam(a+.18*Z,b+.18*Z,.08,.08,'Trail girder','rail')
            layer.beam(a+(.18 if i%2 else 1.18)*Z,b+(1.18 if i%2 else .18)*Z,.075,.074,'Trail girder','rail brace')


def main():
    global ROWS,V,F,LIMITS,CITY
    CITY=limits()
    ROWS=gpd.read_parquet('derived/modeled.parquet').set_index('identifier')
    with np.load('derived/structures.npz') as d:
        V,F=d['v'],d['f']
    LIMITS=np.maximum.accumulate(F[:,0])
    report=dict(sources=['OSM','USGS 3DEP','USDA NAIP July 2025','Microsoft','Arkansas GIS Office'],lod=[])
    for pitch in [32,8]:
        layer=Layer(pitch)
        buildings(layer)
        park(layer)
        bridge(layer)
        report['lod'].append(dict(**layer.save(),solids_per_site=layer.counts))
    report.update(sites=layer.sites)
    Path('reports/places.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    main()
