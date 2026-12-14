// Extract walkable envelopes from the final GLB. All calculations are in metres,
// in the same east/up/south frame as the exterior. No private plans are assumed.
import { connected } from './inspect.js';
const groups = new Set(['buildings', 'landmarks', 'infill', 'bcc_shell', 'clarendon', 'west']);
const clamp = (n, a, b) => Math.max(a, Math.min(n, b));

export function entrances(root) {
  const list = [], owners = new WeakMap();
  for (const node of root.children) {
    const type = node.userData.group;
    if (!groups.has(type)) continue;
    const shells = new Map();
    node.traverse((m) => {
      if (!m.isMesh || m.isInstancedMesh) return;
      const labels = type === 'landmarks' ? null : connected(m);
      const f = m.geometry.index.array, p = m.geometry.attributes.position.array;
      owners.set(m, { labels, shells });
      for (let i = 0; i < f.length; i += 3) {
        const id = labels ? labels[f[i]] : 0;
        let s = shells.get(id);
        if (!s) {
          s = { type, roof: [], low: Infinity, x0: Infinity, z0: Infinity, x1: -Infinity, z1: -Infinity };
          shells.set(id, s);
        }
        const a = f[i] * 3, b = f[i + 1] * 3, c = f[i + 2] * 3;
        s.low = Math.min(s.low, p[a + 1], p[b + 1], p[c + 1]);
        const det = (p[b+2]-p[a+2])*(p[c]-p[a]) - (p[b]-p[a])*(p[c+2]-p[a+2]);
        if (det <= 0) continue;
        // The BCC union has stepped underground footings. One 0.0025 m²
        // foundation bevel has a positive projection but is not a ceiling.
        if (type === 'bcc_shell' && Math.max(p[a+1],p[b+1],p[c+1]) < 42) continue;
        for (let k = i; k < i + 3; k++) {
          const v = 3*f[k], x = p[v], z = p[v+2];
          s.roof.push(x, p[v+1], z);
          s.x0 = Math.min(s.x0, x); s.x1 = Math.max(s.x1, x);
          s.z0 = Math.min(s.z0, z); s.z1 = Math.max(s.z1, z);
        }
      }
    });
    for (const s of shells.values()) {
      if (!s.roof.length) throw Error('Missing upper surface on ' + node.name);
      s.id = list.length + 1;
      s.name = type === 'landmarks' ? node.userData.name || node.name :
        type === 'bcc_shell' ? 'Bentonville Community Center' :
        type === 'west' ? 'Bentonville West High School · Centerton' :
        type === 'clarendon' ? 'Clarendon Heights' : 'Building ' + s.id.toLocaleString('en-US');
      list.push(s);
    }
  }
  function nearest(x, z, limit) {
    let found = null, best = limit;
    for (const s of list) {
      if (x < s.x0-best || x > s.x1+best || z < s.z0-best || z > s.z1+best) continue;
      const a = envelope(s);
      const d = a.inside(x, z) ? 0 : a.distance(x, z);
      if (d < best) { best = d; found = s; }
    }
    return found;
  }
  function fromHit(hit) {
    const data = owners.get(hit.object);
    if (data) return data.shells.get(data.labels ? data.labels[hit.face.a] : 0);
    const group = hit.object.userData.group || hit.object.parent.userData.group;
    if (hit.object.name === 'Facade relief' || ['facade_depth', 'bcc', 'clarendon_trim', 'west_details'].includes(group))
      return nearest(hit.point.x, hit.point.z, 12);
    return null;
  }
  return { list, nearest, fromHit };
}

// Pair the projected roof edges, welding across material seams. Interior rings
// survive pairing so a courtyard is not turned into a room.
export function envelope(s) {
  if (s.shape) return s.shape;
  const edges = new Map(), r = s.roof;
  const ids = new Map();
  let area = 0, bottom = Infinity, top = -Infinity;
  const idsAt = (i) => {
    const key = r[i] + ',' + r[i + 2];
    if (!ids.has(key)) ids.set(key,ids.size);
    return ids.get(key);
  };
  let best = -1, first;
  for (let i = 0; i < r.length; i += 9) {
    let perimeter = 0;
    const cross = (r[i+5]-r[i+2])*(r[i+6]-r[i]) - (r[i+3]-r[i])*(r[i+8]-r[i+2]);
    area += .5 * cross;
    for (let j = 0; j < 9; j += 3) {
      const a = i+j, b = i+(j+3)%9, u = idsAt(a), v = idsAt(b);
      top = Math.max(top, r[a+1]);
      bottom = Math.min(bottom, r[a+1]);
      perimeter += Math.hypot(r[a]-r[b],r[a+2]-r[b+2]);
      const key = Math.min(u,v)*4294967296 + Math.max(u,v);
      if (!edges.delete(key)) edges.set(key,[r[a],r[a+2],r[b],r[b+2],r[a+1],r[b+1]]);
    }
    if (cross/perimeter > best) {
      best = cross/perimeter;
      first = [(r[i]+r[i+3]+r[i+6])/3,(r[i+2]+r[i+5]+r[i+8])/3];
    }
  }
  const boundary = Array.from(edges.values());
  function inside(x,z) {
    let hit = false;
    for (const [a,b,c,d] of boundary) {
      if ((b>z)!==(d>z) && x < a+(z-b)*(c-a)/(d-b)) hit = !hit;
    }
    return hit;
  }
  function distance(x,z) {
    let sq = Infinity;
    for (const [a,b,c,d] of boundary) {
      const dx = c-a, dz = d-b;
      const f = clamp(((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz),0,1);
      sq = Math.min(sq,(x-a-f*dx)**2+(z-b-f*dz)**2);
    }
    return Math.sqrt(sq);
  }
  // Start inside a real roof triangle, then improve clearance with a small
  // grid search. Use reduced clearance in very narrow structures.
  let start = first, radius = distance(...start);
  const width = s.x1-s.x0, depth = s.z1-s.z0;
  for (let i = 1; i <= 7; i++) for (let j = 1; j <= 7; j++) {
    const x = s.x0+width*i/8, z = s.z0+depth*j/8;
    if (!inside(x,z)) continue;
    const d = distance(x,z);
    if (d > radius) { radius = d; start = [x,z]; }
  }
  const margin = Math.min(.27, radius*.38);
  function allows(x,z) { return inside(x,z) && distance(x,z) >= margin; }
  s.shape = { area, top, bottom, start, boundary, radius, inside, distance, allows, margin };
  return s.shape;
}

export function makeRoom(s, ground) {
  const a = envelope(s), grade = ground.terrain(...a.start);
  // Keep the horizontal inspection plane between the footing and the lowest
  // roof return, including small sheds and steep sites.
  const height = a.bottom-s.low;
  const floor = clamp(grade,s.low+.01*height,a.bottom-Math.min(2.05,height*.87));
  const eye = Math.min(1.68,(a.bottom-floor)*.72);
  if (grade === null || !(eye>0 && a.area>0 && a.allows(...a.start))) throw Error('Invalid interior '+s.id);
  return { ...a, floor, eye, grade, shell:s };
}
