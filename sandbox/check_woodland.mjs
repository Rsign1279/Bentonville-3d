// node sandbox/check_woodland.mjs. No renderer, fixture downloads or image decoder required.
import assert from 'node:assert/strict';
import {openSync, readSync, closeSync} from 'node:fs';
import {createHash} from 'node:crypto';
import * as T from 'three';
import {treePrototype, detailForest} from './forest.js';
import {habitat} from './habitat.js';
import {treeStudy, treeStands, woodland, woodlandAtlas} from './woodland.js';

const V = (x,y,z)=>new T.Vector3(x,y,z);
const pixels=woodlandAtlas().image;
assert.equal(pixels.width,1024);
assert.equal(pixels.height,512);
const coverage=[];
for(let cell=0;cell<8;cell++){
  const unique=new Set();
  let covered=0;
  for(let y=0;y<256;y++)for(let x=0;x<256;x++){
    const start=((x+(cell%4)*256)+(y+Math.floor(cell/4)*256)*pixels.width)*4;
    const [r,g,b,a]=pixels.data.subarray(start,start+4);
    if(!a)continue;
    if(cell<7)assert(x>=4&&y>=4&&x<252&&y<252);
    unique.add((r<<16)+(g<<8)+b);covered++;
  }
  coverage.push(+(covered/65536).toFixed(3));
  assert(cell===7?covered===65536:covered>65536*.28&&covered<65536*.9);
  assert(unique.size>200);
}

// Recompute a conservative lower bound on the collision rings from the two
// original generated prototypes. The third (GLB) source can only expand them.
const boundaries=[-.09,.055,.11,.15,.19,.23,.27,.32,.38,.45,.55,.7,.8,.9,1.002];
function rings(type){
  const radius=boundaries.map(h=>h<.45?.073:0);
  for(const close of [true,false]){
    const g=treePrototype(T,type,close),p=g.attributes.position,f=g.index.array;
    for(let i=0;i<f.length;i+=3){
      const ids=[f[i],f[i+1],f[i+2]],heights=ids.map(id=>p.getY(id));
      const r=Math.max(...ids.map(id=>Math.hypot(p.getX(id),p.getZ(id))));
      for(let j=1;j<boundaries.length;j++){
        if(Math.min(...heights)>boundaries[j]||Math.max(...heights)<boundaries[j-1])continue;
        radius[j-1]=Math.max(radius[j-1],r);
        radius[j]=Math.max(radius[j],r);
      }
    }
  }
  return (x,h,z,label)=>{
    assert(h>=boundaries[0]&&h<=boundaries.at(-1));
    let j=1;
    while(h>boundaries[j])j++;
    const f=(h-boundaries[j-1])/(boundaries[j]-boundaries[j-1]);
    const clearance=radius[j-1]*(1-f)+radius[j]*f-Math.hypot(x,z);
    assert(clearance>.006, label+' wind clearance '+clearance+' at '+[x,h,z]);
  };
}

