"""Reproduce the photographic comparison ledger for the Bentonville rendering study.

Run after refreshed_imagery.py --city. Only pass --west-only for the outlying
campus patch. The cache is private to this project. Do not commit photos.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time

import numpy as np
from PIL import Image
import rasterio
from rasterio.windows import from_bounds
import requests

CACHE = Path('raw/pass1photos')
REPORT = Path('reports/references.json')
USDA = 'https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer'
USDA_POLICY = 'https://www.usda.gov/policies-and-links'
CREDIT = 'U.S. Department of Agriculture, NAIP, Farm Production and Conservation Business Center, Geospatial Enterprise Operations Branch'
WEST_URL = (USDA + '/exportImage?bbox=382992%2C4026045%2C384192%2C4027245&bboxSR=26915&imageSR=26915'
            '&size=2000%2C2000&format=tiff&bandIds=0%2C1%2C2&interpolation=RSP_BilinearInterpolation'
            '&f=image&mosaicRule=%7B%22where%22%3A+%22year_ts%3D2025+AND+ST%3D%27AR%27%22%7D')
WEST_SHA = 'b6429fba27be69a91faec644f8de5403b48b5ac924d46ad800492a12719e16d2'
# Fixed metadata from Wikimedia Commons imageinfo.extmetadata, cross-checked
# with imageinfo.sha1 on the downloaded originals. Sample positions are
# fractions of width and height measured from the upper-left image corner.
COMMONS = [{'site': 'amazeum',
  'file': 'f0.jpg',
  'title': 'Amazeum Building.jpg',
  'author': 'Amazeum',
  'date': '2022-04-15',
  'source': 'https://commons.wikimedia.org/wiki/File:Amazeum_Building.jpg',
  'license': 'CC BY-SA 4.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/a/af/Amazeum_Building.jpg',
  'commons_sha1': '3552ce476f67cdf669cfd6902a9c04141e3603ce',
  'sha256': 'b3a0542d44ccbc0e1e78d295c06c0f9b25d53caec99aa38757ab638b678fe1ed',
  'samples': [('orange entrance', 0.401, 0.775),
              ('cedar screen', 0.808, 0.598),
              ('glass', 0.471, 0.548),
              ('column', 0.56, 0.57),
              ('soffit', 0.662, 0.227)]},
 {'site': 'crystal_bridges',
  'file': 'f7.jpg',
  'title': 'Crystal Bridges Museum of American Art, in Bentonville, Arkansas, with walkway and galleries.jpg',
  'author': 'Road Travel America from USA',
  'date': '2012-11-09',
  'source': 'https://commons.wikimedia.org/wiki/File:Crystal_Bridges_Museum_of_American_Art,_in_Bentonville,_Arkansas,_with_walkway_and_galleries.jpg',
  'license': 'CC BY 2.0',
  'license_url': 'https://creativecommons.org/licenses/by/2.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/f/fc/Crystal_Bridges_Museum_of_American_Art%2C_in_Bentonville%2C_Arkansas%2C_with_walkway_and_galleries.jpg',
  'commons_sha1': 'ff46a80132af7691b270912527185097668aa574',
  'sha256': 'e0aaec1c92cf52cfe89165bbce2aea2590dfed52a388ff711f101075c3b65e35',
  'samples': [('metal roof', 0.389, 0.414),
              ('concrete', 0.558, 0.479),
              ('water reflection', 0.353, 0.67),
              ('glazing', 0.844, 0.353)]},
 {'site': 'compton_gardens',
  'file': 'f21.jpg',
  'title': 'Crystal Bridges Trail.jpg',
  'author': 'Brandonrush',
  'date': '2014-08-16',
  'source': 'https://commons.wikimedia.org/wiki/File:Crystal_Bridges_Trail.jpg',
  'license': 'CC BY-SA 4.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/1/15/Crystal_Bridges_Trail.jpg',
  'commons_sha1': '2615e0877376bd264e52f82e460643498a1c8c71',
  'sha256': '0c96eef806b3cc2cd9fb450491efff3b5de79c910f7caf3639e422db7fc36218',
  'samples': [('walk', 0.425, 0.776), ('foliage', 0.27, 0.63), ('sign', 0.677, 0.556)]},
 {'site': 'bella_vista',
  'file': 'f26.jpg',
  'title': 'Lake Bella Vista Trail 001.jpg',
  'author': 'Brandonrush',
  'date': '2015-07-03',
  'source': 'https://commons.wikimedia.org/wiki/File:Lake_Bella_Vista_Trail_001.jpg',
  'license': 'CC BY-SA 4.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/8/88/Lake_Bella_Vista_Trail_001.jpg',
  'commons_sha1': '7af1e022270d928c09d159ad4d100ccb5d7305ef',
  'sha256': '4efcc508c73632e0945f33f50475fa7666d4f5cd4304c4db5c71492480c3d57e',
  'samples': [('grass', 0.397, 0.491), ('walk', 0.356, 0.78), ('sign', 0.76, 0.398)]},
 {'site': 'courthouse',
  'file': 'f28.jpg',
  'title': 'Benton County Courthouse, Bentonville, Arkansas.jpg',
  'author': 'Brandonrush',
  'date': '2011-07-08',
  'source': 'https://commons.wikimedia.org/wiki/File:Benton_County_Courthouse,_Bentonville,_Arkansas.jpg',
  'license': 'CC BY-SA 3.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/3.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/9/9b/Benton_County_Courthouse%2C_Bentonville%2C_Arkansas.jpg',
  'commons_sha1': 'c7f37073144868d2062122f327ae7277fb4f776d',
  'sha256': '3281a56db5de2f55405961435d73c33bb281df744cbc002f6f09b545914d29cd',
  'samples': [('left bay', 0.217, 0.514), ('light cornice', 0.452, 0.352), ('front walk', 0.282, 0.912)]},
 {'site': 'peel_mansion',
  'file': 'f31.jpg',
  'title': 'COL. SAMUEL W. PEEL HOUSE, BENTONVILLE, BENTON COUNTY, AR.jpg',
  'author': 'JERRYE & ROY KLOTZ MD',
  'date': '2009-01-06',
  'source': 'https://commons.wikimedia.org/wiki/File:COL._SAMUEL_W._PEEL_HOUSE,_BENTONVILLE,_BENTON_COUNTY,_AR.jpg',
  'license': 'CC BY-SA 4.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/2/2e/COL._SAMUEL_W._PEEL_HOUSE%2C_BENTONVILLE%2C_BENTON_COUNTY%2C_AR.jpg',
  'commons_sha1': '66f61339340fdf8dc083b10407ff03bbda3ed4e4',
  'sha256': 'd3c86581aa413b89f7c18c3016140a2cef99e7847e8982efa941cab16e9a892b',
  'samples': [('masonry', 0.389, 0.393), ('porch', 0.485, 0.49), ('cornice', 0.548, 0.181)]},
 {'site': 'square',
  'file': 'f45.jpg',
  'title': 'Downtown Bentonville, AR.jpg',
  'author': 'Brandonrush',
  'date': '2013-05-27',
  'source': 'https://commons.wikimedia.org/wiki/File:Downtown_Bentonville,_AR.jpg',
  'license': 'CC BY-SA 3.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/3.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/b/b8/Downtown_Bentonville%2C_AR.jpg',
  'commons_sha1': '6798e427fd9ca1e945d4f1114eb6509c647f8504',
  'sha256': '3cdf89f6fafb7dee545c4551dc43ff92e5129e3fbfc3b474eccac7d13e0c0a08',
  'samples': [('asphalt', 0.261, 0.864), ('paving', 0.613, 0.68), ('foliage', 0.554, 0.262)]},
 {'site': 'downtown',
  'file': 'f46.jpg',
  'title': 'Downtown Bentonville at Blue Hour.jpg',
  'author': 'Brandonrush',
  'date': '2026-10-13',
  'source': 'https://commons.wikimedia.org/wiki/File:Downtown_Bentonville_at_Blue_Hour.jpg',
  'license': 'CC0',
  'license_url': 'https://creativecommons.org/publicdomain/zero/1.0/',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/5/5a/Downtown_Bentonville_at_Blue_Hour.jpg',
  'commons_sha1': 'a1d9d56cf3c218bba2568ce334b8131f86e9be17',
  'sha256': '570909f4f4455d62113f61db7fb0d3a27b3608a862395351f286599d1e928517',
  'samples': [('Terry Block', 0.459, 0.5), ('sky', 0.784, 0.146)]},
 {'site': 'thaden_field',
  'file': 'f49.jpg',
  'title': 'Bentonville VBT.jpg',
  'author': 'Civil Air Patrol',
  'date': '2011-05-24',
  'source': 'https://commons.wikimedia.org/wiki/File:Bentonville_VBT.jpg',
  'license': 'Public domain',
  'license_url': 'https://commons.wikimedia.org/wiki/Template:PD-USGov-Military-Air_Force',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/e/e1/Bentonville_VBT.jpg',
  'commons_sha1': '6076d14b7c1909e6c822dfbcb11eedcde7c1aceb',
  'sha256': '653e94e6e4e3fda179173491bc5aad40dab38c4cefae2c8755447406ee80b16c',
  'samples': [('runway', 0.46, 0.566), ('apron', 0.193, 0.604), ('grass', 0.693, 0.473)]},
 {'site': 'walmart_museum',
  'file': 'f50.jpg',
  'title': "Walton's Five and Dime store, Bentonville, Arkansas.jpg",
  'author': 'User Bobak on en.wikipedia',
  'date': '2006-09-02',
  'source': 'https://commons.wikimedia.org/wiki/File:Walton%27s_Five_and_Dime_store,_Bentonville,_Arkansas.jpg',
  'license': 'CC BY-SA 2.5',
  'license_url': 'https://creativecommons.org/licenses/by-sa/2.5',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/8/8c/Walton%27s_Five_and_Dime_store%2C_Bentonville%2C_Arkansas.jpg',
  'commons_sha1': 'd1c4c42c7820a0466f584b353a6d1b60d8a886a2',
  'sha256': '9f2d2a2df8156f2667f0564e94136807e187b4ad019a5abcc07bfa509ffb7858',
  'samples': [('parapet', 0.419, 0.235), ('upper glass', 0.42, 0.37), ('awning', 0.59, 0.546)]},
 {'site': 'walmart_museum',
  'file': 'f51.jpg',
  'title': 'Walton five and dime Bentonville AR (14292373504).jpg',
  'author': 'Russ',
  'date': '2014-05-28',
  'source': 'https://commons.wikimedia.org/wiki/File:Walton_five_and_dime_Bentonville_AR_(14292373504).jpg',
  'license': 'CC BY 2.0',
  'license_url': 'https://creativecommons.org/licenses/by/2.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/5/55/Walton_five_and_dime_Bentonville_AR_%2814292373504%29.jpg',
  'commons_sha1': 'd41fe01ab5872cc4d93d9127adf23f1874f84b1d',
  'sha256': 'a40ab96ee129e53946f2b18a04a29478883aca85bb04c1b84bcfc0168c42044c',
  'samples': [('upper wall', 0.529, 0.25), ('window', 0.423, 0.39), ('awning stripes', 0.569, 0.577)]},
 {'site': 'library',
  'file': 'f78.jpg',
  'title': 'Bentonville Public Library.jpg',
  'author': 'Brandonrush',
  'date': '2012-03-23',
  'source': 'https://commons.wikimedia.org/wiki/File:Bentonville_Public_Library.jpg',
  'license': 'CC BY-SA 3.0',
  'license_url': 'https://creativecommons.org/licenses/by-sa/3.0',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/b/b6/Bentonville_Public_Library.jpg',
  'commons_sha1': '53256f4f568957916b0c268db4f54e06919c9dc0',
  'sha256': '61a82fc5ce9ae5e56b500df277582c7efb75ccc2607bb226bf3223ab24fb7425',
  'samples': [('brick drum', 0.406, 0.415), ('porch fascia', 0.398, 0.502), ('pavement', 0.708, 0.86)]},
 {'site': 'library',
  'file': 'f79.jpg',
  'title': 'Bentonville Public Library front porch.jpg',
  'author': 'Brandonrush',
  'date': '2026-10-06',
  'source': 'https://commons.wikimedia.org/wiki/File:Bentonville_Public_Library_front_porch.jpg',
  'license': 'CC0',
  'license_url': 'https://creativecommons.org/publicdomain/zero/1.0/',
  'download': 'https://upload.wikimedia.org/wikipedia/commons/f/fc/Bentonville_Public_Library_front_porch.jpg',
  'commons_sha1': 'cb143119ca70595610f7daa452ea9c3b68ef75f1',
  'sha256': 'f79c129073ba12d20f6f335db84e8c2bea1107a0ddbc1d072b45f4f0a381135a',
  'samples': [('brick drum', 0.475, 0.345), ('porch fascia', 0.457, 0.465), ('walk', 0.655, 0.835)]}]

# Site key, EPSG:26915 center, extent in metres, and relative samples on the window.
AERIALS = [
    ('high_school',392708.85,4023508.35,650,[('main roof',.51,.52),('parking',.87,.505),('track',.17,.12)]),
    ('west_high',383592,4026645,1200,[('main roof',.425,.519),('parking',.504,.445),('playing field',.289,.4)]),
    ('bcc',390000,4021347,460,[('main roof',.451,.523),('court',.622,.12),('parking',.74,.545)]),
    ('memorial_park',393670.78,4026189.11,900,[('diamond',.48,.46),('court',.104,.126),('pool',.372,.614)]),
    ('thaden_field',390426,4023522,580,[('fieldhouse roof',.462,.479),('apron',.536,.574),('grass',.253,.383)]),
    ('bella_vista',389980,4032244,1150,[('channel margin',.545,.548),('canopy',.812,.402),('grass',.408,.516)]),
    ('home_office',392940,4024897,1000,[('roof',.665,.675),('roadway',.555,.425),('earth',.839,.902)]),
    ('amazeum',392610,4026674,270,[('main roof',.516,.467),('south roof',.526,.592),('lawn',.596,.167)]),
]


def digest(path, algorithm='sha256'):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def obtain(name, url, expected, offline):
    path = CACHE / name
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        for pause in (2, 8, 25, 60):
            r = requests.get(url, headers={'User-Agent':'BentonvilleResearch3D/1.0 (https://github.com/Rsign1279/Bentonville-3d)'}, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                value = r.headers.get('Retry-After', '')
                time.sleep(max(pause, int(value) if value.isdigit() else 0))
                continue
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest()!=expected:
                raise ValueError(f'Changed upstream image for {name}. Verify acquisition and rights before updating.')
            path.write_bytes(r.content)
            time.sleep(1)
            break
    if not path.exists() or digest(path) != expected:
        raise ValueError(f'Missing or changed cached file {path}')
    return path


def palette(rgb, selections):
    h,w = rgb.shape[:2]
    assert rgb.dtype==np.uint8 and min(w,h)>40
    radius = max(1, round(min(w,h)*.007))
    results = []
    for feature,u,v in selections:
        x,y = round(w*u),round(h*v)
        crop = rgb[y-radius:y+radius+1,x-radius:x+radius+1,:3]
        assert crop.shape[:2]==(2*radius+1,)*2
        med = np.median(crop.reshape(-1,3),axis=0).astype(int)
        assert np.any(med>0)
        results.append(dict(feature=feature,x_px=x,y_px=y,radius_px=radius,srgb='#%02x%02x%02x'%tuple(med)))
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--offline', action='store_true')
    p.add_argument('--west-only', action='store_true')
    args=p.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    assert shutil.disk_usage('.').free > 150_000_000
    west = obtain('west_high_2025.tif', WEST_URL, WEST_SHA, args.offline)
    with rasterio.open(west) as source:
        assert source.crs.to_epsg()==26915 and source.count==3
        assert source.shape==(2000,2000) and source.res==(.6,.6)
        assert tuple(source.bounds)==(382992,4026045,384192,4027245)
    if args.west_only:
        print('Verified',west)
        return
    records=[]
    for spec in COMMONS:
        row=spec.copy()
        path=obtain(row['file'],row['download'],row['sha256'],args.offline)
        assert digest(path,'sha1')==row['commons_sha1']
        with Image.open(path) as im:
            rgb=np.asarray(im.convert('RGB'))
            row.update(size_px=list(im.size),palette=palette(rgb,row.pop('samples')))
        records.append(row)
    city=Path('derived/naip_2025.tif')
    manifest=json.loads(Path('derived/naip_2025.json').read_text())
    assert 'city' in manifest
    aerial=[]
    for key,x,y,w,pts in AERIALS:
        outside=key=='west_high'
        bbox=(x-w/2,y-w/2,x+w/2,y+w/2)
        with rasterio.open(west if outside else city) as src:
            assert src.crs.to_epsg()==26915 and src.count==3
            win=from_bounds(*bbox,src.transform)
            rgb=src.read(window=win,out_shape=(3,500,500),resampling=rasterio.enums.Resampling.bilinear).transpose(1,2,0)
            assert (rgb.max(axis=2)<3).mean() < .01
        aerial.append(dict(site=key,source=USDA,credit=CREDIT,policy=USDA_POLICY,crs=26915,bounds=list(bbox),
                           frame='external campus' if outside else 'municipal mosaic',
                           image_dates=['2025-07-11'] if outside else ['2025-07-11','2025-07-19'],
                           sampled_rgb_500px_sha256=hashlib.sha256(rgb.tobytes()).hexdigest(),
                           palette=palette(rgb,pts)))
    evidence=dict(commons=records,naip=aerial,city_mosaic_sha256=digest(city),
                  west_high=dict(url=WEST_URL,sha256=WEST_SHA),
                  method='Median sRGB of each square patch including its edges. Coordinates have top-left origin. These values include lighting and shadows.')
    if REPORT.exists() and json.loads(REPORT.read_text())!=evidence:
        raise ValueError('Reference mismatch. Verify cache, sources and resampling before replacing the ledger.')
    if not REPORT.exists():
        REPORT.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+'\n')
    print('Verified',len(records),'licensed original photographs and',len(aerial),'USDA site windows.')


if __name__=='__main__':
    main()
