# Walking through the city interiors

Walk toward the center of a marked entrance. A short transition puts you just inside, facing into the room. Turn around to see the green **EXIT** sign. Walk into that door to return to street level, or step straight back with **S** after arriving. The second door, when present, names the next room. Follow those signs to tour the building without using a menu.

The lamp button or **I** switches the current room lights. Daylight still comes through the windows. Lights start on when you enter a space. Use **Escape** or the on-screen **Exit** to return to your previous viewpoint. The room list and bracket keys remain available for direct inspection.

## Places to try

Use the building number in the finder or append the indicated fragment to the sandbox address for a direct interior visit.

| Space | Example | What to look for |
| --- | --- | --- |
| Apartment lobby | `#inside=345/mail` | Mailboxes, painted cabinet doors and reading bench |
| Sanctuary | `#inside=351/sanctuary` | Timber pews, lectern, leaded glass and pendant lights |
| Warehouse | `#inside=483/freight` | Receiving and dispatch racks with a marked aisle |
| Dining room | `#inside=2551/dining` | Place settings, crockery and table lights |
| Stair hall | `#inside=1/stairs` | Climb to the upper room, then use **DOWNSTAIRS** and descend to **EXIT** |
| Aquatics | `#inside=17339/pool` | Community Center deck and recessed swimming basin |

## Coverage and limits

The [inventory](../reports/volume6.json) contains 19,367 sites. Together they have 61,087 fitted spaces across 35 templates. All 45,381 original assignments from the [room register](../reports/interior_layouts.json) are retained. The 1,955 supplementary shells account for 5,605 spaces. There are 14,844 properties with more than one room. The new building-specific entrances cover 331 apartment buildings, 20 churches or temples, four restaurants and four warehouses. Other buildings keep their [illustrative use](interior_uses.md) or use a compact substitute if space is tight.

The [planner](../sandbox/rooms6.js) rejects rectangles that meet an outline, an interior ring or a reserved room. Seven compact sites needed a fresh arrangement to keep their earlier rooms and add a new use. In 95 rooms the horizontal scale is reduced, with a minimum of 70%. The planner adds a stair hall and upper room at 5,256 sites where the estimated eaves, footprint and other reservations allow both to fit. Each flight has 18 solid treads, a 3.06 m total rise, fixed rails and a landing at either end. The doors at the landings connect to the upper study and the street.

These are original illustrative rooms. The inventory cannot establish actual internal circulation, room counts, stairs, accessibility or permission to enter. A door links fitted room coordinates with a short camera transition. It can span unused parts of the footprint. The rest of the footprint remains available for inspection through **Open shell**. The layouts do not fill every storey or model continuous corridors. Exterior windows and illuminated interior panes are separate representations.

The local view preserves the apparent proportions of the furniture and visitor. World-space eye height is scaled down in 1,584 rooms where the design ceiling and slab would exceed the shell peak above the entry datum. The smallest vertical factor is about 37%. This peak-height check does not establish headroom everywhere beneath a sloped or stepped roof. The pool uses a separate model for the recessed basin.

## Runtime and verification

On approach the viewer checks the nearby [street thresholds](../sandbox/portals6.js). Only the occupied room gets geometry, textures and collision data. The viewer releases them at each transition and skips the outdoor render during a furnished visit. [Shared finishes](../sandbox/studio/craft.js) batch static surfaces, with a common label atlas and lower tessellation on mobile. Switching the lighting adjusts those batches, luminous fixtures and signs separately from window light.

The walker sweeps a Rapier capsule through local room geometry. The stair hall uses a constrained straight corridor and the stepped height of its actual treads. Door triggers require a short step toward the leaf. The indoor aquatics room retains its separate swimming checks.

With sandbox dependencies installed and the GLB materialized, run from the project root.

```sh
node sandbox/check_rooms6.mjs
```

The [check](../sandbox/check_rooms6.mjs) reads the GLB, adds the supplementary shells, checks every placement and compares the room assignments with the earlier register. It tests the return route from the original camera, walking in both directions on each stair flight, each interior link and the exit of every room. It checks the outdoor landing against the footprint and terrain. Outdoor obstacle sweeps are covered separately by [the pressure tests](../sandbox/pressure6.mjs). The optional `--quick` mode retains the placement checks and samples the navigation by template and door configuration. These headless checks do not test GPU rendering.

The complete run against the frozen registry passed all 61,087 exit routes and 56,564 internal links. Climbs and descents crossed 189,216 risers in total. For the 55,831 rooms outside the stair halls, the test recorded 55,831 intercepted floor sweeps and checked at least one occupied furniture or actor footprint in each room. The stair tests used the tread support profile. A subsequent color-only update passed the quick check across all placements and 75 navigation variants.
