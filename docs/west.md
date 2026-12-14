# Bentonville West High School

Bentonville West High School is in Centerton. This separate scene patch covers a 960 × 960 m square in NAD83 / UTM 15N, from (383104, 4026144) to (384064, 4027104). The West High model covers the **primary building**. Other campus buildings and nearby homes appear in the aerial imagery. They are outside the citywide coverage count. The terrain does not provide a continuous route to the Bentonville municipal mesh.

## Source and rights

* © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, from the [project Arkansas extract](roads.md). [Way 651787802](https://www.openstreetmap.org/way/651787802) identifies the campus. [Way 651787776](https://www.openstreetmap.org/way/651787776) is the 18 December 2024 building outline. The script checks that the building lies inside the campus and projects it with the city's datum transformation.
* USGS 3DEP AR Western B24 block 1, [tile 15SUA830260](https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/AR_Western_B24/AR_Western_1_B24/LAZ/USGS_LPC_AR_Western_B24_15SUA830260.laz), public domain. The recorded survey date is 1 January 2025 UTC. Heights use NAVD88 metres. The [project terrain](elevation.md) comes from Arkansas GIS Office bare-earth elevation. See the [source ledger](../SOURCES.md) for credits and terms.
* USDA National Agriculture Imagery Program, Farm Production and Conservation Business Center, Geospatial Enterprise Operations Branch. The 11 July 2025 orthophoto is a 60 cm RGB export from the [NAIP service](https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer), resampled onto the patch bounds and converted to JPEG. See [credits and rights](refreshed_imagery.md). Use this imagery for visualization only.

## Method and checks

The aerial shows two additions missing from the OSM outline. LiDAR returns support both. The north extension projects 19.802 m and the west extension 18.586 m. Each is measured at the 99.5th percentile of distances normal to its original wall. The observed side limits agree with the original wall endpoints to within 0.48 m. Both extensions are part of the same closed shell.

The processor rejects withheld, noise and multi-return observations, keeps points 2.3 to 35 m above grade and uses a 0.35 m inward margin. Eleven nearest returns supply the median roof height at each mesh vertex. The roof follows real height changes. Equipment and parapets may be smoothed. The projecting trim follows measured wall segments and nominal material bays. Its materials, spacing and dimensions are illustrative. It supplies no information about floor or room layouts.

The [audit](../reports/west.json) records geometry and source hashes. The two terrain grids use the same southwest-to-northeast diagonal as the project and a closed skirt down to 285 m. Triangle centroid heights agree with terrain interpolation within 0.01 mm. Each school mesh has a single positive-volume component. Minimum tested roof clearance was 2.54 m. All 2,852 real-time and 7,585 master trim components intersect the saved walls.

Every nineteenth interior return more than a metre inside the footprint was held out of roof fitting. The 22,460 test returns gave a median absolute vertical residual of 0.009 m in real time and 0.008 m on the master. The corresponding 95th-percentile residuals were 0.923 m and 1.077 m. These values check interpolation within one survey. Independent accuracy remains unverified.

## Rebuild

Prepare the project DEM, Arkansas OSM extract and USGS tile index, then run the following from the repository root.

```bash
python scripts/pass1_references.py --west-only
python scripts/west_cloud.py
python scripts/west.py
```

The outputs are `master/finishes/west.jpg`, `reports/west.json` and the `west`, `west_ground` and `west_details` NPZ layers in `derived/`. The 8 m versions carry the suffix `8`.
