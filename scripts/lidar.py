"""Reduce USGS 3DEP LAZ point clouds to 1 m DSM and return statistics."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import hashlib
import shutil
import time

import laspy
import numpy as np
import requests
import shapely

from elevation import geometry, grid

INDEX = ('https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/LPC/Projects/'
         'AR_Western_B24/AR_Western_1_B24/0_file_download_links.txt')
CACHE = Path('raw/lidar')


def sources(verify_index=False):
    folder = Path('raw/lidar-index.txt')
    if verify_index and not folder.exists():
        r = requests.get(INDEX, timeout=90)
        r.raise_for_status()
        folder.write_bytes(r.content)
    urls = set(folder.read_text().splitlines()) if verify_index else None
    area = geometry().buffer(20)
    x0, y0, x1, y1 = grid()
    tiles = []
    for x in range(x0, x1, 1000):
        for y in range(y0, y1, 1000):
            if area.intersects(shapely.box(x, y, x+1000, y+1000)):
                code = f'15SUA{(x-300000)//100:03d}{(y-4000000)//100:03d}'
                url = ('https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/'
                       'Projects/AR_Western_B24/AR_Western_1_B24/LAZ/'
                       f'USGS_LPC_AR_Western_B24_{code}.laz')
                if verify_index and url not in urls:
                    raise ValueError(f'{url} absent from the USGS published index')
                tiles.append((x, y, url))
    return sorted(tiles, key=lambda t: (t[0]-391500)**2+(t[1]-4025600)**2)


def download(url, target):
    for attempt in range(7):
        try:
            r = requests.get(url, timeout=90, stream=True)
            if r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After', 5)))
            r.raise_for_status()
            tmp = target.with_suffix('.part')
            with tmp.open('wb') as f:
                for c in r.iter_content(512 * 1024):
                    f.write(c)
            assert tmp.stat().st_size == int(r.headers.get('Content-Length', tmp.stat().st_size))
            tmp.replace(target)
            return
        except Exception as exc:
            print('retry', target, exc, flush=True)
            if attempt == 6:
                raise
            time.sleep(2 ** attempt)


def fetch(t):
    x, y, url = t
    name = CACHE / f'{x}_{y}.laz'
    if not name.exists():
        download(url, name)
    return name


def reduce_tile(file):
    """Read point records in chunks. Keep observed maxima and multi-return flags."""
    from datetime import datetime, timedelta
    x, y = map(int, file.stem.split('_'))
    target = file.with_suffix('.npz')
    if target.exists():
        return target
    highest = np.zeros(1000000, 'int32')
    multiple = np.zeros(1000000, 'bool')
    first = np.inf
    last = -np.inf
    n = 0
    with laspy.open(file, laz_backend=laspy.LazBackend.Lazrs) as f:
        assert np.allclose(f.header.scales, .01) and not f.header.offsets.any()
        assert 'NAVD88' in f.header.parse_crs().to_wkt()
        for p in f.chunk_iterator(1_000_000):
            c = np.asarray(p.classification)
            col = p.X // 100 - x
            row = y + 999 - p.Y // 100
            valid = ((c != 7) & (c != 18) & ~np.asarray(p.withheld, bool)
                     & (col >= 0) & (col < 1000) & (row >= 0) & (row < 1000)
                     & (p.Z > 25000) & (p.Z < 52000))
            idx = row[valid]*1000 + col[valid]
            np.maximum.at(highest, idx, p.Z[valid])
            multiple[idx[np.asarray(p.number_of_returns)[valid] > 1]] = True
            n += len(p)
            first = min(first, p.gps_time.min())
            last = max(last, p.gps_time.max())
        assert n == f.header.point_count and highest.any()
    # GPS standard minus 10^9 seconds, leap-second count for the 2024–25 survey.
    epoch = datetime(1980, 1, 6) + timedelta(seconds=1_000_000_000-18)
    start = (epoch + timedelta(seconds=float(first))).date()
    end = (epoch + timedelta(seconds=float(last))).date()
    dsm = highest.reshape(1000, 1000).astype('float32') * .01
    dsm[dsm == 0] = np.nan
    tmp = target.with_suffix('.working')
    with tmp.open('wb') as f:
        np.savez_compressed(f, dsm=dsm, multiple=multiple.reshape(dsm.shape),
                            year=start.year, start=start.isoformat(), end=end.isoformat(), points=n,
                            sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    tmp.replace(target)
    print('Reduced', file, n, start, end, np.isfinite(dsm).sum(), flush=True)
    return target


def current():
    for file in sorted(CACHE.glob('*.laz')):
        reduce_tile(file)


def mosaic(historical=False):
    import json
    import rasterio as rio
    from rasterio.windows import Window
    from rasterio.features import geometry_mask
    from rasterio.transform import from_origin

    result = Path('derived/dsm2015.tif' if historical else 'derived/dsm.tif')
    temp = result.with_suffix('.work')
    manifest = {}
    west, south, east, north = grid()
    city = geometry()
    ncity = nobs = nmodern = 0
    with rio.open(temp, 'w', driver='GTiff', crs='EPSG:26915', dtype='float32',
                  transform=from_origin(west, north, 1, 1), width=east-west, height=north-south,
                  tiled=True, blockxsize=256, blockysize=256, count=1,
                  compress='deflate', predictor=3, zlevel=2, nodata=np.nan) as dst:
        for x, y, url in sources():
            title = f'{x}_{y}'
            path = CACHE / f'{title}.npz'
            if historical or not path.exists():
                path = Path('raw/ept') / f'{title}.npz'
            if not path.exists():
                raise FileNotFoundError(f'{path} missing, run scripts/ept.py first')
            with np.load(path) as data:
                z = data['dsm']
                year = int(data['year'])
                assert z.shape == (1000,1000) and np.isfinite(z).any()
                center = geometry_mask([city], z.shape, from_origin(x,y+1000,1,1), invert=True)
                observed = int((center & np.isfinite(z)).sum())
                pixels = int(center.sum())
                ncity += pixels
                nobs += observed
                entry = dict(year=year, pixels=pixels, observed=observed)
                if year != 2015:
                    entry.update(url=url, start=str(data['start']), end=str(data['end']),
                                 points=int(data['points']), sha256=str(data['sha256']))
                    nmodern += observed
                manifest[title] = entry
            dst.write(z, 1, window=Window(x-west, north-y-1000, 1000, 1000))
    meta = dict(tiles=manifest, city_pixels=ncity, observed=nobs, modern=nmodern)
    result.with_suffix('.json').write_text(json.dumps(meta, indent=2, sort_keys=True)+'\n')
    with rio.open(temp) as src:
        assert np.isnan(src.nodata) and src.bounds == (west, south, east, north)
        assert src.crs.to_epsg() == 26915
        assert np.isnan(src.read(1, window=Window(0, 0, 32, 32))).all()
    temp.replace(result)
    print('PASS', result, len(manifest), 'tiles', ncity, 'city pixels', nobs, 'observed', nmodern,
          'modern valid', flush=True)


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['historical', 'assemble', 'reduce', 'download'], default='assemble')
    parser.add_argument('--selection', type=Path,
                        help='JSON manifest whose tiles with year > 2015 should be downloaded')
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True, parents=True)
    if args.mode == 'download':
        chosen = sources(verify_index=not args.selection)
        if args.selection:
            items = json.loads(args.selection.read_text())['tiles']
            chosen = [t for t in chosen if items[f'{t[0]}_{t[1]}']['year'] > 2015]
            for x, y, url in chosen:
                assert url == items[f'{x}_{y}']['url']
        if .8 * shutil.disk_usage('.').free < (len(chosen)*80e6+1e9):
            raise RuntimeError('Insufficient disk space for requested lidar tiles')
        with ThreadPoolExecutor(args.workers) as pool:
            for f in as_completed(pool.submit(fetch, t) for t in chosen):
                name = f.result()
                if args.selection:
                    digest = hashlib.sha256(name.read_bytes()).hexdigest()
                    if digest != items[name.stem]['sha256']:
                        raise ValueError(f'Changed source file {name}, inspect before rebuilding')
                reduced = reduce_tile(name)
                print('Verified', reduced, flush=True)
    elif args.mode in ['assemble', 'reduce']:
        current()
    if args.mode in ['historical', 'assemble']:
        mosaic(historical=args.mode == 'historical')


if __name__ == '__main__':
    main()
