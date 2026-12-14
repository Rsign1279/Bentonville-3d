#!/usr/bin/env bash
# Run after processing the geometry and survey references in this working copy.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export TMPDIR="$PWD/.tmp" XDG_CACHE_HOME="$PWD/.cache" XDG_CONFIG_HOME="$PWD/.config"
export MPLCONFIGDIR="$PWD/.cache/matplotlib"
mkdir -p gallery "$TMPDIR" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME"
PYTHON=${PYTHON:-.venv/bin/python}
render_views() {
    "${BLENDER:-blender}" -b -t "${THREADS:-4}" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/render.py -- "$@"
}
render_views --width 1120 --samples 12 bcc bcc_eye clarendon clarendon_eye
render_views --width 1088 --samples 12 square_eye square downtown courthouse walmart_museum museum_hotel
render_views --width 1024 --samples 10 courthouse_eye walmart_museum_eye peel_mansion crystal_bridges momentary eighth_street high_school compton_gardens home_office greenway
render_views --width 928 --samples 7 citizens_park coler cornerstone_ridge dome fairgrounds greenway_north greenway_south handcut_hollow library medicine memorial_park orchards_park osage_park slaughter_pen thaden vaughn wishing_springs
"$PYTHON" scripts/reference_maps.py
"$PYTHON" scripts/gallery.py
"${BLENDER:-blender}" -b -t "${THREADS:-4}" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/showcase.py -- --width 1008 --samples 7
"${BLENDER:-blender}" -b -t "${THREADS:-4}" --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 --python-expr 'import bpy; bpy.context.scene.frame_set(2)' -P scripts/render.py -- --width 1040 --samples 10 --folder docs/realism/night square bcc
"$PYTHON" scripts/realism_gallery.py
