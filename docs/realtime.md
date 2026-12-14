# Optimized city model

[Open the binary glTF](../realtime/Bentonville.glb) in a glTF 2.0 viewer supporting [EXT_mesh_gpu_instancing](https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Vendor/EXT_mesh_gpu_instancing). The file includes its own materials and textures. A viewer that ignores the extension may show only the tree prototypes. A viewer that enforces required extensions without implementing them may decline the import. The model contains no camera or environment map. Frame the full selection, use daylight and increase the far clipping distance beyond 30 km if necessary.

## Location and scale

Every glTF unit is one metre. The origin in the glTF extras is east 391,000 m, north 4,025,000 m in NAD83 / UTM zone 15N (EPSG 26915), elevation 350 m NAVD88. For GLB coordinates (X, Y, Z), recover easting as 391,000 + X, northing as 4,025,000 − Z and elevation as 350 + Y. The right-handed rotation from the master preserves face winding. Georeferencing establishes the reference frame and unit scale. Source accuracy varies.

## Geometry and textures

* Terrain uses a 32 m posting with one closed skirt and base. The same interpolation is used when placing objects. The 151 textured tiles each span 1,024 m. Each embeds a 512-pixel-square JPEG aerial and a PNG roughness map with tagged road widths and water regions. Additional solids model the [pavement layers](paving.md), [selected markings and parked vehicles](markings.md) and [water surfaces](water.md). Individual curbs and paint are incomplete.
* 15,992 baseline ordinary structures retain their footprints. The optimized export now preserves 4,540 nonconstant roof profiles on those structures. The other ordinary roofs use a single top elevation. The [supplemental survey](infill.md) adds 1,330 further solids. Foundations reach at least 0.35 m below the lowest sampled corner. Aerial UVs project the imagery onto roofs, using two supplementary sheets for seam-crossing footprints. Aerial shadows and source-date mismatches are visible. The inventory also contains 1,954 unresolved footprints. They have no volume in this derivative. Crystal Bridges excludes the extension where the source survey predates construction.
* 16 special structures retain the master mesh, including measured roof relief where available. Their roof zones use dedicated materials. Tiled procedural color and roughness maps represent typical window and cladding assemblies on the walls. Individual openings remain approximate. The courthouse and Walmart Museum include custom front texture maps and [583 solid components](facade_depth.md). Additional master details may be omitted. See the [source ledger](../SOURCES.md).
* 115,000 canopy locations carry GPU instances, with radius and height taken from the forest model. Three broadleaf variants use different colors. Mapped needleleaf trees use a conical crown. Trunks penetrate the 32 m terrain at their centres. Species, crown forms and exact stem positions remain uncertain.
* [Clarendon Heights](clarendon.md) adds 72 homes, 145 [paving components](clarendon_roads.md) and 14,829 [trim solids](clarendon_trim.md). The [community center](bcc.md) replaces its former shell and adds 485 architectural details and 3,626 [site components](bcc_site.md), including 373 additional planting locations.
* [Street assets](furniture.md) use the mapped locations and procedural proxies with foundations recalculated at the coarser posting. Individual solid parts can overlap at their joints.

* [Landmark surfaces](places.md), [street markings](corridors.md), [vehicles and fixtures](streetscape.md) and a separate [West High](west.md) patch are part of this export. The 155 [ground cover](understory.md) samples in the GLB come from 30 landmark groups plus distributed sites. Blender uses all 80,000 instances. The browser switches to a location-dependent subset of 232,844 candidates.
* Repeated windows and cladding use six shared [material sheets](finishes.md) with roughness textures. For the city at night open the sandbox or select Blender frame 2. The standalone GLB has a fixed daytime appearance and stores lamp locations in its extras.

## Rebuild and verify

Run the [master data preparation](../README.md) first, including terrain, tile images, landmark finishes, modelled building inventory, forest points and the depth stage. From the repository root in the project Python environment run the following.

```sh
python scripts/realtime.py
python scripts/realtime_check.py
```

The standalone check only needs the GLB, Python, NumPy, Pillow, SciPy, Trimesh and jsonschema. It accepts an alternate binary path. The [readback report](../reports/realtime.json) contains the serialized byte count, SHA-256 digest and counts. This build is 92,585,668 bytes with 4,511,140 stored triangles, 320 embedded images and 328 nodes. Triangle counts include tree prototypes once, before GPU expansion.

The check validates the glTF schema via Trimesh, verifies GLB chunks and accessor ranges, decodes every image, follows texture references, inspects instance transforms and compares a second Trimesh scene import. For geometry it reconnects terrain tile seams and landmark material seams, checks opposing edge pairs and nonzero area, and computes signed volume per connected solid. It also samples the lowest vertex of each building against the serialized terrain and checks all tree translations against the same triangular lattice. A clean pass confirms the tested properties of the binary. It does not establish survey accuracy, rendering frame rate, universal importer compatibility or the absence of intersections between independent objects.
