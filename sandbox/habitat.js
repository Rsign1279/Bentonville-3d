// EPSG 26915 habitat samples, encoded by scripts/plantings.py. All anchors
// are measured in metres. Leaves, flowers and stones are interpretations.
import * as T from 'three';

const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
const up = V(0, 1, 0);
const tau = 2 * Math.PI;
const radial = (angle, radius, y) => V(radius * Math.cos(angle), y, radius * Math.sin(angle));
const CELL = 48, RADIUS = 82, BUDGET = 60000;
const names = [
  'Prairie grass', 'Grass and purple coneflowers', 'Grass and golden wildflowers',
  'Prairie grass', 'Woodland shrub', 'Woodland shrub', 'Shore stone', 'Shore stone',
];
function jitter(k) {
  let x = Math.imul(k ^ 0x7fac215, 0x45d9f3b);
  x = Math.imul(x ^ (x >>> 16), 0x45d9f3b);
  return ((x ^ (x >>> 16)) >>> 0) / 4294967296;
}

// Tileable vein and mineral grain maps. Keep them local in offline mode.
function pigment(rock) {
  const n = 64, texels = new Uint8Array(4 * n * n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const i = x + n * y, noise = jitter(i);
      const layer = Math.sin(tau * (x + Math.sin(tau * y / n)) / 8);
      const vein = Math.cos(tau * (x / n + .017 * Math.sin(tau * y / n)));
      const grain = rock
        ? 208 + 34 * (noise - .5) + 14 * layer + 15 * Math.sin(tau * y * 3 / n + vein)
        : 209 + 13 * layer + 20 * noise + 22 * vein ** 15;
      texels.set([grain, grain, grain, 255], i * 4);
    }
  }
  const map = new T.DataTexture(texels, n, n, T.RGBAFormat);
  map.wrapS = map.wrapT = T.RepeatWrapping;
  map.generateMipmaps = true;
  map.magFilter = T.LinearFilter;
  map.minFilter = T.LinearMipmapLinearFilter;
  map.needsUpdate = true;
  return map;
}

