# July 2025 aerial update

Credit **U.S. Department of Agriculture, National Agriculture Imagery Program (NAIP), Farm Production and Conservation Business Center (FPAC-BC), Geospatial Enterprise Operations (GEO) Branch**. The 2025 imagery is for visualization. Do not rely on it for survey or engineering work.

The [USDA national NAIP ImageServer](https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer) is the image source. Its Arkansas primary tile names record July 11 and July 19, 2025. The [USDA 2025 Arkansas dates](https://www.arcgis.com/home/item.html?id=424be57734c5481694f31f5c675a3fac) provide additional date context. Both detailed sites fall on the July 11 flight. The two exports use 0.60 m RGB pixels in NAD83 / UTM zone 15N (EPSG 26915), resampled by USDA. Resolution describes pixel spacing. Position accuracy and building heights require separate measurements.

## Rights and provenance

The [USDA digital rights policy](https://www.usda.gov/policies-and-links) identifies most public materials as public domain and requests image credit. It distinguishes specifically labeled third-party material. The national USDA NAIP service showed no such exception. A [catalog record for the same national service](https://www.arcgis.com/home/item.html?id=061537e1c20744cb95506c12a028bff4) maintained by the California Department of Technology describes illustrative use and requests FPAC-BC GEO credit on derivative products. The service supplied the imagery directly. The processing clips, reprojects, mosaics and compresses photos for visualization. No endorsement is implied.

The USGS NAIP Plus inventory still showed 2023 primaries for these locations. The Arkansas GIS Office statewide image service also supplied 2023 photography. The local 2024 Benton and Washington County item had no specific reuse terms. The [Microsoft Planetary Computer catalog](https://planetarycomputer.microsoft.com/api/stac/v1/collections/naip) helped identify the 2025 flight, but its collection metadata labels the license proprietary. No pixels were taken from these candidate 2024 or Microsoft services.

## Recreate

Run `python scripts/refreshed_imagery.py` in the project environment to obtain the two focused GeoTIFFs. The output bounds below give west, south, east and north in metres.

| File in derived/ | Bounds | Pixels |
|---|---|---|
| clarendon_2025.tif | 389670, 4019328, 390330, 4019844 | 1100 × 860 |
| community_2025.tif | 389400, 4020750, 390600, 4021950 | 2000 × 2000 |

After terrain preparation, `python scripts/refreshed_imagery.py --city` also assembles `derived/naip_2025.tif` over the master tile footprints. It filters the source mosaic to Arkansas 2025, requests RGB JPEG windows at quality 92, and writes a sparse tiled GeoTIFF with JPEG quality 94. Empty space outside requested windows is intentional. The service represents the latest available image catalog, so repeat acquisition may change. Preserve `raw/naip2025/` to repeat the exact inputs. The local `derived/naip_2025.json` records request URLs and input SHA-256 digests. No raw imagery is committed.

## Checks

The query returned 16 primary Arkansas names in the city tile envelope. The build assembled 59 windows. All 151 terrain tile footprints decoded, with no nearly black samples after reducing each footprint to a 256 × 256 grid by averaging. Reprojecting the two focused patches from the completed mosaic yielded pixel correlations of 0.98270 for Clarendon Heights and 0.98272 for the community center against the independent focused requests. These are consistency checks between different requests to the same provider. The 265,644,045-byte mosaic has SHA-256 `0821086ec87f885251294611a416b2ae0dfd21bcdeaff181e5f53ae755a6cda1`.
