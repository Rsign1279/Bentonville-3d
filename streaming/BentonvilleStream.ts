/** Self-contained Three.js + Rapier adapter. The host owns both worlds and the fixed tick. */
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import RAPIER from '@dimforge/rapier3d-compat';

export type XZ = [x:number, z:number];
export type XYZ = [x:number, y:number, z:number];
type Segment = {id:number; way:number; a:XZ; b:XZ; width:number};
export type Road = Segment & {name:string; kind:string; oneWay:boolean; limit:number};
export type Sidewalk = Segment & {kind:string};
export type Lane = {id:number; road:number; reverse:boolean; index:number; a:XZ; b:XZ; next:number[]};
export type Control = {id:number; at:XZ; kind:'signal'|'stop'; mast:boolean; direction:XZ};
export type Door = {
  id:number; key:string; name?:string; kind:string; point:XYZ; normal:XZ; width:number; trigger:number; entry:XYZ;
  rooms:[template:string,x:number,y:number,z:number,yaw:number][];
};
export type Water = {id:number; kind:'pool'|'lake'|'seasonal'|'creek'; top:[XYZ,XYZ,XYZ]; depth:number; interior?:number};
export type Spawn = {id:string; kind:'walk'|'drive'; at:XZ; y:number; yaw:number; segment:number};
export interface Navigation {
  id:string; roads:Road[]; lanes:Lane[]; sidewalks:Sidewalk[]; controls:Control[]; doors:Door[]; water:Water[];
}
export interface Tile {
  id:string; i:number; j:number; bounds:[...XYZ,...XYZ];
  near:string; far:string; collision:string; data:string;
  bytes:Record<"near"|"far"|"collision"|"data",number>;
  sha256:Record<"near"|"far"|"collision"|"data",string>;
  ranges:Record<string,[start:number,count:number]>;
}
export interface Manifest {
  schema:'bentonville-stream/1'; id:string; size:number; origin:XZ; tiles:Tile[]; spawns:Spawn[];
  landmarks:{id:number;name:string;point:XYZ}[]; rooms:number;
  counts:Record<Exclude<keyof Navigation,'id'>,number>;
}
export interface Options {
  root:THREE.Object3D;
  world:RAPIER.World;
  near?:number;
  far?:number;
  margin?:number;
  concurrency?:number;
  fetch?:typeof fetch;
}
export type Resident = {
  lod:'near'|'far'; scene:THREE.Group; data?:Navigation; colliders:Map<string,RAPIER.Collider>;
};

function freeModel(root:THREE.Object3D){
  root.removeFromParent();
  const textures=new Set<THREE.Texture>(), materials=new Set<THREE.Material>();
  const geometries=new Set<THREE.BufferGeometry>();
  root.traverse(node=>{
    if(node instanceof THREE.InstancedMesh)node.dispose();
    if(!(node instanceof THREE.Mesh))return;
    geometries.add(node.geometry);
    for(const mat of [node.material].flat())materials.add(mat);
  });
  for(const mat of materials){
    for(const value of Object.values(mat))if(value instanceof THREE.Texture)textures.add(value);
    mat.dispose();
  }
  for(const tex of textures){
    tex.image?.close?.();
    tex.dispose();
  }
  for(const geo of geometries)geo.dispose();
}

/** Ranges are in triangles. Compact each range to avoid copying all vertices per collider. */
export function decodeCollision(buf:ArrayBuffer,ranges:Tile['ranges']){
  if(buf.byteLength<8)throw Error('Missing collision header');
  const header=new DataView(buf);
  const nv=header.getUint32(0,true), nf=header.getUint32(4,true);
  if(!nv || !nf || 8+12*(nv+nf)!==buf.byteLength)throw Error('Invalid collision length');
  const xyz=new Float32Array(buf,8,nv*3), indices=new Uint32Array(buf,8+12*nv,nf*3);
  if(!xyz.every(Number.isFinite))throw Error('Non-finite collision vertex');
  const used=new Uint32Array(nv);
  const result=new Map<string,{points:Float32Array; faces:Uint32Array}>();
  let cursor=0;
  for(const [key,[start,count]] of Object.entries(ranges).sort((a,b)=>a[1][0]-b[1][0])){
    if(!Number.isInteger(count) || start!==cursor || count<1 || start+count>nf)throw Error('Invalid range '+key);
    used.fill(0);
    const faces=indices.slice(3*start,3*(start+count));
    let n=0;
    for(let i=0;i<faces.length;i++){
      const v=faces[i];
      if(v>=nv)throw Error('Invalid collision index');
      if(!used[v])used[v]=++n;
      faces[i]=used[v]-1;
    }
    const points=new Float32Array(n*3);
    for(let v=0;v<nv;v++)if(used[v]){
      const offset=(used[v]-1)*3;
      for(let j=0;j<3;j++)points[offset+j]=xyz[3*v+j];
    }
    result.set(key,{points,faces});
    cursor+=count;
  }
  if(cursor!==nf)throw Error('Incomplete collision ranges');
  return result;
}

