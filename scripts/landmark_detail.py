"""Hand-digitized roof material masks for Bentonville, in NAD83 UTM 15N.

Run after buildings.py. Optional --lidar adds footprint return summaries from
the USGS DSM. No original imagery is embedded. See docs/landmarks.md.
"""
import argparse
import csv
from functools import lru_cache
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio as rio
import shapely as sh

# Manual digitizing sheets. Points below are quarter-metre units from NW.
# Source ADOP 2023, 0.32 m/px service export. No subpixel accuracy implied.
SHEETS = dict(bridges=(391940, 4027140), square=(391500, 4026040),
              market=(392040, 4025360), bhs=(392600, 4023640),
              compton=(391560, 4026460), sam=(392840, 4025020))

# OSM ID, name, facade, sRGB wall, accent, default roof, earliest DSM epoch.
STYLES = [
    ('r8240824', 'Crystal Bridges', 'concrete', '#ada79f', '#71523a', 'grey', 2015),
    ('w577226262', 'Benton County Courthouse', 'brick_tan', '#ceb392', '#ded8cf', 'white', 2015),
    ('w211198877', 'Walmart Museum', 'brick_red', '#9b5241', '#bd2c25', 'white', 2015),
    ('w952075842', 'Bentonville High School', 'brick_tan', '#b49174', '#6b727a', 'white', 2015),
    ('w896842909', '8th Street Market', 'metal', '#8f9294', '#302f2d', 'white', 2015),
    ('w896842916', 'The Momentary', 'concrete', '#b0a99d', '#59666d', 'white', 2024),
    ('w912841368', 'Compton Gardens', 'timber', '#8e7860', '#594a39', 'dark', 2015),
    ('w949466246', 'Sam Walton Hall', 'glass', '#7b8c92', '#a89981', 'silver', 2024),
    ('w949466253', '8th & Plate', 'brick_red', '#a65b40', '#544c47', 'white', 2024),
    ('w577262580', 'Courthouse Annex', 'brick_tan', '#c1a689', '#d4c9ba', 'white', 2015),
    ('w577262582', '21c Museum Hotel', 'concrete', '#ccc5b9', '#545d60', 'white', 2015),
    ('w751973534', 'Bentonville Community Center', 'brick_tan', '#ad8d70', '#62717b', 'white', 2015),
    ('w1002587034', 'Peel Mansion', 'brick_red', '#a96850', '#ece5cf', 'dark', 2015),
    ('w424950621', 'Bentonville Public Library', 'brick_red', '#ab6b58', '#d4cbbd', 'grey', 2015),
    ('w1072902859', 'Thaden Library', 'metal', '#898e89', '#695344', 'silver', 2024),
    ('w1412768441', 'Alice Walton School of Medicine', 'glass', '#839799', '#a38262', 'grey', 2025),
]

