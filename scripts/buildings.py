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
import rasterio as rio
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
MS_HASHES = {
    '023113001': '17d108916981a74e5f3c3aec0c81d0950f472dcc0472d1fcc66302e734a81284',
    '023113010': '2224ee4f930eb9ab964e49837f2dda761c8db5255663cf19ecf86ffaffc9ec20',
}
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
        assert hashlib.sha256(data).hexdigest() == MS_HASHES[quad]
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
    if existing is not None:
        i, _, fraction, _ = overlaps(source,existing)
        source = source.drop(index=i[fraction >= .2]).reset_index(drop=True)
    # Preserve the larger outer shell of intralayer overlaps only if it survived
    # the cross-source merge. This avoids dropping nested polygons twice.
    i, j, fraction, _ = overlaps(source,source,same=True)
    a = source.area.values
    keep = np.ones(len(source),dtype=bool)
    keep[np.where(a[i] < a[j],i,j)[fraction > .5]] = False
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
    # For OSM parts of larger roofs, qualify a low-confidence fallback
    # only where MS covers at least 80% of the target and IoU is at least 20%.
    area = out.area.values[i]
    covered = iou*(area+ms.area.values[j])/((1+iou)*area)
    partial = (covered>=.8) & (iou>=.2) & (iou<.5)
    order = np.argsort(-iou,kind='stable')
    order = order[(iou[order]>=.5) | partial[order]]
    _, first = np.unique(i[order],return_index=True)
    matched = order[first]
    out['ms_partial'] = np.nan
    select = matched[partial[matched]]
    out.loc[i[select],'ms_partial'] = ms.height.values[j[select]]
    order = order[iou[order] >= .5]
    _, first = np.unique(i[order],return_index=True)
    i, j = i[order[first]], j[order[first]]
    out['ms_height'] = np.nan
    out['ms_id'] = pd.Series([None]*len(out),dtype='string')
    out.loc[i,'ms_height'] = ms.height.values[j]
    out.loc[i,'ms_id'] = ms.identifier.values[j]
    out['type'] = out['type'].fillna('yes')
    out = out[['identifier','source','source_detail','type','name','levels','roof_shape',
               'osm_height','ms_id','ms_height','ms_partial','geometry']].copy()
    assert out.geometry.is_valid.all() and (out.geom_type=='Polygon').all()
    assert out.identifier.is_unique and (out.area>0).all()
    print('Retained', len(out), out.source.value_counts().to_dict(), flush=True)
    return out


def lidar_pixels(footprints, transform):
    """Pixel centres within a 75 cm inset. Fall back to the footprint on tiny roofs."""
    inset = sh.buffer(footprints, -0.75, quad_segs=1, join_style='mitre')
    use_inset = sh.area(inset) >= 12
    core = np.where(use_inset, inset, footprints)
    sh.prepare(core)
    boxes = sh.bounds(core)
    left, top = transform.c, transform.f
    rows = []
    cols = []
    for polygon, (w, s, e, n) in zip(core, boxes):
        xx = np.arange(np.floor(w),np.ceil(e)) + .5
        yy = np.arange(np.floor(s),np.ceil(n)) + .5
        i, j = np.where(sh.contains_xy(polygon, xx[None,:], yy[:,None]))
        rows.append((top-yy[i]).astype('int32'))
        cols.append((xx[j]-left).astype('int32'))
    starts = np.cumsum([0] + [len(r) for r in rows])
    return np.concatenate(rows), np.concatenate(cols), starts


def sample_grid(path, pixels, transform, shape):
    """A block-row scan avoids retaining a citywide float raster in RAM."""
    y, x, _ = pixels
    order = np.argsort(y, kind='stable').astype('int32')
    vals = np.full(len(y), np.nan, dtype='float32')
    with rio.open(path) as src:
        assert src.crs.to_epsg() == EPSG and src.transform == transform and src.shape == shape
        sorted_rows = y[order]
        step = 256
        for row in range(0, src.height, step):
            a,b = np.searchsorted(sorted_rows,[row,row+step])
            if b==a:
                continue
            ix = order[a:b]
            window = ((row,min(row+step,src.height)),(int(x[ix].min()), int(x[ix].max())+1))
            strip = src.read(1, window=window, masked=True).filled(np.nan)
            vals[ix] = strip[y[ix]-row,x[ix]-window[1][0]]
    return vals


