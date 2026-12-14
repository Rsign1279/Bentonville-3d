# Street studies in Blender

[![Southwest Twining Road in Cycles](world/cycles/twining.jpg)](world/cycles/twining.jpg)

Open [Bentonville.blend](../master/Bentonville.blend) with the rest of the Git LFS checkout in place. In Blender 4.3.2, select **Street studies** in the scene menu. Expand **13   Street cameras** in the Outliner, select a camera and press **Ctrl Numpad 0**, then **F12**. For the published views, set the resolution to 1200 × 675 and the frame to 1. Frame 2 gives dusk and frame 3 gives night.

| Camera ID | Composition | Vertical field of view | Focus |
|---|---|---:|---:|
| [twining](world/cycles/twining.jpg) | Follow a coupe on Southwest Twining Road | 48° | 7 m |
| [central](world/cycles/central.jpg) | East Central Avenue facing west | 48° | 7 m |
| interstate | Follow I-49 southeast | 48° | 7 m |
| [square](world/cycles/square.jpg) | Look across the Square toward the Walmart Museum | 58° | 22 m |
| yards | Clarendon Heights at walking height | 58° | 21 m |
| [hills](world/cycles/hills.jpg) | Look north across the Ozark foothills | 58° | 195 m |

The chase compositions use the same lane starts as the web tour, with the camera about 6.45 m behind its target and the car roughly 2.2 m below the lens. The 8 m terrain model in Blender changes the elevations slightly from the 32 m web model. Ground, road and architectural meshes remain in the project metre frame. Local coordinates are east, north and up relative to (391000, 4025000, 350) m in NAD83 / UTM 15N with NAVD88 heights.

## Edit the scene

The original city scene and **Campus studies** also show the new surfaces, street furniture and trees. The original cameras, study interiors, water scenes and lighting controls remain available.

* Open [Ozarks.blend](../master/Ozarks.blend) separately to edit the linked **12   Ozark streets and crowns** collection. The city itself belongs to the master. Each subcollection holds either individual objects or point meshes with **Placement** Geometry Nodes modifiers. A point stores a position, a rotation and a scale. Large batches default to points in the viewport. Turn on the modifier's monitor icon to preview them. F12 evaluates the full render settings.
* All 115,000 canopy sites have paired representations in the master. Within 650 m of the active camera the new foliage uses textured oak, maple, dogwood and pine templates. Beyond that distance the original five crown prototypes take over. The near and far selections are complementary. If you temporarily hide the entire new collection to compare versions, also disable the far selection on the original canopy modifiers to restore nearby crowns. For wind, adjust **Canopy breeze** on the template object. Its displacement increases with the square of normalized height and uses scene time. Extending the timeline beyond frame 3 continues the breeze at night.
* For street finishes, select **Streets** in the master. Its Geometry Nodes modifier reads the linked **Wheel path atlas**. Each matched face has a fitted road normal and offset, allowing the material to calculate tread bands in metres. Asphalt combines these bands with worn patches, fine aggregate and irregular cracks. The color, normal and packed occlusion, roughness and metallic maps come from the project's [procedural finish generator](../scripts/ozark_maps.py). Wall, road, walk and metal finishes use box projection in metre coordinates. The original mesh material indices and UVs remain intact. Grass tint and fine bump depend on the source aerial color and roughness mask.
* The street sky combines a Nishita atmosphere for illumination with procedural clouds for camera rays. A finite-angle sun casts ray-traced shadows. The compositor applies contact shading from the ambient occlusion pass, diffuse-guided filtering, distance haze and a light glow. The output uses AgX. The camera apertures are set to f/3.2. This build uses the bilateral filter on systems without Open Image Denoise.

The detail layer is an interpretation. The traffic and pedestrian poses are static samples near the three driving cameras. The moving simulation, lane following, controls and interactive lights run in the browser. Street wear, fine vegetation, finishes, vehicle colors and many domestic details are procedural. No photograph or commercial screenshot was sampled for them. See [credits](../CREDITS.md) and [data sources](../SOURCES.md) for the underlying materials, terrain and surveys.

## Reproduce or verify

Run from the repository root. A materialized checkout suffices for these commands. The second recreates the four linked gallery images above.

```bash
blender -b -t 2 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
blender -b -t 2 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_world5.py -- render --width 1200 --samples 16
```

Append `--views interstate yards --light dusk --out .tmp/street-test` to the render command to try the other two shots without changing the gallery. On systems with limited memory, render one view per process and lower the width for drafts.

For a source rebuild, use the [project pipeline](rebuild.md) in a separate checkout with the source cache populated. The [static exporter](../sandbox/export_world.mjs) builds the matching 8 m and web GLBs. Run the following stage after the city, interior, water and campus layers have been built and attached, with the road graph, street surfaces, generated finishes, real-time GLB and 8 m variant available. A fresh master is needed to reapply changes to the master materials. Running **attach** on an already attached scene verifies the existing layer.

```bash
blender -b -t 2 --factory-startup --offline-mode --python-exit-code 1 -P scripts/blend_world5.py -- build
blender -b -t 2 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_world5.py -- attach
blender -b -t 2 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_world5.py -- check --reference
blender -b -t 2 --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

The [importer](../scripts/blend_world5.py) turns the glTF instancing extension into native point placements. The reference check compares the instance arrays and object poses with the 8 m source. The regular open check verifies the linked library, mesh and point hashes, six camera poses, tree-site correspondence and range selection, packed texture bytes, lane field and lighting controls alongside the prior checks.

| Verified quantity | Count |
|---|---:|
| Mesh batches in the new layer | 181 |
| Triangles before instancing | 149,236 |
| Instanced placements including trees | 178,654 |
| Street faces matched to nearby driving segments | 470,182 |
| Master surface material bindings | 335 |
| Packed finish maps plus shared GLB textures | 12 + 3 |
| Animated lamp and vehicle light finishes | 25 |

Counts describe this build. The lane field covers the mapped drivable subset. It cannot identify every paved parcel or determine the real history of a pavement repair.