// For convex segments and sprays, the separating axis theorem needs the
// face normals and all pairs of edge directions. A connected overlap graph
// ensures every solid part rests on the root assembly at the design pose.
function checkSupport(points,faces,label){
  const parent=points.map((_,i)=>i);
  const root=i=>{while(parent[i]!==i)i=parent[i];return i;};
  for(let i=0;i<faces.length;i+=3){
    const r=root(faces[i]);
    parent[root(faces[i+1])]=r;parent[root(faces[i+2])]=r;
  }
  const parts=new Map();
  for(let i=0;i<points.length;i++){
    const key=root(i);
    if(!parts.has(key))parts.set(key,{points:[],axes:[],edges:[]});
    parts.get(key).points.push(points[i]);
  }
  for(let i=0;i<faces.length;i+=3){
    const [a,b,c]=faces.slice(i,i+3),part=parts.get(root(a));
    const u=points[b].clone().sub(points[a]),v=points[c].clone().sub(points[a]);
    part.axes.push(u.clone().cross(v).normalize());
    if(a<b)part.edges.push(u);if(a>c)part.edges.push(v);
    if(b<c)part.edges.push(points[c].clone().sub(points[b]));
  }
  for(const part of parts.values())part.box=new T.Box3().setFromPoints(part.points);
  function overlap(a,b){
    if(!a.box.intersectsBox(b.box))return false;
    function separated(axis){
      let lo=Infinity,hi=-Infinity;
      for(const p of a.points){
        const value=p.dot(axis);lo=Math.min(lo,value);hi=Math.max(hi,value);
      }
      let above=true,below=true;
      for(const p of b.points){
        const value=p.dot(axis);
        if(value>=lo-1e-7)below=false;
        if(value<=hi+1e-7)above=false;
      }
      return below||above;
    }
    if(a.axes.some(separated)||b.axes.some(separated))return false;
    const axis=V();
    for(const u of a.edges)for(const v of b.edges){
      if(separated(axis.crossVectors(u,v).normalize()))return false;
    }
    return true;
  }
  const supported=new Set([parts.get(root(0))]);
  for(const next of supported)for(const part of parts.values()){
    if(!supported.has(part)&&overlap(next,part))supported.add(part);
  }
  assert.equal(supported.size,parts.size,label+' disconnected part');
}

function checkGeometry(g,checkPoint){
  const positions=g.attributes.position,faces=g.index.array;
  const edge=new Map(),sets=new Uint32Array(positions.count);
  const point=[],normal=[];
  // Verify smoothed shading at the 3.4:1 height/radius design proportion.
  const worldNormal=v=>V(v.x,v.y/3.4,v.z).normalize();
  for(let i=0;i<positions.count;i++){
    sets[i]=i;
    const p=V().fromBufferAttribute(positions,i);
    point.push(p);checkPoint(p.x,p.y,p.z,g.name);
    normal.push(V().fromBufferAttribute(g.attributes.normal,i));
    assert(Math.abs(normal.at(-1).length()-1)<1e-5);
  }
  for(const x of g.attributes.color.array)assert(Number.isFinite(x)&&x>0&&x<=1);
  for(const x of g.attributes.uv.array)assert(x>0&&x<1);
  const root=i=>{while(sets[i]!==i)i=sets[i];return i;};
  function link(a,b){
    const key=a+'-'+b;
    assert(!edge.has(key));
    edge.set(key,[a,b]);
    sets[root(a)]=root(b);
    const p=point[a],q=point[b];
    for(const h of boundaries){
      if((p.y-h)*(q.y-h)>=0)continue;
      const f=(h-p.y)/(q.y-p.y);
      checkPoint(p.x+(q.x-p.x)*f,h,p.z+(q.z-p.z)*f,g.name);
    }
  }
  const triangles=[];
  for(let i=0;i<faces.length;i+=3){
    const [a,b,c]=faces.subarray(i,i+3);
    link(a,b);link(b,c);link(c,a);
    const n=point[b].clone().sub(point[a]).cross(point[c].clone().sub(point[a]));
    assert(n.length()>1e-8);
    const shade=worldNormal(normal[a]).add(worldNormal(normal[b])).add(worldNormal(normal[c]));
    assert(shade.dot(worldNormal(n))>0, g.name+' inward shading');
    triangles.push([a,n.dot(point[a])/6]);
  }
  for(const [a,b] of edge.values())assert(edge.has(b+'-'+a));
  const volumes=new Map();
  for(const [a,v] of triangles)volumes.set(root(a),(volumes.get(root(a))??0)+v);
  for(const v of volumes.values())assert(v>1e-11,g.name+' reversed or degenerate shell');
  assert.equal(g.boundingBox.max.y,1);
  assert(g.boundingBox.min.y<0);
  checkSupport(point,faces,g.name);
  return volumes.size;
}