def sample_lidar(name, pixels, transform, shape):
    """Use the exact lidar tiles in the DSM manifest, dropping multi-return cells."""
    manifest = OUT/('dsm2015.json' if name=='lidar2015' else 'dsm.json')
    folder = Path('raw/ept' if name=='lidar2015' else 'raw/lidar')
    y, x, _ = pixels
    vals = np.full(len(y), np.nan, dtype='float32')
    tilecols = shape[1]//1000
    tile = (y//1000)*tilecols + (x//1000)
    order = np.argsort(tile,kind='stable').astype('int32')
    ordered = tile[order]
    for key, entry in json.loads(manifest.read_text())['tiles'].items():
        if name=='lidar' and entry['year']==2015:
            continue
        east, north = map(int,key.split('_'))
        r0 = int(transform.f)-north-1000
        c0 = east-int(transform.c)
        tile_id = (r0//1000)*tilecols + (c0//1000)
        start, stop = np.searchsorted(ordered,[tile_id,tile_id+1])
        if stop <= start:
            continue
        idx = order[start:stop]
        with np.load(folder/(key+'.npz')) as data:
            assert int(data['year']) == entry['year']
            hits = (y[idx]-r0, x[idx]-c0)
            single = ~data['multiple'][hits]
            vals[idx[single]] = data['dsm'][hits][single]
    return vals


def surface_stats(agl, starts, area, modern):
    """Flag low support and large vertical spread to reduce vegetation errors."""
    result = np.full((len(starts)-1,4),np.nan)
    counts = np.zeros(len(starts)-1,dtype=int)
    for k, (a,b) in enumerate(zip(starts[:-1],starts[1:])):
        values = agl[a:b]
        observed = values[np.isfinite(values)]
        counts[k] = len(observed)
        # Historical EPT may be sparse. Modern partial-tile overlap should
        # not supersede the historical estimate on a handful of edge cells.
        if not modern and len(observed)==3 and np.ptp(observed)<1 and observed.min()>=1.8:
            result[k] = np.percentile(observed,[25,50,75,90])
            continue
        if len(observed) < 4 or (modern and len(observed) < .3*(b-a)):
            continue
        elevated = observed[observed >= 1.5]
        if len(elevated) < 4 or len(elevated) < .5*len(observed):
            continue
        q25,q50,q75,q90 = np.percentile(elevated,[25,50,75,90])
        # Permit different roof sections on large complexes. Avoid elevated
        # tree returns on small footprints and spurious noise at any size.
        multi = area[k] >= 1500 and len(elevated)>=30
        if 1.8 <= q75 <= 55 and q75-q25 <= (12 if multi else 3.8):
            result[k] = [q25,q50,q75,q90]
    return result, counts


def lidar_heights(out):
    with rio.open(OUT/'dem.tif') as dem:
        transform = dem.transform
        shape = dem.shape
        assert dem.res == (1,1)
    pixels = lidar_pixels(out.geometry.values, transform)
    y,x,starts = pixels
    assert x.min() >= 0 and y.min() >= 0 and x.max()<shape[1] and y.max()<shape[0]
    print('Interior 1 m cells sampled',len(x),flush=True)
    ground = sample_grid(OUT/'dem.tif', pixels, transform, shape)
    assert np.isfinite(ground).all()
    for name,filename in [('lidar2015','dsm2015.tif'), ('lidar','dsm.tif')]:
        if not (OUT/filename).exists():
            continue
        agl = sample_lidar(name, pixels, transform, shape) - ground
        stats, counts = surface_stats(agl, starts, out.area.values, name=='lidar')
        out[name+'_height'] = stats[:,2]
        out[name+'_cells'] = counts
        for k,q in enumerate(['p25','p50','p75','p90']):
            out[name+'_'+q] = stats[:,k]
        print(name,'valid height',np.isfinite(stats[:,2]).sum(),flush=True)


def assign(out, provisional):
    for name in ['lidar2015','lidar']:
        out[name+'_height'] = np.nan
    if not provisional:
        assert (OUT/'dsm2015.tif').exists() or (OUT/'dsm.tif').exists()
        lidar_heights(out)
    out['level_estimate'] = pd.to_numeric(out.levels,errors='coerce')*3.0
    out['sparse_height'] = np.nan
    if 'lidar2015_cells' in out.columns:
        sparse = out.lidar2015_cells.eq(3)
        out.loc[sparse,'sparse_height'] = out.loc[sparse,'lidar2015_height']
        out.loc[sparse,'lidar2015_height'] = np.nan
    out['height'] = np.nan
    out['height_source'] = pd.Series([None]*len(out), dtype='string')
    for col, name, minimum in [('ms_partial','microsoft_partial',1.8),
                               ('sparse_height','lidar2015_sparse',1.8),
                               ('level_estimate','levels',1.8),
                               ('ms_height','microsoft',1.8),
                               ('lidar2015_height','lidar2015',1.8),
                               ('osm_height','osm',0),
                               ('lidar_height','lidar',1.8)]:
        use = out[col].ge(minimum)
        out.loc[use,'height'] = out.loc[use,col]
        out.loc[use,'height_source'] = name
    for q in ['p25','p50','p75','p90']:
        out[q] = np.nan
        for name in ['lidar2015','lidar']:
            if name+'_'+q in out.columns:
                use = out.height_source.eq(name)
                out.loc[use,q] = out.loc[use,name+'_'+q]
    assert out.height.isna().equals(out.height_source.isna())
    assert np.isfinite(out.height.dropna()).all() and out.height.dropna().gt(0).all()
    print('Heights',out.height.describe(),out.height_source.value_counts(dropna=False),flush=True)
    temp = OUT/'buildings.partial'
    out.to_parquet(temp,index=False)
    temp.replace(OUT/'buildings.parquet')
    return out


def coverage(out):
    """Coverage means overlap. Report stringent overlap ratios separately."""
    report = {
        'total':len(out),
        'source':out.source.value_counts().to_dict(),
        'heights':out.height_source.fillna('unknown').value_counts().to_dict(),
        'area_m2':round(out.area.sum(),2),
        'reference':{}
    }
    i,j,frac,iou = overlaps(out,out,same=True)
    report['intersections_positive_area'] = int((frac > 0).sum())
    report['maximum_remaining_overlap_fraction'] = float(np.max(frac,initial=0))
    for key in ['osmbuildings','ms','agio']:
        ref = gpd.read_parquet(OUT / (key+'.parquet'))
        if key == 'osmbuildings':
            ref = limit_polygons(ref[ref.building!='proposed'])
        i,j,frac,iou = overlaps(ref,out)
        d = dict(polygons=len(ref), positive_overlap=int(len(np.unique(i[frac>0]))),
                 intersection_at_least_20pct_of_smaller=int(len(np.unique(i[frac>=.2]))),
                 iou_at_least_50pct=int(len(np.unique(i[iou>=.5]))),
                 iou_at_least_80pct=int(len(np.unique(i[iou>=.8]))),
                 overlapping_height_available=int(len(np.unique(i[(frac>=.2) & out.height.notna().values[j]]))))
        report['reference'][key] = d
    print(report, flush=True)
    Path('reports').mkdir(exist_ok=True)
    Path('reports/footprints.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provisional', action='store_true', help='Use MS/OSM before DSM is ready')
    parser.add_argument('--fetch', action='store_true', help='Download and verify inputs only')
    args = parser.parse_args()
    if args.fetch or not all((OUT/f'{p}.parquet').exists() for p in ['ms','agio']):
        acquire()
    if not args.fetch:
        coverage(assign(footprints(),args.provisional))
