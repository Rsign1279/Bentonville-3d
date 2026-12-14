"""Compare archived screenshots, timed builds and the four linked building IDs."""
import base64
import gzip
import json
from pathlib import Path
import statistics
import zipfile

from PIL import Image, ImageStat

from indoor_check import digest, measurements, report
from package_sandbox import config

ROOT = Path('docs/campuses')
PRIOR = '3f4d1923d58be757bfbaa352d88dec789f9baa1976ec234f693c0fec020dd497'
CAPS = {'calls':1550, 'faces':1350000}
DELTA = {'calls':128, 'faces':130000}


def check():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    before = measurements('campus_before', 7)
    after = measurements('campus_after', 7)
    initial = measurements('campus_initial',7)
    assert initial['phase']=='initial'
    assert initial['views']==before['views'] and initial['gl']==after['gl']
    assert initial['browser']==before['browser']
    assert len(set(d['html_sha256'] for d in (before,initial,after)))==3
    times=sorted(t for r in initial['camera'].values() for t in r['times'])
    assert len(times)==70 and initial['p90_ms']==times[62]
    model = report('campuses')
    views = model['views']
    assert views == before['views'] == after['views']
    assert before['html_sha256'] == report('tide_after')['html_sha256'] == PRIOR
    assert after['html_sha256'] != PRIOR
    assert before['browser'] == after['browser'] and before['gl'] == after['gl']
    assert (after['gl']['width'], after['gl']['height']) == (960,600)
    with zipfile.ZipFile('sandbox/BentonvilleSandbox.zip') as archive:
        html = archive.read('BentonvilleWalk.html')
        assert after['html_sha256'] == report('world_before')['html_sha256']
        assert report('entries_before')['html_sha256'] == report('world_after')['html_sha256'] != after['html_sha256']
        assert digest(html) == report('entries_after')['html_sha256'] != report('entries_before')['html_sha256']
        viewer = config(html)
        for key in ['campus','campusView','campusLight','campusEnter','campusDock','buildings','swim']:
            assert f'id="{key}"'.encode() in html, key
        assert viewer['campuses']['views'] == views
        for key, record in model['sites'].items():
            assert digest(gzip.decompress(base64.b64decode(viewer['campusData'][key],validate=True))) == record['sha256']
            assert viewer['campuses']['art'][key]['building'] == record['building']
            assert viewer['interiors']['layout'][record['building']-1]
        assert viewer['interiors']['layout']==report('interior_layouts')['layout']
    ids = [v['id'] for v in views]
    for stage, data in [('before',before), ('after',after)]:
        assert list(data['camera']) == list(data['shots']) == ids and data['phase'] == stage
        assert data['limits'] == CAPS and data['added'] == DELTA
        frames = sorted(t for r in data['camera'].values() for t in r['times'])
        assert len(frames) == 70 and frames[62] == data['p90_ms']
        print('Checked',stage,len(frames),'landmark frames',statistics.median(frames),'ms median',frames[62],'ms p90')
    files = set()
    for v in views:
        k = v['id']
        rec, old = after['camera'][k], before['camera'][k]
        assert rec['headings'] == old['headings'] and len(set(rec['headings'])) > 1
        for field, cap in CAPS.items():
            draws = after['shots'][k]['draws'][field]
            assert len(draws)==2 and 0 < min(draws) <= max(draws) <= cap
            assert max(rec[field]) <= min(cap, max(old[field])+DELTA[field]), k
        for stage,data in [('before',before), ('after',after), ('cycles',None)]:
            file = ROOT/(k+'_'+stage+'.jpg') if data else ROOT/'cycles'/(k+'.jpg')
            sha = digest(file.read_bytes())
            files.add(sha)
            with Image.open(file) as image:
                assert image.width==(1280 if data else 1200)
                assert abs(image.height-image.width/v['aspect']) <= 1
                assert image.mode=='RGB' and max(ImageStat.Stat(image).stddev)>9
                if data:
                    shot = data['shots'][k]
                    assert image.size == (shot['width'],shot['height'])
                    assert sha == shot['sha256'] and abs(shot['fov']-v['fov']) < .1
                    assert shot['light'] == ('day' if stage=='before' else v['light'])
    assert len(files)==len(list(ROOT.rglob('*.jpg')))==21
    assert set(after['entries'])==set(model['sites'])
    for key,count in {'crystal':3,'bcc':5,'bhs':7,'west':7}.items():
        entry=after['entries'][key]
        site=model['sites'][key]
        zone='INTERIOR' if key=='crystal' else 'SAFE ZONE'
        assert entry['label']==f"{zone} · {site['building']:,}"
        assert entry['rooms']==count and entry['visitors']>0 and site['title'] in entry['name']
    print('Verified 21 landmark images, 4 interiors, 3 safe zones, paired frame counts and draw budgets')


if __name__=='__main__':
    check()
