// Isolated visual check of the exported archive. No game data, sessions or saves.
import * as T from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import {BentonvilleStream} from './BentonvilleStream';

const select=document.querySelector('select')!;
const status=document.querySelector('output')!;

async function boot(){
  await RAPIER.init();
  const world=new RAPIER.World({x:0,y:-9.81,z:0});
  const scene=new T.Scene(),root=new T.Group();
  const renderer=new T.WebGLRenderer({antialias:true});
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.1;
  document.body.prepend(renderer.domElement);
  const sun=new T.DirectionalLight(0xffeed0,2);
  sun.position.set(.6,1,.38);
  scene.add(root,sun,new T.HemisphereLight(0xdcefff,0xc4b995,1.8));
  scene.background=new T.Color(0xbcd8ea);
  scene.fog=new T.Fog(scene.background,100,505);
  const camera=new T.PerspectiveCamera(61,1,.15,540);
  const stream=await BentonvilleStream.open(new URL('../../manifest.json',location.href),{
    root,world,near:130,far:550,margin:20
  });
  function draw(){
    renderer.setSize(innerWidth,innerHeight);
    camera.aspect=innerWidth/innerHeight;
    camera.updateProjectionMatrix();
    renderer.render(scene,camera);
  }
  async function show(){
    select.disabled=true;
    status.value='Streaming…';
    const s=stream.manifest.spawns[select.selectedIndex];
    const [x,z]=s.at;
    const start=performance.now();
    await stream.update(x,z);
    world.step();
    const y=stream.groundAt(x,z);
    if(y===undefined || Math.abs(y-s.y)>.02)throw Error('Missing ground at '+s.id);
    camera.position.set(x,y+1.75,z);
    camera.lookAt(x+20*Math.sin(s.yaw),y+1.25,z+20*Math.cos(s.yaw));
    draw();
    const near=[...stream.tiles.values()].filter(t=>t.lod==='near').length;
    const ms=Math.round(performance.now()-start);
    status.value=[near+' near',stream.tiles.size-near+' far',world.colliders.len()+' colliders',ms+' ms'].join(' · ');
    document.body.dataset.spawn=s.id;
    document.body.dataset.draws=String(renderer.info.render.calls);
    select.disabled=false;
  }
  for(const s of stream.manifest.spawns)select.add(new Option(s.id,s.id));
  select.onchange=()=>show().catch(fail);
  await show();
  window.addEventListener('resize',draw);
  window.addEventListener('pagehide',event=>{
    if(!event.persisted){ stream.dispose();world.free();renderer.dispose(); }
  });
}
function fail(e:unknown){
  status.value=String(e);
  document.body.dataset.error=String(e);
  console.error(e);
}
boot().catch(fail);
