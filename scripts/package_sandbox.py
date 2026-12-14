"""Run after npm run offline --prefix sandbox to check both builds and write a portable ZIP."""

import base64
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / '.tmp/sandbox-public'
HTML = ROOT / 'packages/BentonvilleWalk.html'
ARCHIVE = HTML.with_name('BentonvilleSandbox.zip')
CHUNK = 6 * 1024 * 1024
GUIDE = """Bentonville 3D sandbox

Extract this ZIP and open BentonvilleWalk.html in a current desktop browser with WebGL 2.
The page includes the city model and works offline. Give it a moment to load.

Press L or choose Landmark views for seven angles on four campuses. Choose
Day, Dusk or Night. Select Enter building to go inside, then Exit to return.
Choose a place from the menu at the top. Select Walk to explore at street level or
Fly for an aerial view. Drag to look around. Move with WASD or the touch joystick.
In flight, use Q to descend and E to climb. Press R to reset the selected view.
Select Swim or press M for water destinations. At the Community Center choose
Enter pool. Use T to change strokes, Q to dive and E to surface. X heads for
the nearest exit. Escape returns to the entry view. Depths are illustrative.
Choose Drive or press V near a mapped city street. Use W and S to drive and
reverse, A and D to choose turns, and Space to brake. Press N for night lighting.
Press C while driving to switch between the chase view and the driver's seat.
Open Graphics to choose Auto, Low, Medium, High or Ultra. Start with Auto.
Street activity, vehicles and yard details illustrate the neighborhoods.
Traffic schedules and decorative fittings are estimates.
For Bentonville West High School, select its campus from the destination menu.
This separate site in Centerton is outside the city. Use Walk or Fly there.
Select a building and choose Enter building. Use Exit or Escape to return.
Press B and choose a featured interior, or enter any numbered building.
Use the room menu or [ and ] to move between rooms. Open shell returns to the
footprint. Rooms are original illustrations. Actual room locations, headroom,
furniture and private layouts are unknown. Schools and BCC are safe zones.
Use the building icon or B to visit by number or enter the nearest building.
Walk straight through a front door to enter without opening a menu. Walk back
through the exit or press Esc to leave. Press G to approach a door and I
for the indoor lights. The directory retains an outline survey mode.
Previously unmeasured buildings use estimated geometry and example rooms.
The lot menu gives direct access to all 72 homes at Clarendon Heights.
The four city projects listed for 2027 are estimates. Aerial photography is from July 2025.
Click or tap a modeled part to inspect its dimensions in meters.

The dimensions describe the model. Some details are approximate or missing.
See SOURCES.md and CREDITS.md for data rights and photographic references.

If your device limits local HTML, see the local server guide at
https://github.com/Rsign1279/Bentonville-3d/tree/main/sandbox
"""


def config(page):
    text = page.decode('utf-8')
    marker = 'window.explorer='
    return json.JSONDecoder().raw_decode(text, text.index(marker) + len(marker))[0]


def check_world(label, cfg):
    """Verify data from which the browser reconstructs the Pass 5 meshes."""
    reports = ROOT / 'reports'
    traffic = json.loads((reports / 'traffic.json').read_bytes())
    roads = {str(row[0]) for row in cfg['drive']['ways']}
    if (traffic != cfg['traffic'] or set(traffic['widths']) != roads or
            not traffic['controls'] or not traffic['paths']):
        raise ValueError(f'{label} incomplete road widths, walking paths or traffic controls')
    parked = json.loads((reports / 'streetscape.json').read_bytes())['vehicles_local_e_n_deg_paint']
    if cfg['parked'] != parked or len(parked) != 182:
        raise ValueError(f'{label} parked car transforms differ from the street survey')
    verges = json.loads((reports / 'verges.json').read_bytes())
    for key in ['ridge', 'verges']:
        raw = base64.b64decode(cfg[key], validate=True)
        if raw != (reports / (key + '.bin')).read_bytes():
            raise ValueError(f'{label} stale {key} data')
        if key == 'ridge' and len(raw) != 201 * 201 * 2:
            raise ValueError(f'{label} incomplete relief grid')
        if key == 'verges' and (hashlib.sha256(raw).hexdigest() != verges['sha256'] or
                len(raw) != verges['bytes'] or len(raw) != verges['stride'] * sum(verges['counts'].values())):
            raise ValueError(f'{label} invalid verge inventory')
    images = {kind+'-'+channel for kind in ('asphalt', 'walk', 'stucco', 'metal')
              for channel in ('color', 'normal', 'orm')}
    if set(cfg['finishes']) != images:
        raise ValueError(f'{label} incomplete material maps')
    for key in images:
        source = ROOT / 'realtime' / 'finishes' / (key + '.jpg')
        if base64.b64decode(cfg['finishes'][key], validate=True) != source.read_bytes():
            raise ValueError(f'{label} stale texture {key}')
    print(label, 'verified', len(roads), 'road widths,', len(traffic['paths']),
          'paths,', len(traffic['controls']), 'controls,', len(parked), 'parked vehicles,',
          sum(verges['counts'].values()), 'fittings, 40,401 elevation samples and 12 maps')


