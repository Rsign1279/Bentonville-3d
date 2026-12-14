"""Pose the inspection cameras. Store metric, reproducible positions in the repo."""
import json
from pathlib import Path
import numpy as np

from limits import ORIGIN
from ground import ground

EYES={
    'bcc':(390081,4021352,390054.47,4021343.437,3.1,25),
    'clarendon':(389955.7,4019596,389975,4019623,3.5,28),
    'courthouse':(391629,4025968,391651,4025956,7.0,19),
    'walmart_museum':(391581,4025956,391553.5,4025949,5.8,29),
    'square':(391592,4025941,391590,4025960,4.,25),
}
TUNE={
    'bcc':(390000,4021347,302,172,.62),
    'clarendon':(390000,4019590,347,364,.91),
    'crystal_bridges': (392052,4027000,210,287,1.08),
    'square':(391599,4025957,335,145,.88),
    'courthouse': (391669,4025952,65,99,.71),
    'walmart_museum': (391542,4025948,296,68,.54),
    'home_office': (392882,4025020,130,680,1.06),
    'momentary':(392120,4025276,40,155,.62),
    'downtown':(391600,4025950,43,480,.62),
    'compton_gardens': (391631,4026400,44,120,1.2),
    'greenway':(391727,4026537,33,118,1.36),
}


def camera_at(site, eye=False):
    key=site['id']
    if eye:
        cx,cy,x,y,z,lens=EYES[key]
        pos=[cx,cy,float(ground(cx,cy))+1.65]
    else:
        x,y,az,distance,slope=TUNE[key] if key in TUNE else (site['x'],site['y'],site['bearing'],site['range'],.91)
        rad=np.radians(az)
        cx=x-distance*np.sin(rad)
        cy=y-distance*np.cos(rad)
        pos=[cx,cy,float(ground(x,y)+distance*slope)]
        lens=44
        z=6.
    target=[x,y,float(ground(x,y))+z]
    return dict(name=site['name'],id=key+('_eye' if eye else ''),ref=key,
                position=(pos-ORIGIN if isinstance(pos,np.ndarray) else np.subtract(pos,ORIGIN)).round(5).tolist(),
                target=np.subtract(target,ORIGIN).round(5).tolist(),lens=lens,
                view='eye level' if eye else 'aerial',agl_m=round(pos[2]-float(ground(cx,cy)),3))


if __name__=='__main__':
    sites=json.loads(Path('derived/landmarks.json').read_text())
    sites.extend([
        dict(id='clarendon',name='Clarendon Heights'),
        dict(id='bcc',name='Bentonville Community Center'),
    ])
    rows=[camera_at(s) for s in sites]+[camera_at(s,True) for s in sites if s['id'] in EYES]
    assert len({s['id'] for s in rows})==len(rows)
    assert min(s['agl_m'] for s in rows)>=1.65
    Path('reports/cameras.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    print('valid camera poses',len(rows))
