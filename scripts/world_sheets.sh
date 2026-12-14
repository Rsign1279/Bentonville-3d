#!/usr/bin/env bash
# QA contact sheet. Only the 12 benchmark frames are inputs.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p .tmp
out=$(mktemp -d "$PWD/.tmp/street-sheets.XXXXXXXX")
names=(central twining interstate square yards hills)
labels=('East Central Avenue' 'Southwest Twining Road' 'Interstate 49' 'Bentonville Square' 'Clarendon Heights' 'Ozark foothills')
for i in "${!names[@]}"; do
  k=${names[$i]}
  montage "docs/world/${k}_before.jpg" "docs/world/${k}_after.jpg" \
    -background '#122827' -tile 2x1 -geometry '680x+3+0' "$out/$k.png"
  convert -size 1372x54 xc:'#122827' -font DejaVu-Sans -pointsize 20 -fill '#d9e5dd' \
    -annotate +14+35 "Before     /     ${labels[$i]}" -fill '#fbdf9a' \
    -annotate +700+35 "After     /     ${labels[$i]}" "$out/$k.png" -append "$out/row$i.png"
done
convert "$out"/row?.png -append -quality 93 -strip docs/world-comparison.jpg
identify -format '%wx%h %f\n' docs/world-comparison.jpg
