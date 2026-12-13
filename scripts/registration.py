"""Compare Arkansas ADOP texture coordinates against independent USDA NAIP images.

Use a similarity transform to estimate relative shift. The fitted transform is
diagnostic only. All reported feature separations use original coordinates.
"""
import csv
import json
from pathlib import Path
import cv2
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

DIR = Path("derived/references")
REPORT = Path("reports")
GSD = 0.5
N = 1024


def match(img1, img2):
    sift = cv2.SIFT_create(nfeatures=6000, contrastThreshold=0.035)
    kp1, desc1 = sift.detectAndCompute(img1, None)
    kp2, desc2 = sift.detectAndCompute(img2, None)
    if desc1 is None or desc2 is None or min(len(desc1), len(desc2)) < 2:
        return np.empty((0, 2, 2), np.float32)
    bf = cv2.BFMatcher(cv2.NORM_L2)
    # Mutual nearest descriptors passing Lowe's ratio test in both directions.
    good = [(m.distance, m.queryIdx, m.trainIdx)
            for m, n in bf.knnMatch(desc1, desc2, k=2) if m.distance < 0.8 * n.distance]
    back = {(m.trainIdx, m.queryIdx)
            for m, n in bf.knnMatch(desc2, desc1, k=2) if m.distance < 0.8 * n.distance}
    selected, seen = [], set()
    for _, a, b in sorted(good):
        p = kp1[a].pt
        grid = (int(p[0] // 10), int(p[1] // 10))
        if (a, b) in back and grid not in seen:
            seen.add(grid)
            selected.append((p, kp2[b].pt))
    return np.asarray(selected, dtype=np.float32).reshape(-1, 2, 2)


def inspect(ref, src, points):
    assert ref["crs"] == src.crs.to_epsg() and ref["gsd"] == GSD
    left, bottom, right, top = ref["bounds"]
    win = from_bounds(left, bottom, right, top, src.transform)
    data = src.read(window=win, out_shape=(3, N, N), boundless=True,
                    resampling=Resampling.bilinear)
    a = cv2.cvtColor(data.transpose(1, 2, 0), cv2.COLOR_RGB2GRAY)
    b = cv2.imread(str(DIR / (ref['id']+".jpg")), cv2.IMREAD_GRAYSCALE)
    assert a.shape == b.shape == (N, N)
    pairs = match(a, b)
    stats = dict(site=ref["id"], x_m=(left+right)/2, y_m=(top+bottom)/2,
                 candidates=len(pairs), inliers=0, support_area_pct=None,
                 east_m=None, north_m=None, center_shift_m=None, scale=None,
                 median_pair_m=None, p95_pair_m=None, under_2m=None,
                 support="insufficient")
    if len(pairs) < 3:
        return stats
    transform, mask = cv2.estimateAffinePartial2D(
        pairs[:, 0].copy(), pairs[:, 1].copy(), method=cv2.RANSAC,
        ransacReprojThreshold=6, maxIters=10000, confidence=0.999, refineIters=10)
    if transform is None:
        return stats
    inliers = mask.ravel().astype(bool)
    stats["inliers"] = int(inliers.sum())
    for (p, q), good in zip(pairs, inliers):
        e1, n1 = np.array([left, top]) + (p + 0.5) * np.array([GSD, -GSD])
        e2, n2 = np.array([left, top]) + (q + 0.5) * np.array([GSD, -GSD])
        points.writerow([ref["id"], *[f"{v:.3f}" for v in (e1, n1, e2, n2,
                         np.hypot(e1 - e2, n1 - n2))], int(good)])
    p, q = pairs[inliers, 0].copy(), pairs[inliers, 1].copy()
    area = cv2.contourArea(cv2.convexHull(p)) * 100 / (N * N)
    stats["support_area_pct"] = round(area, 1)
    if len(p) < 8 or area < 5:
        return stats
    origin = (N - 1) / 2
    delta = (transform @ [origin, origin, 1] - origin) * [GSD, -GSD]
    distance = np.linalg.norm(q - p, axis=1) * GSD
    stats.update(east_m=round(delta[0], 3), north_m=round(delta[1], 3),
                 center_shift_m=round(np.linalg.norm(delta), 3),
                 scale=round(np.linalg.norm(transform[:,0]), 5),
                 median_pair_m=round(float(np.median(distance)), 3),
                 p95_pair_m=round(float(np.percentile(distance, 95)), 3),
                 under_2m=int((distance < 2).sum()), support="sufficient")
    return stats


def main():
    cv2.setNumThreads(2)
    cv2.setRNGSeed(42)
    REPORT.mkdir(exist_ok=True)
    refs = json.loads((DIR/"index.json").read_text())
    summaries = []
    with rasterio.open("derived/ortho.tif") as src, (REPORT/"tie_points.csv").open(
            "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["site", "adop_e", "adop_n", "naip_e", "naip_n",
                         "raw_distance_m", "ransac_inlier"])
        for ref in refs:
            row = inspect(ref, src, writer)
            print(row, flush=True)
            summaries.append(row)
    with (REPORT/"registration.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summaries[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(summaries)


if __name__ == "__main__":
    main()