/** Test a horizontal location against a prism, then compare Y to [bed, surface]. */
export function sampleWater(w:Water,x:number,z:number){
  const [a,b,c]=w.top, dx=x-a[0], dz=z-a[2];
  const bx=b[0]-a[0],bz=b[2]-a[2],cx=c[0]-a[0],cz=c[2]-a[2];
  const det=bz*cx-bx*cz;
  if(!det)return;
  const u=(dz*cx-dx*cz)/det,v=(dx*bz-dz*bx)/det;
  if(u < -1e-9 || v < -1e-9 || u+v > 1+1e-9)return;
  const surface=a[1]+u*(b[1]-a[1])+v*(c[1]-a[1]);
  return {volume:w,surface,bed:surface-w.depth};
}

type Work = {
  id:string; lod:Resident['lod']; controller:AbortController;
  run:()=>Promise<void>; promise:Promise<void>; done:()=>void;
};

export class BentonvilleStream {
  private readonly live=new Map<string,Resident>();
  readonly tiles:ReadonlyMap<string,Resident>=this.live;
  private readonly surfaces=new Set<number>();
  readonly supportsGround=(c:RAPIER.Collider)=>this.surfaces.has(c.handle);
  private readonly pending=new Map<string,Work>();
  private readonly queue:Work[]=[];
  private revision=0;
  private running=0;
  private closed=false;
  private readonly gltf=new GLTFLoader();
  private readonly near:number;
  private readonly far:number;
  private readonly margin:number;
  private readonly concurrency:number;

  static async open(url:string|URL,options:Options){
    const base=new URL(url,globalThis.location?.href);
    const response=await (options.fetch??fetch)(base);
    if(!response.ok)throw Error('Cannot read manifest: '+response.status);
    const manifest:Manifest=await response.json();
    if(manifest.schema!=='bentonville-stream/1' || !manifest.tiles?.length ||
       new Set(manifest.tiles.map(t=>t.id)).size!==manifest.tiles.length)throw Error('Invalid replica manifest');
    return new BentonvilleStream(manifest,base,options);
  }

  readonly manifest:Manifest;
  private readonly base:URL;
  private readonly options:Options;

  private constructor(manifest:Manifest,base:URL,options:Options){
    this.manifest=manifest;
    this.base=base;
    this.options=options;
    this.near=options.near??220;
    this.far=options.far??720;
    this.margin=options.margin??45;
    this.concurrency=options.concurrency??2;
    if(!Number.isFinite(this.near+this.far+this.margin) || this.near<0 || this.far<this.near ||
       this.margin<0 || !Number.isInteger(this.concurrency) || this.concurrency<1)throw Error('Invalid streaming options');
  }

  private async request(path:string,hash:string,signal?:AbortSignal,length?:number){
    const response=await (this.options.fetch??fetch)(new URL(path,this.base),{signal});
    if(!response.ok)throw Error(path+' returned '+response.status);
    const bytes=await response.arrayBuffer();
    if(length!==undefined && bytes.byteLength!==length)throw Error('Wrong length for '+path);
    if(globalThis.crypto?.subtle){
      const actual=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
      if(Array.from(actual,b=>b.toString(16).padStart(2,'0')).join('')!==hash)
        throw Error('Checksum mismatch for '+path);
    }
    return bytes;
  }

  /** Available separately so route planning does not require loading GLBs. */
  async readData(t:Tile,signal?:AbortSignal):Promise<Navigation>{
    const bytes=await this.request(t.data,t.sha256.data,signal,t.bytes.data);
    const data:Navigation=JSON.parse(new TextDecoder().decode(bytes));
    if(data.id!==t.id)throw Error('Wrong navigation tile '+t.id);
    return data;
  }

  private release(tile:Resident){
    for(const c of tile.colliders.values()){
      this.surfaces.delete(c.handle);
      this.options.world.removeCollider(c,false);
    }
    freeModel(tile.scene);
  }

  private async load(t:Tile,lod:Resident['lod'],signal:AbortSignal){
    const [bytes,data,collision]=await Promise.all([
      this.request(t[lod],t.sha256[lod],signal,t.bytes[lod]),
      lod==='near'?this.readData(t,signal):undefined,
      lod==='near'?this.request(t.collision,t.sha256.collision,signal,t.bytes.collision):undefined
    ]);
    if(signal.aborted)return;
    const meshes=collision?decodeCollision(collision,t.ranges):[];
    const {scene}=await this.gltf.parseAsync(bytes,'');
    if(signal.aborted){ freeModel(scene); return; }
    const current:Resident={lod,scene,data,colliders:new Map()};
    try{
      for(const [kind,{points,faces}] of meshes){
        const desc=RAPIER.ColliderDesc.trimesh(points,faces);
        const ground=kind==='terrain'||kind==='roads';
        desc.setFriction(ground ? .9 : .32);
        const c=this.options.world.createCollider(desc);
        if(ground)this.surfaces.add(c.handle);
        current.colliders.set(kind,c);
      }
      this.options.root.add(scene);
    }catch(err){ this.release(current); throw err; }
    const old=this.live.get(t.id);
    this.live.set(t.id,current);
    if(old)this.release(old);
  }