# Sheet x/y measured by hand at ridge and perimeter breaks. These are masks
# for assignment of material, not replacements for the footprint or heights.
ZONES = [
    ('r8240824', 'bridges', 'north_span', 'copper', [(326,93),(452,104),(548,127),(530,192),(477,191),(410,185),(350,171),(315,161)]),
    ('r8240824', 'bridges', 'south_span', 'copper', [(307,478),(380,488),(467,505),(458,560),(404,563),(348,558),(297,541)]),
    ('r8240824', 'bridges', 'west_gallery', 'copper', [(256,186),(316,186),(320,299),(244,299),(244,337),(316,340),(305,454),(231,449),(221,385),(221,298),(237,229)]),
    ('r8240824', 'bridges', 'east_gallery', 'copper', [(544,202),(565,209),(599,232),(635,265),(661,319),(668,356),(587,356),(575,311),(554,289),(528,276)]),
    ('r8240824', 'bridges', 'oval_gallery', 'copper', [(495,508),(516,452),(551,419),(595,397),(661,390),(634,443),(591,491),(552,504)]),
    ('r8240824', 'bridges', 'entry_gallery', 'copper', [(484,603),(542,609),(541,707),(553,776),(575,826),(601,869),(558,907),(516,841),(493,776),(477,714)]),
    ('r8240824', 'bridges', 'great_hall', 'copper', [(306,774),(374,784),(366,846),(353,892),(290,886),(281,854),(285,803)]),
    ('w577226262', 'square', 'front_block', 'white', [(621,255),(711,255),(711,385),(622,385)]),
    ('w577226262', 'square', 'north_block', 'white', [(710,229),(826,229),(826,283),(710,283)]),
    ('w577226262', 'square', 'central_recess', 'gravel', [(748,269),(803,269),(803,286),(748,286)]),
    ('w577226262', 'square', 'south_block', 'white', [(741,378),(831,378),(831,422),(741,422)]),
    ('w211198877', 'square', 'recess', 'gravel', [(128,308),(224,308),(224,357),(128,357)]),
    ('w211198877', 'square', 'south_wing', 'white', [(124,364),(231,364),(231,416),(124,416)]),
    # Cloud returns above 415 m NAVD88 constrain the tower. Roof appearance
    # is based on the white roof in the aerial view, not the glass sidewalls.
    ('w896842916', 'market', 'tower', 'white', [(240,376),(324,376),(324,404),(344,404),(344,468),(316,468),(316,444),(240,444)]),
    ('w896842916', 'market', 'east_hall', 'white', [(473,334),(557,336),(553,436),(470,431)]),
    ('w896842916', 'market', 'west_hall', 'white', [(182,162),(257,163),(254,266),(219,267),(219,309),(178,307)]),
    ('w896842916', 'market', 'south_wing', 'white', [(192,470),(288,469),(288,513),(192,512)]),
    ('w896842909', 'market', 'north_hall', 'white', [(1179,639),(1326,641),(1326,686),(1385,688),(1382,859),(1173,854)]),
    ('w896842909', 'market', 'south_hall', 'white', [(1173,882),(1297,889),(1288,1195),(1163,1193)]),
    ('w896842909', 'market', 'skylights', 'glass', [(1190,1080),(1262,1081),(1262,1096),(1190,1096)]),
    ('w952075842', 'bhs', 'west_gym', 'white', [(239,326),(581,349),(571,714),(277,707),(277,686),(230,686),(231,578),(210,577)]),
    ('w952075842', 'bhs', 'north_wing', 'white', [(671,310),(796,313),(803,449),(668,446)]),
    ('w952075842', 'bhs', 'east_wing', 'white', [(891,281),(985,284),(997,414),(887,411)]),
    ('w952075842', 'bhs', 'mechanical_strip', 'grey', [(1079,277),(1116,278),(1107,419),(1072,417)]),
    ('w952075842', 'bhs', 'south_wing', 'white', [(827,694),(1117,701),(1110,819),(826,814)]),
    ('w912841368', 'compton', 'north_roof', 'dark', [(238,208),(352,208),(367,253),(240,253)]),
    ('w949466246', 'sam', 'north_block', 'silver', [(222,248),(470,255),(543,423),(515,435),(217,427)]),
    ('w949466246', 'sam', 'central_link', 'grey', [(223,430),(526,438),(527,471),(223,463)]),
    ('w949466246', 'sam', 'south_block', 'silver', [(362,491),(518,492),(519,633),(358,632)]),
]


@lru_cache(maxsize=5)
def read_tile(x, y):
    key = f'{x}_{y}.npz'
    path = Path('raw/lidar') / key
    if not path.exists():
        path = Path('raw/ept') / key
    with np.load(path) as data:
        return data['dsm'], int(data['year']), data['multiple']


