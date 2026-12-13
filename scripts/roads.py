"""Extract public OSM layers and optional municipal reference inventories.

Run from project root after limits.geojson has been acquired. Cached downloads
are reused. To refresh use a separate clean project directory.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import shutil
import time
from urllib.parse import urlencode
from urllib.request import urlopen

import geopandas as gpd
import osmium as osm
import shapely as sh

from georef import project
from limits import limits

RAW = Path("raw")
OUT = Path("derived")
CRS = 26915
PBF = RAW/"arkansas.osm.pbf"
URL = "https://download.geofabrik.de/north-america/us/arkansas-261212.osm.pbf"
EXPECTED = "2501e29455ce687b25d782fa6d9e899e893007cdcb369f1c68846cccc87a4f10"
BASE = "https://gis.bentonvillear.com/arcgis/rest/services/"
LAYERS = {
    "centerlines": ("Transportation/NewWorldCenterlines18/MapServer/0",
                    "FullStreetName,Road_Width,LANES,SURFACE_TYPE,FUNC_CLASS,ONEWAY"),
    "trees": ("Parks/Parks_Recreation18/MapServer/0",
              "NAME,GENUS,SPECIES,HEIGHT,TRUNKHEIGHT,DIAMETER,CANOPYSHP,CONDITION"),
    "trails": ("Parks/Parks_Recreation18/MapServer/158",
               "prim_name,trlwidth,surftype,trltyptxt,lighting,facdescrip"),
}


def boundary():
    return limits()


def municipal(city, layer):
    path, fields = LAYERS[layer]
    cache = RAW / ("roads26915_"+layer)
    cache.mkdir(exist_ok=True)
    bounds = gpd.GeoSeries([city], crs=CRS).to_crs(4326).total_bounds
    q = dict(where="1=1", geometry=",".join(map(str, bounds)),
             geometryType="esriGeometryEnvelope", inSR=4326,
             outSR=CRS, outFields="OBJECTID,"+fields,
             orderByFields="OBJECTID", f="geojson", resultRecordCount=1000)
    features = []
    while True:
        q["resultOffset"] = len(features)
        target = cache / f'{len(features)}.geojson'
        if target.exists():
            data = json.loads(target.read_bytes())
        else:
            for attempt in range(4):
                try:
                    with urlopen(BASE + path + "/query?" + urlencode(q), timeout=90) as response:
                        data = json.load(response)
                    if "features" not in data:
                        raise ValueError(data.get("error"))
                    target.write_text(json.dumps(data))
                    break
                except (OSError, ValueError) as exc:
                    if attempt == 3:
                        raise
                    print(layer, exc, flush=True)
                    time.sleep(2 ** attempt)
        features.extend(data["features"])
        if not data["features"] or not data.get("exceededTransferLimit"):
            break
        if len(features) > 40000:
            raise ValueError("pagination failed")
    frame = gpd.GeoDataFrame.from_features(features, crs=CRS)
    assert not frame.OBJECTID.duplicated().any()
    frame = frame.loc[frame.geometry.intersects(city)].copy()
    # Keep full reference geometries to avoid creating false intersection nodes.
    assert len(frame) > 0
    print(layer, len(features), "in bounds", len(frame), "intersect city",
          frame.notna().sum().to_dict(), flush=True)
    frame.to_parquet(OUT/f"{layer}.parquet", index=False)


FIELDS = {
    "osmbuildings": "building building:part name height building:levels min_height roof:shape roof:height building:material building:colour roof:colour addr:housenumber addr:street",
    "roads": "name highway lanes width surface bridge tunnel layer oneway footway cycleway bicycle access lit sidewalk service maxspeed tracktype",
    "water": "name natural water waterway landuse",
    "woods": "name natural landuse leisure leaf_type leaf_cycle",
    "landuse": "name landuse natural amenity leisure surface",
    "pois": "name natural highway tourism amenity place historic man_made species genus height diameter_crown",
}
FIELDS["parts"] = FIELDS["osmbuildings"]
ALIASES = {"building:levels": "levels", "building:material": "material", "building:colour": "colour"}


def obtain(source):
    if source.is_file():
        return
    if shutil.disk_usage(".").free < 2**30:
        raise OSError("At least 1 GiB free space needed")
    temp = source.with_suffix(".partial")
    with urlopen(URL, timeout=180) as response, temp.open("wb") as handle:
        shutil.copyfileobj(response, handle)
        if response.length not in (None, 0):
            raise IOError("Incomplete state extract")
    temp.rename(source)


def read_osm(city, source):
    factory = osm.geom.WKBFactory()
    stream = osm.FileProcessor(str(source)).with_areas().with_filter(
        osm.filter.KeyFilter("name", "highway", "building", "building:part",
                             "water", "waterway", "natural", "landuse", "leisure",
                             "amenity", "tourism", "historic", "place", "man_made"))
    bounds = gpd.GeoSeries([city], crs=CRS).to_crs(4326).total_bounds
    west, south, east, north = bounds
    window = sh.box(*bounds)
    sh.prepare(window)
    print("OSM replication", stream.header.get("osmosis_replication_timestamp"), flush=True)
    data = collections.defaultdict(list)
    rejects = collections.Counter()
    raw_buildings = {}
    for item in stream:
        tags = item.tags
        try:
            if item.is_node():
                x, y = item.location.lon, item.location.lat
                if not (west <= x <= east and south <= y <= north):
                    continue
                geom = sh.Point(x, y)
                oid = f"n{item.id}"
                layers = ["pois"]
            elif item.is_way() and "building" in tags and tags.get("building") != "no" and item.is_closed():
                # Some closed ways are rejected by libosmium's area assembler.
                # Preserve nearby raw rings for a topology repair pass.
                first = item.nodes[0]
                if west-0.02 <= first.lon <= east+0.02 and south-0.02 <= first.lat <= north+0.02:
                    raw_buildings[f"w{item.id}"] = (dict(tags), [(n.lon,n.lat) for n in item.nodes])
                continue
            elif item.is_way() and "highway" in tags and tags.get("area") != "yes":
                geom = sh.from_wkb(factory.create_linestring(item))
                if not window.intersects(geom):
                    continue
                oid = f"w{item.id}"
                layers = ["roads"]
            elif item.is_area():
                if "building" in tags or "building:part" in tags:
                    first = next(iter(item.outer_rings()))[0]
                    if not (west-0.02 <= first.lon <= east+0.02 and
                            south-0.02 <= first.lat <= north+0.02):
                        continue
                geom = sh.from_wkb(factory.create_multipolygon(item))
                if not window.intersects(geom):
                    continue
                oid = ("w" if item.from_way() else "r")+str(item.orig_id())
                layers = []
                if tags.get("building", "no") != "no":
                    layers.append("osmbuildings")
                if tags.get("building:part", "no") != "no":
                    layers.append("parts")
                if tags.get("natural") == "water" or tags.get("waterway") == "riverbank" or tags.get("landuse") in ("reservoir", "basin"):
                    layers.append("water")
                if tags.get("natural") in ("wood", "scrub") or tags.get("landuse") in ("forest", "orchard"):
                    layers.append("woods")
                if "landuse" in tags or "leisure" in tags or "amenity" in tags or "natural" in tags:
                    layers.append("landuse")
            else:
                continue
        except (RuntimeError, osm.InvalidLocationError, StopIteration, IndexError) as error:
            rejects[type(error).__name__] += 1
            continue
        if layers:
            mapping = dict(tags)
            for layer in layers:
                row = {ALIASES.get(key, key.replace(":", "_")): mapping.get(key)
                       for key in FIELDS[layer].split()}
                row.update(osm_id=oid, tags=json.dumps(mapping, ensure_ascii=False), geometry=geom)
                data[layer].append(row)
    print("State objects rejected", dict(rejects), flush=True)
    assembled = {r["osm_id"] for r in data["osmbuildings"]}
    for oid, (mapping, coords) in raw_buildings.items():
        if oid in assembled or len(coords) < 4:
            continue
        parts = sh.get_parts(sh.make_valid(sh.Polygon(coords)))
        for part in parts:
            if part.geom_type != "Polygon" or part.is_empty or not window.intersects(part):
                continue
            print("Repaired closed way", oid)
            row = {ALIASES.get(key, key.replace(":", "_")): mapping.get(key)
                   for key in FIELDS["osmbuildings"].split()}
            row.update(osm_id=oid, tags=json.dumps(mapping, ensure_ascii=False), geometry=part)
            data["osmbuildings"].append(row)
    for layer in FIELDS:
        if not data[layer]:
            print(layer, "absent", flush=True)
            continue
        frame = project(gpd.GeoDataFrame(data[layer], crs=4326))
        frame.geometry = frame.geometry.make_valid()
        frame = frame.loc[frame.intersects(city)].copy()
        if layer in ("roads", "water", "woods", "landuse"):
            frame = gpd.clip(frame, city, keep_geom_type=True)
        frame = frame.explode(ignore_index=True)
        expected = "Point" if layer == "pois" else ("LineString" if layer == "roads" else "Polygon")
        frame = frame.loc[(frame.geom_type == expected) & ~frame.is_empty].copy()
        assert frame.is_valid.all() and not frame.empty, layer
        print(layer, frame.osm_id.nunique(), "objects", len(frame), "parts", flush=True)
        frame.to_parquet(OUT/f"{layer}.parquet", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["osm", "city"])
    parser.add_argument("--pbf", type=Path, default=PBF)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    clip_area = boundary()
    if args.only != "city":
        if args.pbf == PBF:
            obtain(PBF)
        with args.pbf.open("rb") as handle:
            checksum = hashlib.file_digest(handle, "sha256").hexdigest()
        print("State SHA256", checksum, flush=True)
        if args.pbf == PBF and checksum != EXPECTED:
            raise ValueError("State extract differs from the build. Use --pbf OTHER_FILE to update.")
        read_osm(clip_area, args.pbf)
    if args.only != "osm":
        for name in LAYERS:
            municipal(clip_area, name)
