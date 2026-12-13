"""External comparisons for street nodes, survey marks, and structure heights.

See docs/controls.md. Run from the repository root after the geometry build.
"""
import argparse
import itertools
import json
import re
import shutil
import subprocess
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import shapely

RAW = Path('raw/controls')
IN = Path('derived')
OUT = Path('reports')
CONTROL = ('https://gis.bentonvillear.com/arcgis/rest/services/Planning/'
           'Community_Development23/MapServer/19/query?where=1%3D1&'
           'outFields=ID,LABEL,LINK&outSR=26915&f=geojson')
SHEET = 'https://gis.bentonvillear.com/mgweb/linkedcontent/GPSpoints/'
N = 64


def cache(url, path):
    if path.exists():
        return path
    for attempt in range(4):
        try:
            result = requests.get(url, timeout=40)
            result.raise_for_status()
            data = result.content
            if path.suffix == '.pdf' and not data.startswith(b'%PDF'):
                raise ValueError('Expected a GPS data sheet')
            if path.suffix == '.geojson' and 'features' not in result.json():
                raise ValueError('Invalid GPS control inventory')
            path.write_bytes(data)
            break
        except (requests.RequestException, ValueError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    return path


def gps():
    RAW.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(RAW).free < 500 * 1024**2:
        raise RuntimeError('Insufficient space for survey sheets')
    points = gpd.read_file(cache(CONTROL, RAW / 'inventory.geojson')).to_crs(26915)
    names = [Path(urlsplit(u).path).name for u in points.LINK]
    assert all(re.fullmatch(r'[0-9]+[A-Z]?\.pdf', s) for s in names)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda name: cache(SHEET + name, RAW / name), names))
    return points, names


def survey_marks():
    """Use elevation printed on the survey sheet, never a GIS point z value."""
    from pyproj import Transformer
    from limits import limits
    poly = limits()
    points, names = gps()
    tx = Transformer.from_crs(3433, 26915, always_xy=True)
    rows = []
    for row, filename in zip(points.itertuples(), names):
        text = subprocess.check_output(
            ['pdftotext', '-layout', str(RAW / filename), '-'], text=True)
        assert 'NAVD 88' in text and 'NAD 83' in text and 'Survey Feet' in text
        monument = re.search(r'MONUMENT #(\w+)', text)[1]
        assert monument == filename[:-4]
        date = re.search(r'Date:\s*(\d+/\d+/\d+)', text)[1]
        e, n = [float(re.search(r'\b'+k+r':\s*([\d,]+\.\d+)', text)[1].replace(',', ''))
                for k in 'EN']
        x, y = tx.transform(e, n)
        h = float(re.search(r'Longitude:.*West\s+(\d+\.\d+)', text)[1])
        dist = row.geometry.distance(shapely.Point(x, y))
        rows.append(dict(mark=monument, date=date, x=x, y=y, survey_m=h*1200/3937,
                         inventory_offset_m=dist, inside_city=bool(shapely.contains_xy(poly, x, y))))
    return pd.DataFrame(rows).sort_values('mark', ignore_index=True)


def mesh_heights(points, pitch):
    """Evaluate triangles from the saved, origin-relative terrain mesh."""
    from ground import ground
    from limits import ORIGIN
    xy = np.asarray(points[['x', 'y']])
    sw = np.floor(xy / pitch) * pitch
    with np.load(IN / f'ground{pitch}.npz') as mesh:
        vertices = mesh['v']
        faces = mesh['f'][:int(mesh['nf'])]
    corners = vertices[faces[::2, 0], :2]
    values = []
    for pt, anchor in zip(xy, sw):
        target = anchor - ORIGIN[:2]
        match = np.flatnonzero((corners[:,0] == target[0]) & (corners[:,1] == target[1]))
        assert len(match) == 1, 'Missing or duplicate terrain cell'
        second = int((pt - anchor)[0] < (pt - anchor)[1])
        tri = vertices[faces[2 * match[0] + second]].astype(float) + ORIGIN
        weights = np.linalg.solve(np.vstack([tri[:, :2].T, np.ones(3)]), np.r_[pt, 1])
        assert np.min(weights) >= -1e-6, 'Control lies outside triangle'
        values.append(weights @ tri[:, 2])
    assert np.allclose(values, ground(*xy.T, pitch), atol=1e-4, rtol=0)
    return np.array(values)


