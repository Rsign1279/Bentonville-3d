// The unsurveyed-height sites use their real plan boundaries and terrain.
// A display line marks the walk limit. These sites have no synthetic roof.
import * as T from 'three';
import { drawPlan } from './inside.js';

export function groundSites(records, ground, offset) {
  const sites = records.map(({id, rings, start, area}, index) => {
    let x0=Infinity, x1=-Infinity, z0=Infinity, z1=-Infinity;
    const boundary=[];
    for (const ring of rings) for (let i=1; i<ring.length; i++) {
      const [a,b]=ring[i-1], [c,d]=ring[i];
      x0=Math.min(x0,a); x1=Math.max(x1,a);
      z0=Math.min(z0,b); z1=Math.max(z1,b);
      boundary.push([a,b,c,d]);
    }
    function inside(x,z) {
      if (x<x0 || x>x1 || z<z0 || z>z1) return false;
      let hit=false;
      for (const [a,b,c,d] of boundary)
        if ((b>z)!==(d>z) && x<a+(z-b)*(c-a)/(d-b)) hit=!hit;
      return hit;
    }
    function distance(x,z) {
      let nearest=Infinity;
      for (const [a,b,c,d] of boundary) {
        const dx=c-a,dz=d-b;
        const t=Math.min(1,Math.max(0,((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz)));
        nearest=Math.min(nearest,Math.hypot(x-a-t*dx,z-b-t*dz));
      }
      return nearest;
    }
    const floor=ground(...start), margin=Math.min(.27,distance(...start)*.38);
    function allows(x,z) {
      return inside(x,z) && distance(x,z)>=margin && ground(x,z)!==null && !ground.blocked(x,z);
    }
    if (!allows(...start)) throw Error('Obstructed start at '+id);
    const number=offset+index+1;
    const name=id==='r8240824-north'?'Crystal Bridges · North wing':'Footprint '+number.toLocaleString('en-US');
    return {id:number, source:id, type:'survey', name, rings, start, boundary, area,
            x0,x1,z0,z1,inside,distance,allows,margin,floor,eye:1.68};
  });
  function nearest(x,z,limit) {
    let best=limit, found=null;
    for (const s of sites) {
      if (x<s.x0-best || x>s.x1+best || z<s.z0-best || z>s.z1+best) continue;
      const d=s.inside(x,z)?0:s.distance(x,z);
      if (d<best) {best=d;found=s;}
    }
    return found;
  }
  return {sites,nearest};
}

export function walkSite(site, ground, position, canvas, scene) {
  const points=[];
  for (const [a,b,c,d] of site.boundary) {
    const n=Math.ceil(Math.hypot(c-a,d-b)/.65);
    for (let i=0;i<n;i++) for(const k of [i,i+1]){
      const x=a+(c-a)*k/n,z=b+(d-b)*k/n;
      points.push(x,ground(x,z)+.05,z);
    }
  }
  const geom=new T.BufferGeometry();
  geom.setAttribute('position',new T.Float32BufferAttribute(points,3));
  const outline=new T.LineSegments(geom,new T.LineBasicMaterial({color:0xffcc70,depthWrite:false,toneMapped:false}));
  scene.add(outline);
  const map=drawPlan(site,site,position,canvas);
  return {...site,shell:site,draw:(_renderer,_camera,yaw)=>map(yaw),
    dispose(){scene.remove(outline);geom.dispose();outline.material.dispose();}};
}
