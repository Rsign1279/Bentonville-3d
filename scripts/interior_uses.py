"""Choose an illustrative interior theme for each enterable GLB building.

Build after node sandbox/shells.mjs and the city GIS pipeline. All matching is
horizontal, with local metres converted back to EPSG 26915. No raw OSM tag
dictionaries, personal names or street addresses are exported.
"""
import argparse
from hashlib import file_digest
from collections import Counter, defaultdict
import json
from pathlib import Path

TARGET = Path('reports/interior_uses.json')
SHELLS = Path('.tmp/p2/shells.json')
# Keys are existing mapped features, never order-dependent shell numbers.
# For a multi-use building choose the display focus, e.g. the Fieldhouse
# restaurant or art spaces in the 21c Museum Hotel. Only public landmarks
# and explicitly reviewed venue descriptions receive display names.
SITES = {
    'w952075842': ('bhs', 'bhs', 'Bentonville High School'),
    'w651787776': ('west', 'west', 'Bentonville West High School · Centerton'),
    'w751973534': ('bcc', 'bcc', 'Bentonville Community Center'),
    'w424950621': ('library', 'reading', 'Bentonville Public Library'),
    'r8240824': ('bridges', 'gallery', 'Crystal Bridges Museum of American Art'),
    'w211198877': ('museum', 'exhibit', 'Walmart Museum'),
    'w533182186': ('amazeum', 'discovery', 'Scott Family Amazeum'),
    'w896842909': ('market', 'market', '8th Street Market'),
    'w1419319373': ('cafe', 'cafe', 'Onyx Coffee at Bud’s Preserve'),
    'w1335273981': ('garage', 'garage', 'Mixed-use parking garage'),
    'w211510144': ('shop', 'shop', 'Walmart Supercenter'),
    'w866141116': ('fieldhouse', 'cafe', 'VBT Fieldhouse'),
    'w1565385888': ('hangar', 'hangar', 'SW I Street hangar'),
    'CL-1': ('home', 'home', None),
    'w896842916': ('momentary', 'gallery', 'The Momentary'),
    'w1002587034': ('peel', 'exhibit', 'Peel Mansion'),
    'w577262582': ('hotel', 'gallery', '21c Museum Hotel'),
    'w577226262': ('courthouse', 'civic', 'Benton County Courthouse'),
    'w1209446797': ('fitness', 'fitness', 'Walton Whole Health & Fitness'),
    'w1072902859': ('thaden', 'reading', 'Thaden Library'),
    'w1119987980': ('work', 'work', 'Ledger'),
    'w912500836': ('workshop', 'workshop', None),
}
# Other exterior landmarks and explicitly tagged non-residential venues.
FOCUS = {
    'w577262580': 'civic', 'w912841368': 'civic', 'w949466244': 'garage',
    'w1209446798': 'school', 'w1209446799': 'school',
    'w1281872769': 'fitness', 'w1306674902': 'civic',
    'w763248176': 'workshop',  # Maintenance Facility on the college campus.
}
BASIS = {
    'V': 'Reviewed public venue',
    'C': 'Clarendon residential survey',
    'T': 'OSM use tags on the building',
    'B': 'OSM building type',
    'P': 'OSM activity point inside the modeled footprint',
    'A': 'OSM use area containing the interior start',
    'Z': 'OSM surrounding land use',
    'U': 'Unclassified, illustrative only',
}
STRUCTURES = {
    'house': 'home', 'detached': 'home', 'residential': 'home', 'apartments': 'home',
    'semidetached_house': 'home', 'terrace': 'home',
    'shed': 'shed', 'greenhouse': 'shed', 'barn': 'shed', 'farm_auxiliary': 'shed',
    'hut': 'shed', 'service': 'shed', 'garage': 'garage', 'parking': 'garage',
    'school': 'school', 'college': 'school', 'hangar': 'hangar',
    'office': 'work', 'commercial': 'work', 'retail': 'shop', 'residential;retail': 'shop',
    'industrial': 'workshop', 'warehouse': 'workshop',
    'museum': 'exhibit', 'restaurant': 'cafe', 'hospital': 'civic',
    'hotel': 'civic', 'motel': 'civic', 'church': 'civic', 'temple': 'civic',
}
ACTIVITIES = {
    'cafe': 'cafe', 'restaurant': 'cafe', 'fast_food': 'cafe', 'ice_cream': 'cafe',
    'food_court': 'cafe', 'snack_bar': 'cafe', 'bar': 'cafe', 'pub': 'cafe',
    'library': 'reading', 'arts_centre': 'gallery', 'studio': 'gallery',
    'school': 'school', 'classroom': 'school', 'childcare': 'school',
    'college': 'school', 'university': 'school', 'cooking_school': 'school',
    'pharmacy': 'shop', 'bank': 'work', 'doctors': 'work', 'dentist': 'work',
    'clinic': 'work', 'post_office': 'work', 'car_wash': 'garage',
    'place_of_worship': 'civic', 'theatre': 'civic', 'events_venue': 'civic',
    'cinema': 'civic', 'courthouse': 'civic', 'townhall': 'civic',
    'community_centre': 'civic', 'hospital': 'civic', 'clubhouse': 'civic',
    'fire_station': 'civic', 'police': 'civic',
}
ZONES = {'residential': 'home', 'commercial': 'work', 'retail': 'shop',
         'industrial': 'workshop', 'religious': 'civic', 'education': 'school'}


