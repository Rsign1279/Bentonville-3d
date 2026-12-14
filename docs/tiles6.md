# Exterior tiles for the streaming loader

The [BTA 6ix integration guide](BTA6.md) covers the loader, manifest and navigation data. This page explains the geometry build and its release checks.

## Coordinate and ownership rules

The 155 occupied cells align with the 1,024 m imagery grid. In the existing local frame, X points east, Y up, Z south. Compute the UTM easting as 391,000 + X, northing as 4,025,000 − Z and elevation as 350 + Y. See [georeferencing and attribution](realtime.md). Tile `i_j` uses `i = floor((x − 168) / 1024)` and `j = floor((z + 344) / 1024)`. Use mathematical floor for negative positions. All exported coordinates are world metres. Mount each scene at identity.

Each tile has a conservative world-space bounding box in `[xMin,yMin,zMin,xMax,yMax,zMax]` order. Use the box when scheduling loads. A road triangle or building can cross a grid edge. A triangle belongs to one tile only, usually the cell containing its centroid. Instance translations determine tree ownership. Each building belongs to the tile containing its door. The exporter reconstructs connected shells in directory order, keeping the exact shell, the compact front and the distant mass in the same cell. Extra site furniture and decorative trim have their own spatial assignment. Navigation records can repeat on both sides of a boundary.

## Geometry and collision

Each near GLB carries the terrain top, aerial surfaces, street and sidewalk solids, selected markings and street furniture, existing buildings and landmarks, campus details, tree instances, parked vehicles, water and the compact pass 6 shell and door meshes present in the cell. Exterior wall and roof heights and paved surfaces incorporate the shared trim corrections. The near BCC site omits three ornamental trees intersecting building 18953. The separate woodland inventory remains intact. Distant GLBs retain the same triangulated terrain, reduce the aerial textures, simplify footprints with a one-metre tolerance, approximate roofs with a single elevation, retain water and draw 12-triangle crowns at the original 115,000 tree positions. Small edge cells containing only terrain can have identical triangle counts across levels. Animated traffic, regional backdrop, underground city base and local decorative verge and ground cover systems are outside these static tiles.

Both levels are standalone glTF 2.0 binary files. Each carries its own PBR maps, with smaller repeated texture sheets, indexed geometry and `EXT_mesh_gpu_instancing` where needed. Missing vertex normals use glTF flat shading. The manifest counts triangles after instance expansion. Load only one visual level at a time for each tile.

Each `.col` file contains a little-endian unsigned 32-bit vertex count, unsigned 32-bit triangle count, tightly packed float32 XYZ triples, then unsigned 32-bit triangle index triples. The `ranges` table gives `[firstTriangle,triangleCount]` for nonempty layers. Multiply each field by three to slice an index array.

| Range | Contents |
| --- | --- |
| `terrain` | Rendered terrain top, including West High |
| `roads` | Paved tops, sidewalk curbs, paths, courthouse stairs, both entry landings and selected plaza and bridge surfaces |
| `buildings` | Exterior building walls and roofs, including the 1,955 inferred volumes |
| `fixtures` | Street furniture, parked bodies, selected signs and barriers |
| `trees` | Triangular trunk proxies, with permeable crowns |

The outdoor collision set keeps walls at entrances. A host can attach a temporary trigger outside each threshold, then switch to interior movement using the published entry point. The tile collision omits fine trim, doors' decorative relief, some slab edges, foliage and water surfaces. Water has separate navigation volumes. These approximations are designed for a game. They provide no evidence of real-world access or private plans.

## Reproduce and check

Use a checkout with its Git LFS assets, the project Python environment and Node 24. Install dependencies in both `sandbox` and `streaming` using their lockfiles. From the repository root run the following commands after regenerating the shared building registry and trim patches.

```sh
.venv/bin/python scripts/tiles6.py
node sandbox/check_tiles6.mjs
node sandbox/export6.mjs --check
.venv/bin/python scripts/check_tile_portals.py
.venv/bin/python scripts/bta6.py
npm test --prefix streaming
```

[The exporter](../scripts/tiles6.py) reads the linked World resources, asks [the Node bridge](../sandbox/tiles6.mjs) for the same compact shells and doors used in the portal model, verifies images and glTF schemas and writes `.tmp/p6/export/tiles.json` and `tiles/`. Pass `--check` to `scripts/tiles6.py` for a bytewise comparison without replacing files. Regenerate the published manifest after rebuilding tiles, since it includes file hashes.

[The geometry test](../sandbox/check_tiles6.mjs) verifies lengths, SHA-256 hashes, finite attributes, index ranges, bounds, tree locations, exact terrain triangle agreement across collision and both visual levels, and grid-edge elevations. It parses every GLB using Three.js 0.180.0, with a Node image placeholder after the exporter's pixel validation. It instantiates every collision range in Rapier 0.19.3, tests terrain heights and casts against every building's exterior wall, visual door and roof. It checks an initial sensor overlap and subsequent exit in each populated building cell. A zero-width ray can miss a roof vertex at float32 precision. In that case the test requires an actual coincident vertex, four neighbouring hits within two millimetres horizontally and a successful 120 mm radius sweep at the original coordinate. These checks complement the loader and browser tests. They do not establish a frame-rate guarantee.

The [portal comparison](../scripts/check_tile_portals.py) independently reads the final GLBs and compares every float32 triangle, including winding and multiplicity, in the new shells, frontages and landing slabs to [Portals.glb](../realtime/Portals.glb). The release build matched all 294,478 triangles. Its 632 collision meshes contained 2,938,256 triangles. Three.js and Rapier tests covered all 19,367 thresholds, 126 tile-level entry and exit triggers, both landings, 5,139 terrain rays and 6,808 matching grid-edge elevations. Roof 7909 required the shared-vertex test described above.