def terrain():
    marks = survey_marks()
    marks = marks.loc[marks.inside_city].reset_index(drop=True)
    marks['mesh_m'] = mesh_heights(marks, 8)
    marks['lod_m'] = mesh_heights(marks, 32)
    marks['lod_abs_m'] = (marks.lod_m - marks.survey_m).abs()
    marks['signed_m'] = marks.mesh_m - marks.survey_m
    marks['abs_m'] = marks.signed_m.abs()
    assert marks.mesh_m.between(200, 600).all()
    marks.to_csv(OUT / 'terrain_controls.csv', index=False, float_format='%.6f')
    return marks


ABBR = dict(NORTH='N', SOUTH='S', EAST='E', WEST='W', NORTHEAST='NE', NORTHWEST='NW',
            SOUTHEAST='SE', SOUTHWEST='SW', STREET='ST', ROAD='RD', DRIVE='DR',
            BOULEVARD='BLVD', AVENUE='AVE', CIRCLE='CIR', LANE='LN', COURT='CT',
            TERRACE='TER', PLACE='PL', PARKWAY='PKWY', HIGHWAY='HWY', TRAIL='TRL',
            SQUARE='SQ', CROSSING='XING', POINT='PT', RIDGE='RDG', WAY='WAY',
            GROVE='GRV', ESTATES='EST', CREEK='CRK', MOUNTAIN='MTN', GARDENS='GDNS')


def junctions(data, field):
    """Map exact shared vertices to their unique pair of normalized road names."""
    from limits import limits
    assert data.crs.to_epsg() == 26915
    poly = limits()
    shapely.prepare(poly)
    nodes = defaultdict(Counter)
    for line, name in zip(data.geometry, data[field]):
        if not name or pd.isna(name):
            continue
        name = ' '.join(ABBR.get(w, w) for w in re.findall(r'[A-Z0-9]+', name.upper()))
        for a, b in itertools.pairwise(line.coords):
            if a != b:
                nodes[a][name] += 1
                nodes[b][name] += 1
    by_pair = defaultdict(list)
    for xy, arms in nodes.items():
        if len(arms) == 2 and sum(arms.values()) >= 3 and shapely.contains_xy(poly, *xy):
            by_pair[tuple(sorted(arms))].append(xy)
    return {key: v[0] for key, v in by_pair.items() if len(v) == 1}


def spread(points):
    """Start near the center, then maximize distance from the selected set."""
    assert len(points) >= N
    pts = np.asarray(points[['x','y']], float)
    index = np.argmin(((pts - pts.mean(axis=0))**2).sum(axis=1))
    d2 = np.full(len(pts), np.inf)
    selection = []
    for _ in range(N):
        selection.append(int(index))
        d2 = np.minimum(d2, ((pts - pts[index])**2).sum(axis=1))
        d2[index] = -1
        index = np.argmax(d2)
    assert len(set(selection)) == N
    return points.iloc[selection].copy()


