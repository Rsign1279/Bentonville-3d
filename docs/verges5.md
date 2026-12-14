# Street edges and residential relief

The sandbox streams the fittings that also appear in the exterior model. The shared inventory records 61,064 placements in local metric coordinates. With the 32 m web terrain, the generator retains 60,430 fittings and adds a separate warm light lens on each of the 4,772 street lamps. A stricter slope check can produce different counts on the 8 m Blender terrain.

## Interpreting the geometry

| Feature | Visual and spatial basis | Count on web terrain |
|---|---|---:|
| Wood poles and steel towers | Mapped support locations, representative heights, arms and insulators | 561 |
| Three-conductor spans | Consecutive mapped supports on the same power line, with illustrative sag | 477 |
| Hydrants | One mapped point plus illustrative positions outside the road and path surfaces | 2,238 |
| Street lamps and roadside reflectors | Periodic candidates along mapped streets, with alternating sides and offsets | 5,877 |
| Cast covers | Illustrative raised relief fitted to the deck slope away from the centreline | 10,481 |
| Mailboxes | Placed alongside a candidate drive on an open verge | 7,243 |
| Hedges, stone and stucco walls | Garden treatments with gaps on the approach to the house and apron | 6,832 |
| Gate leaves | Decorative side wings offset from a mapped opening | 15 |
| Aprons | Light, low-chroma continuous strips in the 2025 aerial image | 6,680 |
| Porches | Selected open areas along street-facing residential walls | 6,886 |
| Sectional doors | Apron facing a large enough wall panel | 5,028 |
| Fascias | Flat-topped residential elevations with sufficient frontage | 8,112 |

The inferred street furniture, garden treatments, facade openings and finishes are artistic choices. They have no surveyed utility, safety, address, access or ownership meaning. Garage doors and porticos are exterior relief. The existing visit mechanism controls entry and interior placement. The mapped traces and identity of residential buildings remain unchanged.

[Inventory generation](../scripts/verges.py) uses the existing Arkansas OpenStreetMap extract, city boundary, road strips, terrain, building inventory, canopy samples, Clarendon survey marks and USDA NAIP mosaic. The sources and their individual terms are recorded in [SOURCES](../SOURCES.md) and [CREDITS](../CREDITS.md). The utility and road network derivatives use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. All fitting models, vegetation shapes and surface maps added here are original procedures. Only the detected coordinates and dimensions go into the street inventory.

At a candidate residential frontage the detector compares 25 longitudinal sample strips containing 11 points each. It scores five adjacent strips at a time and requires at least 62% pale samples in the best run. It rejects crossings of buildings, mapped water and tree trunks, as well as competing placements and road overlaps in the inner strip. Bright paving, shadows and cars can still cause false detections and omissions. A tangent plane fitted to the elevation field rejects poorly supported drive slabs. Where the slope and sampled residual thresholds fail, the terrain texture stays visible. The older individually studied Clarendon drives are protected from replacement.

## Runtime and exterior model

[Street assemblies](../sandbox/verges.js) combine closed solids into indexed, vertex-colored prototypes. The loader unpacks a 16-byte record per fitting. Entries use local east and north centimetres, yaw, width, length and a variation or support-type flag. At runtime, 96 m spatial bins, a movement threshold of 8 m and nearest-first instance selection bound the working set. High and Ultra use the finer prototypes. Lamp lenses respond to the lighting clock. The normal and roughness textures are generated once and shared. The collision layer uses separate low-cost envelopes for supports, roadside objects, enclosing garden elements, portico columns and shade roofs. Wires, fascia, covers and shallow surface details are visual features. Contact envelopes approximate the visible shapes.

| Quality | Selection distance | Triangle budget | Highest sampled triangles | Highest sampled draws |
|---|---:|---:|---:|---:|
| Low | 104 m | 11,500 | 11,268 | 14 |
| Medium | 146 m | 28,000 | 20,184 | 15 |
| High | 190 m | 55,000 | 55,000 | 15 |
| Ultra | 246 m | 94,000 | 94,000 | 16 |

These are fitting-layer mesh counts from 19 sample positions over four presets. They exclude the underlying city and any shadow or postprocessing passes. [The test](../sandbox/check_verges.mjs) checks attachment of every recorded wire endpoint to within 5 cm of a retained support in plan, the inventory checksum, shared lens transforms, contact indices, face winding, positive scale, rotation and translation round trips, night response and instance budgets. This checks agreement within the representation. Actual site elevation and opening accuracy need independent measurements.

[World assembly](../scripts/world_glb.py) keeps the previous five exterior buffers and links two more. The Ozarks buffer supplies replacement instanced trees, street details, distant relief and static traffic snapshots. The previous four canopy draw nodes are removed to avoid double planting. The finishes buffer contains 12 JPEG maps covering asphalt, concrete, stucco and metal, plus 54 metric texture-coordinate arrays. The procedure selects 80 materials for surface treatment, keeps existing facade color maps and any pre-existing normal and metallic-roughness maps, and supplies missing channels. Projected coordinates use east and south with a height offset so a shared vertex stream can carry texture on top surfaces and returns. Very steep or oblique faces can stretch. A standalone packed GLB embeds the same images and binary arrays.

## Rebuild and test

Use the [rebuild environment](rebuild.md) from the repository root. Regenerating the GIS inventory needs the local project source cache including the Arkansas PBF, city limits, derived roads, points, buildings, water, vegetation, streetscape, Clarendon geometry, 2025 aerial raster and camera reports. With an existing checkout and its LFS assets, the Node verification and the packed model assembly can run without regenerating those inputs.

```sh
.venv/bin/python scripts/verges.py
node sandbox/check_verges.mjs
node sandbox/export_world.mjs --web
.venv/bin/python scripts/world_glb.py --pack
.venv/bin/python scripts/world_glb.py --check --pack
```

The web export also consumes the traffic, drive, ridge and parked-vehicle reports. The 8 m master export uses the separate high-resolution ground cache. Open the linked model at [BentonvilleWorld.gltf](../realtime/BentonvilleWorld.gltf) with a loader supporting EXT_mesh_gpu_instancing. The optional single-file copy is saved under `packages/BentonvilleWorld.glb`.
