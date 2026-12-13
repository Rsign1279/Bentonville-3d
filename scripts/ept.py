"""Build a citywide, decimated 2015 lidar DSM using the AWS Open Data EPT."""
import argparse
import collections
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import threading
import time

import laspy
import numpy as np
import pyproj
import requests
import shapely

from elevation import geometry, grid

ROOT = 'https://usgs-lidar-public.s3.amazonaws.com/USGS_LPC_AR_Benton_Co_2015_LAS_2017/'
CACHE = Path('raw/ept')
DEPTH = 8
thread = threading.local()


def request(path):
    if not hasattr(thread, 'session'):
        thread.session = requests.Session()
    for attempt in range(10):
        r = None
        try:
            r = thread.session.get(ROOT+path, timeout=45)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            print('retry', path, e, flush=True)
            if attempt == 9:
                raise
            time.sleep(int(r.headers.get('Retry-After', min(30, 2 ** attempt)))
                       if r is not None else min(30, 2 ** attempt))


def hierarchy(key):
    return request(f'ept-hierarchy/{key}.json').json()


def keys(pool):
    manifest = request('ept.json').json()
    assert manifest['srs']['horizontal'] == '3857'
    x0, y0, z0, x1, y1, z1 = manifest['bounds']
    footprint = shapely.transform(geometry().buffer(20),
                                  pyproj.Transformer.from_crs(26915, 3857, always_xy=True).transform,
                                  interleaved=False)
    shapely.prepare(footprint)
    frontier = ['0-0-0-0']
    nodes = {}
    while frontier:
        chunks = pool.map(hierarchy, frontier)
        frontier = []
        for chunk in chunks:
            for k, v in chunk.items():
                d, x, y, z = map(int, k.split('-'))
                if d > DEPTH:
                    continue
                step = (x1-x0) / (1 << d)
                if z0+z*step > 520 or z0+(z+1)*step < 250:
                    continue
                tile = shapely.box(x0+x*step, y0+y*step, x0+(x+1)*step, y0+(y+1)*step)
                if footprint.intersects(tile):
                    if v == -1:
                        frontier.append(k)
                    else:
                        nodes[k] = v
    print(collections.Counter(k.split('-')[0] for k in nodes), sum(nodes.values()), 'points', flush=True)
    return nodes


def fetch(key):
    target = CACHE / f'{key}.laz'
    if not target.exists():
        payload = request(f'ept-data/{key}.laz').content
        assert payload[:4] == b'LASF'
        tmp = target.with_suffix('.part')
        tmp.write_bytes(payload)
        tmp.replace(target)
    return target


def sample(key, bounds, n):
    target = fetch(key)
    west, south, east, north = bounds
    f = laspy.read(target, laz_backend=laspy.LazBackend.Lazrs)
    assert f.header.point_count == n
    x, y = thread.to_utm.transform(np.asarray(f.x), np.asarray(f.y))
    z = np.asarray(f.z)
    c = np.asarray(f.classification)
    valid = ((z>250) & (z<520) & (x>=west) & (x<east) & (y>=south) & (y<north)
             & (c != 7) & (c != 18) & ~np.asarray(f.withheld, bool))
    idx = ((north-1 - y[valid].astype('int32')) * (east-west) + x[valid].astype('int32') - west)
    return idx, np.rint(z[valid]*100).astype('uint16'), np.asarray(f.number_of_returns)[valid] > 1


def worker():
    thread.to_utm = pyproj.Transformer.from_crs(3857, 26915, always_xy=True)


def build(selection=None):
    from lidar import sources
    CACHE.mkdir(exist_ok=True, parents=True)
    assert shutil.disk_usage('.').free > 5e9
    west, south, east, north = bounds = grid()
    shape = (north-south, east-west)
    dsm = np.zeros(shape, 'uint16')
    multiple = np.zeros(shape, 'bool')
    total = 0
    with ThreadPoolExecutor(7, initializer=worker) as pool:
        nodes = json.loads(selection.read_text()) if selection else keys(pool)
        (CACHE / 'nodes.json').write_text(json.dumps(nodes, sort_keys=True) + '\n')
        # Keep only a bounded set of downloaded chunks resident.
        names = list(nodes)
        for start in range(0, len(names), 50):
            batch = names[start:start+50]
            for idx, z, mult in pool.map(lambda k: sample(k, bounds, nodes[k]), batch):
                np.maximum.at(dsm.ravel(), idx, z)
                multiple.ravel()[idx[mult]] = True
                total += len(idx)
            print('sampled', start+len(batch), '/', len(nodes), total, flush=True)
    for x, y, url in sources():
        region = np.s_[north-y-1000:north-y, x-west:x-west+1000]
        arr = dsm[region].astype('float32') * 0.01
        arr[arr == 0] = np.nan
        target = CACHE / f'{x}_{y}.npz'
        tmp = target.with_suffix('.part')
        with tmp.open('wb') as f:
            np.savez_compressed(f, dsm=arr, multiple=multiple[region], year=2015)
        tmp.replace(target)
    print('PASS', len(nodes), 'EPT nodes', int(total), 'returns in bounding rectangle', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, help='Optional JSON map of EPT keys to point counts')
    build(parser.parse_args().selection)
