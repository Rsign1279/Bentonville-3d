// Load the combined city using its actual relative buffers, with no network.
// check_campus_models.py verifies the image pixels and glTF bindings separately.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {LoadingManager} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const root=new URL('../realtime/',import.meta.url);
const single=process.argv.includes('--packed');
const data=readFileSync(new URL(single?'../packages/BentonvilleCampuses.glb':'BentonvilleCampuses.gltf',root));
const model=single?data.buffer.slice(data.byteOffset,data.byteOffset+data.length):data.toString('utf8');
const {sites}=JSON.parse(readFileSync(new URL('../reports/campuses.json',root)));
const expected=['BentonvilleWater.glb',...Object.keys(sites).map(x=>'campuses/'+x+'.glb')];
const urls=new Map();
const manager=new LoadingManager();
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1});
globalThis.ProgressEvent??=class extends Event{constructor(type,opt){super(type);Object.assign(this,opt);}};
manager.setURLModifier(path=>{
  if(path.startsWith('blob:'))return path;
  assert(expected.includes(path),path);
  if(!urls.has(path)){
    const bytes=readFileSync(new URL(path,root));
    urls.set(path,URL.createObjectURL(new Blob([bytes])));
  }
  return urls.get(path);
});
try{
  const {scene}=await new GLTFLoader(manager).parseAsync(model,'');
  assert.equal(scene.children.length,334);
  assert.deepEqual([...urls.keys()].sort(),single?[]:expected.sort());
  let trees=0;
  // Each observed tree has a separate wood and crown primitive. Validate
  // their transforms in pairs before counting the shared locations.
  const canopies=scene.children.filter(o=>o.children.some(child=>child.isInstancedMesh));
  assert.equal(canopies.length,4);
  for(const group of canopies){
    const [trunk,crown]=group.children;
    assert.equal(group.children.length,2);
    assert(trunk.isInstancedMesh&&crown.isInstancedMesh);
    assert.equal(trunk.count,crown.count);
    assert.deepEqual(trunk.instanceMatrix.array,crown.instanceMatrix.array);
    trees+=trunk.count;
  }
  assert.equal(trees,115000);
  let total=0;
  for(const [key,record] of Object.entries(sites)){
    const group=scene.children.filter(o=>o.userData.site===key&&o.userData.group==='campus');
    assert.equal(group.length,1);
    assert.equal(group[0].userData.building,record.building);
    let faces=0, materials=0;
    group[0].traverse(o=>{
      if(!o.isMesh)return;
      faces+=o.geometry.index.count/3;
      materials++;
    });
    assert.equal(faces,record.triangles);
    assert.equal(materials,record.materials);
    total+=faces;
  }
  console.log('ASSEMBLY PASS',single?'1 packed GLB,':urls.size+' external GLBs,',scene.children.length,'nodes,',trees,'instances,',total,'new triangles');
}finally{
  for(const address of urls.values()) URL.revokeObjectURL(address);
}
