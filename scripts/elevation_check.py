"""Compare a state DEM block against USGS 3DEP original product resolution."""
import time

import numpy as np
import rasterio as rio
from rasterio.windows import Window
import requests

URL = ('https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/OPR/Projects/'
       'AR_Western_B24/AR_Western_1_B24/TIFF/USGS_OPR_AR_Western_B24_15SUA910250.tif')


def check():
    for attempt in range(6):
        try:
            r = requests.get(URL, timeout=90)
            r.raise_for_status()
            break
        except requests.RequestException:
            if attempt == 5:
                raise
            time.sleep(2**attempt)
    with rio.MemoryFile(r.content) as mem, mem.open() as src:
        assert src.bounds == (391000, 4025000, 392000, 4026000)
        assert 'NAVD88' in src.crs.to_wkt()
        z = src.read(1).reshape(1000, 2, 1000, 2).mean((1, 3))
    with rio.open('derived/dem.tif') as dst:
        x, _, _, y = map(int, dst.bounds)
        state = dst.read(1, window=Window(391000-x, y-4026000, 1000, 1000))
    delta = np.abs(z-state)
    print('USGS/state absolute differences in metres, p50 p95 max', np.percentile(delta, [50,95,100]))
    assert np.nanmax(delta) < 0.25 and np.isfinite(delta).all()


if __name__ == '__main__':
    check()
