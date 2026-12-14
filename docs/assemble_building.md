# Assemble a furnished building study

Use the building number shown in the sandbox to export its assigned rooms together in one metric GLB. The [assembler](../scripts/assemble_building.py) runs offline in Python 3.9 or newer with the standard library. The expanded project ZIP or a checkout with Git LFS files downloaded supplies the required assets. There is no dependency on Blender, a browser, Node or the raw survey files.

Run from the root of the checkout. The examples assemble Bentonville High School with the ceilings hidden and Bentonville West with the ceilings visible.

```bash
python3 scripts/assemble_building.py 10 --cutaway
python3 scripts/assemble_building.py 17412 -o .tmp/west.glb
python3 scripts/assemble_building.py --check
```

The first example writes `.tmp/assembled/building-10-plan.glb`. Without `--cutaway` the default filename ends in `-10.glb` for building 10. Choose a different filename inside the project with `-o`. Existing files are protected from overwrite. The accepted range is 1 through 17,412. Ground visits have no assigned rooms.

| Number | Example | Assigned rooms |
|---:|---|---:|
| 10 | Bentonville High School | 7 |
| 17412 | Bentonville West High School | 7 |
| 17339 | Bentonville Community Center | 5 |
| 17397 | Clarendon Heights home | 4 |
| 2952 | Residential example | 2 |
| 406 | Workshop and office | 2 |

## Viewing the result

In a glTF viewer choose the first camera, or import the GLB in Blender and select an entry camera. Each camera name begins with the room number. The cutaway also provides a north-up orthographic camera named **Plan**. The glTF standard leaves the starting camera selection to the viewer. An orbit view outside a closed room will show its walls. Use material preview or environment lighting to view the PBR materials. The room GLBs include emissive light surfaces. Ceilings are detached from the cutaway scene while the light fixtures, trim, walls, floors and furniture remain.

This file groups separate, illustrative room studies at their assigned positions. Each room has its own entry camera. Switch cameras to visit the next room. The export does not infer doors or corridors between distant placements, reconstruct a surveyed interior, or include the exterior city mesh. Use the interactive sandbox for navigation and animated activity.

## Placement and provenance

[Room assignments](../reports/interior_layouts.json) determine which models to load from [the room library](../realtime/interiors), their relative placement, orientation and horizontal fit. The [building-use table](../reports/interior_uses.json) identifies venue names and the West High campus. West uses its own seven models. Other assignments use the standard examples. Signs, colors and poses belong to the shared template. For instance, a secondary school can inherit a Bentonville High sign. The assembler prints a notice whenever an assigned template originates at a different building. The sandbox can vary furniture and finishes by building number.

The scene uses local metres, with X east, Y up and Z south. Its origin is the center of the rotated room set's axis-aligned horizontal bounds at study floor height. Scene extras store the origin's easting and northing in NAD83 / UTM zone 15N, EPSG 26915. Add local X to that easting and subtract local Z from that northing. There is no vertical survey registration. Room parent nodes store building number, one-based room index, source model, source building, yaw and horizontal fit. For reduced footprints, both horizontal axes and the camera's local horizontal position receive the fit factor. The height of the furniture and the camera remain unchanged. Source texture and geometry bytes are retained. The [credits](../CREDITS.md) and [source register](../SOURCES.md) apply to the assembled model.

## Checks

The `--check` command verifies all 45,381 assignments across 17,412 buildings, verifies the hashes of the 37 source assets against [their manifest](../reports/interior_models.json) and builds both variants of the six examples in memory. It checks the GLB headers, room transforms, IDs, camera matrices, ceiling visibility, mesh and texture ranges and exact source buffer bytes. The checks cover model consistency. They cannot establish that a private room looks like the study.
