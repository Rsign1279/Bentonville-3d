"""Author tileable PBR finishes and instancing masters, without outside assets."""
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image

DEST=Path('master/finishes')
DEST.mkdir(parents=True,exist_ok=True)


# One atlas page per existing repeat sampler. Native resolution corresponds
# to roughly 8.5 mm per texel on a 3.8 x 3.3 metre wall bay.
SIZE=(448,384)
PAGES=('siding','brick','glass','metal','concrete','timber')
SAMPLES=2


def ramp(v):
    return np.clip(v,0.,1.)


def bevel(x,width):
    return ramp(1-np.abs(x)/width)


class Finish:
    """A linear roughness field and a tintable sRGB surface, drawn together."""
    def __init__(self,name):
        self.name=name
        self.rng=np.random.default_rng(107+PAGES.index(name))
        w,h=SIZE
        self.y,self.x=(np.indices((h*SAMPLES,w*SAMPLES),dtype='f')+.5)/SAMPLES
        self.rough=np.full_like(self.x,210)
        self.rgb=np.zeros((*self.x.shape,3),dtype='f')
        self.tooth=self.rng.standard_normal(self.x.shape,dtype='f')
        self.clouds=self.noise(7,6)*.58+self.noise(16,17)*.33+self.noise(48,43)*.23
        self.grit=self.noise(197,170)*.65+self.tooth*.65
        self.stain=self.noise(93,6)*.68+self.noise(199,15)*.32

    def noise(self,cols,rows):
        # Periodic knots, cubic reconstruction. Both edges share derivatives.
        from scipy.ndimage import map_coordinates
        knots=self.rng.standard_normal((rows,cols),dtype='f')
        sample=np.array([self.y*(rows/SIZE[1]),self.x*(cols/SIZE[0])])
        return map_coordinates(knots,sample,order=3,mode='grid-wrap')

    def coat(self,base,tone,rough):
        self.rgb[:]=np.asarray(base,dtype='f')*tone[...,None]
        self.rough[:]=rough

    def paint(self,where,color,rough,shade=None):
        if shade is None:
            self.rgb[where]=color
        else:
            self.rgb[where]=np.asarray(color,dtype='f')*shade[where,None]
        self.rough[where]=rough

    def brick(self):
        # Recessed mortar, fired clay variation, worn arrises and efflorescence.
        line=self.y+.18*self.grit+.22*self.clouds
        row=np.floor(line/8).astype(int)
        pos=self.x+(row%2)*SIZE[0]/36+.24*self.grit
        col=np.floor(pos*18/SIZE[0]).astype(int)%18
        row%=48
        u=pos%(SIZE[0]/18)
        v=line%8
        edge=np.minimum(np.minimum(u,SIZE[0]/18-u),np.minimum(v,8-v))
        tint=self.rng.normal(0,1,(48,18,3)).astype('f')[row,col]
        speck=self.noise(132,133)
        tone=(.875+.080*tint[:,:,0]+.024*self.clouds+.048*self.grit+.025*speck
              -.17*bevel(edge-.66,.58)+.13*bevel(v-1.14,.6)
              +.07*bevel(u-1.14,.71)-.10*bevel(v-7.08,.6))
        self.coat((235,216,205),tone,217+8*speck)
        self.rgb[:,:,1]+=tint[:,:,1]*3
        self.rgb[:,:,2]+=tint[:,:,1]*4+tint[:,:,2]*1.8
        self.paint(edge<.53,(228,226,214),169,.99+.069*self.grit+.022*self.clouds)
        self.rgb+=((self.stain+1)*ramp(self.clouds-.5)*16)[...,None]
        # Soldier course over the opening with individual upright bricks.
        x0,x1=101,347
        dx=(self.x-x0+.18*self.grit)/8.2
        head=(self.x>x0)&(self.x<x1)&(self.y>63)&(self.y<86)
        soldier=self.rng.uniform(.78,1.06,30).astype('f')[np.floor(dx).astype(int)%30]
        self.paint(head,(229,219,208),218,soldier+.059*self.grit)
        self.paint(head&((dx%1)<.12),(210,207,199),174,1+.04*self.grit)

    def siding(self):
        # Horizontal lap boards, bevel shadow and elongated grain.
        y=(self.y+.12*self.noise(8,130))%19.2
        row=np.floor(self.y/19.2).astype(int)
        lap=self.rng.normal(1,.018,20).astype('f')[row]
        tone=(lap-.39*np.exp(-y/1.94)-.20*bevel(y-.25,.45)
              +.042*bevel(y-18.54,.82)+.014*self.grit+.017*self.clouds
              +.018*self.noise(8,270)+.008*self.stain)
        self.coat((236,236,233),tone,195+6*self.clouds)
        seam=np.abs((self.x+199*row)%448-224)
        self.paint(seam<.38,(160,159,157),186)
        self.paint((seam>.47)&(seam<1.),(249,247,242),194)

    def concrete(self):
        # Limestone aggregate, recessed joints, tie holes and rain runs.
        x=self.x%224
        y=self.y%96
        edge=np.minimum(np.minimum(x,224-x),np.minimum(y,96-y))
        pore=self.noise(297,211)
        panel=self.rng.normal(1,.022,(4,2)).astype('f')[(self.y//96).astype(int),(self.x//224).astype(int)]
        shade=(panel+.029*self.clouds+.026*self.grit+.018*self.stain-.33*ramp(-pore-1.38)
               +.055*bevel(y-2,1.1)-.114*bevel(y-94,1.8)-.42*bevel(edge,1.55))
        self.coat((225,224,221),shade,220+9*self.clouds)
        tx=np.minimum(x,224-x)-17
        ty=np.minimum(y,96-y)-16
        r=np.hypot(tx,ty)
        self.paint(r<2.1,(128,125,120),199,.98+.21*ty+.09*self.grit)
        self.rgb-=((ty>0)*bevel(tx,2.4)*14*np.exp(-np.abs(ty)/11))[...,None]

    def metal(self):
        # Folded vertical ribs and narrow highlights along rolled seams.
        x=self.x%28
        tone=(.96+.016*self.stain+.018*self.grit+.019*self.clouds+.025*np.sin(x*.2244)
              -.24*bevel(x-4,2.2)+.096*bevel(x-7,1.7)-.09*bevel(x-11,1.7)
              +.053*bevel(x-14,2.45)-.29*bevel(x-2.2,.79))
        self.coat((231,234,235),tone,144+12*self.clouds+8*bevel(x-7,3))
        r=np.hypot(x-17,(self.y+23)%96-48)
        self.paint(r<1.51,(112,113,112),114)
        self.paint(r<.82,(241,241,234),100)
        self.rgb-=((np.abs(self.y-33)<1.4)*61)[...,None]

    def timber(self):
        # Sawn vertical boards with grain lines diverting around pin knots.
        u=self.x%16
        board=(self.x//16).astype(int)
        plank=self.rng.uniform(.77,1.1,28).astype('f')[board]
        grain=self.noise(195,5)
        knot=self.rng.uniform(0,384,28).astype('f')[board]
        radius=np.hypot(u-8,((self.y-knot+192)%384-192)*.39)
        d=u+.66*self.noise(17,6)+3*np.exp(-radius/2.65)+.19*grain
        tone=(plank+.044*grain+.058*self.stain+.025*self.grit
              +.053*np.sin(d*3.9)-.27*bevel(radius,3.72)+.14*bevel(u-1.1,.7)
              -.56*bevel(u-.36,.78)-.21*bevel(u-15.6,.55))
        self.coat((235,215,192),tone,200+9*self.stain)

    def glass(self):
        # Dark enamel backpan under the curtain wall.
        self.coat((99,120,132),.86+.08*self.stain+.022*self.grit,109)

    def box(self,x0,y0,x1,y1,color,rough,beveled=True):
        a,b,c,d=self.x-x0,self.y-y0,x1-self.x,y1-self.y
        inside=np.minimum(np.minimum(a,c),np.minimum(b,d))>=0
        if beveled:
            shade=(1+.10*bevel(a,1.5)+.17*bevel(b,1.9)-.23*bevel(c,1.45)
                   -.32*bevel(d,1.75)+.014*self.grit)
            self.paint(inside,color,rough,shade)
        else:
            self.paint(inside,color,rough)

    def panes(self,rect,n,transom,frame,mullion):
        """Tinted glass over blinds or a shaded interior, with sky reflection."""
        x0,y0,x1,y1=rect
        u=(self.x-x0)/(x1-x0)
        v=(self.y-y0)/(y1-y0)
        inner=(u>=0)&(u<=1)&(v>=0)&(v<=1)
        cell=(np.floor(u*n).astype(int)+n*(v>transom))%(n*2)
        gains=self.rng.uniform(.85,1.12,n*2).astype('f')[cell]
        shift=self.rng.uniform(-.035,.035,n*2).astype('f')[cell]
        sky=self.noise(8,13)*.07+self.noise(20,24)*.025
        # A soft reflected treeline, moving sky gradient and side reveals.
        profile=(.57+shift+.066*self.noise(12,1)+.023*self.noise(43,6)
                 +.016*self.noise(104,85)+.012*self.grit)
        foliage=ramp((v-profile)*34+.5)
        # Variation in tint, contrast and horizon between finish families.
        strength={'concrete':.52,'timber':.66,'metal':.64,'siding':.79,'brick':.59,'glass':.33}
        foliage*=strength[self.name]
        sky_color=np.array([74,120,154],'f')
        tree_color=np.array([31,53,56],'f')
        blue=(sky_color+(v+sky)[...,None]*[34,31,19])*(1-foliage[...,None])
        green=tree_color*(.98+.16*self.clouds+.133*self.grit)[...,None]*foliage[...,None]
        color=(blue+green)*gains[...,None]
        color*=.98-.31*ramp(v[...,None]-.21)
        # Interior light control. Curtains, blinds and strip-light signatures
        # vary by material. Glass remains opaque in both offline and GLB use.
        side=np.minimum((u*n)%1,1-(u*n)%1)
        if self.name=='siding':
            folds=(.76+.14*np.sin(self.x*1.32+.33*self.clouds)+.09*np.sin(self.x*.42))
            sheer=ramp((np.abs(u-.5)-.32+.009*self.stain-.025*np.cos(v*5.8))*28)
            color+=((.73+.26*v)*folds*sheer)[...,None]*[99,87,69]
            blind=ramp((.42-v+shift)*98)
            color+=(blind*(.43+.34*np.cos(self.y*1.68)))[...,None]*[74,66,53]
        elif self.name=='timber':
            # Wood blinds with a pair of ladder tapes and uneven heights.
            blind=ramp((.56-v+shift)*100)
            cord=bevel(side-.112,.021)
            slat=(self.y+.015*self.x)%6.6
            scale=.82+.12*bevel(slat,2.5)-.39*bevel(slat-5.6,1.2)-.24*cord
            color=color*(1-.72*blind[...,None])+(blind*scale)[...,None]*[116,82,54]
        elif self.name=='metal':
            color=color*.73+[41,48,49]
            color+=(6*np.sin(self.x*2.09)+.8*self.grit)[...,None]
        elif self.name=='glass':
            haze=self.noise(5,20)*.082+self.noise(13,30)*.036
            curtain=.86+.14*np.cos(u*16.4+shift*6)+haze
            louvers=.89+.11*np.cos(self.y*.43)
            color*=(curtain*louvers)[...,None]
            color+=((.71+.34*self.clouds)*bevel(v-.21,.28))[...,None]*[17,22,26]
            color+=(bevel(side-.426,.055)*bevel(v-.35,.36))[...,None]*[42,40,32]
            color+=((v>.9)*bevel(v-.96,.051))[...,None]*[16,15,13]
        else:
            shade=self.rng.uniform(.04,.55,n*2).astype('f')[cell]
            blinds=(v<shade)*(.35+.31*np.cos(self.y*1.43))
            color+=blinds[...,None]*[73,63,45]
            reflected=(np.abs(v-.143-shift)<.008)&(side>.19)
            color[reflected]+=[65,57,43]
            if self.name=='concrete':
                # A low interior display rail behind the outer glazing.
                color+=(bevel(v-.812,.021)*.86)[...,None]*[49,47,39]
                color*=(1-.34*bevel(v-.88,.068))[...,None]
        reveal=(.96-.32*np.exp(-side*78)-.36*np.exp(-np.maximum(v,0)*42)
                -.12*bevel(v-transom,.027)+.022*self.stain)
        self.rgb[inner]=(color*reveal[...,None])[inner]
        self.rough[inner]=(48+6*self.clouds+4*self.stain)[inner]
        # Recessed gasket, projecting mullions, and reflected edge lines.
        h=y0+(y1-y0)*transom
        self.box(x0,h-mullion*.64,x1,h+mullion*.64,(29,34,36),102,False)
        self.box(x0,h-mullion*.39,x1,h+mullion*.37,frame,130)
        for k in range(1,n):
            x=x0+(x1-x0)*k/n
            self.box(x-mullion*.7,y0,x+mullion*.7,y1,(31,37,38),106,False)
            self.box(x-mullion*.46,y0,x+mullion*.46,y1,frame,127)

    def bay(self):
        # Inner glazing aligns with the viewer's 1.72 x 1.56 m raised panel.
        # Wide landmark materials use the existing ribbon and curtain charts.
        name=self.name
        modern=name in ('glass','metal','concrete')
        n,divider,mullion={
            'siding':(2,.52,5.4), 'timber':(2,.34,5.8), 'brick':(3,.31,4.9),
            'glass':(3,.225,7.6), 'metal':(5,.41,5.8), 'concrete':(3,.28,6.6)
        }[name]
        rect=(122.5,97.5,325.5,279.5)
        if name=='glass':rect=(9,27,439,350)
        elif name=='metal':rect=(48,99,400,277)
        elif name=='concrete':rect=(47,97,401,279)
        a,b,c,d=rect
        frame={'siding':(246,246,239),'brick':(74,77,76),'timber':(61,77,71),
               'glass':(87,104,110),'metal':(104,112,117),'concrete':(81,86,87)}[name]
        trim=(221,220,211) if modern else (242,237,222)
        if name=='glass': trim=(77,92,98)
        if name=='timber': trim=(196,157,119)
        if name=='metal':trim=(157,164,164)
        # Local occlusion from the recess, lower sill and streaks at either end.
        side=np.minimum(np.abs(self.x-a+8),np.abs(self.x-c-8))
        shadow=np.maximum.reduce([a-11-self.x,self.x-c-11,b-11-self.y,self.y-d-15])
        fade=ramp(1-np.maximum(shadow,0)/11)
        stain=bevel(side,9)*ramp((self.y-d-14)/5)*ramp((384-self.y)/60)
        if name!='glass':
            self.rgb*=(1-.34*fade**2-.14*stain*(.9+.4*self.stain))[...,None]
        self.box(a-10,b-11,c+10,d+10,(51,48,45),179,False)
        self.box(a-9,b-10,c+9,d+9,trim,161)
        self.box(a-4,b-5,c+4,d+5,frame,142)
        self.box(a-1.8,b-2,c+1.8,d+2,(26,32,34),92,False)
        self.panes(rect,n,divider,frame,mullion)
        if name!='glass':
            self.box(a-15,d+8,c+15,d+17,trim,169)
            self.box(a-16,d+7,c+16,d+10,(240,238,227) if not modern else trim,154)
            self.box(a-14,b-15,c+14,b-9,trim,164)
        if name=='brick':
            self.box(a-18,d+15,c+18,d+24,(188,183,168),186)
            self.box(a-18,d+13,c+18,d+17,(228,222,205),177)
        if name=='siding':
            self.box(a-16,b-19,c+16,b-14,(244,241,233),175)
        if name=='glass':
            self.box(0,5,448,12,(117,137,144),121)
            self.box(0,363,448,370,(58,65,70),131)
        self.rgb+=self.tooth[...,None]*2.4

    def render(self):
        getattr(self,self.name)()
        self.bay()
        def down(data):
            arr=np.uint8(np.clip(data+.5,0,255))
            return Image.fromarray(arr).resize(SIZE,Image.Resampling.LANCZOS)
        color=down(self.rgb)
        r=np.asarray(down(self.rough)).astype(float)
        # Discrete roughness steps compress well in the GLB green channel.
        roughness=Image.fromarray((np.round(r/8)*8).clip(8,248).astype('uint8'))
        return color,roughness


def walls(dest=DEST):
    for name in PAGES:
        color,roughness=Finish(name).render()
        color.save(dest/(name+'.jpg'),quality=95,subsampling=0,optimize=True)
        roughness.save(dest/(name+'_r.png'),optimize=True)
        for ext,mode in [('.jpg','RGB'),('_r.png','L')]:
            with Image.open(dest/(name+ext)) as check:
                assert check.size==SIZE and check.mode==mode
                a=np.asarray(check)
                assert a.min()<80 and a.max()>(170 if mode=="RGB" else 120)
        print(name,flush=True)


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
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--walls-only',action='store_true',help='Rebuild only facade color and roughness maps.')
    walls_only=parser.parse_args().walls_only
    walls()
    if not walls_only:
        for seed in range(5):
            tree(seed,seed==4)
