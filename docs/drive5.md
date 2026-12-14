# Street driving and cameras

Choose **Graphics & drives** and select Southwest Twining Road, East Central Avenue or I-49. To start near your current location use **Drive** or press **V**. Press **C** or select the camera to switch between the low chase view and the driver's seat. Drag to look around, use **W** and **S** to accelerate or reverse, tap **A** or **D** before a turn, and hold **Space** to brake. On touch screens use the joystick and brake button. **N** changes the lighting.

The three starts also work with the URL fragments `#road=twining`, `#road=central` and `#road=interstate`. The [street gallery](../gallery/world.html) compares stills from these starts. The first-person and chase lenses have different eye positions and fields of view.

## Geometry and placement

The [coupe](../sandbox/motoring.js) is an original design in metres. Its 2.754 m wheelbase, 327 mm tyre radius and body dimensions fit the existing car envelope. Changes in road grade rotate the vehicle using the same four surface samples as [the Rapier vehicle](../sandbox/physics.js). Its 3D wheel instances rotate with travel and steer into bends. The high-detail car has brake, reversing and turn lamps, metallic paint, tinted glass, mirrors, exhausts, wheel arches and a fictional plate. The web renderer approximates reflected surroundings with a directional sky and horizon. The detailed player car also projects a dipped beam in low light. The 182 original parked bodies retain their existing locations and contact geometry. A shared insert adds lamps, trim and wheel detail nearby.

| Web detail | Draws | Triangles per car |
| --- | ---: | ---: |
| Player on Medium, High and Ultra | 10 | 10,664 |
| Player on Low and nearby traffic | 6 | 2,252 |
| Distant traffic | 3 | 340 |
| Parked inserts | 1 per batch | 420 |

These are colour-pass costs for the web models. The standalone car uses 200 extra triangles for the rear defroster wires. The live camera filters this pattern on the glass to avoid shimmer. The player additionally has a two-triangle contact shadow. Low draws up to 12 parked inserts within 34 m. Distant cars use painted lamp lenses. The Blender and glTF exports capture three static driving views. Interactive lights, steering, simulation and camera controls run in the sandbox.

## Alignment and limitations

The [assisted driver](../sandbox/driving.js) follows mapped road polylines. The live lane guide uses the road widths in [the traffic inventory](../reports/traffic.json). It moves two-way approaches at least 5 m wide to the right by a quarter of the mapped width, capped at 1.82 m. Approaches taper back to shared junctions. One-way and narrow ways keep their centreline. The lane centrelines, signal timing and vehicle appearances are estimates. Streets blocked by existing collision geometry may prevent a particular route or cause the system to choose another starting point.

The chase arm reaches 6.45 m at rest (8.05 m in portrait) and aims 1.356 m above the roadway (1.18 m in portrait to clear the touch controls). The vertical field of view starts at 48° in landscape and 62° in portrait, increasing by up to 9° at speed. A damped bearing follows turns. The camera sweeps a 34 cm radius sphere along the arm and between successive nearby eye positions. If an obstruction leaves too little room for a safe shot, the view returns to the driver. The logical eye and saved location stay at the car.

## Verification

With the repository LFS files available and the sandbox dependencies installed, run these commands from the project root.

```sh
node sandbox/check_driving.mjs
node sandbox/check_motoring.mjs
node sandbox/check_ozarks.mjs --layer
node sandbox/check_ozarks.mjs
.venv/bin/python scripts/world_glb.py --pack
node sandbox/check_ozarks.mjs --packed
```

The [motoring regression](../sandbox/check_motoring.mjs) exercises all three street starts with the road surfaces, creek geometry and street contact volumes. It checks car dimensions, finite positions, per-face normal orientation, lighting, axle motion, lane transitions, camera recovery on obstruction and draw failure, switching views, orbit, field of view and steering lag. Its Low sweep visits each of the 182 parked cars and counts the player, shadow and visible inserts.

The [assembly regression](../sandbox/check_ozarks.mjs) loads the new layer, linked assembly and packed download with Three.js. It checks the original canopy placement against all 115,000 replacements, the relief grid against the elevation file, the foliage atlas against generated pixels and the packed payload against all seven linked buffers. It also checks the four campus records, vehicle batches, people, fittings, indices, transforms, texture data and positive oriented volume of each new mesh. Positive aggregate volume does not rule out every possible local intersection.


## Moving shadows

During the first highway comparison the cached sun shadow fell behind a moving car. Street traffic uses a shared contact batch in [contacts.js](../sandbox/contacts.js). Each draw updates its transforms from the animated meshes. The player has a separate shadow under the chassis. The cached sun passes still include stationary objects. Vehicles and walkers use approximations of their contact area, without a long moving sun silhouette. Run `node sandbox/check_contacts.mjs` to check motion, slopes and pooling.
