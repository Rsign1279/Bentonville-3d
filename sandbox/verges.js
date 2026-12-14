// Metre-scale exterior fittings. The city inventory is built from road and
// building geometry by scripts/verges.py. Only the power network and a few
// other fixtures have mapped coordinates. Garden designs are illustrative.
import * as T from 'three';

export const vergeKinds=['pole','tower','wire','hydrant','lid','lamp','marker','mail',
  'hedge','stucco','stone','gate','apron','porch','garage','brow','glow'];
const V=(...v)=>new T.Vector3(...v);
const tau=2*Math.PI;
const ranges=[104,146,190,246], budgets=[11500,28000,55000,94000];
const black=0x2d3334,iron=0x4b5354,steel=0x87918f,cream=0xe6d9c1,
  wood=0x89664b,glass=0x386170,leaf=0x365623,white=0xf2f2e7;

// Generate seamless normal and roughness detail in memory in both runtimes.
function grain(){
  const n=64, seed=new Uint8Array(n*n);
  let k=1701;
  for(let i=0;i<n*n;i++)seed[i]=(k=Math.imul(k,1664525)+1013904223)>>>24;
  function tex(name,fn){
    const data=new Uint8Array(n*n*4);
    for(let j=0;j<n*n;j++)data.set(fn(j),4*j);
    const t=new T.DataTexture(data,n,n);
    t.name=name;t.wrapS=t.wrapT=T.RepeatWrapping;t.generateMipmaps=true;
    t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;t.needsUpdate=true;
    return t;
  }
  const normalMap=tex('Fittings • aggregate relief',j=>{
    const x=(seed[j]-seed[(j+1)%(n*n)])*.24,y=(seed[j]-seed[(j+n)%(n*n)])*.24;
    return [128+x,128+y,128+Math.sqrt(127**2-x*x-y*y),255];
  });
  const roughnessMap=tex('Fittings • finish',j=>[255,172+.325*seed[j],255,255]);
  return {normalMap,roughnessMap};
}

