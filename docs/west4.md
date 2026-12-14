# Bentonville West · Southwest court

[Building 17,412](west.md) is the separate West High School survey patch in Centerton. The new layer covers the main school's exterior and the approach around its southwest court. It uses the original model's metre scale, registration and building identifier. Pair it at the origin with the existing West terrain and shell.

## Registration

The [generator](../scripts/landmark4/west.py) reads the edges of the existing triangulated walls. Simplification at 2 mm leaves 58 straight runs. The resulting plan has an area of 23,533.70 m², within 0.05 m² of the source [plan calculation](../reports/west.json). Both use the same footprint, so this checks registration only. The two newer wings remain part of the school.

The local design origin is pixel (900, 900) of the georeferenced project orthophoto, or (383644, 4026564) m in NAD83 / UTM 15N. Roof returns establish the general elevations of the parapets, raised roof sections and five ventilation equipment groups. Equipment casings also conceal some interpolation spikes in the original roof mesh. The bus apron, paint, lawn edges, sidewalk ribbons, trees and lamps sample the project surface separately at 8 m and 32 m terrain resolution.

## Visual review

The seventh supplied view guided alignment from the southwest. The camera looks along the striped apron toward the recessed glass entrance. The model shows two floors of paired windows, red brick ends and plinths, broad metal panels and a pale canopy containing four high windows. The approach includes cobalt tables, bollards, three flagpoles, a raised curb, luminaires, white bay lines, amber diagonals and an original yellow school bus. The supplied photo is excluded from the project and every texture.

The framing, panel joints, sections of glass, flagpole location, painted numerals, street furniture and parked bus are visual estimates. The lot has fewer secondary markings. Roof equipment and joints are simplified, and the older roof surface can still show around equipment bases. Lighting and camera perspective differ from the photograph. The visible houses, trees and edge of the terrain differ from the distant skyline. The scene does not establish what those features will look like in 2027.

## Surroundings and checks

The [West source register](west.md#source-and-rights) and [credits](../CREDITS.md) cover the building outline, the January 2025 USGS 3DEP returns and the July 2025 USDA NAIP image. Elevated first returns of multiple-return pulses yield 140 local canopy peaks in the eastern survey window. They guide the positions and sizes of simplified crowns. Eight young trees are visual placements close to the entrance. The 69 roof positions along the north and east edges are estimates traced on the project orthophoto. Those low-detail backdrop shapes have no separate inventory or interior records.

For each terrain resolution, the campus supplement has 2,905 closed solids, 58,584 triangles and 23 material batches. The component checks on both meshes found positive volume and nonzero triangle area. Materials use the [procedural finishing code](../scripts/landmark4/finish.py). Rebuild the [West data](west.md#rebuild) before using the [campus exporter](../scripts/campus_models.py).