def check(label, cfg, expected):
    size, digest = expected['bytes'], expected['sha256']
    count = (size + CHUNK - 1) // CHUNK
    prefix = 'city-' + digest[:12] + '-'
    if (cfg['size'], cfg['prefix'], cfg['parts']) != (size, prefix, count):
        raise ValueError(f'{label} metadata differs from the GLB report')
    creek = (ROOT / 'realtime/Creeks.glb').read_bytes()
    if base64.b64decode(cfg['creeks'],validate=True)!=creek or hashlib.sha256(creek).hexdigest()!=json.loads((ROOT/'reports/creeks.json').read_bytes())['sha256']:
        raise ValueError(f'{label} creek geometry differs from its inventory')
    records=json.loads((ROOT/'reports/ground_visits.json').read_bytes())['sites']
    rooms=json.loads((ROOT/'reports/rooms.json').read_bytes())
    coverage=json.loads((ROOT/'reports/coverage.json').read_bytes())['footprints']
    if (cfg['survey']!=records or len(records)!=coverage['unknown']+1 or
            len(records)!=rooms['siteVisits'] or rooms['sha256']!=digest or
            rooms['cityBuildings']!=coverage['solid_count'] or rooms['cityBuildings']!=17411 or
            rooms['westBuildings']!=1 or rooms['tally']['west']!=1 or
            rooms['buildings']!=rooms['cityBuildings']+rooms['westBuildings'] or
            rooms['steps']!=2*rooms['buildings'] or rooms['failures']):
        raise ValueError(f'{label} visit records disagree with the saved model')
    uses=json.loads((ROOT/'reports/interior_uses.json').read_bytes())
    layout=json.loads((ROOT/'reports/interior_layouts.json').read_bytes())
    if cfg['use']!={k:uses[k] for k in ('kinds','names','heroes')} or cfg['interiors']['layout']!=layout['layout']:
        raise ValueError(f'{label} indoor room programs differ from the model')
    if len(layout['layout'])!=17412 or not all(layout['layout']) or sum(map(len,layout['layout']))!=45381:
        raise ValueError('Incomplete interior assignments')
    places = [p['id'] for p in cfg['sites'] if p['view'] == 'aerial']
    if len(cfg['plat']['lots'])!=74 or len(cfg['changes'])!=12:
        raise ValueError('Missing update records')
    if len(places) != 32 or len(set(places)) != 32:
        raise ValueError(f'{label} needs 32 unique aerial destinations')
    tours = [p['id'] for p in cfg['tours']]
    if 'tour_west' not in tours or len(set(places+tours)) != len(places)+len(tours):
        raise ValueError(f'{label} needs distinct tour destinations including West High')
    west = next(p for p in cfg['tours'] if p['id']=='tour_west')
    east, north, _ = west['target']
    if not (-7896 <= east <= -6936 and 1144 <= north <= 2104):
        raise ValueError(f'{label} West High camera points outside its terrain')
    for key, filename in [('sites','cameras'), ('tours','tours'), ('drive','drive'), ('changes','changes')]:
        if cfg[key] != json.loads((ROOT / 'reports' / (filename+'.json')).read_bytes()):
            raise ValueError(f'{label} has stale {key} data')
    if cfg['lights'] != json.loads((ROOT / 'reports/streetscape.json').read_bytes())['lights']:
        raise ValueError(f'{label} street lighting differs from the saved inventory')
    if base64.b64decode(cfg['habitat'], validate=True) != (ROOT / 'reports/habitat.bin').read_bytes():
        raise ValueError(f'{label} planting data differs from the saved inventory')
    check_world(label, cfg)
    for source in ('CREDITS.md','SOURCES.md'):
        if (ROOT / source).read_bytes().decode('utf-8') not in cfg['credit']:
            raise ValueError(f'{label} needs current {source}')
    offline = label == 'portable'
    campuses = json.loads((ROOT/'reports/campuses.json').read_bytes())
    art = cfg['campuses']['art']
    if cfg['campuses']['views'] != campuses['views'] or len(art) != 4 or set(art) != set(campuses['sites']):
        raise ValueError(f'{label} missing or stale campus views')
    if offline:
        wanted = {'391168_4025344','389120_4019200','390144_4019200','389120_4021248',
                  '390144_4021248','391168_4026368','392192_4026368','392192_4023296'}
        if set(cfg['tiles']) != wanted or set(cfg['campusData']) != set(art):
            raise ValueError('Missing offline tiles or campuses')
        for tile, encoded in cfg['tiles'].items():
            if base64.b64decode(encoded,validate=True)!=(ROOT/'master/tiles'/(tile+'.jpg')).read_bytes():
                raise ValueError(f'Stale ortho tile {tile}')
    for site, item in art.items():
        info = campuses['sites'][site]
        if any(item[k]!=info[k] for k in ('title','building','triangles')) or item['sha']!=info['sha256']:
            raise ValueError(f'Inconsistent campus inventory for {site}')
        file = f"campus-{site}-{info['sha256'][:12]}.bin"
        if item['file'] != file:
            raise ValueError(f'Inconsistent bundle path {site}')
        payload = base64.b64decode(cfg['campusData'][site],validate=True) if offline else (PUBLIC/file).read_bytes()
        actual = gzip.decompress(payload)
        if (actual!=(ROOT/'realtime/campuses'/(site+'.glb')).read_bytes() or
                hashlib.sha256(actual).hexdigest()!=info['sha256']):
            raise ValueError(f'{label} campus asset mismatch {site}')
    if offline and len(cfg['blobs']) != count:
        raise ValueError('Missing embedded chunks')
    h = hashlib.sha256()
    total = 0
    for i in range(count):
        packed = (base64.b64decode(cfg['blobs'][i], validate=True) if offline
                  else (PUBLIC / f'{prefix}{i}.bin').read_bytes())
        raw = gzip.decompress(packed)
        if len(raw) != min(CHUNK, size - total):
            raise ValueError(f'{label} chunk {i} has an unexpected length')
        total += len(raw)
        h.update(raw)
    if (total, h.hexdigest()) != (size, digest):
        raise ValueError(f'{label} reconstructed GLB differs from the original')
    print(f'{label} verified {count} gzip chunks, {total} bytes, {len(places)} aerial destinations and {len(tours)} tours, SHA-256 {digest}')


