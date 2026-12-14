"""Assemble the offline comparison atlas, including the two 2025 site maps."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from georef import wgs84

# Positions use NAD83 / UTM 15N grid metres. The 504 m square gives 840
# source pixels per side without reading past the edge of either GeoTIFF.
EXTRA_SITES = {
    "clarendon": ("clarendon", 390000, 4019590),
    "bcc": ("community", 390000, 4021347),
}
HALF_WINDOW = 252


def read(path):
    return json.loads(Path(path).read_text())


def comparison_sites(cameras):
    """Share the map bounds, reference dates and targets with reference_maps.py."""
    sites = {r["id"]: r for r in read("derived/landmarks.json")}
    records = {}
    for r in read("derived/references/index.json"):
        key = r["id"]
        site = sites[key]
        records[key] = dict(r, x=site["x"], y=site["y"], lon=site["lon"], lat=site["lat"],
                            file=Path("derived/references") / (key + ".jpg"),
                            year=2023, provider="USDA · USGS   NAIP 2023")
    requested = {c["ref"] for c in cameras}
    if requested.intersection(EXTRA_SITES):
        catalog = read("derived/naip_2025.json")
        assert "m_3609447_nw_15_060_20250711" in catalog["primary_names"]
        for key, (stem, x, y) in EXTRA_SITES.items():
            if key not in requested:
                continue
            photo = Path("derived") / (stem + "_2025.tif")
            entry = catalog[stem]
            digest = hashlib.sha256(photo.read_bytes()).hexdigest()
            if digest != entry["sha256"]:
                raise ValueError(f"2025 reference hash mismatch for {photo}")
            lon, lat = wgs84(x, y)
            h = HALF_WINDOW
            records[key] = dict(id=key, x=x, y=y, lon=lon, lat=lat, file=photo,
                                bounds=[x-h, y-h, x+h, y+h], url=entry["url"],
                                sha256=digest, year=2025, date="2025-07-11",
                                provider="USDA FPAC-BC GEO   NAIP · 11 JUL 2025")
    assert requested.issubset(records)
    return records


def main():
    cameras = read("reports/cameras.json")
    notes = read("docs/observations.json")
    assert set(notes) == {r["id"] for r in cameras}
    with open("reports/registration.csv") as table:
        reg = {r["site"]: r for r in csv.DictReader(table)}
    maps = comparison_sites(cameras)
    hashes = set()
    for row in cameras:
        key, ref = row["id"], row["ref"]
        info = maps[ref]
        pic = Path("gallery") / (key + ".jpg")
        with Image.open(pic) as im:
            data = np.asarray(im)
            assert im.mode == "RGB" and im.width >= 900 and data.std() > 6
            pink = (data[:, :, 0] > 213) & (data[:, :, 2] > 211) & (data[:, :, 1] < 36)
            assert pink.mean() < .002
            row["size"] = im.size
        with Image.open(Path("gallery/maps") / (ref + ".jpg")) as im:
            im.load()
            assert im.size == (640, 640)
        digest = hashlib.sha256(pic.read_bytes()).hexdigest()
        assert digest not in hashes
        hashes.add(digest)
        row.update(sha256=digest, review=notes[key], source=info["url"],
                   longitude=info["lon"], latitude=info["lat"],
                   reference_year=info["year"], reference_date=info.get("date"),
                   reference_width_m=info["bounds"][2]-info["bounds"][0],
                   reference_sha256=info["sha256"], reference_bounds=info["bounds"])
        if info["year"] == 2023:
            registration = reg[ref]
            row.update(shift=registration["center_shift_m"], support=registration["support"],
                       inliers=int(registration["inliers"]))
        else:
            # The July 2025 surface and these two windows share source photography.
            row.update(shift=None, support="same flight", inliers=None)
    atlas = json.dumps(cameras, indent=2, ensure_ascii=False)
    Path("reports/views.json").write_text(atlas + "\n")
    template = Path("scripts/atlas.html").read_text()
    Path("gallery/index.html").write_text(template.replace("/*DATA*/", atlas.replace("</", "<\\/")))
    print("Checked", len(cameras), "unique views,", len(maps), "site maps")


if __name__ == "__main__":
    main()
