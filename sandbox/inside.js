import * as T from 'three';
import { makeRoom } from './rooms.js';

// An architectural section through the existing solid. Reuse its outer boundary
// and underside of its roof. Shading and metre grid are display conventions.
export function interior(shell, ground, position, map) {
  const room = makeRoom(shell, ground);
  const r = shell.roof, floor = [], walls = [], wallData = [], ceiling = [];
  for (let i=0; i<r.length; i+=3) {
    floor.push(r[i],room.floor,r[i+2]);
    ceiling.push(r[i],r[i+1],r[i+2]);
  }
  for (const [x,z,p,q,ah,bh] of room.boundary) {
    const length = Math.hypot(p-x,q-z);
    const f = room.floor;
    walls.push(x,f,z, p,f,q, p,bh,q, x,f,z, p,bh,q, x,ah,z);
    wallData.push(0,ah-f, length,bh-f, length,0, 0,ah-f, length,0, 0,0);
  }
  const scene = new T.Scene();
  function surface(positions, kind, uv) {
    const g = new T.BufferGeometry();
    g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
    if (uv) g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
    const mat = new T.ShaderMaterial({
      side:T.DoubleSide, transparent:kind===1, depthWrite:true,
      uniforms:{base:{value:room.floor}, ghost:{value:1}},
      defines:{SURFACE:kind},
      vertexShader:`
        varying vec3 xyz;
        varying vec2 edge;
        void main(){
          xyz = position;
          edge = uv;
          gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.);
        }
      `,
      fragmentShader:`
        varying vec3 xyz;
        varying vec2 edge;
        uniform float base;
        uniform float ghost;
        float speck(vec2 p){
          vec3 s=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
          s+=dot(s,s.yzx+33.33);
          return fract((s.x+s.y)*s.z);
        }
        float seam(float v,float band){
          float w=max(fwidth(v),.0001);
          return (1.-smoothstep(band,band+w,abs(fract(v+.5)-.5)))*(1.-smoothstep(.08,.62,w));
        }
        void main(){
          float h=xyz.y-base, d=length(cameraPosition-xyz);
          vec3 light=vec3(.0);
          float alpha=1.;
          #if SURFACE==1
            float x=edge.x;
            float l=smoothstep(.0,.6,h);
            vec3 n=normalize(cross(dFdx(xyz),dFdy(xyz)));
            float k=.58+.4*abs(dot(n,normalize(vec3(.88,.0,-.6))));
            float wood=speck(floor(vec2(x*60.,h*.8)));
            light=mix(vec3(.48,.56,.55),vec3(.85,.88,.82),smoothstep(.2,3.,h))*k;
            float inset=smoothstep(.31,.36,h)*smoothstep(.26,.28,edge.y);
            float joint=seam(x/2.,.004);
            vec3 trim=vec3(.53,.32,.17)*(.85+wood*.12+.15*speck(vec2(floor(x*6.),1.))-.29*seam(x*6.,.01));
            light=mix(trim*k,light,inset);
            light=mix(light,vec3(.12,.18,.17),joint*.83*inset);
            light*=.62+.38*l;
            light+=vec3(.95,.78,.46)*exp(-abs(edge.y-.29)*8.)*.62;
            light+=vec3(.85,.72,.5)*exp(-abs(h-.32)*18.)*.46;
            alpha=1.-ghost*inset*.74*(1.-joint);
          #else
            vec2 cell=xyz.xz;
            float shade=.9+.055*sin(cell.x*.6+cell.y*.24)+.028*cos(cell.y*1.1);
            float joint=max(seam(cell.x,.002),seam(cell.y,.002));
            float noise=speck(floor(cell*94.))-.5;
            #if SURFACE==0
              light=mix(vec3(.49,.46,.41),vec3(.73,.71,.63),clamp(1.-exp(-d*.18),0.,1.));
              light*=shade+noise*.082-.26*joint+.038*speck(floor(cell));
            #else
              light=vec3(.83,.83,.78)*(.77*shade+.04*noise-.12*joint);
            #endif
          #endif
          gl_FragColor=vec4(mix(light,vec3(.68,.74,.75),smoothstep(25.,180.,d)*.64),alpha);
        }
      `,
    });
    const obj = new T.Mesh(g,mat);
    scene.add(obj);
    return obj;
  }
  surface(floor,0);
  surface(ceiling,2);
  const wall = surface(walls,1,wallData);
  const updateMap = drawPlan(shell,room,position,map);
  function draw(renderer,camera,yaw,glass) {
    wall.material.uniforms.ghost.value=glass ? 1 : 0;
    renderer.autoClear=false;
    if (!glass) renderer.clear();
    renderer.clearDepth();
    renderer.render(scene,camera);
    renderer.autoClear=true;
    updateMap(yaw);
  }
  function dispose() {
    for (const obj of scene.children) {obj.material.dispose();obj.geometry.dispose();}
  }
  return {...room,draw,dispose};
}

export function drawPlan(shell, room, position, map) {
  const r = shell.roof;
  const ctx = map.getContext('2d');
  const scale = 258/Math.max(shell.x1-shell.x0,shell.z1-shell.z0);
  const px = x => 151+(x-(shell.x1+shell.x0)/2)*scale;
  const pz = z => 151+(z-(shell.z1+shell.z0)/2)*scale;
  const plan = new Path2D();
  if (shell.rings) {
    for (const ring of shell.rings) {
      plan.moveTo(px(ring[0][0]),pz(ring[0][1]));
      for (const [x,z] of ring.slice(1)) plan.lineTo(px(x),pz(z));
      plan.closePath();
    }
  } else for (let i=0; i<r.length; i+=9) {
    plan.moveTo(px(r[i]),pz(r[i+2]));
    plan.lineTo(px(r[i+3]),pz(r[i+5]));
    plan.lineTo(px(r[i+6]),pz(r[i+8])); plan.closePath();
  }
  return function update(yaw) {
    ctx.clearRect(0,0,302,302);
    ctx.fillStyle='#e3eedd30'; ctx.fill(plan);
    ctx.strokeStyle='#edeedb'; ctx.lineWidth=2.6;
    ctx.beginPath();
    for (const [x,z,p,q] of room.boundary) {ctx.moveTo(px(x),pz(z));ctx.lineTo(px(p),pz(q));}
    ctx.stroke();
    ctx.save();ctx.translate(px(position.x),pz(position.z));ctx.rotate(yaw);
    ctx.beginPath();ctx.moveTo(0,-18);ctx.lineTo(11,11);ctx.lineTo(0,6);ctx.lineTo(-11,11);
    ctx.closePath();ctx.fillStyle='#d2fe79';ctx.strokeStyle='#152016';ctx.stroke();ctx.fill();ctx.restore();
  }
}
