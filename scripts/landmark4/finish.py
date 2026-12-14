"""Procedural masonry, jointing, coated glass and aggregate. No photo inputs."""
import io
from functools import lru_cache
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter

PITCH={'brick':1.60,'concrete':3.2,'metal':2.4,'glass':4.,'grass':3.,'asphalt':2.5,'roof':2.8}
@lru_cache(None)
def maps(kind):
    size=384 if kind=='brick' else 256
    rng=np.random.default_rng(34701)
    y,x=np.mgrid[0:size,0:size]/size
    def grain(sigma):
        a=gaussian_filter(rng.standard_normal(x.shape),sigma,mode='wrap')
        return a/a.std()
    fine=grain(.25)
    medium=grain(2)
    broad=grain(12)
    relief=.12*fine+.25*medium
    lum=220+6*fine+5*medium+4*broad
    if kind=='brick':
        y=y*24
        x=x*8+.5*(y.astype(int)%2)
        block=rng.normal(0,14,(24,8))[y.astype(int),x.astype(int)%8]
        joint=np.minimum((.5-abs(x%1-.5))*3,.5-abs(y%1-.5))
        rise=np.clip((joint-.026)*25,0,1)
        lum=237+3*fine+rise*(-32+block+6*medium+10*fine+5*broad)
        relief=1.45*rise+.075*fine+.07*medium
    elif kind=='metal':
        profile=np.abs((x*24)%1-.5)
        relief=.54*np.cos(profile*6.283)+.022*fine
        lum=223+10*relief+1.6*fine+1.4*broad
    elif kind=='glass':
        relief=.025*broad
        lum=213+6*broad+17*np.cos(x*np.pi*2)+10*np.sin(y*np.pi*2)
    elif kind=='roof':
        lum=217+14*fine+8*medium+5*broad
        relief=.25*fine+.25*medium
    elif kind=='asphalt':
        lum=213+13*fine+5*medium+6*broad
    elif kind=='grass':
        lum=203+16*fine+10*medium+12*broad
        relief=.29*fine+.22*medium
    else:
        relief=.052*fine+.06*medium
    dy,dx=[(np.roll(relief,1,i)-np.roll(relief,-1,i))*.5 for i in (0,1)]
    normals=np.stack([dx,-dy,np.ones_like(x)],2)
    normals/=np.linalg.norm(normals,axis=2,keepdims=True)
    def encode(array):
        stream=io.BytesIO()
        Image.fromarray(np.clip(array,0,255).astype('uint8')).save(stream,'JPEG',quality=88,subsampling=0)
        return stream.getvalue()
    return encode(np.repeat(lum[:,:,None],3,2)),encode((normals+1)*127.5)

def attributes(v,f,pattern):
    # Weld only identical face corners. Hard edges and UV chart seams remain sharp.
    tri=v[f].astype(float)
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normal/=np.linalg.norm(normal,axis=1,keepdims=True)
    normal=normal.round(6)
    a=np.concatenate((tri,np.repeat(normal[:,None,:],3,axis=1)),axis=2)
    if pattern:
        vertical=abs(normal[:,2])<.7
        # Align the U axis to the dominant wall direction. Snap near-identical
        # orientations so adjacent faces retain mortar courses.
        theta=np.round(np.arctan2(normal[:,0],-normal[:,1])*180/np.pi)/180*np.pi
        u=np.where(vertical[:,None],np.cos(theta)[:,None]*tri[:,:,0]+np.sin(theta)[:,None]*tri[:,:,1],tri[:,:,0])
        t=np.where(vertical[:,None],tri[:,:,2],tri[:,:,1])
        uv=np.stack([u,-t],2)/PITCH[pattern]
        a=np.concatenate((a,uv),axis=2)
    a=a.reshape(-1,a.shape[-1]).astype('<f4')
    a[a==0]=0
    _,idx,remap=np.unique(a.view('V'+str(a.strides[0])).ravel(),return_index=True,return_inverse=True)
    corners=a[idx]
    return corners,remap.astype('<u2' if len(idx)<=65535 else '<u4')
