"""Verify all city-intersecting 5.12 m sample blocks of the assembled orthomosaic."""
from pathlib import Path
from collections import Counter
import json
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window

from limits import limits


def main():
    city = limits()
    step = 16
    tested = black = white = constant = 0
    colors = Counter()
    samples = []
    with rasterio.Env(GDAL_CACHEMAX=64_000_000), rasterio.open("derived/ortho.tif") as src:
        assert src.crs.to_epsg() == 26915
        assert min(src.res) == max(src.res) == 0.32
        assert src.width % step == src.height % step == 0
        assert (src.bounds.left <= city.bounds[0] and src.bounds.bottom <= city.bounds[1]
                and src.bounds.right >= city.bounds[2] and src.bounds.top >= city.bounds[3])
        res = step * src.res[0]
        transform = from_origin(src.bounds.left, src.bounds.top, res, res)
        touched = rasterize([(city, 1)], (src.height // step, src.width // step),
                            transform=transform, dtype="uint8", all_touched=True)
        for y in range(0, src.height, 2048):
            for x in range(0, src.width, 2048):
                w = min(2048, src.width - x)
                h = min(2048, src.height - y)
                mask = touched[y//step:(y+h)//step, x//step:(x+w)//step].astype(bool)
                if not np.any(mask):
                    continue
                rgb = src.read(window=Window(x, y, w, h))
                blocks = rgb.reshape(3, h//step, step, w//step, step)
                lo = blocks.min(axis=(2, 4))[:,mask]
                hi = blocks.max(axis=(2, 4))[:,mask]
                tested += int(mask.sum())
                black += int((hi.max(axis=0) == 0).sum())
                white += int((lo.min(axis=0) == 255).sum())
                solid = (lo == hi).all(axis=0)
                constant += int(solid.sum())
                colors.update(map(tuple, lo[:,solid].T.tolist()))
                my, mx = np.where(mask)
                for i in np.where(solid)[0]:
                    col, row = int(x//step + mx[i]), int(y//step + my[i])
                    e, n = transform * (col + .5, row + .5)
                    samples.append((e, n, *lo[:,i].tolist()))
    report = dict(step_px=step, side_m=res, blocks_touching_city=tested,
                  all_black=black, all_white=white, any_constant_color=constant)
    if samples and all(Path(f"derived/{key}.parquet").exists() for key in ["buildings", "water"]):
        e, n = np.asarray(samples).T[:2]
        pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(e, n), crs=26915)
        unmatched = set(pts.index)
        for key in ("buildings", "water"):
            frame = gpd.read_parquet(f"derived/{key}.parquet")
            assert frame.crs.to_epsg() == 26915
            inside = gpd.sjoin(pts, frame[["geometry"]], predicate="within").index.unique()
            report["constant_centers_in_" + key] = len(inside)
            unmatched.difference_update(inside)
        report["other_constant_centers"] = len(unmatched)
    print(report, colors.most_common(10))
    np.savetxt("derived/solid_blocks.csv", samples, fmt=["%.2f","%.2f","%d","%d","%d"], delimiter=",")
    Path("reports/ortho_check.json").write_text(json.dumps(report, indent=2)+"\n")
    assert tested == touched.sum()


if __name__ == "__main__":
    main()
