# Street trees and Ozark woodlands

The [woodland module](../sandbox/woodland.js) replaces the crown and branch artwork on the existing mapped trees. Its inputs are the [canopy inventory](forest.md), [infill and ground cover](plantings.md) and [placement report](../reports/plantings.json). Keep the source terms in [CREDITS](../CREDITS.md) and [SOURCES](../SOURCES.md) with the city. The four meshes, bark grain, leaf atlas and wind animation are original procedures. No photograph or third-party tree model is embedded in them.

## Reading the vegetation

The existing inventory supplies 115,000 local translations and size estimates. It combines canopy heights, airborne survey peaks, City of Bentonville inventory points and mapped trees. The four batches retain 38,250, 38,358, 38,386 and 6 entries, in their existing order. The archived city mesh remains the input for the sandbox. The additional exterior model carries replacement instanced trees. When exporting for Blender, the terrain sampler adjusts the vertical placement for the finer ground grid.

White oak, red maple and flowering dogwood inform the branching, colors and leaf forms of the three broadleaf variants. The six existing conifer instances use the shortleaf pine study. These styles do not identify a surveyed species. Some full-height broadleaf trees use a flowering leaf pattern even where an actual dogwood would be much shorter. In the sandbox the same foliage also appears on low shrubs. The 183,112 grass samples and 47,699 shrub samples are potential patches. The ground-cover streamer selects a subset by proximity, surface checks and its shared triangle budget. It retains the existing wildflowers, blades and rock placements.

## Rendering and cost

Each stem uses tapered, closed branches. Lens-shaped, closed foliage clusters carry sprays of twigs, shaded leaves, flower bracts or needles. The 1,024 × 512 RGBA atlas holds seven foliage tiles and one bark tile. A single UV set maps both. The material uses sRGB color, linear vertex tint, roughness 0.86, metalness zero and an alpha cutoff of 0.28. Mipmaps reduce shimmer in distant stands. Transparent gaps are a surface effect on solid geometry.

The existing [distance selector](forest-detail.md) still limits detailed batches to 260 trees, including up to 44 inside the 65 m band. Four species and two bands need at most eight detailed draws. The remaining stems use the existing 256 m spatial cells. The replacement meshes reuse the batch objects. The table gives triangle counts per tree before frustum or wall culling.

| Quality | Nearest band | Remaining selected sites | Distant cells |
|---|---:|---:|---:|
| Low | 532 | 100 | 72 + 20 trunk |
| Medium | 532 | 532 | 72 + 20 trunk |
| High and Ultra | 2,332 broadleaf or 2,384 pine | 532 | 72 + 20 trunk |
| Static exterior export | 532 | 532 | 532 |

Trees in the two active bands have stable location-dependent yaw and tint. Static exports use the same yaw. The distant web crowns retain the orientation of the old cells. Light and silhouette can change at an LOD transition. Real-time gusts use each instance's world position, so a visibility change does not reset its phase. Wind displaces foliage horizontally by at most 0.006 crown radii. The stem, height and collision geometry remain fixed. Grass and shrub tops have larger sway relative to their size. The static exports and cached shadow maps show the rest pose.

## Rebuild and verify

From the project root, install the existing sandbox dependencies with `npm ci --prefix sandbox`. Run `node sandbox/check_woodland.mjs` with the original `realtime/Bentonville.glb` materialized. Run `npm run build --prefix sandbox` for the web bundle. The shared static geometry is exported by `node sandbox/export_world.mjs` as part of the full world build after the terrain, streets and traffic inputs are available.

The woodland check verifies atlas opacity and variation, all 115,000 transforms, vertex attributes, paired edges, positive signed volume per shell, branch support through intersecting solids, crown clearance at collision band boundaries, wind shader hooks and preset transitions. It also tests the coarse crown against its actual paired trunk. The support test uses the geometric shells at rest. It does not estimate how much wood is visible through the alpha cutout.

A repeatable 400-tree fixture at the same camera produced 55,088 tree triangles on Low, 148,400 on Medium and 228,068 on High and Ultra. These counts include the promoted trees and distant crowns but exclude the separately batched original trunks. The fixture deliberately gives all four styles equal representation. Its 12 draws are the eight active batches plus four distant crown draws. This is a geometry regression check. Use the city benchmarks for measured frame times.
