// Spatially swap GLB crown + trunk pairs for detailed, solid tree prototypes.
// The original per-site matrix retains its translation, height and crown radius.
const TAU = Math.PI * 2;
const aspect = 3.4;
const NEAR = 65,
  MIDDLE = 205;
const highLimit = 44,
  totalLimit = 260;
const palettes = [
  [0x345229, 0x5e8437, 0x89a64b],
  [0x24452e, 0x457041, 0x789945],
  [0x445624, 0x778e3b, 0xacb956],
  [0x153932, 0x2e5d4a, 0x658953],
];

function prototype(T, type, close) {
  const p = [],
    colors = [],
    faces = [];
  const V = (x, y, z) => new T.Vector3(x, y, z);
  const radial = (angle, r, height) => V(r * Math.cos(angle), height * aspect, r * Math.sin(angle));
  let seed = 12983 + type * 2309;
  const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const shades = palettes[type].map((x) => new T.Color(x));
  const bark = new T.Color(0x765139);
  function vertex(point, tint, brightness) {
    colors.push(tint.r * brightness, tint.g * brightness, tint.b * brightness);
    p.push(point.x, point.y, point.z);
    return p.length / 3 - 1;
  }
  // Tapered branches with end caps. A stable reference axis prevents ring twists.
  function branch(start, end, radius, tip, n = 5) {
    const d = end.clone().sub(start).normalize();
    const u = V(0, 0, 1).cross(d).normalize(),
      v = d.clone().cross(u);
    const base = p.length / 3;
    for (let k = 0; k < n; k++) {
      const a = (k * TAU) / n;
      const vec = u.clone().multiplyScalar(Math.cos(a)).addScaledVector(v, Math.sin(a));
      const streak = 0.72 + 0.46 * random();
      vertex(start.clone().addScaledVector(vec, radius), bark, 0.77 * streak);
      vertex(end.clone().addScaledVector(vec, tip), bark, streak);
    }
    for (let k = 0; k < n; k++) {
      const i = base + 2 * k;
      const j = base + 2 * ((k + 1) % n);
      faces.push(i, j, i + 1, j, j + 1, i + 1);
      if (k > 0 && k < n - 1) faces.push(base, j, i, base + 1, i + 1, j + 1);
    }
  }
  // Closed, star-convex leaf masses with asymmetrical outer shoots. Reuse
  // vertices within each shell, keeping the topology independent of its neighbors.
  function leaves(center, r, h, color, light) {
    const at = p.length / 3,
      offset = random() * TAU;
    vertex(center.clone().add(V(0, h, 0)), color, 1.15 * light);
    vertex(center.clone().add(V(0, -h, 0)), color, 0.53 * light);
    for (let i = 0; i < 10; ++i) {
      const angle = offset + (i * TAU) / 10;
      const radius = r * (0.77 + random() * 0.26);
      const xyz = V(Math.cos(angle) * radius, (i % 2 ? -0.44 : 0.44) * h, Math.sin(angle) * radius);
      vertex(center.clone().add(xyz), color, (i % 2 ? 0.64 : 0.88) * light * (0.85 + 0.33 * random()));
      const a = at + 2 + i,
        b = at + 2 + ((i + 1) % 10),
        c = at + 2 + ((i + 2) % 10);
      if (i % 2) faces.push(at + 1, a, c, a, b, c);
      else faces.push(at, c, a, a, c, b);
    }
  }
  if (type === 3) {
    branch(radial(0, 0, -0.04), radial(0, 0, 0.985), 0.073, 0.012, close ? 9 : 6);
    // Conifer boughs descend from the leader in progressively shorter whorls.
    const layers = close ? 10 : 6,
      arms = close ? 8 : 5;
    for (let j = 0; j < layers; j++) {
      const t = j / layers,
        y = 0.235 + 0.755 * t;
      const span = 0.72 * (1 - 0.91 * t);
      for (let k = 0; k < arms; k++) {
        const a = (TAU * k) / arms + j * 2.4;
        const tip = radial(a, span * (0.86 + 0.17 * random()), y - 0.048 * (1 - t));
        const root = radial(0, 0, y + 0.019);
        if (close) branch(root, tip, 0.018, 0.007, 4);
        const color = shades[1].clone().lerp(shades[2], random() * 0.3);
        leaves(root.clone().lerp(tip, 0.32), 0.6 * span, 0.38 * (1 - 0.45 * t), color, 0.81 + t * 0.26);
        if (close) leaves(tip, 0.35 * span, 0.22 * (1 - 0.54 * t), color, 1 + t * 0.16);
      }
    }
    leaves(radial(0, 0, 0.937), 0.15, 0.22, shades[2], 1);
  } else {
    const bend = radial(0.8 + type * 1.6, 0.056, 0.35);
    const start = radial(0, 0, -0.04);
    const middle = radial(type * 2.4, 0.035, 0.12);
    branch(start, middle, 0.077, 0.051, close ? 10 : 6);
    branch(middle, bend, 0.053, 0.043, close ? 9 : 5);
    const end = radial(0.5 + type * 2.7, 0.083, 0.859);
    branch(bend, end, 0.046, 0.014, close ? 7 : 5);
    const rings = [0.4, 0.59, 0.76, 0.88];
    const spread = [0.64, 0.69, 0.52, 0.24];
    const count = close ? [6, 7, 6, 4] : [4, 5, 4, 2];
    for (let j = 0; j < rings.length; j++) {
      for (let k = 0; k < count[j]; k++) {
        const angle = (TAU * (k + 0.32 * random())) / count[j] + j * 2.4 + type * 0.6;
        const radius = spread[j] * (0.78 + 0.23 * random());
        const y = rings[j] + 0.05 * (random() - 0.5);
        const joint = bend.clone().lerp(end, Math.max(0, (y - 0.57) * 1.45));
        const fork = radial(angle - 0.25, radius * 0.48, y - 0.092);
        const tip = radial(angle, radius, y);
        if (close) {
          branch(joint, fork, 0.027, 0.018, 6);
          branch(fork, tip, 0.019, 0.007);
        } else branch(joint, tip, 0.025, 0.007, 4);
        const outer = shades[1].clone().lerp(shades[2], 0.15 + random() * 0.54);
        const inner = shades[0].clone().lerp(shades[1], 0.35 + random() * 0.56);
        const size = (1 - 0.12 * j) * (0.95 + 0.13 * random());
        const exposure = 0.87 + j * 0.066;
        leaves(tip, 0.39 * size, 0.53 * size, close ? inner : outer, exposure);
        if (close) {
          const side = radial(angle + 0.71, radius * 0.84, y + 0.02);
          branch(fork, side, 0.013, 0.006, 4);
          leaves(side, 0.31 * size, 0.38 * size, inner, exposure);
          for (let m = 0; m < 5; m++) {
            const shoot = angle + (m * TAU) / 5;
            const point = tip.clone().add(radial(shoot, 0.255 * size, (random() - 0.4) * 0.164 * size));
            leaves(point, 0.18 * size, 0.235 * size, outer, exposure * (0.83 + random() * 0.32));
          }
        }
      }
    }
    leaves(end, 0.38, 0.47, shades[1], 1.03);
    leaves(bend.clone().lerp(end, 0.52), 0.56, 0.84, shades[0], 0.87);
  }
  let radius = 0,
    height = 0;
  for (let i = 0; i < p.length; i += 3) {
    radius = Math.max(radius, Math.hypot(p[i], p[i + 2]));
    height = Math.max(height, p[i + 1]);
  }
  for (let i = 0; i < p.length; i += 3) {
    p[i] /= radius;
    p[i + 1] /= height;
    p[i + 2] /= radius;
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  g.setIndex(faces);
  g.computeVertexNormals();
  return g;
}

// Run after GLB batchTrees(). This module owns instance counts, not object
// visibility, so the sandbox's distant-cell and frustum culling still apply.
export function detailForest(root, T) {
  const cells = [],
    byCenter = new Map();
  root.traverse((mesh) => {
    if (!mesh.isInstancedMesh || !mesh.boundingSphere) return;
    const type = ['Broadleaf 1', 'Broadleaf 2', 'Broadleaf 3', 'Needleleaf'].indexOf(mesh.material.name);
    if (type === -1 && mesh.material.name !== 'Bark') return;
    const { x, z } = mesh.boundingSphere.center;
    const key = mesh.parent.id + ',' + x + ',' + z;
    if (!byCenter.has(key)) byCenter.set(key, { x, z, groups: [] });
    const cell = byCenter.get(key);
    cell.groups.push(mesh);
    if (type >= 0) cell.type = type;
  });
  for (const cell of byCenter.values()) {
    if (cell.type === undefined || cell.groups.length !== 2) continue;
    const [a, b] = cell.groups;
    const data = a.instanceMatrix.array;
    if (a.count !== b.count || !data.every((x, i) => x === b.instanceMatrix.array[i])) continue;
    cell.source = data.slice();
    cell.lod = new Uint8Array(a.count);
    cell.previous = new Uint8Array(a.count);
    cells.push(cell);
  }
  const material = new T.MeshStandardMaterial({
    name: 'Leaf clusters',
    vertexColors: true,
    roughness: 0.93,
    shadowSide: T.FrontSide,
  });
  const families = palettes.map((_, type) =>
    [false, true].map((close) => {
      const tree = new T.InstancedMesh(
        prototype(T, type, close),
        material,
        close ? highLimit : totalLimit,
      );
      tree.name = (close ? 'Near' : 'Mid') + ' canopy ' + (type + 1);
      tree.count = 0;
      tree.castShadow = true;
      tree.receiveShadow = true;
      tree.frustumCulled = false;
      root.add(tree);
      return tree;
    }),
  );
  const axis = new T.Vector3(0, 1, 0),
    matrix = new T.Matrix4(),
    tint = new T.Color();
  const v = new T.Vector3(),
    rotation = new T.Quaternion(),
    scale = new T.Vector3();
  let x0 = Infinity,
    y0 = Infinity,
    z0 = Infinity;
  return function updateForest({ x, y, z }) {
    if ((x - x0) ** 2 + (y - y0) ** 2 + (z - z0) ** 2 < 64) return false;
    x0 = x;
    y0 = y;
    z0 = z;
    const candidates = [];
    for (const cell of cells) {
      // 256 m batch cells have a 182 m maximum distance to the center.
      if ((cell.x - x) ** 2 + (cell.z - z) ** 2 > (MIDDLE + 182) ** 2) continue;
      const m = cell.source;
      for (let i = 0; i < m.length; i += 16) {
        const d = (m[i + 12] - x) ** 2 + (m[i + 14] - z) ** 2 + (m[i + 13] + m[i + 5] * 0.48 - y) ** 2;
        if (d <= MIDDLE * MIDDLE) candidates.push({ cell, i, d });
      }
    }
    candidates.sort((a, b) => a.d - b.d);
    const count = Math.min(totalLimit, candidates.length);
    for (let k = 0; k < count; k++) {
      const { cell, i, d } = candidates[k];
      cell.lod[i / 16] = k < highLimit && d < NEAR * NEAR ? 2 : 1;
    }
    let changed = false;
    for (const cell of cells) {
      const { lod, previous, source, groups } = cell;
      let change = false;
      for (let i = 0; i < lod.length; i++)
        if (lod[i] !== previous[i]) {
          change = true;
          break;
        }
      if (change) {
        changed = true;
        previous.set(lod);
        // Remove promoted sites from both original draws without zero-scale
        // transforms. Restore the unmodified matrices as the camera retreats.
        let n = 0;
        for (let i = 0; i < lod.length; i++) {
          if (lod[i]) continue;
          for (const mesh of groups)
            mesh.instanceMatrix.array.set(source.subarray(i * 16, i * 16 + 16), n * 16);
          n++;
        }
        for (const mesh of groups) {
          mesh.count = n;
          mesh.instanceMatrix.needsUpdate = true;
        }
      }
      lod.fill(0);
    }
    if (!changed) return false;
    for (const family of families) for (const mesh of family) mesh.count = 0;
    for (let k = 0; k < count; k++) {
      const { cell, i } = candidates[k];
      const mesh = families[cell.type][cell.previous[i / 16] - 1];
      matrix.fromArray(cell.source, i);
      matrix.decompose(v, rotation, scale);
      const phase = v.x * 19.167 + v.z * 53.879;
      rotation.setFromAxisAngle(axis, phase);
      mesh.setMatrixAt(mesh.count, matrix.compose(v, rotation, scale));
      tint.setRGB(
        1 + 0.14 * Math.cos(phase * 3),
        1 + 0.08 * Math.sin(phase),
        1 + 0.13 * Math.sin(phase * 5),
      );
      mesh.setColorAt(mesh.count, tint);
      mesh.count++;
    }
    for (const family of families)
      for (const mesh of family) {
        mesh.visible = mesh.count > 0;
        mesh.instanceMatrix.needsUpdate = true;
        if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
      }
    return true;
  };
}

// Collider envelopes are computed from these same generated LOD vertices.
export { prototype as treePrototype };
