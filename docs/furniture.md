# Street assets

The [OpenStreetMap source and terms](roads.md) apply. Run `python scripts/street_assets.py` after preparing the OSM layers and both DEM lattices. This writes `derived/furniture.npz` with metric local coordinates and [a validation report](../reports/furniture.json).

Each assembly originates at a mapped node. No asset here has a surveyed height tag. All geometry is a procedural proxy. Orientation follows the nearest mapped walking or cycling path except for signals, which use their tagged approach. Width, orientation, post position and visual design are uncertain. In particular the signals indicate controlled locations, not an inventory of installed masts.

| Feature | Mapped counts | Proxy dimensions in metres |
| --- | ---: | --- |
| Bench | 111 | 1.80 wide, seat approximately 0.47 deep and 0.45 high. Slats use a 0.12 pitch. Backrest rises to 0.95 unless explicitly absent. Armrails appear only when tagged. Wood, metal and stone follow tags where present. |
| Waste basket | 76 | Ordinary baskets are 0.47 across and about 0.87 tall with a rim. Dog waste bins are 0.34 wide and 0.46 tall on a 1.42 post. Bag dispenser only where tagged. |
| Bicycle parking | 49 | One 0.72 wide, 0.78 high tubular hoop marks each outdoor site tagged as stands. The hoop count represents locations, independent of reported bike capacity. |
| Street lamp | 8 | 0.126 diameter pole topped by a 0.31 diameter diffuser and 0.45 cap, about 5.54 high. |
| Vehicle signal | 104 | A single 0.39 wide, 1.055 high head centred 5.91 above local terrain with three unlit 0.236 diameter lenses. The cantilever post is placed half the OSM road width plus 0.85 to the right of travel. Only directional vehicle controls with an unambiguous tagged approach and width qualify. 152 other controls were omitted. |

The five original material indices are dark metal, timber, steel or masonry, glass and black. Interpenetrating closed solids form mechanical joints and foundation posts extend at least 0.30 below the lower of the two terrain surfaces at their centres. Tests check positive volume for each connected solid, winding, watertightness, finite coordinates, face uniqueness including co-located duplicate vertices, degenerate triangles and NPZ readback. These tests do not rule out clashes with other map layers. See the script for joint dimensions and tolerances.

The [surveyed plaza](landmarks.md#square-survey-refinement) adds three independently checked solids and three materials after the five street materials. Three additional non-emitting lens materials separate the traffic signals from the eight luminous streetlamp diffusers. Run with the original 2025 LAZ cache. The final count of 2,794 solids includes those three. The GLB writer reads the fitted coefficients from reports/plaza.json for the coarser grid.
