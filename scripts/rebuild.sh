#!/usr/bin/env bash
# Reproduce the model and its numeric checks in a dedicated working copy.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

stages=(sources terrain buildings landmarks vegetation materials depth realtime world master controls sandbox)
first=sources
last=sandbox
check=0
offline=0
pbf=()
usage() {
    cat <<'HELP'
Usage: bash scripts/rebuild.sh [--offline] [--preflight] [--pbf raw/FILE.osm.pbf]
                               [--from STAGE] [--through STAGE]
Stages in order:
  sources terrain buildings landmarks vegetation materials depth realtime world master controls sandbox
The selected range is inclusive. Start with --preflight to check the environment
without rebuilding. Use --offline only with a populated project cache.
An actual rebuild replaces generated models and reports in this working copy.
See docs/rebuild.md and docs/WORLD_BUILD.md for cache and tool requirements.
The world stage needs built terrain, roads and the base real-time export.
The sandbox stage can also run directly from a materialized LFS checkout.
HELP
}
fail() { printf 'Rebuild stopped: %s\n' "$*" >&2; exit 2; }
while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --offline) offline=1 ;;
        --preflight) check=1 ;;
        --from|--through|--pbf)
            (($# >= 2)) || fail "Missing argument to $1"
            case "$1" in
                --from) first=$2 ;;
                --through) last=$2 ;;
                --pbf) pbf=(--pbf "$2") ;;
            esac
            shift ;;
        *) fail "Unknown option $1" ;;
    esac
    shift
done

