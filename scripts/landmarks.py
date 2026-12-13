"""Resolve curated camera sites against OSM objects in roads.py's extract."""
from pathlib import Path
import json
import math

import geopandas as gpd
from georef import wgs84
from limits import limits

# Slug, name, OSM object for extent, name anchor where distinct,
# viewing direction from camera to subject (grid degrees CW from north),
# suggested horizontal distance in metres. Camera settings are artistic choices.
SITES = [
    ('square', 'Bentonville City Square', 'w493572832', None, 32, 120),
    ('courthouse', 'Benton County Courthouse', 'w577226262', 'n367128859', 62, 83),
    ('crystal_bridges', 'Crystal Bridges Museum of American Art', 'r8240824', None, 337, 245),
    ('home_office', 'Walmart Home Office', 'w1502891440', 'w949466246', 50, 510),
    ('walmart_museum', 'Walmart Museum', 'w211198877', None, 276, 52),
    ('high_school', 'Bentonville High School', 'w952075842', 'n359010822', 130, 266),
    ('eighth_street', '8th Street Market', 'w896842909', None, 343, 138),
    ('greenway', 'Razorback Greenway · Mile 35', 'n1761750262', None, 42, 100),
    ('compton_gardens', 'Compton Gardens', 'w493595671', 'w912841368', 56, 159),
    ('downtown', 'Downtown Bentonville', 'n151737795', None, 146, 458),
    ('momentary', 'The Momentary', 'w896842916', None, 213, 158),
    ('osage_park', 'Osage Park', 'w254749309', None, 198, 515),
    ('peel_mansion', 'The Peel Mansion Museum & Heritage Gardens', 'w1002587034', None, 321, 75),
    ('coler', 'Coler South Gateway', 'n7192606597', None, 345, 133),
    ('library', 'Bentonville Public Library', 'w424950621', None, 116, 170),
    ('memorial_park', 'Memorial Park', 'w254750618', None, 203, 455),
    ('citizens_park', 'Citizens Park', 'w493545471', None, 222, 220),
    ('vaughn', 'Vaughn Elementary School', 'n10964164239', None, 125, 292),
    ('wishing_springs', 'Wishing Springs Trailhead', 'n5538904028', None, 354, 195),
    ('greenway_south', 'Razorback Greenway · Mile 32', 'n1761750067', None, 306, 195),
    ('handcut_hollow', 'Handcut Hollow MTB Park', 'w997463043', None, 270, 539),
    ('fairgrounds', 'Benton County Fairgrounds', 'w493591452', None, 328, 420),
    ('slaughter_pen', 'Skills Park at Slaughter Pen', 'w772627842', None, 30, 166),
    ('thaden', 'Thaden Library', 'w1072902859', None, 26, 90),
    ('dome', 'Fly’s Eye Dome', 'n5574814793', None, 124, 47),
    ('greenway_north', 'Razorback Greenway · Mile 38', 'n7199049368', None, 174, 199),
    ('orchards_park', 'Orchards Park', 'w254750619', None, 133, 227),
    ('cornerstone_ridge', 'Cornerstone Ridge Park', 'w493544818', None, 75, 292),
    ('museum_hotel', '21c Museum Hotel Bentonville', 'w577262582', None, 333, 96),
    ('medicine', 'Alice Walton School of Medicine', 'w1412768441', None, 41, 215),
]


def resolve():
    city = limits()
    data = {}
    ids = {i for _, _, target, anchor, *_ in SITES for i in (anchor, target) if i}
    for layer in ['landuse', 'osmbuildings', 'pois']:
        gdf = gpd.read_parquet(f'derived/{layer}.parquet')
        assert gdf.crs.to_epsg() == 26915
        for key, group in gdf[gdf.osm_id.isin(ids)].groupby('osm_id'):
            data[key] = group.geometry.union_all()
    if ids - data.keys():
        raise KeyError(f'Recheck OSM IDs against this extract: {sorted(ids - data.keys())}')
    out = []
    for slug, name, key, anchor, bearing, distance in SITES:
        obj = data[key]
        focus = data[anchor] if anchor else obj
        point = focus.centroid
        if not focus.covers(point) and slug != 'crystal_bridges':
            point = focus.representative_point()
        assert city.covers(point) and obj.distance(point) < 50, (slug, point)
        x, y = point.x, point.y
        lon, lat = wgs84(x, y)
        assert math.isfinite(lon) and math.isfinite(lat)
        out.append(dict(id=slug, name=name, x=round(x, 3), y=round(y, 3),
                        lon=round(lon, 8), lat=round(lat, 8), bearing=bearing,
                        range=distance, source=key, anchor=anchor or key,
                        bounds=[round(v, 3) for v in obj.bounds],
                        area_m2=round(obj.area, 2)))
    assert len({r['id'] for r in out}) == len(out) >= 20
    return out


if __name__ == '__main__':
    sites = resolve()
    Path('derived/landmarks.json').write_text(json.dumps(sites, ensure_ascii=False, indent=2) + '\n')
    for s in sites:
        print(s['id'], s['source'], s['x'], s['y'], s['area_m2'])
    print('Verified', len(sites), 'camera targets in the city boundary, EPSG:26915')
