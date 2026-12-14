"""Validate the paired city benchmarks against the actual portable releases.

Use a materialized Git LFS checkout. No browser or source data is required.
"""
import math
from pathlib import Path
from statistics import mean, median
import zipfile

from PIL import Image, ImageStat

from indoor_check import digest, measurements, report


PREVIOUS = '18b2eeb73a237c9b42f2b0670d4b2521dd3f0b5b04fbcb547bfa037ecc5c3e8b'
CAPS = {'calls': 1550, 'faces': 1350000}
ROUTES = {
    'twining': ('drive', 'Southwest Twining Road'),
    'central': ('drive', 'East Central Avenue'),
    'interstate': ('drive', 'I-49 / US 71'),
    'square': ('walk', 'walmart_museum'),
    'yards': ('walk', 'clarendon'),
    'hills': ('fly', None)
}


def benchmark(result, label):
    assert list(result['camera']) == list(ROUTES)
    samples = []
    for place, rec in result['camera'].items():
        for key in ('times', 'calls', 'faces'):
            series = rec[key]
            assert len(series) == 10 and all(math.isfinite(v) and v > 0 for v in series)
            if key in CAPS:
                assert max(series) <= CAPS[key], (label, place, key)
        headings = rec['headings']
        assert len(headings) == 10 and len(set(headings)) >= 2
        assert headings[-1] == rec['bearing']
        assert median(rec['times']) == rec['median_ms']
        assert sorted(rec['times'])[8] == rec['p90_ms']
        samples.extend(rec['times'])
    assert len(samples) == 60
    assert median(samples) == result['median_ms']
    assert mean(samples) == result['mean_ms']
    assert sorted(samples)[53] == result['p90_ms']
    gl = result['gl']
    print('Checked', label, f"{gl['width']}×{gl['height']}", len(samples),
          'frames', round(result['median_ms'], 2), 'ms median', result['p90_ms'], 'ms p90')


def check():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    before = measurements('world_before', 6)
    after = measurements('world_after', 6)
    auto = after['auto']
    assert before['html_sha256'] == report('campus_after')['html_sha256'] == PREVIOUS
    assert after['html_sha256'] != PREVIOUS
    assert before['browser'] == after['browser']
    assert before['gl'] == after['gl']
    assert before['views'] == after['views']
    assert before['limits'] == after['limits'] == CAPS
    assert [v['id'] for v in before['views']] == list(ROUTES)
    for v in before['views']:
        assert (v['mode'], v.get('street', v.get('place'))) == ROUTES[v['id']]
    gl, low = after['gl'], auto['gl']
    assert gl['renderer'] == low['renderer']
    assert (gl['width'], gl['height']) == (960, 600)
    assert (low['width'], low['height']) == (576, 360)
    assert 'SwiftShader' in gl['renderer']
    for name in ROUTES:
        starts = [data['camera'][name]['bearing'] for data in (before, auto, after)]
        assert len(set(starts)) == 1, (name, starts)
        mode = ROUTES[name][0]
        lens, fov = ('chase', 48) if mode == 'drive' else (mode, 58)
        for data, selection, preset, count in [(auto, 'auto', 'low', 0), (after, 'high', 'high', 2)]:
            expected = dict(lens=lens, fov=fov, light='day', selection=selection, preset=preset, cascades=count)
            assert data['camera'][name]['settings'] == expected, (selection, name)
    for data, label in ((before, 'original'), (after, 'High'), (auto, 'Auto')):
        benchmark(data, label)
    with zipfile.ZipFile('sandbox/BentonvilleSandbox.zip') as z:
        page = z.read('BentonvilleWalk.html')
        assert report('entries_before')['html_sha256'] == after['html_sha256']
        assert digest(page) == report('entries_after')['html_sha256'] != report('entries_before')['html_sha256']
        for control in ('quality', 'settings', 'graphics', 'chase', 'place', 'walk', 'drive', 'fly', 'swim', 'campus', 'buildings'):
            assert f'id="{control}"'.encode() in page, control
        for credit in ('CREDITS.md', 'SOURCES.md'):
            assert z.read(credit) == Path(credit).read_bytes()
    photos = set()
    for phase, data in (('before', before), ('after', after)):
        assert data['phase'] == phase and data['load_s'] > 0
        assert list(data['shots']) == list(ROUTES)
        for name, frame in data['shots'].items():
            path = Path('docs/world') / f'{name}_{phase}.jpg'
            sha = digest(path.read_bytes())
            assert sha == frame['sha256'] and sha not in photos, path
            photos.add(sha)
            assert frame['bearing'] == data['camera'][name]['bearing'], name
            with Image.open(path) as photo:
                photo.load()
                assert photo.mode == 'RGB' and photo.format == 'JPEG'
                assert photo.size == (frame['width'], frame['height']) == (1280, 720)
                assert max(ImageStat.Stat(photo).stddev) > 9
    assert len(photos) == 12
    for key in ('twining', 'central', 'square', 'hills'):
        path = Path('docs/world/cycles') / f'{key}.jpg'
        sha = digest(path.read_bytes())
        assert sha not in photos, path
        photos.add(sha)
        with Image.open(path) as photo:
            photo.load()
            assert photo.mode == 'RGB' and photo.format == 'JPEG'
            assert photo.size == (1200, 675), path
            assert max(ImageStat.Stat(photo).stddev) > 9
    assert len(photos) == 16
    print('WORLD DELIVERY PASS 12 browser images, 4 Cycles renders, 6 matching starts, 180 frames and offline HTML')


if __name__ == '__main__':
    check()