  private pump(){
    while(this.running<this.concurrency && this.queue.length){
      const work=this.queue.shift()!;
      if(work.controller.signal.aborted){ work.done(); continue; }
      this.running++;
      work.run().finally(()=>{this.running--;this.pump();});
    }
  }

  private schedule(t:Tile,lod:Resident['lod']){
    const controller=new AbortController();
    let done!:()=>void,fail!:(reason:unknown)=>void;
    const promise=new Promise<void>((resolve,reject)=>{ done=resolve; fail=reject; });
    const work:Work={id:t.id,lod,controller,promise,done,run:async()=>{
      try{ await this.load(t,lod,controller.signal); done(); }
      catch(err){
        if(controller.signal.aborted)done();
        else{ controller.abort(); fail(err); }
      }finally{
        if(this.pending.get(t.id)===work)this.pending.delete(t.id);
      }
    }};
    this.pending.set(t.id,work);
    this.queue.push(work);
    return work;
  }

  /** Latest focus wins. A superseded update resolves false. Retain old LOD through a failed swap. */
  async update(x:number,z:number){
    if(this.closed || !Number.isFinite(x+z))throw Error('Invalid stream update');
    const revision=++this.revision;
    const wants=new Map<string,Resident['lod']>();
    const ordered=this.manifest.tiles.map(t=>{
      const b=t.bounds;
      const d=Math.hypot(Math.max(0,b[0]-x,x-b[3]),Math.max(0,b[2]-z,z-b[5]));
      const old=this.live.get(t.id);
      if(d<=this.near+(old?.lod==='near'?this.margin:0))wants.set(t.id,'near');
      else if(d<=this.far+(old?this.margin:0))wants.set(t.id,'far');
      return {t,d};
    }).filter(({t})=>wants.has(t.id)).sort((a,b)=>a.d-b.d);
    for(const [id,work] of this.pending)if(wants.get(id)!==work.lod){
      this.pending.delete(id);
      work.controller.abort();
    }
    for(const [id,tile] of this.live)if(!wants.has(id)){
      this.live.delete(id);
      this.release(tile);
    }
    const jobs:Work[]=[];
    for(const {t} of ordered){
      const lod=wants.get(t.id)!;
      if(this.live.get(t.id)?.lod!==lod)jobs.push(this.pending.get(t.id)??this.schedule(t,lod));
    }
    this.pump();
    await Promise.all(jobs.map(w=>w.promise));
    return !this.closed && revision===this.revision && jobs.every(w=>!w.controller.signal.aborted);
  }

  /** Use after the host has refreshed its Rapier query world with world.step(). */
  groundAt(x:number,z:number,ceiling=200){
    if(this.closed || !Number.isFinite(x+z+ceiling))return;
    const ray=new RAPIER.Ray({x,y:ceiling,z},{x:0,y:-1,z:0});
    const hit=this.options.world.castRay(ray,500,false,undefined,undefined,undefined,undefined,this.supportsGround);
    return hit ? ceiling-hit.timeOfImpact : undefined;
  }

  /** Exterior interaction. Coordinates are the character's feet in world metres. */
  nearbyDoor([x,y,z]:XYZ,reach=3.5){
    if(!Number.isFinite(x+y+z+reach))return;
    let best:Door|undefined;
    for(const tile of this.live.values())if(tile.data)for(const door of tile.data.doors){
      const [a,h,b]=door.point,[nx,nz]=door.normal;
      if(Math.abs(y-h)>1.2 || (x-a)*nx+(z-b)*nz<0)continue;
      const distance=Math.hypot(x-a,z-b);
      if(distance<reach){best=door;reach=distance;}
    }
    return best;
  }

  /** Optional walking trigger. Host still owns interaction, interior physics and exit. */
  crossedDoor([x,y,z]:XYZ,[tx,ty,tz]:XYZ){
    if(!Number.isFinite(x+y+z+tx+ty+tz))return;
    let best:Door|undefined,first=Infinity;
    for(const tile of this.live.values())if(tile.data)for(const door of tile.data.doors){
      const [a,h,b]=door.point,[nx,nz]=door.normal;
      const approach=(x-tx)*nx+(z-tz)*nz;
      if(approach<=1e-8)continue;
      const t=((x-a)*nx+(z-b)*nz-door.trigger)/approach;
      if(t<0 || t>1 || t>=first || Math.abs(y+(ty-y)*t-h)>1.2)continue;
      const offset=(x-a+t*(tx-x))*nz-(z-b+t*(tz-z))*nx;
      if(Math.abs(offset)>Math.max(.14,door.width*.5-.095))continue;
      best=door;first=t;
    }
    return best;
  }

  waterAt(x:number,z:number,interior?:number){
    if(!Number.isFinite(x+z))return;
    for(const tile of this.live.values())if(tile.data)for(const w of tile.data.water){
      if(w.interior!==interior)continue;
      const hit=sampleWater(w,x,z);
      if(hit)return hit;
    }
  }

  dispose(){
    this.closed=true;
    for(const w of this.pending.values()){w.controller.abort();w.done();}
    this.pending.clear();
    this.queue.length=0;
    for(const tile of this.live.values())this.release(tile);
    this.live.clear();
  }
}
