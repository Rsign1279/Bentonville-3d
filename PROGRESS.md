# Bentonville reconstruction log

Progress records validated milestones, not acceptance of the replica. See VALIDATION.md for the final gates.

| Phase | Checkpoint and evidence |
|---|---|
| 01 · Plan | Repository cloned on main. LFS rules pushed first, remote HEAD verified. Blender 4.3.2 opened headless and imported NumPy. Python GIS stack initialized. City boundary tested in reports/extent.json. 30 GiB initially free, project budget below 24 GiB. |

**In progress** · Acquire and compare terrain, imagery, structure, street and vegetation sources.
**Next** · Build ground and road layers, buildings, landmarks, vegetation, materials, optimization, independent checks and delivery in sequence.

## Design decisions

Use NAD83 / UTM 15N, one projected metre per Blender unit. Subtract (391000, 4025000, 350) for numerical stability. Preserve the vertical datum of the DEM. Sample survey rasters on a shared lattice and retain source IDs for audit. Build tiled textured meshes in Python, assemble the master in Blender, and provide binary glTF. Use measured heights wherever possible. Identify missing information explicitly. Keep acquired datasets and working caches out of Git.

### 02 · Acquisition

Completed raster and vector intake checks in reports/inputs.json. The 116 image exports cover the polygon plus 250 m. The 1 m DEM passed the range check over 374 km². Direct native CRS output from the city avoids a systematic shift. The revised area is 92,722,644.5 m². The defined ESRI transformation was checked against a second service projection. Separate LiDAR generations and control sources continue processing. The early Git LFS round trip produced a decoded index image in a separate clone.

**In progress** · Construct and check the terrain solid and transport data.
**Next** · Building consolidation and height assignment.
