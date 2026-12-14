import * as T from 'three';
import { envelope } from './rooms.js';

export function numberHomes(index, lots) {
  const homes = index.list.filter(s => s.type === 'clarendon'), numbered = new Map();
  for (const home of homes) {
    const [x,z] = envelope(home).start;
    const lot = lots.find(({ring}) => {
      let inside=false;
      for (let i=1;i<ring.length;i++) {
        const [a,b]=ring[i-1], [c,d]=ring[i];
        if ((b>z)!==(d>z) && x<a+(z-b)*(c-a)/(d-b)) inside=!inside;
      }
      return inside;
    });
    if (!lot || numbered.has(lot.lot)) throw Error('Ambiguous lot assignment');
    home.name = 'Clarendon Heights · Lot ' + lot.lot;
    home.lot = lot.lot;
    numbered.set(lot.lot,home);
  }
  return numbered;
}

export function district(cfg, camera, ground, entryIndex, enter, redraw) {
  const $ = id=>document.getElementById(id);
  const {boundary,lots}=cfg.plat;
  const homes=numberHomes(entryIndex,lots);
  const center=entryIndex.list.find(s=>s.type==='bcc_shell');
  const overlay=$('mapInk'), ctx=overlay.getContext('2d');
  let focus=null, show=false;
  const point = ([x,z])=>new T.Vector3(x,ground.terrain(x,z)+.25,z);
  const outer=boundary.map(point), outlines=lots.map(l=>l.ring.map(point));
  const labels=lots.map(l=>point(l.label));
  $('lot').add(new Option('Enter a home…',''));
  for (const n of Array.from(homes.keys()).sort((a,b)=>a-b))
    $('lot').add(new Option('Lot ' + n,String(n)));
  $('lot').onchange=()=>{
    const home=homes.get(Number($('lot').value));
    $('lot').value=''; $('lot').blur();
    if (home) enter(home);
  };
  $('enterBcc').onclick=()=>enter(center);
  $('lots').onclick=()=>{
    show=!show;
    $('lots').setAttribute('aria-pressed',String(show));
    $('lots').textContent=show?'Hide lots':'Show lots';
    $('lots').classList.toggle('active',show);
    redraw();
  };
  function jump(site) {
    focus=site;
    $('plat').hidden=site.id!=='clarendon';
    $('center').hidden=site.id!=='bcc';
    $('record').hidden=!site.change;
    if (site.change) {
      const info=site.change;
      const [x,n]=info.local;
      site.mark=point([x,-n]);
      $('year').textContent=info.year===2027?'2027 · CITY ESTIMATE':'2026 · PROJECT RECORD';
      $('note').textContent=info.note;
      $('source').href=info.url;
    }
  }
  const scratch=new T.Vector3();
  function xy(v) {
    const p=scratch.copy(v).project(camera);
    if (p.z>1 || p.z< -1) return null;
    return [(1+p.x)*innerWidth/2,(1-p.y)*innerHeight/2];
  }
  function trace(path,color,width) {
    ctx.beginPath();
    let previous=false;
    for (const v of path) {
      const p=xy(v);
      if (p) previous?ctx.lineTo(...p):ctx.moveTo(...p);
      previous=!!p;
    }
    ctx.lineWidth=width;
    ctx.strokeStyle=color;
    ctx.stroke();
  }
  function draw(inside) {
    const plat = focus.id==='clarendon' && show;
    overlay.hidden = inside || !(plat || focus.change);
    if (overlay.hidden) return;
    const dpr=Math.min(devicePixelRatio,2);
    overlay.width=innerWidth*dpr;
    overlay.height=innerHeight*dpr;
    ctx.scale(dpr,dpr);
    if (plat) {
      for (const path of outlines) trace(path,'#fffff6ba',1.15);
      trace(outer,'#d2fe79',2.7);
    }
    const points=plat ? labels : [focus.mark];
    for (let i=0; i<points.length;i++) {
      const screen=xy(points[i]);
      if (!screen) continue;
      const [x,y]=screen;
      if (plat && (camera.position.y-points[i].y<14 || innerWidth<580 || camera.position.distanceTo(points[i])>680)) continue;
      ctx.beginPath();
      ctx.arc(x,y,plat?9:8,0,Math.PI*2);
      ctx.fillStyle=plat?'#14222cd9':'#d2fe79';
      ctx.fill();
      if (plat) {
        ctx.font='500 10px Plex, monospace';
        ctx.textAlign='center';
        ctx.textBaseline='middle';
        ctx.fillStyle='#fff';
        ctx.fillText(lots[i].lot,x,y+.5);
      } else {
        ctx.strokeStyle='#183023';ctx.lineWidth=2.5;ctx.stroke();
        ctx.beginPath();ctx.arc(x,y,16,0,Math.PI*2);
        ctx.strokeStyle='#d2fe79';ctx.lineWidth=2;ctx.stroke();
      }
    }
  }
  return {jump,draw,get focus(){return focus;}};
}
