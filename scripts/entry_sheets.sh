#!/usr/bin/env bash
# Two views of the same building in each row, using the original browser captures.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source_dir=${1:-docs/entries}
ids=(17493 17508 17526 17424)
labels=('Café & bakery' 'Math classroom' 'Project studio' 'Apartment lobby')
for id in "${ids[@]}"; do
  for frame in street inside; do
    [[ $(identify -ping -format '%wx%h' "$source_dir/$id-$frame.jpg") == 1184x666 ]]
  done
done
for i in "${!ids[@]}"; do
  id=${ids[$i]}
  montage "$source_dir/$id-street.jpg" "$source_dir/$id-inside.jpg" \
    -background '#122827' -tile 2x1 -geometry '680x+3+0' miff:- |
  convert -size 1372x54 xc:'#122827' -font DejaVu-Sans -pointsize 20 -fill '#d9e5dd' \
    -annotate +14+35 "Street     /     $id     /     ${labels[$i]}" -fill '#fbdf9a' \
    -annotate +700+35 "Inside     /     $id     /     ${labels[$i]}" miff:- -append miff:-
done | convert miff:- -append -strip -quality 93 docs/entries-comparison.jpg
identify -format '%wx%h %f\n' docs/entries-comparison.jpg
