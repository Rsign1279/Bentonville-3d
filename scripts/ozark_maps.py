"""Generate seamless PBR pavement, siding and coated metal channels from seeded noise."""
import argparse
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

FINISHES=Path('realtime/finishes')
MATS={'asphalt':768,'walk':512,'stucco':384,'metal':256}
def generate(kind,n):
    rng=np.random.default_rng(25054)
    y,x=np.mgrid[0:n,0:n].astype('f')/n
    def field(span):
        z=gaussian_filter(rng.standard_normal((n,n)).astype('f'),span,mode='wrap')
        return z/z.std()
    fleck,sand,binder,earth=map(field,(.23,.82,4.,22.))
    height=.09*fleck+.16*sand+.18*binder
    rough=207+6*sand+6*earth
    tin=0.
    color=np.array([1,.992,.969])
    if kind=='asphalt':
        # Narrow frost fractures from displaced polylines and cut-back patch edges.
        mask=Image.new('L',(n,n))
        draw=ImageDraw.Draw(mask)
        def breakline(a,h,length,depth):
            p=np.array(a).astype(float)
            for i in range(length):
                step=h+rng.uniform(-.8,.8)
                q=p+np.array([np.cos(step),np.sin(step)])*rng.uniform(2,6)
                for off in (-n,0,n):
                    for row in (-n,0,n):
                        draw.line([p[0]+off,p[1]+row,q[0]+off,q[1]+row],int(86+depth*62),1+int(depth==2 and i<length*.55))
                if depth>0 and rng.random()<.065:
                    breakline(p,h+rng.choice([-1,1])*1.06,12,depth-1)
                p=q
                h+=rng.uniform(-.17,.17)
        for i in range(5):breakline(rng.random(2)*n,rng.uniform(0,6.28),rng.integers(16,65),2)
        rift=gaussian_filter(np.asarray(mask,dtype='f')/255,.58,mode='wrap')
        p=np.maximum(np.abs(x-.41+.0013*binder)-.088,np.abs(y-.8+.0011*sand)-.124)
        patch=(p<0).astype('f')
        seam=np.exp(-np.abs(p)*240)
        gravel=(sand>1.85)*21
        lum=210+13*fleck+8*sand+6*binder+6*earth-27*patch+gravel-110*rift-42*seam
        height+=-.86*rift-.38*seam-.22*patch+.2*gravel/21
        rough+=-41*patch+17*rift-24*seam
    elif kind=='walk':
        d=np.minimum(abs((x*2+.25)%1-.5),abs((y*2+.25)%1-.5))
        joint=np.exp(-d*135)*(.95+.1*sand)
        lum=222+7*fleck+5*earth+3*binder-97*joint
        height+=-1.6*joint+.023*np.sin(y*n*1.85)
    elif kind=='stucco':
        height=.21*sand+.17*fleck+.13*binder
        lum=239+7*sand+6*earth+6*fleck
        rough+=7*binder
    elif kind=='metal':
        color=np.array([.98,.99,1])
        scratch=field((.34,12))
        height=.04*scratch+.025*fleck
        lum=232+4*fleck+6*scratch+2*earth
        rough=104+15*scratch+7*sand
        tin=187
    dy,dx=[(np.roll(height,1,i)-np.roll(height,-1,i))*.5 for i in (0,1)]
    normal=np.stack([dx,-dy,np.ones_like(dx)],-1)
    normal*=127.5/np.linalg.norm(normal,axis=2)[:,:,None]
    ao=np.clip(247+32*height,80,255)
    orm=np.stack([ao,rough,np.full_like(ao,tin)],-1)
    for name,values in [('color',lum[:,:,None]*color),('normal',normal+127.5),('orm',orm)]:
        buf=BytesIO()
        Image.fromarray(np.clip(values,0,255).astype('uint8')).save(buf,'JPEG',quality=86,subsampling=0,optimize=True)
        yield FINISHES/f'{kind}-{name}.jpg',buf.getvalue()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if not __debug__:raise ValueError('Enable assertions')
    FINISHES.mkdir(exist_ok=True)
    for name,n in MATS.items():
        for file,data in generate(name,n):
            if not args.check:file.write_bytes(data)
            assert file.read_bytes()==data
            with Image.open(file) as img:
                assert img.size==(n,n) and img.mode=='RGB'
                assert max(b-a for a,b in img.getextrema())>9
                img.verify()
    print('PBR MAPS PASS',len(MATS),'finishes',sum(p.stat().st_size for p in FINISHES.glob('*.jpg')),'bytes')
