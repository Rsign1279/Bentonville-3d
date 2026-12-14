import * as T from 'three';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {craft} from './studio/craft.js';
import {study,showcases} from './studio/plan.js';
import {types} from './studio/catalog.js';
const camera=new T.PerspectiveCamera(58,1.6,.04,125);
const renderer=new T.WebGLRenderer({preserveDrawingBuffer:true,antialias:true});
document.body.style='margin:0';
renderer.setSize(1200,750);
document.body.appendChild(renderer.domElement);
window.catalog=[...types,...types.slice(0,7).map(t=>'west-'+t)];
window.preview=async (slug,uses,layouts,generate)=>{
  const west=slug.startsWith('west-'),kind=slug.replace(/^west-/,'');
  const n=types.indexOf(kind);
  const id=west?17412:showcases[kind]||layouts.findIndex(row=>row.some(e=>e[0]===n && e[4]===1))+1;
  const s=study(kind,id,west,uses[id]||'Building '+id);
  const {w,h,d,title}=s;
  const meta={id,w,h,d,kind,title,camera:s.camera,solids:s.items.length,actors:s.actors.length,
    signs:s.items.filter(i=>i.type==='sign').length,collision:s.blocks};
  const [x,z,yaw,pitch,eye]=s.camera;
  camera.position.set(x,eye,z);camera.rotation.set(pitch,yaw,0,'YXZ');
  const scene=new T.Scene(),a=craft(s);
  scene.add(a.root);renderer.render(scene,camera);
  meta.draws=renderer.info.render.calls;
  meta.triangles=renderer.info.render.triangles;
  a.dispose();
  if(generate){
    const e=craft(s,{exporting:true});
    e.root.name=slug;e.root.userData={...meta,layout:'Illustrative',units:'metres'};
    const scene3d=new T.Scene();scene3d.name=slug;scene3d.add(e.root);
    const lens=camera.clone();lens.name='Entry';scene3d.add(lens);
    const binary=await new GLTFExporter().parseAsync(scene3d,{binary:true});
    const response=await fetch('/'+slug,{method:'POST',body:binary});
    if(!response.ok)throw Error('Write failed '+slug);
    e.dispose();
  }
  return meta;
};
