"""Check roof-mask topology and landmark UV placement in the building mesh."""
import csv
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from PIL import Image
import shapely as sh

from limits import ORIGIN, limits
from structures import FRONTS


def main():
    sites = json.loads(Path("derived/landmarks.json").read_text())
    city = limits()
    assert all(city.covers(sh.Point(s["x"], s["y"])) for s in sites)
    zones = gpd.read_file("derived/roofzones.geojson")
    assert zones.crs.to_epsg() == 26915 and zones.is_valid.all()
    overlap = zones.area.sum() - zones.geometry.union_all().area
    assert abs(overlap) < .001
    styles = json.loads(Path("derived/styles.json").read_text())
    assert set(zones.identifier).issubset(styles)
    with Path("reports/landmark_roofs.csv").open() as source:
        stats = list(csv.DictReader(source))
        assert {(r["identifier"], r["zone"]) for r in stats} == set(zip(zones.identifier, zones.zone))
    report = dict(in_boundary=len(sites), styles=len(styles), mask_count=len(zones),
                  masked_footprints=zones.identifier.nunique(), overlap_m2=round(overlap, 6),
                  zones_with_samples=sum(bool(r["dsm_p50_m"]) for r in stats), facades={})
    with np.load("derived/structures.npz") as mesh, np.load("derived/ground8.npz") as ground:
        vertices = mesh["v"] + ORIGIN
        triangles, mat, uv = mesh["f"], mesh["mat"], mesh["uv"]
        labels, tile_count = list(mesh["labels"]), len(ground["tiles"])
        for tag, (label, start, end) in FRONTS.items():
            path = Path("master/finishes") / f"{label}.png"
            with Image.open(path) as tex:
                colors = np.asarray(tex)
                assert tex.mode in ["RGB", "RGBA"] and colors[:,:,:3].std() > 20
                assert tex.mode == "RGB" or colors[:,:,3].min() == 255
                size = tex.size
            mask = mat == tile_count + labels.index(label)
            wall, coords = vertices[triangles[mask]], uv[mask]
            assert len(wall)
            axis = np.subtract(end, start)
            length = np.linalg.norm(axis)
            flat = wall[:,:,:2] - start
            along = flat @ axis / length**2
            horizontal_error = np.abs(along-coords[:,:,0]).max()
            normal = np.cross(wall[:,1]-wall[:,0], wall[:,2]-wall[:,0])
            normal /= np.linalg.norm(normal,axis=1)[:,None]
            expected = np.array([axis[1], -axis[0]])/length
            distance = np.abs(flat @ expected).max()
            agreement = (normal[:,:2] @ expected).min()
            assert agreement > .999 and horizontal_error < .00001 and distance < .002
            assert abs(along.min()) < .0001 and abs(along.max() - 1) < .0001
            assert np.isfinite(coords).all() and coords[:,:,1].max() == 1
            report["facades"][tag] = dict(material=label, image_px=size, triangles=len(wall),
                west_or_east="west" if expected[0] < 0 else "east", length_m=round(length,3),
                max_u_error=float(horizontal_error), max_distance_m=float(distance),
                min_normal_dot=float(agreement))
    path = Path("reports/landmark_check.json")
    path.write_text(json.dumps(report, indent=2)+'\n')
    print(path.read_text())


if __name__ == "__main__":
    main()
