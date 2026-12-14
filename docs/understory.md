# Ground cover for instancing

Run `python scripts/understory.py` after [plantings](plantings.md) and terrain preparation. The script reads `derived/habitat.npz` and builds `derived/understory.npz`. The [check report](../reports/understory.json) includes the input digest, geometry counts, contact depths and measured exposure above both terrains.

## Evidence and limits

The 80,000 positions are a subset of 232,844 qualifying habitat samples. All retain the original easting and northing. A seeded selection gives preference to geographic spread by taking one sample per occupied 32 m grass cell and 64 m shrub cell before denser infill, subject to per-class budgets. It keeps 56,467 grass patches, 21,500 shrubs and all 2,033 possible rocky patches. Minimum separation is 2.83 m.

The parent [placement method and credits](plantings.md) describe terrain, vegetation cues and exclusions. Sources include [USDA FPAC-BC GEO National Agriculture Imagery Program](https://apps.geo.fpac.usda.gov/geo-imagery/rest/services/naip/conus_naip/ImageServer) July 2025 imagery, [USGS 3DEP](https://www.usgs.gov/3d-elevation-program) airborne data, Arkansas GIS Office elevation and [City of Bentonville GIS](https://gis.bentonvillear.com/arcgis/rest/services) inventory and limits. Federal material follows the [USDA attribution guidance](https://www.usda.gov/policies-and-links) and public domain terms described in the [source register](../SOURCES.md). Access and land-use masks include © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The register also covers rights in building footprints, pre-existing canopy estimates and municipal inputs. No extra datasets are downloaded by this script.

The visible grass blades, seed heads, shrub canes and foliage, and individual stones are procedural illustrations of likely cover. The evidence resolves vegetation patterns and possible exposed banks. It cannot determine individual species or confirm a particular rock. Neutrally coloured shoreline concrete or gravel may look similar to stone. A sample's estimated extent controls its maximum illustrated radius. Small variation in pose, height and shape uses repeatable numerical seeds.

## Mesh and transform conventions

| Fields | Meaning |
|---|---|
| `vK`, `fK`, `matK`, `colorsK` | Local metre vertices, triangle indices, per-face material indices and a per-prototype sRGB byte palette. Replace K with a digit from 0 to 8. |
| `kind` | Prototype index, with 0–2 for grass, 3–5 for shrubs and 6–8 for stone groups. |
| `scale`, `angle` | Positive XYZ scale factors, followed by a right-handed rotation about local Z in radians. |
| `sites`, `sites32` | Final translations on 8 m and 32 m terrain respectively, local east, north and up. Add (391000, 4025000, 350) to recover projected site coordinates. |

Scale and rotate each prototype before adding the supplied translation. Both arrays include a small terrain embed, deepened on steeper banks to keep all individual root sections or lowest stone contact points buried.

## Checks

Every prototype passed opposite oriented edge pairing, finite vertices, nonzero triangle area, duplicate geometric triangle rejection and positive signed volume per component. Each also passed topology after applying a representative small scale and rotation at a 12 km local coordinate offset in float32. The builder checks that every transformed plan radius stays inside its source extent. It samples all grass and shrub basal vertices and the lowest point of each stone against both terrain triangulations. The minimum contact depth was about 9 mm. A second check evaluated the highest grass and shrub vertex or every stone vertex, finding at least 63 mm of exposed geometry in every instance on both grids. Some embedded stone groups on slopes show only a downslope edge. These geometric checks concern the prepared instances. They do not test species identity, individual leaf collisions or downstream rendering.
