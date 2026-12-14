# Entering a modeled building

Choose **B** → **Choose a featured interior…** in the [sandbox](../sandbox/README.md). Or select a building and choose **Enter building**. Enter on the keyboard uses the selected building or a nearby volume within nine horizontal metres. Use WASD or the joystick to walk, drag to look around and switch rooms with the menu, its arrows or the bracket keys. Select **Exit** or press Escape to leave.

## Furnished rooms

Every modeled volume opens in a furnished room. Try [the school and civic examples](assemble_building.md) or browse the [full gallery](../gallery/interiors.html). West High has blue finishes, its own court and a different furniture arrangement from Bentonville High. The Community Center has a timber entry, lap pool, court, fitness room and activity studio. The safe zones show everyday activities such as studying, reading and playing sports. Elsewhere look for gallery exhibits, book stacks, cafe displays, tools, office desks and home furnishings. Occupants are original fictional characters. System reduced motion preferences suppress their gestures.

[Building themes](../reports/interior_uses.json) use available public mapping and size-based assumptions. The [fitting script](../sandbox/fit_interiors.mjs) searches for space within the projected shell. The furniture, finishes, signs, ceiling heights and activities are illustrative. The horizontal fit does not identify actual doors, stairs, private floor plans, vertical clearances, routes through the building or permission to enter. Use the room controls to move between the separate studies.

The browser builds one furnished room on demand, batches its geometry by material and shares texture space for labels. It keeps the city loaded for returning outdoors and skips drawing it in the furnished view. Changing rooms releases the old room meshes and textures. The browser adds motion and varying finishes. Blender and GLB contain static examples. See the [assembly guide](assemble_building.md) for an export with all assigned spaces of one building.

Select **Open shell** to walk the entire footprint. Check your position on the north-up outline and use **X-ray** to see the street through the walls. Select a room in the menu to return to its entry camera.

## Directory

Use **B** or the building icon to open the [building finder](directory.jpg). The first 17,412 numbers select existing 3D shells, including [West High](west.md) outside the municipal boundary. The next 1,955 offer [ground visits](ground_visits.md). These numbers belong to this version. They are independent of the numbered lots in Clarendon Heights. **See from above** moves directly over the chosen site. The reset button returns to the selected landmark.

## Full footprint method

[The entry index](../sandbox/rooms.js) groups connected geometry across materials. For the custom landmark meshes each node is one building. Pairing projected edges of upward roof triangles extracts the footprint and preserves inner courtyards. The first position is selected from valid roof triangle centroids and a grid of 49 candidates to maximize wall clearance. The floor uses the terrain at the starting point, constrained by the footing and lowest roof return. The camera is normally 1.68 m above this plane and lowers under short roof spans. Wall collisions use the polygon and a clearance of up to 27 cm. Entry and exit reposition the camera without cutting speculative openings into facades.

[The indoor display](../sandbox/inside.js) follows the underside of the existing roof triangles. The translucent walls, one-metre grid, wood tone and lighting are visual aids. A shaded floor and ceiling delimit the available space. Neither the visual treatment nor the horizontal plane is a survey of the inside. Selecting an object in a photograph cannot supply a building where no volume exists.

## Verification

After installing the sandbox dependencies, run `node sandbox/check_rooms.mjs`. Append `--report` to regenerate [the per-layer results](../reports/rooms.json). The check loads every exported building, matches the count with the independent GLB readback by layer, verifies each starting position against the exterior collision grid and tests clearances, two valid displacements, and rejection of exterior points. It checks each start mathematically. Browser tests are separate and sample a subset.

Run `node sandbox/check_studio.mjs` for the furnished-room placements, activity and movement checks. The [latest results](../VALIDATION.md#13--realism-pass-2) include an independent fit test and desktop and touch visits.