def street_controls():
    osm = gpd.read_parquet(IN/'roads.parquet')
    classes = ('residential', 'tertiary', 'secondary', 'primary', 'unclassified', 'trunk')
    roads = junctions(osm[osm.highway.isin(classes)], 'name')
    refs = junctions(gpd.read_parquet(IN/'centerlines.parquet'), 'FullStreetName')
    pairs = pd.DataFrame([(*k, *roads[k], *refs[k]) for k in sorted(roads.keys() & refs.keys())],
                         columns=['street1','street2','x','y','city_x','city_y'])
    from limits import ORIGIN
    from scipy.spatial import cKDTree
    with np.load(IN / 'routes.npz') as mesh:
        vertices = mesh['v'][:, :2].astype(float) + ORIGIN[:2]
    distances, indices = cKDTree(vertices).query(pairs[['x', 'y']].to_numpy())
    assert distances.max() < .001, 'A named junction did not reach the route mesh'
    pairs[['x', 'y']] = vertices[indices]
    sample = spread(pairs)
    for frame in (sample, pairs):
        frame['east_m'] = frame.x - frame.city_x
        frame['north_m'] = frame.y - frame.city_y
        frame['error_m'] = np.hypot(frame.east_m, frame.north_m)
        frame['under_2m'] = frame.error_m < 2
    sample.to_csv(OUT / 'street_controls.csv', index=False, float_format='%.6f')
    return sample, pairs


def landmark_controls():
    """Measure exposed footprint vertices at all matched OSM-built landmarks."""
    landmarks = json.loads((IN/'landmarks.json').read_text())
    from limits import ORIGIN
    buildings = gpd.read_parquet(IN / 'modeled.parquet').set_index('identifier')
    with np.load(IN / 'structures.npz') as data:
        modeled_xy = data['v'][:,:2].astype(float) + ORIGIN[:2]
    reference = gpd.read_parquet(IN / 'ms.parquet').set_index('identifier')
    rows = []
    for site in landmarks:
        key = site['source']
        if key not in buildings.index:
            continue
        b = buildings.loc[key]
        if b.source != 'OSM' or pd.isna(b.ms_id):
            continue
        target = reference.loc[b.ms_id].geometry.exterior
        vertices = np.asarray(b.geometry.exterior.coords[:-1])
        roof = modeled_xy[b.v0:b.v0+b.n_roof]
        selected = set()
        for direction, signs in [('NE',(1,1)),('NW',(-1,1)),('SW',(-1,-1)),('SE',(1,-1))]:
            ix = int(np.argmax(vertices @ signs))
            if ix in selected:
                continue
            selected.add(ix)
            offsets = np.linalg.norm(roof-vertices[ix], axis=1)
            assert offsets.min() < .001, 'A landmark corner differs from the stored mesh'
            x, y = roof[np.argmin(offsets)]
            dv = np.linalg.norm(np.asarray(target.coords) - (x,y), axis=1).min()
            de = target.distance(shapely.Point(x,y))
            rows.append(dict(site=site['name'], footprint=key, ms_id=b.ms_id,
                             corner=direction, x=x, y=y,
                             nearest_vertex_m=dv, nearest_edge_m=de, under_2m=dv < 2))
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / 'landmark_controls.csv', index=False, float_format='%.6f')
    return frame


def wall_controls(vertices, faces, roof_idx, rows):
    """Test exact wall/terrain edge crossings, including interior court walls."""
    from ground import ground
    from surface import split_terrain_edges
    roof = np.zeros(len(vertices), dtype=bool)
    roof[roof_idx] = True
    walls = faces[roof[faces].sum(axis=1)==2]
    edges = walls[roof[walls]].reshape(-1,2)
    pair = vertices[edges]
    xy, ix = split_terrain_edges(pair[:,:,:2].reshape(-1,2), np.arange(len(edges)).repeat(2))
    row = np.searchsorted(rows.v0.to_numpy(), edges[:,0], side='right')-1
    start = pair[:,0]
    step = pair[:,1]-start
    length2 = np.sum(step[:,:2]**2, axis=1)
    assert length2.min() > 0
    param = np.sum((xy-start[ix,:2])*step[ix,:2],axis=1)/length2[ix]
    roof_z = start[ix,2] + param*step[ix,2]
    z = ground(*xy.T)
    base_z = rows.base_z.to_numpy()[row[ix]]
    hanging = np.unique(row[ix][base_z >= z])
    buried = np.unique(row[ix][roof_z <= z])
    return dict(wall_edges=len(edges), wall_probe_count=len(ix),
                max_gap_under_wall_m=float(max(0,np.max(base_z-z))),
                structures_with_wall_gaps=rows.identifier.iloc[hanging].tolist(),
                max_buried_wall_top_m=float(max(0,np.max(z-roof_z))),
                structures_with_buried_wall_tops=rows.identifier.iloc[buried].tolist())


