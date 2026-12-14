# Building exteriors and front doors

Press **B** in the sandbox, choose a building number and select **Go to front door**. Walk toward the center of the front door, and the leaf swings out as you approach. Crossing the threshold takes you to a [fitted interior](rooms6.md). Try 17424 for lap siding and a panel door, 17971 for a brick storefront, 17412 for West High, or 19367 for the north addition at Crystal Bridges.

The [building register](volume6.md) covers 19,365 city buildings, West High in Centerton and a separate north addition at Crystal Bridges. All 19,367 entries have working doors in the browser. These are original model designs. They do not establish present-day appearance, property access or accessibility.

## Shells and openings

The [exterior generator](../sandbox/skin6.js) adds solids to all 1,955 former ground visits. It retains the registered heights, footprint turns and courtyard holes. It fits a local coordinate system to the dominant plan edge, then divides the plan triangles at the ridge and hip planes. The same projected edges close the footing and the walls. Roof geometry is estimated, including 876 gables, 669 hips, 230 flat roofs and 180 shed roofs. The other 17,412 shells retain their source profiles except for the [local contact corrections](../sandbox/pressure6.js).

At street level 19,276 exteriors get 628,943 fitted window bays, including 3,844 facing storefront bays. The other 91 have existing specialist artwork, including the separate BHS front block. The new cladding covers repeated window patterns near the viewer. It follows the individual heights of surveyed wall ends. The renderer picks repeatable palettes and proportions per property. It generates color and normal maps for lap siding, brick, metal and roofing. Closer views add sills, mullions, shutters, striped awnings, transoms, raised panels and hardware. Window positions follow eaves, grade, available width and clearance from the working door. Exterior glass uses simulated reflections. Exterior windows and the room fittings are independent.

The leaf rotates around its jamb between 2.78 and 1.39 m from the registered wall. A short perspective view into a virtual vestibule covers the original solid until the [entry trigger](../sandbox/portals6.js) switches rooms. The outer mesh stays closed for general collision and inspection. Walking uses the trigger, and the furnished room has its own coordinates and contact geometry. There is no continuously open passage through the shell.

At 102 Microsoft-height proxies, modeled head clearance under 2.19 m called for a raised entry hood. This visual addition leaves the main roof and collision envelope unchanged. Five 2015 infill records retain especially low modeled doors after allowing for trim, with clear leaf heights below 1.90 m and a minimum near 1.26 m. The door transition still works at those sites. Sills can be partly embedded on sloping approaches.

## Rendering and export

| Entry point | Result |
| --- | --- |
| `roof6(site)` | Upward roof triangles, reversed base triangles and paired eave endpoints in east/up/south metres |
| `collision6(sites)` | Indexed geometry for the additional shells with vertices welded per site |
| `skinTile6(sites, ground, options)` | Static Three.js group, batched by finish, with linear vertex colors and standard PBR materials |
| `skin6(scene, registry, ground, decorateMaterial)` | Browser controller with `root`, `update(position, quality)` and `dispose()` |

The renderer streams shells in 422 m cells. It caches built shell cells, hides distant ones and groups detail into 52 m cells. The four quality levels use detailed radii of 32, 45, 61 and 77 m and intermediate radii of 73, 110, 148 and 181 m, measured to cell bounds. Detail batches are released on level changes and departure. Moving leaves use separate pivots only in the near tier. Turning at a fixed location leaves the batches in place.

For offline export use `lod: 0` for added shells alone, `lod: 1` for simplified windows and doors, or `lod: 2` for close detail. Export small areas at the highest level. The [portable overlay](../realtime/Portals.glb) and [tiles](tiles6.md) use the compact option at level 1. They carry the solid additions, 63,161 window panes on those additions and static front doors for the whole register. They use vertex colors in place of the browser's procedural surface maps. The original city GLB supplies the existing buildings. Animations, room switching and the vestibule view run in the browser.

## Verification

From the project root, with the sandbox dependencies installed and the city and campus GLBs materialized, run

```sh
node sandbox/check_skin6.mjs
```

The [check](../sandbox/check_skin6.mjs) audits the generated geometry against the actual terrain and original city meshes. It exercises all four roof styles over every additional plan, verifies orientation, pairs opposite edges, measures area drift and checks foundation contact at intervals no greater than 1 m. The final 88,200 collision triangles have no open edges. The smallest sampled footing cover was 0.432 m. Maximum relative plan-area difference across the roof stress cases was 0.011% after rounding up. Three clipped plans needed redundant samples removed near collinear chords to prevent inverted slivers after conversion to 32-bit coordinates.

Nine frontal rays per door check the original shell, applied trim and campus artwork at three widths and three elevations. The added jamb projections clear all 174,303 sampled rays. These checks concern fixed building detail. Approach and obstacle checks run separately through the [movement test](../sandbox/pressure6.mjs).

The detailed sweep checks every window against its wall alignment, sill, eave, outward normal and the space reserved for the entrance. All 19,276 ordinary facades contain windows. The test also exercises 13 representative door approaches on each of four quality presets. All 52 transitions reached the expected hinge angle, provided a clear view into the vestibule and returned to the closed position. The headless test checks geometry and behavior. Inspect colors, reflections and the animated approach in the running sandbox.