// Merge the separate closed solids of each archetype. Baked linear colors
// and broad crevice shading let us instance one material per assembly.
function form(kind,fine){
  const vertices=[],normals=[],uv=[],rgb=[],faces=[];
  const two=[-1,1];
  function add(g,color,x,y,z,angle=0){
    if(angle.isQuaternion)g.applyQuaternion(angle);
    else if(angle)g.rotateZ(angle);
    g.translate(x,y,z);
    const base=vertices.length/3;
    const p=g.attributes.position,n=g.attributes.normal,t=g.attributes.uv;
    const c=new T.Color(color);
    for(let i=0;i<p.count;i++){
      const shade=.87+.105*n.getY(i)+.025*Math.sin(i*2.784)+Math.min(.09,p.getY(i)*.08);
      vertices.push(p.getX(i),p.getY(i),p.getZ(i));
      normals.push(n.getX(i),n.getY(i),n.getZ(i));
      uv.push(t.getX(i),t.getY(i));rgb.push(c.r*shade,c.g*shade,c.b*shade);
    }
    if(g.index)for(const i of g.index.array)faces.push(i+base);
    else for(let i=0;i<p.count;i++)faces.push(i+base);
    g.dispose();
  }
  const b=(c,x,y,z,w,h,d,a)=>add(new T.BoxGeometry(w,h,d),c,x,y,z,a);
  const r=(c,x,y,z,w,h,top=w,a=0,sides=fine?12:6)=>add(new T.CylinderGeometry(top,w,h,sides),c,x,y,z,a);
  function brace(c,x,y,z,u,v,w,t){
    const axis=V(u-x,v-y,w-z);
    b(c,(x+u)/2,(y+v)/2,(z+w)/2,t,axis.length(),t,
      new T.Quaternion().setFromUnitVectors(V(0,1,0),axis.normalize()));
  }
  if(kind==='pole'){
    r(wood,0,5.56,0,.195,12.07,.124);
    b(0x765639,0,11.22,0,.18,.18,2.63);
    for(const j of [-1,0,1])r(0x566d69,0,11.4,j,.08,.21,.071);
    if(fine){
      for(const j of two)brace(iron,0,10.5,0,0,11.17,j*.95,.047);
      r(steel,0,9.72,.4,.307,.82);r(0xb8b7ae,0,10.13,.4,.333,.055);
      b(iron,0,9.52,.18,.1,.19,.34);
      for(const y of [8.9,9.75,10.51])r(black,0,y,0,.152,.06);
    }
  }else if(kind==='tower'){
    for(const s of two)for(const t of two){
      brace(steel,1.51*s,-.4,1.51*t,.35*s,25.6,.35*t,.17);
      const n=fine?9:4;
      for(let j=0;j<n;j++){
        const y=j*25/n,h=(j+1)*25/n,a=1.5-1.15*j/n,c=1.5-1.15*(j+1)/n;
        brace(steel,s*a,y,t*a,s*c,h,-t*c,.09);
        brace(steel,s*a,y,t*a,-s*c,h,t*c,.09);
      }
    }
    for(const y of [20,23,25.44]){
      b(iron,0,y,0,.38,.23,6);
      for(const s of two)brace(steel,0,y-1.2,0,0,y,s*2.92,.15);
    }
  }else if(kind==='wire'){
    // Unit catenary approximation. The X scale is the measured slanted
    // span and the Y scale controls sag independently.
    const n=fine?16:8;
    for(const t of [-1,0,1])for(let j=0;j<n;j++){
      // Generate in metres before normalization to avoid scaled end caps.
      const x=j/n,y=(j+1)/n;
      brace(0x262527,(x-.5)*60,4*x*(x-1),t,(y-.5)*60,4*y*(y-1),t,.034);
    }
  }else if(kind==='hydrant'){
    r(0xb33a21,0,.33,0,.165,.89,.154);
    for(const y of [.19,.72])r(0xf3ae2d,0,y,0,.19,.066);
    r(0xfbc340,0,.825,0,.18,.16,.075);r(iron,0,.927,0,.05,.052);
    r(0xcd4524,0,.52,0,.075,.55,.075,Math.PI/2);
    for(const i of two){
      r(0xf5b73e,.265*i,.52,0,.106,.108,.106,Math.PI/2);
      if(fine)r(iron,.337*i,.52,0,.038,.06,.038,Math.PI/2);
    }
    if(fine)for(let i=0;i<8;i++)r(iron,.17*Math.cos(i*tau/8),.761,.17*Math.sin(i*tau/8),.017,.035);
  }else if(kind==='lid'){
    r(black,0,-.02,0,.396,.049,.396,0,fine?32:14);
    r(0x6b6055,0,.004,0,.34,.012,.34,0,fine?32:14);
    for(let j=-4;j<=4;j++)b(iron,0,.011,j*.065,Math.sqrt(.40-(j*.13)**2),.008,.022);
    if(fine)for(const s of two)r(black,s*.226,.013,.031,.037,.01);
  }else if(kind==='lamp'){
    r(iron,0,3.87,0,.124,8.45,.065);
    r(black,0,.25,0,.217,.7,.15);
    brace(iron,0,7.78,0,0,8.4,1.19,.081);
    brace(iron,0,8.395,1.16,0,8.405,1.82,.08);
    b(steel,0,8.38,1.88,.43,.171,.96);
    if(fine){
      brace(iron,0,7.26,0,0,8.27,.95,.045);
      for(const y of [.6,7.8])r(steel,0,y,0,.141,.076);
      b(black,0,8.318,1.88,.44,.073,.95);
    }
  }else if(kind==='glow'){
    b(0xffefbd,0,8.26,1.88,.38,.078,.86);
  }else if(kind==='marker'){
    b(steel,0,.868,0,.077,2.2,.055);
    b(0xf5b52b,0,1.907,0,.57,.74,.087);
    for(const s of two)for(const t of two)b(black,0,1.907+s*.129,t*.045,.329,.123,.029,-s*.759);
  }else if(kind==='mail'){
    b(wood,0,.493,0,.116,1.46,.116);b(wood,0,1.011,.12,.128,.132,.59);
    if(fine)brace(wood,0,.724,.017,0,.965,.303,.066);
    b(0x25343e,0,1.175,.153,.254,.236,.56);
    b(steel,0,1.175,.435,.255,.245,.019);
    b(0xb33220,.145,1.33,.185,.036,.31,.027);
    b(0xd43f21,.146,1.47,.23,.032,.087,.105);
  }else if(kind==='hedge'){
    b(leaf,0,.339,0,.948,1.16,.64);
    const colors=[0x506a2e,0x617c32,0x385824,0x486826,0x63792d];
    const n=fine?27:8;
    for(let i=0;i<n;i++){
      const h=i<8?.817:.42+.251*Math.cos(13*i);
      const geo=new T.IcosahedronGeometry(1,fine&&i<8?1:0);
      geo.scale(.114,.331,i<8?.475:.203);
      add(geo,colors[i%5],-.413+(i%8)*.118,h+.068*Math.sin(i*7),i<8?0:i%2?.319:-.319);
    }
  }else if(kind==='stucco'||kind==='stone'||kind==='gate'){
    const stone=kind==='stone',gate=kind==='gate';
    const color=stone?0xa89a85:cream;
    if(!gate){
      b(color,0,.19,0,.97,1.19,.26);
      b(0xe0c9a7,0,.806,0,.98,.091,.32);
      if(stone&&fine)for(let i=0;i<4;i++)for(let j=0;j<8;j++){
        const palette=[0xae9d80,0xc3b298,0xc5b699,0x897b69];
        b(palette[(i*3+j*7)%4],-.409+j*.116,.082+i*.19,.12,.113,.181,.084);
      }
    }
    for(const s of two){
      b(color,.46*s,.521,0,.08,1.69,.384);
      b(0xdac8ac,.46*s,1.394,0,.095,.103,.45);
    }
    for(const y of [gate?.2:.925,1.17])b(black,0,y,0,.936,.056,.054);
    for(let i=0;i<13;i++)b(black,(i-6)*.064,gate?.714:1.031,0,.011,gate?1.17:.486,.039);
  }else if(kind==='apron'){
    b(0xbcb4a4,0,-.067,0,1,.134,1);
    for(const s of two)b(0x817c72,0,.001,s*.166,.996,.003,.003);
    b(0x928a7f,0,.0014,0,.006,.003,.999);
  }else if(kind==='porch'){
    b(0x524835,0,1.215,.069,2.405,2.56,.267);
    b(0x284e51,0,1.084,.196,1.015,2.13,.081);
    b(glass,0,1.729,.233,.712,.612,.044);
    b(cream,0,1.729,.258,.023,.615,.025);
    for(const s of two){
      b(cream,.579*s,1.126,.192,.103,2.31,.156);
      b(glass,.85*s,1.252,.217,.291,1.567,.039);
      b(cream,1.205*s,1.059,1.215,.151,2.88,.154);
      b(0xba9873,1.205*s,.266,1.215,.282,1.11,.307);
      b(cream,1.205*s,.862,1.215,.301,.097,.327);
      b(0x504948,.727*s,2.66,.698,1.562,.147,1.769,-s*.274);
      b(cream,.728*s,2.611,1.563,1.56,.109,.101,-s*.274);
    }
    b(cream,0,2.377,1.209,2.813,.198,.204);
    if(fine){
      b(0xb19042,.376,1.079,.261,.069,.105,.074);
      for(const s of two)brace(cream,1.205*s,1.914,1.216,.842*s,2.305,1.216,.081);
      for(const y of [.433,1.039])for(const s of two)b(0x326164,.221*s,y,.226,.368,.495,.048);
    }
  }else if(kind==='garage'){
    b(0xb6a997,0,1.158,.071,3.292,2.59,.294);
    for(let i=0;i<5;i++)b(0xd4cdbb,0,.263+i*.457,.222,3.009,.432,.066);
    for(let j=0;j<4;j++){
      const x=(j-1.5)*.738;
      b(glass,x,2.089,.251,.59,.251,.046);
      if(fine)for(let i=0;i<4;i++)b(0xc5bca7,x,.262+i*.458,.251,.613,.269,.039);
    }
    b(iron,0,2.419,.207,3.308,.097,.245);
  }else if(kind==='brow'){
    b(0x4c4946,0,-.087,.117,1.006,.169,.464);
    b(0xb9af9e,0,-.176,.312,1.009,.105,.169);
    b(0x827a6c,0,-.235,.319,1.008,.044,.115);
  }else throw Error('Unknown fitting '+kind);
  const g=new T.BufferGeometry();
  for(const [name,data,n] of [['position',vertices,3],['normal',normals,3],['uv',uv,2],['color',rgb,3]])
    g.setAttribute(name,new T.Float32BufferAttribute(data,n));
  g.setIndex(faces);
  if(kind==='wire')g.scale(1/60,1,1);
  g.computeBoundingSphere();
  return g;
}

