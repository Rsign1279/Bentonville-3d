"""Infer representative canopy peaks using the Meta/WRI CHM and USGS returns."""
from pathlib import Path
import json

import cv2
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.windows import Window
from scipy.spatial import cKDTree
import shapely as sh

from ground import ground
from limits import ORIGIN, limits

MAX_SITES = 95000
CHM = Path("derived/chm.tif")


def inputs():
    """Use the combined DSM manifest when available, otherwise prepared tiles."""
    path = Path("derived/dsm.json")
    current = {}
    if path.exists():
        for key, info in json.loads(path.read_text())["tiles"].items():
            if info["year"] > 2015:
                current[key] = Path("raw/lidar")/(key+".npz")
    else:
        current = {p.stem:p for p in sorted(Path("raw/lidar").glob("*.npz"))}
    return current


def base_peaks(city):
    with rasterio.open(CHM) as src:
        assert src.crs.to_epsg() == 26915 and src.res == (2,2)
        tr = src.transform
        arr = src.read(1)
    cover = rasterize([city], out_shape=arr.shape, transform=tr)
    valid = (cover == 1) & (arr >= 5)
    print("Canopy pixels", valid.sum(), flush=True)
    smooth = cv2.GaussianBlur(arr.astype("f"), (5,5), .7)
    local = cv2.dilate(smooth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5,5)))
    y,x = np.where(valid & (local == smooth))
    xy = np.column_stack(tr * (x+.5, y+.5))
    return arr, tr, xy, int(valid.sum())


def modern_peaks(path, dem):
    # LiDAR detail only where resolved surfaces with vertical structure exist.
    x,y = map(int,path.stem.split("_"))
    i,j = dem.index(x,y+1000)
    bare = dem.read(1, window=Window(j,i,1000,1000))
    with np.load(path) as t:
        ht = t["dsm"] - bare
        multiple = t["multiple"]
    clean = np.where((ht>0) & (ht<44),ht,0).astype("f")
    smooth = cv2.GaussianBlur(clean, (5,5), 1.0)
    support = cv2.boxFilter(((clean>3)&multiple).astype("f"), -1, (5,5), normalize=False)
    local = cv2.dilate(smooth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9,9)))
    r,c = np.where((local==smooth)&(smooth>=4)&(clean>=5)&(support>=6))
    return np.column_stack((x+c+.5, y+999.5-r))


def sparse_peaks(path, dem, arr, tr):
    """Distinguish clusters of elevated, vertically dispersed returns from isolated hits."""
    x,y = map(int,path.stem.split("_"))
    i,j = dem.index(x,y+1000)
    with np.load(path) as t:
        z = t["dsm"] - dem.read(1, window=Window(j,i,1000,1000))
        mult = t["multiple"]
    row,col = np.where((z>3)&(z<40)&mult)
    xy = np.column_stack([x+col+.5, y+999.5-row])
    ht = z[row,col]
    u,v = (~tr) * tuple(xy.T)
    inside = (u>=0)&(v>=0)&(u<arr.shape[1])&(v<arr.shape[0])&(ht>=5)
    idx = np.where(inside)[0]
    # Allow sparse airborne evidence to fill blind spots in the forest model.
    idx = idx[arr[v[idx].astype(int),u[idx].astype(int)] < 5]
    if not len(idx):
        return np.empty((0,2)), np.empty(0), np.empty(0)
    tree = cKDTree(xy)
    d,n = tree.query(xy[idx], k=12, distance_upper_bound=7.)
    vals = np.r_[ht, np.nan][n]
    top = ht[idx]
    low = np.nanmin(vals, axis=1)
    good = ((d[:,1]<=5)&(d[:,2]<=7)&(top >= np.nanmax(vals,axis=1))
            &(top-low>=1)&(low>=top*.25))
    idx, d, vals = idx[good], d[good], vals[good]
    # Use only horizontal support among returns at >=40% of this peak's height.
    support = np.where(vals >= ht[idx,None]*.4, d, 0)
    radius = support.max(axis=1)
    return xy[idx], ht[idx], np.clip(radius,1.25,7)


