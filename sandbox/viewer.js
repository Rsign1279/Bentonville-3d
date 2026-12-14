import {liveShadows} from './contacts.js';
import {graphics} from './graphics.js';
import {finishes} from './surfaces.js';
import {chaseRig,parkedCars,laneGuide} from './motoring.js';
import {createTraffic} from './traffic.js';
import {woodland} from './woodland.js';
import {verges} from './verges.js';
let chase,traffic,updateContacts,street,parked,quality,updateWoodland,updateWear;
const launch=new URLSearchParams(location.hash.slice(1));
const drives=new Map([['twining',[-1046,5455,0]],['central',[1130,-866,-Math.PI/2]],['interstate',[3257.23,-2192.51,2.321]]]);
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { visibility } from './visibility.js';
import { habitat } from './habitat.js';
import { lighting } from './lighting.js';
let lights, drawLists, updateHabitat, night=false;
import { createPhysics } from './physics.js';
import {campusLayers,contactLayer} from './campuses.js';
let campusArt,campusView=null,illumination='day';
import { aquatic } from './aquatic.js';
import { swimController } from './swim.js';
import {instancePass} from './frustum.js';
let physics,water,swim,renderInstances,shock=0;
import { buildGround } from './ground.js';
import { driver } from './driving.js';
let car, roadState, driving = false, touchBrake = false;
import { detailForest } from './forest.js';
import { collision6,skin6 } from './skin6.js';
import { portals6, approachClear6 } from './portals6.js';
import { clipRoads6 } from './pressure6.js';
let portals,skin,surveyView=false;
import { inspection } from './inspect.js';
import { entrances } from './rooms.js';
import { installRooms6, furnished } from './rooms6.js';
import { types, sizes } from './studio/catalog.js';
import { interior } from './inside.js';
import { groundSites, walkSite } from './visits.js';
let surveys;
let updateForest, updateWalls, inspector, entryIndex, selected, room, outside;
import { district } from './district.js';
let glass = true, area;

const $ = (id) => document.getElementById(id);
const cfg = window.explorer,
  canvas = $('world');
$('credits').textContent = cfg.credit;
const places = cfg.sites.filter((s) => s.view === 'aerial');
// Start obliquely above East Central so the street elevations are legible.
const square = places.find((p) => p.id === 'square');
square.position = [682, 879, 113];
square.target = [589, 960, 48];
const eye = new Map(cfg.sites.filter((s) => s.id.endsWith('_eye')).map((s) => [s.ref, s]));
const featured = ['clarendon','bcc','square'];
function destinationGroup(title, items) {
  const group=document.createElement('optgroup');
  group.label=title;
  for (const p of items) group.append(new Option(p.name,p.id));
  $('place').append(group);
}
const neighborhood=places.find(p=>p.id==='clarendon');
neighborhood.position = innerWidth<600 ? [-965,-5620,470] : [-946,-5660,285];
neighborhood.target = [-1000, -5440, 42];
destinationGroup('Featured',featured.map(id=>places.find(p=>p.id===id)));
for (const year of [2027,2026]) {
  const updates=cfg.changes.filter(c=>c.year===year).map((change,i)=>({
    id:'project'+year+'_'+i, name:change.name,change,
  }));
  places.push(...updates);
  destinationGroup(year===2027?'2027 · City estimates':'2026 · Project records',updates);
}
destinationGroup('Across Bentonville',places.filter(p=>!featured.includes(p.id) && !p.change));
destinationGroup('New routes and campuses',cfg.tours);
places.push(...cfg.tours);
$('place').value='clarendon';
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(60, 1, 0.16, 16000);
const pos = camera.position,
  clamp = T.MathUtils.clamp;
let renderer,
  ground,
  ready = false,
  walking = false,
  dirty = true,
  place = places[0],
  yaw = 0,
  pitch = 0,
  last = 0;
let shiftX = 0,
  shiftY = 0,
  look = null,
  stick = null,
  msgTimer;
let keys = new Set(),
  touchFlight = 0;
const eyeLevel = 1.68;
const mobile = matchMedia('(pointer:coarse)').matches;
const sun = new T.DirectionalLight(0xfff5e8, 2.3);
const tiles = [],
  treeCells = [];
