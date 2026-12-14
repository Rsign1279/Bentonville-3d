// Assisted street driving in local metres. The graph is directed and a vertex
// shared by mapped ways is the only place the car may switch between them.
const angle = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const clamp = (x, a, b) => Math.max(a, Math.min(x, b));
const towards = (a, b, step) => a + clamp(b - a, -step, step);

export function driver(cfg, ground, physics = null) {
  const { ways, names } = cfg.drive;
  const nodes = new Map(), edges = [];
  function node(x, z) {
    const key = x + ',' + z;
    if (!nodes.has(key)) nodes.set(key, { x: x / 100, z: z / 100, out: [], incoming: [] });
    return nodes.get(key);
  }
  function connect(a, b, street, limit, id) {
    const dx = b.x - a.x, dz = b.z - a.z, len = Math.hypot(dx, dz);
    if (!len) return;
    const e = { a, b, id, len, street, limit, ux: dx / len, uz: dz / len,
      yaw: Math.atan2(dx, -dz) };
    a.out.push(e);
    b.incoming.push(e);
    edges.push(e);
  }
  for (const row of ways) {
    const [id, label, oneWay, cmPerSec] = row;
    let a = node(row[4], row[5]);
    for (let i = 6; i < row.length; i += 2) {
      const b = node(row[i], row[i+1]);
      connect(a, b, names[label], cmPerSec / 100, id);
      if (!oneWay) connect(b, a, names[label], cmPerSec / 100, id);
      a = b;
    }
  }

  let edge, along, yaw, speed, signal, signalTime;
  const history = [];
  let impact = null, recovery = 0, locked = 0;
  function eye(e, at) {
    const x = e.a.x + e.ux * at, z = e.a.z + e.uz * at;
    return {x, y:ground(x,z) + 1.32, z};
  }
  // This is an assisted drive. Project the collision impulse back onto the
  // street tangent and discard most kinetic energy through braking / crush.
  // Keep a held accelerator from repeatedly punching into the same wall.
  function contact(hit) {
    const v = Math.abs(speed), dir = Math.sign(speed);
    impact = { kind:hit.kind, speed:v, toi:hit.toi };
    locked = dir;
    recovery = Math.min(.8,.15 + v*.028);
    speed = v>2 ? -dir*Math.min(1.65,v*.085) : 0;
  }
  function state() {
    return { x: edge.a.x + edge.ux * along, z: edge.a.z + edge.uz * along,
      yaw, speed, impact, street: edge.street };
  }
  function clear(e, at) {
    const x = e.a.x + at * e.ux, z = e.a.z + at * e.uz;
    const y = ground(x, z);
    if (!Number.isFinite(y)) return false;
    // Every simulated road deck stands 65 mm above the triangulated DEM.
    // Stop before any street that has a gap in the actual model pavement.
    if (ground.terrain && !(y >= ground.terrain(x,z) + .035)) return false;
    // Also sample the sides so the chassis will not graze a wall or parked car.
    for (const lateral of [0, -.77, .77]) {
      if (ground.blocked(x - lateral * e.uz, z + lateral * e.ux)) return false;
    }
    return true;
  }
  function start(x, z, facing = 0) {
    // Keep remote sites in view when no modeled street is nearby.
    const candidates = [];
    for (const e of edges) {
      const dx = x - e.a.x, dz = z - e.a.z;
      const k = clamp(dx * e.ux + dz * e.uz, 0, e.len);
      // Resolve equal projections using current view direction.
      const distance = Math.hypot(dx - e.ux * k, dz - e.uz * k);
      if (distance > 700) continue;
      const d = distance + 1e-6 * Math.abs(angle(e.yaw - facing));
      if (k === e.len && !e.b.out.some(o => o.b !== e.a)) continue;
      candidates.push({e, k, d});
    }
    const slot = candidates.sort((a,b)=>a.d-b.d).find(({e,k}) =>
      clear(e,k) && (!physics || physics.clear(eye(e,k),'car',e.yaw)));
    if (!slot) return null;
    edge = slot.e;
    along = slot.k;
    yaw = edge.yaw;
    impact = null;
    recovery = locked = 0;
    speed = signal = signalTime = 0;
    history.length = 0;
    return state();
  }

  function branch(current, back, commit) {
    const choices = back ? current.a.incoming : current.b.out;
    let pick, low = Infinity, turned = false;
    // Backing tracks the actual recent route through intersections.
    if (back && history.length && history.at(-1).b === current.a) return history.pop();
    for (const e of choices) {
      if (back ? e.a === current.b : e.b === current.a) continue;
      const delta = angle(e.yaw - current.yaw) * (back ? -1 : 1);
      const magnitude = Math.abs(delta);
      if (magnitude > 2.80) continue;
      const requested = signalTime > 0 && delta * signal > .18;
      // At a junction prefer a requested side street. Without input, follow
      // the most nearly straight continuation, breaking ties on road identity.
      const score = requested ? Math.abs(magnitude - Math.PI / 2) - 3 :
        magnitude - (e.id === current.id ? .10 : e.street === current.street ? .06 : 0);
      if (score < low) {
        low = score;
        pick = e;
        turned = requested;
      }
    }
    if (!commit) return pick;
    if (turned && choices.filter(e => e.b !== current.a).length > 1) signalTime = 0;
    if (pick && !back) {
      history.push(current);
      if (history.length > 512) history.shift();
    }
    return pick;
  }

  // Estimate the speed needed to reach each upcoming bend or speed change
  // with comfortable deceleration. Heading leads the curve by a fraction of
  // a car length without moving the center point off the mapped polyline.
  function ahead() {
    let distance = edge.len - along, limit = edge.limit, target = edge.yaw;
    const horizon = speed * speed / 8 + 6, lead = Math.max(.5, speed * .24);
    let e = edge;
    for (let i = 0; i < 24 && distance < horizon; i++) {
      const next = branch(e, false, false);
      if (!next) {
        limit = Math.min(limit, Math.sqrt(8 * distance + .09));
        break;
      }
      const turn = angle(next.yaw - e.yaw), a = Math.abs(turn);
      if (i === 0 && distance < lead) target += .5 * turn * (1 - distance / lead);
      const cruise = Math.min(next.limit, a > .28 ? Math.max(4, 8.5 / a) : next.limit);
      limit = Math.min(limit, Math.sqrt(cruise * cruise + 8 * distance));
      distance += next.len;
      e = next;
    }
    return {limit, target};
  }

  function move(metres, heading) {
    const turn = angle(heading - yaw);
    const arc = Math.max(1e-8,Math.abs(metres));
    if (physics && Math.abs(metres)<=1e-7) {
      const pt = eye(edge,along);
      if (!physics.sweep(pt,pt,'car',yaw,heading)) yaw=heading;
      return;
    }
    const back = metres < 0;
    let left = Math.abs(metres);
    while (left > 1e-7) {
      const distance = back ? along : edge.len - along;
      if (distance < 1e-7) {
        const next = branch(edge, back, true);
        if (!next) { speed = 0; return; }
        edge = next;
        along = back ? next.len : 0;
      }
      // Test intermediate locations even on a long browser frame.
      const step = Math.min(left, .4, back ? along : edge.len - along);
      const at = along + (back ? -step : step);
      if (physics) {
        const next = yaw + turn*step/arc;
        const a = eye(edge,along), b = eye(edge,at);
        const hit = physics.sweep(a,b,'car',yaw,next);
        if (hit) {
          // Stay on the safe side of a grazing or rotating collision.
          const fraction = clamp(hit.toi - .025/step,0,1);
          if (fraction && physics.clear(eye(edge,along+(at-along)*fraction),'car',yaw+(next-yaw)*fraction)) {
            along += (at-along)*fraction;
            yaw = angle(yaw+(next-yaw)*fraction);
          }
          contact(hit);
          return;
        }
        if (!clear(edge,at)) { contact({kind:'road edge',toi:0}); return; }
        yaw = angle(next);
      } else if (!clear(edge, at)) { speed = 0; return; }
      along = at;
      left -= step;
    }
  }
  function step(dt, throttle = 0, steer = 0, brake = false) {
    if (!edge) return null;
    impact = null;
    if (locked && Math.sign(throttle)!==locked) locked=0;
    if (locked) throttle=0;
    dt = clamp(dt, 0, .25);
    throttle = clamp(throttle, -1, 1);
    if (Math.abs(steer) > .2) {
      signal = Math.sign(steer);
      signalTime = 1.55;
    }
    while (dt > 1e-7) {
      const h = Math.min(dt, 1/45);
      dt -= h;
      signalTime -= h;
      const plan = speed >= 0 ? ahead() : { target: edge.yaw, limit: edge.limit };
      if (recovery>0) {
        recovery -= h;
        speed = towards(speed,0,(brake ? 11 : 3.1)*h);
      } else if (brake) speed = towards(speed, 0, 11 * h);
      else if (!throttle) speed = towards(speed, 0, (1.1 + Math.abs(speed) * .075) * h);
      else {
        const slowing = throttle * speed < 0 || speed > plan.limit;
        const accel = slowing ? 8 : throttle > 0 ? 4.8 : 3.2;
        speed = towards(speed, throttle * (throttle < 0 ? 4 : plan.limit), accel * h);
      }
      const heading = angle(yaw + angle(plan.target - yaw) * (1 - Math.exp(-8 * h)));
      move(speed * h,heading);
      if (!physics) yaw = heading;
      if (impact) break;
    }
    return state();
  }
  return { start, step };
}
