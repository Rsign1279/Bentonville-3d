# Street activity and visibility

## Inputs

Run these commands at the project root with the GIS environment active and the sandbox packages installed.

```sh
python scripts/drive.py
python scripts/traffic.py
python scripts/traffic.py --check
node sandbox/check_traffic.mjs
node sandbox/check_frustum.mjs
node sandbox/check_occlusion.mjs
```

The extractor reads the same OpenStreetMap road and point layers, projected origin, paving widths and approach directions as the existing road graph and street furniture. See [SOURCES.md](../SOURCES.md) and [CREDITS.md](../CREDITS.md) for the OpenStreetMap contributors’ ODbL attribution. All actor meshes, colors, rigging, animation and signal logic are original project work. No external model, texture, reference image or recording is embedded in this module.

The rebuild creates `reports/traffic.json`. On the checked dataset it contains 2,555 way widths in centimetres, 1,896 walking routes and 527 mapped controls. Walking routes use sidewalk and trail centerlines simplified at 10 cm, skipping steps, marked crossings, access aisles, traffic islands, indoor routes and routes tagged as restricted. Short or narrow links drop out at extraction or spawn time. Pavement widths include existing project estimates where mapping lacks measurements.

## Behavior

The browser builds 27,443 directed lane segments and 12,371 walk segments. Cars use the indicated direction on one-way roads. On two-way streets with at least 5 m of pavement they keep right, typically a quarter road width from center, capped at 1.82 m. Continuing cars choose the straightest mapped connection with a small preference for staying on the same road. Crossing roads need a shared vertex to connect. This is a neighborhood simulation with sampled cars and walkers. It does not model measured flows, lane counts, dedicated turn phases or through trips across town.

All 104 modeled directional signal heads connect to their mapped approaches. Signal color and vehicle response share one illustrative cycle with 12 s green, 3 s amber and 2 s all-red per axis. Other mapped controls can affect approaching vehicles without introducing unsupported mast geometry. Stops use a 1.2 s dwell. Amber allows a car too close to brake safely to proceed. A queue leaves clearance plus a 0.72 s headway and a braking allowance. The cycle and traffic densities are artistic choices, unsuited to navigation or engineering studies.

A 64 m spatial grid provides candidates near the viewer. Each actor's appearance and initial placement derive from the source way and position. The runtime streams actors out of range, reuses mesh pools and suppresses activity inside rooms, while swimming and in high aerial views. It samples existing pavement support and screens candidates against the static collider set. Motion steps never exceed 50 ms. Pairwise Rapier shape casts augment the tiled static collision index for cars, pedestrians and the moving viewer. Locally straight, unchanged grades can reuse a clear forward sweep. A blocked pedestrian turns back, while a blocked car stops. Traffic updates after player movement and pauses when the browser suspends the simulation.

Each pedestrian is one closed, indexed, vertex-colored mesh with individually articulated limbs. Eighteen wardrobe variants combine skin tones, hair, shirts, trousers, shoes, hats and backpacks. The stride phase follows distance, and the animation solves hip and knee angles from the ankle path. Cars use the shared procedural coupe and instanced wheels. Close vehicles receive additional body panels and working lamps. Live signal lenses, posed people and vehicle transforms can be exported by traversing `createTraffic(scene,cfg,ground,physics).root` after calling the controller's `update(pos,0,null,0,3,false)` and updating world matrices. Use a snapshot for each location and preserve or expand wheel instances. A static snapshot has no traffic controller.

## Checks

The budget test drives the simulation for 1.2 s at each of 11 mapped signal sites for every preset with the published GLB, real support heights and static collisions. It checks respawn repeatability, lane adherence, pairwise clearance, visibility resets and per-frame geometry limits. Counts below are peaks from the sample. They include all active meshes before frustum rejection and exclude shadow and postprocessing passes.

| Preset | Car cap | Walker cap | Target simulation Hz | Peak draw calls | Peak triangles |
|---|---:|---:|---:|---:|---:|
| Low | 3 | 3 | 10 | 16 | 6,456 |
| Medium | 5 | 5 | 18 | 27 | 12,252 |
| High | 7 | 8 | 24 | 40 | 19,760 |
| Ultra | 10 | 11 | 30 | 56 | 27,780 |

The isolated controller fixture reached the stop line, waited 11.6 s for green and crossed after the 17 s red phase. The stop-sign fixture waited 1.2 s. A 70 m sweep tested the moving obstacles from both walking and driving envelopes and a flying camera. Across 576 walker poses the maximum sole height error on level ground was 7.7 mm or less. Slopes and edges can introduce larger visible foot offsets.

## Conservative occlusion

The instance pass indexes 161,545 vertical wall pairs from the base model's opaque facade and infill primitives. Every candidate needs two triangles with a verified common edge and matching vertical sides. At most six front-facing quads near the camera are considered. Both triangles must be active in the streamed draw lists, and the wall must lie between the clip planes. The test rejects a padded instance box only if its least-covered corner lies inside every side plane of a single wall's projected shadow and safely behind the wall itself. An opening or an exposed corner keeps the instance. Shadow draws always receive the unmodified source arrays.

The occlusion test independently ray-checks 5,040 rejected vertices across 70 camera poses. It exercises a sloping wall, partial overlaps, a missing triangle, a foreground object, transparent and hidden walls, shadow draws and cleanup on an aborted draw. The original frustum test still covers 40 additional cameras without occluders.