const hud = (t) => {
  $('msg').textContent = t;
  $('msg').hidden = false;
  clearTimeout(msgTimer);
  msgTimer = setTimeout(() => ($('msg').hidden = true), 2400);
};
function fail(line, err) {
  ready = false;
  $('load').hidden = false;
  $('loadingTitle').textContent = 'Unable to open the city';
  $('status').textContent = line;
  $('progress').hidden = true;
  console.error(line, err);
}
function resize() {
  if (!renderer) return;
  renderer.setPixelRatio(quality.ratio());
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.fov = lens();
  camera.updateProjectionMatrix();
  dirty = true;
}
function chooseQuality(){
  quality.select($('quality').value);
  parked?.quality(quality.level);
  chase?.quality(quality.level);
  $('qualityInfo').textContent=['Low · Reduced resolution and short detail range for software rendering.',
    'Medium · Local shadows and environment reflections.',
    'High · Two shadow cascades, ambient occlusion and lens effects.',
    'Ultra · Three shadow cascades and extended detail range.'][quality.level];
  resize();
}
function configure() {
  renderer = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.setClearColor(0xc4d7db);
  scene.fog = new T.FogExp2(0xcbdadb, 0.00046);
  const sky = new T.Mesh(
    new T.SphereGeometry(12000, 32, 18),
    new T.ShaderMaterial({
      side: T.BackSide,
      depthWrite: false,
      vertexShader:
        'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position.z=gl_Position.w;}',
      fragmentShader:
        'varying vec3 d; void main(){float y=pow(clamp(normalize(d).y*1.85,0.,1.),.68);gl_FragColor=vec4(mix(vec3(.80,.86,.87),vec3(.35,.64,.88),y),1.);}',
    }),
  );
  // Shade clouds only at background pixels after opaque geometry. Drawing
  // opaque buildings before the orthophoto also avoids covered tile reads.
  sky.renderOrder = 1000;
  sky.frustumCulled = false;
  const ambient=new T.HemisphereLight();
  scene.add(sky, ambient, sun, sun.target);
  lights=lighting(scene,sun,sky,ambient,cfg.lights);
  quality=graphics(renderer,scene,sun,sky,cfg,mobile);
  if(['low','medium','high','ultra'].includes(launch.get('quality')))$('quality').value=launch.get('quality');
  chooseQuality();
  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    fail('Graphics memory ran out. Close other 3D views and reload this page.', 'WebGL context lost');
  });
}
async function readCity() {
  const bytes = new Uint8Array(cfg.size);
  let received = 0;
  const parts = Array.from({ length: cfg.parts }, (_, idx) => idx);
  async function worker() {
    while (parts.length) {
      const i = parts.shift();
      let data;
      if (cfg.blobs) {
        const raw = atob(cfg.blobs[i]);
        data = new Uint8Array(raw.length);
        for (let j = 0; j < raw.length; j++) data[j] = raw.charCodeAt(j);
        cfg.blobs[i] = null;
      } else {
        const res = await fetch(cfg.prefix + i + '.bin');
        if (!res.ok) throw Error(res.status);
        data = new Uint8Array(await res.arrayBuffer());
      }
      if (data[0] === 31 && data[1] === 139) {
        const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
        data = new Uint8Array(await new Response(stream).arrayBuffer());
      }
      bytes.set(data, i * 6291456);
      received += data.length;
      $('progress').value = 5 + (69 * received) / cfg.size;
      $('status').textContent =
        'Loading city · ' + (received / 1e6).toFixed(1) + ' of ' + (cfg.size / 1e6).toFixed(1) + ' MB';
    }
  }
  await Promise.all([worker(), worker(), worker()]);
  if (received !== cfg.size) throw Error('Wrong scene size');
  $('status').textContent = 'Reading buildings and aerial imagery…';
  return new GLTFLoader().parseAsync(bytes.buffer, '');
}
// Regroup the four large instance sets into cells for frustum culling.
function batchTrees(root) {
  const sources = [];
  root.traverse((obj) => {
    if (obj.isInstancedMesh) sources.push(obj);
  });
  const matrix = new T.Matrix4();
  for (const src of sources) {
    const groups = new Map();
    for (let i = 0; i < src.count; i++) {
      const a = src.instanceMatrix.array;
      const x = Math.floor(a[i * 16 + 12] / 256),
        z = Math.floor(a[i * 16 + 14] / 256);
      const k = x * 1000 + z;
      if (!groups.has(k)) groups.set(k, { x: x * 256 + 128, z: z * 256 + 128, ids: [] });
      groups.get(k).ids.push(i);
    }
    for (const { x, z, ids } of groups.values()) {
      const group = new T.InstancedMesh(src.geometry, src.material, ids.length);
      ids.forEach((id, i) => {
        src.getMatrixAt(id, matrix);
        group.setMatrixAt(i, matrix);
      });
      group.castShadow = true;
      group.receiveShadow = true;
      group.boundingSphere = new T.Sphere(new T.Vector3(x, 25, z), 227);
      treeCells.push({ group, x, z });
      src.parent.add(group);
    }
    src.removeFromParent();
    src.dispose();
  }
}
// Project fine-grain aggregate on the entire sidewalk and road slabs,
// including their narrow vertical curb faces. Colour only, no displacement.
function stone(material) {
  material.customProgramCacheKey = () => 'aggregate';
  material.onBeforeCompile = (shader) => {
    shader.vertexShader =
      'varying vec3 surfacePos;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\nsurfacePos=position;',
      );
    shader.fragmentShader =
      'varying vec3 surfacePos;\n' +
      shader.fragmentShader.replace(
        '#include <color_fragment>',
        `
      #include <color_fragment>
      vec2 cell=surfacePos.xz+surfacePos.y*vec2(0.0,0.57);
      float nit=fract(52.982*fract(dot(floor(cell*19.),vec2(.06711056,.00583715))));
      float grain=1.-smoothstep(.04,.10,length(fwidth(cell)));
      float fine=1.-smoothstep(.01,.027,length(fwidth(cell)));
      float tone=sin(cell.x*1.9+sin(cell.y*1.48))*sin(cell.y*1.51);
      diffuseColor.rgb*=1.+(nit-.5)*.18*fine+tone*.046*grain;
      `,
      );
  };
}
async function mount(root) {
  const data=Uint8Array.from(atob(cfg.creeks),c=>c.charCodeAt(0));
  const creeks=await new GLTFLoader().parseAsync(data.buffer,'');
  creeks.scene.traverse(m=>{
    if(!m.isMesh)return;
    m.userData.group='water';
    m.material.name='Water tone • creek';
    m.castShadow=false;
  });
  root.add(creeks.scene);
  portals=portals6(cfg.volume6);
  clipRoads6(root,cfg);
  ground = buildGround(root);
  const contact=await contactLayer(cfg);
  street=verges(cfg,ground);
  // Use the exact solid mesh even before the visible LOD is streamed.
  const shells6=new T.Mesh(collision6(cfg.volume6.buildings));
  shells6.userData.group='buildings';
  root.add(contact,street.contacts,shells6);
  physics = await createPhysics(root,ground,cfg);
  root.remove(contact,street.contacts,shells6);
  scene.add(street.group);
  traffic=createTraffic(scene,cfg,ground,physics);
  physics=traffic.physics;
  updateContacts=liveShadows(scene,traffic);
  chase=chaseRig(scene,ground,physics);
  chase.quality(quality.level);
  campusArt=campusLayers(scene,cfg,()=>{renderer.shadowMap.needsUpdate=true;dirty=true;},hud);
  const materials = new Set();
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    // The stand-alone GLB contains a subset of the streamed ground cover.
    if(cfg.habitat && (obj.userData.group || obj.parent.userData.group)==='grove')obj.visible=false;
    obj.castShadow = !obj.name.startsWith('Terrain');
    obj.receiveShadow = true;
    obj.material.shadowSide = T.FrontSide;
    const m = obj.material;
    if (/Crossing/i.test(m.name)) {
      m.polygonOffset = true;
      m.polygonOffsetUnits = -2;
      m.polygonOffsetFactor = -1;
    }
    if (materials.has(m)) return;
    materials.add(m);
    if (/Street pavement|Walk and sidewalk|Bicycle path|Pavement edge|Sidewalk curb/.test(m.name))
      stone(m);
    if (m.name.startsWith('Water tone')) m.color.lerp(new T.Color(0x47757a), 0.32);

    if (m.map) m.map.anisotropy = 4;
    if (/^Vehicle | enamel$/i.test(m.name)) { m.roughness=.36; m.metalness=.14; }
    if (/^Vehicle glazing/.test(m.name)) { m.roughness=.17; m.metalness=.29; }
    const match = /^Ortho (\d+) E (\d+) N$/.exec(m.name);
    if (match) {
      obj.renderOrder=30;
      const [, e, n] = match;
      tiles.push({ id: e + '_' + n, x: +e - 391000 + 512, z: 4025000 - n - 512, mat: m, lo: m.map });
    }
  });
  batchTrees(root);
  updateForest = detailForest(root, T);
  skin=skin6(scene,cfg.volume6,ground,m=>lights.decorate(m));
  updateWalls=p=>skin.update(p,quality.level);
  root.traverse(m=>{if(m.isMesh)lights.decorate(m.material);});
  updateWear=await finishes(root,cfg);
  drawLists=visibility(root,scene);
  parked=parkedCars(root,scene,cfg,ground);
  parked.quality(quality.level);
  water=aquatic(root,scene,ground);
  updateHabitat=habitat(cfg,ground,root);
  scene.add(root);
  updateWoodland=woodland(root);
  renderInstances=instancePass(scene,root);
  entryIndex = entrances(root);
  surveys = groundSites(cfg.survey,ground,entryIndex.list.length);
  portals.addShells(entryIndex);
  installRooms6(cfg,entryIndex.list,cfg.volume6);
  setupWater();
  const allSites = entryIndex.list;
  const format = n=>n.toLocaleString('en-US');
  const volumeCount = entryIndex.list.length;
  for(const [id,name] of Object.entries(cfg.use.names)){
    const entry=entryIndex.list[id-1];
    if(entry && entry.type==='buildings')entry.name=name;
  }
  const featured=[10,17412,17339,2,16,1,17397,...Object.values(cfg.use.heroes)];
  for(const id of new Set(featured)){
    const s=entryIndex.list[id-1],title=cfg.use.names[id]||s.name;
    $('venue').append(new Option(title,String(id)));
  }
  $('venue').onchange=()=>{
    const id=Number($('venue').value);
    $('venue').value='';
    if(id)visit(entryIndex.list[id-1]);
  };
  $('inventory').textContent = '1–'+format(volumeCount)+' have interiors. Walk through a door or jump to a building. Heights for the final 1,955 sites are estimated.';
  $('number').max = String(allSites.length);
  function visit(s) {
    $('directory').close();
    if (!s) return;
    leave();
    surveyView=s.type==='survey';
    enter(s);
  }
  $('lookup').onsubmit=e=>{
    e.preventDefault();
    visit(allSites[$('number').valueAsNumber-1]);
  };
  $('approach').onclick=()=>{
    const id=$('number').valueAsNumber;
    if(!entryIndex.list[id-1])return;
    $('directory').close();
    approach(id);
  };
  $('nearest').onclick=()=>visit(entryIndex.nearest(pos.x,pos.z,Infinity));
  $('survey').onclick=()=>visit(surveys.nearest(pos.x,pos.z,Infinity));
  $('dismiss').onclick=()=>$('directory').close();
  $('buildings').onclick=()=>{
    clearMotion();
    const here=room?.shell || selected || entryIndex.nearest(pos.x,pos.z,Infinity);
    $('number').value=String(here?.id || 1);
    $('directory').showModal();
  };
  area = district(cfg,camera,ground,entryIndex,enter,()=> (dirty=true));
  for (const p of places.filter(row=>row.change)) {
    const [x,n] = p.change.local;
    const y = ground.terrain(x,-n);
    const offset = [[138,-162],[-138,162],[-138,-162],[138,162],[0,0]]
      .find(([dx,dn])=>ground.terrain(x+dx,-n-dn)!==null);
    p.target=[x,n,y+2];
    p.position=[x+offset[0],n+offset[1],y+178];
  }
  inspector = inspection(root, scene, camera, () => (dirty = true), (hit) => {
    selected = hit ? entryIndex.fromHit(hit) : null;
    if(hit?.object===shells6)selected=portals.at(hit.point.x,hit.point.z,.012);
    if (hit && !selected && hit.object.material?.name?.startsWith('Ortho '))
      selected=surveyView ? surveys.nearest(hit.point.x,hit.point.z,.001) :
        portals.at(hit.point.x,hit.point.z);
    $('enter').hidden = !selected;
    $('enter').lastChild.textContent=selected?.type==='survey'?' Walk footprint':' Enter building';
    return selected;
  },()=>surveyView?null:shells6);
}
let loading = 0;
function detail() {
  if(room?.furnished)return;
  const desktopMax = mobile ? 2 : 4;
  const closest = tiles
    .map((t) => ({ t, d: Math.hypot(pos.x - t.x, pos.z - t.z) }))
    .filter(({ t, d }) => d < 1090 && (!cfg.tiles || cfg.tiles[t.id]))
    .sort((a, b) => a.d - b.d)
    .slice(0, desktopMax);
  const picked = new Set(closest.map(({ t }) => t));
  for (const tile of tiles) {
    tile.keep = picked.has(tile);
    if (!tile.keep && tile.hi) {
      tile.mat.map = tile.lo;
      tile.hi.dispose();
      tile.hi = null;
      dirty = true;
    }
  }
  for (const { t } of closest) {
    if (loading >= 2 || t.hi || t.busy || t.failed) continue;
    loading++;
    t.busy = true;
    const url = cfg.tiles ? 'data:image/jpeg;base64,' + cfg.tiles[t.id] : 'tiles/' + t.id + '.jpg';
    new T.TextureLoader().load(
      url,
      (texture) => {
        loading--;
        t.busy = false;
        if (t.keep) {
          texture.flipY = false;
          texture.colorSpace = T.SRGBColorSpace;
          texture.anisotropy = 8;
          t.mat.map = t.hi = texture;
          dirty = true;
        } else texture.dispose();
        detail();
      },
      undefined,
      () => {
        loading--;
        t.busy = false;
        t.failed = true;
        detail();
      },
    );
  }
}
const free = (x, z) =>
  ground(x, z) !== null &&
  (typeof portals==='undefined' || !portals.blocked(x,z,.31)) &&
  !ground.blocked(x, z) &&
  !ground.blocked(x - 0.34, z) &&
  !ground.blocked(x + 0.34, z) &&
  !ground.blocked(x, z - 0.34) &&
  !ground.blocked(x, z + 0.34) &&
  (typeof physics==='undefined' || (!water.sample(x,z) && physics.clear({x,y:ground(x,z)+eyeLevel,z},'walk')));
