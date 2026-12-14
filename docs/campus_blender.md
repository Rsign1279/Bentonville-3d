# Architecture studies in Blender

Keep the Git LFS checkout together. Open [Bentonville.blend](../master/Bentonville.blend) in Blender 4.3.2. The original outdoor scene includes the linked **10   Campus facades** collection. The collection visibility switch lets you compare the additions against the earlier city geometry. The [standalone library](../master/Campuses.blend) isolates the additions for editing. Its surroundings, terrain and original walls are in the master.

## Choose a camera

Select **Campus studies** from the scene menu. In the Outliner expand **11   Campus cameras** and select a camera by name. Each name begins with **Study ·** followed by an ID from the table. Press Ctrl Numpad 0 to activate the selected camera and F12 to render. The table gives the resolution and lighting used for each [city view](campuses/cycles). Set the output resolution to follow the aspect of each shot. The rendering script below does this automatically.

| Camera ID | Resolution | Frame | View |
|---|---:|---:|---|
| [crystal_dusk](campuses/cycles/crystal_dusk.jpg) | 1200 × 800 | 2 | The illuminated museum spans and forest |
| [crystal_day](campuses/cycles/crystal_day.jpg) | 1200 × 800 | 1 | The pond and gallery roofs from above |
| [bcc_entry](campuses/cycles/bcc_entry.jpg) | 1200 × 675 | 1 | The Community Center arrival canopy |
| [bcc_pool](campuses/cycles/bcc_pool.jpg) | 1200 × 675 | 1 | The brick natatorium and waterslide |
| [bhs_aerial](campuses/cycles/bhs_aerial.jpg) | 1200 × 900 | 1 | The high school and its surroundings |
| [bhs_entry](campuses/cycles/bhs_entry.jpg) | 1200 × 900 | 1 | The high school entrance |
| [west_court](campuses/cycles/west_court.jpg) | 1200 × 543 | 1 | The West High courtyards and bus loop |

In this scene frame 1 gives daylight, frame 2 gives dusk and frame 3 gives night. The direct sun, Nishita sky, cloud colors and illuminated windows change with the frame. The cloud layer is an original procedural sky background. The compositor uses atmospheric distance, diffuse-guided smoothing and gentle glow. The original outdoor scene retains its earlier two lighting frames. The room and aquatic scenes keep their own camera and lighting rigs.

These compositions estimate the viewpoints of the seven supplied references. Their exact cameras, dates, lenses and exposures are unknown. The photographs are excluded from the materials and repository. Terrain spacing, the age of the mapped outlines and the illustrative architectural detail all affect the match. See the [source ledger](../SOURCES.md) and [credits](../CREDITS.md).

## Geometry in the campus library

The four mesh objects contain 14,414 solid parts. The 98 material slots include 18 emissive finishes with keyed intensities. Fourteen packed image maps supply reusable surface patterns.

| Collection | Solid parts | Triangles | Material slots |
|---|---:|---:|---:|
| Campus · crystal | 3,748 | 77,944 | 25 |
| Campus · bcc | 3,283 | 63,636 | 25 |
| Campus · bhs | 4,478 | 67,604 | 25 |
| Campus · west | 2,905 | 58,584 | 23 |
| Total | 14,414 | 267,768 | 98 |

## Rebuild and verify

Run the commands from the project root. To check or render an existing LFS checkout only the first two commands are necessary.

```bash
blender -b -t 3 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
blender -b -t 3 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_landmark4.py -- render --width 1200 --samples 16
```

Pass `--views crystal_day bcc_pool` after the render arguments to select just those cameras. Add `--light night --out .tmp/campus-night` to render a separate set without replacing the gallery.

The following source build requires the existing [terrain and city caches](rebuild.md) and the project Python environment. It updates the generated assets. Keep the previously verified builds under version control.

```bash
python scripts/campus_models.py
blender -b -t 3 --factory-startup --offline-mode --python-exit-code 1 -P scripts/blend_landmark4.py -- build
blender -b -t 3 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_landmark4.py -- attach
blender -b -t 3 --factory-startup --offline-mode master/Campuses.blend --python-exit-code 1 -P scripts/blend_landmark4.py -- check --reference
blender -b -t 3 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

The [builder](../scripts/blend_landmark4.py) reads four generated 8 m terrain variants and compares every imported triangle corner with the unsplit source indices. It restores those indices, retaining the imported face materials and UV corners. That avoids both open shading seams and accidental welding of adjacent objects. It checks that each edge belongs to exactly two faces oriented in opposite directions. Texture maps live inside the library and are shared by digest and color space.

The [fresh-file test](../scripts/open_check.py) checks the linked geometry, face and UV hashes, camera positions, viewing directions, vertical fields of view, lighting data and packed image bytes. The 8 m source digests and triangle counts come from the [generation record](../reports/campuses.json). The validator compares map bytes with their independent copies in the 32 m real-time files. Both builds use the same local metre origin in NAD83 / UTM zone 15N. The 8 m and 32 m figures describe the underlying terrain grids.
