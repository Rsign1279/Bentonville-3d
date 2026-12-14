#!/usr/bin/env bash
# Lay out only project-rendered files. Private photos have no path into this script.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p .tmp
work=$(mktemp -d "$PWD/.tmp/sheets.XXXXXXXX")
names=(crystal_dusk crystal_day bcc_entry bcc_pool bhs_aerial bhs_entry west_court)
captions=('Crystal Bridges    /    North galleries at dusk' 'Crystal Bridges    /    Copper roofs'
  'Community Center    /    Drop-off canopy' 'Community Center    /    Natatorium and fountain'
  'Bentonville High    /    Campus and stadium' 'Bentonville High    /    Tiger entrance'
  'West High    /    Bus court')
base=( -background '#142826' -fill '#fcf8eb' -font DejaVu-Sans -pointsize 19 )
for i in "${!names[@]}"; do
  id=${names[$i]}
  printf -v n '%02d' "$((i+1))"
  convert "${base[@]}" -size 1152x58 -gravity West -fill '#ead8a2' "label:    $n     ${captions[$i]}" "$work/band$n.png"
  montage "docs/campuses/${id}_before.jpg" "docs/campuses/${id}_after.jpg" \
          -background '#142826' -tile 2x1 -geometry '566x+5+0' "$work/pair$n.png"
  convert "$work/band$n.png" "$work/pair$n.png" -append "$work/view$n.png"
  convert "docs/campuses/cycles/$id.jpg" -resize 1152x "$work/cyc$n.png"
  convert "$work/band$n.png" "$work/cyc$n.png" -append "$work/render$n.png"
done
convert "${base[@]}" -font DejaVu-Sans-Bold -pointsize 21 -gravity West -size 576x64 \
        'label:   BEFORE     /    03' 'label:   AFTER     /    04' +append "$work/head.png"
convert "$work/head.png" "$work"/view*.png -append -quality 93 docs/campus-comparison.jpg
convert "$work"/render*.png -append -quality 93 docs/campus-plates.jpg
identify docs/campus-{comparison,plates}.jpg
