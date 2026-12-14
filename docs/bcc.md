# Bentonville Community Center

The [building script](../scripts/bcc.py) replaces the earlier sparse roof estimate for OpenStreetMap way [751973534](https://www.openstreetmap.org/way/751973534). It produces one connected envelope for the center and 485 additional solids, including inclined roofs, the entrance, projecting window frames and enclosed mechanical equipment. [Read the fit parameters, source hashes and topology results](../reports/bcc.json).

## Source measurements

* The site spans two public-domain USGS 3DEP point clouds from AR Western B24, block 1. [15SUA890210](https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/LAZ/USGS_LPC_AR_Western_B24_15SUA890210.laz) and [15SUA900210](https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/LAZ/USGS_LPC_AR_Western_B24_15SUA900210.laz) both report GPS times on January 2, 2025 within the site window. The acquisition, coordinate frame and limitations are discussed in [the elevation notes](elevation.md). USGS supplies the measurements. The building reconstruction is an independent interpretation.
* Roof edges, eaves, service enclosures, plant footprints and roof colors follow [Arkansas GIS Office ADOP 2023](ortho.md) and airborne returns. In the rotated frame, the largest repeating green-channel brightness signal between 0.52 and 2.5 m on the eastern roof was near 0.609 m. On the entrance it was near 0.615 m. These are close to twice the source resampling interval, so aliasing is possible. The modeled 0.61 m standing-seam interval is an interpretation. The west roof lacks the same visible signal and remains a solid uninterrupted sheet.
* Plan orientation and entrance access follow © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright), via the [Geofabrik extract](roads.md). The east footway ends at approximately 390054.47 E, 4021343.44 N. The modeled threshold center is at 390054.05 E, 4021343.45 N. The projected door pair is decorative. A navigation action can enter the model without cutting the envelope.
* The [full attribution ledger](../SOURCES.md) also covers the Arkansas ground grid. The building floor base is lowered to intersect each ground mesh.

## Fitted roof elevations

Coordinates are metres relative to easting 390000, northing 4021300 in NAD83 / UTM zone 15N. Local axes rotate clockwise by 1.98° from the easting and northing axes. The script selects roof samples in rectangular interior windows after withholding and noise filters. It fits absolute elevation as a constant and two slopes, using a robust loss. The 196,195 retained site observations include the grounds, walls and other surfaces. The four roof fits use 36,175 observations.

| Roof region | Returns | Main slope | Median absolute residual | 95th percentile |
|---|---:|---:|---:|---:|
| West hall | 19,192 | 12.44% up toward local north | 0.014 m | 0.036 m |
| East hall | 10,154 | 12.50% down toward local east | 0.007 m | 0.019 m |
| North hall | 5,219 | 12.45% down toward local east | 0.006 m | 0.016 m |
| Entry | 1,610 | 12.36% up toward local east | 0.005 m | 0.015 m |

These are fitting residuals on the selected survey returns. They do not measure building-wide accuracy or independent positional error. The shell combines the two nearly parallel eastern roof zones into a continuous volume. The separate finish decks retain all four fits.

The enclosure was traced inside the roof eaves and cut back beneath the eastern entrance overhang. The resulting 5,462.15 m² enclosure has a plan intersection over union of 93.56% with the older 5,810.82 m² OSM polygon. No other solid footprint in the original modeled inventory intersects the revised shell. The physical glass strips, door leaves, trim profiles, seam dimensions, casing details, colors and mullion spacing are visual interpretations of the existing material and architectural context. There was no verified street-level elevation survey or detailed interior plan. The two independent plant courts include only principal forms supported by the imagery or returns. Hidden duct routes and building services are unresolved.

## Rebuild and checks

From the project root run `python scripts/bcc.py` after preparing the city DEM and the 8 m and 32 m lattices. The program checks SHA-256 and caches about 85.5 MB of LAZ inputs under `raw/bcc/`. This isolated cache leaves the earlier citywide DSM selection intact. For offline use, preserve the two named tile files in that directory.

The script writes `derived/bcc_shell.npz` and `derived/bcc.npz` for the sandbox and the corresponding `bcc_shell8.npz` and `bcc8.npz` for the master. The script reads the files back through the project’s [topology test](../scripts/realtime_check.py). Both meshes have 48 vertices and 92 triangles for the envelope and 3,884 vertices and 5,828 triangles for the attachments. Components passed nonzero face area, positive volume, directed edge pairing and three-axis extent checks. The individual parts intentionally overlap at their joints. These checks do not establish the absence of all cross-object intersections.
