"""Test cross-file invariants of the district revision without raw survey files.

Run after realtime_check.py and open_check.py. Use --delivery to include rendered
comparisons and optionally --portable to verify the locally rebuilt sandbox.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics
import re
import struct
import zipfile
import numpy as np
from PIL import Image


def read(name):
    return json.loads(Path(f'reports/{name}.json').read_bytes())


def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def model():
    realtime = read('realtime')
    check = realtime['readback']
    rooms = read('rooms')
    master = read('master')
    glb = Path('realtime/Bentonville.glb')
    assert sha(glb) == check['sha256'] == rooms['sha256']
    assert glb.stat().st_size == check['bytes'] < 95_000_000
    with glb.open('rb') as f:
        f.seek(12)
        n, tag = struct.unpack('<I4s', f.read(8))
        assert tag == b'JSON'
        data = json.loads(f.read(n))
    assert data['extras']['metres_per_unit'] == 1
    assert data['extras']['origin'] == [391000,4025000,350]
    assert len(data['images']) == check['embedded_images'] >= 320
    assert master['images'] >= 319 and master['cameras'] == len(read('cameras')) == 37
    material = {m['name']:m for m in data['materials']}
    for key in ['West walls','Facade and footing','Infill walls']:
        pbr = material[key]['pbrMetallicRoughness']
        assert 'baseColorTexture' in pbr and 'metallicRoughnessTexture' in pbr
    for item in ['Signal green','Signal red','Signal amber','Vehicle glazing']:
        assert not any(material[item].get('emissiveFactor',[]))
    assert all(material['Lamp glass']['emissiveFactor'])
    assert material['Striped canvas']['pbrMetallicRoughness']['baseColorTexture'] == material['Striped shade']['pbrMetallicRoughness']['baseColorTexture']
    assert material['Red letters']['pbrMetallicRoughness']['baseColorFactor'][0] > .5
    assert material['roof_peel']['pbrMetallicRoughness']['baseColorFactor'][0] > .5
    assert read('facade_depth')['counts']['walmart_museum lettering'] == 29
    tiles = read('imagery2025')['tiles']
    assert len(tiles)==151 and all(sha(Path('master/tiles')/name)==key for name,key in tiles.items())
    streets = read('streetscape')
    assert data['extras']['lamp_centres_ENU_m'] == streets['lights']
    assert len(streets['lights8']) == len(streets['lights']) == master['night_lamps'] == 8
    assert streets['8']['counts'] == streets['32']['counts']
    assert len(streets['vehicles_local_e_n_deg_paint']) == streets['32']['counts']['parked_cars'] == 182
    assert len(read('places')['sites']) == 17
    assert len(read('west')['additions']) == 2
    assert rooms['westBuildings'] == realtime['outlying_buildings'] == 1
    assert rooms['cityBuildings'] == realtime['city_buildings'] == read('coverage')['footprints']['solid_count']
    assert rooms['buildings'] == realtime['buildings'] == check['placement']['building_bases_sampled'] == 17412
    assert not rooms['failures'] and rooms['steps'] == 2*rooms['buildings']
    assert rooms['siteVisits'] == read('coverage')['footprints']['unknown'] + 1
    assert abs(rooms['westArea'] - read('west')['plan_area_m2']) < .02
    plants = read('plantings')
    assert master['trees'] == check['tree_instances'] == plants['base_stems'] + plants['added'] == 115000
    assert plants['habitat']['samples'] * 6 == Path('reports/habitat.bin').stat().st_size
    assert sha('reports/habitat.bin') == plants['habitat']['sha256']
    understory = read('understory')
    for k in ('grass','shrubs','rock_candidates','count','prototypes','by_prototype'):
        assert master['understory'][k] == understory[k]
    assert sum(understory['by_prototype']) == 80000
    assert read('grove')['count'] == sum(read('grove')['prototypes']) == 155
    layers = read('depth')
    for key in ['corridors','streetscape','places','west_ground','west','west_details','grove']:
        assert check['triangles'][key] == layers[key]['triangles']
        assert check['closed_solids'][key] == layers[key]['solids']
        for name in [key,key+'8']:
            assert min(layers[name]['min_xyz_span_m']) > 0
            audit=read('mesh_'+name)
            assert audit['unpaired_edges'] == audit['repeated_pairs'] == 0
            assert audit['min_area_m2'] > 0 and audit['signed_m3'] > 0
            if name.endswith('8') and name != 'grove8':
                assert master['geometry'][name]['faces'] == audit['faces'] == layers[name]['triangles']
    with Path('reports/dimensions.csv').open() as f:
        reader = csv.reader(f)
        next(reader)
        count = sum(1 for row in reader)
    expect = sum(check['closed_solids'].values())-check['closed_solids']['trees']+2*master['trees']
    assert count == expect
    print(f"Checked {count:,} dimension records, {rooms['buildings']:,} entrances and all seven new layers")


def evidence():
    refs = read('references')
    credits = Path('CREDITS.md').read_text()
    assert len(refs['commons']) == 13 and len(refs['naip']) == 8
    for entry in refs['commons']:
        assert entry['source'] in credits and entry['author'] in credits and entry['license_url'] in credits
        assert len(entry['sha256']) == 64
    palette = [p for r in refs['naip']+refs['commons'] for p in r['palette']]
    assert len(palette)==65
    assert len(set(row['id'] for row in read('tours'))) == 16
    print('Confirmed 13 photo citations, 8 aerial windows, 65 color observations and 16 tour stops')


def delivery():
    before, after = map(read,['benchmark_before','benchmark_after'])
    assert before['gl'] == after['gl'] and before['browser'] == after['browser']
    assert before['camera'].keys() == after['camera'].keys() and len(after['camera']) == 4
    for run in (before,after):
        samples=[]
        for rec in run['camera'].values():
            assert len(rec['times']) == len(rec['faces']) == len(rec['calls']) == 10
            assert min(rec['times']) > 0 and min(rec['calls']) > 0 and min(rec['faces']) > 0
            assert abs(statistics.median(rec['times'])-rec['median_ms'])<.001
            samples.extend(rec['times'])
        assert statistics.median(samples) == run['median_ms']
    fresh = Path('docs/realism')
    views = read('views')
    assert len(views)==37
    pics = []
    for v in views:
        path=Path('gallery')/(v['id']+'.jpg')
        assert sha(path)==v['sha256']
        pics.append(path)
    for key in [*after['camera'],'memorial_park','greenway']:
        for stage in ('before','after'):
            file = fresh/(key+'_'+stage+'.jpg')
            with Image.open(file) as im:
                assert im.size==(960,600)
            pics.append(file)
    pics.extend(fresh/(r['id'].replace('tour_','tour-')+'.jpg') for r in read('tours'))
    pics.extend([fresh/'square_night.jpg',fresh/'night/square.jpg',fresh/'night/bcc.jpg'])
    assert len(set(map(sha,pics))) == len(pics) == 68
    for path in pics:
        with Image.open(path) as im:
            assert im.mode=='RGB' and im.width>=900
            pixels=np.asarray(im)
            assert pixels.std()>6, path
            assert ((pixels[:,:,0]>213)&(pixels[:,:,2]>211)&(pixels[:,:,1]<36)).mean()<.002, path
    assert 'pass1.html' in Path('gallery/index.html').read_text()
    notes=Path('docs/reference_review.md')
    reviewed=re.findall(r'\]\(([^)]+\.jpg)\) `([0-9a-f]{12})`',notes.read_text())
    assert len(reviewed)==len(set(p for p,h in reviewed))==40
    for image, key in reviewed:
        path=notes.parent/image
        assert path.resolve() in {p.resolve() for p in pics}
        assert sha(path).startswith(key), f'Review this new render before recording its digest: {image}'
    print(f"Verified {len(pics)} unique views, 40 review hashes and two 40-frame reports")


def portable():
    html = Path('packages/BentonvilleWalk.html')
    # Preserve the historical benchmark as the byte-exact input to pass 2.
    assert read('indoor_before')['html_sha256']==read('benchmark_after')['html_sha256']
    assert read('tide_before')['html_sha256']==read('indoor_after')['html_sha256']==read('exterior_after')['html_sha256']
    assert read('campus_before')['html_sha256']==read('tide_after')['html_sha256']
    assert read('campus_after')['html_sha256']==read('world_before')['html_sha256']
    assert read('entries_before')['html_sha256']==read('world_after')['html_sha256']!=read('campus_after')['html_sha256']
    assert sha(html) == read('entries_after')['html_sha256'] != read('entries_before')['html_sha256']
    for name in ['sandbox','packages']:
        with zipfile.ZipFile(name+'/BentonvilleSandbox.zip') as z:
            assert z.testzip() is None
            for doc in ['SOURCES.md','CREDITS.md']:
                assert z.read(doc)==Path(doc).read_bytes()
            assert z.read(html.name)==html.read_bytes()
    print('Both portable archives reproduce the timed HTML and attribution text')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--delivery',action='store_true')
    p.add_argument('--portable',action='store_true')
    args=p.parse_args()
    if not __debug__: raise RuntimeError('Run checks with Python assertions enabled')
    model()
    evidence()
    if args.delivery:delivery()
    if args.portable:portable()
