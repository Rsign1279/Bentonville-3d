"""Closed ground-cover prototypes at observed habitat samples. See docs/understory.md."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import trimesh

from ground import ground
from limits import ORIGIN
from realtime_check import topology

# Colour variation includes shaded leaf undersides, bark, dry litter, grain,
# moss and mineral changes. RGB triples are encoded sRGB, independent by mesh.
PALETTES = [
    [(48,73,28),(82,117,37),(109,141,44),(153,166,74),(180,167,81)],
    [(44,70,33),(62,102,42),(92,128,47),(128,154,64),(159,152,72)],
    [(73,80,28),(103,112,37),(132,133,56),(164,161,78),(191,171,98)],
    [(79,61,44),(34,64,29),(56,94,39),(72,115,47),(105,142,59)],
    [(75,58,39),(40,62,28),(72,97,31),(98,121,40),(121,146,58)],
    [(85,65,48),(28,59,41),(48,86,48),(59,103,56),(89,131,61)],
    [(91,84,72),(122,117,101),(155,146,122),(180,170,147),(120,123,85)],
    [(83,78,69),(112,108,95),(140,132,118),(162,158,143),(105,114,74)],
    [(99,80,61),(134,111,87),(169,148,119),(185,165,139),(123,119,84)]
]


class Plant:
    def __init__(self,variant):
        self.rng=np.random.default_rng(104201+variant)
        self.parts=[]
        self.roots=[]

    def add(self,v,f,material):
        self.parts.append((np.asarray(v),np.asarray(f),np.broadcast_to(material,(len(f),))))

    def tapered(self,centres,radii,angle,colors,root=False,n=3):
        """Section loft with a closed basal polygon and a single terminal point."""
        a=angle+np.arange(n)*2*np.pi/n
        ring=np.c_[np.cos(a),np.sin(a)]
        stations=[]
        for centre,radius in zip(centres,radii):
            stations.append(centre+np.c_[ring*radius,np.zeros(n)])
        v=np.vstack([*stations,centres[-1]])
        f=[]
        face=[]
        for k in range(1,n-1):
            f.append([0,k+1,k]);face.append(colors[0])
        for i in range(len(stations)-1):
            for j in range(n):
                a=i*n+j
                b=i*n+(j+1)%n
                f.extend(((a,b,b+n),(b+n,a+n,a)))
                face.extend([colors[i],colors[i]])
        top=len(v)-1
        for j in range(n):
            f.append([top-n+j,top-n+(j+1)%n,top])
            face.append(colors[-1])
        if root:self.roots.extend(v[:n])
        self.add(v,f,face)

    def cluster(self,centre,radii,detail,base=1,stone=False):
        """Perturb an icosahedral crown, seed case or embedded mineral fragment."""
        s=trimesh.creation.icosphere(subdivisions=detail)
        unit=np.asarray(s.vertices)
        a=self.rng.uniform(0,np.pi)
        turn=np.array([[np.cos(a),np.sin(a),0],[-np.sin(a),np.cos(a),0],[0,0,1]])
        xyz=unit@turn*self.rng.uniform(.82,1.17,(len(unit),1))
        if stone:
            xyz[:,2]=np.where(xyz[:,2]>.53,.55+.38*(xyz[:,2]-.53),xyz[:,2])
            xyz[:,0]+=.125*xyz[:,2]
        v=xyz*radii+centre
        f=np.asarray(s.faces)
        z=xyz[f,2].mean(axis=1)
        mat=np.clip(np.floor(base+1.45+z*1.65+self.rng.uniform(-.6,.6,len(f))),base,4)
        if stone:
            mat=np.minimum(mat,3)
            mat[(z>0)&(self.rng.random(len(f))<.09)]=4
            self.roots.append(v[v[:,2].argmin()])
        self.add(v,f,mat)

    def grass(self,k):
        # Alternate slender upright, broad arching, and tawny seed-bearing forms.
        for j in range((19,21,18)[k]):
            a=j*2.39996+self.rng.uniform(-.2,.2)
            u=np.array([np.cos(a),np.sin(a),0])
            r=self.rng.uniform(.105,.49)
            seed=k==2 and j%6==0
            h=(.55 if seed else (1.02-r)*(.48,.36,.54)[k])*self.rng.uniform(.8,1.11)
            if seed:r*=.38
            w=(.013 if seed else self.rng.uniform(.018,.032))
            points=[u*.017-[0,0,.15],u*(.22*r)+[0,0,.46*h],u*(.6*r)+[0,0,.84*h],u*r+[0,0,h]]
            m=self.rng.integers(1,4)
            self.tapered(points,[w*.72,w,w*.65],a,[0,m,m+1],True)
            if seed:self.cluster(points[-1],[.023,.021,.061],0,3)

    def shrub(self,k):
        height=(1.01,1.31,.87)[k]
        # Multiple canes diverge from a basal crown. Lobes overlap the stems
        # and the surrounding individual terminal leaf clusters.
        for i in range(8):
            a=i*2.39996
            r=self.rng.uniform(.265,.432) if i else 0
            h=height*self.rng.uniform(.80,1.10)*(1-.88*r)
            u=np.array([np.cos(a),np.sin(a),0])
            crown=u*r+[0,0,h]
            self.tapered([u*.027-[0,0,.175],u*r*.52+[0,0,h*.53],crown],
                         [.044 if not i else .024,.019],a,[0,0],True,4)
            rx=self.rng.uniform(.242,.324)
            rz=height*self.rng.uniform(.26,.39)
            self.cluster(crown,[rx,rx*.92,rz],1 if i%3==0 else 0)
            for j in range(2):
                b=self.rng.uniform(0,2*np.pi)
                reach=np.array([np.cos(b)*rx*.73,np.sin(b)*rx*.73,rz*.49])
                self.cluster(crown+reach,[rx*.54,rx*.48,rz*.55],0,2 if j else 1)

    def stones(self,k):
        self.cluster([0,0,.062],[.615,.414,(.32,.51,.37)[k]],1,0,True)
        for j in range(2+k):
            a=.4+j*2.39996
            offset=[.53*np.cos(a),.38*np.sin(a),.028]
            self.cluster(offset,[.23,.17,.18],0,0,True)

    def export(self,k,data):
        v,f,m=zip(*self.parts)
        offsets=np.cumsum([0]+[len(p) for p in v[:-1]])
        verts=np.vstack(v).astype('f')
        faces=np.vstack([p+i for i,p in zip(offsets,f)]).astype('i')
        mat=np.concatenate(m).astype('uint8')
        colors=np.array(PALETTES[k],dtype='uint8')
        assert len(mat)==len(faces) and mat.max()<len(colors)
        assert topology(verts,faces)==len(self.parts)
        _,rev=np.unique(verts,axis=0,return_inverse=True)
        assert len(np.unique(np.sort(rev.ravel()[faces],axis=1),axis=0))==len(faces)
        for name,values in [('v',verts),('f',faces),('mat',mat),('colors',colors)]:
            data[name+str(k)]=values
        return dict(index=k,faces=len(faces),vertices=len(verts),
                    closed_positive_solids=len(self.parts),roots_sampled=len(self.roots))


def templates(data):
    checks=[]
    roots=[]
    for k in range(9):
        plant=Plant(k)
        (plant.grass,plant.shrub,plant.stones)[k//3](k%3)
        checks.append(plant.export(k,data))
        roots.append(np.asarray(plant.roots))
    return roots,checks


def select(xy,cat,rng):
    """Take one original observation per occupied cell before dense infill."""
    rocks=np.flatnonzero(cat==3)
    shrubs=np.flatnonzero(cat==2)
    grass=np.flatnonzero(cat==1)
    def subset(ids,pitch,n):
        order=rng.permutation(ids)
        cells=np.floor(xy[order]/pitch)
        _,i=np.unique(cells,return_index=True,axis=0)
        first=np.zeros(len(order),bool)
        first[i]=True
        return np.r_[order[first],order[~first]][:n]
    available=80000-len(rocks)
    chosen_shrubs=subset(shrubs,64,min(21500,available))
    chosen_grass=subset(grass,32,available-len(chosen_shrubs))
    return rng.permutation(np.r_[rocks,chosen_shrubs,chosen_grass])


def positions(data,roots,pitch):
    """Place all root sections into the triangular terrain at actual XY."""
    sites=data['sites' if pitch==8 else 'sites32']
    z0=ground(*(sites[:,:2].astype(float)+ORIGIN[:2]).T,pitch)-ORIGIN[2]
    least=np.full(len(sites),np.inf)
    for k,base in enumerate(roots):
        members=np.flatnonzero(data['kind']==k)
        for chunk in range(0,len(members),3000):
            i=members[chunk:chunk+3000]
            c=np.cos(data['angle'][i,None])
            s=np.sin(data['angle'][i,None])
            u,v,w=(base[None,:,:]*data['scale'][i,None,:]).transpose(2,0,1)
            x=(sites[i,None,0]+u*c-v*s).astype('f').astype(float)
            y=(sites[i,None,1]+u*s+v*c).astype('f').astype(float)
            z=ground(x+ORIGIN[0],y+ORIGIN[1],pitch)-ORIGIN[2]-w
            cap=np.min(z,axis=1)
            sites[i,2]=np.minimum(z0[i]-.006,cap-.009)
            least[i]=cap-sites[i,2]
    assert np.isfinite(sites).all() and least.min()>.0089
    burial=z0-sites[:,2]
    # On a steep bank a stone partly buried uphill can be exposed downhill.
    # Check all rock vertices and the highest vertex of each grass/shrub.
    exposed=np.empty(len(sites))
    for k in range(len(roots)):
        i=np.flatnonzero(data['kind']==k)
        v=data['v'+str(k)]
        if k<6:v=v[[v[:,2].argmax()]]
        a=data['angle'][i,None]
        u,w,h=(v[None,:,:]*data['scale'][i,None,:]).transpose(2,0,1)
        x=sites[i,None,0]+u*np.cos(a)-w*np.sin(a)
        y=sites[i,None,1]+u*np.sin(a)+w*np.cos(a)
        z=ground(x.astype(float)+ORIGIN[0],y.astype(float)+ORIGIN[1],pitch)-ORIGIN[2]
        exposed[i]=np.max(h+sites[i,None,2]-z,axis=1)
    assert exposed.min()>.01
    return dict(minimum_exposure_at_checked_vertices_m=float(exposed.min()),
                minimum_root_burial_m=float(least.min()),
                median_anchor_burial_m=float(np.median(burial)),
                maximum_anchor_burial_m=float(np.max(burial)))


def produce():
    data={}
    roots,checks=templates(data)
    path=Path('derived/habitat.npz')
    rng=np.random.default_rng(20250711)
    with np.load(path) as z:
        xy=np.c_[z['x'],z['y']]
        ids=select(xy,z['kind'],rng)
        cat=z['kind'][ids]
        extent=z['extent'][ids]
        points=xy[ids]
    count=len(ids)
    assert len(np.unique(ids))==count and set(cat)=={1,2,3}
    kind=((cat-1)*3+rng.integers(0,3,count)).astype('uint8')
    # Account for aspect differences in the templates while keeping every
    # rotated footprint inside its original habitat sample's support radius.
    scale=np.array([[.88,.88,1.06],[.88,.88,1.13],[.87,.87,1.04],
                    [1.22,1.22,1.08],[1.29,1.29,.93],[1.23,1.23,1.1],
                    [1.16,1.21,1.51],[1.16,1.18,1.01],[1.15,1.19,1.43]])[kind]
    scale*=extent[:,None]*rng.uniform(.94,1.055,(count,3))
    data['scale']=scale.astype('f')
    data['angle']=rng.uniform(0,2*np.pi,count).astype('f')
    data['kind']=kind
    data['sites']=np.c_[points,np.zeros(count)].astype('f')
    data['sites32']=data['sites'].copy()
    assert np.all(data['scale']>0)
    report={'count':count,'prototypes':len(checks),'meshes':checks,
            'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'source_samples':len(xy),'grass':int((cat==1).sum()),
            'shrubs':int((cat==2).sum()),'rock_candidates':int((cat==3).sum()),
            'by_prototype':np.bincount(kind).tolist(),
            'minimum_point_spacing_m':float(cKDTree(points).query(points,k=2)[0][:,1].min())}
    for pitch in (8,32):
        report[str(pitch)]=positions(data,roots,pitch)
    for k,check in enumerate(checks):
        i=np.flatnonzero(kind==k)
        verts=data['v'+str(k)]
        bound=np.linalg.norm(verts[:,:2],axis=1).max()*data['scale'][i,:2].max(axis=1)
        assert np.all(bound<=extent[i])
        # Test the smallest representative far from the origin, where
        # float32 rounding has its greatest effect on thin geometry.
        j=i[np.argmin(data['scale'][i].prod(axis=1))]
        a=data['angle'][j];c=np.cos(a);s=np.sin(a)
        sample=(verts*data['scale'][j])@np.array([[c,s,0],[-s,c,0],[0,0,1]])
        assert topology((sample+[11000,-12000,100]).astype('f'),data['f'+str(k)])==check['closed_positive_solids']
        check['maximum_plan_radius_m']=round(float(bound.max()),4)
    out=Path('derived/understory.npz')
    np.savez_compressed(out,**data)
    with np.load(out) as check:
        assert all(np.array_equal(check[k],v) for k,v in data.items())
    Path('reports/understory.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    produce()