function model(type) {
  const xyz = [], colors = [], faces = [], uv = [];
  let seed = type * 100000;
  const random = () => jitter(++seed);
  function vertex(pt, c, light, u, v) {
    xyz.push(pt.x, pt.y, pt.z);
    colors.push(c.r * light, c.g * light, c.b * light);
    uv.push(u, v);
    return xyz.length / 3 - 1;
  }
  // Closed rings have counterclockwise order seen from the growth tip.
  function bridge(a, b, n) {
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      faces.push(a + i, a + j, b + i, a + j, b + j, b + i);
    }
  }
  function cap(base, n, top) {
    for (let i = 1; i < n - 1; i++)
      faces.push(base, base + i + (top ? 0 : 1), base + i + (top ? 1 : 0));
  }
  function fan(base, n, pole, top) {
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      faces.push(pole, base + (top ? i : j), base + (top ? j : i));
    }
  }
  // A leaf, a petal or a bud. A sharp midrib separates the lit faces.
  function lens(a, b, r, thickness, c, n = 4, rotation = 0) {
    const axis = b.clone().sub(a).normalize();
    const u = (Math.abs(axis.y) > .96 ? V(0, 0, 1) : up.clone()).cross(axis).normalize();
    u.applyAxisAngle(axis, rotation);
    const v = axis.clone().cross(u);
    const center = a.clone().lerp(b, .52);
    const start = vertex(a, c, .60, .5, 0), end = vertex(b, c, 1.12, .5, 1);
    for (let i = 0; i < n; i++) {
      const angle = i * tau / n;
      const w = Math.cos(angle), d = Math.sin(angle);
      const point = center.clone().addScaledVector(u, w * r).addScaledVector(v, d * thickness);
      vertex(point, c, .89 + .14 * d + .15 * random(), .5 + w * .48, .5);
    }
    fan(end + 1, n, start, false);
    fan(end + 1, n, end, true);
  }
  function stem(a, b, radius, c, taper = .65) {
    const axis = b.clone().sub(a).normalize();
    const u = V(0, 0, 1).cross(axis).normalize(), v = axis.clone().cross(u);
    const base = xyz.length / 3;
    for (let j = 0; j < 2; j++) {
      for (let i = 0; i < 3; i++) {
        const k = tau * i / 3, w = j ? radius * taper : radius;
        const p = (j ? b : a).clone().addScaledVector(u, w * Math.cos(k)).addScaledVector(v, w * Math.sin(k));
        vertex(p, c, j ? 1 : .50, i * .4, j);
      }
    }
    cap(base, 3, false);
    bridge(base, base + 3, 3);
    cap(base + 3, 3, true);
  }
  function blade(angle, length, reach, c, coarse) {
    const n = coarse ? 1 : 2, base = xyz.length / 3;
    const w = (coarse ? .022 : .013) * (.76 + .6 * random());
    // The blade curves outward from an embedded, triangular root.
    for (let j = 0; j <= n; j++) {
      const t = j / (n + 1);
      const axis = angle + t * .15, depth = w * (.82 - .55 * t);
      const center = radial(axis, .035 + t * t * reach, -.08 + (length + .08) * Math.sin(1.55 * t));
      const across = radial(axis - Math.PI * .5, w * (1 - .45 * t), 0);
      // For a +Y axis the rim winds from the negative tangent toward -radial.
      const back = radial(axis, -depth, 0);
      vertex(center.clone().add(across), c, .38 + t, .04, t);
      vertex(center.clone().add(back), c, .51 + t, .50, t);
      vertex(center.clone().sub(across), c, .44 + t, .98, t);
      if (j) bridge(base + (j - 1) * 3, base + j * 3, 3);
    }
    cap(base, 3, false);
    const tip = vertex(radial(angle + .15, reach + .035, length), c, 1.43, .5, 1);
    fan(base + n * 3, 3, tip, true);
  }
  if (type <= 3) {
    const coarse = type === 3;
    const palette = [0x6f903c, 0x9dad4b, 0x69864e, 0x849e4b, 0xabaa64].map(c => new T.Color(c));
    const count = coarse ? 13 : 32;
    for (let i = 0; i < count; i++) {
      const outside = Math.sqrt((i + 1) / count);
      blade(i * 2.39996, (.55 - .3 * outside) * (.67 + .52 * random()),
        .018 + .30 * outside ** 2, palette[Math.floor(random() * palette.length)], coarse);
    }
    if (!coarse) {
      const blooming = type !== 0, stalk = new T.Color(0x748c32);
      for (let i = 0; i < (blooming ? 2 : 4); i++) {
        const direction = i * 2.65, head = radial(direction, .07 + .04 * i, .49 + random() * .21);
        const base = radial(direction, .015, -.06);
        stem(base, head, .005, stalk);
        if (!blooming) {
          for (let k = 0; k < 5; k++) {
            const node = head.clone().lerp(base, (.078 - k * .019) / (head.y - base.y));
            lens(node, node.clone().add(radial(k * 2.4, .014, .053)), .009, .007, new T.Color(0xc5ae6a));
          }
          continue;
        }
        const petal = new T.Color(type === 1 ? 0xe67bab : 0xffc630);
        const disc = new T.Color(type === 1 ? 0xb45e27 : 0x623719);
        for (let k = 0; k < 10; k++) {
          const end = head.clone().add(radial(k * tau / 10, .062 + random() * .009, -.017 + random() * .012));
          lens(head, end, .014, .0045, petal, 4, random() * .55 - .28);
        }
        lens(head.clone().add(V(0, -.015, 0)), head.clone().add(V(0, .03, 0)), .024, .024, disc, 9);
      }
    }
  } else if (type <= 5) {
    const fine = type === 4;
    const wood = new T.Color(0x715337);
    const leaves = [0x5c8839, 0x65853e, 0x92ad52, 0x416b3d, 0x75973d].map(c => new T.Color(c));
    for (let i = 0; i < 9; i++) {
      const angle = i * 2.39996;
      const root = radial(angle, .07, -.18);
      const hub = radial(angle, .07 + i * .059, 1.20 - i * .067 + random() * .22);
      stem(root, hub, .026, wood);
      for (let k = 0; k < (fine ? 3 : 1); k++) {
        const center = hub.clone().add(radial(angle + 2.1 * k, k ? .14 : 0, k ? -.13 : 0));
        const r = fine ? .21 : .32;
        const c = leaves[(i + k) % leaves.length];
        lens(center.clone().add(V(0, -r, 0)), center.clone().add(V(0, r, 0)), r, r, c, 7, angle);
        if (fine) {
          for (let j = 0; j < 6; j++) {
            const angle2 = angle + j * tau / 6;
            const start = center.clone().add(radial(angle2, .115, .006));
            const end = center.clone().add(radial(angle2, .28, .13 * random()));
            lens(start, end, .052, .023, leaves[(j + i) % leaves.length], 4, random() - .5);
          }
        }
      }
    }
  } else {
    // A faceted, weathered chert or limestone outcrop with a buried underside.
    const n = type === 6 ? 10 : 6;
    const bottom = vertex(V(0, -.36, 0), new T.Color(0x585039), .85, .5, .5);
    for (let j = 0; j < 3; j++) {
      const radius = [.72, 1, .67][j];
      for (let i = 0; i < n; i++) {
        const angle = -i * tau / n;
        const p = radial(angle, radius * (.83 + .20 * random()), [-.24,.11,.44][j] + .07 * random());
        p.z *= .76;
        p.x += .07 * j;
        const c = new T.Color(random() < .22 && j < 2 ? 0x797954 : 0xb3a694);
        vertex(p, c, (.49 + .25 * j) * (.87 + .24 * random()), p.x + .3 * p.y, p.z + .6 * p.y);
      }
      if (j) bridge(1 + (j - 1) * n, 1 + j * n, n);
    }
    const top = vertex(V(.11, .57, .03), new T.Color(0xbdb6a2), 1.2, .28, .37);
    fan(1, n, bottom, false);
    fan(1 + 2 * n, n, top, true);
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(xyz, 3));
  geo.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  geo.setIndex(faces);
  geo.computeVertexNormals();
  geo.computeBoundingSphere();
  return geo;
}

