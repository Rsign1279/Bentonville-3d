# Constraints and workarounds

The cloud user lacks root-directory write permission even with command escalation. The build runs in a private mount namespace with the checkout at `/BentonvilleReplica`, backed by `/workspace/BentonvilleReplica` on the host. No system installation is required. Rebuild scripts work relative to the checkout.

## GitHub delivery resolved

The initial Git and Git LFS transfers stalled at `76e75f7` with upstream HTTP 503 responses. Once service resumed, the history passed a fresh secret scan and the Git LFS transfer completed for all 341 historical objects. The [main branch](https://github.com/Rsign1279/Bentonville-3d/tree/main) advanced to the phase 10 commit `162945e`. A new GitHub clone passed Git and LFS integrity checks, GLB readback, Blender opening and a downtown test render. The later phase 11 update reached GitHub at `b4de3c0`. Phases 12–14 also reached GitHub through `8f8d702`. Transient HTTP 503 responses required retries.

## Source availability and time differences

* The Arkansas ground service supplied continuous coverage. The 0.5 m product was resampled to 1 m and meshed at 8 m and 32 m for memory and rendering limits. These grids smooth short slopes and small features.
* The initial historical LiDAR download stopped at 738 of 2,255 candidate octree nodes. Five current 1 km² tiles were incorporated into the initial 1 m surface. That surface covers about 29% of the city. A second, footprint-only pass used 530 more historical nodes and eight additional January 2025 tiles, four shared with the two detailed sites. Its [1,330 new volumes](docs/infill.md) include 616 buildings with older observations. The USGS server interrupted two large transfers. Partial HTTP requests recovered the prioritized 15SUA860190 tile. The other missing heights remain unresolved. [Acquisition manifests](docs/elevation.md) preserve the successful selection. Alternate heights come from tags or footprint estimates.
* The current aerial layer dates to July 2025. It predates some work on the Walmart Home Office campus and the Crystal Bridges expansion. The [2026 records and 2027 project estimates](docs/changes.md) provide context. A citywide survey of 2027 conditions cannot exist yet. The model suppresses preconstruction heights where identified. [Landmark notes](docs/landmarks.md) detail the remaining omissions. An initial Walmart Museum reference request failed with HTTP 503. The later [reference pass](CREDITS.md) recovered an October 2026 photo, twelve other licensed photos and eight aerial windows. Street-level coverage remains uneven. Procedural walls and the two custom elevations are interpretations.
* Explicit width tags cover only part of the route network. No complete curb, sidewalk, marking or street fixture survey was available. Mapped furniture uses approximate shapes. Tree survey heights and species are sparse. The [canopy estimates](docs/forest.md) miss many street trees.
* City GIS services do not state a separate redistribution license. Raw municipal layers and working downloads are excluded. See the [rights ledger](SOURCES.md) before redistribution.

## Building access

The sandbox supports all 17,411 city shells and the additional West High building. The other 1,954 mapped footprints have [ground visits](docs/ground_visits.md) and lack measured building volumes. Verified plans for room divisions, upper storeys, interior fittings and door locations were unavailable. The optional Open shell view uses the full footprint. Lot 37 in Clarendon Heights was still being built during the January 2025 survey. The center’s window layout, the house trim and many planting heights are approximate. See [the indoor guide](docs/entry.md).

## Realism pass 1

Landmark photos have uneven dates and angles. [Credited references](CREDITS.md) include aerial-only observations where current licensed elevations were unavailable. The school in Centerton has a separate patch with one modeled building. The imagery shows other structures there, but there is no contiguous road or terrain across the municipal gap. The 2025 channel replaces the historic lake extent as the reference at Bella Vista. No later excavation or refilling is assumed.

The [comparison notes](docs/reference_review.md) show remaining conflicts between the retained canopy and open pavement at Thaden Field, a possible tree on an infield at Memorial Park and an apparently level highway crossing. Crystal Bridges lacks the open gap below the gallery. The Peel Mansion tower, library entrance recesses and many surrounding buildings need further measurements.

The lighting, vegetation shapes, parking proxies, window patterns and many streetscape dimensions are interpretations. Only mapped lamp nodes receive streetlamp lighting. Intersections, bridge separation, blocked road sections and incomplete lane and sidewalk records limit the assisted driving model. The browser tests exercise software WebGL. They cannot certify hardware frame rates or universal device support.

## Accuracy and modeling limits

The [acceptance report](VALIDATION.md) includes every sampled control and visual review. Road and landmark checks exceed 2 m at multiple locations. Repeated airborne observations and Microsoft height estimates disagree by more than 10% for many buildings. Neither supplies an independent current survey of roof heights. The model leaves 1,954 footprints without volumes and 49 building pairs have overlapping plan areas. Mesh and file checks passed for the properties tested. Complete absence of interpenetration, z-fighting and airborne components remains unverified. A fully surveyed, current and photorealistic city would require new observations and further modeling.

## Realism pass 2

**Accuracy of rooms.** All 17,412 existing entries have furnishings, but there is no comprehensive licensed survey of actual room layouts, ceiling heights, furniture or occupants. Public names, mapped themes and envelope sizes inform these examples. [5,515 sites have unknown use](docs/interior_uses.md) and 7,829 use a broader land-use classification. The 1,955 ground visits include the north addition at Crystal Bridges and remain outlines only. Private and future interiors cannot be verified from exterior imagery.

**Scope of exploration.** Walk around a furnished room and use the controls to visit another. A continuous network of connecting doors, corridors and floors would require information missing from the survey. Open shell still provides free movement in the full footprint. Horizontal checks cannot establish actual ceiling clearance or detect every intersection between props. In the separate GLB and Blender examples, signs and colors can be reused from the example venue. Ambient characters are fictional and move only in the sandbox.

**Frame budget.** Hiding the outdoor draw while viewing a furnished room reduced the median to 61.7 ms in the CPU test. The outdoor median was 691.15 ms. Neither achieves 30 frames per second here. Hardware acceleration is recommended. The test checks desktop and simulated touch navigation, without physical phone or hardware GPU measurements.

## Realism pass 3

**Collision limits.** The city uses continuous Rapier shape casts, slope and pavement checks, 32 m tiles and a conservative swept turn. The driver remains on the mapped route graph. A driver can encounter a road closure where terrain, a mapped obstruction or an inferred object conflicts with the street. Vehicle suspension, tire slip and deformation are approximations. Trees use protective envelopes. Some tiny details fit below step clearance. Hands and water droplets are rendered overlays. Objects in illustrative rooms use rest poses or bounding volumes. Teleports through the destination and room selectors are deliberate. The passage tests sample many paths and cannot prove zero clipping at every coordinate, angle or speed.

**Water data.** There is no surveyed bathymetry, swimming permission, visibility measurement or uniform creek width. Display depths follow shore distance, and the water level follows the modeled ground. The browser cuts away the terrain locally. Six-centimetre shoreline sampling, near-degenerate banks, disconnected channels and conflicts between old terrain, aerial images and current mapping can create visible seams. Surface motion uses animated normals and light effects. Refraction and reflection use the visible scene with an analytic sky fallback. No current, tide or fluid dynamics were measured. Swimming is for virtual exploration only.

**Representations.** The outdoor city, full-footprint inspection, furnished rooms and detailed underwater scenes use different representations. The static city GLB retains survey geometry and adds a film and stream ribbons. The animated lake and pool studies are separate. The web viewer handles contact, movement, breathing and interactive effects. The Blender and GLB exports require a runtime for interactive physics.

**Performance.** Software rendering was slow at the lake views and timings varied between runs. See the [paired benchmark results](VALIDATION.md#synchronized-browser-performance). Tests did not establish smooth frame rates on a hardware GPU, a physical phone or a low-memory device. Managed Chromium restricted direct local-file navigation. The portable page was served alone on loopback during verification.

## Realism pass 4

* The seven inline photos were visible for modeling. The environment provided no accessible attachment files or URLs. No original, edited copy, pixel sample, embedded texture or watermark from the seven is stored in this project. The [comparison gallery](gallery/campuses.html) lets the viewer choose each photo on their device. It compares the previous and current renders by default. Exact photo overlays and numerical camera calibration remain unavailable.
* The dates differ. Both Crystal Bridges cameras include the north addition. Historic bridge foundations, projected site grades, stylized foliage, lower parking density and West High's finite terrain patch remain visible. The red slide follows 3DEP returns. The fountain is static. High school lettering and gate placement use an inferred elevation. Camera fits, façade rhythm, some heights and materials remain visual estimates. The project cannot certify a photographic match or a 2027 survey.
* Existing building IDs, room assignments, site links and safe-zone logic were retained. The prior browser release had no separate missions, persistent game saves or save-file schema to exercise. Entry uses the existing transition to furnished studies, with illustrative rooms.
* The cloud browser has a software WebGL adapter. The frame tests include synchronous pixel reads. A hardware GPU, physical touch display and smooth hardware frame rate remain unverified. See [measured results](VALIDATION.md#15--realism-pass-4).

## Realism pass 5

* The 64 km 3DEP relief uses 320 m sampling and a masked overlap under the city. It supplies a horizon. The municipal model, separate West High site and existing playable area do not cover every Northwest Arkansas town. The earlier survey date and coverage exceptions still apply. No verified citywide 2027 model is available.
* The reference was viewed only for art direction and camera composition. The project uses its own geometry and shaders. Vehicle liveries, residents, electrical spans, mailboxes, fences, residential accents, lane wear, plant species and signal schedules include procedural choices. Some roads lack lane or pavement detail, vegetation is sparse in places, and orthophotography can look soft or show baked shadows at street level. Repeated facades, triangulated roofs and simplified people and cars remain visible. A photographic match across the whole world is unverified.
* Traffic uses the measured network where available and simulated phases. Representative vehicles and pedestrians stream near the player. Their timing, lane assignments and volumes do not reproduce live traffic. The static downloads preserve example poses. The web sandbox supplies animation, collisions, driving, swimming and interior transitions.
* Software WebGL remains slow. Static shadow cascades are cached. Cars and walkers have contact shading that follows each pose, without full-length moving sun silhouettes. Low skips cascades and the full-screen effects. The shipped textures use compressed JPEG and PNG delivery and the viewer streams and reuses textures. Decoded graphics memory and frame times on physical laptop and discrete GPUs remain unmeasured. The tests do not establish real-time performance everywhere.

## Pass 6 · Model coverage and accuracy

This pass supersedes earlier statements about flat models in the active sandbox. Retained ground-visit records and the original GLBs describe older representations. Height evidence remains incomplete. We inferred heights for 1,954 city footprints and a supplemental museum wing. Door locations, facade details, opening hours implied by lighting, room use and interior design are illustrative. See [the register](docs/volume6.md) for the evidence behind each height.

[Movement and placement results](docs/pressure6.md) cover static geometry at specified probe positions and speeds. The 63 pairs of overlapping original plans remain visible in the audit. Projected foliage extends over 483 sites. Neither statistic asserts that every branch, interior object or detailed facade has an independently measured shape. The tests check exposed road and path surfaces and trunk clearances. They exclude dynamic traffic during the exhaustive sweeps.

The room system uses linked door transitions, with a single furnished room active. Twenty-four low entrance edges and five short door leaves need special attention in any full-height character port. Ninety-five rooms use a smaller horizontal fit and 1,584 use reduced vertical envelopes. Measured human headroom, all storeys and continuous private floor plans remain unverified.

The [standalone loader](docs/BTA6.md) verifies data transfer, streaming, geometry and spawn points with pinned dependencies. BTA gameplay, multiplayer, saves and campaign progression require integration and separate tests in the destination game. No changes were made to that repository.
