# Solid movement in the city

The [sandbox](../sandbox/README.md) uses the same metric [city model](../realtime/Bentonville.glb) in the web and single-file versions. The [collision engine](../sandbox/physics.js) reads the actual triangles before rendering batches are assembled. Rapier 3D 0.21.0 runs locally in WebAssembly. No external physics server is required. [Source credits](../CREDITS.md) cover the project data and software.

## What the controls do

Walk up to a wall and continue moving diagonally. The blocked component stops and the free component can slide along it. A flight path into the ground, a tree or a building stops short of contact. To enter a building, use **Enter building**. The numbered visit and room controls deliberately change scenes. They are separate from continuous movement.

The car follows the [road graph](driving.md). On contact, its forward motion stops. Higher speeds produce a short recoil along the road and a damped recovery. Release the accelerator and reverse to move away from an obstacle. This is a simplified assisted drive. The controller keeps parked vehicles fixed and omits deformation, wheel dynamics and free lateral skidding.

## Geometry and streaming

* The index covers 4,403,300 source triangles. Of those, 217,872 describe the rendered terrain top in Bentonville and on the separate West High patch. Vertical skirt edges generate guards from −150 to 4,000 m in local coordinates. The inaccessible underground base cap is excluded. The same edge geometry blocks lateral flight at altitude. Null ground queries provide a separate boundary guard.
* The remaining source faces include buildings, trim, signs, poles, fences, parked vehicles, road slabs, curbs, bridge decks and barriers. Some materials span multiple object types. Car glazing identifies nearby shared headlight, taillight and body paint triangles for impact labels. The assigned label has no effect on their physical shape.
* Each of 115,000 instanced trees uses an envelope derived from its trunk and crown geometry across the render detail levels. Stacked rings enclose each band of the tree at the instance's original position, width and height. Small branch gaps can be blocked. Decorative grass and leaves on low shrubs remain permeable. The ground cover uses the same placement, scaling and stone vertices as the [habitat renderer](../sandbox/habitat.js). Both coarse and fine stones are represented, including companions. With the creek layer, 7,990 stone shapes qualify. The standalone city without that water mask has 8,002. These counts include alternate levels of detail.
* Each triangle is registered in every 32 m square crossed by its horizontal bounds. The map has 111,361 populated squares. Only tiles intersecting a motion query need Rapier triangle meshes and their bounding volume hierarchies. At most 16 remain resident. Subsequent queries reuse those tiles. Least recently used worlds are freed. Recentring each tile keeps the physics coordinates close to zero.
* Depth, bottom clearance and swimming transitions use a separate water model. Underwater casts retain solid obstacles and omit the uncut terrain top. Ordinary movement keeps the terrain collider. This distinction allows a diver to descend below the original mapped water sheet.

## Continuous collision detection

Positions are camera points with east, up and south axes. The walking capsule has a 0.30 m radius, 1.11 m between cap centers and 0.15 m of step clearance. The flight camera uses a 0.34 m ball. Outdoor swimmers use a 0.30 m ball. The car has a 4.40 × 1.84 × 1.40 m rounded body with a 0.12 m corner radius. Samples of the road support its pitch and roll. Up to 0.22 m of suspension motion accounts for changes in grade between the front and rear.

The driver integrates in intervals of at most 1/45 s with at most 0.4 m of advancement per query. Rapier casts the whole chassis through each translation and finds the earliest collision across all intersected tiles. A turn is subdivided into arcs no larger than 0.035 radians and the rounded body expands by the maximum angular travel within each half-arc. The controller holds back 25 mm from the first contact and verifies clearance at the candidate stopping position. Ground continuity and slope checks supplement the casts. A separate overlap query catches an initial pose tangential to a triangle. Signed vertical crossings detect a spawn enclosed deep inside a shell or trunk.

The collision geometry is an approximation of the rendered city. Fine procedural ledges are covered by camera clearance. Ground-level details below the modeled step or chassis clearance, as well as gaps between branches, may differ from their appearance. Terrain follows the exported mesh resolution. Aquatic depth and suspension travel are design assumptions. The tests sample real geometry and deliberately difficult fixtures. They cannot establish immunity to every numerical or geometric edge case.

## Reproduce the tests

From the project root, use a checkout with its LFS assets, Node 24, Chromium and Python Playwright. The tests read existing city data and do not need the original GIS caches.

```bash
npm ci --prefix sandbox --ignore-scripts
node sandbox/check_driving.mjs
node sandbox/check_physics.mjs
node sandbox/check_physics.mjs --base-city
python sandbox/check_impacts.py --check
```

The [map test](../sandbox/check_physics.mjs) checks the source digest and exact index counts. It probes the actual terrain and campus, 112 elevated edge crossings and indexed obstacles, including 182 parked vehicles. It repeats a 15-second downtown right turn and 100 seconds on I-49. All 3,450 driver output frames must be free of overlap. The [browser tests](../sandbox/check_impacts.py) use the production physics and driver on both real city sites and isolated high-speed test courses. The artificial hill, cliff and mountain profiles exist only in the test page. See the [recorded impact results](../reports/impacts.json).
