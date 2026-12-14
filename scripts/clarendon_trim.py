"""Illustrative relief patterns attached to the measured Clarendon envelopes.

This script consumes wall edges and orthophoto drive traces only. It makes no
claims about the location or configuration of private doors or windows.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path

import numpy as np


FINISH = {
    'fascia':'454942', 'reveal':'373d3c', 'plinth':'887868',
    'limestone':'d6c6b0', 'ivory':'f0ebdf', 'dove':'d0d7d7',
    'glazing slate':'3a5061', 'glazing sky':'526e7a', 'glazing shadow':'2f3e46',
    'oak':'926a4a', 'spruce':'5c6c68', 'stone':'978b7b',
}
# Bottom ring is CCW seen from above. All pieces extend behind their host.
TRI = np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7]]+
               [[i,j,k] for i in range(4) for j,k in
                [((i+1)%4,(i+1)%4+4),((i+1)%4+4,i+4)]],dtype='i')
ORIGIN=np.array([391000.,4025000.])


def driveways():
    # Read the same survey-registered image annotations as the road script,
    # keeping its considerably larger GIS dependency stack out of memory.
    tree=ast.parse(Path('scripts/clarendon_roads.py').read_text())
    values={s.targets[0].id:ast.literal_eval(s.value) for s in tree.body
            if isinstance(s,ast.Assign) and isinstance(s.targets[0],ast.Name)
            and s.targets[0].id in ('FRAME','APRON')}
    offset=np.array(values['FRAME'])[[0,3]]-ORIGIN
    return {k:offset+np.array(v).reshape(4,2)/[3,-3] for k,v in values['APRON'].items()}


def walls(suffix,pitch):
    with np.load('derived/clarendon'+suffix+'.npz') as pack:
        v=pack['v']
        quads=pack['f'][pack['mat']==6].reshape(-1,6)
        assert pack['names'][6]=='Clarendon walls'
    a,b=quads[:,5],quads[:,2]
    assert np.array_equal(v[quads[:,0],:2],v[a,:2])
    with np.load(f'derived/lattice{pitch}.npz') as dem:
        # Evaluate the same triangle interpolation as scripts/ground.py.
        x,y=((v[a,:2].astype(float)+ORIGIN-[dem['x'],dem['y']])/pitch).T
        i,j=x.astype(int),y.astype(int)
        u,w=x-i,y-j
        h=dem['z']
        ground=((1-np.maximum(u,w))*h[j,i]+np.minimum(u,w)*h[j+1,i+1]+
                np.maximum(u-w,0)*h[j,i+1]+np.maximum(w-u,0)*h[j+1,i])-350
    ends=np.flatnonzero(b<a)+1
    assert len(ends)==72 and ends[-1]==len(a)
    for lot,(lo,hi) in enumerate(zip(np.r_[0,ends[:-1]],ends),1):
        ring=v[a[lo:hi]].astype(float)
        assert np.array_equal(np.roll(a[lo:hi],-1),b[lo:hi])
        segments=np.roll(ring[:,:2],-1,axis=0)-ring[:,:2]
        unit=segments/np.linalg.norm(segments,axis=1)[:,None]
        turns=np.flatnonzero(np.linalg.norm(unit-np.roll(unit,1,axis=0),axis=1)>.003)
        runs=[]
        for start,stop in zip(turns,np.r_[turns[1:],turns[0]+len(ring)]):
            idx=np.arange(start,stop+1)%len(ring)
            runs.append(Wall(ring[idx], ground[lo:hi][idx], float(v[quads[lo,0],2])))
        yield lot,runs


class Wall:
    def __init__(self,ring,ground,base):
        self.xy=ring[0,:2]
        d=ring[-1,:2]-self.xy
        self.L=float(np.linalg.norm(d))
        self.t=d/self.L
        self.n=np.array([self.t[1],-self.t[0]])
        self.x=(ring[:,:2]-self.xy)@self.t
        self.d=(ring[:,:2]-self.xy)@self.n
        self.top=ring[:,2]
        self.grade=ground
        self.base=base
        assert np.all(np.diff(self.x)>0) and np.abs(self.d).max()<.004

    def gate(self,drive):
        """Require the visible drive to extend outwards from a long wall."""
        if self.L<3.55:
            return
        x=(drive-self.xy)@self.t
        d=(drive-self.xy)@self.n
        if np.mean(d)<2 or np.ptp(d)<8 or abs(d.min())>2.4:
            return
        lo,hi=max(.26,x.min()+.34),min(self.L-.26,x.max()-.34)
        w=min(5.6,hi-lo)
        if w<3.0:
            return
        c=np.clip(np.mean(x[np.argsort(d)[:2]]),lo+w/2,hi-w/2)
        return (w-.5*abs(d.min()),c-w/2,c+w/2,float(d.min()))

    def surface(self,a,b):
        x=np.r_[a,self.x[(self.x>a)&(self.x<b)],b]
        return (np.interp(x,self.x,self.grade).max(),np.interp(x,self.x,self.top).min())


class Cladding:
    def __init__(self,master):
        self.master=master
        self.components=[]
        self.materials=[]
        self.counts=Counter()
        self.gates=[]
        self.inset=1.
        self.clearance=1.

    def slab(self,kind,paint,a,b,z,height,depth,rise=0.):
        """Embed a closed, potentially sloped strip into the source wall."""
        wall=self.wall
        assert b>a and height>0 and a>0 and b<wall.L
        back=-.019-depth*.05
        corners=(wall.xy+np.array([a,a,b,b])[:,None]*wall.t+
                 np.array([back,depth,depth,back])[:,None]*wall.n)
        quad=np.empty((8,3),'f')
        quad[:4,:2]=corners
        quad[4:,:2]=corners
        quad[:4,2]=[z,z,z+rise,z+rise]
        quad[4:,2]=[z+height,z+height,z+rise+height,z+rise+height]
        # Verify contact in float32 output coordinates against every host
        # wall breakpoint spanned by the strip and its actual top and base.
        rel=quad[:4,:2].astype(float)-wall.xy
        dist=rel@wall.n
        inside=-max(dist[0],dist[3])+wall.d.min()
        outside=min(dist[1],dist[2])-wall.d.max()
        x=np.r_[a,wall.x[(wall.x>a)&(wall.x<b)],b]
        low=z+rise*(x-a)/(b-a)
        clear=min(low.min()-wall.base,(np.interp(x,wall.x,wall.top)-low-height).min())
        assert min(inside,outside)>.012 and clear>.008, (kind,inside,outside,clear)
        self.inset=min(self.inset,inside)
        self.clearance=min(self.clearance,clear)
        self.components.append(quad)
        self.materials.append(list(FINISH).index(paint))
        self.counts[kind]+=1

    def window(self,x,w,z,h,side):
        a,b=x-w/2,x+w/2
        trim=self.trim
        blue=['glazing slate','glazing sky','glazing shadow'][(self.lot+side)%3]
        self.slab('casing',trim,a,b,z,h,.068)
        self.slab('blue panel',blue,a+.093,b-.093,z+.098,h-.196,.084)
        self.slab('sill','limestone',a-.072,b+.072,z-.075,.092,.177)
        self.slab('rail',trim,a+.083,b-.083,z+.54*h,.046,.113)
        if self.master or w>1.04:
            self.slab('stile',trim,x-.026,x+.026,z+.092,h-.184,.124)
        if self.master:
            self.slab('header',trim,a-.05,b+.05,z+h-.02,.083,.147)
            self.slab('reveal','reveal',a-.045,b+.045,z-.04,h+.085,.043)

    def panels(self,a,b,side):
        span=b-a
        if span<1.97:
            return
        count=max(1,round(span/3.65))
        width=min([1.29,1.13,1.47][self.lot%3],span/count-.86)
        for i in range(count):
            x=a+span*(i+.5)/count
            grade,top=self.wall.surface(x-width/2-.10,x+width/2+.10)
            for k in range(2):
                z=grade+.83+k*2.89
                h=min(1.59,top-z-.44)
                if h>1.08:
                    self.window(x,width,z,h,side)

    def garage(self,a,b,delta):
        floor,top=self.wall.surface(a-.11,b+.11)
        z=floor+.075
        h=min(2.49,top-z-.44)
        if h<1.95:
            return False
        self.gates.append(dict(lot=self.lot,width_m=round(b-a,3),drive_edge_m=round(delta,3)))
        self.slab('garage surround',self.trim,a-.11,b+.11,z-.025,h+.14,.059)
        self.slab('garage field','reveal',a,b,z,h,.073)
        finish=['spruce','oak','stone'][self.lot%3]
        for row in range(5):
            self.slab('garage course',finish,a+.048,b-.048,z+row*h/5+.018,h/5-.034,.091)
        for i in range(4):
            c=a+(i+.5)*(b-a)/4
            w=(b-a)/11
            self.slab('garage accent','glazing shadow',c-w,c+w,z+h-.33,.19,.104)
        self.slab('garage cap',self.trim,a-.20,b+.20,z+h+.083,.093,.22)
        if top-z>5.18:
            for c in [a+(b-a)*.31,a+(b-a)*.69]:
                self.window(c,.99,z+3.34,1.36,2)
        return True

    def decorate(self,lot,runs,drive):
        self.lot=lot
        self.trim=['ivory','dove','ivory','limestone'][lot%4]
        choices=[(result[0],i,result[1:]) for i,r in enumerate(runs)
                 if (result:=r.gate(drive)) is not None]
        gate=max(choices,default=(0,-1,None))
        for i,r in enumerate(runs):
            self.wall=r
            for x,y in zip(r.x[:-1],r.x[1:]):
                a,b=max(x+.004,.036),min(y-.004,r.L-.036)
                if b-a<.1: continue
                start,end=np.interp([a,b],r.x,r.top)
                self.slab('fascia','fascia',a,b,start-.236,.182,.207,end-start)
                if self.master:
                    self.slab('drip edge',self.trim,a+.003,b-.003,start-.121,.05,.232,end-start)
            if r.L<.48: continue
            a,b=.068,r.L-.068
            g0,g1=np.interp([a,b],r.x,r.grade)
            # A long raised plinth is split at grade changes when necessary.
            if np.ptp(r.grade)>.65:
                for s,t in zip(r.x[:-1],r.x[1:]):
                    p,q=s+.016,t-.016
                    if q-p<.08:continue
                    low,high=np.interp([p,q],r.x,r.grade)
                    self.slab('plinth','plinth',p,q,low+.084,.30,.062,high-low)
            else:
                self.slab('plinth','plinth',a,b,g0+.084,.30,.062,g1-g0)
            if i==gate[1] and self.garage(*gate[2]):
                self.panels(0.,gate[2][0]-.16,i)
                self.panels(gate[2][1]+.16,r.L,i)
            else:
                self.panels(0.,r.L,i)

    def save(self,suffix):
        v=np.vstack(self.components)
        count=len(self.components)
        f=(TRI+8*np.arange(count,dtype='i')[:,None,None]).reshape(-1,3)
        mat=np.repeat(np.array(self.materials,'i'),12)
        colors=np.array([list(bytes.fromhex(c)) for c in FINISH.values()],'uint8')
        names=['Clarendon trim '+k for k in FINISH]
        assert len(f)<(500000 if self.master else 250000)
        assert len(np.unique(mat))==len(names)
        key='derived/clarendon_trim'+suffix+'.npz'
        np.savez_compressed(key,v=v,f=f,mat=mat,colors=colors,names=names)
        with np.load(key) as saved:
            assert np.array_equal(saved['v'],v) and np.array_equal(saved['f'],f)
            assert np.array_equal(saved['mat'],mat)
        # Verify all closed solids via a shared directed-edge template and
        # independent signed-volume checks on each transformed instance.
        sides=(TRI*8+np.roll(TRI,-1,axis=1)).ravel()
        assert len(np.unique(sides))==36
        assert np.array_equal(np.sort(sides),np.sort((sides%8)*8+sides//8))
        solids=v.reshape(-1,8,3)
        dims=np.ptp(solids,axis=1)
        assert dims.min()>0
        minarea=minvol=1e6
        for i in range(0,count,1000):
            xyz=solids[i:i+1000].astype(float)
            a,b,c=(xyz-xyz[:,:1])[:,TRI].transpose(2,0,1,3)
            normal=np.cross(b-a,c-a)
            minarea=min(minarea,np.linalg.norm(normal,axis=-1).min()/2)
            minvol=min(minvol,(a*normal).sum(axis=(1,2)).min()/6)
        assert minarea>0 and minvol>0
        return dict(solids=count,triangles=len(f),vertices=len(v),attachments=count,
                    xyz_min_m=dims.min(axis=0).tolist(),min_signed_m3=minvol,
                    min_triangle_m2=minarea,min_inset_m=self.inset,
                    min_wall_margin_m=self.clearance,counts=dict(self.counts),
                    driveway_panels=self.gates,geometry_bytes_u16=v.nbytes+f.size*2)


def verify(suffix):
    """Reopen both meshes. Intersect the centre of each trim solid with a
    saved wall face along the solid's local outward axis. No design metadata
    or expected attachment points are used by this independent test.
    """
    from scipy.spatial import cKDTree
    from realtime_check import topology

    def cross(a,b):
        return a[...,0]*b[...,1]-a[...,1]*b[...,0]

    with np.load('derived/clarendon_trim'+suffix+'.npz') as detail:
        v,f=detail['v'],detail['f']
    count=topology(v,f)
    solids=v.reshape(-1,8,3).astype(float)
    assert len(solids)==count and len(v)==len(np.unique(v,axis=0))
    with np.load('derived/clarendon'+suffix+'.npz') as source:
        q=source['f'][source['mat']==6].reshape(-1,6)
        host=source['v'][q].astype(float)
    edges=host[:,[5,2]]
    index=cKDTree(edges[:,:,:2].mean(axis=1))
    total=0
    for offset in range(0,count,1000):
        points=solids[offset:offset+1000]
        back=points[:,[0,3,4,7]].mean(axis=1)[:,None]
        front=points[:,[1,2,5,6]].mean(axis=1)[:,None]
        ids=index.query(back[:,0,:2],k=12)[1]
        a,b=edges[ids,0],edges[ids,1]
        u=front-back
        d=b-a
        delta=a-back
        det=cross(u,d)
        det[np.abs(det)<1e-8]=np.nan
        t=cross(delta,d)/det
        along=cross(delta,u)/det
        low=host[ids,0,2]
        z=back[...,2]+t*u[...,2]
        valid=((along>=-1e-7)&(along<=1.0000001)&(t>0)&(t<1)&
               (z>low)&(z<a[...,2]+along*d[...,2]))
        total+=int(valid.any(axis=1).sum())
    assert total==count,(total,count)
    print('Verified',total,'closed solids intersect saved walls, suffix',suffix or 'real time')


def main():
    drives=driveways()
    results={}
    for suffix,pitch in [('',32),('8',8)]:
        box=Cladding(pitch==8)
        for lot,runs in walls(suffix,pitch):
            box.decorate(lot,runs,drives[lot])
        stats=box.save(suffix)
        print(pitch,stats['solids'],stats['triangles'],stats['geometry_bytes_u16'],stats['counts'])
        results[str(pitch)]=stats
    Path('reports/clarendon_trim.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    options=argparse.ArgumentParser(description=__doc__)
    options.add_argument('--check',action='store_true',help='Read back existing meshes and test attachments.')
    if options.parse_args().check:
        for suffix in ('','8'):
            verify(suffix)
    else:
        main()