def main():
    report = json.loads((ROOT / 'reports/realtime.json').read_bytes())['readback']
    model = ROOT / 'realtime/Bentonville.glb'
    if (model.stat().st_size != report['bytes'] or
            hashlib.sha256(model.read_bytes()).hexdigest() != report['sha256']):
        raise ValueError('Source GLB differs from reports/realtime.json')
    html = HTML.read_bytes()
    index = (PUBLIC / 'index.html').read_bytes()
    for page in (html, index):
        for key in ('graphics', 'settings', 'quality', 'chase'):
            if f'id="{key}"'.encode() not in page:
                raise ValueError(f'Missing control {key}')
    served = config(index)
    portable = config(html)
    if served['campuses'] != portable['campuses'] or served['sites'] != portable['sites']:
        raise ValueError('Inconsistent camera metadata between builds')
    check('served', served, report)
    check('portable', portable, report)
    members = {HTML.name: html, 'START HERE.txt': GUIDE.encode(),
               'SOURCES.md': (ROOT / 'SOURCES.md').read_bytes(),
               'CREDITS.md': (ROOT / 'CREDITS.md').read_bytes()}
    with tempfile.TemporaryDirectory(dir=ARCHIVE.parent) as folder:
        staged = Path(folder) / ARCHIVE.name
        with zipfile.ZipFile(staged, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as z:
            for name, content in members.items():
                z.writestr(name, content)
        with zipfile.ZipFile(staged) as z:
            if z.testzip() is not None or z.namelist() != list(members):
                raise ValueError('Invalid ZIP contents')
            for name, content in members.items():
                if z.read(name) != content:
                    raise ValueError(f'ZIP readback failed for {name}')
        if staged.stat().st_size >= 100_000_000:
            raise ValueError('Offline ZIP exceeds the repository file budget')
        staged.replace(ARCHIVE)
    print(f'Validated {ARCHIVE.name} ({ARCHIVE.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
