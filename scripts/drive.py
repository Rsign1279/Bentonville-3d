"""Extract the directed sandbox road graph from mapped shared vertices only."""
import gzip
import json
import re
from pathlib import Path
import numpy as np
from limits import ORIGIN
from paving import routes

# Conservative play speed caps in m/s for roads missing signed limits.
CAPS = dict(motorway=30, trunk=21, primary=18, secondary=16, tertiary=13,
            residential=10, unclassified=10, motorway_link=15, primary_link=12,
            secondary_link=10, tertiary_link=10)
ALLOWED={'asphalt','concrete','paved','concrete:plates','paving_stones'}
DEFAULTS = dict(residential='Residential street',unclassified='Local street')

def build():
    lines=routes()
    rows=[]
    names={}
    length=0
    for r in lines[lines.deck.eq('road')].itertuples():
        if r.highway not in CAPS or (r.surface and r.surface not in ALLOWED): continue
        tags=json.loads(r.tags)
        if any(tags.get(key) in {'private','no','delivery','customers','emergency','agricultural','forestry','destination'}
               for key in ['access','vehicle','motor_vehicle','motorcar']):continue
        if r.width_m<2.4:continue
        speed=CAPS[r.highway]
        if r.maxspeed and (m:=re.fullmatch(r'([0-9]+)( mph)?',r.maxspeed)):
            speed=min(speed,float(m.group(1))*(.44704 if m.group(2) else 1/3.6))
        name=r.name or tags.get('destination') or DEFAULTS.get(r.highway,'Ramp' if r.highway.endswith('_link') else 'Street')
        ref=tags.get('ref','').replace('I 49','I-49').replace(';',' / ')
        if ref:name=ref if name=='Street' else ref+' · '+name
        directed=r.oneway=='yes' or (r.oneway!='no' and (tags.get('junction')=='roundabout' or r.highway=='motorway'))
        # Preserve every mapped junction and horizontal bend. No spatial noding
        # of crossings between road decks that share no actual map vertex.
        xy=np.rint((np.asarray(r.geometry.coords)[:,:2]-ORIGIN[:2])*[100,-100]).astype(int)
        xy=xy[np.r_[True,np.any(xy[1:]!=xy[:-1],axis=1)]]
        if len(xy)<2:continue
        length+=np.linalg.norm(np.diff(xy,axis=0),axis=1).sum()/100
        rows.append([int(r.osm_id.removeprefix("w")),names.setdefault(name,len(names)),int(directed),int(speed*100),*xy.ravel().tolist()])
    out={'names':list(names),'ways':rows}
    raw=json.dumps(out,ensure_ascii=False,separators=(',',':')).encode()
    assert len(gzip.compress(raw))<1_800_000
    Path('reports/drive.json').write_bytes(raw)
    print(len(names),'street labels,',len(rows),'ways,',sum(len(r)//2-3 for r in rows),'segments,',round(length,1),'metres,',len(raw),'bytes,',len(gzip.compress(raw)),'gzip bytes')

if __name__=='__main__':build()
