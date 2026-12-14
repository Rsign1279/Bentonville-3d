// Add relief to the existing repeated facade material near the camera.
// The square trim installs on actual wall triangles. This is procedural
// cladding, not a claim that openings were surveyed at these positions.
export function cladding(root, T, ground) {
  const bins = new Map(),
    unit = 80;
  const key = (x, z) => Math.floor(x / unit) * 65536 + Math.floor(z / unit);
  root.traverse((mesh) => {
    if (!mesh.isMesh || !['Facade and footing', 'Infill walls'].includes(mesh.material.name)) return;
    const p = mesh.geometry.attributes.position.array,
      ids = mesh.geometry.index.array;
    // Bottom A, bottom B, upper B, bottom A, upper B, upper A.
    for (let j = 0; j < ids.length - 5; j += 3) {
      const a = ids[j] * 3,
        b = ids[j + 1] * 3,
        c = ids[j + 2] * 3,
        d = ids[j + 5] * 3;
      if (
        p[a + 1] !== p[b + 1] ||
        p[c + 1] <= p[a + 1] ||
        p[b] !== p[c] ||
        p[b + 2] !== p[c + 2] ||
        p[a] !== p[d] ||
        p[a + 2] !== p[d + 2]
      )
        continue;
      const x = p[a],
        z = p[a + 2],
        dx = p[b] - x,
        dz = p[b + 2] - z,
        len = Math.hypot(dx, dz);
      if (len < 1.05) continue;
      const k = key(x + dx * 0.5, z + dz * 0.5);
      if (!bins.has(k)) bins.set(k, []);
      bins.get(k).push([x, z, dx / len, dz / len, len, p[d + 1], p[c + 1]]);
      j += 3;
    }
  });
  const make = (color, roughness, limit) => {
    const material = new T.MeshStandardMaterial({
      color,
      roughness,
      metalness: roughness < 0.4 ? 0.28 : 0.04,
    });
    if(roughness<0.4)material.name='Window glass';
    const block = new T.InstancedMesh(new T.BoxGeometry(), material, limit);
    block.castShadow = true;
    block.receiveShadow = true;
    block.frustumCulled = false;
    block.count = 0;
    block.instanceMatrix.setUsage(T.DynamicDrawUsage);
    block.name = 'Facade relief';
    root.add(block);
    return block;
  };
  const trim = make(0xc8bda8, 0.78, 20000),
    glass = make(0x354953, 0.25, 9300),
    ledge = make(0x726c60, 0.69, 15000);
  const all = [trim, glass, ledge],
    m = new T.Matrix4();
  let lastX = Infinity,
    lastY = Infinity,
    lastZ = Infinity;
  function box(model, x, y, z, u, v, w, h, d, offset) {
    if (model.count >= model.instanceMatrix.count || Math.min(w, h, d) < 0.002) return;
    m.set(u * w, 0, -v * d, x - v * offset, 0, h, 0, y, v * w, 0, u * d, z + u * offset, 0, 0, 0, 1);
    model.setMatrixAt(model.count++, m);
  }
  return ({ x: cx, y: cy, z: cz }) => {
    if (Math.hypot(cx - lastX, cy - lastY, cz - lastZ) < 22) return false;
    lastX = cx;
    lastY = cy;
    lastZ = cz;
    for (const mesh of all) mesh.count = 0;
    const edges = [];
    for (let i = -4; i <= 4; i++)
      for (let j = -4; j <= 4; j++) {
        const bin = bins.get(key(cx + i * unit, cz + j * unit));
        if (!bin) continue;
        for (const wall of bin) {
          const [x, z, u, v, len, yl, yr] = wall;
          const dist = Math.hypot(x + u * len * 0.5 - cx, z + v * len * 0.5 - cz, cy - yl);
          if (dist < 165 + len * 0.5) edges.push({ dist, wall });
        }
      }
    edges.sort((a, b) => a.dist - b.dist);
    for (const { wall } of edges) {
      const [x, z, u, v, len, yl, yr] = wall;
      const base = ground.terrain(x + 0.5 * u * len, z + 0.5 * v * len);
      const top = Math.min(yl, yr);
      if (base === null || top - base < 1.1) continue;
      // One shallow projected edge band under each roof, with no new height.
      if (Math.abs(yl - yr) < 0.3)
        box(ledge, x + 0.5 * u * len, top - 0.125, z + 0.5 * v * len, u, v, len, 0.19, 0.18, 0.066);
      if (len < 2.4) continue;
      const count = Math.max(1, Math.round(len / 3.8));
      for (let k = 0; k < count; k++) {
        const s = ((k + 0.5) * len) / count;
        const px = x + u * s,
          pz = z + v * s,
          limit = Math.min(yl, yr);
        const h = ground.terrain(px, pz);
        if (h === null) continue;
        for (let y = base + 1.68; y + 0.86 < limit - 0.24; y += 3.3) {
          if (y - 1 < h || trim.count >= 19999 || glass.count >= 9299) continue;
          // Existing 3.8 m by 3.3 m procedural chart, with solid
          // backing, glass and a sill. Each section bites into the wall.
          const w = Math.min(1.72, (len / count) * 0.68);
          box(trim, px, y, pz, u, v, w + 0.17, 1.74, 0.093, 0.026);
          box(glass, px, y, pz, u, v, w, 1.56, 0.045, 0.08);
          box(ledge, px, y - 0.865, pz, u, v, w + 0.27, 0.105, 0.215, 0.081);
          if (trim.count < 19998) box(trim, px, y, pz, u, v, 0.043, 1.58, 0.07, 0.092);
        }
      }
    }
    for (const mesh of all) mesh.instanceMatrix.needsUpdate = true;
    return true;
  };
}