const unit=96;
const cell=x=>Math.floor(x/unit);
const bin=(i,j)=>i*65536+j;

function layout(encoded,ground){
  const data=Uint8Array.from(atob(encoded),x=>x.charCodeAt(0)), view=new DataView(data.buffer);
  if(data.length%16)throw Error('Incomplete verge record');
  const tiles=new Map(), sets=vergeKinds.map(()=>[]), base=ground.terrain||ground;
  function add(k,m,seed,r=0){
    const e=m.elements,x=e[12],y=e[13],z=e[14];
    const site={k,x,y,z,m,seed,r};
    sets[k].push(site);
    for(let i=cell(x-r);i<=cell(x+r);i++)for(let j=cell(z-r);j<=cell(z+r);j++){
      const id=bin(i,j);
      if(!tiles.has(id))tiles.set(id,[]);
      tiles.get(id).push(site);
    }
  }
  const i32=j=>view.getInt32(j,true)*.01,u16=j=>view.getUint16(j,true)*.01;
  for(let j=0;j<data.length;j+=16){
    const k=data[j],kind=vergeKinds[k],x=i32(j+1),z=-i32(j+5);
    const a=view.getInt16(j+9,true)*Math.PI/32767, w=u16(j+11),d=u16(j+13),flag=data[j+15];
    const c=Math.cos(a),s=Math.sin(a);
    const m=new T.Matrix4().makeRotationY(a);
    let y=base(x,z);
    if(!Number.isFinite(y))continue;
    if(kind==='wire'){
      const X=x+c*w,Z=z-s*w,H=base(X,Z);
      if(!Number.isFinite(H))continue;
      const start=y+(flag&1?25.5:11.5),end=H+(flag&2?25.5:11.5),dy=end-start;
      m.multiply(new T.Matrix4().makeRotationZ(Math.atan2(dy,w)));
      m.scale(V(Math.hypot(w,dy),Math.min(2.3,w*.024),1));
      add(k,m.setPosition((x+X)/2,(start+end)/2,(z+Z)/2),127,w/2);
      continue;
    }
    if(kind==='apron'||kind==='lid'){
      const lid=kind==='lid', f=lid?ground:base;
      const at=(i,j)=>f(x+c*i+s*j,z-s*i+c*j);
      const h=at(0,0),l=at(-.5*w,0),r=at(.5*w,0),u=at(0,-.5*d),v=at(0,.5*d);
      if(![h,l,r,u,v].every(Number.isFinite))continue;
      // Fit a tangent plane. Orthonormal columns preserve TRS export.
      const dx=(r-l)/w,dz=(v-u)/d;
      if(Math.abs(dx)>.32||Math.abs(dz)>.32)continue;
      const right=V(c,dx,-s).normalize(),along=V(s,dz,c);
      const up=along.clone().cross(right).normalize();
      along.crossVectors(right,up);
      m.makeBasis(right,up,along).scale(V(w*Math.hypot(1,dx),1,d*Math.hypot(1,dz)));
      y=h+(lid?.004:.052);
      if(!lid){
        let bad=Math.abs((u+v)/2-h)>.075;
        for(const i of [-w/2,w/2])for(const p of [-d/2,d/2]){
          const e=at(i,p);
          if(e===null||Math.abs(e-h-i*dx-p*dz)>.089)bad=true;
        }
        if(bad)continue;
      }
    }else if(kind==='brow'){
      y=d-100;
      m.scale(V(w,1,1));
    }else if(['hedge','gate','stucco','stone'].includes(kind)){
      m.scale(V(w,.91+.16*flag/250,1));
    }
    m.setPosition(x,y,z);
    add(k,m,flag);
    if(kind==='lamp')add(16,m,flag);
  }
  return {tiles,sets};
}

