"""Locate dated Bentonville projects without inventing construction geometry.

Run from the root after the boundaries, OSM extraction and landmarks steps.
The four scheduled 2027 sites are estimates, not observations.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import urlencode

import geopandas as gpd
import requests
import shapely as sh

from limits import limits, ORIGIN


BASE = 'https://gis.bentonvillear.com/arcgis/rest/services/'
BONDS = BASE + 'Hosted/Bond_Projects/FeatureServer/0'
PLANNING = BASE + 'Planning/Community_Development23/MapServer/323'
PERMITS = BASE + 'Planning/Community_Development23/MapServer/188'
STREETS = 'https://www.bentonvillebond.com/streets'
DRAINAGE = 'https://www.bentonvillebond.com/drainage'
HEALTH = 'https://awsomwholehealth.org/news/groundbreaking-awsom-whole-health-campus'
MUSEUM = ('https://crystalbridges.org/news/'
          'ozark-discovery-canopy-opens-on-the-crystal-bridges-campus')
CACHE = Path('raw/changes')
REPORT = Path('reports/changes.json')


def query(layer, condition, fields, geometry=True):
    params = dict(where=condition, outFields=fields,
                  returnGeometry=str(geometry).lower(), f='pjson', outSR=26915)
    return layer + '/query?' + urlencode(params)


def cached(url, offline):
    cache = CACHE / sha256(url.encode()).hexdigest()
    if not cache.exists():
        if offline:
            raise FileNotFoundError('No cached response for ' + url)
        r = requests.get(url, timeout=40)
        r.raise_for_status()
        if '/query?' in url and 'features' not in r.json():
            raise RuntimeError('Unexpected ArcGIS response at ' + url)
        cache.write_bytes(r.content)
    return cache.read_bytes()


def check_text(url, phrases, offline):
    document = cached(url, offline).decode('utf-8', errors='replace')
    visible = re.sub(r'<(script|style).*?</\1>', '', document, flags=re.S)
    visible = unescape(re.sub(r'<.*?>', ' ', visible, flags=re.S))
    text = re.sub(r'\s+', ' ', visible.replace('\u200b', '')).lower()
    for phrase in phrases:
        words = [phrase] if isinstance(phrase,str) else phrase
        start = 0
        for word in words:
            pos = text.find(word.lower(), start)
            if pos == -1 or (start and pos-start>1700):
                raise ValueError(f'Review the project status at {url}. Missing {phrase!r}')
            start = pos+len(word)


def features(url, field, offline):
    data = json.loads(cached(url, offline))
    assert data['spatialReference']['wkid'] == 26915
    assert not data.get('exceededTransferLimit', False)
    rows = {f['attributes'][field]: f for f in data['features']}
    assert len(rows) == len(data['features'])
    return rows


def location(site, city):
    # ArcGIS returns closed Esri rings. Symmetric difference preserves holes.
    rings = [sh.Polygon(xy).buffer(0) for xy in site['geometry']['rings']]
    g = sh.symmetric_difference_all(rings).intersection(city)
    assert g.is_valid and g.area > 10
    # Keep the representative point inside the biggest in-city part.
    p = max(sh.get_parts(g), key=lambda part: part.area).representative_point()
    assert g.contains(p)
    return p


def utc_date(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date().isoformat()


def generate(offline):
    city = limits()
    buildings = gpd.read_parquet('derived/osmbuildings.parquet').set_index('osm_id')
    assert buildings.crs.to_epsg() == 26915
    sites = json.loads(Path('derived/landmarks.json').read_text())
    check_text(STREETS, [
        ('J Street Interchange - Tiger Blvd.', 'Estimated Start - Fall of 2027'),
        ('Tiger Boulevard Overpass', 'Estimated Start - Spring of 2027'),
        ('Water Tower Road The project', 'Phase 3 - Estimated Start - April 2027'),
        ('Rainbow Curve Improvements', 'Construction Started - August 3rd, 2026',
         'Estimated Completion - 3rd Quarter of 2028')], offline)
    check_text(DRAINAGE, [('SW 2nd & O St', 'Estimated Completion - April of 2027')], offline)
    check_text(HEALTH, ('September 17, 2026', 'broke ground', 'specialty care'), offline)
    check_text(MUSEUM, ('Oct 12, 2026', 'official opening of the Ozark Discovery Canopy',
                        '114,000 square foot expansion opened to the public June 6 and 7, 2026'), offline)

    bonds = features(query(BONDS, 'objectid IN (1,10,11,12,19)', 'objectid,label'),
                     'objectid', offline)
    planning = features(query(PLANNING, "PROJECT IN ('PLA26-0007','LSD26-0005')",
                              'PROJECT,PCNAME,PCDATE'), 'PROJECT', offline)
    assert 'AWSOM' in planning['PLA26-0007']['attributes']['PCNAME']
    assert 'Phillips Park' in planning['LSD26-0005']['attributes']['PCNAME']
    assert utc_date(planning['LSD26-0005']['attributes']['PCDATE']) == '2026-05-05'

    updates = []

    def add(name, year, point, note, url):
        x, y = round(point.x-ORIGIN[0], 2), round(point.y-ORIGIN[1], 2)
        assert city.contains(sh.Point(x+ORIGIN[0], y+ORIGIN[1]))
        assert url.startswith('https://')
        updates.append(dict(name=name, year=year, local=[x,y], note=note, url=url))

    def bond(i, code, name, year, note):
        assert code in bonds[i]['attributes']['label']
        add(name, year, location(bonds[i], city), note, DRAINAGE if i==12 else STREETS)

    bond(10, 'Tiger Blvd', 'Tiger Boulevard overpass', 2027,
         'The city estimates a spring 2027 start for the proposed I-49 overpass with pedestrian and bicycle routes.')
    bond(11, 'J Street', 'NE J Street interchange', 2027,
         'The city estimates a fall 2027 start for the proposed connection to I-49. The marker is on the in-city corridor.')
    bond(1, 'Water Tower Road', 'Water Tower Road', 2027,
         'The city lists two phases as complete and estimates an April 2027 start for phase three. The pin marks the corridor.')
    bond(12, 'SW 2nd', 'SW 2nd and O drainage', 2027,
         'The city estimates April 2027 completion for stormwater collection work along O Street.')
    bond(19, 'Rainbow Curve', 'Rainbow Curve', 2026,
         'Work began August 3, 2026 at Walton Boulevard and Highway 12. The city estimates completion in the third quarter of 2028.')
    add('AWSOM Whole Health Campus', 2026, location(planning['PLA26-0007'], city),
        'The Alice L. Walton Foundation and Mercy broke ground on this specialty care campus on September 17, 2026.', HEALTH)
    campus = next(s for s in sites if s['id']=='crystal_bridges')
    assert campus['source'] == 'r8240824'
    add('Crystal Bridges expansion', 2026, sh.Point(campus['x'], campus['y']),
        'The museum opened its 114,000-square-foot expansion in June 2026 and the Ozark Discovery Canopy in October.', MUSEUM)
    planning_link = query(PLANNING, "PROJECT = 'LSD26-0005'", 'PROJECT,PCNAME,PCDATE', False)
    check_text(planning_link, ('Phillips Park Phase 3 Renovations',), offline)
    add('Phillips Park renovations', 2026, location(planning['LSD26-0005'], city),
        'The city recorded the phase three renovation plan on May 5, 2026. Construction status remains unverified.', planning_link)

    def issued(name, day, note, observations):
        cond = 'PERMIT_NO IN (' + ','.join("'" + k + "'" for k in observations) + ')'
        link = query(PERMITS, cond, 'PERMIT_NO,PERMIT_TYPE,STATUS,FINALED')
        records = features(link, 'PERMIT_NO', offline)
        assert set(records) == set(observations)
        pts = []
        for number, way in observations.items():
            row = records[number]
            a, g = row['attributes'], row['geometry']
            assert a['STATUS'] == 'CO ISSUED' and a['PERMIT_TYPE'] == 'NEW COMMERCIAL'
            assert utc_date(a['FINALED'])==day
            pt = sh.Point(g['x'], g['y'])
            assert buildings.loc[way].geometry.covers(pt)
            pts.append(pt)
        add(name, 2026, pts[0], note, link)

    issued('Walmart Home Office', '2026-01-22',
           'The city lists occupancy certificates for Always, Change, Together and Upstream. The four permits were finalized January 22, 2026.',
           {'COM20-0061':'w949466258','COM20-0060':'w949466256',
            'COM20-0059':'w949466255','COM20-0066':'w949466257'})
    issued("Bud’s Preserve coffee shop", '2026-05-28',
           'The city lists an occupancy certificate for the site mapped as Onyx Coffee. The permit was finalized May 28, 2026.',
           {'COM24-0009':'w1419319373'})
    issued('300 E Central Avenue', '2026-11-06',
           'The city lists an occupancy certificate at the mapped mixed-use garage. Permit COM22-0048 was finalized November 6, 2026.',
           {'COM22-0048':'w1335273981'})
    issued('SW I Street hangars', '2026-05-21',
           'The city lists occupancy certificates at four mapped hangars on SW I Street. The permits were finalized May 21, 2026.',
           {'COM24-0040':'w1565385887','COM25-0010':'w1565385886',
            'COM24-0032':'w1565385888','COM24-0031':'w1565385885'})
    assert len(updates)==len({tuple(x['local']) for x in updates})==12
    assert all('estimate' in x['note'] for x in updates if x['year']==2027)
    return updates


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--check', action='store_true', help='Compare against the existing report')
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True, parents=True)
    results = generate(args.offline)
    if args.check:
        assert results == json.loads(REPORT.read_text())
    else:
        REPORT.write_text(json.dumps(results, indent=2, ensure_ascii=False)+'\n')
    print(len(results), 'distinct in-bounds sites,',
          sum(x['year']==2027 for x in results), '2027 estimates')