def radial(xy, arr, tr):
    """Measure directional distance to the 60% height contour or a trough."""
    i,j = (~tr) * tuple(xy.T)
    i,j = np.floor(i).astype(int),np.floor(j).astype(int)
    ht = arr[j,i].astype("f")
    step = np.arange(1,7,dtype=float)
    samples, prominences = [], []
    for angle in np.arange(16)*np.pi/8:
        c = np.clip(i[:,None] + np.rint(np.cos(angle)*step).astype(int), 0, arr.shape[1]-1)
        r = np.clip(j[:,None] + np.rint(np.sin(angle)*step).astype(int), 0, arr.shape[0]-1)
        ray = arr[r,c].astype("f")
        low = np.minimum.accumulate(ray,axis=1)
        # A rise by >=2 m after a downturn marks a neighbouring crown.
        rise = (ray[:,1:] - low[:,:-1]) >= 2
        stop = ray < .60*ht[:,None]
        stop[:,:-1] |= rise
        edge = np.where(stop.any(axis=1), np.argmax(stop,axis=1)*2+1, 12)
        samples.append(edge)
        prominences.append(ht - low[:,3])
    rad = np.median(samples,axis=0)
    prom = np.maximum(0,np.median(prominences,axis=0))
    return ht, rad, prom


def exclusions(xy, city, footprints):
    water = gpd.read_parquet("derived/water.parquet")
    roads = gpd.read_parquet("derived/roads.parquet")
    # Conservative screening clearances, not rendered widths.
    defaults = dict(motorway=7, motorway_link=4, trunk=7, primary=6,
                    primary_link=4, secondary=5, secondary_link=4,
                    tertiary=4, tertiary_link=3, unclassified=3.5,
                    residential=3, service=2, footway=.9, cycleway=1.5,
                    path=.8, pedestrian=1.5, steps=.9, track=1.5)
    roads = roads.loc[roads.highway.isin(defaults)&roads.tunnel.fillna("no").eq("no")]
    radius = roads.highway.map(defaults).to_numpy(float)
    w = pd.to_numeric(roads.width, errors="coerce").to_numpy()
    radius = np.where((w>=1)&(w<=36),w/2,radius)
    road_corridors = sh.buffer(roads.geometry.array, radius + .5, quad_segs=3)
    p = sh.points(xy)
    sh.prepare(city)
    keep = sh.contains(city,p)
    for geom in [footprints.geometry.array,water.geometry.array,road_corridors]:
        tree = sh.STRtree(geom)
        pairs = tree.query(p, predicate="intersects")
        keep[pairs[0]] = False
    tree = sh.STRtree(footprints.geometry.array)
    idx, clearance = tree.query_nearest(p, return_distance=True, all_matches=False)
    distance = np.zeros(len(p))
    distance[idx[0]] = clearance
    keep &= distance > 1
    return keep,distance


def refine(xy, ht, rad, current):
    """Compare each candidate to observed elevation above bare earth within 3 m."""
    n = len(ht)
    h = ht.copy()
    flag = np.zeros(n,np.uint8)
    keep = np.ones(n,bool)
    ids = {}
    for k,(i,j) in enumerate((xy//1000).astype(int)*1000):
        ids.setdefault(f"{i}_{j}",[]).append(k)
    with rasterio.open("derived/dem.tif") as dem:
        for key, ix in sorted(ids.items()):
            ix = np.array(ix)
            new = key in current
            path = current[key] if new else Path("raw/ept")/(key+".npz")
            x,y = map(int,key.split("_"))
            i,j = dem.index(x,y+1000)
            bare = dem.read(1, window=Window(j,i,1000,1000))
            with np.load(path) as t:
                z = t["dsm"] - bare
                multi = t["multiple"]
            # Nearby samples are confined to the same 1 km tile.
            cx, cy = (xy[ix] - [x,y]).T
            dc, dr = np.meshgrid(np.arange(-3,4),np.arange(-3,4))
            c = np.floor(cx[:,None]).astype(int) + dc.ravel()
            r = 999 - np.floor(cy[:,None]).astype(int) + dr.ravel()
            ok = ((c>=0)&(c<1000)&(r>=0)&(r<1000)&
                  ((c+.5-cx[:,None])**2+(999.5-r-cy[:,None])**2 <= 9))
            c,r = c.clip(0,999),r.clip(0,999)
            a = z[r,c]
            ok &= np.isfinite(a)
            tall = ok & (a>=3) & (a<44)
            canopy = tall & multi[r,c]
            if new:
                # Reject stale canopy over resolved bare or non-vegetated cells.
                keep[ix] = (ok.sum(axis=1)<12) | (canopy.sum(axis=1)>=2)
                use = (canopy.sum(axis=1)>=2)
                # Diameter estimate on the measured DSM at local support peaks.
                layer = np.where((z>2)&(z<44)&multi,z,0).astype("f")
                relief = cv2.dilate(layer,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3)))
                relief = cv2.GaussianBlur(relief, (3,3), .65)
                _,reach,_ = radial(xy[ix],relief,dem.window_transform(Window(j,i,1000,1000)))
                rad[ix[use]] = np.maximum(.5 * reach[use],1.1)
                sample = np.where(canopy,a,0)
                # Upper decile of valid vertical returns, with a 2-sample fallback.
                rank = np.maximum(1,np.ceil(canopy.sum(axis=1)*.1).astype(int))
                lidar = np.sort(sample,axis=1)[np.arange(len(ix)),-rank]
            else:
                lidar = np.where(canopy,a,0).max(axis=1)
                use = (lidar >= .75*ht[ix]) & (lidar <= 1.35*ht[ix])
            use &= (lidar >= 4)
            h[ix[use]] = lidar[use]
            flag[ix[use]] = 2 if new else 1
    return keep,h,flag,rad


