"""Author tileable PBR finishes and instancing masters, without outside assets."""
from pathlib import Path
import json

import numpy as np
import trimesh as tm
from PIL import Image

DEST=Path('master/finishes')
DEST.mkdir(parents=True,exist_ok=True)


def walls():
    rng=np.random.default_rng(107)
    sy,sx=384,448
    v,u=np.mgrid[:sy,:sx]
    for name in ['siding','brick','glass','metal','concrete','timber']:
        brick=name=='brick'
        wide=name in ('glass','metal','concrete')
        X=np.abs(u/sx-.5)
        Y=np.abs(v/sy-.49)
        if brick:
            row=v//8
            col=(u+row%2*14)//28
            where=(v%8==0)|((u+row%2*14)%28==0)
            intensity=rng.normal(.86,.08,(48,17))[row,col]
            intensity[where]=1.22
        elif name=='siding':
            intensity=.84+.14*np.minimum(v%24/5,1)
            intensity[v%24==0]=.53
        elif name=='metal':
            intensity=.9+.05*np.sin(u*np.pi/8)
            intensity[u%32==0]=.58
        elif name=='timber':
            intensity=rng.normal(.87,.09,(sx//14,))[u//14]
            intensity[u%14==0]=.46
        else:
            intensity=.9+.04*np.minimum(v%96/3,1)
            intensity[(u%224==0)|(v%96==0)]=.58
        pixels=np.repeat(intensity[:,:,None],3,axis=2)*231
        gloss=np.full((sy,sx),199.)
        trim=np.zeros((sy,sx),bool)
        wx,wy=(.483,.42) if name=='glass' else (.394,.247) if wide else (.228,.268)
        edge=np.maximum((X-wx)*sx,(Y-wy)*sy)
        trim[(edge<9)&(edge>=-3)]=True
        pixels[edge<10]=[73,64,61]
        pixels[(edge<6)&(edge>=1)]=[211,210,191]
        glass=edge<0
        panes=np.stack([66+v*.06,91+v*.078,106+v*.085],axis=-1)
        panes[(v>sy*.56)]*=.68
        pixels[glass]=panes[glass]
        gloss[glass]=46
        bars=((np.abs(u-sx/2)<2.5)|(np.abs(v-sy*.56)<2.5))
        if wide:bars |= np.abs(X-wx*.5)<.009
        pixels[glass&bars]=[41,47,50]
        detail=rng.normal(0,3.5,(sy,sx))
        pixels+=detail[:,:,None]
        Image.fromarray(np.uint8(np.clip(pixels,0,255))).save(DEST/(name+'.jpg'),quality=96,subsampling=0)
        Image.fromarray(np.uint8(gloss)).save(DEST/(name+'_r.png'))


def tree(seed,conifer):
    # Unit crown radius, unit total height. Scale by estimated canopy dimensions.
    rng=np.random.default_rng(seed)
    parts=[]
    def stem(p,q,r):
        parts.append((tm.creation.cylinder(radius=r,sections=7,segment=np.array([p,q])),0))
    def crown(center,r,level):
        mesh=tm.creation.icosphere(subdivisions=level)
        mesh.vertices*=rng.uniform(.82,1.10,(len(mesh.vertices),1))
        mesh.vertices=mesh.vertices*np.array(r)+center
        parts.append((mesh,int(rng.choice([1,2,3,4],p=[.25,.30,.25,.20]))))
    stem([0,0,-.04],[0,0,.86 if conifer else .73],.043)
    count=30 if conifer else 19
    for j in range(count):
        theta=j*2.39996
        reach=(1.-j/count)*.8 if conifer else rng.uniform(.45,.74)*(1-(j/count)**3)
        z=.24+.70*j/count if conifer else .45+.39*j/count
        center=np.array([np.cos(theta)*reach,np.sin(theta)*reach,z])
        stem([0,0,z-.17],center,.016)
        w=.18+.12*(1-j/count) if conifer else .32
        crown(center,[w,w,.10 if conifer else .15],2)
        # Every crown lobe grows from an attached woody twig. Keep all
        # branchlets within this whorl, including the fine terminal clusters.
        for _ in range(14):
            direction=rng.normal(size=3)
            direction/=np.linalg.norm(direction)
            pt=center+direction*np.array([w,w,.10 if conifer else .15])
            stem(center,pt,.0035)
            crown(pt,[w*.42,w*.40,.058],1)
            for j in range(3):
                d=rng.normal(size=3)
                tip=pt+(d/np.linalg.norm(d))*np.array([w*.4,w*.38,.056])
                stem(pt,tip,.002)
                crown(tip,[.06,.06,.024],0)
    combined=tm.util.concatenate([m for m,_ in parts])
    assert combined.is_watertight and combined.is_winding_consistent
    v=combined.vertices
    v[:,:2]/=np.max(np.linalg.norm(v[:,:2],axis=1))
    v[:,2]/=v[:,2].max()
    np.savez('derived/tree%d.npz'%seed,v=v.astype('f'),f=combined.faces.astype('i'),
             mat=np.concatenate([np.full(len(m.faces),j,dtype='i') for m,j in parts]))
    print(seed, len(v),len(combined.faces))


if __name__=='__main__':
    walls()
    for seed in range(5):
        tree(seed,seed==4)
