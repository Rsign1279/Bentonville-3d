# Courthouse and Walmart Museum relief

The [relief script](../scripts/facade_depth.py) adds 583 closed solids to the two registered street elevations. The [measurement log](../reports/facade_depth.json) gives the individual counts, fit parameters and physical checks.

Run `python scripts/facade_depth.py` from the repository root after generating the 8 m and 32 m terrain, both facade images, and the building inventory and meshes. Keep the survey tile `raw/lidar/391000_4025000.laz` in the working cache. The two output files are `derived/facade_depth8.npz` for the master and `derived/facade_depth.npz` for the sandbox. Both use local east, north and up in metres. Their coordinates are identical because the landmark front elevations use fixed world heights. The stair base reaches below both ground grids.

## Airborne measurements

Each front has a local frame. Along the wall, the first coordinate increases from the start to the end of its [registered frontage](../scripts/structures.py). The second coordinate measures projection toward the street. Vertical measurements start at the reference grade in the building inventory.

* The Benton County Courthouse stair flight uses 324 filtered returns from the sloping entrance. A robust linear fit to the flight gave a vertical RMS residual of 0.033 m. The sampled span was 10.72 m. The derived flight reaches about 6.58 m from the modeled wall. The 14 levels follow the project’s [front elevation](../scripts/courthouse.py). The first includes the landing. The exact nosing locations and the concealed area under the landing remain estimates. The solid side cheeks follow nearby elevated returns. The survey and the artwork disagree on the stair centerline, so the measured flight is offset toward the north.
* The Walmart Museum canopy uses 203 filtered returns. A plane fit gives a vertical RMS residual of 0.030 m across a span of 14.22 m and a projection of 1.55 m. The fitted height varies both outward and along the wall. A solid sloping panel and valance share this plane. The panel thickness of 0.095 m and the valance depth are visual estimates.
* Both residuals summarize filtered samples within the fitting regions. They cannot establish absolute building or survey accuracy. Airborne measurements come from public-domain USGS 3DEP, AR Western B24, block 1. See the [elevation notes](elevation.md) and [source ledger](../SOURCES.md).

## Architectural interpretation

Windows, raised lettering, cornices, muntins, arches, pilasters, trim and storefront frames follow the two [illustrated elevations](landmarks.md). Their shapes use the original material coordinates and relative heights from the modeled frontages. For lettering, the script traces light pixels in the project’s own rasterized signs, preserves openings within letters and extrudes the outlines. Four opaque backing plates cover the painted inscriptions underneath the raised letters to prevent ghosting along oblique sight lines. Trim projection, color and assembly thickness are approximate. No wall openings or interiors were inferred. The [Walmart Museum illustration](../scripts/walmart_museum.py) remains unverified by street photography.

The [topology check](../scripts/realtime_check.py) reads both outputs and tests paired directed edges, nonzero triangle area and positive volume for each connected component. Every piece has positive extent in all three axes. No float32 vertex positions are duplicated. For 582 solids, at least one vertex lies inside the stored wall band by more than 8 mm. The valance has two vertices about 22 mm inside the measured awning assembly. Intentional embedding connects individual closed parts. These tests cannot exclude all visual intersections with adjacent layers.
