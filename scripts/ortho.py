"""Build the Bentonville orthophoto mosaic from Arkansas GIS Office ADOP 2023."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from io import BytesIO
import hashlib
import json
import math
import os
import shutil
import time

import geopandas as gpd
import numpy as np
from PIL import Image
import requests
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window
from shapely import box, union_all

ENDPOINT = "https://gis.arkansas.gov/arcgis/rest/services/ImageServices/IMAGERY_9IN_2023/ImageServer"
CACHE = Path("raw/ADOP2023")
OUT = Path("derived/ortho.tif")
SR = 26915
SIDE = 1280   # metres
N = 4000      # samples per side
GSD = SIDE / N
BUFFER = 250


def decode(data, n):
    with Image.open(BytesIO(data)) as im:
        if im.format != "JPEG" or im.size != (n, n) or im.mode != "RGB":
            raise ValueError("Unexpected tile format")
        a = np.asarray(im)
        if a[::8, ::8].std() < 3:
            raise ValueError("Blank tile")
        return a


def fetch(tile):
    x, y, side, n = tile
    target = CACHE / f"{SR}_{x}_{y}_{side}_{n}.jpg"
    if target.exists():
        decode(target.read_bytes(), n)
        return [target]
    url = (f"{ENDPOINT}/exportImage?bbox={x},{y},{x+side},{y+side}"
           f"&bboxSR={SR}&imageSR={SR}&size={n},{n}&format=jpg&compressionQuality=94&f=image")
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=(10, 60))
            r.raise_for_status()
            decode(r.content, n)
            p = target.with_suffix(".part")
            p.write_bytes(r.content)
            os.replace(p, target)
            return [target]
        except (OSError, ValueError, requests.RequestException) as ex:
            print(f"Retry {x} {y} ({side} m), {type(ex).__name__}", flush=True)
            if attempt == 2 and n <= 1000:
                raise
            time.sleep(2 ** attempt)
    # Split the same area on the same sample grid when large exports fail.
    half = side // 2
    return [path for dx in (0, half) for dy in (0, half)
            for path in fetch((x + dx, y + dy, half, n // 2))]


def main():
    if shutil.disk_usage(".").free < 5_000_000_000:
        raise RuntimeError("Insufficient space to reserve 4 GB with 20% free")
    city = gpd.read_file("raw/limits.geojson").to_crs(SR).make_valid().union_all()
    padded = city.buffer(BUFFER)
    x0, y0, x1, y1 = padded.bounds
    # Stable UTM grid origin for incremental downloads when boundaries change.
    left = 380678 + SIDE * math.floor((x0 - 380678) / SIDE)
    bottom = 4012921 + SIDE * math.floor((y0 - 4012921) / SIDE)
    rows, cols = math.ceil((y1 - bottom) / SIDE), math.ceil((x1 - left) / SIDE)
    top = bottom + rows * SIDE
    jobs = [(x, y, SIDE, N)
            for x in range(left, left + cols * SIDE, SIDE)
            for y in range(bottom, top, SIDE)
            if padded.intersects(box(x, y, x + SIDE, y + SIDE))]
    jobs.sort(key=lambda t: math.hypot(t[0] + SIDE/2 - 392000, t[1] + SIDE/2 - 4025000))
    CACHE.mkdir(exist_ok=True, parents=True)
    OUT.parent.mkdir(exist_ok=True, parents=True)
    files = []
    with ThreadPoolExecutor(4) as pool:
        results = [pool.submit(fetch, job) for job in jobs]
        for i, f in enumerate(as_completed(results), 1):
            files.extend(f.result())
            print(f"ADOP {i}/{len(jobs)}", flush=True)
    footprints = []
    checksums = {}
    tmp = OUT.with_suffix(".part.tif")
    with rasterio.Env(GDAL_CACHEMAX=128_000_000):
        with rasterio.open(tmp, "w", driver="GTiff", crs=f"EPSG:{SR}",
                           transform=from_origin(left, top, GSD, GSD), dtype="uint8",
                           count=3, width=cols*N, height=rows*N, tiled=True,
                           blockxsize=512, blockysize=512, compress="JPEG", jpeg_quality=97,
                           photometric="YCBCR", sparse_ok=True, BIGTIFF="YES") as dst:
            dst.update_tags(source="Arkansas GIS Office – ADOP 2023, 9-inch orthophotography",
                            url=ENDPOINT, interpolation="ImageServer default")
            for path in sorted(files, key=lambda p: (-int(p.stem.split('_')[2]), p.name)):
                _, x, y, side, n = map(int, path.stem.split('_'))
                data = path.read_bytes()
                checksums[path.name] = hashlib.sha256(data).hexdigest()
                footprints.append(box(x, y, x+side, y+side))
                rgb = decode(data, n)
                w = Window(round((x-left)/GSD), round((top-y-side)/GSD), n, n)
                dst.write(rgb.transpose(2, 0, 1), window=w)
    area_missing = padded.difference(union_all(footprints)).area
    assert area_missing < 1e-6
    with rasterio.open(tmp) as mosaic:
        assert mosaic.crs.to_epsg() == SR and mosaic.count == 3
        for x, y, side, _ in jobs:
            row, col = mosaic.index(x + side/2, y + side/2)
            sample = mosaic.read(window=Window(col-64, row-64, 128, 128))
            assert sample.std() > 1
        report = dict(crs=SR, bounds=list(mosaic.bounds), size=[mosaic.width,mosaic.height],
                      gsd=GSD, buffer=BUFFER, missing_m2=area_missing, tiles=len(files),
                      bytes=tmp.stat().st_size, source=ENDPOINT)
    print(report)
    os.replace(tmp, OUT)
    (OUT.parent / "ortho.json").write_text(json.dumps(dict(**report,sha256=checksums),indent=2)+"\n")


if __name__ == "__main__":
    main()
