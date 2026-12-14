// Build once after placing the static GLB. Coordinates are world-space metres.
export function buildGround(scene) {
  scene.updateMatrixWorld(true);
  const terrain = [],
    buildings = [],
    decks = [],
    ponds = [];
  scene.traverse((mesh) => {
    if (!mesh.isMesh || mesh.isInstancedMesh) return;
    // GLTFLoader attaches node extras to the parent of multi-material primitives.
    let group;
    for (let node = mesh; node && !group; node = node.parent) {
      group = node.userData?.group;
      if (!group && /^Terrain[ _]/.test(node.name)) group = 'terrain';
      if (!group && /^Buildings[ _]/.test(node.name)) group = 'buildings';
    }
    if (group === 'terrain' || group === 'west_ground') terrain.push(mesh);
    const name = mesh.material.name;
    if (['buildings', 'landmarks', 'infill', 'bcc_shell', 'clarendon', 'west'].includes(group) ||
        (['markings', 'bcc_site'].includes(group) && /enamel/i.test(name)) ||
        // White car bodies share their paint with reflective posts and sign panels.
        (group === 'streetscape' && (name.startsWith('Vehicle ') || name === 'Reflector white')))
      buildings.push(mesh);
    if (['bcc_site', 'clarendon_roads'].includes(group) && /walk|paving|plaza|concrete|asphalt|tennis blue|tennis green|apron|driveway|parking surface/i.test(name)) decks.push(mesh);
    if ((group === 'paving' && !/curb|edge/i.test(name)) || /Entry stair|Crossing/i.test(name))
      decks.push(mesh);
    // The white court material also occurs on overhead goal bars and net tops.
    if (group === 'places' && ['Court blue', 'Bridge timber'].includes(name)) decks.push(mesh);
    if ((group === 'water' && name.startsWith('Water tone')) ||
        (group === 'places' && name === 'Pool water tone')) ponds.push(mesh);
  });
  const base = makeGrid(terrain, 32, false);
  const solid = makeGrid(buildings, 12, true);
  const dry = decks.length ? makeGrid(decks, 16, false) : () => null;
  const wet = makeGrid(ponds, 24, true);
  // Use the highest actual supporting surface. A bridge deck permits a
  // crossing even where the underlying water polygon is continuous.
  function ground(x, z) {
    const y = base(x, z),
      top = dry(x, z);
    return y === null || top === null ? y : Math.max(y, top);
  }
  ground.blocked = (x, z) => solid(x, z) || (wet(x, z) && dry(x, z) === null);
  ground.terrain = base;
  ground.dry = dry;
  return ground;
}

function makeGrid(meshes, size, collision) {
  const offsets = new Map();
  let vertices = 0,
    indices = 0;
  for (const { geometry: g } of meshes) {
    if (!offsets.has(g.attributes.position)) {
      offsets.set(g.attributes.position, vertices * 3);
      vertices += g.attributes.position.count;
    }
    indices += g.index?.count ?? g.attributes.position.count;
  }
  const v = new Float64Array(3 * vertices),
    faces = new Uint32Array(indices);
  let x0 = Infinity,
    x1 = -Infinity,
    z0 = Infinity,
    z1 = -Infinity,
    base = 0,
    n = 0;
  const stored = new Set();
  for (const mesh of meshes) {
    const {
      index,
      attributes: { position: p },
    } = mesh.geometry;
    base = offsets.get(p);
    const m = mesh.matrixWorld.elements;
    if (!stored.has(p))
      for (let i = 0; i < p.count; i++) {
        const a = base + 3 * i,
          x = p.getX(i),
          y = p.getY(i),
          z = p.getZ(i);
        v[a] = m[0] * x + m[4] * y + m[8] * z + m[12];
        v[a + 1] = m[1] * x + m[5] * y + m[9] * z + m[13];
        v[a + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
        x0 = Math.min(x0, v[a]);
        x1 = Math.max(x1, v[a]);
        z0 = Math.min(z0, v[a + 2]);
        z1 = Math.max(z1, v[a + 2]);
      }
    // Upward-facing triangles exclude the terrain skirt, footing caps and walls.
    // Projected roofs preserve concavities and open courtyards.
    for (let i = 0; i < (index?.count ?? p.count); i += 3) {
      const a = base + 3 * (index ? index.getX(i) : i);
      const b = base + 3 * (index ? index.getX(i + 1) : i + 1);
      const c = base + 3 * (index ? index.getX(i + 2) : i + 2);
      if ((v[b + 2] - v[a + 2]) * (v[c] - v[a]) <= (v[b] - v[a]) * (v[c + 2] - v[a + 2])) continue;
      faces[n++] = a;
      faces[n++] = b;
      faces[n++] = c;
    }
    stored.add(p);
  }
  if (!n && collision) return () => false;
  if (!n) throw new Error('No terrain surfaces in the city model');
  const width = Math.floor((x1 - x0) / size) + 1,
    height = Math.floor((z1 - z0) / size) + 1;
  const start = new Uint32Array(width * height + 1);
  // Count cell entries, then fill a compact, contiguous triangle index.
  let entries;
  for (let pass = 0; pass < 2; pass++) {
    for (let t = 0; t < n; t += 3) {
      const a = faces[t],
        b = faces[t + 1],
        c = faces[t + 2];
      const i0 = Math.floor((Math.min(v[a], v[b], v[c]) - x0) / size);
      const i1 = Math.floor((Math.max(v[a], v[b], v[c]) - x0) / size);
      const j0 = Math.floor((Math.min(v[a + 2], v[b + 2], v[c + 2]) - z0) / size);
      const j1 = Math.floor((Math.max(v[a + 2], v[b + 2], v[c + 2]) - z0) / size);
      for (let j = j0; j <= j1; j++)
        for (let i = i0; i <= i1; i++) {
          const k = j * width + i;
          if (pass) entries[--start[k]] = t;
          else start[k]++;
        }
    }
    if (!pass) {
      for (let k = 1; k < start.length; k++) start[k] += start[k - 1];
      entries = new Uint32Array(start[start.length - 1]);
    }
  }
  return function query(x, z) {
    if (!(x >= x0 && x <= x1 && z >= z0 && z <= z1)) return collision ? false : null;
    const k = Math.floor((z - z0) / size) * width + Math.floor((x - x0) / size);
    let highest = null;
    for (let i = start[k]; i < start[k + 1]; i++) {
      const t = entries[i],
        a = faces[t],
        b = faces[t + 1],
        c = faces[t + 2];
      const dx = x - v[a],
        dz = z - v[a + 2];
      const bx = v[b] - v[a],
        bz = v[b + 2] - v[a + 2],
        cx = v[c] - v[a],
        cz = v[c + 2] - v[a + 2];
      const d = bz * cx - bx * cz,
        u = dz * cx - dx * cz,
        w = dx * bz - dz * bx;
      const eps = d * 1e-10;
      if (u < -eps || w < -eps || u + w > d + eps) continue;
      if (collision) return true;
      const y = v[a + 1] + (u * (v[b + 1] - v[a + 1]) + w * (v[c + 1] - v[a + 1])) / d;
      if (highest === null || y > highest) highest = y;
    }
    return collision ? false : highest;
  };
}
