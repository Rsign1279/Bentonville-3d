# Solid trees in the browser sandbox

The [viewer module](../sandbox/forest.js) uses the existing [canopy observations](forest.md) and the classes, positions and scales stored in the [optimized city model](realtime.md). It adds procedural detail at runtime. No external assets or additional surveys are required. The GLB alone retains its low-polygon tree prototypes.

Each tree keeps the observed or estimated site position, height above modeled ground and crown radius. Each new prototype has a maximum horizontal radius of one unit from its stem and a highest point one unit above ground before the instance transform. Trunk bases extend about 4% of tree height below the local surface. Rotations and subtle color differences are deterministic functions of location. These are interpretations of canopy structure. The underlying observations do not measure individual limbs, bark, leaf colors or exact species.

## Distance and geometry

The viewer selects by distance from the camera to an approximate crown center, 48% of the way up the tree. A new selection is computed after 8 m of movement. The distance cutoffs can be exceeded slightly between updates.

| Detail | Selection | Broadleaf triangles per tree | Needleleaf triangles per tree |
| --- | --- | ---: | ---: |
| Near | Closest 44 sites inside 65 m | 4,456 | 4,212 |
| Medium | Remaining selected sites inside 205 m | 572 | 640 |
| Far | All other sites | Original GLB geometry | Original GLB geometry |

The two enhanced levels together allow up to 260 sites and eight instanced draws, with each selected site removed from both original trunk and canopy draws. Distant batches retain their spatial culling. A fixed seed per prototype controls the branch layout and the asymmetry of individual foliage clusters.

Each branch is a tapered, capped solid with a ring at either end. The broadleaf forms use forked branching and layered crowns. Needleleaf forms use whorls that taper toward the leader. Individual foliage masses are closed three-dimensional shells. Neighboring parts overlap at joints so they stay attached. The parts are separate solids in one mesh per prototype.

Far trees use 256 m cells with a 227 m bounding sphere. The horizontal center range is 640 m plus 1.5 times the height above ground, capped at 4,850 m. Beyond this distance the base photograph still shows the canopy. [Visibility tests](../sandbox/check_visibility.mjs) verify the tree transforms, cell bounds and tree promotion at 99 camera positions in the current 115,000-instance build.

## Earlier prototype validation

A Node test loaded the city with Three.js, applied the viewer's tree batching and tested the eight enhanced prototypes. Each component had oppositely paired directed edges, positive signed volume and nonzero depth. Triangle intersection and containment tests linked all components to the stem in each prototype. The maximum radius agreed with one unit to within 0.000001. The highest vertex reached one unit and the lowest lay below ground.

The test preserved 82,200 unique instance translations with the original radii and heights at five camera positions and on a repeated update. At the City Square eye-level camera, nine sites used near detail and 66 used medium detail. The City Square aerial view used 85 medium-detail sites. The high-altitude test restored all original instances. This verifies representation and placement, subject to the uncertainties in the source canopy.
