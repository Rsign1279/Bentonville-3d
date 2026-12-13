"""Download the Arkansas 0.5 metre DEM, aggregate to 1 m and mosaic, EPSG:26915.

The working grid is the city envelope plus at least 200 metres on all sides,
snapped out to integer kilometres. Cache validated Float32 blocks for resumption.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import shutil
import time

import numpy as np
import pyproj
import rasterio as rio
from rasterio.transform import from_origin
from rasterio.windows import Window
import requests
import shapely

URL = ('https://gis.arkansas.gov/arcgis/rest/services/ImageServices/'
       'DEM_HALF_METER_2026/ImageServer/exportImage')
CACHE = Path('raw/elevation')
OUTPUT = Path('derived/dem.tif')


def geometry():
    geom = shapely.from_geojson(Path('raw/limits.geojson').read_text())
    reproject = pyproj.Transformer.from_crs(4326, 26915, always_xy=True)
    return shapely.transform(geom, reproject.transform, interleaved=False)


def grid():
    x0, y0, x1, y1 = geometry().buffer(200).bounds
    return (int(x0 // 1000) * 1000, int(y0 // 1000) * 1000,
            int(np.ceil(x1 / 1000)) * 1000, int(np.ceil(y1 / 1000)) * 1000)


def fetch(bounds):
    x, y, right, top = bounds
    w, h = right - x, top - y
    target = CACHE / ('-'.join(map(str, bounds)) + '.npy')
    if not target.exists():
        for attempt in range(6):
            try:
                url = (f'{URL}?bbox={x},{y},{right},{top}&bboxSR=26915&imageSR=26915'
                       f'&size={w},{h}&interpolation=RSP_BilinearInterpolation&format=tiff&pixelType=F32&f=image')
                response = requests.get(url, timeout=90)
                response.raise_for_status()
                with rio.MemoryFile(response.content) as mem, mem.open() as src:
                    assert src.crs.to_epsg() == 26915 and tuple(src.bounds) == bounds
                    z = src.read(1)
                    assert z.shape == (h, w) and z.min() > 150 and z.max() < 650, (z.min(), z.max())
                    output = z
                tmp = target.with_suffix('.part')
                with tmp.open('wb') as f:
                    np.save(f, output)
                tmp.replace(target)
                break
            except Exception as exc:
                print('Retry', bounds, exc, flush=True)
                if attempt == 5:
                    raise
                time.sleep(2 ** attempt)
    return target, bounds


def build():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.parent.mkdir(exist_ok=True)
    retained = shutil.disk_usage('.')
    if retained.free < 4_200_000_000 or retained.used / retained.total > .7:
        raise RuntimeError('Insufficient storage headroom for elevation')
    west, south, east, north = grid()
    size = 1000
    tiles = [(x, y, min(x + size, east), min(y + size, north))
             for x in range(west, east, size) for y in range(south, north, size)]
    print('DEM', grid(), len(tiles), 'blocks', flush=True)
    tmp = OUTPUT.with_suffix('.part')
    zmin, zmax = np.inf, -np.inf
    with rio.open(tmp, 'w', driver='GTiff', crs='EPSG:26915', dtype='float32',
                  transform=from_origin(west, north, 1, 1), width=east-west, height=north-south,
                  tiled=True, blockxsize=256, blockysize=256, count=1,
                  compress='deflate', predictor=3, zlevel=2) as dst, ThreadPoolExecutor(6) as pool:
        for i, task in enumerate(as_completed(pool.submit(fetch, t) for t in tiles), 1):
            target, (x, y, x1, y1) = task.result()
            data = np.load(target)
            assert data.shape == (y1-y, x1-x) and data.min() > 150 and data.max() < 650
            dst.write(data, 1, window=Window(x-west, north-y1, x1-x, y1-y))
            zmin, zmax = min(zmin, data.min()), max(zmax, data.max())
            print(i, '/', len(tiles), x, y, round(data.min(), 2), round(data.max(), 2), flush=True)
        dst.update_tags(source=URL, operation='1 m bilinear sample of 0.5 m DEM', units='metres')
    with rio.open(tmp) as src:
        assert src.bounds == (west, south, east, north)
        assert src.crs.to_epsg() == 26915
        for _, win in src.block_windows():
            z = src.read(1, window=win)
            assert z.min() >= zmin and z.max() <= zmax
    tmp.replace(OUTPUT)
    print('PASS', OUTPUT, grid(), float(zmin), float(zmax), flush=True)


if __name__ == '__main__':
    build()
