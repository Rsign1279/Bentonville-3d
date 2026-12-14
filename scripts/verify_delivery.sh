#!/usr/bin/env bash
# Clone without local shortcuts, verify the project assets and render a test frame.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
base=$PWD
url='https://github.com/Rsign1279/Bentonville-3d.git'
case "${1:---local}" in
    --local) source_repo=$base ;;
    --remote|--publish) source_repo=$url ;;
    *) echo 'Usage: bash scripts/verify_delivery.sh [--local|--remote|--publish]' >&2; exit 2 ;;
esac
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
ref=$(git rev-parse HEAD)
export TMPDIR=$base/.tmp XDG_CACHE_HOME=$base/.cache XDG_CONFIG_HOME=$base/.config
export GIT_TERMINAL_PROMPT=0
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
if [[ -x .venv/bin/python ]]; then py=$base/.venv/bin/python; else py=python3; fi
py=${PYTHON:-$py}
"$py" -c 'import shutil,sys
if not __debug__ or shutil.disk_usage(".").free<2_000_000_000:
    sys.exit("Python assertions and at least 2 GB free space are required.")
import trimesh,jsonschema,numpy,PIL,scipy'
git fsck --full
git lfs fsck
if [[ ${1:-} == --publish ]]; then
    test "$(git remote get-url origin)" = "$url"
    test "$(git remote get-url --push origin)" = "$url"
    "${GITLEAKS:-gitleaks}" git --redact --no-banner --log-opts="main"
    git -c lfs.concurrenttransfers=2 lfs push --all origin main
    git push origin main:refs/heads/main
fi
if [[ $source_repo == "$url" ]]; then
    git ls-remote "$url" refs/heads/main | grep -F "$ref"
fi
target=$(mktemp -d .tmp/verified.XXXXXXXX)
GIT_LFS_SKIP_SMUDGE=1 git clone --branch main --no-local "$source_repo" "$target"
cd "$target"
test "$(git rev-parse HEAD)" = "$ref"
git lfs install --local
git lfs pull origin
git lfs fsck
git fsck --full
test -z "$(git status --porcelain)"
"$py" scripts/realtime_check.py
"$py" scripts/realism_check.py --delivery
"$py" scripts/realism_gallery.py --check
"$py" scripts/interiors_gallery.py --check
"$py" scripts/interior_uses.py --check
"$py" scripts/verify_interiors.py
"$py" scripts/indoor_check.py
"$py" scripts/creeks.py --check
"$py" scripts/water_city.py --check
"$py" scripts/blend_water_check.py
"$py" scripts/tide_gallery.py --check
"$py" scripts/water_delivery.py
"$py" scripts/check_campus_models.py
"$py" scripts/campus_delivery.py
"$py" scripts/ozark_maps.py --check
"$py" scripts/ridge.py --check
"$py" scripts/world_glb.py --check
"$py" scripts/world_delivery.py
"$py" scripts/volume6.py --check
"$py" scripts/entries_glb.py --check
"$py" scripts/entries_check.py
"$py" scripts/stream_package.py
"$py" scripts/assemble_building.py --check
open_master() {
    "${BLENDER:-blender}" -b -t "${THREADS:-3}" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 "$@"
}
open_master -P scripts/open_check.py
open_master -P scripts/render.py -- --width 544 --samples 2 --folder "$PWD/.tmp/verification" downtown
"$py" -c 'from PIL import Image
img=Image.open(".tmp/verification/downtown.jpg")
img.load()
assert img.size==(544,340) and max(hi-lo for lo,hi in img.getextrema())>50'
test -z "$(git status --porcelain)"
git status -sb
git log -1 --oneline
echo "CLEAN OPEN PASS $ref from $source_repo in $target"