const studies=[];
for(let type=0;type<4;type++){
  const test=rings(type);
  for(const level of ['near','mid','far']){
    const m=treeStudy(type,level),g=m.geometry;
    assert.equal(m.material.map,woodlandAtlas());
    assert(m.material.alphaTest===.28&&m.material.vertexColors&&m.castShadow&&m.receiveShadow);
    const shells=checkGeometry(g,test);
    const faces=g.index.count/3;
    const old=treePrototype(T,type,level==='near').index.count/3;
    assert(faces<=old);
    studies.push([g.name,faces,shells]);
  }
}

// Read only the identity transforms and canopy instance attributes of the
// original GLB. No loading or node-specific decoding of the city imagery.
const fd=openSync(new URL('../realtime/Bentonville.glb',import.meta.url),'r');
function read(position,length){
  const bytes=Buffer.alloc(length);
  assert.equal(readSync(fd,bytes,0,length,position),length);
  return bytes;
}
const jsonLength=read(12,4).readUInt32LE(0);
const glb=JSON.parse(read(20,jsonLength));
function vectors(i){
  const a=glb.accessors[i],v=glb.bufferViews[a.bufferView];
  assert(a.componentType===5126&&a.type==='VEC3'&&!v.byteStride);
  const bytes=read(28+jsonLength+v.byteOffset+(a.byteOffset||0),12*a.count);
  return new Float32Array(bytes.buffer,bytes.byteOffset,a.count*3);
}
const bark=new Map();
const root=new T.Group(),names=['Broadleaf 1','Broadleaf 2','Broadleaf 3','Needleleaf'];
const matrix=new T.Matrix4(),identity=new T.Quaternion();
for(const node of glb.nodes){
  const attrs=node.extensions?.EXT_mesh_gpu_instancing?.attributes;
  if(!attrs)continue;
  const name=glb.meshes[node.mesh].primitives.map(p=>glb.materials[p.material].name).find(s=>names.includes(s));
  if(!name)continue;
  assert(!node.translation&&!node.rotation&&!node.scale&&!attrs.ROTATION);
  const trunk=glb.meshes[node.mesh].primitives.find(p=>glb.materials[p.material].name==='Bark');
  const ids=glb.accessors[trunk.indices],view=glb.bufferViews[ids.bufferView];
  assert(ids.componentType===5123&&!view.byteStride);
  const raw=read(28+jsonLength+view.byteOffset+(ids.byteOffset||0),ids.count*2);
  const xyz=vectors(trunk.attributes.POSITION);
  bark.set(name,{
    points:Array.from({length:xyz.length/3},(_,i)=>V().fromArray(xyz,i*3)),
    indices:Array.from({length:ids.count},(_,i)=>raw.readUInt16LE(i*2))
  });
  const p=vectors(attrs.TRANSLATION),s=vectors(attrs.SCALE);
  const m=new T.InstancedMesh(new T.BufferGeometry(),new T.MeshStandardMaterial({name}),p.length/3);
  for(let i=0;i<m.count;i++){
    matrix.compose(V().fromArray(p,i*3),identity,V().fromArray(s,i*3));m.setMatrixAt(i,matrix);
  }
  root.add(m);
}
closeSync(fd);
const baked=treeStands(root);
assert.equal(baked.children.length,4);
const counts=[];
for(let i=0;i<4;i++){
  const old=root.children[i],tree=baked.children[i];
  assert(old.count===tree.count&&tree.geometry===treeStudy(i,'mid').geometry);
  for(let row=0;row<old.count;row++){
    const offset=row*16,a=old.instanceMatrix.array,b=tree.instanceMatrix.array;
    for(let j=12;j<16;j++)assert.equal(a[offset+j],b[offset+j]);
    const phase=a[offset+12]*19.167+a[offset+14]*53.879;
    assert(Math.abs(b[offset]-a[offset]*Math.cos(phase))<.00001);
    assert(Math.abs(b[offset+2]+a[offset]*Math.sin(phase))<.00001);
    for(let j=0;j<3;j++){
      const len=V().fromArray(b,offset+j*4).length();
      assert(Math.abs(len-a[offset+j*5])<.00001&&len>0);
    }
  }
  counts.push(old.count);
}
assert.equal(counts.reduce((a,b)=>a+b,0),115000);

