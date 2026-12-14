# Water in Blender and glTF

Open [Bentonville.blend](../master/Bentonville.blend) with all five relative libraries beside it. The default outdoor scene now includes **09   Clear water**. The scene selector also lists three water views. Open [Aquatics.blend](../master/Aquatics.blend) on its own for a smaller project. Select a scene, press Numpad 0 for its camera and F12 to render. Animation uses 24 frames per second.

| Blender scene | glTF download | What to look for |
|---|---|---|
| Water · Mapped basins | [basins.glb](../realtime/aquatic/basins.glb) and [Creeks.glb](../realtime/Creeks.glb) | Layer both files with the [city GLB](../realtime/Bentonville.glb) at identity transforms. The water layer covers 177 mapped basin solids. Creeks add 91 closed volumes. |
| Water · Lake Bentonville | [lake.glb](../realtime/aquatic/lake.glb) | Play frames 1–241. Two pond sliders and 22 sunfish move among water plants, logs and stones. The named cameras **Study · lake** and **Study · turtle** frame the scene underwater. |
| Water · Aquatics at the center | [pool.glb](../realtime/aquatic/pool.glb) | **Study · pool** frames one of two new ladders. The 16.8 × 22.86 m basin contains submerged lane markings, an inset bed, wall targets and a transparent rippled surface. **Eye · Aquatics** preserves the entrance viewpoint. |

Use **Material Preview** or **Rendered** for translucent materials. In an external glTF viewer, select a model camera and enable the animation clip for the lake. Cycling the clip takes ten seconds. An orbit camera can initially frame the outside of the enclosed pool building. The GLBs use embedded materials, alpha blending, shaped surfaces and geometry. Cycles additionally calculates shader-based ripples, projected moving caustics, light transmission and the lake water's scattering and absorption. Colors and reflections depend on the viewer's light environment. Interactive controls, collisions and first-person swimming run in the [sandbox](../sandbox/README.md).

The [combined water city](../realtime/BentonvilleWater.glb) already contains the 32 m city, basins and creek ribbons. Use it on its own to avoid coincident surfaces. The [assembly tool](../scripts/water_city.py) appends the two water meshes and their materials, retaining the original building IDs, image data and instancing extension. It leaves room, pool and lake studies available as separate scenes.

## Location and scope

The basin and stream layers use the [project coordinates](../README.md#coordinates). The [water polygons](water.md) and [creek ways](../reports/creeks.json) are derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0. See [credits](../CREDITS.md) and the [source ledger](../SOURCES.md). The original project created the new geometry, animation, shader patterns and lighting.

* The city layer follows the original closed water volumes on the 8 m master terrain and the 32 m glTF terrain respectively. A transparent 9 mm film sits 7 mm above the old visualization surface to keep the terrain and survey meshes intact. This display thickness is independent of swim depth. The 19 source basins tagged intermittent retain muted seasonal colors. The new stream polygons are clipped to the matching terrain grid, using the [creek generator](../scripts/creeks.py) and [master reprojection](../scripts/blend_water_creeks.py). Seven of 81 line records provide usable widths. Other streams and rivers use illustrative 3.2 m and 10 m widths.
* The lake study uses a local metre origin at easting 390,628 m, northing 4,023,684 m in NAD83 / UTM zone 15N. The Blender 8 m water surface at this point is approximately 388.345 m above the project vertical datum. The model uses a 40 × 38 m patch within Lake Bentonville. The study centers its waterline at local zero. To place the study in the city coordinate system, its Blender offset is (−372, −1316, 38.34501) m and its glTF offset is (−372, 38.34501, 1316) m. The companion scene is separate because the survey terrain passes beneath the water surface without measured bathymetry. The bed, plants, species examples and individual movements are original interpretations. No habitat survey or water clarity measurements are implied.
* The pool study starts with the [existing illustrative Community Center room](../realtime/interiors/pool.glb). It preserves the room and deck, recesses the marked basin 2.15 m from the waterline and adds two ladders with six treads each. The decorative, instructional and recreational details are approximate. This study has no independent vertical registration.

## Rebuild and checks

Run these commands from the checkout root with the project environment, Blender 4.3.2 and expanded LFS files. The first two commands are sufficient to check a downloaded project. The regeneration commands require the GIS caches for the existing [terrain and water build](rebuild.md) and replace the generated water assets.

```bash
python scripts/blend_water_check.py
blender -b --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/open_check.py
```

```bash
python scripts/creeks.py --check
python scripts/blend_water_creeks.py
blender -b --factory-startup --offline-mode --python-exit-code 1 -P scripts/blend_water.py -- build
blender -b --factory-startup --offline-mode master/Bentonville.blend --python-exit-code 1 -P scripts/blend_water.py -- attach
blender -b --factory-startup --offline-mode master/Aquatics.blend --python-exit-code 1 -P scripts/blend_water.py -- render --width 960 --samples 24
python scripts/blend_water_check.py
```

The [standalone GLB audit](../scripts/blend_water_check.py) checks glTF structure, finite buffers, embedded image decoding, normals, directed edge pairing, positive volumes, the 177 mapped basins, the original pool hash and all 70 motion channels. The three new GLBs contain 476,480 triangles across 4,853 connected geometric components. Contacting solids can share a component. These checks do not test every internal intersection between objects. The [master checks](../scripts/open_check.py) also verify the library link, geographic origin, animation data, cameras and companion file hashes. Optional Draco compression is unused.
