# City views and frame time

On the shared cloud machine with software WebGL and a four-CPU quota, median frame time on High was **57.1% higher** than in the previous release at the same resolution. Auto selected Low, with **73.0% lower** median time than the previous release while drawing 36% as many pixels. Lower times are better. Even Low missed a 33 ms frame budget on this machine. No performance data was collected on a hardware GPU or physical phone.

[Side-by-side gallery](../gallery/world.html) · [Pass 4 measurements](../reports/world_before.json) · [Pass 5 measurements](../reports/world_after.json)

## Software renderer

All times are milliseconds. Each row combines 60 measured intervals. Calls and triangles are maxima over those intervals.

| Build | Drawing buffer | Median | Mean | P90 | Draw calls | Triangles |
|---|---:|---:|---:|---:|---:|---:|
| Pass 4 | 960 × 600 | 604.20 | 623.1 | 937.0 | 444 | 575,517 |
| Pass 5 High | 960 × 600 | 949.00 | 1011.1 | 1590.7 | 453 | 595,284 |
| Pass 5 Auto → Low | 576 × 360 | 163.15 | 166.2 | 225.4 | 255 | 458,224 |

## Six starts

Times below are medians by location. Each image is a full 1280 × 720 browser capture with the controls hidden. Captures and timing runs use different viewport sizes. The three road comparisons show the change from the driver's viewpoint to a 48° chase camera with a car in view. Each road, nominal start and heading is shared across releases. The vehicle now starts in the right lane on two-way roads, so the lens and position differ. The walking and aerial views retain their original 58° vertical field of view.

| Location | Heading | Pass 4 | High | Auto | Images |
|---|---:|---:|---:|---:|---|
| Southwest Twining Road · north | 002° | 520.85 | 1021.65 | 183.95 | [Before](world/twining_before.jpg) · [High](world/twining_after.jpg) |
| East Central Avenue · west | 272° | 888.65 | 1608.65 | 215.75 | [Before](world/central_before.jpg) · [High](world/central_after.jpg) |
| I-49 / US 71 · south | 133° | 247.55 | 702.70 | 102.15 | [Before](world/interstate_before.jpg) · [High](world/interstate_after.jpg) |
| Walmart Museum · on foot | 256° | 818.90 | 870.85 | 169.30 | [Before](world/square_before.jpg) · [High](world/square_after.jpg) |
| Clarendon Heights · on foot | 036° | 590.80 | 1095.00 | 164.85 | [Before](world/yards_before.jpg) · [High](world/yards_after.jpg) |
| Slaughter Pen area · aerial | 355° | 641.60 | 746.10 | 78.55 | [Before](world/hills_before.jpg) · [High](world/hills_after.jpg) |

East Central Avenue shows pedestrians, traffic, shaded trees and the new chase camera. Clarendon Heights shows new lawns and pavement detail, though some homes still share similar facades and angular rooflines. At the Square, several parked cars retain simpler shapes. These images show the modeled scene, with no commercial screenshot used as an asset or background.

## Control checks

The portable desktop run opened all three scenic drives and verified the selected street, heading and camera. On I-49 the field of view expanded from 48° at rest to 49.74° at 15 mph and narrowed under braking. The vehicle stopped, then the player switched to walking. The shadow cascade count changed from zero through three as the presets increased. Mean grayscale intensity on a 0–255 scale fell from 150.15 in daylight to 38.49 at night and returned to 150.30 in daylight. These are separate functional checks, outside the timed intervals.

## What was measured

Chromium 156.0.8078.79 ran headless with ANGLE SwiftShader on the same machine. Both standalone HTML files were served over loopback. A fresh page loaded each file. The new build ran Auto first, then High. The viewport stayed at 960 × 600 CSS pixels with a device scale factor of one throughout timing. The run used daylight. CPU load on the shared host can vary.

At each stop, the script set a fly destination or picked a saved landmark and switched via the ordinary Drive or Walk control as applicable. It verified the street name for each drive. With the player stationary, it held the pointer and rotated the camera using the same CSS pixel offsets in each build. It discarded two warmup turns and recorded ten turns per view. The heading had to change and return to its initial value. P90 uses the 54th shortest of 60 intervals. The timed interval includes the animation callback, rendering work, browser scheduling and a synchronous one-pixel WebGL readback. Initial loading, screenshots and movement between districts are excluded. These samples describe camera motion at the six sites. Sustained driving, network latency and uncapped GPU frame rates require separate tests.

The counter wraps WebGL array, element and instanced draws. It includes additional render passes that run during the measured frames and multiplies submitted triangles by the instance count. Each measured interval must fit within 1,550 calls and 1,350,000 triangles. The Pass 5 records store the active lens, vertical field of view, light, preset selection and shadow cascade count at each stop. The original Pass 4 release is pinned to its recorded HTML hash. The delivery check also matches the new HTML in the ZIP, the attribution files, all 12 image digests and the benchmark summaries to their underlying samples.

## Reproduce

Run from the repository root after the [sandbox rebuild](WORLD_BUILD.md), with Git LFS objects present, Python, Playwright, Pillow and Chromium available. Use the same browser version for both runs. The published records pin the browser version too. Close competing rendering jobs first. For a local comparison on the recorded browser version without replacing evidence, omit both `--publish` switches. The scripts then write under `.tmp/p5/qa/` and delivery checks still use the published files.

```bash
mkdir -p .tmp/p5
git show d9133b5:sandbox/BentonvilleSandbox.zip | git lfs smudge > .tmp/p5/prior.zip
unzip -p .tmp/p5/prior.zip BentonvilleWalk.html > .tmp/p5/before.html
python sandbox/check_world.py check
python sandbox/check_world.py check packages/BentonvilleWalk.html --touch
python sandbox/check_world.py before .tmp/p5/before.html --publish
python sandbox/check_world.py after packages/BentonvilleWalk.html --publish
.venv/bin/python scripts/world_delivery.py
```

The independent controls check switches all graphics presets, tests camera changes by key and button, compares daylight and night luminance and accelerates on I-49, checking the field of view before braking to a stop. The touch check opens the graphics dialog and toggles the chase camera in a 390 × 810 portrait viewport, verifying a 62° lens and the return to a 292 × 607 drawing buffer in Auto. Add `preview` in place of `check` for temporary screenshots of a staged build.