// Collision envelopes are independent of render LOD. Emit compact, merged
// boxes in world metres so Rapier indexes the exact crossed terrain tiles.
function envelopes(sets){
  const group=new T.Group(),box=new T.BoxGeometry(), v=V();
  group.name='Verge contacts';
  for(const [kind,parts] of Object.entries({
    pole:[[0,5.56,0,.34,12.1,.34],[0,11.26,0,.22,.27,2.63]],
    tower:[[0,12.7,0,1.85,26,1.85],[0,23,0,.39,5,6]],
    gate:[[0,.6,0,1,1.58,.29]],
    hydrant:[[0,.424,0,.395,1.06,.391]],
    marker:[[0,.835,0,.092,2.16,.072],[0,1.905,0,.571,.747,.104]],
    lamp:[[0,3.951,0,.215,8.39,.215],[0,8.251,1.21,.351,.304,2.32]],
    mail:[[0,.461,0,.148,1.43,.15],[0,1.17,.154,.293,.29,.58]],
    hedge:[[0,.451,0,.98,1.31,.766]],
    stucco:[[0,.476,0,1,1.61,.31]],
    stone:[[0,.476,0,1,1.61,.31]],
    porch:[[-1.205,1.12,1.215,.268,2.722,.28],[1.205,1.12,1.215,.268,2.722,.28],[0,2.61,.75,2.975,.398,1.771]]
  })){
    const rows=sets[vergeKinds.indexOf(kind)];
    if(!rows.length)continue;
    // Eight unique corners per closed box after welding by sign.
    const n=rows.length*parts.length,xyz=new Float32Array(n*24),idx=new Uint32Array(n*36);
    const corners=[];
    for(const i of box.index.array){
      v.fromBufferAttribute(box.attributes.position,i);
      corners.push((v.x>0?1:0)+(v.y>0?2:0)+(v.z>0?4:0));
    }
    let j=0;
    for(const site of rows)for(const [x,y,z,w,h,d] of parts){
      for(let i=0;i<8;i++){
        v.set(x+((i&1)-.5)*w,y+(((i>>1)&1)-.5)*h,z+((i>>2)-.5)*d);
        v.applyMatrix4(site.m).toArray(xyz,24*j+3*i);
      }
      for(let i=0;i<36;i++)idx[36*j+i]=8*j+corners[i];
      j++;
    }
    const geom=new T.BufferGeometry();
    geom.setAttribute('position',new T.BufferAttribute(xyz,3));geom.setIndex(new T.BufferAttribute(idx,1));
    const obj=new T.Mesh(geom,new T.MeshBasicMaterial());
    obj.material.name='Verge '+kind;
    obj.userData.group=['marker','lamp','hydrant','pole','mail'].includes(kind)?'streetscape':'structure';
    group.add(obj);
  }
  box.dispose();
  return group;
}

