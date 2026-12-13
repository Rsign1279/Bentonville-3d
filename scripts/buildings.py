"""Acquire and reconcile Bentonville building footprints in NAD83 / UTM 15N."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import shapely as sh
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from georef import project, wgs84
from limits import limits

EPSG = 26915
RAW = Path('raw/buildings')
OUT = Path('derived')
MS = 'https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=UnitedStates/'
PIECES = {'023113001':'00087','023113010':'00160'}
AGIO = 'https://www.geostor.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Structure/FeatureServer/54/query'
RAW.mkdir(exist_ok=True, parents=True)
OUT.mkdir(exist_ok=True)
LIMITS = limits()
sh.prepare(LIMITS)


def fetch(url, params):
    with requests.Session() as session:
        session.mount('https://', HTTPAdapter(max_retries=Retry(
            total=5, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))))
        r = session.get(url, params=params, timeout=(16, 120))
        r.raise_for_status()
        return r.content


def cached(url, path, params=None, check=None):
    if not path.is_file():
        content = fetch(url, params)
        if check:
            check(content)
        temp = path.with_suffix('.partial')
        temp.write_bytes(content)
        temp.replace(path)
    return path.read_bytes()


def limit_polygons(gdf):
    gdf = gdf.copy()
    gdf.geometry = gdf.geometry.make_valid()
    while gdf.geom_type.isin(['MultiPolygon', 'GeometryCollection']).any():
        gdf = gdf.explode(ignore_index=True)
    gdf = gdf[gdf.geom_type.eq('Polygon') & (gdf.area > 0)].copy()
    gdf = gdf[sh.intersects(LIMITS, gdf.geometry.values)].copy()
    # Exclude boundary-only touches. Retain entire footprints at municipal edges.
    gdf = gdf[~sh.touches(LIMITS, gdf.geometry.values)].copy().reset_index(drop=True)
    if 'identifier' in gdf:
        suffix = gdf.groupby('identifier').cumcount()
        gdf['identifier'] += np.where(suffix > 0, '.' + suffix.astype(str), '')
    return gdf


def microsoft():
    west,south,east,north = sh.transform(LIMITS, wgs84, interleaved=False).bounds
    records = []
    for quad, part in PIECES.items():
        url = f'{MS}quadkey={quad}/part-{part}-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz'
        data = cached(url, RAW / f'{quad}.csv.gz', check=gzip.decompress)
        print('Microsoft', quad, hashlib.sha256(data).hexdigest(), flush=True)
        for idx, line in enumerate(gzip.decompress(data).splitlines(), 1):
            feat = json.loads(line)
            geom = feat['geometry']
            if geom['type'] == 'Polygon':
                xy = np.asarray(geom['coordinates'][0])
                if (xy[:,0].max()<west or xy[:,0].min()>east or
                    xy[:,1].min()>north or xy[:,1].max()<south):
                    continue
            h = feat['properties'].get('height')
            records.append((f'MS{quad}_{idx}', h if h and h>0 else np.nan,
                            sh.geometry.shape(geom)))
    ms = project(gpd.GeoDataFrame(records, columns=['identifier','height','geometry'],
                          geometry='geometry', crs=4326))
    ms = limit_polygons(ms)
    print('Microsoft polygons in city, positive heights', len(ms), ms.height.count(), flush=True)
    ms.to_parquet(OUT / 'ms.parquet', index=False)


def agio():
    params = dict(geometry=','.join(str(x) for x in LIMITS.bounds),
                  geometryType='esriGeometryEnvelope', inSR=EPSG, outSR=EPSG)
    count = json.loads(cached(AGIO, RAW/'agio26915_count.json',
                              {**params, 'returnCountOnly':'true','f':'json'},
                              check=lambda b:json.loads(b)['count']))['count']
    def page(offset):
        expected = min(500, count-offset)
        def check(b):
            if len(json.loads(b)['features']) != expected:
                raise ValueError(f'AGIO page at offset {offset} changed during download')
        data = cached(AGIO, RAW/f'agio26915_{offset}.geojson',
                      {**params, 'outFields':'objectid,source', 'orderByFields':'objectid',
                       'resultRecordCount':expected, 'resultOffset':offset, 'f':'geojson'}, check=check)
        return json.loads(data)['features']
    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(page, range(0,count,500)))
    table = gpd.GeoDataFrame.from_features([f for chunk in pages for f in chunk], crs=EPSG)
    assert len(table)==count and table['objectid'].is_unique
    table['identifier'] = 'AGIO'+table['objectid'].astype(str)
    table = limit_polygons(table)
    print('AGIO in envelope / intersecting city', count, len(table),
          table.source.value_counts().to_dict(), flush=True)
    table.to_parquet(OUT / 'agio.parquet', index=False)


def acquire():
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(f) for f in [microsoft, agio]]
        for job in jobs:
            job.result()


def overlaps(target, reference, same=False):
    """Indices, overlap as fraction of smaller feature, intersection over union."""
    i, j = reference.sindex.query(target.geometry, predicate='intersects')
    if same:
        i, j = i[i < j], j[i < j]
    inter = sh.area(sh.intersection(target.geometry.values[i], reference.geometry.values[j]))
    a = target.area.values[i]
    b = reference.area.values[j]
    return i, j, inter / np.minimum(a, b), inter / (a+b-inter)


def prune_duplicates(source, existing):
    # Preserve the larger outer shell of highly overlapping intralayer features.
    i, j, fraction, _ = overlaps(source,source,same=True)
    a = source.area.values
    keep = np.ones(len(source),dtype=bool)
    keep[np.where(a[i] < a[j],i,j)[fraction > .5]] = False
    if existing is not None:
        i, _, fraction, _ = overlaps(source,existing)
        keep[i[fraction >= .2]] = False
    return source.loc[keep].copy().reset_index(drop=True)


def footprints():
    osm = limit_polygons(gpd.read_parquet(OUT/'osmbuildings.parquet'))
    osm = osm[osm.building!='proposed'].copy().reset_index(drop=True)
    osm['identifier'] = osm.osm_id
    osm['type'] = osm.building
    osm['source'] = 'OSM'
    osm['osm_height'] = pd.to_numeric(osm.height, errors='coerce')
    ms = gpd.read_parquet(OUT/'ms.parquet')
    agio = gpd.read_parquet(OUT/'agio.parquet')
    ms['source'] = 'MS'
    agio['source_detail'] = agio.source
    agio['source'] = 'AGIO'
    out = prune_duplicates(osm, None)
    for data in (ms, agio):
        extra = prune_duplicates(data, out)
        out = gpd.GeoDataFrame(pd.concat([out, extra], ignore_index=True), crs=EPSG)

    # Assign the highest-IoU Microsoft height to matching features. Keep all raw values
    # in ms_height to permit external comparisons, including implausibly low estimates.
    i, j, _, iou = overlaps(out,ms)
    order = np.argsort(-iou,kind='stable')
    order = order[iou[order] >= .5]
    _, first = np.unique(i[order],return_index=True)
    i, j = i[order[first]], j[order[first]]
    out['ms_height'] = np.nan
    out['ms_id'] = pd.Series([None]*len(out),dtype='string')
    out.loc[i,'ms_height'] = ms.height.values[j]
    out.loc[i,'ms_id'] = ms.identifier.values[j]
    out['type'] = out['type'].fillna('yes')
    out = out[['identifier','source','source_detail','type','name','levels','roof_shape',
               'osm_height','ms_id','ms_height','geometry']].copy()
    assert out.geometry.is_valid.all() and (out.geom_type=='Polygon').all()
    assert out.identifier.is_unique and (out.area>0).all()
    print('Retained', len(out), out.source.value_counts().to_dict(), flush=True)
    return out


def assign(out, provisional):
    out['lidar_height'] = np.nan
    if not provisional:
        lidar_heights(out)
    out['height'] = np.nan
    out['height_source'] = pd.Series([None]*len(out), dtype='string')
    for col, name, minimum in [('ms_height','microsoft',1.8),
                               ('osm_height','osm',0),
                               ('lidar_height','lidar',1.8)]:
        use = out[col].ge(minimum)
        out.loc[use,'height'] = out.loc[use,col]
        out.loc[use,'height_source'] = name
    print('Heights',out.height.describe(),out.height_source.value_counts(dropna=False),flush=True)
    temp = OUT/'buildings.partial'
    out.to_parquet(temp,index=False)
    temp.replace(OUT/'buildings.parquet')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provisional', action='store_true', help='Use MS/OSM before DSM is ready')
    parser.add_argument('--fetch', action='store_true', help='Download and verify inputs only')
    args = parser.parse_args()
    if args.fetch or not all((OUT/f'{p}.parquet').exists() for p in ['ms','agio']):
        acquire()
    if not args.fetch:
        assign(footprints(),args.provisional)