def activity(t, on_building=False):
    """Ignore infrastructure and outdoor items, such as bike parking."""
    if t.get('aeroway') == 'hangar':
        return 'hangar'
    if on_building and t.get('amenity') == 'parking':
        return 'garage'
    if t.get('leisure') in ('fitness_centre', 'sports_centre', 'sports_hall'):
        return 'fitness'
    kind = ACTIVITIES.get(t.get('amenity'))
    if kind:
        return kind
    if t.get('tourism') in ('gallery', 'museum'):
        return 'gallery' if t['tourism'] == 'gallery' else 'exhibit'
    if t.get('tourism') in ('hotel', 'motel'):
        return 'civic'
    if t.get('shop') == 'car_repair':
        return 'garage'
    if t.get('shop') == 'storage_rental':
        return 'workshop'
    if t.get('shop') and t['shop'] not in ('no', 'vacant'):
        return 'shop'
    if t.get('office'):
        return 'work'
    if t.get('craft'):
        return 'workshop'
    return None


def model_ids(shells, model):
    """Associate source polygons using the same indoor start point as the GLB."""
    import numpy as np
    import shapely as sh
    from limits import ORIGIN

    expected = json.loads(Path('reports/rooms.json').read_text())
    assert len(shells) == expected['buildings'] == 17412
    assert [r['id'] for r in shells] == list(range(1, len(shells)+1))
    assert Counter(r['type'] for r in shells) == expected['tally']
    assert len(model) == expected['cityBuildings'] == 17411
    assert model.identifier.is_unique and model.crs.to_epsg() == 26915
    points = sh.points(np.array([r['start'] for r in shells])*[1,-1]+ORIGIN[:2])
    indices, matches = model.sindex.query(points, predicate='within')
    lookup = np.full(len(shells), -1, dtype=int)
    lookup[indices] = matches
    # Refuse any missing, ambiguous or reused match, even on overlapping lots.
    assert len(indices) == len(np.unique(indices)) == len(np.unique(matches)) == len(model)
    west, = np.flatnonzero(lookup < 0)
    assert shells[west]['type'] == 'west'
    campus = json.loads(Path('reports/west.json').read_text())
    assert any(f['id']=='w651787776' and f['building']=='school' for f in campus['footprints'])
    assert abs(shells[west]['area']-campus['plan_area_m2']) < .01
    assert abs(shells[west]['area']-expected['westArea']) < .01
    assert abs(shells[west]['start'][0]+7416) < 480 and abs(shells[west]['start'][1]+1624) < 480
    areas = np.array([r['area'] for r in shells])
    error = np.abs(model.area.values[matches]/areas[indices] - 1)
    assert error.max() < .00025
    keys = model.identifier.values[lookup].copy()
    keys[west] = 'w651787776'
    assert len(set(keys)) == len(shells)
    for key, r in zip(keys, shells):
        if key.startswith('CL-'):
            assert r['type'] == 'clarendon' and r['name'] == 'Clarendon Heights · Lot '+key[3:]
    return keys, points, lookup, round(float(error.max()), 9)


def read_layer(name):
    import geopandas as gpd
    df = gpd.read_parquet('derived/'+name+'.parquet', columns=['geometry','tags','osm_id'])
    assert df.crs.to_epsg() == 26915
    return df


def evidence(points, model):
    buildings = read_layer('osmbuildings')
    assert buildings.osm_id.is_unique
    tags = {r.osm_id: json.loads(r.tags) for r in buildings.itertuples()}
    pois = read_layer('pois')
    src, match = model.sindex.query(pois.geometry, predicate='within')
    inside = defaultdict(Counter)
    for j, i in zip(src, match):
        kind = activity(json.loads(pois.tags.iloc[j]))
        if kind:
            inside[i][kind] += 1
    # Where activities tie, prefer no classification over picking the first.
    uses = {}
    for i, counts in inside.items():
        ordered = counts.most_common()
        if len(ordered) == 1 or ordered[0][1] > ordered[1][1]:
            uses[i] = ordered[0][0]
    land = read_layer('landuse')
    land_tags = [json.loads(s) for s in land.tags]
    sizes = land.area.to_numpy()
    src, match = land.sindex.query(points, predicate='within')
    context = defaultdict(list)
    for i, j in zip(src, match):
        t = land_tags[j]
        if 'building' in t:
            continue
        specific, zone = activity(t), ZONES.get(t.get('landuse'))
        if specific or zone:
            context[i].append((0 if specific else 1, sizes[j], specific or zone))
    return tags, uses, context


