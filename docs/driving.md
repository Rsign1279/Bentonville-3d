# Driving in the sandbox

Choose **Drive** or press **V** to snap to the nearest clear projection on a mapped public street within 700 m. Picking the separate Bentonville West High School site in Centerton returns you to Fly because its surrounding roads are outside the city network. Use **W** for forward, **S** to slow down and reverse, and **Space** for the brake. At a junction hold **A** for left or **D** for right. A tap stays active for 1.55 seconds. With no steering input the car takes the straightest available continuation. The center of the car stays on the mapped road axis. A turn is possible only where streets share a vertex.

Try a right turn on Southwest 2nd Street onto Southwest A Street, or take I-49 south through the city. A dead end or blocked street stops the car. Reverse to back along the previous route. The city boundary clips the highway network, so some streets stop at the edge of the model.

## Build and data

From the project root run `python scripts/drive.py` after the [road and city GIS extraction](roads.md). After generating the GLB and installing sandbox dependencies, run `node sandbox/check_driving.mjs`. The [road graph](../reports/drive.json) is 345,957 bytes before compression. Each way contains its OSM ID, label index, one-way flag, game speed cap in cm/s and pairs of local east and south coordinates in centimetres. These correspond to UTM zone 15N metres minus 391,000 easting and 4,025,000 northing, with north negated for Three.js.

The graph covers 585.04 km on 2,626 mapped sections, including 523 one-way sections. The preprocessor retains mapped vertices, excludes tunnels, known unpaved surfaces, restricted access, service and construction roads, and requires a modeled width of at least 2.4 m. Standard street classes with missing surface tags use the model's asphalt assumption. One-way and roundabout direction follow mapped geometry. Coincident vertices connect to centimetre precision. A line crossing alone creates no turn.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This graph derives from the December 12, 2026 [Geofabrik Arkansas extract](https://download.geofabrik.de/north-america/us/arkansas.html) and is available under ODbL 1.0. Road eligibility uses the [pavement model](paving.md), which includes City of Bentonville GIS (#COBGIS) street width references. No raw city records or per-street width attributes are exported. See the [source register](../SOURCES.md).

## Motion and checks

Speed caps depend on street class, up to 30 m/s on I-49 and 4 m/s in reverse. Recognized lower posted limits further reduce forward caps. The controller looks ahead for bends, slower roads and dead ends. It uses short integration steps, simulated acceleration, coasting and braking, and smooths the heading as it approaches a turn. Position advances in increments of at most 0.4 m with collision checks on the center and both sides. The car also requires a supporting deck at least 35 mm above terrain.

The Node test sampled the GLB at 202,651 locations spaced at most three metres apart over 15,067 graph segments. All samples had supporting decks. The model's obstruction mask flagged 221 centerline samples. The driver stops before crossing a detected obstruction, so some mapped streets remain impassable. A downtown turn and a 100-second interstate run passed all 3,450 frame checks. Separate controls tests cover left and right turns, crossing a junction with no steering, denial of a turn across a disconnected overpass, one-way orientation, reverse, braking, obstacles and unsupported ground.

This is an assisted exploration mode. Speed limits and lane use are approximate, and turn-restriction relations, signals, moving traffic, bridge elevations and traffic rules are incomplete. Steering selects the next branch. A swept chassis follows the road grade and checks movement against collision tiles. Tire friction, suspension travel and lane changes remain approximate or absent. See the [physics guide](physics.md) and [impact tests](impacts.md). Use it for exploration only.

The collision mask includes the shared white material used for vehicle bodies and reflectors. Narrow sign panels can therefore block movement along their projected footprints. A regression check probes the center and two ends of each of the 182 additional cars, including 56 white cars. All 546 probes detected an obstruction. This tests point samples and cannot certify an entire vehicle envelope.
