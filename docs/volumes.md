# Dimensions of the solid model

[Download the measurement table](../reports/dimensions.csv). It lists the connected components of the shipped [Bentonville GLB](../realtime/Bentonville.glb). The readings describe mesh geometry. They include modeled profiles and foundations, so they should not be treated as surveyed dimensions.

## Pick a part in the sandbox

Click or tap an object in the [browser viewer](../sandbox/README.md). A green box shows the part's extents. The inspector uses the touched triangle and rejoins connected faces across materials. It measures landmarks across texture seams, treats all terrain as one solid and applies the current transform of a displayed tree or procedural window detail. Close-up trees can therefore report the extents of the whole tree. The stored table separates each standard trunk and crown. A photo of an object does not have its own selection.

## Reading a row

* `layer` is the feature family. `node` is the zero-based glTF node index. Terrain tile seams are rejoined and reported as one solid with node −1.
* `instance` is the zero-based tree placement index within a glTF node. Ordinary meshes use −1. `part` indexes connected components after reconnecting the UV seams of landmark meshes.
* `center_e_m`, `center_n_m` and `center_z_m` locate the midpoint of the bounding box in local east, north and up metres. Add 391,000 m, 4,025,000 m and 350 m respectively to recover the project grid and height.
* `east_west_m`, `north_south_m` and `height_m` are spans along the three local axes. An oblique vehicle can have different spans from its bumper length and axle width. A road component can span many streets and changes of terrain. Use the [cross sections](paving.md) for local pavement width and thickness.
* `volume_m3` integrates the signed volume of the oriented triangles about a local origin. Every reported volume is positive. Independent parts can interpenetrate at joints, so summing them can overstate the volume of their union.

## What is counted

The GLB stores 82,443 connected parts including four tree prototypes with two parts apiece. After replacing the eight prototype parts with a trunk and a crown at each of 115,000 actual placements, the table has 312,435 rows. Each row is a mesh component. A car, a courthouse or a bench can contain many components.

The city model has 17,411 city building solids plus one separately counted [Centerton school](west.md). These include 1,330 [supplemental buildings](infill.md), [72 measured homes](clarendon.md) and a revised [community center](bcc.md). There are 1,954 inventory footprints without supported heights. They remain hidden guide lines in the Blender file. An image pixel, shadow, painted pattern or an unmapped object in an aerial photo has no separate volume in the data.

The browser adds close-up [procedural tree meshes](forest-detail.md) and relief on nearby ordinary walls. The window backing, glazing, center bar, sill and eave strips use closed boxes aligned to the building wall triangles, following the project's 3.8 × 3.3 m repeating material chart where the wall permits it. They represent material detail, and their positions have no separate window survey. These camera-dependent additions are outside the GLB inventory. The [custom downtown relief](facade_depth.md) belongs to both the master and GLB.

## Repeat the check

Run the following in the project Python environment after materializing the GLB with Git LFS.

```sh
python scripts/realtime_check.py --dimensions reports/dimensions.csv
```

The check verifies the index ranges, decoded imagery, mesh orientation, closed edges, positive volume and spans and applies each tree's scale and translation before writing the CSV. [The readback](../reports/realtime.json) also includes component counts, minimum spans by group and a SHA-256 digest of the underlying asset.