stage_index() {
    local i
    for i in "${!stages[@]}"; do
        if [[ ${stages[i]} == "$1" ]]; then printf '%d' "$i"; return; fi
    done
    fail "Unknown stage $1"
}
start=$(stage_index "$first")
finish=$(stage_index "$last")
((start <= finish)) || fail 'The starting stage is after the ending stage'
selected() { local i; i=$(stage_index "$1"); ((start <= i && i <= finish)); }
if (("${#pbf[@]}" > 0)); then
    selected sources || selected world || fail '--pbf applies only to sources or world'
    [[ -s ${pbf[1]} && ${pbf[1]} == raw/* && ${pbf[1]} != *..* ]] ||
        fail 'Supply a local, nonempty file under raw/'
fi

if [[ -z ${PYTHON:-} && -x .venv/bin/python ]]; then PYTHON=.venv/bin/python; fi
PYTHON=${PYTHON:-python3}
BLENDER=${BLENDER:-blender}
THREADS=${THREADS:-4}
[[ $THREADS =~ ^[1-9][0-9]*$ ]] || fail 'THREADS must be a positive integer'
command -v "$PYTHON" >/dev/null || fail "Missing $PYTHON"
if selected landmarks; then command -v inkscape >/dev/null || fail 'Missing Inkscape'; fi
if selected sources || selected controls; then
    command -v pdftotext >/dev/null || fail 'Missing Poppler pdftotext'
fi
if selected master; then command -v "$BLENDER" >/dev/null || fail "Missing $BLENDER"; fi
if selected world || selected master || selected sandbox; then
    command -v node >/dev/null || fail 'Missing Node.js. See docs/WORLD_BUILD.md.'
    (cd sandbox && node --input-type=module - <<'JS'
import {crc32} from 'node:zlib';
import {createRequire} from 'node:module';
import {existsSync} from 'node:fs';
const require=createRequire(import.meta.url);
if(typeof crc32!=='function'||typeof atob!=='function')throw Error('Use a current Node.js release');
for(const m of ['three','@dimforge/rapier3d-compat','esbuild'])require.resolve(m);
for(const m of ['@fontsource-variable/manrope','@fontsource/ibm-plex-mono'])
  if(!existsSync('node_modules/'+m+'/LICENSE'))throw Error('Install the sandbox packages');
console.log('Sandbox packages found, Node',process.version);
JS
    ) || fail 'Install dependencies with npm ci --prefix sandbox.'
fi

# Direct generated application state and scratch space into the working copy.
export TMPDIR="$PWD/.tmp" XDG_CACHE_HOME="$PWD/.cache" XDG_CONFIG_HOME="$PWD/.config"
export XDG_DATA_HOME="$PWD/.tmp/share" MPLCONFIGDIR="$PWD/.cache/matplotlib"
export BLENDER_USER_CONFIG="$PWD/.config/blender" PYTHONDONTWRITEBYTECODE=1
export PROJ_NETWORK=OFF OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
printf 'Selected %s through %s, offline=%d\n' "$first" "$last" "$offline"

# Reserve 20% of the initial free bytes. Check before each new operation.
reserve=$("$PYTHON" -c 'import shutil; print(shutil.disk_usage(".").free // 5)')
disk_guard() {
    "$PYTHON" - "$reserve" "${1:-0}" <<'PY'
import shutil, sys
free = shutil.disk_usage('.').free
reserve, needed = map(int,sys.argv[1:])
if free <= reserve + needed:
    raise SystemExit(f'Insufficient free space. Available {free/1e9:.2f} GB, '
                     f'reserve {reserve/1e9:.2f} GB, next allocation {needed/1e9:.2f} GB.')
PY
}

"$PYTHON" - "$offline" "${pbf[1]:-raw/arkansas.osm.pbf}" "${stages[@]:start:finish-start+1}" <<'PY'
from importlib import import_module, metadata
import json
from pathlib import Path
import shutil
import sys

offline, pbf, *stages = sys.argv[1:]
first = stages[0]
if not __debug__:
    raise SystemExit('Disable Python optimization so all assertions run.')
if sys.version_info < (3,11):
    raise SystemExit('Use Python 3.12. The scripts rely on hashlib.file_digest.')
errors = []
for line in Path('requirements.txt').read_text().splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    name, expected = line.split('==')
    try:
        actual = metadata.version(name)
        if actual != expected:
            print('Version differs from tested release:', name, actual, 'expected', expected)
    except metadata.PackageNotFoundError:
        errors.append('Missing package ' + name)
if errors:
    raise SystemExit('\n'.join(errors) + '\nInstall requirements.txt into the project environment.')
for module in ('numpy scipy pandas PIL shapely pyproj rasterio pyogrio geopandas trimesh osmium '
               'requests mapbox_earcut laspy lazrs pyarrow matplotlib cv2 jsonschema').split():
    import_module(module)
print('Project Python', sys.version.split()[0], 'verified imports')
disk = shutil.disk_usage('.')
print(f'Disk free {disk.free/1e9:.2f} GB of {disk.total/1e9:.2f} GB')
if first == 'sources':
    nodes = json.loads(Path('reports/ept_nodes.json').read_text())
    tiles = json.loads(Path('reports/dsm.json').read_text())['tiles']
    recent = {k for k,v in tiles.items() if v['year']>2015}
    if not nodes or not recent:
        errors.append('Incomplete LiDAR selection manifests')
    print('Pinned EPT nodes', len(nodes), 'recent tiles', len(recent))
    if disk.free < (5.5e9 if offline=='1' else 12e9) or disk.used / disk.total > .70:
        errors.append('Insufficient acquisition space. See docs/rebuild.md.')
    extra = {p.stem for p in Path('raw/lidar').glob('*') if p.suffix in ('.npz','.laz')} - recent
    if extra:
        errors.append('Extra modern tiles would change the pinned mosaic. Use a fresh build directory.')
    if offline == '1':
        required = ['raw/city26915.geojson', pbf, 'raw/naip_sites.json',
                    'raw/buildings/agio26915_count.json', 'raw/controls/inventory.geojson']
        required += [f'raw/roads26915_{key}/0.geojson' for key in ('trees','trails','centerlines')]
        for quad in ('023113001','023113010'):
            required.extend([f'raw/chm-{quad}.tif', f'raw/buildings/{quad}.csv.gz'])
        required += [f'raw/ept/{k}.laz' for k in nodes]
        required += [f'raw/lidar/{k}.laz' for k in recent]
        missing = [f for f in required if not Path(f).is_file() or Path(f).stat().st_size == 0]
        if missing:
            errors.append(f'{len(missing)} missing cached inputs. First missing file: {missing[0]}')
        for pattern in ('elevation/*.npy','ADOP2023/*.jpg','controls/*.pdf','naip/*.jpg'):
            if not any(Path('raw').glob(pattern)):
                errors.append('No cached files under raw/' + pattern)
# A resume starts after upstream stages and needs their local intermediates.
inputs = {
    'terrain': 'dem.tif roads.parquet pois.parquet',
    'buildings': 'dem.tif dsm.tif dsm2015.tif osmbuildings.parquet ms.parquet agio.parquet ortho.tif',
    'landmarks': 'buildings.parquet ground8.npz dem.tif dsm.tif dsm2015.tif landmarks.json',
    'vegetation': 'buildings.parquet chm.tif dem.tif dsm.json references/index.json roads.parquet',
    'materials': 'ground8.npz ortho.tif roads.parquet water.parquet landmarks.json dem.tif',
    'depth': 'clarendon_2025.tif community_2025.tif ground8.npz ground32.npz ortho.tif structures.npz modeled.parquet trees.npz dsm.tif',
    'world': 'ground32.npz west_ground.npz roads.parquet centerlines.parquet pois.parquet water.parquet buildings.parquet modeled.parquet clarendon_footprints.geojson full_trees.npz streetscape.npz naip_2025.tif dem.tif',
    'master': 'Ozarks8.glb streets8.npz dem.tif west.npz full_trees.npz understory.npz west8.npz west_ground8.npz west_details8.npz places8.npz streetscape8.npz corridors8.npz standing.npz current_trees.npz bcc8.npz bcc_shell8.npz bcc_site8.npz clarendon8.npz clarendon_roads8.npz clarendon_trim8.npz paving8.npz water8.npz markings8.npz facade_depth8.npz infill8.npz remaining.npz ground8.npz structures.npz routes.npz unresolved.npz trees.npz tree0.npz furniture.npz styles.json',
    'realtime': 'dem.tif full_trees.npz grove.npz west.npz west_ground.npz west_details.npz places.npz streetscape.npz corridors.npz current_trees.npz bcc.npz bcc_shell.npz bcc_site.npz clarendon.npz clarendon_roads.npz clarendon_trim.npz paving.npz water.npz markings.npz facade_depth.npz infill.npz ground32.npz structures.npz modeled.parquet trees.npz styles.json',
    'controls': 'ground8.npz ground32.npz structures.npz modeled.parquet routes.npz ortho.tif references/index.json',
}
for name in inputs.get(first,'').split():
    if not (Path('derived') / name).is_file():
        errors.append('Missing upstream intermediate derived/' + name)
def require_file(name):
    p = Path(name)
    if not p.is_file() or p.stat().st_size == 0:
        errors.append('Missing input '+name)
    elif p.stat().st_size < 256 and p.read_bytes().startswith(b'version https://git-lfs'):
        errors.append('Git LFS pointer still present in '+name+'. Run git lfs pull.')
if 'world' in stages and offline=='1':
    require_file('raw/ozarks/relief.tif')
if 'world' in stages and 'sources' not in stages:
    require_file(pbf)
    require_file('raw/city26915.geojson')
if first=='world':
    for name in ('realtime/Bentonville.glb','realtime/BentonvilleWater.glb','realtime/BentonvilleCampuses.gltf',
                 'reports/campuses.json','reports/streetscape.json','reports/drive.json','reports/furniture.json',
                 'reports/tours.json','reports/cameras.json'):
        require_file(name)
    for site in ('crystal','bcc','bhs','west'):
        require_file('realtime/campuses/'+site+'.glb')
if first in ('master','controls','sandbox') and set(stages).intersection({'master','sandbox'}):
    for kind in ('asphalt','walk','stucco','metal'):
        for channel in ('color','normal','orm'):
            require_file(f'realtime/finishes/{kind}-{channel}.jpg')
if first=='master':
    require_file('realtime/Ozarks.glb')
if 'sandbox' in stages:
    require_file('gallery/clarendon.jpg')
    for name in ('interior_layouts','interior_uses','rooms'):
        require_file('reports/'+name+'.json')
    if 'world' not in stages:
        for name in ('reports/verges.bin','reports/ridge.bin','reports/traffic.json','reports/habitat.bin',
                     'realtime/Bentonville.glb','realtime/Creeks.glb'):
            require_file(name)
        for site in ('crystal','bcc','bhs','west'):
            require_file('realtime/campuses/'+site+'.glb')
if first in ('master','realtime','sandbox') and not any(Path('master/tiles').glob('*.jpg')):
    errors.append('Run the materials stage to generate master/tiles.')
if 'controls' in stages and offline == '1' and not Path('raw/controls/inventory.geojson').is_file():
    errors.append('Missing cached survey inventory in raw/controls.')
if set(stages).intersection({'materials','master','realtime','sandbox'}):
    for f in Path('master/tiles').glob('*'):
        if f.is_file() and f.stat().st_size < 256 and f.read_bytes().startswith(b'version https://git-lfs'):
            errors.append("Fetch LFS texture data with git lfs pull --include='master/tiles/*'.")
            break
if errors:
    raise SystemExit('\n'.join(errors))
PY
if selected master; then
    "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode --python-exit-code 1 \
        --python-expr 'import bpy,numpy; assert bpy.app.build_options.cycles; print("Cycles and NumPy ready", bpy.app.version_string)'
fi
printf 'Preflight passed.\n'
if ((check)); then exit 0; fi

mkdir -p raw derived master/finishes master/tiles reports realtime gallery
stage=preparation
trap 'printf "Stopped in stage %s near line %d. Retain caches and resume with --from %s.\n" "$stage" "$LINENO" "$stage" >&2' ERR
run_py() {
    local script="scripts/$1.py"
    shift
    printf '\n>>> %s %s\n' "$script" "$*"
    disk_guard
    if ((offline)); then
        # Prevent requests and urllib from falling through to the network on cache misses.
        "$PYTHON" -c '
from pathlib import Path
import runpy, sys
def deny(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise SystemExit("Offline mode blocked a network request. Restore the input cache.")
sys.addaudithook(deny)
sys.argv = sys.argv[1:]
sys.path[0] = str(Path(sys.argv[0]).resolve().parent)
runpy.run_path(sys.argv[0], run_name="__main__")
' "$script" "$@"
    else
        "$PYTHON" "$script" "$@"
    fi
}
run_blender() {
    disk_guard 150000000
    "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode --python-exit-code 1 -P "$@"
}

for ((i=start; i<=finish; i++)); do
    stage=${stages[i]}
    printf '\n========== %s ==========\n' "$stage"
    case "$stage" in
        sources)
            run_py georef
            run_py limits
            # Canopy checks for 10 GB before its first uncached transfer.
            disk_guard 1500000000
            run_py canopy
            run_py roads "${pbf[@]}"
            run_py index_map
            run_py buildings --fetch
            run_py landmarks
            run_py references
            run_py controls --survey-only
            disk_guard 2200000000
            run_py elevation
            if ((!offline)); then run_py elevation_check; fi
            disk_guard 2100000000
            run_py ortho
            run_py inventory
            disk_guard 1200000000
            run_py ept --selection reports/ept_nodes.json
            run_py lidar --mode historical
            run_py lidar --mode download --selection reports/dsm.json
            run_py lidar --mode assemble
            "$PYTHON" -c 'import json; from pathlib import Path
if json.loads(Path("reports/dsm.json").read_text()) != json.loads(Path("derived/dsm.json").read_text()):
    raise SystemExit("DSM inventory differs from the reference. Check source dates and coverage.")'
            ;;
        terrain)
            run_py surface
            run_py street_assets
            run_py audit ground8 ground32 furniture
            run_py lidar_check
            ;;
        buildings)
            run_py buildings
            run_py ortho_check
            ;;
        landmarks)
            run_py landmark_detail --lidar
            run_py courthouse
            run_py walmart_museum
            run_py structures
            run_py audit structures
            run_py landmark_check
            ;;
        vegetation)
            run_py forest
            ;;
        materials)
            disk_guard 500000000
            run_py refreshed_imagery --city
            run_py texture_tiles
            run_py procedural
            run_py audit tree0 tree1 tree2 tree3 tree4
            run_py cameras
            ;;
        depth)
            run_py paving
            run_py water
            run_py creeks
            run_py markings
            run_py facade_depth
            if ((offline)); then run_py infill --offline; else run_py infill; fi
            if ((offline)); then run_py changes --offline; else run_py changes; fi
            run_py clarendon_roads --fetch
            if ((offline)); then run_py clarendon --offline; else run_py clarendon; fi
            run_py clarendon_roads
            run_py bcc
            run_py bcc_site
            run_py clarendon_trim
            run_py refresh
            if ((offline)); then
                run_py pass1_references --offline
                test -s raw/west/383000_4026000.laz || fail 'Missing cached West High 3DEP survey'
            else
                run_py pass1_references
            fi
            run_py west_cloud
            run_py west
            run_py corridors
            run_py streetscape
            run_py places
            run_py drive
            run_py plantings
            run_py understory
            run_py bake_grove
            run_py tours
            run_py depth
            run_py verify_infill
            run_py ground_visits
            ;;
        realtime)
            run_py realtime
            run_py realtime_check --dimensions reports/dimensions.csv
            run_py water_city
            run_py campus_models
            run_py check_campus_models
            ;;
        world)
            disk_guard 550000000
            run_py ozark_maps
            if ((offline)); then run_py ridge --offline; else run_py ridge; fi
            run_py traffic
            run_py verges "${pbf[@]}"
            run_py world_ground
            node sandbox/export_world.mjs
            run_py world_glb --pack
            run_py world_glb --check --pack
            node sandbox/check_ozarks.mjs --layer
            node sandbox/check_ozarks.mjs
            node sandbox/check_ozarks.mjs --packed
            mkdir -p .tmp/p2
            node sandbox/shells.mjs
            run_py volume6
            run_py pressure6 --build
            node sandbox/export6.mjs
            run_py entries_glb --pack
            run_py entries_glb --check --pack
            ;;
        master)
            # A full realtime build already created both sets of campus layers.
            if ! selected realtime; then run_py campus_models --layers; fi
            run_blender scripts/sky.py
            for part in relief buildings pavement main; do run_blender scripts/blend.py -- "$part"; done
            run_py blend_water_creeks
            run_blender scripts/blend_water.py -- build
            run_blender scripts/blend_interiors.py -- build
            run_blender scripts/blend_landmark4.py -- build
            run_blender scripts/blend_world5.py -- build
            node sandbox/export6.mjs --master
            run_blender scripts/blend_entries6.py -- build
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_interiors.py -- attach
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_water.py -- attach
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_landmark4.py -- attach
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_world5.py -- attach
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_entries6.py -- attach
            "$BLENDER" -b -t "$THREADS" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py -- --reference
            ;;
        controls)
            run_py registration
            run_py ortho_pairs
            run_py controls
            run_py coverage
            run_py overlap_check
            run_py reference_maps
            ;;
        sandbox)
            disk_guard 700000000
            for detail in woodland verges traffic motoring occlusion contacts; do
                node "sandbox/check_${detail}.mjs"
            done
            node sandbox/build.mjs --offline
            run_py package_sandbox
            [[ $(wc -c < packages/BentonvilleSandbox.zip) -lt 100000000 ]] ||
                fail 'The portable ZIP exceeds the repository size target.'
            cp -- packages/BentonvilleSandbox.zip sandbox/BentonvilleSandbox.zip
            cmp -- packages/BentonvilleSandbox.zip sandbox/BentonvilleSandbox.zip
            ;;
    esac
    disk_guard
    printf 'Completed stage %s.\n' "$stage"
done
