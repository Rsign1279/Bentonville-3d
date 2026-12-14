// Original Ozark crown studies. Tree transforms come exclusively from the
// city canopy inventory. Species and individual foliage are interpretations.
import * as T from 'three';

const TAU = 2 * Math.PI;
const aspect = 3.4; // crown height divided by radius, as in forest.js
const V = (x=0,y=0,z=0) => new T.Vector3(x,y,z);
const radial = (a,r,h=0) => V(r*Math.cos(a),h,r*Math.sin(a));
const randomSequence = n => () => (n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296;
const species = ['White oak', 'Red maple', 'Flowering dogwood', 'Shortleaf pine'];
const crownNames = ['Broadleaf 1', 'Broadleaf 2', 'Broadleaf 3', 'Needleleaf'];
const tile = 256, width = tile*4, height = tile*2;
let atlas;

// Eight independent tiles. Draw the twigs first, then individually shaded
// lobed leaves, veins, bracts and paired needles in back-to-front order.
// This typed-array rasterizer works in a browser and in the offline exporter.
export function woodlandAtlas(){
  if(atlas)return atlas;
  const pixels=new Uint8Array(width*height*4);
  const rng=randomSequence(85487);
  const clamp = value => Math.max(0, Math.min(255, Math.round(value)));
  for(let cell=0;cell<8;cell++){
    const ox=cell%4*tile,oy=Math.floor(cell/4)*tile;
    function pixel(x,y,r,g,b,a=255){
      const i=((y+oy)*width+x+ox)*4;
      pixels[i]=clamp(r);pixels[i+1]=clamp(g);pixels[i+2]=clamp(b);pixels[i+3]=a;
    }
    for(let y=0;y<tile;y++)for(let x=0;x<tile;x++){
      if(cell===7){
        const wave=x+1.8*Math.sin(.065*y+.03*x)+.65*Math.sin(.33*y)+.45*Math.sin(.6*y+.09*x);
        const strip=Math.cos(wave*.54)*.59+Math.cos(wave*1.62)*.18+Math.cos(.37*wave+.08*y)*.27;
        const grain=92+31*strip+28*(rng()-.5)-36*Math.max(0,Math.cos(.26*wave)-.69);
        pixel(x,y,grain*1.09,grain*.9,grain*.72);
      }else pixel(x,y,98,130,58,0);
    }
    if(cell===7)continue;
    const pine=cell===3, kind=cell%4;
    // Clipped, oriented brush stamp. Each leaf is slightly folded about
    // the vein with a warmer upper rim, a shaded blade and an uneven edge.
    function paint(x,y,a,l,w,r,g,b,leaf=false){
      // Fold the longest outliers back at the edge of the spray, retaining
      // alpha gaps in the silhouette instead of a hard rectangular border.
      const edge=Math.abs(x-128);
      if(edge>73)x=128+Math.sign(x-128)*(73+34*Math.tanh((edge-73)/34));
      if(y>192)y=192+40*Math.tanh((y-192)/40);
      if(y<18)y=18+5*Math.tanh((y-18)/5);
      const dx=Math.sin(a),dy=Math.cos(a);
      const sx=x+dx*l*.5,sy=y+dy*l*.5;
      const rx=Math.abs(dx)*l*.5+Math.abs(dy)*w,ry=Math.abs(dy)*l*.5+Math.abs(dx)*w;
      const hi=Math.min(tile-5,Math.ceil(sy+ry)),right=Math.min(tile-5,Math.ceil(sx+rx));
      for(let v=Math.max(4,Math.floor(sy-ry));v<=hi;v++){
        for(let u=Math.max(4,Math.floor(sx-rx));u<=right;u++){
          const t=((u-x)*dx+(v-y)*dy)/l;
          if(t<0||t>1)continue;
          const h=((u-x)*dy-(v-y)*dx)/w;
          const shape=leaf&&!pine
            ? Math.sqrt(4*t*(1-t))*(kind===0?.88+.11*Math.cos(7*TAU*t):kind===1?.81+.19*Math.cos(3*TAU*t):1)
            : 1-.44*t;
          if(Math.abs(h)>shape)continue;
          const light=leaf ? .84+.28*t+.18*h+(Math.abs(h)<.1?.18:0) : .88+.15*h;
          pixel(u,v,light*r,light*g,light*b);
        }
      }
    }
    const buds=[];
    function shoot(x,y,a,l,w,rank){
      paint(x,y,a,l,w,102,79,51);
      for(let i=0;i<(rank===0?10:5);i++){
        const t=.16+i*(rank===0?.084:.16);
        const u=x+Math.sin(a)*l*t,v=y+Math.cos(a)*l*t;
        const turn=(i%2?1:-1)*(.6+rng()*.59);
        if(rank)shoot(u,v,a+turn,l*(.48+.2*rng()),w*.55,rank-1);
        if(rank===0||t>.62){
          for(let j=0;j<(pine?6:2);j++)buds.push({
            u,v,a:a+(j%2?-1:1)*(.1+rng()*(pine?.89:1.5)),k:rng(),
          });
        }
      }
      if(!pine)buds.push({u:x+Math.sin(a)*l,v:y+Math.cos(a)*l,a,k:rng()});
    }
    // A filled multi-stem silhouette with irregular side sprays.
    for(let i=0;i<6;i++){
      const a=(i-2.5)*.294+.12*(rng()-.5);
      const l=167-82*Math.abs(a)+rng()*32;
      shoot(127+rng()*5,5+12*rng(),a,l,2.6,2);
    }
    buds.sort((a,b)=>a.k-b.k);
    const palette=[[124,154,65],[140,163,59],[116,156,79],[74,116,72],
                   [99,139,60],[121,154,64],[109,152,78]][cell];
    for(const {u,v,a,k} of buds){
      const value=(.39+.42*v/tile+.45*k)*(.75+.41*rng()), amber=rng()-.5;
      const l=pine ? 7+11*rng() : 8+9*rng();
      const w=pine?.85:l*(kind===2?.29:kind===0?.32:.47);
      paint(u,v,a,l,w,value*palette[0]*(1+.29*amber),value*palette[1],
        value*palette[2]*(1-.37*amber),true);
    }
    if(cell===2){
      for(let j=0;j<17;j++){
        const {u,v}=buds[Math.floor(rng()*buds.length)];
        for(let n=0;n<4;n++)paint(u,v,1.57*n+j,6,3.3,226,222,185,true);
        paint(u,v-1,0,3,1.8,194,156,50);
      }
    }
  }
  atlas=new T.DataTexture(pixels,width,height,T.RGBAFormat);
  atlas.name='Ozark foliage and bark';
  atlas.colorSpace=T.SRGBColorSpace;
  atlas.generateMipmaps=true;
  atlas.magFilter=T.LinearFilter;
  atlas.minFilter=T.LinearMipmapLinearFilter;
  atlas.needsUpdate=true;
  return atlas;
}

function uv(cell,x,y){
  return [((cell%4)*tile+2+(tile-4)*x)/width, (Math.floor(cell/4)*tile+2+(tile-4)*y)/height];
}

const cache=new Map();
const upper = [
  [.075,.075,.085,.085,.87,.91,.94,.95,.95,.97,.97,.97,.96,.78,.77],
  [.075,.075,.085,.085,.84,.90,.95,.95,.95,.97,.97,.97,.96,.74,.68],
  [.075,.075,.085,.085,.84,.91,.92,.96,.96,.97,.97,.97,.94,.72,.64],
  [.078,.078,.95,.95,.95,.95,.95,.95,.94,.79,.79,.64,.52,.37,.21]
];
const bands=[-.09,.055,.11,.15,.19,.23,.27,.32,.38,.45,.55,.7,.8,.9,1.002];
// Preserve clearance against the swept-canopy collision rings across all
// LODs. Radius is measured in original crown units, height in peak units.
function radiusAt(h,type){
  let k=1;
  while(h>bands[k])k++;
  const f=(h-bands[k-1])/(bands[k]-bands[k-1]);
  return upper[type][k-1]*(1-f)+upper[type][k]*f;
}

function geometry(type,lod,includeTrunk=true){
  const key=type+'-'+lod+'-'+includeTrunk;
  if(cache.has(key))return cache.get(key);
  const near=lod==='near', mid=lod==='mid', pine=type===3;
  const positions=[],coords=[],colors=[],faces=[];
  const rng=randomSequence(7372+1087*type);
  function add(p,cell,u,v,shade){
    positions.push(p.x,p.y,p.z);
    coords.push(...uv(cell,u,v));
    const tint=Math.min(1,shade);
    colors.push(tint,tint,tint);
    return positions.length/3-1;
  }
  function limb(base,tip,r,t,n){
    const axis=tip.clone().sub(base);axis.y*=aspect;axis.normalize();
    const u=V(0,0,1).cross(axis).normalize(),v=axis.clone().cross(u);
    const start=positions.length/3;
    for(let j=0;j<n;j++){
      const a=TAU*j/n, normal=u.clone().multiplyScalar(Math.cos(a)).addScaledVector(v,Math.sin(a));
      const x=.03+.88*Math.abs(1-j/n*2),shade=.86+rng()*.4;
      normal.y/=aspect;
      add(base.clone().addScaledVector(normal,r),7,x,.04,shade*.8);
      add(tip.clone().addScaledVector(normal,t),7,x,.96,shade);
    }
    for(let j=0;j<n;j++){
      const a=start+j*2,b=start+(j+1)%n*2;
      faces.push(a,b,a+1,b,b+1,a+1);
      if(j>0&&j<n-1)faces.push(start,b,a,start+1,a+1,b+1);
    }
  }
  // Closed, shallow convex sprays. Texture coverage creates individual
  // negative spaces, while the two sloping faces catch different highlights.
  function spray(base,tip,r,roll,shade,cell=type,flare=.80){
    const axis=tip.clone().sub(base);axis.y*=aspect;axis.normalize();
    const right=V(0,0,1).cross(axis).normalize().applyAxisAngle(axis,roll);
    const normal=right.clone().cross(axis);
    right.y/=aspect;normal.y/=aspect;
    const center=base.clone().lerp(tip,.49);
    const points=[
      base.clone().addScaledVector(right,-r*flare),base.clone().addScaledVector(right,r*flare),
      tip.clone().addScaledVector(right,r),tip.clone().addScaledVector(right,-r),
      center.clone().addScaledVector(normal,r*.18),center.clone().addScaledVector(normal,-r*.18)
    ];
    // Apply one affine transform to each complete, closed spray. Verify
    // its radius at the endpoints and all band transitions on every edge.
    // Independent clamping per vertex could invert a thin folded face.
    const minY=pine?.126:.21;
    const offset=Math.max(0,minY-Math.min(...points.map(p=>p.y)));
    const scaleY=Math.min(1,(1-minY)/(Math.max(...points.map(p=>p.y))+offset-minY));
    for(const p of points)p.y=minY+(p.y+offset-minY)*scaleY;
    let scale=1;
    const constrain=(x,y,z)=>{scale=Math.min(scale,radiusAt(y,type)/Math.max(.001,Math.hypot(x,z)));};
    for(let i=0;i<points.length;i++){
      const p=points[i];constrain(p.x,p.y,p.z);
      for(let j=0;j<i;j++){
        const q=points[j];
        for(const h of bands){
          if((p.y-h)*(q.y-h)>=0)continue;
          const f=(h-p.y)/(q.y-p.y);
          constrain(p.x+f*(q.x-p.x),h,p.z+f*(q.z-p.z));
        }
      }
    }
    const start=positions.length/3;
    const tex=[[0,0],[1,0],[1,1],[0,1],[.5,.5],[.5,.5]];
    for(let i=0;i<points.length;i++){
      const [u,v]=tex[i],p=points[i];p.x*=scale;p.z*=scale;
      add(p,cell,u,v,shade*(.64+.55*v));
    }
    for(let j=0;j<4;j++){
      const a=start+j,b=start+(j+1)%4;
      faces.push(a,b,start+4,b,a,start+5);
    }
  }
  const foot=V(0,-.036,0),crotch=radial(type,.021,.261),apex=radial(type*2,.042,.927);
  if(includeTrunk){
    limb(foot,crotch,.067,.044,near?9:5);
    limb(crotch,apex,.046,.009,near?7:4);
  }
  if(!near&&!mid){
    for(let i=0;i<8;i++){
      const a=i*2.399963+type;
      if(pine){
        const start=radial(a,.25,.172+.04*rng());
        const tip=radial(a,.031,.78+.18*rng());
        spray(start,tip,.18,i*1.39,.74+rng()*.36,type,4.15);
      }else{
        const high=i>=4;
        const start=radial(a,.245,high?.496:.262+.066*rng());
        const tip=radial(a,high?.26:.50,high?.88+.052*rng():.60+.125*rng());
        spray(start,tip,high?.465:.652,i*1.29,(high?.85:.76)+rng()*.28,type===2?6:type,high?1.56:.81);
      }
    }
    spray(V(0,.55,0),V(.02,1,0),pine?.108:.39,1.4,1.18,type,1.36);
  }else if(pine){
    const levels=near?10:6,arms=near?7:5;
    for(let j=0;j<levels;j++){
      const t=j/levels,y=.285+.681*t;
      const inner=crotch.clone().lerp(apex,(y-.26)/.66);
      spray(inner,inner.clone().add(radial(j*2.4,.048,.128)),.32-.19*t,j*.95,.92,type,1.42);
      for(let i=0;i<arms;i++){
        const a=i/arms*TAU+j*2.4;
        const start=crotch.clone().lerp(apex,(y-.26)/.66);
        const tip=radial(a,(1-.88*t)*(.74+.22*rng()),y-(.114-.09*rng())*(1-t));
        if(near)limb(start,tip,.017,.004,3);
        const shoots=near?3:j===levels-1&&i>0?1:2;
        for(let k=0;k<shoots;k++){
          const dx=(k-1)*.067;
          const end=tip.clone().add(radial(a+1.57,dx,.038*k));
          spray(start,end,(.255-.135*t),k*1.17+j*.75,.73+t*.44+rng()*.19);
        }
      }
    }
    spray(apex.clone().lerp(crotch,.13),V(0,1.0,0),.15,1.6,1.22);
  }else{
    const spread=[[.52,.64,.56,.26],[.515,.59,.49,.18],[.66,.65,.53,.29]][type];
    const count=near?[5,6,5,3]:[3,4,3,2];
    const tiers=[[.368,.546,.691,.783],[.418,.57,.71,.801],[.369,.488,.63,.757]][type];
    for(let j=0;j<4;j++){
      for(let i=0;i<count[j];i++){
        const angle=TAU*(i+rng()*.26)/count[j]+j*2.4;
        const r=spread[j]*(.84+.20*rng()),h=tiers[j]+rng()*.045;
        const tip=radial(angle,r,h);
        const joint=crotch.clone().lerp(apex,Math.max(0,(h-.46)*1.53));
        const fork=radial(angle+.3,r*.51,h-.096);
        if(near){
          limb(joint,fork,.029,.018,5);limb(fork,tip,.02,.007,4);
        }else limb(joint,tip,.022,.007,3);
        const n=near?8:4;
        const alt=type+4;
        const exposed=.65+.114*j;
        for(let k=0;k<n;k++){
          const phase=angle+(k/n)*TAU;
          const p=tip.clone().add(radial(phase,.235,-.022+.086*rng()));
          const end=p.clone().add(radial(phase,.10,.025+.162*rng()));
          const origin=tip.clone().lerp(fork,k%3===0?.77:.42);
          if(near&&k%3===1)limb(origin,p,.009,.003,3);
          const cell=type===2?(k%4===0?type:alt):rng()>.52?type:alt;
          spray(origin,end,(near?.254:.334)*(.83+.29*rng()),phase+1.66*rng(),
            exposed*(.8+.46*rng()),cell,1.02+.24*Math.sin(phase));
        }
      }
    }
    for(let i=0;i<(near?9:3);i++){
      const angle=TAU*i*.38;
      spray(crotch.clone().lerp(apex,.55),radial(angle,.29,i===0?1:.946),.27,angle,1.19,type+4);
    }
  }
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
  g.setAttribute('uv',new T.Float32BufferAttribute(coords,2));
  g.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  g.setIndex(faces);
  g.computeVertexNormals();
  g.computeBoundingBox();g.computeBoundingSphere();
  g.boundingBox.expandByVector(V(.007,0,.007));g.boundingSphere.radius+=.007;
  g.name=species[type]+' '+lod;
  cache.set(key,g);
  return g;
}

function standMaterial(){
  return new T.MeshStandardMaterial({
    name:'Ozark bark and leaf sprays',map:woodlandAtlas(),roughness:.86,metalness:0,
    alphaTest:.28,vertexColors:true,shadowSide:T.FrontSide
  });
}

export function treeStudy(type=0,lod='near'){
  if(!Number.isInteger(type)||!species[type]||!['near','mid','far'].includes(lod))
    throw Error('Invalid tree type or level');
  const m=new T.Mesh(geometry(type,lod),standMaterial());
  m.name=species[type];
  m.castShadow=m.receiveShadow=true;
  return m;
}

// Original, unbatched GLTFLoader scene. Locate crown primitives only,
// replacing both primitives with a complete tree per registered transform.
export function treeStands(root,lod='mid'){
  const stands=new T.Group(),material=standMaterial();
  stands.name='Ozark woodland';
  root.traverse(obj=>{
    if(!obj.isInstancedMesh)return;
    const type=crownNames.indexOf(obj.material.name);
    if(type<0)return;
    const tree=new T.InstancedMesh(geometry(type,lod),material,obj.count);
    tree.name='Forest '+species[type];
    tree.userData={species:species[type],group:'woodland'};
    tree.castShadow=tree.receiveShadow=true;
    tree.instanceMatrix.array.set(obj.instanceMatrix.array.subarray(0,obj.count*16));
    // The source GLB stores translation + scale. Match the near crown's
    // stable world-space yaw from detailForest without changing either.
    const data=tree.instanceMatrix.array;
    for(let i=0;i<16*obj.count;i+=16){
      const phase=data[i+12]*19.167+data[i+14]*53.879;
      const c=Math.cos(phase),s=Math.sin(phase),x=data[i],z=data[i+10];
      data[i]=x*c;data[i+2]=-x*s;data[i+8]=z*s;data[i+10]=z*c;
    }
    tree.instanceMatrix.needsUpdate=true;
    stands.add(tree);
  });
  if(!stands.children.length)throw Error('No canopy instances in scene');
  return stands;
}

// Flex only visual foliage. Trunks, stem roots, contact envelopes and the
// tree heights all stay stationary. Waves are spatially coherent
// across tree, shrub and grass batches regardless of instance draw order.
function breeze(material,time,kind){
  const prior=material.onBeforeCompile,key=material.customProgramCacheKey();
  material.customProgramCacheKey=()=>key+'-breeze-'+kind;
  material.onBeforeCompile=(shader,renderer)=>{
    prior.call(material,shader,renderer);
    shader.uniforms.woodlandTime=time;
    shader.vertexShader='uniform float woodlandTime;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      #ifdef USE_INSTANCING
        vec3 anchor=instanceMatrix[3].xyz;
        float phase=dot(anchor.xz,vec2(.38,.217));
        float gust=sin(1.34*woodlandTime+phase)*.62+sin(2.42*woodlandTime-phase*.72+position.y*2.0)*.38;
        float flutter=sin(4.17*woodlandTime+phase*1.4+position.z*6.0+position.x*8.0);
        float flex=${kind==='tree'?'smoothstep(.27,.85,position.y)*(1.0-step(.75,uv.x)*step(.5,uv.y))*.006':kind==='grass'?'smoothstep(-.01,.42,position.y)*.078':'smoothstep(.12,1.44,position.y)*(1.0-step(.75,uv.x)*step(.5,uv.y))*.032'};
        vec3 sway=vec3(.9,0.,.42)*(gust*.81+flutter*.19)*flex;
        // Compensate for per-instance yaw so neighboring sprays bend together.
        vec3 basis=normalize(instanceMatrix[0].xyz);
        transformed.x+=dot(sway,basis);
        transformed.z+=dot(sway,normalize(instanceMatrix[2].xyz));
      #endif
    `);
  };
}

export function woodland(root){
  const dynamic=[],clock={value:0};
  const active=standMaterial();
  breeze(active,clock,'tree');
  const distant=standMaterial();
  const tips=new Map();
  root.traverse(m=>{
    if(!m.isInstancedMesh)return;
    const family=crownNames.indexOf(m.material.name);
    if(family>=0){
      // The paired coarse trunk stays untouched in the distant cells.
      m.geometry=geometry(family,'far',false);
      m.material=distant;
      return;
    }
    const match=/^(Near|Mid) canopy ([1-4])$/.exec(m.name);
    if(match){
      dynamic.push({m,type:Number(match[2])-1,near:match[1]==='Near'});
      m.material=active;
      return;
    }
    const label=m.userData.habitatLabel;
    if(!label || label==='Shore stone')return;
    const kind=label==='Woodland shrub'?'shrub':'grass';
    if(!tips.has(kind)){
      const mat=kind==='shrub'?standMaterial():m.material.clone();
      breeze(mat,clock,kind);
      tips.set(kind,mat);
    }
    if(kind==='shrub'){
      const fine=m.geometry.index.count/3>500;
      m.geometry=geometry(2,fine?'mid':'far').clone().scale(.84,1.56,.84);
      m.geometry.name='Flowering understory';
    }
    m.material=tips.get(kind);
  });
  let previous='';
  return function updateWoodland(pos,t,preset='high'){
    const mode=String(preset).toLowerCase();
    clock.value=(t%10000000)*.001;
    if(previous===mode)return false;
    const low=mode==='low',middle=mode==='medium';
    for(const {m,type,near} of dynamic){
      const lod=low?(near?'mid':'far'):middle?'mid':near?'near':'mid';
      m.geometry=geometry(type,lod);
      m.castShadow=!low||near;
    }
    previous=mode;
    return true;
  };
}