export function verges(cfg,ground){
  const {tiles,sets}=layout(cfg.verges,ground);
  const group=new T.Group(), detail=grain(), touched=new Set();
  group.name='Street and house details';
  const materials=vergeKinds.map(kind=>{
    const metal=['lid','marker','hydrant','lamp','gate','tower','wire'].includes(kind);
    const m=new T.MeshStandardMaterial({
      vertexColors:true,metalness:metal?.46:.024,roughness:metal?.68:.96,
      ...detail,normalScale:new T.Vector2(.37,.37),
    });
    m.name='Verge • '+kind;
    if(kind==='glow'){m.emissive.set(0xffdca1);m.emissiveIntensity=.06;}
    return m;
  });
  const forms=[false,true].map(fine=>vergeKinds.map(kind=>form(kind,fine)));
  function make(k,n,level){
    const obj=new T.InstancedMesh(forms[level][k],materials[k],n);
    obj.name='Verge • '+vergeKinds[k];obj.receiveShadow=true;obj.castShadow=k!==16&&k!==4&&k!==12;
    return obj;
  }
  const tint=new T.Color();
  function append(obj,site){
    const f=site.seed/250,t=.82+.26*f;
    obj.setMatrixAt(obj.count,site.m);
    // Fine finish differences within a general material family.
    tint.setRGB(t*(1.018-.034*f),t,t*(.91+.14*f));
    obj.setColorAt(obj.count++,tint);
  }
  const live=sets.map((rows,k)=>{
    const obj=make(k,Math.min(rows.length,Math.floor(budgets[3]*3/forms[0][k].index.count)),0);
    obj.count=0;obj.instanceMatrix.setUsage(T.DynamicDrawUsage);
    group.add(obj);
    return obj;
  });
  function full(){
    const result=new T.Group();
    result.name='Verge details • instanced';
    sets.forEach((rows,k)=>{
      if(!rows.length)return;
      const obj=make(k,rows.length,1);obj.count=0;
      for(const site of rows)append(obj,site);
      result.add(obj);
    });
    return result;
  }
  const stats={sites:sets.map(rows=>rows.length),calls:0,triangles:0,level:null};
  const last=V(Infinity,0,0);
  function update({x,y,z},quality=2,dark=0){
    materials[16].emissiveIntensity=.06+Math.max(0,Math.min(1,dark))*2.9;
    const q=typeof quality==='string'?['low','medium','high','ultra'].indexOf(quality.toLowerCase()):quality;
    const level=[0,1,2,3].includes(q)?q:2;
    if(stats.level===level&&Math.hypot(last.x-x,last.y-y,last.z-z)<8)return false;
    last.set(x,y,z);stats.level=level;
    const r=ranges[level],fine=level>=2?1:0, near=[];
    touched.clear();
    for(let i=cell(x-r);i<=cell(x+r);i++)for(let j=cell(z-r);j<=cell(z+r);j++){
      const rows=tiles.get(bin(i,j));
      if(!rows)continue;
      for(const site of rows){
        if(site.r&&touched.has(site))continue;
        if(site.r)touched.add(site);
        const distance=Math.hypot(x-site.x,y-site.y,z-site.z)-site.r;
        if(distance>r)continue;
        near.push({site,distance});
      }
    }
    near.sort((a,b)=>a.distance-b.distance);
    for(const obj of live)obj.count=0;
    let cost=0,calls=0;
    for(const {site} of near){
      const obj=live[site.k],geo=forms[fine][site.k],n=geo.index.count/3;
      if(cost+n>budgets[level]||obj.count>=obj.instanceMatrix.count)continue;
      if(!obj.count){obj.geometry=geo;calls++;}
      append(obj,site);
      cost+=n;
    }
    for(const obj of live){
      obj.visible=!!obj.count;
      if(!obj.visible)continue;
      obj.instanceMatrix.needsUpdate=true;obj.instanceColor.needsUpdate=true;
      obj.computeBoundingSphere();
    }
    stats.triangles=cost;stats.calls=calls;
    return true;
  }
  let contacts;
  return {group,stats,update,full,get contacts(){return contacts??=envelopes(sets);}};
}
