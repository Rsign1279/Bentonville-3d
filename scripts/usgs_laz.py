"""Retrieve public 3DEP LAZ tiles, verifying ranges and the pinned content."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import time

import requests


def fetch_tile(url, expected=None, *, workers=2):
    identity={'Accept-Encoding':'identity'}
    def get(headers, bounds=None):
        for attempt in range(4):
            try:
                with requests.get(url,headers={**identity,**headers},timeout=95,stream=True) as r:
                    if r.status_code==429 and attempt<3:
                        time.sleep(float(r.headers.get('Retry-After','10')))
                        continue
                    r.raise_for_status()
                    if bounds:
                        start,end,total=bounds
                        if (r.status_code!=206 or
                            r.headers.get('Content-Range')!=f'bytes {start}-{end}/{total}' or
                            r.headers.get('ETag')!=headers['If-Range']):
                            raise ValueError('Unexpected USGS tile range or changed file')
                    data=r.content
                    if len(data)!=int(r.headers.get('Content-Length',len(data))):
                        raise requests.RequestException('Truncated USGS response')
                    return data
            except requests.RequestException:
                if attempt==3:raise
                time.sleep(2**attempt)
    with requests.head(url,headers=identity,timeout=30) as h:
        tag=h.headers.get('ETag')
        size=int(h.headers.get('Content-Length',0))
        ranges=h.status_code==200 and h.headers.get('Accept-Ranges')=='bytes'
    if ranges and tag and not tag.startswith('W/') and size>5_500_000:
        def part(a):
            b=min(a+5_500_000,size)-1
            buf=get({'Range':f'bytes={a}-{b}','If-Range':tag},(a,b,size))
            if len(buf)!=b-a+1:raise ValueError('Incorrect LAZ chunk length')
            return buf
        with ThreadPoolExecutor(max_workers=workers) as pool:
            data=b''.join(pool.map(part,range(0,size,5_500_000)))
        if len(data)!=size:raise ValueError('Truncated LAZ')
    else:
        data=get({})
    if data[:4]!=b'LASF' or (expected and sha256(data).hexdigest()!=expected):
        raise ValueError('Unexpected USGS tile signature or SHA-256')
    return data