function openSite(x, z) {
  if (free(x, z)) return [x, z];
  for (let r = 1; r <= 220; r += 1)
    for (let i = 0; i < 48; i++) {
      const angle = (i * Math.PI) / 24;
      const px = x + r * Math.cos(angle),
        pz = z + r * Math.sin(angle);
      if (free(px, pz)) return [px, pz];
    }
  return null;
}
const point = ([x, n, y]) => new T.Vector3(x, y, -n);
function face(target) {
  const v = target.clone().sub(pos);
  yaw = Math.atan2(v.x, -v.z);
  pitch = Math.atan2(v.y, Math.hypot(v.x, v.z));
}
function setMode(walk, drive = false) {
  inspector.clear();
  walking = walk;
  driving = drive;
  chase.show(drive);
  touchFlight = 0;
  touchBrake = false;
  document.body.classList.toggle('driving', drive);
  $('roadInfo').hidden = $('roadHints').hidden = $('brake').hidden = !drive;
  $('normalHints').hidden = drive;
  for (const key of ['walk', 'fly', 'drive']) {
    const active = key === (drive ? 'drive' : walk ? 'walk' : 'fly');
    $(key).classList.toggle('active', active);
    $(key).setAttribute('aria-pressed', String(active));
  }
  $('rise').hidden = walking || drive;
  $('vertical').hidden = walking;
  dirty = true;
  detail();
}
// First-person road view. Keep the car on the graph even when looking aside.
function driveView(state, dt = 0, looking = false) {
  const y = ground(state.x, state.z);
  if(state.impact && state.impact.speed>1.8){
    const v=state.impact.speed;
    hud('Stopped · '+state.impact.kind+' · '+Math.round(v*2.23694)+' mph');
    shock=Math.min(.12,.011*v);
    dirty=true;
  }
  if(!dt)shock=0;
  const ahead = ground(state.x + 7 * Math.sin(state.yaw), state.z - 7 * Math.cos(state.yaw));
  const grade = ahead == null ? 0 : clamp(Math.atan2(ahead - y, 7), -.18, .18);
  const aim = grade - .055;
  if (!dt) {
    yaw = state.yaw;
    pitch = aim;
  } else {
    yaw += Math.atan2(Math.sin(state.yaw - roadState.yaw), Math.cos(state.yaw - roadState.yaw));
    if (!looking && Math.abs(state.speed) > .05) {
      const blend = 1 - Math.exp(-4 * dt);
      yaw += Math.atan2(Math.sin(state.yaw - yaw), Math.cos(state.yaw - yaw)) * blend;
      pitch += (aim - pitch) * blend;
    }
  }
  pos.set(state.x, y + 1.32, state.z);
  const mph = Math.round(Math.abs(state.speed) * 2.23694);
  const display = (state.speed < -.03 ? 'R ' : '') + mph;
  if ($('mph').textContent !== display) $('mph').textContent = display;
  if ($('roadName').textContent !== state.street) $('roadName').textContent = state.street;
  if (!dt || state.speed || roadState.speed || state.yaw !== roadState.yaw) dirty = true;
  if(shock>.0005){
    // A damped pitch impulse, without displacing the camera inside an obstacle.
    dirty=true;
    shock*=Math.exp(-dt*7);
  }
  roadState = state;
  if(chase.update(state,dt,{looking,brake:touchBrake||keys.has(' '),steer:Number(keys.has('d'))-Number(keys.has('a'))+shiftX,dark:lights.dark.value}))dirty=true;
}
function snapshot(){
  return {context:area.focus,pos:pos.clone(),yaw,pitch,walking,driving,roadYaw:roadState?.yaw,title:$('destination').textContent};
}
function restoreView(back){
  pos.copy(back.pos);yaw=back.yaw;pitch=back.pitch;
  if(back.driving)startDrive(pos.x,pos.z,back.roadYaw);
  else setMode(back.walking);
  area.jump(back.context||place);
  $('destination').textContent=back.title;
  dirty=true;
}
function poolVisit(){
  if(swim.active)swim.cancel();
  swim.stop();
  leave();
  enter(entryIndex.list[17338],cfg.interiors.layout[17338].findIndex(([k])=>types[k]==='pool'));
}
function setupWater(){
  swim=swimController({pos,water,physics,ground,free,room:()=>room,hud,
    face:(h,p)=>{yaw=h;pitch=p;},restore:restoreView,resetKeys:clearMotion,refresh:()=>dirty=true});
  $('swim').onclick=()=>{
    if(!ready)return;
    clearMotion();$('swimMenu').showModal();
  };
  $('waterClose').onclick=()=>$('swimMenu').close();
  $('swimGo').onclick=()=>{
    if(!room?.pool||swim.active)return;
    const back=snapshot();
    if(swim.start(room.pool.start,back)){
      yaw=room.pool.heading;pitch=-.15;
    }
  };
  const option=(name,type,id,fn)=>{
    const b=document.createElement('button');
    b.dataset.id=id;
    b.textContent=name;
    const sub=document.createElement('small');sub.textContent=type;
    b.append(sub);b.onclick=()=>{$('swimMenu').close();fn();};
    $('waterChoices').append(b);
  };
  option('Community Center','INDOOR POOL','pool',poolVisit);
  for(const dest of water.destinations){
    const id=dest.kind==='creek'?'creek':dest.pool?'outdoor':dest.name.startsWith('Lake')?'lake':
      dest.name.startsWith('Jackson')?'jackson':'pond';
    option(dest.name,dest.depth.toFixed(1)+' m',id,()=>{
      if(swim.active)swim.cancel();
      swim.stop();leave();
      const back=snapshot();
      setMode(true);
      if(!swim.start(dest,back)){
        restoreView(back);hud('Choose a clear patch of water.');return;
      }
      area.jump({id:'water'});
      $('destination').textContent=dest.name;
      yaw=dest.heading;pitch=-.22;detail();
    });
  }
}
function startDrive(x = pos.x, z = pos.z, facing = yaw) {
  if (!ready) return;
  if(swim.active)swim.cancel();
  if (room) leave();
  swim.stop();
  clearMotion();
  car ??= driver(laneGuide(cfg),ground,physics);
  const state = car.start(x, z, facing);
  if (!state) {
    hud('No drivable street within 700 m. Choose a Bentonville destination to drive.');
    return false;
  }
  driveView(state);
  const first = !driving;
  setMode(false, true);
  if (first && getComputedStyle($('joy')).display !== 'none')
    hud('Push up to drive. Lean left or right before a turn.');
  return true;
}
// For sites lacking a measured eye-level camera, approach along the
// existing aerial sightline and stop outside the projected roof edges.
function walkStart(site) {
  const p = eye.get(site.id) || site;
  const start = point(p.position),
    goal = point(p.target);
  let landing = null;
  if (eye.has(site.id)) {
    landing = openSite(start.x, start.z);
  } else {
    const dir = start.clone().sub(goal);
    dir.y = 0;
    dir.normalize();
    let clear = 0;
    for (let d = 13; d <= 210; d++) {
      const x = goal.x + d * dir.x,
        z = goal.z + d * dir.z;
      clear = free(x, z) ? clear + 1 : 0;
      if (clear >= 6) {
        landing = [x, z];
        break;
      }
    }
  }
  if (!landing) landing = openSite(start.x, start.z);
  if (!landing) return false;
  pos.set(landing[0], ground(...landing) + eyeLevel, landing[1]);
  face(goal);
  pitch = clamp(pitch, -0.08, 0.08);
  return true;
}
function toStreet(b,distance=1.25){
  // Pick the nearest clear point on the approach if a vehicle or a tree
  // currently occupies the preferred point. Never spawn inside a solid.
  for(const d of [distance,1.25,1.02,1.5,1.8,2.1,2.5,3]){
    const p=portals.outside(b,d);
    if(d<=(b.trigger??.8)||!free(p.x,p.z))continue;
    if(!approachClear6(b,d,free,ground))continue;
    const here=new T.Vector3(p.x,ground(p.x,p.z)+eyeLevel,p.z);
    const q=portals.outside(b,b.trigger??.8);
    if(!physics.sweep(here,{...q,y:ground(q.x,q.z)+eyeLevel},'walk'))return here;
  }
  return null;
}
function approach(id,distance=3){
  const b=cfg.volume6.buildings[id-1];
  if(!b)return;
  const p=toStreet(b,distance);
  if(!p)return hud('The entrance is obstructed. Try again when the path clears.');
  if(swim.active)swim.cancel();
  leave();
  surveyView=false;
  clearCampus();clearMotion();setMode(true);
  pos.copy(p);
  yaw=Math.atan2(-b.normal[0],b.normal[1]);pitch=-.085;
  $('destination').textContent=entryIndex.list[id-1].name;
  canvas.dataset.approach=String(id);
  area.jump({id:'street'});detail();dirty=true;
}
function elevationView(){
  const s=cfg.volume6.buildings[Number(canvas.dataset.approach)-1];
  if(!s||room||!walking||driving)return;
  const [x,h,z]=s.door, [a,b]=s.normal;
  const focus=new T.Vector3(x,h+Math.max(1.5,s.height*.41),z);
  const range=clamp(Math.max(s.height*1.9,Math.sqrt(s.area)*.85),9,39);
  for(const d of [range,range*.8,range*.6,6,4])for(const skew of [.36,-.36,0]){
    const px=x+d*(a+b*skew),pz=z+d*(b-a*skew),y=ground(px,pz);
    if(y===null)continue;
    const cameraPos=new T.Vector3(px,Math.max(h+1.7+d*.26,y+3),pz);
    if(physics.sweep(cameraPos,portalsEye(s),'fly'))continue;
    clearMotion();setMode(false);
    pos.copy(cameraPos);face(focus);dirty=true;detail();return;
  }
}
function portalsEye(s){
  const p=portals.outside(s,1.25);
  return new T.Vector3(p.x,ground(p.x,p.z)+eyeLevel,p.z);
}
function doorTransition(){
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  canvas.animate([{filter:'brightness(.48)'},{filter:'brightness(1)'}],{duration:190,easing:'ease-out'});
}
function switchLamp(){
  if(!room?.furnished||!room.toggleLight)return;
  const enabled=room.toggleLight();
  const lit=typeof enabled==='boolean'?enabled:$('lamp').getAttribute('aria-pressed')!=='true';
  $('lamp').setAttribute('aria-pressed',String(lit));
  $('lamp').title=lit?'Switch lights off (I)':'Switch lights on (I)';
  dirty=true;
}
function enter(s,num=0,fromNum,threshold=false) {
  if (!ready || room) return;
  if (!s) return hud('Select a building or walk closer to one');
  if(swim.active)swim.cancel();
  swim.stop();
  outside = snapshot();
  const survey = s.type==='survey';
  surveyView=survey;
  room = survey ? walkSite(s,ground,pos,$('plan'),scene)
    : num<0 ? interior(s,ground,pos,$('plan')) : furnished(s,ground,pos,cfg,num,mobile,fromNum);
  clearMotion();
  setMode(true);
  pos.set(room.start[0],room.floor+room.eye,room.start[1]);
  // Look along the longer dimension toward the more distant end.
  yaw = s.x1-s.x0 > s.z1-s.z0 ?
    (pos.x < (s.x1+s.x0)/2 ? 1.35 : -1.35) :
    (pos.z < (s.z1+s.z0)/2 ? Math.PI-.21 : .21);
  pitch = survey ? -.34 : -.08;
  const show=!!room.furnished, options=survey?[]:cfg.interiors.layout[s.id-1];
  if(show){
    yaw=room.heading;pitch=room.pitch;
    if(threshold && room.entryPose){
      const p=room.entryPose;
      pos.set(p.x,room.eyeAt?.(p.x,p.z)??room.floor+room.eye,p.z);
      yaw=p.yaw;pitch=-.04;
    }else if(room.eyeAt)pos.y=room.eyeAt(pos.x,pos.z);
  }
  if(threshold)doorTransition();
  canvas.dataset.interior=String(s.id);
  $('lamp').hidden=!show;
  $('lamp').setAttribute('aria-pressed','true');
  const safe=['bhs','west','school','bcc'].includes(cfg.use.kinds[s.id-1]);
  $('basic').prepend($('glass'));
  $('basic').append($('leave'));
  $('insideType').textContent = (survey?'GROUND VISIT':show?(safe?'SAFE ZONE':'INTERIOR'):'OPEN SHELL')+' · '+s.id.toLocaleString('en-US');
  $('glass').hidden = survey;
  $('glass').textContent=show?'Open shell':(glass?'X-ray on':'X-ray off');
  $('glass').setAttribute('aria-pressed',String(!show&&glass));
  $('plan').hidden=show;
  $('rooms').hidden=survey;
  $('shellName').textContent = s.name;
  $('destination').textContent = s.name;
  $('rooms').replaceChildren(...options.map(([i],k)=>new Option(sizes[types[i]][3],k)));
  if(!survey && !show)$('rooms').append(new Option('Full footprint',-1));
  $('rooms').value=String(num);
  $('roomNav').hidden=survey;
  $('priorRoom').hidden=$('nextRoom').hidden=options.length<2 && show;
  $('inside').classList.toggle('study',show);
  $('inside').dataset.kind=show?room.type:'';
  $('inside').dataset.actors=show?String(room.record.actors.length):'0';
  $('shellArea').textContent=show?
    'Room '+(num+1)+' / '+options.length+'   ·   '+(room.record.w*room.scale).toFixed(1)+' × '+(room.record.d*room.scale).toFixed(1)+' m':
    Math.round(room.area).toLocaleString('en-US')+' m² · North up';
  $('shellNote').textContent = survey ? 'Walk the mapped site. Height unknown. The line marks the footprint.' :
    s.lot===37?'Construction frame · illustrative finish':
    show?(cfg.use.kinds[s.id-1]==='generic'?'Illustrative use and layout':'Illustrative room layout'):'Explore the measured outline. Use the menu to return to a room.';
  if(show){
    $('glass').textContent='OPEN SHELL';
    $('insideType').append($('glass'));
    $('aerial').parentElement.prepend($('leave'));
  }
  if(!show)detail();
  $('inside').hidden = false;
  $('swimGo').hidden = !room.pool;
  document.body.classList.add('indoors');
  dirty = true;
}
function changeRoom(num,threshold=false){
  if(!room||room.type==='survey')return;
  swim.stop();
  const s=room.shell,previous=outside,fromNum=room.num;
  room.dispose();
  room=null;
  enter(s,num,fromNum,threshold);
  outside=previous;
  $('rooms').blur();
}
function relativeRoom(n){
  if(!room||room.type==='survey')return;
  const count=cfg.interiors.layout[room.shell.id-1].length;
  changeRoom(room.furnished?(room.num+n+count)%count:0);
}
function streetExit(){
  const b=cfg.volume6.buildings[room.shell.id-1],p=toStreet(b);
  if(!p&&!outside.walking){hud('Exit blocked. Use Exit to return.');return;}
  leave();
  if(p){
    setMode(true);pos.copy(p);
    yaw=Math.atan2(b.normal[0],-b.normal[1]);pitch=-.045;
    clearCampus();area.jump({id:'street'});detail();
    $('destination').textContent=entryIndex.list[b.id-1].name;
  }
  doorTransition();
}
function leave() {
  if (!room) return;
  swim.stop();
  $('swimGo').hidden=true;
  room.dispose();
  room = null;
  delete canvas.dataset.interior;
  pos.copy(outside.pos);
  yaw=outside.yaw;
  pitch=outside.pitch;
  clearMotion();
  if (outside.driving) startDrive(pos.x, pos.z, outside.roadYaw);
  else setMode(outside.walking);
  document.body.classList.remove('indoors');
  $('inside').hidden = true;
  $('destination').textContent=outside.title||place.name;
  renderer.shadowMap.needsUpdate=true;
  dirty = true;
}
function lens(){
  if(!campusView||room||swim?.active)return camera.aspect<1?74:58;
  const a=campusView;
  const increase=Math.min(1.6,Math.max(1,a.aspect/camera.aspect));
  return Math.min(80,360/Math.PI*Math.atan(Math.tan(a.fov*Math.PI/360)*increase));
}
function lightAt(key){
  illumination=key;
  night=key==='night';
  if(key==='dusk')lights.dusk();else lights.setNight(night);
  $('campusLight').value=key;
  $('twilight').setAttribute('aria-pressed',String(night));
  $('twilight').title=night?'Return to daylight (N)':'Night lighting (N)';
  renderer.shadowMap.needsUpdate=true;
  dirty=true;
}
function clearCampus(){
  if(!campusView)return;
  campusView=null;
  $('campusDock').hidden=true;
  $('campus').setAttribute('aria-pressed','false');
  if(illumination==='dusk')lightAt('day');
  dirty=true;
}
function frameCampus(v){
  if(!ready||!v)return;
  if(swim.active)swim.cancel();
  swim.stop();
  leave();
  clearMotion();
  setMode(false);
  campusArt.retry(v.site);
  campusView=v;
  $('campusDock').hidden=false;
  $('campus').setAttribute('aria-pressed','true');
  area.jump({id:'campus'});
  $('destination').textContent=cfg.campuses.art[v.site].title;
  pos.copy(point(v.eye));
  face(point(v.target));
  lightAt(v.light);
  detail();
}
function campusControls(){
  const menu=$('campusMenu'),select=$('campusView');
  const captions=['Crystal Bridges · Dusk over the ponds','Crystal Bridges · Copper roofs',
    'Community Center · Drop-off','Community Center · Pool and slide',
    'Bentonville High · Campus','Bentonville High · Tiger entrance','West High · Bus court'];
  cfg.campuses.views.forEach((v,i)=>select.append(new Option(captions[i],v.id)));
  $('campus').onclick=()=>{
    if(!ready)return;
    clearMotion();select.value='';menu.showModal();
  };
  select.onchange=()=>{
    const v=cfg.campuses.views.find(x=>x.id===select.value);
    if(v){menu.close();frameCampus(v);$('campusEnter').focus({preventScroll:true});}
  };
  $('campusClose').onclick=()=>menu.close();
  $('campusEnter').onclick=()=>{if(campusView)enter(entryIndex.list[campusView.building-1]);};
  $('campusLight').onchange=e=>{lightAt(e.target.value);e.target.blur();};
  $('campusDismiss').onclick=()=>{clearCampus();$('destination').textContent=place.name;};
}
function jump() {
  surveyView=false;
  clearCampus();
  swim?.stop();
  leave();
  if (!ready) return;
  clearMotion();
  inspector.clear();
  place = places.find((p) => p.id === $('place').value) || places[0];
  area.jump(place);
  $('destination').textContent = place.name;
  if (driving) {
    const goal = point(place.target);
    const start = point(place.position);
    if (startDrive(goal.x, goal.z, Math.atan2(goal.x - start.x, start.z - goal.z))) return;
    setMode(false);
  }
  if (walking && !walkStart(place)) {
    setMode(false);
    hud('No nearby walking surface');
  }
  if (!walking) {
    pos.copy(point(place.position));
    face(point(place.target));
  }
  dirty = true;
  detail();
}
function changeMode(walk) {
  surveyView=false;
  if(swim?.active)swim.cancel();
  swim?.stop();
  leave();
  if (!ready || (!driving && walking === walk)) return;
  clearMotion();
  if (walk) {
    if (pos.distanceTo(point(place.position)) < 5 && walkStart(place)) {
      setMode(true);
      return;
    }
    const site = openSite(pos.x, pos.z);
    if (!site) {
      hud('Move closer to open ground');
      return;
    }
    pos.set(site[0], ground(...site) + eyeLevel, site[1]);
    pitch = 0;
  } else {
    const end=pos.clone();end.y+=92;
    const obstruction=physics.sweep(pos,end,'fly');
    pos.y+=obstruction?Math.max(0,92*obstruction.toi-.06):92;
    pitch = -0.5;
  }
  setMode(walk);
}
function clearMotion() {
  keys.clear();
  touchBrake = false;
  shiftX = shiftY = touchFlight = 0;
  stick = look = null;
  $('lever').style.transform = '';
}
function controls() {
  $('graphics').onclick=()=>{clearMotion();$('settings').showModal();};
  $('graphicsClose').onclick=()=>$('settings').close();
  $('quality').onchange=chooseQuality;
  $('chase').onclick=()=>{
    $('chase').setAttribute('aria-pressed',String(chase.toggle()));
    dirty=true;
  };
  for(const b of document.querySelectorAll('#settings [data-road]'))b.onclick=()=>{
    $('settings').close();startDrive(...drives.get(b.dataset.road));
  };
  campusControls();
  $('lamp').onclick=()=>{switchLamp();$('lamp').blur();};
  $('enter').onclick = () => enter(selected);
  $('leave').onclick = leave;
  $('aerial').onclick = () => {
    if (!room) return;
    const site=room.shell, [x,z]=room.start;
    const surface=room.top ?? ground(x,z);
    const width=Math.max(site.x1-site.x0,site.z1-site.z0);
    const altitude=Math.max(28,1.75*width/Math.min(1,camera.aspect));
    leave();
    setMode(false);
    const dz=ground(x,z+.19*altitude)===null ? 0 : .19*altitude;
    pos.set(x,surface+altitude,z+dz);
    face(new T.Vector3(x,surface,z));
    // Keep the destination in the menu available as a reset point.
    area.jump({id:'aerial'});
    detail();
    hud(site.name);
  };
  $('rooms').onchange=()=>changeRoom(Number($('rooms').value));
  $('priorRoom').onclick=()=>relativeRoom(-1);
  $('nextRoom').onclick=()=>relativeRoom(1);
  $('glass').onclick = () => {
    if(room?.furnished){glass=true;changeRoom(-1);return;}
    glass = !glass;
    $('glass').textContent = glass ? 'X-ray on' : 'X-ray off';
    $('glass').setAttribute('aria-pressed',String(glass));
    dirty=true;
  };
  $('drive').onclick = () => { if (!driving) startDrive(); };
  $('freeway').onclick = () => startDrive(3257.23, -2192.51, 2.321);
  $('brake').onpointerdown = e => {
    $('brake').setPointerCapture(e.pointerId);
    touchBrake = true;
  };
  $('brake').onlostpointercapture = () => { touchBrake = false; };
  $('walk').onclick = () => changeMode(true);
  $('fly').onclick = () => changeMode(false);
  $('twilight').onclick=()=>{if(ready)lightAt(night?'day':'night');};
  $('reset').onclick = () => campusView ? frameCampus(campusView) : jump();
  $('place').onchange = () => {
    $('place').blur();
    jump();
  };
  $('help').onclick = () => {
    clearMotion();
    $('info').showModal();
  };
  $('close').onclick = () => $('info').close();
  $('full').hidden = !document.fullscreenEnabled;
  $('full').onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {
      hud('Fullscreen is unavailable in this browser');
    }
  };
  addEventListener('resize', resize);
  addEventListener('blur', clearMotion);
  addEventListener('keydown', (e) => {
    if ($('settings').open || $('directory').open || $('swimMenu').open || $('campusMenu').open) return;
    if (e.metaKey || e.altKey || e.ctrlKey || $('info').open || e.target.tagName === 'SELECT') return;
    if (e.key === '?') $('help').click();
    if (!ready) return;
    const k = e.key.toLowerCase();
    if(swim.active && !e.repeat){
      if(k==='escape'){swim.cancel();return;}
      if(k==='q'||k==='e'||k===' '){e.preventDefault();swim.descend(k==='q');return;}
      if(k==='x'){swim.ascend();return;}
      if(k==='t'){$('stroke').click();return;}
      if(k==='enter')return;
    }
    if(k==='m'&&!e.repeat&&!swim.active){(room?.pool?$('swimGo'):$('swim')).click();return;}
    if(k==='h'&&!e.repeat&&!room&&!swim.active){elevationView();return;}
    if(k==='i'&&!e.repeat&&room?.furnished){switchLamp();return;}
    if(k==='g'&&!e.repeat&&!room&&!swim.active){
      const s=selected || entryIndex.nearest(pos.x,pos.z,Infinity);
      if(s)approach(s.id);
      return;
    }
    if (k === 'escape') room ? leave() : inspector.clear();
    if (k === 'enter' && !e.repeat && e.target.tagName !== 'BUTTON') {
      e.preventDefault();
      if (room) leave();
      else enter(selected || entryIndex.nearest(pos.x,pos.z,9));
    }
    if ((k==='['||k===']') && !e.repeat) relativeRoom(k==='['?-1:1);
    if(k==='c'&&driving&&!e.repeat)$('chase').click();
    if(k==='l'&&!e.repeat)$('campus').click();
    if (k === 'b' && !e.repeat) $('buildings').click();
    if (k === 'n' && !e.repeat) $('twilight').click();
    if (k === 'r' && !e.repeat) $('reset').click();
    if (k === 'f') changeMode(false);
    if (k === 'g') changeMode(true);
    if (k === 'v' && !e.repeat && !driving) startDrive();
    if (driving && k === ' ') {
      keys.add(k);
      e.preventDefault();
    }
    if (
      [
        'w',
        's',
        'a',
        'd',
        'e',
        'q',
        'shift',
        'arrowup',
        'arrowdown',
        'arrowleft',
        'arrowright',
      ].includes(k)
    ) {
      keys.add(k);
      e.preventDefault();
    }
  });
  addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase()));
  canvas.onpointerdown = (e) => {
    if (!ready || look) return;
    canvas.setPointerCapture(e.pointerId);
    look = { id: e.pointerId, x: e.clientX, y: e.clientY, travel: 0, button: e.button };
  };
  canvas.onpointermove = (e) => {
    if (e.pointerId !== look?.id) return;
    look.travel += Math.hypot(e.clientX - look.x, e.clientY - look.y);
    yaw += (e.clientX - look.x) * 0.004;
    pitch -= (e.clientY - look.y) * 0.004;
    look.x = e.clientX;
    look.y = e.clientY;
    dirty = true;
  };
  canvas.onpointerup = (e) => {
    if (look?.id !== e.pointerId) return;
    const tap = look.button === 0 && look.travel < 6;
    look = null;
    if (tap && !room && !swim.active) inspector.pick(e.clientX, e.clientY);
  };
  canvas.onlostpointercapture = (e) => {
    if (look?.id === e.pointerId) look = null;
  };
  canvas.onwheel = (e) => {
    e.preventDefault();
    if (!ready || walking || driving) return;
    const floor = ground(pos.x, pos.z);
    const height =
      floor +
      clamp(
        (pos.y - floor) * Math.exp(-clamp(e.deltaY * (e.deltaMode === 1 ? 0.045 : 0.0019), -0.45, 0.45)),
        3,
        3400,
      );
    flyTo(pos.x,height,pos.z);
    dirty = true;
  };
  function steer(e) {
    const box = $('joy').getBoundingClientRect();
    let x = e.clientX - box.left - box.width / 2,
      y = e.clientY - box.top - box.height / 2;
    const cap = box.width * 0.32,
      f = Math.max(cap, Math.hypot(x, y));
    shiftX = x / f;
    shiftY = -y / f;
    $('lever').style.transform = 'translate(' + shiftX * cap + 'px,' + -shiftY * cap + 'px)';
  }
  $('joy').onpointerdown = (e) => {
    stick = e.pointerId;
    $('joy').setPointerCapture(stick);
    steer(e);
  };
  $('joy').onpointermove = (e) => {
    if (e.pointerId === stick) steer(e);
  };
  $('joy').onlostpointercapture = () => {
    stick = null;
    shiftX = shiftY = 0;
    $('lever').style.transform = '';
  };
  for (const [id, dir] of [
    ['up', 1],
    ['down', -1],
  ]) {
    $(id).onpointerdown = (e) => {
      $(id).setPointerCapture(e.pointerId);
      touchFlight = dir;
    };
    $(id).onlostpointercapture = () => (touchFlight = 0);
    $(id).onclick = (e) => {
      if (ready && !walking && !driving && e.detail === 0) {
        const h = ground(pos.x, pos.z);
        flyTo(pos.x,h+clamp(pos.y-h+dir*10,3,3400),pos.z);
        dirty = true;
      }
    };
  }
}
function flyTo(x,y,z) {
  if(ground(x,z)===null)return;
  const hit=physics.sweep(pos,{x,y,z},'fly');
  if(!hit)pos.set(x,y,z);
  else{
    const step=Math.max(0,hit.toi-.001);
    pos.set(pos.x+(x-pos.x)*step,pos.y+(y-pos.y)*step,pos.z+(z-pos.z)*step);
  }
}
function move(dt) {
  if($('settings').open||$('directory').open||$('info').open||$('swimMenu').open||$('campusMenu').open||document.hidden)return;
  const pair = (a, b) => Number(keys.has(a)) - Number(keys.has(b));
  const spin = pair('arrowright', 'arrowleft'),
    tilt = pair('arrowup', 'arrowdown');
  if (spin || tilt) {
    yaw += spin * dt * 1.54;
    pitch += tilt * dt * 1.3;
    dirty = true;
  }
  const side = pair('d', 'a') + shiftX,
    forward = pair('w', 's') + shiftY,
    vertical = walking ? 0 : pair('e', 'q') + touchFlight;
  if (driving) {
    if ($('settings').open || $('directory').open || $('info').open || document.hidden) return;
    const state = car.step(dt, forward, side, touchBrake || keys.has(' '));
    driveView(state, dt, look || spin || tilt);
    return;
  }
  if(swim.active){ swim.move(dt,forward,side,yaw);dirty=true;return; }
  swim.move(dt,0,0,yaw);
  if (!(side || forward || vertical)) return;
  const terrain = ground(pos.x, pos.z),
    alt = pos.y - terrain;
  const speed =
    (room?.furnished ? 1.8*room.scale : walking ? 3.4 : clamp(alt * 0.66, 15, 550)) * (keys.has('shift') ? (walking ? 2.65 : 3) : 1);
  const dist = (dt * speed) / Math.max(1, Math.hypot(side, forward));
  const count = Math.max(1, Math.ceil(dist / (room ? room.margin*.7 : walking ? 0.21 : 8)));
  const dx = ((Math.sin(yaw) * forward + Math.cos(yaw) * side) * dist) / count;
  const dz = ((Math.sin(yaw) * side - Math.cos(yaw) * forward) * dist) / count;
  if(!room&&!walking){
    for(let i=0;i<count;i++){
      const h=ground(pos.x+dx,pos.z+dz);
      if(h===null)break;
      flyTo(pos.x+dx,clamp(pos.y+dt*speed*vertical/count,h+3,h+3400),pos.z+dz);
    }
  }else{
    for(let i=0;i<count;i++){
      const destX=pos.x+dx,destZ=pos.z+dz;
      if(!room){
        const b=portals.crossing(pos,{x:destX,y:pos.y,z:destZ});
        if(b){
          enter(entryIndex.list[b.id-1],0,undefined,true);
          return;
        }
      }
      if(room?.pool||!room){
        // The walk capsule stops 34 cm short of wet ground. Test that
        // clearance ahead as well as the immediate proposed footstep.
        const x=pos.x+dx,z=pos.z+dz;
        const reach=.36/Math.max(.001,Math.hypot(dx,dz));
        if(swim.enter(x,z,snapshot) ||
           (!room && swim.enter(x+dx*reach,z+dz*reach,snapshot))) break;
      }
      for(const [x,z] of [[pos.x+dx,pos.z],[null,pos.z+dz]]){
        const px=x??pos.x;
        if(px===pos.x&&z===pos.z)continue;
        if(room && room.type!=='survey'){
          if(room.exitAt?.(px,z)){streetExit();return;}
          const link=room.adjacentAt?.(px,z);
          if(Number.isInteger(link)){changeRoom(link,true);return;}
          if(room.allows(px,z))pos.set(px,room.eyeAt?.(px,z)??room.floor+room.eye,z);
          continue;
        }
        if((room&&!room.allows(px,z))||!free(px,z))continue;
        const next={x:px,y:ground(px,z)+(room?.eye??eyeLevel),z};
        if(!physics.sweep(pos,next,'walk'))pos.copy(next);
      }
    }
  }
  dirty = true;
}
let lastTiles = 0,lastLife=0;
function draw(t) {
  if(campusView&&!room&&(driving||swim.active||pos.distanceTo(point(campusView.target))>1250))clearCampus();
  const field=lens();
  if(camera.fov!==field){camera.fov=field;camera.updateProjectionMatrix();}
  canvas.dataset.light=illumination;
  canvas.dataset.view=campusView?.id||'';
  pitch = clamp(pitch, campusView?-1.5707:-1.52, 1.5);
  camera.rotation.set(pitch-(driving?shock:0), -yaw, 0, 'YXZ');
  let heading = ((Math.round((yaw * 180) / Math.PI) % 360) + 360) % 360;
  const agl = room ? room.eye : pos.y - ground(pos.x, pos.z);
  // Keep millimetre-thick crossing paint distinct in the aerial depth buffer.
  const near = room||swim.active||agl<60 ? .049 : Math.min(1.5,agl*.002);
  // The submerged volume has a 26 m visibility limit. Once below
  // the wave trough cull the entire far city, including tree packets.
  const far=!room&&swim.active&&water.sample(pos.x,pos.z)?.surface-pos.y>.05 ? 31 : 44000;
  if (Math.abs(camera.near - near) > 0.012 || camera.far!==far) {
    camera.far=far;
    camera.near = near;
    camera.updateProjectionMatrix();
  }
  $('bearing').textContent = String(heading).padStart(3, '0') + '°';
  $('needle').style.transform = 'rotate(' + -heading + 'deg)';
  $('agl').textContent = (agl < 10 ? agl.toFixed(1) : Math.round(agl)) + ' m';
  const doorNear=!room&&!driving&&walking&&!swim.active?portals.near(pos.x,pos.z):null;
  $('doorGuide').hidden=!doorNear;
  if(doorNear)$('doorGuide').textContent='Walk through the door  ·  '+entryIndex.list[doorNear.id-1].name;
  skin.root.visible=!surveyView;
  if(room?.furnished){
    room.draw(renderer,camera,yaw,t,night);
    swim.draw(renderer,camera,t,night);
    dirty=false;
    return;
  }
  quality.update(pos,ground(pos.x,pos.z),lights.dark.value);
  updateWear(pos);
  updateContacts(lights.dark.value);
  parked.update(pos,lights.dark.value);
  if(street.update(pos,quality.level,lights.dark.value))renderer.shadowMap.needsUpdate=true;
  const model=campusArt.update(pos,lights.dark.value);
  drawLists.update(pos,agl,quality.level);
  const reach = Math.min(4850, [298,440,640,760][quality.level] + agl * 1.5);
  for (const cell of treeCells)
    cell.group.visible = (cell.x - pos.x) ** 2 + (cell.z - pos.z) ** 2 < reach ** 2;
  scene.fog.density = (night?.00138:.00088) / (1 + agl / 450);
  if (t - lastTiles > 450) {
    lastTiles = t;
    detail();
  }
  if (updateHabitat?.(pos)) renderer.shadowMap.needsUpdate=true;
  if (updateForest?.(pos)) renderer.shadowMap.needsUpdate = true;
  if(updateWoodland(pos,t,quality.name))renderer.shadowMap.needsUpdate=true;
  if (updateWalls?.(pos)) renderer.shadowMap.needsUpdate = true;
  water.update(pos,t,lights.dark.value,quality.level>=2);
  if (!room || glass || room.type==='survey')
    chase.render(camera,()=>{
      canvas.dataset.camera=driving?(chase.active?'chase':'driver'):walking?'walk':'fly';
      canvas.dataset.speedFov=String(camera.fov);
      renderInstances(camera,renderer.shadowMap.enabled&&renderer.shadowMap.needsUpdate,()=>quality.draw(camera));
    });
  swim.draw(renderer,camera,t,night);
  if (room) room.draw(renderer,camera,yaw,glass);
  if(canvas.dataset.campus!==model)canvas.dataset.campus=model;
  area.draw(!!room || driving || swim.active || !!campusView);
  dirty = false;
}
function tick(t) {
  if (!ready) return;
  const dt = Math.min(0.08, Math.max(0.001, (t - last) / 1000));
  last = t;
  move(dt);
  if(!document.hidden&&!document.querySelector('dialog[open]')){
    const active=traffic.update(pos,dt,driving?roadState:null,lights.dark.value,quality.level,!!room||swim.active);
    // Keep idle animation from filling the software rasterizer's command queue.
    if((active||(!room&&!swim.active&&quality.level>=2))&&t-lastLife>(quality.soft?480:42)){
      lastLife=t;dirty=true;
    }
  }
  if (dirty || room?.refresh?.(t) || swim.refresh(t) || (!room && water.refresh(pos,t))) draw(t);
  requestAnimationFrame(tick);
}
async function main() {
  controls();
  try {
    configure();
  } catch (e) {
    fail('This viewer needs WebGL 2. Enable hardware acceleration in a modern browser and reload.', e);
    return;
  }
  try {
    const gltf = await readCity();
    $('progress').value = 86;
    $('status').textContent = 'Preparing paths and trees…';
    await new Promise((r) => setTimeout(r, 16));
    await mount(gltf.scene);
    ready = true;
    jump();
    $('campus').disabled=false;
    if(drives.has(launch.get('road')))startDrive(...drives.get(launch.get('road')));
    const vista=cfg.campuses.views.find(v=>location.hash==='#campus='+v.id);
    if(vista)frameCampus(vista);
    const link=/^#inside=(\d+)(?:\/([a-z]+))?$/.exec(location.hash);
    if(link){
      const s=entryIndex.list[Number(link[1])-1];
      if(s){
        const k=cfg.interiors.layout[s.id-1].findIndex(([i])=>types[i]===link[2]);
        enter(s,Math.max(0,k));
      }
    }
    if(launch.has('door'))approach(Number(launch.get('door')),3);
    const trip=/^#swim=(pool|lake|jackson|pond|creek|outdoor)$/.exec(location.hash);
    if(trip){
      $('waterChoices').querySelector('[data-id="'+trip[1]+'"]')?.click();
      if(room?.pool)$('swimGo').click();
    }
    $('progress').value = 95;
    $('status').textContent = vista?'Drawing '+cfg.campuses.art[vista.site].title+'…':'Drawing Clarendon Heights…';
    await new Promise((r) => setTimeout(r, 16));
    draw(performance.now());
    $('load').hidden = true;
    $('place').disabled = false;
    $('buildings').disabled = false;
    $('backdrop').style.opacity = 0;
    if (!room && !swim.active && getComputedStyle($('joy')).display !== 'none')
      hud('Use the stick to move. Drag the scene to look.');
    requestAnimationFrame(tick);
  } catch (e) {
    fail('Reload this page to try again. ' + e.message, e);
  }
}
main();
