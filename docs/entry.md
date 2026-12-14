# Entering a modeled building

Select the body or roof of a building in the [sandbox](../sandbox/README.md) and choose **Enter building**. Enter on the keyboard uses the selected building or the closest shell within nine horizontal metres. Use WASD or the joystick to move, drag to look around and check your position on the north-up outline. **X-ray** lets you see the street outside through the walls. **Exit** or Escape returns to your exact earlier position and mode.

The interior is a walkable visualization of the exterior survey. It does not represent a real door, private floor plan, access permission, subdivision into rooms, upper floors or furnishings. The viewer builds a temporary scene from the GLB geometry on demand. The Blender master and GLB keep their closed, georeferenced exterior geometry. The indoor controls are specific to the sandbox.

## Directory

Use **B** or the building icon to open the [building finder](directory.jpg). The first 17,412 numbers select existing 3D shells, including [West High](west.md) outside the municipal boundary. The next 1,955 offer [ground visits](ground_visits.md). These numbers belong to this version. They are independent of the numbered lots in Clarendon Heights. **See from above** moves directly over the chosen site. The reset button returns to the selected landmark.

## Method

[The entry index](../sandbox/rooms.js) groups connected geometry across materials. For the custom landmark meshes each node is one building. Pairing projected edges of upward roof triangles extracts the footprint and preserves inner courtyards. The first position is selected from valid roof triangle centroids and a grid of 49 candidates to maximize wall clearance. The floor uses the terrain at the starting point, constrained by the footing and lowest roof return. The camera is normally 1.68 m above this plane and lowers under short roof spans. Wall collisions use the polygon and a clearance of up to 27 cm. Entry and exit reposition the camera without cutting speculative openings into facades.

[The indoor display](../sandbox/inside.js) follows the underside of the existing roof triangles. The translucent walls, one-metre grid, wood tone and lighting are visual aids. A shaded floor and ceiling delimit the available space. Neither the visual treatment nor the horizontal plane is a survey of the inside. Selecting an object in a photograph cannot supply a building where no volume exists.

## Verification

After installing the sandbox dependencies, run `node sandbox/check_rooms.mjs`. Append `--report` to regenerate [the per-layer results](../reports/rooms.json). The check loads every exported building, matches the count with the independent GLB readback by layer, verifies each starting position against the exterior collision grid and tests clearances, two valid displacements, and rejection of exterior points. It checks each start mathematically. Browser tests are separate and sample a subset.
