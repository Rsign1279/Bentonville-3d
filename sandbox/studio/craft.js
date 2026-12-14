// Each active room owns one floor light map and one typographic atlas. Static
// surfaces are grouped by finish. People get a separate moving batch each.
import * as T from 'three';
function canvas(w,h){
 const c=document.createElement('canvas');c.width=w;c.height=h;return c.getContext('2d');
}
function texture(ctx){
 const tex=new T.CanvasTexture(ctx.canvas);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4;return tex;
}
function floorMap(s,quality){
 const size=quality?1024:512;
 const c=canvas(size,size),w=s.w,d=s.d;
 const type=s.floor,wood=type==='wood'||type==='court',carpet=type==='carpet';
 const gray=type==='concrete';
 const tones=wood?(type==='court'?['#deaf77','#ebc493','#e6bc8b','#e5b986']:['#b48a63','#c3976f','#cda478','#c49c76']):carpet?['#79878c','#738187','#7a888c','#788587']:gray?['#a9a8a2','#b6b1a8','#a9a59f']:['#d1cabb','#d4cdbe','#c9c4b6','#d7cfc4'];
 const du=wood?.174:gray?2.4:.61,dv=wood?1.58:du;
 let seed=s.seed;
 const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
 c.save();c.scale(size/w,size/d);
 c.fillStyle=wood?'#926844':'#878782';c.fillRect(0,0,w,d);
 for(let u=0;u<w;u+=du){
   for(let v=wood?-rand()*dv:0;v<d;v+=dv){
     c.fillStyle=tones[Math.floor(rand()*tones.length)];
     c.fillRect(u,v,du-(wood?.0015:.004),dv-.003);
     if(wood)for(let j=0;j<6;j++){
       c.fillStyle=rand()<.5?'#ffeed12d':'#66361712';
       c.fillRect(u+rand()*(du-.014),v+rand()*.67,.002+rand()*.012,rand()*.88);
     }
   }
 }
 c.restore();
 // Scattered light near the windows and contact shadows from the room solids.
 const grad=c.createLinearGradient(0,0,0,size);
 grad.addColorStop(0,'#3b23162b');grad.addColorStop(.4,'#e4c69603');grad.addColorStop(1,'#fff7dd59');
 c.fillStyle=grad;c.fillRect(0,0,size,size);
 const occlusion=canvas(size,size);
 const dark=(items,soft,opacity,stretch)=>{
   const shadow=occlusion;
   shadow.clearRect(0,0,size,size);
   shadow.save();shadow.scale(size/w,size/d);shadow.translate(w/2,d/2);
   shadow.fillStyle='#321e13';
   for(const {p:[x,y,z],w:a,h,d:b,r,mat} of items){
     if(y-h*.5>1.65||y+h*.5<.045||['floor','ceiling'].includes(mat)||Math.max(a,b)>Math.max(w,d)*1.1)continue;
     shadow.save();shadow.translate(x-y*stretch*.42,z-y*stretch);shadow.rotate(-r);
     shadow.fillRect(-a*.5,-b*.5,a,b);shadow.restore();
   }
   shadow.restore();c.save();c.globalAlpha=opacity;
   c.filter='blur('+Math.max(.6,size*soft/w)+'px)';c.drawImage(shadow.canvas,0,0);
   c.restore();
 };
 dark(s.items,.21,.33,.34);
 dark(s.items.filter(o=>o.p[1]-o.h*.5<.49),.075,.31,.12);
 dark(s.items.filter(o=>o.p[1]-o.h*.5<.08),.017,.46,.032);
 const im=c.getImageData(0,0,size,size);
 for(let i=0;i<im.data.length;i+=4){
   const delta=(rand()-.5)*(carpet?34:11);
   for(let j=0;j<3;j++)im.data[i+j]+=delta;
 }
 c.putImageData(im,0,0);
 const tex=texture(c);tex.userData.mimeType='image/jpeg';return tex;
}
function lettering(s){
 const labels=s.items.filter(o=>o.type==='sign'),slots=new Map();
 for(const o of labels){
   const key=JSON.stringify([o.text,o.color,o.fg]);
   if(!slots.has(key))slots.set(key,slots.size);
   o.slot=slots.get(key);
 }
 const cols=slots.size>14?4:2,rows=Math.max(1,Math.ceil(slots.size/cols));
 const cw=cols===4?384:512,ch=128;
 const c=canvas(cw*cols,ch*rows);
 for(const o of labels){
   const col=o.slot%cols,row=Math.floor(o.slot/cols),x=col*cw,y=row*ch;
   c.fillStyle=o.color;c.fillRect(x,y,cw,ch);
   const lines=String(o.text).split('\n');
   const ratio=o.w/o.h;
   c.font='bold 76px sans-serif';
   const natural=Math.max(1,...lines.map(t=>c.measureText(t).width));
   const size=Math.min(83/lines.length,76*ratio*112/natural);
   c.save();c.fillStyle=o.fg;c.textAlign='center';c.textBaseline='middle';
   c.translate(x+cw/2,y+ch/2);c.scale(size*cw/(76*ch*ratio),size/76);
   lines.forEach((t,i)=>c.fillText(t,0,3+(i-(lines.length-1)*.5)*93));
   c.restore();
   o.uv=[(x+3)/c.canvas.width,1-(y+ch-3)/c.canvas.height,(cw-6)/c.canvas.width,(ch-6)/c.canvas.height];
 }
 return texture(c);
}
const shapes=new Map(),up=new T.Vector3(0,1,0);
function shape(o,detail){
 const t=o.type==='sign'?'box':o.type==='rod'?'cyl':o.type;
 const n=detail?12:8,k=t+n;
 if(!shapes.has(k))shapes.set(k,t==='box'?new T.BoxGeometry():t==='ball'?new T.SphereGeometry(.5,n,detail?9:5):new T.CylinderGeometry(.5,.5,1,n));
 return shapes.get(k);
}
function batch(items,origin,s,exporting,detail){
 const xyz=[],normal=[],rgb=[],indices=[],uv=[],faces=[];
 const v=new T.Vector3(),dir=new T.Vector3(),rot=new T.Quaternion(),color=new T.Color();
 const side=new T.Vector3(.43,.82,.37).normalize();
 const yAxis=new T.Vector3(0,1,0);
 for(const o of items){
   const g=shape(o,detail),base=xyz.length/3;
   const lit=o.mat==='glow'||o.mat==='floor'||o.type==='sign';
   color.set(o.type==='sign'?'#ffffff':o.color);
   if(o.ends)rot.setFromUnitVectors(up,dir.fromArray(o.ends[1]).sub(v.fromArray(o.ends[0])).normalize());
   else rot.setFromAxisAngle(yAxis,o.r);
   const [px,py,pz]=o.p;
   for(let i=0;i<g.attributes.position.count;i++){
     v.fromBufferAttribute(g.attributes.position,i);
     v.set(v.x*o.w,v.y*o.h,v.z*o.d).applyQuaternion(rot);
     const x=v.x+px,y=v.y+py,z=v.z+pz;
     xyz.push(x-origin[0],y-origin[1],z-origin[2]);
     dir.fromBufferAttribute(g.attributes.normal,i);
     const front=dir.z>.97;
     dir.set(dir.x/o.w,dir.y/o.h,dir.z/o.d).normalize().applyQuaternion(rot);
     normal.push(dir.x,dir.y,dir.z);
     let u=g.attributes.uv.getX(i),a=g.attributes.uv.getY(i);
     if(o.mat==='floor'){u=x/s.w+.5;a=.5-z/s.d;}
     if(o.type==='sign'){
       const [b,c,w,h]=o.uv;u=b+(front?u:.004)*w;a=c+(front?a:.004)*h;
     }
     uv.push(u,a);
     let light=1;
     if(!exporting&&!lit){
       const near=Math.max(0,Math.min(1,y/.55));
       light=(.55+.25*dir.y+.46*Math.max(0,dir.dot(side))+.14*dir.z)*(.7+.30*near);
       if(o.mat==='wall')light=.63+.18*dir.x+.1*dir.z;
       if(o.mat==='ceiling')light=.66;
       if(o.mat==='glass')light+=.23;
     }
     rgb.push(color.r*light,color.g*light,color.b*light);
   }
   for(const i of g.index.array)indices.push(base+i);
   faces.push(g.index.count/3);
 }
 const g=new T.BufferGeometry();
 for(const [k,a,n] of [['position',xyz,3],['normal',normal,3],['uv',uv,2],['color',rgb,3]])
   g.setAttribute(k,new T.Float32BufferAttribute(a,n));
 g.setIndex(indices);g.computeBoundingSphere();
 return {g,faces};
}
function shader(mat,kind,s){
 mat.onBeforeCompile=prog=>{
   prog.vertexShader='varying vec3 localP; varying vec3 localN;\n'+prog.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n localP = position;localN=normal;');
   prog.fragmentShader='varying vec3 localP; varying vec3 localN;\n'+prog.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
     vec3 p=localP, n=normalize(localN);
     float daylight=.5+p.z/${s.d.toFixed(4)};
     float edge=min(${(s.w/2).toFixed(4)}-abs(p.x),${(s.d/2).toFixed(4)}-abs(p.z));
     float h=${s.h.toFixed(4)}-p.y;
     float noise=fract(52.982*fract(dot(floor((p.xz+p.y*vec2(.39,.9))*174.),vec2(.06711056,.00583715))))-.5;
     vec3 tint=mix(vec3(1.04,.97,.90),vec3(1.,1.04,1.09),daylight);
     ${kind==='wall'?`
       float end=mix(${(s.w/2).toFixed(4)}-abs(p.x),${(s.d/2).toFixed(4)}-abs(p.z),abs(n.x));
       float pool=.5+.5*cos((p.x+p.z)*2.);
       diffuseColor.rgb *= (.62+.38*smoothstep(0.,.65,p.y))*(.72+.28*smoothstep(0.,.72,end))*(.91+.24*daylight+.17*pool*smoothstep(.1,2.,p.y)+.06*noise)*(.84+.16*smoothstep(0.,.29,h));
     `:kind==='wood'?`
       float grain = sin(p.y*137.+p.x*5.+p.z*18.+sin(p.z*7.+p.x*3.));
       diffuseColor.rgb *= .98+.10*grain+.08*noise;
     `:kind==='water'?`
       float wave=sin(p.x*20.+sin(p.z*3.))+sin(p.z*21.+p.x*5.);
       diffuseColor.rgb *= 1.+.115*wave+.22*noise;
     `:kind==='ceiling'?`
       diffuseColor.rgb *= .83+.22*smoothstep(.0,1.2,edge)+.04*noise;
     `:kind==='floor'?`
       diffuseColor.rgb *= .71+.29*smoothstep(0.,.36,edge);
     `:`diffuseColor.rgb *= .98+.075*noise;`}
     diffuseColor.rgb*=tint;
   `);
 };
 mat.customProgramCacheKey=()=>kind+' '+[s.w,s.d,s.h].join('/');
}
export function craft(s,{exporting=false,detail=true}={}){
 const root=new T.Group(),actors=[],joints=[],bins=new Map(),materials=new Map();
 const floor=floorMap(s,exporting||detail),signs=lettering(s);
 for(const item of s.items){
   const k=item.actor>=0?'visitor'+item.actor+(!exporting&&item.joint?item.joint.key:''):item.type==='sign'?'Lettering':item.mat;
   if(!bins.has(k))bins.set(k,[]);
   bins.get(k).push(item);
 }
 for(const [key,items] of bins){
   const actor=items[0].actor,kind=actor<0?key:'plain';
   const joint=!exporting&&items[0].joint;
   const origin=joint?joint.p:actor<0?[0,0,0]:s.actors[actor].p;
   const {g,faces}=batch(items,origin,s,exporting,detail);
   let material=materials.get(kind);
   if(!material){
     const param={name:kind==='glow'?'Luminous':kind,vertexColors:true};
     if(kind==='floor')param.map=floor;
     if(kind==='Lettering')param.map=signs;
     if(exporting){
       material=new T.MeshStandardMaterial({...param,roughness:({metal:.39,glass:.17,wood:.55,water:.16,floor:.56})[kind]||.81,metalness:kind==='metal'?.48:0});
       if(kind==='glow'){material.emissive.set('#fff1d8');material.emissiveIntensity=2.4;}
     }else{
       material=new T.MeshBasicMaterial(param);
       if(!['glow','Lettering'].includes(kind))shader(material,kind,s);
     }
     materials.set(kind,material);
   }
   const mesh=new T.Mesh(g,material);mesh.name=key;
   mesh.userData.solidFaces=faces;mesh.position.fromArray(origin);
   if(actor>=0){
     mesh.userData.activity=s.actors[actor].action;
     if(joint)joints.push({mesh,joint,actor});else actors.push(mesh);
   }
   root.add(mesh);
 }
 function illumination(night){
   for(const [kind,m] of materials){
     if(kind==='glow'||kind==='Lettering')continue;
     if(!night)m.color.setRGB(1,1,1);
     else if(kind==='ceiling')m.color.setRGB(.45,.43,.40);
     else m.color.setRGB(.77,.65,.56);
   }
 }
 function animate(t){
   for(const {mesh,joint,actor} of joints){
     const action=mesh.userData.activity,phase=actor*2.7+t*.0016;
     let axis=new T.Vector3(Math.cos(joint.yaw),0,-Math.sin(joint.yaw)),angle=0;
     if(joint.key==='head'){
       const reading=action==='read'||action==='type';
       mesh.quaternion.setFromAxisAngle(up,Math.sin(phase)*(reading?.068:.23));
       angle=(reading?.27:.025)+Math.sin(phase*1.63)*.046;
       mesh.quaternion.multiply(new T.Quaternion().setFromAxisAngle(axis,angle));
     }else{
       if(action==='wave'){
         axis.set(Math.sin(joint.yaw),0,Math.cos(joint.yaw));
         angle=Math.sin(phase*3)*.31;
       }else if(action==='talk')angle=Math.sin(phase*1.9)*.16;
       else if(action==='type')angle=-.056*(1+Math.sin(phase*5+(joint.key==='left'?Math.PI:0)));
       else angle=Math.sin(phase)*.045;
       mesh.quaternion.setFromAxisAngle(axis,angle);
     }
   }
 }
 function dispose(){
   for(const o of root.children)o.geometry.dispose();
   for(const material of materials.values())material.dispose();
   floor.dispose();signs.dispose();
 }
 return {root,animate,illumination,dispose};
}