const key = (i, j) => i * 2048 + j;
function spatialIndex(encoded) {
  const raw = atob(encoded);
  if (raw.length % 6) throw Error('Incomplete habitat data');
  const n = raw.length / 6;
  const x = new Int16Array(n), z = new Int16Array(n);
  const kind = new Uint8Array(n), extent = new Uint8Array(n);
  const buckets = new Map();
  for (let row = 0; row < n; row++) {
    const p = row * 6;
    x[row] = raw.charCodeAt(p) | (raw.charCodeAt(p + 1) << 8);
    z[row] = -(raw.charCodeAt(p + 2) | (raw.charCodeAt(p + 3) << 8));
    kind[row] = raw.charCodeAt(p + 4);
    extent[row] = raw.charCodeAt(p + 5);
    if (kind[row] < 1 || kind[row] > 3 || !extent[row] || extent[row] > 12)
      throw Error('Invalid habitat survey record');
    const cell = key(Math.floor(x[row] / (2 * CELL)), Math.floor(z[row] / (2 * CELL)));
    const entries = buckets.get(cell);
    if (entries) entries.push(row);
    else buckets.set(cell, [row]);
  }
  return { x, z, kind, extent, buckets };
}

export function habitat(cfg, ground, scene) {
  if (!cfg.habitat) return () => false;
  const sites = spatialIndex(cfg.habitat);
  const materials = [false, true].map(rock => new T.MeshStandardMaterial({
    name: rock ? 'Exposed stone' : 'Ground vegetation',
    vertexColors: true, roughness: rock ? .96 : .84, map: pigment(rock),
    shadowSide: T.FrontSide,
  }));
  // The narrow triangular blade has a sharp central ridge. Use per-face
  // shading so a larger opposite face cannot bias a thin side's normal.
  const grass = materials[0].clone();
  grass.flatShading = materials[1].flatShading = true;
  const bins = names.map((name, type) => {
    const geometry = model(type), triangles = geometry.index.count / 3;
    const mesh = new T.InstancedMesh(geometry, type <= 3 ? grass : materials[type >= 6 ? 1 : 0], Math.floor(BUDGET / triangles));
    mesh.name = name;
    mesh.userData.habitatLabel = name;
    mesh.count = 0;
    mesh.visible = false;
    mesh.castShadow = type === 4 || type === 5;
    mesh.receiveShadow = true;
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
    scene.add(mesh);
    return { mesh, triangles, previous: [], next: [] };
  });
  const last = V(Infinity, Infinity, Infinity);
  const matrix = new T.Matrix4(), rotation = new T.Quaternion(), p = V(), s = V(), tint = new T.Color();
  const base = ground.terrain || ground;
  function surface(x, z) {
    const h = base(x, z);
    if (!Number.isFinite(h) || ground.blocked?.(x, z)) return null;
    if (base !== ground && ground(x, z) > h + .018) return null;
    return h;
  }
  return function update(position) {
    if (last.distanceToSquared(position) < 2.6 ** 2) return false;
    last.copy(position);
    const { x, y, z } = position;
    const candidates = [];
    for (let i = Math.floor((x - RADIUS) / CELL); i <= Math.floor((x + RADIUS) / CELL); i++) {
      for (let j = Math.floor((z - RADIUS) / CELL); j <= Math.floor((z + RADIUS) / CELL); j++) {
        const rows = sites.buckets.get(key(i, j));
        if (!rows) continue;
        for (const id of rows) {
          const px = sites.x[id] * .5, pz = sites.z[id] * .5;
          const kind = sites.kind[id], range = kind === 1 ? 48 : kind === 2 ? RADIUS : 62;
          const planar = (px - x) ** 2 + (pz - z) ** 2;
          if (planar > range ** 2) continue;
          const py = surface(px, pz);
          if (py === null) continue;
          const d = planar + (py - y) ** 2;
          if (d <= range ** 2) candidates.push({ id, px, py, pz, d, kind });
        }
      }
    }
    candidates.sort((a, b) => a.d - b.d || a.id - b.id);
    let remaining = BUDGET;
    for (const { id, px, py, pz, d, kind } of candidates) {
      const extent = sites.extent[id] / 10, phase = jitter(id) * tau, flowering = jitter(id + 7147);
      const near = d < (kind === 2 ? 24 : 19) ** 2;
      const family = kind === 1 ? (flowering < .7 ? 0 : flowering < .86 ? 1 : 2) : kind === 2 ? 4 : 6;
      const low = kind === 1 ? 3 : family + 1;
      const parts = kind === 2 ? 1 : near ? (kind === 1 ? 5 : 3) : (kind === 1 ? 3 : 1);
      for (let k = 0; k < parts; k++) {
        // Each small companion has its own ground sample. Keep it within
        // the screened footprint of the registered parent habitat patch.
        const idPart = id * 8 + k, angle = phase + k * 2.39996;
        const offset = k ? extent * (.48 + .22 * jitter(idPart + 107)) : 0;
        const gx = px + offset * Math.cos(angle), gz = pz + offset * Math.sin(angle);
        const gy = k ? surface(gx, gz) : py;
        if (gy === null || Math.abs(gy - py) > .42 * offset) continue;
        let bin = bins[near && !k ? family : low];
        if (bin.triangles > remaining) bin = bins[low];
        if (bin.triangles > remaining) break;
        remaining -= bin.triangles;
        const scale = extent * (k ? (kind === 1 ? .52 : .24) + .14 * jitter(idPart + 5721) : 1);
        bin.next.push({ idPart, gx, gy, gz, scale, angle });
      }
    }
    let shadows = false;
    for (const bin of bins) {
      const { mesh, previous, next } = bin;
      // Distance order can change without any visible change.
      next.sort((a, b) => a.idPart - b.idPart);
      if (previous.length === next.length && next.every((sample, i) => sample.idPart === previous[i])) {
        next.length = 0;
        continue;
      }
      if (mesh.castShadow) shadows = true;
      mesh.count = next.length;
      mesh.visible = mesh.count > 0;
      for (let j = 0; j < next.length; j++) {
        const { idPart, gx, gy, gz, scale, angle } = next[j];
        const h = jitter(idPart + 1941), warm = jitter(idPart + 3299) - .5;
        p.set(gx, gy, gz);
        s.set(scale, scale * (.82 + h * .36), scale * (.81 + .17 * h));
        rotation.setFromAxisAngle(up, angle);
        mesh.setMatrixAt(j, matrix.compose(p, rotation, s));
        mesh.setColorAt(j, tint.setRGB(1 + .37 * warm, 1 + .16 * warm, 1 - .30 * warm));
      }
      if (mesh.visible) {
        mesh.instanceMatrix.needsUpdate = true;
        mesh.instanceColor.needsUpdate = true;
        mesh.computeBoundingSphere();
      }
      bin.previous = next.map(sample => sample.idPart);
      next.length = 0;
    }
    return shadows;
  };
}

// Reuse the original survey anchors, stone geometry and scale variation in physics.
export { model as habitatModel, jitter as habitatJitter };
