"""Fit the two circular edges at the square and a central return envelope."""
from pathlib import Path
import json
import numpy as np
import laspy
import trimesh as tm
from scipy.optimize import least_squares
from ground import ground
from limits import ORIGIN


def profile():
    points=[]
    with laspy.open('raw/lidar/391000_4025000.laz') as cloud:
        for part in cloud.chunk_iterator(500000):
            x,y,z=np.asarray(part.x),np.asarray(part.y),np.asarray(part.z)
            m=(np.hypot(x-391596,y-4025959)<12)&~np.asarray(part.withheld).astype(bool)
            points.append(np.stack((x[m],y[m],z[m]),axis=1))
    x,y,z=np.vstack(points).T
    guess=[391596.5,4025959.5]
    d=np.hypot(x-guess[0],y-guess[1])
    # Separate the observed radii using the low-return annulus.
    sel=(z>=395.22)&(z<395.62)&(((d>=3.5)&(d<4))|((d>=5.2)&(d<5.8)))
    def error(q):
        return np.hypot(x[sel]-q[0],y[sel]-q[1])-np.where(d[sel]<4,q[2],q[3])
    fit=least_squares(error,[*guess,3.75,5.5],loss='soft_l1',f_scale=.05)
    cx,cy,inner,outer=fit.x
    d=np.hypot(x-cx,y-cy)
    rms=np.sqrt(np.mean(fit.fun**2))
    assert fit.success and rms<.2 and sel.sum()>120
    bed=np.median(z[(d>2.3)&(d<inner)])
    ring=(np.abs(d-outer)<.45)&(z>395.32)&(z<395.6)
    r0,r1=np.quantile(d[ring],[.03,.97])
    top=np.median(z[ring])
    # See the date caveat in docs/landmarks.md. No return-free water
    # surface or unobserved decorative jets are added.
    high=(d<2.5)&(z>395.6)&(z<403)
    levels=np.arange(395.6,z[high].max(),.8)
    envelope=[]
    for h in levels:
        m=high & (z>=h)&(z<h+.8)
        if m.sum()>=3:
            envelope.append([float(np.quantile(d[m],.75)),float(np.median(z[m]))])
    assert len(envelope)>=7
    info=dict(center=[cx,cy],inner_radius=inner,outer_radius=outer,samples=int(sel.sum()),
              rms_m=float(rms),bed_z=bed,rim=[r0,r1,top],central_profile=envelope,
              central_samples=int(high.sum()),central_top=float(z[high].max()))
    Path('reports/plaza.json').write_text(json.dumps(info,indent=2)+'\n')
    return info


def assemble(pitch):
    result=profile() if pitch==8 else json.loads(Path('reports/plaza.json').read_text())
    cx,cy=result['center']
    r0,r1,top=result['rim']
    ri=result['inner_radius']
    t=np.linspace(0,2*np.pi,97)
    base=float(np.min(ground(cx+r1*np.cos(t),cy+r1*np.sin(t),pitch))-.4)
    z=result['bed_z']
    profile_points=result['central_profile']
    pieces=[tm.creation.cylinder(radius=ri,height=z-base,sections=96).apply_translation([0,0,(z+base)/2]),
            tm.creation.annulus(r_min=r0,r_max=r1,height=top-base,sections=128).apply_translation([0,0,(top+base)/2]),
            tm.creation.revolve([[0,z-.04],[profile_points[0][0],z-.04],*profile_points,[0,result['central_top']]],sections=64)]
    merged=tm.util.concatenate(pieces)
    assert merged.is_volume and all(p.is_volume for p in pieces)
    v=merged.vertices+[cx,cy,0]-ORIGIN
    return v.astype('f'),merged.faces.astype('i'),np.repeat([5,6,7],[len(p.faces) for p in pieces]).astype('i')
