"""Download USDA FPAC NAIP illustration windows and optional 2025 city mosaic."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse,hashlib,io,json,shutil,time
from pathlib import Path

import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.windows import Window,from_bounds
import requests

SERVICE='https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer'
CACHE=Path('raw/naip2025')
OUT=Path('derived')
N=3328
RES=.6
RULE=json.dumps({'where':"year_ts=2025 AND ST='AR'"})
AREAS={'clarendon':(389670,4019328,390330,4019844),'community':(389400,4020750,390600,4021950)}


def fetch(method,params,ext):
    url=requests.Request('GET',SERVICE+'/'+method,params=params).prepare().url
    path=CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.'+ext)
    if not path.exists():
        for n in range(5):
            try:
                r=requests.get(url,timeout=(12,90))
                r.raise_for_status()
                if ext=='json':assert 'features' in r.json()
                elif ext=='jpg':
                    with Image.open(io.BytesIO(r.content)) as im:
                        assert im.size==(N,N) and im.mode=='RGB'
                        im.verify()
                else:assert r.content[:2] in [b'II',b'MM']
                path.write_bytes(r.content)
                break
            except (AssertionError,requests.RequestException,ValueError,OSError):
                if n==4:raise
                time.sleep(2**n)
    return path,dict(url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size)


def request(bbox,w,h,fmt):
    params=dict(bbox=','.join(map(str,bbox)),bboxSR=26915,imageSR=26915,size=f'{w},{h}',
                format=fmt,bandIds='0,1,2',interpolation='RSP_BilinearInterpolation',f='image')
    if fmt=='jpg':params.update(compressionQuality=92,mosaicRule=RULE)
    return fetch('exportImage',params,fmt)


def tile(i,j,x0,y0):
    b=[round(k,3) for k in (x0+i*N*RES,y0-(j+1)*N*RES,x0+(i+1)*N*RES,y0-j*N*RES)]
    path,info=request(b,N,N,'jpg')
    return i,j,path,info


def city():
    xy=np.load(OUT/'ground8.npz')['tiles']
    # A 30 m border keeps the city perimeter clear of unfilled adjacent blocks.
    x0,y0=int(xy[:,0].min())-30,int(xy[:,1].max())+1054
    cells=set()
    for x,y in xy:
        i0,j0=int((x-10-x0)//(N*RES)),int((y0-y-1034)//(N*RES))
        i1,j1=int((x+1034-x0)//(N*RES)),int((y0-y+10)//(N*RES))
        cells.update((i,j) for i in range(i0,i1+1) for j in range(j0,j1+1))
    w,h=(np.max(list(cells),axis=0)+1)*N
    profile=dict(driver='GTiff',count=3,dtype='uint8',width=int(w),height=int(h),
                 compress='JPEG',jpeg_quality=94,photometric='YCBCR',tiled=True,
                 blockxsize=256,blockysize=256,sparse_ok=True,crs='EPSG:26915',
                 transform=rio.transform.from_origin(x0,y0,RES,RES))
    result=[]
    path=OUT/'naip_2025.tif'
    tmp=OUT/'naip_2025.part.tif'
    print('Windows',len(cells),flush=True)
    with rio.Env(GDAL_CACHEMAX=128*1024**2),rio.open(tmp,'w',**profile) as dst,ThreadPoolExecutor(5) as pool:
        tasks=[pool.submit(tile,i,j,x0,y0) for i,j in sorted(cells)]
        for n,future in enumerate(as_completed(tasks),1):
            i,j,img,info=future.result()
            with Image.open(img) as src:
                a=np.asarray(src)
                assert a.std()>2
                dst.write(a.transpose(2,0,1),window=Window(i*N,j*N,N,N))
            result.append(dict(i=i,j=j,**info))
            if n%5==0:print('Mosaic',n,'of',len(cells),flush=True)
    checks=[]
    with rio.open(tmp) as mosaic:
        for x,y in xy:
            win=from_bounds(x,y,x+1024,y+1024,mosaic.transform)
            a=mosaic.read(window=win,out_shape=(3,256,256),resampling=rio.enums.Resampling.average)
            checks.append(float(np.all(a<5,axis=0).mean()))
            assert a.std()>3
    print('Tiles',len(xy),'maximum dark fraction',max(checks),flush=True)
    assert max(checks)<.05
    tmp.replace(path)
    return dict(windows=sorted(result,key=lambda r:(r['i'],r['j'])),bytes=path.stat().st_size,
                maximum_dark_fraction=max(checks),tiles=len(xy))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--city',action='store_true')
    args=parser.parse_args()
    CACHE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True)
    assert shutil.disk_usage('.').free>(2e9 if args.city else 40e6)
    path,info=fetch('query',dict(geometry='379904,4013056,397312,4033536',geometryType='esriGeometryEnvelope',
            inSR=26915,spatialRel='esriSpatialRelIntersects',outFields='*',returnGeometry='false',f='json'),'json')
    rows=[x['attributes'] for x in json.loads(path.read_bytes())['features']]
    names=sorted(r['Name'] for r in rows if r['Name'].startswith('m_') and r['ST']=='AR')
    assert 'm_3609447_nw_15_060_20250711' in names and all('2025' in k for k in names)
    report=dict(inventory=info,primary_names=names)
    for stem,box in AREAS.items():
        width,height=round((box[2]-box[0])/RES),round((box[3]-box[1])/RES)
        raw,info=request(box,width,height,'tiff')
        with rio.open(raw) as src:
            assert src.count==3 and src.crs.to_epsg()==26915 and np.allclose(src.bounds,box,rtol=0,atol=.01)
            assert np.allclose(src.res,[RES,RES]) and src.read().std()>3
        dest=OUT/(stem+'_2025.tif')
        if not dest.exists() or dest.read_bytes()!=raw.read_bytes():shutil.copyfile(raw,dest)
        report[stem]=dict(bounds=box,**info)
    if args.city:report['city']=city()
    (OUT/'naip_2025.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