def choose(key, row, tags, contained, context):
    if key.startswith('CL-'):
        return 'home', 'C'
    if key in SITES:
        return SITES[key][1], 'V'
    if key in FOCUS:
        return FOCUS[key], 'V'
    bldg = STRUCTURES.get(tags.get('building'))
    if bldg == 'home':
        return bldg, 'B'
    tagged = activity(tags, on_building=True)
    if tagged:
        return tagged, 'T'
    if bldg and bldg not in ('work', 'shop'):
        return bldg, 'B'
    if contained:
        return contained, 'P'
    if bldg:
        return bldg, 'B'
    if context:
        broad, _, kind = min(context)
        # Avoid treating sheds, roofs over fuel pumps and similar footprints
        # as whole households based only on the surrounding land-use polygon.
        if row['area'] >= 45 and tags.get('building') not in ('roof', 'ruins', 'construction'):
            return kind, 'Z' if broad else 'A'
    return 'generic', 'U'


def build():
    from coverage import complete_model
    shells = json.loads(SHELLS.read_text())
    model = complete_model()
    keys, points, lookup, error = model_ids(shells, model)
    tags, uses, context = evidence(points, model)
    kinds, basis, names, heroes = [], [], {}, {}
    for i, (row, key) in enumerate(zip(shells, keys)):
        kind, source = choose(key, row, tags.get(key, {}), uses.get(lookup[i]), context.get(i))
        kinds.append(kind)
        basis.append(source)
        if key in SITES:
            slug, expected, title = SITES[key]
            assert expected == kind
            heroes[slug] = row['id']
            if title:
                names[str(row['id'])] = title
    report = dict(kinds=kinds, names=names, heroes=heroes,
                  counts=dict(sorted(Counter(kinds).items())),
                  basis=''.join(basis), sourceCodes=BASIS,
                  bySource=dict(sorted(Counter(basis).items())),
                  checks=dict(cityMatches=len(model), maxRelativeAreaDifference=error,
                              glb=json.loads(Path('reports/rooms.json').read_text())['sha256']))
    validate(report)
    return report


def validate(report):
    kinds, heroes, names = (report[k] for k in ('kinds','heroes','names'))
    assert len(kinds) == len(report['basis']) == 17412
    assert Counter(kinds) == report['counts']
    assert Counter(report['basis']) == report['bySource']
    assert report['sourceCodes'] == BASIS and set(report['basis']) <= set(BASIS)
    assert all((code == 'U') == (kind == 'generic') for code,kind in zip(report['basis'], kinds))
    assert all(kind == 'home' for code,kind in zip(report['basis'], kinds) if code == 'C')
    assert set(kinds) == {'bhs','west','bcc','school','home','cafe','shop','market',
                          'gallery','exhibit','reading','discovery','garage','hangar',
                          'work','workshop','shed','civic','generic','fitness'}
    assert len(heroes) == len(set(heroes.values())) == len(SITES)
    assert report['checks']['glb'] == json.loads(Path('reports/realtime.json').read_text())['readback']['sha256']
    with Path('realtime/Bentonville.glb').open('rb') as file:
        assert file_digest(file, 'sha256').hexdigest() == report['checks']['glb']
    assert report['checks']['cityMatches'] == 17411 and report['checks']['maxRelativeAreaDifference'] < .00025
    assert set(names.values()) == {n for _, _, n in SITES.values() if n}
    assert len(names) == len(set(names.values()))
    assert all(kinds.count(role) == 1 for role in ('bhs', 'west', 'bcc'))
    for slug, kind, name in SITES.values():
        sid = heroes[slug]
        assert 1 <= sid <= len(kinds) and kinds[sid-1] == kind
        assert names.get(str(sid)) == name
    assert report['bySource']['C'] == 72


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions for this audit')
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true', help='Audit the delivered mapping without GIS caches')
    group.add_argument('--replay', action='store_true', help='Recompute with GIS caches and compare with the delivered file')
    args = parser.parse_args()
    if args.check:
        data = json.loads(TARGET.read_text())
        validate(data)
    elif args.replay:
        data = build()
        assert json.loads(TARGET.read_text()) == data
    else:
        data = build()
        TARGET.write_text(json.dumps(data, separators=(',',':'), ensure_ascii=False)+'\n')
        assert json.loads(TARGET.read_text()) == data
    print('Verified', len(data['kinds']), 'building uses,', len(data['heroes']), 'featured venues')
    print('Counts', data['counts'])
    print('Evidence', data['bySource'])
    print('Featured IDs', data['heroes'])
    print('Area comparison', data['checks']['maxRelativeAreaDifference'])


if __name__ == '__main__':
    main()