def summarize(dem, geom, style):
    # Reject mixed vegetation returns when a consistent roof return is
    # available. Clip the 2015 footprint at the pre-expansion gallery.
    minx, miny, maxx, maxy = geom.bounds
    e = np.arange(np.floor(minx), np.ceil(maxx)) + .5
    n = np.arange(np.ceil(maxy), np.floor(miny), -1) - .5
    x, y = np.meshgrid(e, n)
    inside = sh.contains_xy(geom.buffer(-1), x, y)
    win = dem.window(e[0]-.5, n[-1]-.5, e[-1]+.5, n[0]+.5)
    ground = dem.read(1, window=win, masked=True).filled(np.nan)[inside]
    east, north = x[inside].astype(int), y[inside].astype(int)
    z = np.full(east.shape, np.nan)
    mixed = np.zeros_like(z, dtype=bool)
    epochs = set()
    for tx in np.unique(east // 1000 * 1000):
        for ty in np.unique(north // 1000 * 1000):
            valid = (east//1000==tx//1000) & (north//1000==ty//1000)
            if not valid.any():
                continue
            dsm, year, multiple = read_tile(tx, ty)
            if year < style['min_year']:
                continue
            if year == 2015 and 'north_limit_2015' in style:
                valid &= north < style['north_limit_2015']
            if not valid.any():
                continue
            epochs.add(year)
            ij = 999-(north[valid]-ty), east[valid]-tx
            z[valid] = dsm[ij]
            mixed[valid] = multiple[ij]
    dz = z-ground
    valid = np.isfinite(dz) & (dz>1)
    if (valid & ~mixed).sum() >= max(5, valid.sum()*.3):
        valid &= ~mixed
    count = int(valid.sum())
    stats = dict(dsm_count=count, dsm_years=sorted(epochs))
    if count >= 5:
        stats.update(dsm_peak_m=round(float(dz[valid].max()),2),
                     dsm_p50_m=round(float(np.median(dz[valid])),2),
                     dsm_p90_m=round(float(np.percentile(dz[valid],90)),2),
                     navd88_p50_m=round(float(np.median(z[valid])),2))
    return stats


def generate(lidar):
    buildings = gpd.read_parquet('derived/buildings.parquet').set_index('identifier')
    assert buildings.crs.to_epsg() == 26915
    styles = {}
    for key, name, facade, tint, accent, roof, year in STYLES:
        assert key in buildings.index, key
        styles[key] = dict(name=name, facade=facade, hex=tint, accent=accent,
                           roof=roof, min_year=year)
    styles['r8240824']['north_limit_2015'] = 4027118
    # The twelve office names are checked separately from the larger campus
    # polygon, which also contains roads, parking decks and service structures.
    office = ['w949466'+str(n) for n in [236,237,238,242,243,248,249,251,255,256,257,258]]
    for key in office:
        name = buildings.loc[key, 'name']
        assert name
        styles[key] = dict(name=name, facade='glass', hex='#819294',
                           accent='#9c6147', roof='white', min_year=2024)
    # New campus decks and fitness facilities overlay older industrial
    # parcels. 2023 ADOP shows building works across these sites.
    decks = ['w949466'+str(n) for n in [235,240,244,245,247,250,259,260]] + ['w1306674893']
    for key in decks:
        styles[key] = dict(name=buildings.loc[key, 'name'], facade='concrete',
                           hex='#afa99f', accent='#77736e', roof='grey', min_year=2024)
    for key in ['w1209446797','w1209446798','w1209446799']:
        styles[key] = dict(name=buildings.loc[key, 'name'], facade='glass',
                           hex='#768989', accent='#c19776', roof='white', min_year=2024)
    # Later traces get priority at adjoining edges and inset details.
    masks, occupied = [], {}
    for key, sheet, zone, material, points in reversed(ZONES):
        x0, y0 = SHEETS[sheet]
        outline = sh.Polygon([(x0+x/4, y0-y/4) for x, y in points])
        assert outline.is_valid
        clipped = outline.intersection(buildings.loc[key, 'geometry'])
        if key in occupied:
            clipped = clipped.difference(occupied[key])
            occupied[key] = occupied[key].union(outline)
        else:
            occupied[key] = outline
        for item in sh.get_parts(clipped):
            if item.area > .5:
                masks.append(dict(identifier=key, zone=zone, material=material, geometry=item))
    frame = gpd.GeoDataFrame(masks, crs=26915)
    assert frame.is_valid.all() and (frame.area > .5).all()
    used = set(zip(frame.identifier, frame.zone))
    assert all((k, zone) in used for k, _, zone, *_ in ZONES), used
    if lidar:
        report = Path('reports/landmark_roofs.csv')
        report.parent.mkdir(exist_ok=True)
        with rio.open('derived/dem.tif') as dem, report.open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['identifier','zone','area_m2',
                'dsm_count','dsm_years','dsm_peak_m','dsm_p50_m','dsm_p90_m',
                'navd88_p50_m'], lineterminator='\n')
            writer.writeheader()
            for key, style in styles.items():
                stats = summarize(dem, buildings.loc[key,'geometry'], style)
                if 'dsm_p90_m' in stats:
                    style.update(stats)
                for _, sub in frame[frame.identifier==key].iterrows():
                    stats = summarize(dem, sub.geometry, style)
                    writer.writerow(dict(identifier=key, zone=sub.zone,
                                         area_m2=round(sub.geometry.area,2), **stats))
    frame.to_file('derived/roofzones.geojson', driver='GeoJSON', index=False)
    Path('derived/styles.json').write_text(json.dumps(styles, indent=2, ensure_ascii=False)+'\n')
    print(len(styles), 'facades,', len(used), 'hand-digitized roof zones,',
          round(frame.area.sum()), 'm² summed mask area')
    print(frame.groupby(['identifier', 'material']).size())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lidar', action='store_true')
    generate(parser.parse_args().lidar)
