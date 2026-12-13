"""Acquire independent USGS/USDA orthoimage references for the named viewpoints."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
import hashlib
import json
import os
import re
import time

import numpy as np
from PIL import Image
import requests

SERVICE = "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer"
CATALOG = (SERVICE + "/query?geometry=380500,4012800,396800,4033700"
           "&geometryType=esriGeometryEnvelope&inSR=26915&spatialRel=esriSpatialRelIntersects&outFields=*&returnGeometry=false&f=json")
CACHE = Path("derived/references")


def obtain(path, url, validate):
    if path.is_file():
        data = path.read_bytes()
        validate(data)
        return data
    for i in range(6):
        try:
            response = requests.get(url, timeout=(10, 90))
            response.raise_for_status()
            data = response.content
            validate(data)
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            os.replace(tmp, path)
            return data
        except (requests.RequestException, OSError, ValueError) as e:
            if i == 5:
                raise
            delay = 2 ** i
            if isinstance(e, requests.HTTPError) and e.response.status_code == 429:
                delay = max(delay, int(e.response.headers.get("Retry-After", "30")))
            print("Retry", path.name, type(e).__name__, flush=True)
            time.sleep(delay)


def validate_catalog(data):
    if not json.loads(data).get("features"):
        raise ValueError("Empty imagery catalog")


def validate_jpg(data):
    with Image.open(BytesIO(data)) as im:
        if im.size != (1024, 1024) or im.mode != "RGB" or im.format != "JPEG":
            raise ValueError("Expected a 1024 px RGB JPEG")
        if np.asarray(im).std() < 3:
            raise ValueError("Blank orthophoto")


def fetch(site):
    stem = site["id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", stem):
        raise ValueError(stem)
    x, y = (16 * round(site[k] / 16) for k in ("x", "y"))
    bbox = [round(v, 4) for v in (x - 256, y - 256, x + 256, y + 256)]
    url = (SERVICE + "/exportImage?bbox=" + ",".join(map(str, bbox)) +
           "&bboxSR=26915&imageSR=26915&size=1024,1024&format=jpg&f=image")
    raw = Path("raw/naip") / (hashlib.sha256(url.encode()).hexdigest() + ".jpg")
    data = obtain(raw, url, validate_jpg)
    target = CACHE / f"{stem}.jpg"
    target.write_bytes(data)
    print(f"{stem}: {len(data)} bytes", flush=True)
    return dict(id=stem, url=url, bounds=bbox, crs=26915, gsd=0.50,
                sha256=hashlib.sha256(data).hexdigest())


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    Path("raw/naip").mkdir(exist_ok=True)
    landmarks = json.loads(Path("derived/landmarks.json").read_text())
    assert len(set(site["id"] for site in landmarks)) == len(landmarks)
    with ThreadPoolExecutor(4) as pool:
        catalog = pool.submit(obtain, Path("raw/naip_sites.json"), CATALOG, validate_catalog)
        jobs = [pool.submit(fetch, site) for site in landmarks]
        refs = [f.result() for f in as_completed(jobs)]
        inventory = [x["attributes"] for x in json.loads(catalog.result())["features"]]
    print(sorted(set(str((x["agency"], x["Year"], x["resolution_value"], x["resolution_units"]))
                     for x in inventory)))
    (CACHE / "index.json").write_text(json.dumps(sorted(refs, key=lambda r:r['id']), indent=2)+"\n")


if __name__ == "__main__":
    main()
