"""Verify the room delivery, the timed HTML, and both generations of evidence."""
from pathlib import Path
import hashlib
import json
import statistics
import zipfile

from PIL import Image
import numpy as np
from assemble_building import assemble


def report(key):
    return json.loads(Path('reports',key+'.json').read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def measurements(key,count):
    data=report(key)
    assert len(data['camera'])==count
    samples=[]
    for place,r in data['camera'].items():
        for series in ['times','faces','calls']:
            assert len(r[series])==10 and min(r[series])>0,(key,place)
        assert statistics.median(r['times'])==r['median_ms']
        assert sorted(r['times'])[8]==r['p90_ms']
        samples.extend(r['times'])
    assert data['median_ms']==statistics.median(samples)
    return data


def check():
    old=measurements('indoor_before',6)
    new=measurements('indoor_after',6)
    prior=measurements('benchmark_after',4)
    exterior=measurements('exterior_after',4)
    assert old['camera'].keys()==new['camera'].keys()
    assert prior['camera'].keys()==exterior['camera'].keys()
    for field in ('gl','browser'):
        assert prior[field]==old[field]==new[field]==exterior[field]
    assert old['html_sha256']==prior['html_sha256']
    assert new['html_sha256']==exterior['html_sha256']
    with zipfile.ZipFile('sandbox/BentonvilleSandbox.zip') as z:
        assert z.testzip() is None
        html=z.read('BentonvilleWalk.html')
        assert new['html_sha256']==report('tide_before')['html_sha256']
        assert report('campus_before')['html_sha256']==report('tide_after')['html_sha256']
        assert report('campus_after')['html_sha256']==report('world_before')['html_sha256']
        assert report('entries_before')['html_sha256']==report('world_after')['html_sha256']!=report('campus_after')['html_sha256']
        assert digest(html) == report('entries_after')['html_sha256'] != report('entries_before')['html_sha256']
        for src in ['SOURCES.md','CREDITS.md']:
            assert z.read(src)==Path(src).read_bytes()
        assert b'id="rooms"' in html and b'id="venue"' in html
    uses=report('interior_uses')
    models=report('interior_models')
    layout=report('interior_layouts')
    walk=report('interior_walk')
    assert len(layout['layout'])==len(uses['kinds'])==walk['buildings']==17412
    assert len(uses['heroes'])==22
    assert sum(len(rooms) for rooms in layout['layout'])==walk['rooms']==45381
    assert walk['actors']>=walk['rooms'] and walk['signs']>=walk['rooms']
    assert walk['moves']==12*walk['rooms']
    for field,filename in [('layoutHash','interior_layouts.json'),('useHash','interior_uses.json')]:
        assert walk['inputs'][field]==digest(Path('reports',filename).read_bytes())
    assert uses['checks']['glb']==walk['inputs']['glbHash']==digest(Path('realtime/Bentonville.glb').read_bytes())
    assert len(models)==len(report('interior_audit')['rooms'])==37
    for slug,m in models.items():
        assert m['actors']>0 and m['signs']>0 and m['solids']>40
        assert m['sha256']==digest(Path('realtime/interiors',slug+'.glb').read_bytes())
    for number in (10,17412,17339):
        assert Path(f'realtime/cutaways/{number}.glb').read_bytes()==assemble(number,True)[0],number
    hero=['pool','classroom','west-gym','gallery','cafe','living']
    root=Path('docs/inside')
    pairs=[f'{loc}_{v}' for loc in [*new['camera'],'cafe','museum'] for v in ['before','after']]
    pics=[*pairs,*['tour/'+k for k in models],*['cycles/'+k for k in hero],
          *['exterior/'+k+'_after' for k in [*exterior['camera'],'greenway','memorial_park']],'exterior/square_night']
    assert len(pics)==66
    hashes=set()
    for key in pics:
        p=root/(key+'.jpg')
        hashes.add(digest(p.read_bytes()))
        with Image.open(p) as im:
            assert im.mode=='RGB' and im.width>=960 and im.width*5==im.height*8,key
            px=np.asarray(im)
            assert px.std()>10 and np.mean((px[:,:,0]>210)&(px[:,:,1]<32)&(px[:,:,2]>210))<.002,key
    assert len(hashes)==len(pics)
    print('Verified 66 interior and comparison images, 37 room models, 3 cutaways, 22 featured visits, 200 timed frames and both HTML digests')
    for name,record in [('indoor before',old),('indoor after',new),('city before',prior),('city after',exterior)]:
        print(name,record['median_ms'],'ms')


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Enable Python assertions')
    check()
