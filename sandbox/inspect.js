// A pick is a measurement of the displayed mesh, in the local metre grid.
// Each connected part may cross several materials using the same POSITION data.
import * as T from 'three';

const partLabels = new WeakMap();
export function connected(mesh) {
  const p = mesh.geometry.attributes.position;
  if (partLabels.has(p)) return partLabels.get(p);
  const parent = new Int32Array(p.count);
  for (let i = 0; i < parent.length; i++) parent[i] = i;
  function find(i) {
    while (parent[i] !== i) {
      parent[i] = parent[parent[i]];
      i = parent[i];
    }
    return i;
  }
  for (const m of mesh.parent.children) {
    if (m.geometry?.attributes.position !== p) continue;
    const f = m.geometry.index.array;
    for (let k = 0; k < f.length; k += 3) {
      const a = find(f[k]);
      parent[find(f[k + 1])] = a;
      parent[find(f[k + 2])] = a;
    }
  }
  for (let i = 0; i < parent.length; i++) parent[i] = find(i);
  partLabels.set(p, parent);
  return parent;
}

const section = {
  'Street pavement': '245 mm',
  'Walk and sidewalk': '355 mm',
  'Sidewalk curb face': '355 mm',
  'Bicycle path': '335 mm',
  'Natural trail': '320 mm',
};
const pretty = (n) => n.replaceAll('_', ' ').replace(/([a-z])([A-Z])/g, '$1 $2');
const metre = (v) => v < 0.1 ? (v * 1000).toFixed(1) + ' mm' :
  (v < 1000 ? v.toFixed(2) + ' m' : (v / 1000).toFixed(2) + ' km');

export function measure(hit, terrain) {
  const { object: m, face, instanceId } = hit;
  const node = m.userData.group ? m : m.parent;
  const type = node.userData.group;
  const mat = m.material.name;
  const box = new T.Box3();
  const p = m.geometry.attributes.position;
  const v = new T.Vector3();
  let title = mat, note = 'Model bounds · connected part';
  if (m.isInstancedMesh) {
    const matrix = new T.Matrix4();
    m.getMatrixAt(instanceId, matrix);
    matrix.premultiply(m.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(matrix));
    title = m.name === 'Facade relief' ? 'Facade detail' :
      /^(Near|Mid) canopy/.test(m.name) ? 'Tree' : mat === 'Bark' ? 'Tree trunk' : 'Tree crown';
    note = 'Model bounds · displayed instance';
  } else if (type === 'terrain') {
    title = 'Terrain';
    note = 'Full terrain · includes base and apron';
    box.copy(terrain);
  } else if (type === 'landmarks') {
    // The 16 landmark nodes each contain one solid split at UV seams.
    title = pretty(node.userData.name || node.name);
    note = 'Model bounds · includes foundation';
    box.setFromObject(node, true);
  } else {
    const labels = connected(m);
    const part = labels[face.a];
    for (let i = 0; i < p.count; i++) {
      if (labels[i] === part) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld));
    }
    if (type === 'bcc_shell' || type === 'clarendon') {
      title = type === 'bcc_shell' ? 'Bentonville Community Center' : 'Clarendon Heights home';
      note = 'Model bounds · includes foundation';
    } else if (type === 'west') {
      title = 'Bentonville West High School';
      note = 'Centerton campus · includes foundation';
    } else if (type === 'buildings' || type === 'infill') {
      title = 'Building';
      note = 'Model bounds · includes foundation';
    } else if (type === 'paving') {
      note = 'Joined deck' + (section[mat] ? ' · ' + section[mat] + ' thick' : ' · includes slope');
    } else if (type === 'water') {
      title = 'Water surface';
      note = '125 mm shell · lake depth unknown';
    } else if (type === 'markings' && !mat.startsWith('Crossing')) {
      title = 'Vehicle · ' + mat.toLowerCase();
    } else if (type === 'facade_depth') {
      title = 'Facade · ' + mat.toLowerCase();
    }
  }
  return { box, title:m.userData.habitatLabel || title, note };
}

export function inspection(root, scene, camera, redraw, select, supplement) {
  const ray = new T.Raycaster();
  ray.layers.enable(1);
  const terrain = new T.Box3();
  root.traverse((o) => {
    if (o.userData.group === 'terrain') terrain.expandByObject(o);
  });
  const frame = new T.Box3Helper(new T.Box3(), 0xd2fe79);
  frame.visible = false;
  frame.material.depthTest = false;
  frame.material.depthWrite = false;
  frame.material.transparent = true;
  frame.material.opacity = 0.86;
  frame.renderOrder = 10;
  scene.add(frame);
  const $ = (id) => document.getElementById(id);
  function clear() {
    frame.visible = false;
    $('measure').hidden = true;
    select(null);
    redraw();
  }
  $('unpick').onclick = clear;
  function pick(x, y) {
    camera.updateMatrixWorld();
    ray.setFromCamera(new T.Vector2(2 * x / innerWidth - 1, 1 - 2 * y / innerHeight), camera);
    ray.near = camera.near;
    ray.far = camera.far;
    const meshes = [];
    root.traverseVisible((m) => {
      if (!m.isMesh || !m.count && m.isInstancedMesh) return;
      // The close tree and facade batches are repopulated as the camera moves.
      if (m.isInstancedMesh && !m.frustumCulled) m.computeBoundingSphere();
      meshes.push(m);
    });
    const extra=supplement?.();
    if(extra)meshes.push(extra);
    const hit = ray.intersectObjects(meshes, false).find(h=>!h.object.userData.drawnFace || h.object.userData.drawnFace(h.faceIndex));
    if (!hit) return clear();
    let { box, title, note } = measure(hit, terrain);
    if(extra && hit.object===extra){
      title='Inferred building'; note='Mapped outline · height and roof estimated';
    }
    const size = box.getSize(new T.Vector3());
    if (Math.min(size.x, size.y, size.z) <= 0) return clear();
    frame.box.copy(box);
    frame.visible = true;
    const site=select(hit);
    if (site?.type==='survey') {
      frame.visible=false;
      $('piece').textContent=site.name;
      $('spanX').textContent=metre(site.x1-site.x0);
      $('spanZ').textContent=metre(site.z1-site.z0);
      $('spanY').textContent='Unknown';
      $('basis').textContent='Mapped outline · ground visit only';
      $('msg').hidden=true;
      $('measure').hidden=false;
      redraw();
      return;
    }
    $('piece').textContent = site?.lot ? site.name : title;
    $('spanX').textContent = metre(size.x);
    $('spanZ').textContent = metre(size.z);
    $('spanY').textContent = metre(size.y);
    $('basis').textContent = note;
    $('msg').hidden = true;
    $('measure').hidden = false;
    redraw();
  }
  return { pick, clear };
}
