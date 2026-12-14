"""Measured locations with bounded procedural asset templates. See docs/furniture.md."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import trimesh

from ground import ground
from limits import ORIGIN

METAL, WOOD, STEEL, GLASS, BLACK = range(5)


@lru_cache(None)
def template(kind):
    obj = (trimesh.creation.box() if kind == "box" else
           trimesh.creation.cylinder(radius=.5, height=1, sections=12))
    assert obj.is_volume
    return np.asarray(obj.vertices), np.asarray(obj.faces)


class Assembly:
    """Store closed solids, allowing a small overlap at physical joints."""

    def __init__(self, pitch):
        self.pitch = pitch
        self.vertices, self.faces, self.material = [], [], []
        self.n = 0
        self.foundations = []

    def locate(self, xy, ux):
        ux = np.array(ux)/np.linalg.norm(ux)
        self.basis = np.array([[*ux, 0], [-ux[1], ux[0], 0], [0., 0., 1.]])
        self.origin = np.array([*xy, float(ground(*xy,self.pitch))])

    def add(self, kind, center, extents, mat, axis="z"):
        vertices, faces = template(kind)
        # Cyclic permutations are proper rotations, preserving face winding.
        offset = {"x":1, "y":2, "z":0}[axis]
        vertices = np.roll(vertices, offset, axis=1)*extents + center
        self.vertices.append(vertices @ self.basis + self.origin-ORIGIN)
        self.faces.append(faces + self.n)
        self.material.append(np.full(len(faces), mat, dtype=np.int16))
        self.n += len(vertices)

    def box(self, center, extents, mat):
        self.add("box", center, extents, mat)

    def post(self, x, y, top, size, mat=METAL, kind="cylinder"):
        xy = (np.array([x, y, 0]) @ self.basis + self.origin)[:2]
        terrain = [float(ground(*xy, pitch)) for pitch in ((8,24) if self.pitch==8 else (self.pitch,))]
        low = min(*terrain, self.origin[2]) - .3 - self.origin[2]
        self.add(kind, (x,y,(top+low)/2), (*size,top-low), mat)
        self.foundations.append(min(terrain) - self.origin[2] - low)

    def bench(self, tags):
        mat = {"steel": METAL, "metal": METAL, "stone": STEEL}.get(tags.get("material"), WOOD)
        for x in (-.60, .60):
            self.post(x, 0., .419, (.081,.389), METAL, "box")
            self.box((x,0,.414), (.091,.48,.047), METAL)
        if tags.get("material") == "stone":
            self.box((0,0,.456), (1.8,.49,.078), mat)
        else:
            for y in (-.18, -.06, .06, .18):
                self.box((0,y,.45), (1.8,.108,.06), mat)
        if tags.get("backrest") != "no":
            for x in (-.6, .6):
                self.box((x,.245,.649), (.062,.061,.477), METAL)
            for z in (.634,.767,.90):
                self.box((0,.202,z), (1.8,.057,.109), mat)
        if tags.get("armrest") == "yes":
            for x in (-.8,.8):
                self.box((x,0,.559), (.037,.054,.19), METAL)
                self.box((x,0,.654), (.05,.4,.046), METAL)

    def lamp(self):
        self.post(0, 0, 5.2, (.126,.126))
        self.add("cylinder", (0,0,.16),(.213,.213,.48), STEEL)
        self.add("cylinder", (0,0,5.16),(.37,.37,.11), METAL)
        self.add("cylinder", (0,0,5.34),(.31,.31,.27), GLASS)
        self.add("cylinder", (0,0,5.50),(.45,.45,.074), METAL)

    def bin(self, tags):
        if tags.get("waste") == "dog_excrement":
            self.post(0, 0, 1.42, (.072,.072))
            self.box((0,-.14,.64), (.34,.265,.46), METAL)
            self.box((0,-.15,.89), (.37,.29,.07), BLACK)
            if "vending" in tags:
                self.box((0,-.073,1.30), (.27,.105,.33), METAL)
                self.box((0,-.125,1.23), (.14,.024,.043), BLACK)
        else:
            self.post(0, 0, .82, (.47,.47), METAL)
            self.add("cylinder",(0,0,.82),(.526,.526,.091),STEEL)
            self.add("cylinder",(0,0,.864),(.319,.319,.015),BLACK)

    def hoop(self):
        for x in (-.36,.36):
            self.post(x, 0, .78, (.055,.055))
        self.add("cylinder",(0,0,.766),(.763,.057,.057), METAL, axis="x")

    def signal(self, width):
        x = width/2 + .85
        self.post(x,0,6.59,(.227,.227), STEEL)
        self.add("cylinder", (x/2-.1,0,6.47), (x+.24,.156,.156), STEEL, axis="x")
        self.box((0,0,5.91), (.39,.273,1.055), BLACK)
        for lens,z in enumerate((5.586,5.91,6.234),start=8):
            self.add("cylinder",(0,-.15,z),(.282,.089,.282), METAL, axis="y")
            self.add("cylinder",(0,-.196,z),(.236,.034,.236), lens, axis="y")


def tangent(line, position):
    p = line.project(position)
    a, b = line.interpolate(max(p-1,0)), line.interpolate(p+1)
    u = np.array([b.x-a.x, b.y-a.y])
    return u/np.linalg.norm(u) if np.linalg.norm(u) > 1e-6 else np.array([1.,0.])


def approach(row, tags, roads):
    # Centerline controls are not surveyed mast locations. Only use directional
    # vehicle signals having a tagged way width and an unambiguous approach.
    direction = tags.get("traffic_signals:direction")
    if tags.get("traffic_signals") not in ("signal","traffic_lights") or direction not in ("forward","backward"):
        return
    candidates = roads.iloc[roads.sindex.query(row.geometry, predicate="intersects")]
    if candidates.empty:
        return
    vectors = [tangent(g, row.geometry) for g in candidates.geometry]
    if min(np.dot(vectors[0], v) for v in vectors) < .96:
        return
    widths = set()
    for raw in candidates.width.dropna():
        try:
            widths.add(float(raw))
        except ValueError:
            return
    if len(widths) != 1:
        return
    width = widths.pop()
    if not 3. <= width <= 28.:
        return
    dx, dy = vectors[0] * (1 if direction == "forward" else -1)
    return (dy,-dx), width


def assemble(pitch=8):
    roads = gpd.read_parquet("derived/roads.parquet")
    points = gpd.read_parquet("derived/pois.parquet")
    motor = roads.loc[roads.highway.isin(("primary","secondary","tertiary","residential","primary_link",
                                          "motorway_link","unclassified","trunk","service"))]
    walk = roads.loc[roads.highway.isin(("footway","cycleway","pedestrian","path"))]
    counts = Counter()
    mesh = Assembly(pitch)
    for row in points.itertuples():
        tags = json.loads(row.tags)
        if tags.get("indoor") == "yes":
            continue
        xy = np.array([row.geometry.x,row.geometry.y])
        if row.highway == "traffic_signals":
            plan = approach(row, tags, motor)
            if plan:
                axis, width = plan
                mesh.locate(xy,axis)
                mesh.signal(width)
                counts["vehicle_signal"] += 1
            continue
        kind = row.highway if row.highway == "street_lamp" else row.amenity
        if kind not in ("bench","waste_basket","street_lamp","bicycle_parking"):
            continue
        if kind == "bicycle_parking" and tags.get("bicycle_parking") != "stands":
            continue
        idx = walk.sindex.nearest(row.geometry,return_all=False)[1,0]
        line = walk.geometry.iloc[idx]
        axis = tangent(line,row.geometry)
        side = np.array(line.interpolate(line.project(row.geometry)).coords[0])-xy
        if side @ np.array([-axis[1],axis[0]]) > 0:
            axis = -axis
        mesh.locate(xy,axis)
        if kind == "bench":
            mesh.bench(tags)
        elif kind == "waste_basket":
            mesh.bin(tags)
        elif kind == "street_lamp":
            mesh.lamp()
        else:
            mesh.hoop()
        counts[kind] += 1
    v = np.vstack(mesh.vertices).astype("float32")
    f = np.vstack(mesh.faces).astype("int32")
    mat = np.concatenate(mesh.material)
    assert len(f) == len(mat) and np.isfinite(v).all()
    from plaza import assemble as plaza_assets
    pv,pf,pm=plaza_assets(pitch)
    f=np.vstack((f,pf+len(v)))
    v=np.vstack((v,pv))
    mat=np.concatenate((mat,pm))
    model = trimesh.Trimesh(v, f, process=False)
    assert model.is_volume and model.is_watertight and model.is_winding_consistent
    assert model.nondegenerate_faces().all() and model.unique_faces().all()
    pieces = model.split(only_watertight=False)
    assert all(part.is_volume for part in pieces)
    assert len(pieces) == len(mesh.faces)+3
    # Detect geometrically coincident faces irrespective of vertex indexing.
    _, ids = np.unique(v,axis=0,return_inverse=True)
    assert len(np.unique(np.sort(ids[f],axis=1),axis=0)) == len(f)
    assert min(mesh.foundations) >= .299
    if pitch!=8:
        return v,f,mat
    np.savez_compressed("derived/furniture.npz",v=v,f=f,mat=mat)
    with np.load("derived/furniture.npz") as check:
        assert np.array_equal(check["v"],v) and np.array_equal(check["f"],f) and np.array_equal(check["mat"],mat)
    report = dict(assets=counts, vertices=len(v), triangles=len(f), closed_positive_solids=len(pieces),
                  minimum_foundation_depth_m=round(min(mesh.foundations),4),
                  signal_nodes_omitted=int((points.highway=="traffic_signals").sum())-counts["vehicle_signal"])
    print(report)
    Path("reports").mkdir(exist_ok=True)
    Path("reports/furniture.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    assemble()
