"""Audit the finished portable page, paired measurements and full movement ledger."""
from pathlib import Path
from zipfile import ZipFile
from indoor_check import report, measurements, digest
from world_delivery import benchmark, ROUTES, CAPS


def check():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    before, after = (measurements('entries_' + k, 6) for k in ('before', 'after'))
    assert before['html_sha256'] == report('world_after')['html_sha256'] != after['html_sha256']
    assert before['browser'] == after['browser']
    assert before['views'] == after['views'] == report('world_after')['views']
    assert before['limits'] == after['limits'] == CAPS
    for phase, run in [('before', before), ('after', after)]:
        assert run['phase'] == phase and run['load_s'] > 0
        for mode, (w, h) in [('high', (960, 600)), ('auto', (576, 360))]:
            test = run if mode == 'high' else run[mode]
            ref = before if mode == 'high' else before[mode]
            assert test['gl'] == ref['gl']
            assert (test['gl']['width'], test['gl']['height']) == (w, h)
            assert 'SwiftShader' in test['gl']['renderer']
            for view in ROUTES:
                camera = test['camera'][view]
                settings = camera['settings']
                assert settings == ref['camera'][view]['settings']
                assert settings['selection'] == mode and settings['preset'] == ('low' if mode=='auto' else 'high')
                assert camera['bearing'] == before['camera'][view]['bearing']
            benchmark(test, phase+' '+mode)
    with ZipFile('sandbox/BentonvilleSandbox.zip') as z:
        html = z.read('BentonvilleWalk.html')
        assert digest(html) == after['html_sha256'] == report('entries_gallery')['html']
        for control in ('lamp', 'doorGuide', 'approach', 'walk', 'drive', 'fly', 'swim', 'rooms', 'survey'):
            assert f'id="{control}"'.encode() in html
    log = report('pressure6')
    files = dict(volume='reports/volume6.json', trim='reports/trim6.json', treecuts='reports/treecuts6.json',
                 city='realtime/Bentonville.glb', creeks='realtime/Creeks.glb', interiors='reports/interior_layouts.json',
                 habitat='reports/habitat.bin', verges='reports/verges.bin')
    for key, path in files.items():
        assert digest(Path(path).read_bytes()) == log['sha256'][key], path
    for name in report('campuses')['sites']:
        assert digest(Path(f'realtime/campuses/{name}.glb').read_bytes()) == log['sha256']['campuses'][name]
    sites = 19367
    for stage in ('inside', 'outside', 'support'):
        assert not log[stage]['error'] and log[stage]['tally']['sites'] == sites
    assert log['total']['combinedPass'] == sites
    assert not log['outside']['nominalWallMisses']
    clearance = log['plans']['museumTerrain']
    assert clearance['site'] == 16 and clearance['roofTriangles'] == 25133
    assert clearance['minOriginal'] < 0 < .12 <= clearance['minAdjusted']
    for group in ('byLayer', 'summaryByKind', 'byMappedType'):
        assert sum(x['sites'] for x in log[group].values()) == sites
        assert all(x['sites'] == x['combinedPass'] for x in log[group].values())
    inside = log['inside']['tally']
    assert inside['rooms'] == 61087 and inside['exits'] == 4*inside['rooms']
    assert inside['ascent'] == inside['descent'] == 4*inside['stairs'] == 21024
    assert inside['links'] == 51308
    assert log['outside']['trials'] == [dict(speed=v, entries=sites, wall=sites, door=sites, roof=sites)
                                        for v in [3.4, 9.01, 30, 90]]
    assert log['outside']['tally']['streetExits'] == sites
    assert log['support']['tally']['wallSamples'] >= 1797669
    for k in ('roadArea', 'pathArea', 'treeCentres', 'barkEnvelopes', 'siteTreeHits'):
        assert not log['plans'][k], (k, log['plans'][k])
    print('ENTRIES DELIVERY PASS', sites, 'sites,', inside['rooms'], 'rooms,', len(log['plans']['pairs']), 'original plan overlaps')


if __name__ == '__main__':
    check()
