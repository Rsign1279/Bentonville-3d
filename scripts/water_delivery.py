"""Cross-check the published portable viewer, hydrology and collision evidence."""
from pathlib import Path
import json, zipfile, statistics
from PIL import Image
from indoor_check import digest, report, measurements

def check():
    before=measurements('tide_before',4)
    after=measurements('tide_after',4)
    assert before['browser']==after['browser'] and before['gl']==after['gl']
    assert before['gl']['width']==960 and after['gl']['height']==600
    assert before['html_sha256']==report('indoor_after')['html_sha256']==report('exterior_after')['html_sha256']
    assert before['html_sha256']!=after['html_sha256']
    assert set(before['camera'])==set(after['camera'])=={'lake','jackson','pool','crystal_bridges'}
    repeated=[measurements('tide_'+phase+'_repeat',4) for phase in ('before','after')]
    for original,repeat in zip((before,after),repeated):
        for k in ('phase','browser','gl','html_sha256'):
            assert repeat[k]==original[k], k
        assert list(repeat['camera'])==list(original['camera'])
    for d in (before,after,*repeated):
        samples=sorted(t for scene in d['camera'].values() for t in scene['times'])
        assert len(samples)==40
        print('Checked',d['phase'],len(samples),'water frames',statistics.median(samples),'ms median',samples[35],'ms p90')
    for original,repeat in zip((before,after),repeated):
        times=sorted(x for d in (original,repeat) for scene in d['camera'].values() for x in scene['times'])
        assert len(times)==80
        print('Combined',original['phase'],len(times),'frames',round(statistics.median(times),2),'ms median',times[71],'ms p90')
    with Image.open('docs/memorial-lane.jpg') as lane:
        assert lane.width>=1280 and lane.height>=400
        lane.verify()
    with zipfile.ZipFile('sandbox/BentonvilleSandbox.zip') as z:
        page=z.read('BentonvilleWalk.html')
        assert report('campus_before')['html_sha256']==after['html_sha256']
        assert report('campus_after')['html_sha256']==report('world_before')['html_sha256']
        assert report('entries_before')['html_sha256']==report('world_after')['html_sha256']!=report('campus_after')['html_sha256']
        assert digest(page) == report('entries_after')['html_sha256'] != report('entries_before')['html_sha256']
        for control in ['swimDock','swimMenu','swimGo','climb','oxygen','stroke','dive','swim','waterChoices']:
            assert f'id="{control}"'.encode() in page,control
        assert b'Apache License' in page and b'@dimforge/rapier3d-compat' in page
        assert b'Enter pool' in z.read('START HERE.txt')
        for name in ('CREDITS.md','SOURCES.md'):assert z.read(name)==Path(name).read_bytes()
    d=report('impacts')
    for key,value in d['inputs'].items():
        assert digest(Path(key).read_bytes())==value,key
    assert len(d['city'])==7 and len(d['fixtures'])==10 and len(d['casts'])==105 and len(d['extra'])==21
    for group,speed in [('city',30),('fixtures',55)]:
        for collision in d[group]:
            assert collision['impact_mps']>=speed*.9 and collision['outgoing_mps']<0
            assert collision['closest_center_m']>0 and collision['reverse_distance_m']>0
    assert d['interstate']['metres_moved']>2000 and d['interstate']['frames']==3000
    assert d['index']['resident']<=16 and d['index']['trees']==115000
    assert sum(d['index']['triangles'].values())==4403300
    assert d['index']['source']['terrain']==217872
    assert d['index']['rockShapes']==7990
    images=list(Path('docs/tide').rglob('*.jpg'))
    assert len(set(digest(path.read_bytes()) for path in images))==len(images)==19
    for path in images:
        with Image.open(path) as pic:
            assert pic.width>=960 and pic.width*5==pic.height*8
            assert min(max(a,b)-min(a,b) for a,b in pic.getextrema())>40
    print('Verified 17 high-speed approaches, 105 sweeps, 21 controls, 19 water images and timed offline build')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    check()
