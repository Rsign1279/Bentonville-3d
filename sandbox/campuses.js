import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

async function inflate(data){
  const bytes=typeof data==='string'?Uint8Array.from(atob(data),c=>c.charCodeAt(0)):data;
  if(bytes[0]!==31||bytes[1]!==139)return bytes.buffer;
  const input=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(input).arrayBuffer();
}
export async function contactLayer(cfg){
  const buffer=await inflate(cfg.campuses.hulls);
  cfg.campuses.hulls=null;
  const contact=new T.Group();
  contact.userData.group='campus';
  let p=0;
  const material=new T.MeshBasicMaterial();
  for(const {triangles} of Object.values(cfg.campuses.art)){
    const [nv,ni]=new Uint32Array(buffer,p,2);p+=8;
    if(nv%3 || ni!==triangles*3)throw Error('Invalid landmark contact mesh');
    const geometry=new T.BufferGeometry();
    geometry.setAttribute('position',new T.BufferAttribute(new Float32Array(buffer,p,nv),3));p+=4*nv;
    geometry.setIndex(new T.BufferAttribute(new Uint32Array(buffer,p,ni),1));p+=4*ni;
    contact.add(new T.Mesh(geometry,material));
  }
  if(p!==buffer.byteLength)throw Error('Unexpected landmark contacts');
  return contact;
}

// The original site geometry stays in the long range city LOD. Load the nearest
// material batches inside 1.2 km, retaining the last two sites for return visits.
export function campusLayers(scene,cfg,refresh,problem){
  const {views,art}=cfg.campuses;
  const cache=new Map(),pending=new Map();
  let current='',level=0;
  function apply(root){
    root.traverse(m=>{
      if(!m.isMesh)return;
      const a=m.material,x=a.userData;
      if(x.glow>0){
        a.emissive.setRGB(1,.49,.135);
        a.emissiveIntensity=(.017+.89*level)*x.glow;
      }
    });
  }
  function dispose(root){
    scene.remove(root);
    const maps=new Set();
    root.traverse(m=>{
      if(!m.isMesh)return;
      m.geometry.dispose();
      const a=m.material;
      for(const k of ['map','normalMap'])if(a[k])maps.add(a[k]);
      a.dispose();
    });
    for(const m of maps){m.dispose();m.image?.close?.();}
  }
  async function load(key) {
    const rec=art[key];
    let data=cfg.campusData?.[key];
    if(!data){
      const r=await fetch(rec.file);
      if(!r.ok)throw Error(rec.file+' '+r.status);
      data=new Uint8Array(await r.arrayBuffer());
    }
    const {scene:root}=await new GLTFLoader().parseAsync(await inflate(data),'');
    let faces=0;
    root.traverse(m=>{
      if(!m.isMesh)return;
      m.castShadow=m.receiveShadow=true;
      const a=m.material;
      faces+=m.geometry.index.count/3;
      // Projecting opaque trim and glass first lets early depth reject
      // fragments of the underlying city shell. Preserve transparent ordering.
      m.renderOrder=a.userData.pattern==='glass'?-3:-2;
      if(a.map)a.map.anisotropy=2;
      a.shadowSide=T.FrontSide;
      m.geometry.computeBoundingSphere();
      if(a.userData.pattern==='glass'){
        a.customProgramCacheKey=()=> 'campus glass';
        a.onBeforeCompile=shader=>{
          shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
            vec3 sight = inverseTransformDirection(reflect(-normalize(vViewPosition),normal),viewMatrix);
            float glint=pow(1.0-abs(dot(normal,normalize(vViewPosition))),3.);
            float sky=smoothstep(-.10,.30,sight.y);
            vec3 env=mix(vec3(.022,.038,.033),vec3(.36,.51,.65),sky);
            outgoingLight+=env*(.095+.56*glint)/(1.+4.*totalEmissiveRadiance.r);
            #include <opaque_fragment>`);
        };
      }
    });
    if(faces!==rec.triangles)throw Error('Incomplete '+rec.title);
    root.name=rec.title;
    root.visible=key===current;
    scene.add(root);apply(root);
    cache.set(key,root);
    if(cache.size>2){
      for(const [old,obj] of cache)if(old!==current&&old!==key){
        dispose(obj);cache.delete(old);break;
      }
    }
    refresh();
  }
  function update(pos,dark){
    let key='',best=1200**2;
    for(const {site,target:[x,y,z]} of views){
      const dist=(x-pos.x)**2+(y+pos.z)**2+.2*(pos.y-z)**2;
      if(dist<best){key=site;best=dist;}
    }
    if(key!==current){
      current=key;
      for(const [name,root] of cache)root.visible=name===key;
      if(key&&!cache.has(key)&&!pending.has(key)){
        const request=load(key).catch(err=>{
          console.error(err);
          problem('Unable to load the '+art[key].title+' detail. Select it again to retry.');
        }).finally(()=>pending.delete(key));
        pending.set(key,request);
      }else if(cache.has(key)){
        const root=cache.get(key);cache.delete(key);cache.set(key,root);
      }
      refresh();
    }
    if(level!==dark){
      level=dark;
      for(const root of cache.values())apply(root);
    }
    return cache.has(current)?current:'';
  }
  function retry(key){
    if(current===key&&!cache.has(key)&&!pending.has(key))current='';
  }
  return {update,retry};
}
