"""Clarendon Heights plan, public walkways and evidence-backed additions."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import geopandas as gpd
import numpy as np
import requests
import shapely as sh
from shapely.affinity import translate
import paving

from limits import ORIGIN

OUT = Path("derived")
REPORT = Path("reports/clarendon_roads.json")
BASE = "https://gis.bentonvillear.com/arcgis/rest/services/Planning/Community_Development23/MapServer/"
BBOX = (389765,4019430,390225,4019750)
QUERIES = {
    "limits": (108,"OBJECTID = 855","SUBNAME,HTEID,OBJECTID,last_edited_date"),
    "lots": (109,"HTEID = '01029'","Subdivision,HTEID,OBJECTID,Lot_Number,Block_Number"),
    "approvals": (201,"PROJECT IN ('PP19-0004','FP20-0006')","OBJECTID,PROJECT,PCNAME,PCDATE,PCACTION,NUM_LOTS"),
    "walks": (174,"trltyptxt = 'Sidewalk'","OBJECTID,trltyptxt,trlwidth,surftype"),
    "edges": (327,"1=1","OBJECTID,trlwidth,surftype"),
}


def fetch(name):
    layer,where,fields = QUERIES[name]
    path = OUT / f"clarendon_{name}.geojson"
    if not path.exists():
        params = dict(where=where,outFields=fields,outSR=26915,f="geojson")
        if name in ("walks","edges"):
            params.update(geometry=",".join(map(str,BBOX)),geometryType="esriGeometryEnvelope",inSR=26915)
        for attempt in range(4):
            try:
                r = requests.get(f"{BASE}{layer}/query",params=params,timeout=30)
                r.raise_for_status()
                payload = r.json()
                assert payload.get("features") and not payload.get("exceededTransferLimit")
                path.write_bytes(r.content)
                break
            except (requests.RequestException,AssertionError) as exc:
                if attempt==3:
                    raise
                print(name,exc,flush=True)
                time.sleep(2**attempt)
    df = gpd.read_file(path)
    assert df.crs.to_epsg()==26915 and len(df)>0 and not df.OBJECTID.duplicated().any()
    return df


def ring(polygon):
    assert polygon.geom_type=="Polygon" and not polygon.interiors
    xy = (np.asarray(polygon.exterior.coords)[:,:2]-ORIGIN[:2])*[1,-1]
    result = np.round(xy,3)
    assert sh.Polygon(result).is_valid
    return result.tolist()


def overlay():
    boundary = fetch("limits")
    assert len(boundary)==1 and boundary.HTEID.iloc[0]=="01029"
    city = boundary.geometry.iloc[0]
    lots = fetch("lots")
    lots["number"] = lots.Lot_Number.astype(int)
    assert sorted(lots.number)==list(range(1,75))
    features = []
    for lot in lots.sort_values("number").itertuples():
        p = lot.geometry
        q = p.centroid if p.contains(p.centroid) else p.representative_point()
        features.append(dict(lot=lot.number,area_m2=round(p.area,2),
                             label=[round(q.x-ORIGIN[0],3),round(ORIGIN[1]-q.y,3)],
                             ring=ring(p)))
    return dict(boundary=ring(city),lots=features)


def plan(data):
    b = data["limits"].geometry.iloc[0]
    lots = data["lots"]
    all_lots = lots.geometry.union_all()
    approvals = []
    for item in data["approvals"].sort_values("PCDATE").itertuples():
        approvals.append(dict(project=item.PROJECT,description=item.PCNAME,
                              date=datetime.fromtimestamp(item.PCDATE/1000,timezone.utc).date().isoformat(),
                              lots=int(item.NUM_LOTS)))
    assert len(approvals)==2 and approvals[-1]["project"]=="FP20-0006"
    return dict(overlay=overlay(),area_m2=round(b.area,3),platted_m2=round(all_lots.area,3),
                lot_area_outside_m2=round(all_lots.difference(b).area,5),
                count=len(lots),approvals=approvals,
                sha256={key:hashlib.sha256((OUT/f"clarendon_{key}.geojson").read_bytes()).hexdigest() for key in data})


# Hand digitized on the July 2025 orthophoto window, x east, y south.
# The coordinates describe the visible driveway from garage to road edge.
# Source window bounds are in NAD83 / UTM 15N. The visual work grid is 3 px/m.
FRAME = (389760,4019410,390235,4019760)
APRON = {
    1:(204,201,236,202,236,245,204,243),
    2:(271,204,302,205,302,247,270,246),
    3:(346,207,374,208,374,250,345,249),
    4:(414,210,442,210,441,252,414,251),
    5:(483,213,511,213,510,255,481,254),
    6:(526,214,552,215,552,257,525,256),
    7:(621,219,648,219,648,260,620,259),
    8:(689,221,718,222,717,262,688,261),
    9:(752,223,781,224,781,265,751,264),
    10:(800,225,827,225,827,267,799,266),
    11:(895,228,923,229,922,270,894,269),
    12:(963,231,991,232,990,273,962,272),
    13:(1032,236,1059,237,1058,276,1031,275),
    14:(1099,235,1127,236,1127,279,1098,278),
    15:(1170,244,1199,257,1182,287,1153,275),
    16:(1205,266,1225,288,1194,309,1176,289),
    17:(1195,347,1227,348,1233,376,1194,376),
    18:(1193,416,1226,417,1224,445,1192,445),
    19:(1190,485,1225,486,1222,513,1189,506),
    20:(1186,521,1227,527,1215,551,1176,539),
    21:(1131,572,1155,570,1160,606,1133,609),
    22:(1060,567,1089,568,1087,609,1060,608),
    23:(992,564,1020,565,1019,606,991,605),
    24:(931,563,960,564,958,604,931,602),
    25:(885,699,921,701,921,730,884,729),
    26:(883,769,917,770,919,798,881,796),
    27:(880,838,914,839,914,868,879,867),
    28:(775,770,802,771,801,807,774,806),
    29:(707,768,735,769,734,804,706,803),
    30:(665,766,694,767,692,801,663,800),
    31:(591,763,619,764,618,800,589,799),
    32:(502,759,530,760,528,796,500,795),
    33:(432,756,461,758,459,794,430,793),
    34:(386,754,415,755,413,790,385,789),
    35:(329,743,349,749,346,791,323,787),
    36:(294,709,308,728,279,756,263,740),
    37:(233,667,277,663,280,683,236,688),
    38:(232,603,276,605,276,634,232,631),
    39:(236,512,278,513,278,543,235,541),
    40:(237,465,279,466,279,496,237,494),
    41:(241,398,282,399,281,427,240,425),
    42:(242,327,285,328,284,357,242,355),
    43:(304,320,343,321,342,352,303,350),
    44:(302,393,338,394,342,423,301,421),
    45:(300,461,339,462,337,491,299,490),
    46:(299,530,336,531,333,559,297,558),
    47:(296,598,332,600,331,630,295,628),
    48:(295,641,338,642,334,672,296,671),
    49:(523,650,567,652,567,683,523,681),
    50:(529,609,568,611,568,639,528,638),
    51:(533,513,573,514,573,544,532,542),
    52:(534,470,574,471,574,501,534,499),
    53:(536,374,579,376,578,405,536,403),
    54:(539,327,580,328,579,359,538,357),
    55:(603,332,640,333,638,363,602,362),
    56:(601,377,636,378,634,407,600,406),
    57:(598,473,633,475,632,503,597,502),
    58:(595,543,630,544,629,573,594,571),
    59:(593,612,628,613,629,643,592,641),
    60:(590,676,628,677,626,708,589,706),
    61:(817,680,860,683,860,714,816,711),
    62:(825,594,864,596,863,626,824,623),
    63:(829,525,866,526,866,555,828,553),
    64:(833,482,868,484,867,513,831,512),
    65:(836,414,871,415,870,444,834,443),
    66:(838,338,874,339,873,370,836,369),
    67:(899,328,936,329,936,357,898,356),
    68:(897,415,932,416,931,444,896,443),
    69:(894,474,930,475,930,505,893,503),
    70:(1128,466,1171,468,1170,498,1127,496),
    71:(1131,423,1173,425,1172,454,1130,452),
    72:(1133,353,1176,354,1175,385,1132,383),
}

# Supplement the earlier city survey only along visually traceable stretches.
# Width is recovered from the site's municipal sidewalk-edge survey.
SIDEWALKS = [
    (159,211,167,225,181,232,450,241),
    (158,301,164,283,177,274,263,276),
    (282,287,266,661,271,685,280,701),
    (318,285,304,651,307,679,322,705,339,718,363,724,536,731),
    (326,273,563,283),
    (578,291,560,708),
    (610,289,593,708),
    (625,285,855,293),
    (875,313,858,720,851,737,838,743,610,735),
    (912,311,895,702),
    (918,296,1136,305,1155,310,1167,328,1172,342,1163,517,1153,535,1136,542,917,534,903,529),
    (1186,286,1199,305,1206,332,1199,516),
    (893,634,887,901),
    (1159,582,915,573),
    (857,891,860,799,855,784,840,776,494,762),
    (424,760,353,757,328,751,305,737,289,716),
    (896,586,901,578,914,573),
]

# Separate access paving visible west of lots 36/37 and beside the lot 73 pad.
ACCESS = [
    (181,723,271,683,282,701,192,743),
    (1174,561,1184,555,1230,608,1240,630,1252,657,1234,666,1225,641,1213,617),
    (1237,660,1281,662,1280,702,1235,700),
]


def world(points):
    return np.array(points,dtype=float).reshape(-1,2)/[3,-3]+[FRAME[0],FRAME[3]]


def paving_surface(pitch):
    """Use the actual saved deck outlines at each LOD."""
    path = OUT / ("paving8.npz" if pitch==8 else "paving.npz")
    with np.load(path) as pack:
        v,f,m = pack["v"],pack["f"],pack["mat"]
    xx = v[:,0].astype(float)+ORIGIN[0]
    yy = v[:,1].astype(float)+ORIGIN[1]
    nearby = (xx>BBOX[0]-64)&(xx<BBOX[2]+64)&(yy>BBOX[1]-64)&(yy<BBOX[3]+64)
    ix = (m<=3)&np.any(nearby[f],axis=1)
    return sh.union_all(sh.polygons(v[f[ix],:2]+ORIGIN[:2]))


def surface_plan(data,paved):
    boundary = data["limits"].geometry.iloc[0]
    edges = data["edges"]
    edges = edges[edges.intersects(boundary)]
    walks = data["walks"]
    walks = walks[walks.intersects(boundary)]
    surveyed = edges.geometry.union_all().intersection(boundary)
    # Width comes from local surveyed edge area divided by mapped centreline length.
    length = walks.geometry.intersection(boundary).length.sum()
    width = surveyed.area / length
    lines = [sh.LineString(world(c)) for c in SIDEWALKS]
    links = sh.union_all(sh.buffer(lines,width/2,quad_segs=3))
    walk = surveyed.union(links).intersection(boundary).difference(paved.buffer(.015))
    aprons = {k:sh.Polygon(world(c)) for k,c in APRON.items()}
    service = sh.union_all([sh.Polygon(world(c)) for c in ACCESS])
    assert all(p.is_valid for p in aprons.values())
    # A continuous concrete apron can end short of the existing OSM road
    # mesh after source registration. Extend only to that near pavement edge.
    gaps = {}
    for k,p in aprons.items():
        separation = p.distance(paved)
        if separation>.01:
            assert separation<1.8
            a,b = sh.get_coordinates(sh.shortest_line(p,paved))
            dx,dy = (b-a)*(1+.03/separation)
            aprons[k] = p.union(translate(p,xoff=dx,yoff=dy)).convex_hull
            gaps[k] = round(separation,3)
    used = walk.union(paved)
    drives = sh.union_all(list(aprons.values())).difference(used.buffer(.015))
    access = service.difference(used.union(drives).buffer(.015))
    result = [walk,drives,access]
    for i,p in enumerate(result):
        parts = sh.get_parts(sh.set_precision(p,.005))
        result[i] = sh.union_all(parts[sh.area(parts)>.012])
    return result,dict(surveyed_polygons=len(edges),surveyed_concrete_segments=len(walks),
                       surveyed_area_m2=round(surveyed.area,3),surveyed_length_m=round(length,3),
                       supplemental_width_m=round(width,4),additional_walk_traces=len(lines),
                       aprons=len(aprons),additional_access_traces=len(ACCESS),road_seams_m=gaps)


def street_check(boundary,paved):
    summary = {}
    for file,field in (("centerlines","FullStreetName"),("roads","name")):
        streets = gpd.read_parquet(OUT/(file+".parquet"))
        roads = streets.loc[streets.intersects(boundary)]
        lines = roads.geometry.intersection(boundary)
        assert lines.difference(paved).length.sum() < .02
        summary[file] = dict(segments=int((lines.length>.001).sum()),
                             names=sorted(roads[field].dropna().unique()),
                             length_m=round(float(lines.length.sum()),3),
                             outside_pavement_m=round(float(lines.difference(paved).length.sum()),4))
    return summary


def trace_check(data):
    import rasterio
    from rasterio.features import geometry_mask
    lots = data["lots"].set_index("Lot_Number")
    source = OUT/"clarendon_2025.tif"
    with rasterio.open(source) as image:
        assert image.crs.to_epsg()==26915 and image.res==(.6,.6)
        rgb = image.read([1,2,3]).astype(float)
        cover,medians = [],[]
        for k,c in APRON.items():
            patch = sh.Polygon(world(c))
            cover.append(patch.intersection(lots.loc[str(k)].geometry).area/patch.area)
            mask = geometry_mask([patch],out_shape=image.shape,transform=image.transform,invert=True)
            medians.append(float(np.median(rgb[:,mask])))
    assert sorted(APRON)==list(range(1,73))
    assert min(cover)>.45
    return dict(lots_matched=len(cover),minimum_fraction_inside_assigned_lot=round(min(cover),4),
                rgb_medians_min_median_max=np.percentile(medians,[0,50,100]).tolist(),
                image_sha256=hashlib.sha256(source.read_bytes()).hexdigest())


def mesh(geom,pitch,kind):
    size=paving.TILE
    grid=paving.grid_set(pitch)
    west,south,east,north=geom.bounds
    pieces=[]
    for x in range(int(west//size)*size,int(east//size+1)*size,size):
        for y in range(int(south//size)*size,int(north//size+1)*size,size):
            subset=sh.get_parts(geom.intersection(sh.box(x,y,x+size,y+size)))
            polys=subset[sh.area(subset)>.001]
            if not len(polys):
                continue
            t=paving.triangulate(sh.multipolygons(polys),x,y,grid)
            pieces.append(np.rint((t-ORIGIN[:2])*1000).astype("i"))
    v,f,mat,stats=paving.solid(pieces,pitch,kind)
    assert abs(stats["projected_m2"]-geom.area) < .05*geom.area
    return v,f,mat,stats


def saved_check(path):
    """Check the saved closed components and independently reproject driveway faces."""
    import trimesh
    with np.load(path) as data:
        v,f,m=data["v"],data["f"],data["mat"]
    mesh=trimesh.Trimesh(vertices=v,faces=f,process=False)
    parts=mesh.split(only_watertight=False)
    assert mesh.nondegenerate_faces().all() and mesh.unique_faces().all()
    assert all(p.is_volume for p in parts)
    drive=sh.union_all(sh.polygons(v[f[m==1],:2]+ORIGIN[:2]))
    observed=[sh.Polygon(world(c)) for c in APRON.values()]
    fraction=[p.intersection(drive).area/p.area for p in observed]
    assert min(fraction)>.5
    return dict(positive_closed_parts=len(parts),minimum_volume_m3=float(min(p.volume for p in parts)),
                driveway_surfaces_matched=len(fraction),min_driveway_fraction=round(min(fraction),5),
                median_driveway_fraction=round(float(np.median(fraction)),5))


def pond_check(lots):
    """Use the existing OSM water shell once. Detect duplication or omission."""
    paths=[OUT/"water.npz",OUT/"water8.npz"]
    if not all(p.is_file() for p in paths):
        return None
    parcel=lots.set_index("Lot_Number").geometry.loc["74"]
    wet=gpd.read_parquet(OUT/"water.parquet")
    area=wet[wet.intersects(parcel)]
    faces=[]
    for p in paths:
        with np.load(p) as pack:
            vertices=pack["v"]
            centers=vertices[pack["f"]].astype(float).mean(axis=1)+ORIGIN
        faces.append(int(sh.contains_xy(parcel,*centers[:,:2].T).sum()))
    assert min(faces)>0
    return dict(source=area.osm_id.tolist(),area_m2=round(float(area.intersection(parcel).area.sum()),3),
                triangles32=faces[0],triangles8=faces[1])


def buildings_check():
    path=OUT/"clarendon_footprints.geojson"
    if not path.exists():
        return None
    roofs=gpd.read_file(path).set_index("Lot_Number")
    distances=[]
    for k,c in APRON.items():
        if k in roofs.index:
            distances.append(sh.Polygon(world(c)).distance(roofs.geometry.loc[k]))
    return dict(matched=len(distances),roof_touches=int(np.count_nonzero(np.asarray(distances)==0)),
                mean_plan_gap_m=round(float(np.mean(distances)),4),
                maximum_plan_gap_m=round(max(distances),4))


def build(data,pitch):
    paved=paving_surface(pitch)
    plan_geoms,metrics=surface_plan(data,paved)
    streets=street_check(data["limits"].geometry.iloc[0],paved)
    top_names=["Clarendon sidewalk","Clarendon driveway apron","Clarendon access paving"]
    labels=np.asarray(top_names+["Clarendon pavement foundation","Clarendon raised walk edge"])
    colors=np.array([[209,201,184],[201,195,181],[168,164,155],[117,111,99],[185,181,170]],"B")
    xyz,faces,materials=[],[],[]
    checks=[]
    n=0
    for i,(p,kind) in enumerate(zip(plan_geoms,[1,2,2])):
        v,f,m,q=mesh(p,pitch,kind)
        assert p.intersection(paved).area<.01
        q['kind']=top_names[i]
        new=np.where(m==kind,i,np.where(m==5,4,3)).astype("B")
        checks.append(q)
        xyz.append(v)
        faces.append(f+n)
        materials.append(new)
        n+=len(v)
    v,f,m=np.vstack(xyz),np.vstack(faces),np.concatenate(materials)
    path=OUT/("clarendon_roads8.npz" if pitch==8 else "clarendon_roads.npz")
    np.savez_compressed(path,v=v,f=f,mat=m,colors=colors,names=labels)
    with np.load(path) as saved:
        qa=paving.audit(saved["v"],saved["f"])
        assert np.array_equal(saved["v"],v) and np.array_equal(saved["f"],f)
        assert saved["mat"].shape==(len(f),) and saved["mat"].max()<len(labels)
        top=m<3
        coverage=sh.union_all(sh.polygons(v[f[top],:2]+ORIGIN[:2]))
    apron_hits=sum(coverage.intersects(sh.Polygon(world(c))) for c in APRON.values())
    assert apron_hits==len(APRON)
    out=dict(pitch=pitch,vertices=len(v),triangles=len(f),surfaces=checks,qa=qa,
             saved_aprons_touching_any_new_deck=int(apron_hits),source_plan=metrics,
             road_check=streets,bytes=path.stat().st_size,readback=saved_check(path))
    print(path,len(f),qa,flush=True)
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Only fetch municipal layers and validate the approved plat.")
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    data={key:fetch(key) for key in QUERIES}
    report=plan(data)
    if not args.fetch:
        report["image_check"]=trace_check(data)
        report["buildings_check"]=buildings_check()
        report["pond"]=pond_check(data["lots"])
        report["models"]=[build(data,pitch) for pitch in (32,8)]
        REPORT.write_text(json.dumps(report,separators=(",",":"))+"\n")
    print(report["approvals"])