def green_screen(pts):
    """Check for clearing and construction in the NAIP reference windows."""
    directory = Path("derived/references")
    references = json.loads((directory/"index.json").read_text())
    score = np.full(len(pts), -1, dtype="f")
    for ref in references:
        x,y,x1,y1 = ref["bounds"]
        inside = ((pts[:,0]>=x+3)&(pts[:,0]<=x1-3)&
                  (pts[:,1]>=y+3)&(pts[:,1]<=y1-3))
        if not inside.any():
            continue
        a = cv2.imread(str(directory/(ref["id"]+".jpg")))
        assert a.shape == (1024,1024,3)
        b,g,r = a.astype("f").transpose(2,0,1)
        excess = (2*g-r-b)>np.maximum(12,.10*g)
        mask = excess & (r<g+3) & (g>b+4)
        col = np.floor((pts[inside,0]-x)*2).astype(int)
        row = np.floor((y1-pts[inside,1])*2).astype(int)
        support = cv2.blur(mask.astype("f"),(11,11))[row,col]
        score[inside] = np.maximum(score[inside],support)
    return score


def main():
    cv2.setNumThreads(1)
    city = limits()
    current = inputs()
    arr,tr,peaks,cover = base_peaks(city)
    report = dict(chm_peaks=len(peaks), canopy_pixels_ge5m=cover, modern_tiles=sorted(current))
    print("Local peaks",len(peaks),len(current),"recent tiles",flush=True)
    pois = gpd.read_parquet("derived/pois.parquet")
    trees = pois.loc[pois.natural=="tree"]
    tree_xy = sh.get_coordinates(trees.geometry.array)
    with rasterio.open("derived/dem.tif") as dem:
        local = [modern_peaks(path,dem) for path in current.values()]
        extra = [sparse_peaks(path,dem,arr,tr)
                 for path in sorted(Path("raw/ept").glob("*.npz")) if path.stem not in current]
    sparse = np.vstack([a[0] for a in extra]) if extra else np.empty((0,2))
    pts = np.vstack([tree_xy, *local, peaks, sparse])
    sparse_h = np.zeros(len(pts), "f")
    sparse_r = np.zeros(len(pts), "f")
    if len(sparse):
        sparse_h[-len(sparse):] = np.concatenate([a[1] for a in extra])
        sparse_r[-len(sparse):] = np.concatenate([a[2] for a in extra])
    kind = np.zeros(len(pts),np.uint8)
    kind[:len(trees)] = 3
    kind[len(trees):len(pts)-len(peaks)-len(sparse)] = 2
    kind[len(pts)-len(peaks)-len(sparse):len(pts)-len(sparse)] = 1
    c = np.zeros(len(pts),np.uint8)
    c[:len(trees)] = [json.loads(tag).get('leaf_type')=='needleleaved' for tag in trees.tags]
    report.update(osm_points=len(trees), local_lidar_peaks=int((kind==2).sum()), sparse_peaks=len(sparse))
    # Filter against known obstacles before selecting representative stems.
    footprints = gpd.read_parquet("derived/buildings.parquet")
    good, dist = exclusions(pts, city, footprints)
    pts, kind, c, dist = [a[good] for a in (pts, kind, c, dist)]
    print("After exclusions",len(pts),flush=True)
    ht,rad,prom = radial(pts,arr,tr)
    alt = kind == 0
    ht[alt], rad[alt] = sparse_h[good][alt], sparse_r[good][alt]
    keep,h,flag,rad = refine(pts,ht,rad,current)
    keep &= (ht>=5) | (flag==2)
    keep &= (kind!=2) | (flag==2)
    keep &= (kind!=0) | (flag==1)
    keep &= (h>=4)
    score = green_screen(pts)
    reject = (score>=0)&(score<.08)
    report.update(naip_screened=int((keep & (score>=0)).sum()),
                  naip_rejected=int((keep & reject).sum()))
    keep &= ~reject
    pts,kind,c,dist,h,rad,prom,flag = [a[keep] for a in (pts,kind,c,dist,h,rad,prom,flag)]
    report.update(after_height_test=len(pts))
    # Measured radial reach, constrained by local peak height and obstacle clearance.
    radius = np.minimum(np.clip(rad,1.25,10),np.minimum(.47*h,dist-.1))
    rank = np.lexsort((pts[:,1],pts[:,0],-h,-(prom + .45*h),-kind.astype(int)))
    tree = cKDTree(pts)
    keep = np.ones(len(pts),bool)
    pick = []
    for k in rank:
        if not keep[k]:
            continue
        pick.append(k)
        keep[tree.query_ball_point(pts[k],r=max(3.5,.8*radius[k]))] = False
        if len(pick) >= MAX_SITES:
            break
    idx = np.array(pick)
    pts,kind,c,h,rad,flag = [a[idx] for a in (pts,kind,c,h,radius,flag)]
    # Limit overlap in closely packed stands, preserving the observed peak locations.
    nearest = cKDTree(pts).query(pts,k=2)[0][:,1]
    rad = np.minimum(rad,.68*nearest)
    v = np.column_stack([pts,ground(*pts.T)]) - ORIGIN
    np.savez("derived/trees.npz", v=v.astype("f"), h=h.astype("f"), c=c, r=rad.astype("f"))
    with np.load("derived/trees.npz") as t:
        world = t["v"].astype(float) + ORIGIN
        zerr = np.abs(world[:,2] - ground(*world[:,:2].T))
        assert np.isfinite(world).all() and zerr.max()<.001
        assert len(world)<=MAX_SITES and len(world)>0 and nearest.min()>3.49
        assert sh.contains_xy(city,*world[:,:2].T).all()
        assert np.all(t['r']>0) and np.all(t['h']>=4)
        assert np.isfinite(t['r']).all() and np.isfinite(t['h']).all()
        good, distance = exclusions(world[:,:2], city, footprints)
        assert good.all() and (distance >= t['r']).all()
        report.update(exclusion_failures=int((~good).sum()),
                      footprint_overlaps=int((distance<t['r']).sum()))
    report.update(stems=len(pts), osm_stems=int((kind==3).sum()),
                  lidar_stems=int((kind==2).sum()), chm_stems=int((kind==1).sum()),
                  sparse_stems=int((kind==0).sum()),
                  needleleaf=int(c.sum()), height_chm=int((flag==0).sum()),
                  height_lidar2015=int((flag==1).sum()), height_lidar_recent=int((flag==2).sum()),
                  height_m_p05_p50_p95=np.percentile(h,[5,50,95]).tolist(),
                  radius_m_p05_p50_p95=np.percentile(rad,[5,50,95]).tolist(),
                  max_base_error_m=float(zerr.max()), min_spacing_m=float(nearest.min()))
    city_tree_path = Path("derived/trees.parquet")
    if city_tree_path.exists():
        # Independent validation only. No municipal inventory records in the binary.
        catalog = gpd.read_parquet(city_tree_path)
        distance = cKDTree(pts).query(sh.get_coordinates(catalog.geometry.array))[0]
        report.update(city_inventory_size=len(distance),
                      inventory_within_2m=int((distance<2).sum()),
                      inventory_within_5m=int((distance<5).sum()),
                      inventory_median_m=float(np.median(distance)))
    Path("reports/forest.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report,flush=True)


if __name__ == "__main__":
    main()