def measured_model():
    """Read actual saved roof elevations and check the mesh-to-attribute link."""
    from ground import ground
    from limits import ORIGIN
    rows = gpd.read_parquet(IN / 'modeled.parquet')
    assert rows.crs.to_epsg()==26915 and rows.identifier.is_unique
    with np.load(IN / 'structures.npz') as data:
        vertices = data['v'].astype(float) + ORIGIN
        faces = data['f']
    n = rows.n_roof.to_numpy(int)
    v0 = rows.v0.to_numpy(int)
    assert (n >= 3).all() and n.sum()*2 == len(vertices)
    assert np.array_equal(v0, 2*(np.cumsum(n) - n))
    # Each object stores one roof followed by the same XY vertices at the
    # foundation. Reconstruct both and test their actual vertical intervals.
    roof_idx = np.arange(n.sum()) + np.repeat(v0//2,n)
    top = vertices[roof_idx]
    base = vertices[roof_idx + np.repeat(n,n)]
    assert np.array_equal(top[:,:2],base[:,:2]) and (top[:,2]>base[:,2]).all()
    floor_error = np.abs(base[:,2] - np.repeat(rows.base_z.to_numpy(),n))
    assert np.max(floor_error) < 1e-4
    grade = ground(*top[:,:2].T)
    depth = grade-base[:,2]
    clearance = top[:,2]-grade
    above = np.maximum.reduceat(clearance, v0//2)
    below = np.maximum.reduceat(depth, v0//2)
    assert np.all(below > 0), 'A foundation lies entirely above sampled terrain'
    # Linear interpolation at p75 within each independently sorted roof.
    roof_z = np.empty(len(rows))
    for j,(i,size) in enumerate(zip(v0//2,n)):
        values = np.sort(top[i:i+size,2])
        lo, weight = divmod((size-1)*.75, 1)
        roof_z[j] = (1-weight)*values[int(lo)] + weight*values[int(lo)+1]
    d = np.abs(roof_z - rows.top_z.to_numpy())
    rows['height'] = roof_z - rows.grade_z
    assert np.isfinite(rows.height).all() and rows.height.min() > 0
    report = dict(structures=len(rows), roof_vertices=int(n.sum()),
                  max_z_difference_from_recorded_top_m=float(d.max()),
                  count_z_difference_above_1mm=int((d > .001).sum()),
                  max_z_difference_from_recorded_base_m=float(floor_error.max()),
                  foundations_above_terrain_at_all_vertices=int((below<=0).sum()),
                  foundations_above_terrain_at_any_vertex=int((np.minimum.reduceat(depth,v0//2)<0).sum()),
                  roofs_at_or_below_terrain_at_all_vertices=int((above<=0).sum()),
                  roofs_at_or_below_terrain_at_any_vertex=int((np.minimum.reduceat(clearance,v0//2)<=0).sum()))
    report.update(wall_controls(vertices, faces, roof_idx, rows))
    print(report)
    (OUT/'solid_controls.json').write_text(json.dumps(report,indent=2)+'\n')
    return rows


def height_controls(model):
    """Compare LiDAR-derived heights against previously unused Microsoft heights."""
    assert model.crs.to_epsg() == 26915
    available = model.height_source.isin(['lidar', 'lidar2015']) & model.ms_height.gt(0)
    model = model.loc[available].sort_values('identifier').copy()
    points = model.geometry.representative_point()
    model['x'], model['y'] = points.x, points.y
    positive = pd.DataFrame(model[['identifier','height_source','x','y','height','ms_height']])
    positive = positive.rename(columns={'height':'model_m','ms_height':'ms_m'})
    usable = positive.loc[positive.ms_m >= 1.8].copy()
    selected = spread(usable)
    for frame in (positive, usable, selected):
        frame['signed_m'] = frame.model_m - frame.ms_m
        frame['abs_m'] = frame.signed_m.abs()
        frame['pct'] = 100 * frame.abs_m / frame.ms_m
        frame['under_10pct'] = frame.pct < 10
        assert np.isfinite(frame.pct).all()
    selected.to_csv(OUT / 'height_controls.csv', index=False, float_format='%.6f')
    return selected, usable, positive


def temporal_controls(model):
    """A second acquisition comparison in the recent LiDAR coverage area."""
    old = gpd.read_parquet(IN / 'buildings.parquet').set_index('identifier')
    model = model.loc[model.height_source.eq('lidar')].copy()
    model['ept2015_m'] = model.identifier.map(old.lidar2015_height)
    model = model.loc[model.ept2015_m.ge(1.8)].sort_values('identifier').copy()
    points = model.geometry.representative_point()
    model['x'], model['y'] = points.x, points.y
    all_pairs = pd.DataFrame(model[['identifier','x','y','height','ept2015_m']])
    all_pairs = all_pairs.rename(columns={'height':'model_m'})
    sampled = spread(all_pairs) if len(all_pairs) >= N else all_pairs.copy()
    for frame in (all_pairs, sampled):
        frame['signed_m'] = frame.model_m - frame.ept2015_m
        frame['abs_m'] = frame.signed_m.abs()
        frame['pct'] = 100 * frame.abs_m / frame.ept2015_m
        frame['under_10pct'] = frame.pct < 10
        assert np.isfinite(frame.pct).all()
    sampled.to_csv(OUT / 'lidar_comparison.csv', index=False, float_format='%.6f')
    return sampled, all_pairs


def stats(label, series, threshold=None):
    values = np.asarray(series)
    assert len(values) > 0 and np.isfinite(values).all()
    result = dict(measure=label, n=len(values), mean=values.mean(),
                  p50=np.median(values), p95=np.quantile(values, .95),
                  max=np.max(values), rms=np.sqrt(np.mean(values**2)))
    if threshold is not None:
        result['strict_threshold'] = threshold
        result['passing'] = int((values < threshold).sum())
    return result



def control_map(street, selected):
    """Two equal-scale, north-up panels with unshifted model coordinates."""
    from html import escape
    from limits import limits
    geom = limits().simplify(10, preserve_topology=True)
    scale = .027
    x0, y0, x1, y1 = geom.bounds
    cx, cy = (x0+x1)/2, (y0+y1)/2
    colors = ['#087463', '#b73e1b']
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="1020" '
           'viewBox="0 0 1240 1020" role="img" aria-labelledby="title des">',
           '<title id="title">Bentonville control point comparisons</title>',
           '<desc id="des">North-up maps of differences from city streets and Microsoft height estimates.</desc>',
           '<rect width="1240" height="1020" fill="#f5f5ef"/>',
           '<g font-family="DejaVu Sans,Arial,sans-serif" fill="#132e35">']

    def label(x, y, text, size=17, weight=400, fill='#132e35'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{fill}">{escape(text)}</text>')

    def marker(x, y, passed):
        if passed:
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.7" fill="{colors[0]}" '
                       'stroke="white" stroke-width="1.4"/>')
        else:
            svg.append(f'<path d="M{x:.1f},{y-7.3:.1f}l7.3,7.3 -7.3,7.3 -7.3,-7.3Z" '
                       f'fill="{colors[1]}" stroke="white" stroke-width="1.4"/>')

    label(42, 42, 'BENTONVILLE    /    ARKANSAS', 17, 700, '#087463')
    label(40, 92, 'Where the model and reference data differ', 40, 700)
    label(42, 130, 'Each map shows 64 sites selected by spatial spread before measuring differences.', 20)
    marker(48, 169, True)
    label(64, 175, 'Below threshold')
    marker(260, 169, False)
    label(276, 175, 'At or above threshold')
    label(1012, 175, 'North up   /   UTM 15N', 15, 400, '#37545a')
    panels = [(street, 'Street intersections', 'City centerlines', 'error_m', 2, ' m'),
              (selected, 'Building heights', 'Microsoft height estimates', 'pct', 10, '%')]
    for x, (frame, title, ref, field, cut, unit) in zip([32, 630], panels):
        svg.append(f'<rect x="{x}" y="201" width="578" height="720" rx="8" fill="#fff"/>')
        label(x+26, 246, title, 28, 700)
        label(x+26, 279, ref, 18, 400, '#37545a')
        count = int((frame[field] < cut).sum())
        label(x+26, 311, f'{count} of 64 below {cut}{unit}', 19, 700, colors[0])
        label(x+316, 311, f'Median   {frame[field].median():.2f}{unit}', 18, 700)

        def screen(e, n):
            return x+289+(e-cx)*scale, 622-(n-cy)*scale

        for poly in geom.geoms:
            path = []
            for ring in [poly.exterior, *poly.interiors]:
                path.append('M'+' '.join('%.1f,%.1f' % screen(*pt) for pt in ring.coords)+'Z')
            svg.append('<path d="' + ''.join(path) + '" fill-rule="evenodd" '
                       'fill="#e2ebe7" stroke="#8da49f" stroke-width="1"/>')
        for _, p in frame.iterrows():
            marker(*screen(p.x, p.y), p[field] < cut)
        svg.append(f'<path d="M{x+423} 882v6h108v-6" stroke="#132e35" fill="none" stroke-width="2"/>')
        label(x+456, 873, '4 km', 15)
    label(40, 960, 'Differences reflect survey dates, mapping methods and feature matching. The height reference is an estimate.', 17)
    label(40, 994, 'City of Bentonville GIS   /   © OpenStreetMap contributors   /   Microsoft Global ML Building Footprints   /   USGS 3DEP',
          15, 400, '#37545a')
    svg.append('</g></svg>')
    (OUT / 'control_map.svg').write_text('\n'.join(svg)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--survey-only', action='store_true',
                        help='Download and inspect monument sheets without computing residuals')
    options = parser.parse_args()
    if options.survey_only:
        print(survey_marks().to_string(index=False))
        return
    OUT.mkdir(exist_ok=True)
    marks = terrain()
    street, roads = street_controls()
    landmarks = landmark_controls()
    model = measured_model()
    selected, usable, positive = height_controls(model)
    control_map(street, selected)
    rows = [
        stats('Street sample, m', street.error_m, 2),
        stats('All unique junctions, m', roads.error_m, 2),
        stats('Terrain at marks, m', marks.abs_m),
        stats('Coarse terrain at marks, m', marks.lod_abs_m),
        stats('Landmark to MS vertex, m', landmarks.nearest_vertex_m, 2),
        stats('Landmark to MS edge, m', landmarks.nearest_edge_m, 2),
        stats('Height sample, m', selected.abs_m),
        stats('Height sample, %', selected.pct, 10),
        stats('All accepted MS comparisons, %', usable.pct, 10),
        stats('All positive MS comparisons, %', positive.pct, 10),
    ]
    temporal, temporal_all = temporal_controls(model)
    if len(temporal):
        rows.append(stats('New vs 2015 LiDAR sample, %', temporal.pct, 10))
        rows.append(stats('New vs 2015 LiDAR all, %', temporal_all.pct, 10))
    data = pd.DataFrame(rows)
    data['passing'] = data.passing.astype('Int64')
    data.to_csv(OUT / 'control_summary.csv', index=False, float_format='%.6f')
    print(data.to_string(index=False))
    print('Street median east and north residuals (m)', street.east_m.median(),
          street.north_m.median())
    print('Terrain / height signed mean differences (m)', marks.signed_m.mean(),
          selected.signed_m.mean())


if __name__ == '__main__':
    main()