// Exercise both distance bands, all settings, complete demotion and return.
const city=new T.Group();
for(let type=0;type<4;type++){
  const cell=new T.Group();city.add(cell);
  for(const name of ['Bark',names[type]]){
    const m=new T.InstancedMesh(new T.BufferGeometry(),new T.MeshStandardMaterial({name}),100);
    for(let i=0;i<100;i++){
      matrix.makeScale(4,13,4).setPosition(i*2,0,type*5);m.setMatrixAt(i,matrix);
    }
    m.boundingSphere=new T.Sphere(V(100,15,8),227);
    cell.add(m);
  }
}
const update=detailForest(city,T);
const samples=Buffer.from([4,0,0,0,1,8, 6,0,0,0,2,10, 75,0,0,0,2,8, 10,0,0,0,3,7]).toString('base64');
const groundCover=habitat({habitat:samples},()=>0,city);
const modes=woodland(city),here=V(0,4,0);
// Complete the distant crown with the original, separately batched trunk.
for(let i=0;i<4;i++){
  const {points,indices}=bark.get(names[i]);
  const far=city.children[i].children[1].geometry,p=far.attributes.position;
  const sprigs=Array.from({length:p.count},(_,k)=>V().fromBufferAttribute(p,k));
  const checked=rings(i);
  for(const q of sprigs)checked(q.x,q.y,q.z,far.name);
  checkSupport([...points,...sprigs],[...indices,...far.index.array.map(j=>j+points.length)],far.name);
}
const changed=[];
for(const pos of [here,V(500,5,18),here]){
  update(pos);groundCover(pos);
  for(const mode of ['Low','Medium','High','Ultra']){
    assert(modes(pos,1550,mode));assert(!modes(pos,1600,mode));
    let total=0,close=0,mid=0,draws=0,faces=0;
    const vegetation=new Set();
    city.traverse(m=>{
      if(!m.isInstancedMesh||!m.count)return;
      const tag=m.userData.habitatLabel;
      if(tag==='Shore stone'||m.material.name==='Bark')return;
      const near=m.name.startsWith('Near'),middle=m.name.startsWith('Mid');
      if(!tag){
        total+=m.count;
        if(near)close+=m.count;if(middle)mid+=m.count;
        faces+=m.count*m.geometry.index.count/3;
        draws++;
      }
      if(tag){
        vegetation.add(tag);
        if(tag==='Woodland shrub'){
          assert.equal(m.geometry.name,'Flowering understory');
          assert.equal(m.material.map,woodlandAtlas());
        }
      }
      if(near||middle||tag){
        const shader={...T.ShaderLib.standard,uniforms:{}};
        m.material.onBeforeCompile(shader);
        assert.equal(shader.uniforms.woodlandTime.value,1.6);
        assert(shader.vertexShader.includes('float gust='));
      }
    });
    assert.equal(vegetation.size,pos===here?2:0);
    assert.equal(total,400);
    assert.equal(close,pos===here?44:0);assert.equal(mid,pos===here?216:0);
    assert(draws<=12);
    if(mode==='Low')assert(faces<=44*532+216*100+140*72);
    changed.push([mode,draws,faces]);
  }
}
assert.deepEqual(changed.slice(0,4),changed.slice(-4));
const digest=createHash('sha256').update(pixels.data).digest('hex');
console.log(JSON.stringify({coverage,atlasSHA256:digest,studies,counts,fixture:changed.slice(0,4)},null,2));
