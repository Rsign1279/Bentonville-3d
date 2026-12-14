# Browser collision tests

The [Chromium course](../sandbox/impact_course.js) runs the sandbox's [street driver](../sandbox/driving.js), [terrain sampling](../sandbox/ground.js) and [Rapier collision code](../sandbox/physics.js). It records distances, speeds, contact categories, times of impact, input hashes and a triangle count comparison in [the impact report](../reports/impacts.json). It loads both the original city and the creek layer. All test roads and test obstacles exist only in memory in a separate browser page. The shipped city contains neither the test course nor a physics override.

## Reproduce the checks

From the root of a Git LFS checkout, use Node.js, Python with Playwright, and Chromium. Set the environment variable `CHROMIUM` if Chromium is outside the executable search path. The runner bundles locally, starts a temporary loopback server, launches an isolated browser profile, checks both GLB digests and compares the repeated run to the report. No third-party server is needed during the test.

```bash
npm ci --prefix sandbox --ignore-scripts
python sandbox/check_impacts.py --check
```

Run without a flag to save a new result under `.tmp/p3/impacts/latest.json` without changing tracked evidence. For an intentional source change, review that result first. Then use `python sandbox/check_impacts.py --report` to replace the tracked report. The full comparison includes hashes of both GLBs, the driving graph, habitat data, production modules, test files and dependency lockfile. The separate [browser navigation suite](../sandbox/check_browser.py) checks user controls in the complete viewer.

## What was tested

The ordinary road graph avoids obstacles. To force impacts, seven negative tests place a virtual one-way lane 65 mm above the actual triangulated terrain. Each lane starts 144 m from a target. The virtual lane provides pavement continuity and skips the old projected-footprint veto. This forces the production 3D collision query to stop the vehicle. The real terrain, buildings, mapped objects and collision shapes remain in place. The final I-49 run uses the original mapped roads, original terrain, all ordinary route restrictions and the new 3D collision queries together.

| Test | Conditions | Expected behavior |
|---|---|---|
| Seven city approaches | 30 m/s into one tree, one building, one lamp, white and red parked cars and hills with 56.4% and 62.1% grades | Match the type of obstacle, stop on its near side, settle with the accelerator held and reverse clear |
| Ten isolated approaches | 55 m/s into a 10 mm wall, trunk, 52 mm pole, fence, parked vehicle, bridge pier, rock, hill, mountain profile and cliff | Reach at least 90% of target speed, detect contact and stay clear after impact |
| Short and long sweeps | 11 and 24 m in either direction for car, walker, camera and swimmer | Both endpoints are clear. Each path intersects the intended obstacle before its midpoint |
| Boundary and movement controls | Four real terrain boundaries, a gap with modeled ground on the other side, vertical flight, bridge clearance, underwater obstacles, pivoting, wall-plane and embedded starts | Keep bodies within valid space and permit clear motion under a bridge or through the submerged terrain surface |
| Positive travel control | 3,000 updates over 100 simulated seconds on I-49 | Remain on supported road, advance over 2 km, retain speed above 20 m/s and cause zero impacts |

The mountain is a **test-only profile** rising 135 m over 18 m. It is excluded from the city. The hillside tests in the city use actual GLB elevation changes over consecutive 32 m terrain samples. The report's coordinates use local X east and Z south in metres. The `side` field gives the sign of the approach's Z offset from its target.

## Reading the measurements

The time steps alternate between 1/60, 1/30, 0.08 and 0.25 seconds, which includes a request to advance up to 13.75 m on a single long frame. Each car test checks the oriented vehicle for overlap at every returned frame and after reversal. It also checks that the center stays on the approach side, a contact occurs at speed, the driver rebounds in the opposite direction, and the same held input causes no further impacts. Independent sweeps exercise thin obstacles without relying on the vehicle controller's short integration steps. The pivot controls require a contact while the car rotates in place with both endpoint orientations clear.

`closest_center_m` measures the smallest signed distance along the test lane from the vehicle center to the target coordinate or slope change. It includes the distance to the obstacle center for objects such as buildings. Bumper clearance requires a separate measurement from the vehicle hull. Front suspension and vehicle pitch affect this distance on slopes. Sweep `toi` is the fraction of the requested displacement to first contact. Speeds and positions are simulated, with results rounded to four decimals.

The saved run contains 105 direct sweeps and 21 additional controls alongside the vehicle approaches. I-49 displacement reached 2,365.08 m. These tests cover the reported samples. They cannot establish that every possible camera path, simultaneous contact, or collision at arbitrary speed is free of artifacts. The browser test exercises movement logic directly. Performance measurements are reported separately.
