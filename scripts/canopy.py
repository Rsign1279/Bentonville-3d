"""Extract WRI and Meta's airborne LiDAR/GEDI-trained canopy model via COG windows."""
import shutil
import time
from pathlib import Path
import requests
import rasterio as rio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
import numpy as np

from limits import limits

ROOT='https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/'
TILES={'023113001':690207670,'023113010':777685855}


def fetch(key):
    fn = Path(f'raw/chm-{key}.tif')
    if fn.exists() and fn.stat().st_size == TILES[key]:
        return fn
    assert shutil.disk_usage('.').free > 10e9
    # Download via resumable byte ranges since some proxies limit object size.
    temp=fn.with_suffix('.part')
    while True:
        start = temp.stat().st_size if temp.exists() else 0
        if start==TILES[key]:
            break
        stop = min(start+32*1024**2,TILES[key])-1
        for i in range(5):
            try:
                r=requests.get(ROOT+key+'.tif',headers={'Range':f'bytes={start}-{stop}'},timeout=90)
                r.raise_for_status()
                assert r.status_code==206 and len(r.content)==stop-start+1
                with open(temp,'ab') as stream:
                    stream.write(r.content)
                print(key,stop,flush=True)
                break
            except Exception:
                if i==4: raise
                time.sleep(2**i)
    temp.replace(fn)
    return fn


def build():
    west,south,east,north = limits().bounds
    x0,y1 = int(west//1000)*1000,int(np.ceil(north/1000))*1000
    transform = from_origin(x0,y1,2,2)
    data=np.zeros((int(np.ceil((y1-south)/2)),int(np.ceil((east-x0)/2))),'uint8')
    for key in TILES:
        with rio.open(fetch(key)) as src:
            print(src.profile, src.bounds)
            reproject(rio.band(src,1),data,dst_crs=26915,dst_transform=transform,
                      resampling=Resampling.max, init_dest_nodata=False, dst_nodata=0)
    print(np.percentile(data,[0,10,30,50,70,90,99,100]))
    assert np.count_nonzero((data>=5)&(data<50))>2000000
    with rio.open('derived/chm.tif','w',driver='GTiff',width=data.shape[1],height=data.shape[0],
                  transform=transform,crs=26915,dtype='uint8',count=1,tiled=True,compress='deflate') as dst:
        dst.write(data,1)


if __name__=='__main__':
    build()
