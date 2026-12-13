"""Assemble an offline, side-by-side photographic review atlas from local checks."""
import csv
import json
from pathlib import Path
import hashlib
from PIL import Image
import numpy as np

def read(path):
    return json.loads(Path(path).read_text())

def main():
    cameras=read('reports/cameras.json')
    notes=read('docs/observations.json')
    assert set(notes)=={r['id'] for r in cameras}
    reg={r['site']:r for r in csv.DictReader(open('reports/registration.csv'))}
    maps={r['id']:r for r in read('derived/references/index.json')}
    sites={r['id']:r for r in read('derived/landmarks.json')}
    hashes=set()
    for row in cameras:
        key=row['id']
        ref=row['ref']
        pic=Path('gallery/'+key+'.jpg')
        with Image.open(pic) as im:
            data=np.asarray(im)
            assert im.mode=='RGB' and im.width>=900 and data.std()>6
            pink=(data[:,:,0]>213)&(data[:,:,2]>211)&(data[:,:,1]<36)
            assert pink.mean()<.002
            row['size']=im.size
        with Image.open('gallery/maps/'+ref+'.jpg') as im:
            im.load()
            assert im.size==(640,640)
        digest=hashlib.sha256(pic.read_bytes()).hexdigest()
        assert digest not in hashes
        hashes.add(digest)
        row.update(sha256=digest,review=notes[key],source=maps[ref]['url'],
                   shift=reg[ref]['center_shift_m'],support=reg[ref]['support'],
                   inliers=int(reg[ref]['inliers']),longitude=sites[ref]['lon'],latitude=sites[ref]['lat'])
    atlas=json.dumps(cameras,indent=2,ensure_ascii=False)
    Path('reports/views.json').write_text(atlas+'\n')
    template=Path('scripts/atlas.html').read_text()
    Path('gallery/index.html').write_text(template.replace('/*DATA*/',atlas.replace('</','<\\/')))
    print('Checked',len(cameras),'unique views,',len(maps),'site maps')

if __name__=='__main__':main()
