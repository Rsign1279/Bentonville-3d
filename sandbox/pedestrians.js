// Original pedestrian geometry. Each walker is one indexed mesh with a
// small rigid articulation hierarchy, baked into vertices for GLB snapshots.
import * as T from 'three';

const TAU=2*Math.PI;
const skin=[0x75462e,0x995d3c,0xd39365,0xe7ae85,0xad7750,0xe3b592,0x633d30];
const jackets=[0xc56139,0x40727a,0xd7a943,0xf2e5ce,0x324a65,0x856094,0x404849,0x824648,0x92a488,0xbfc3bc];
const jeans=[0x293c54,0x506379,0x382e31,0xaa9273,0x38443c,0x252a35];
const hair=[0x231b18,0x422f27,0x6f4e36,0x1b1715,0xa48661,0x594438,0x927c69];

function choose(a,n){return a[(n>>>0)%a.length];}
function joint(parent){
  const o=new T.Object3D();
  parent?.add(o);
  return o;
}

// Sections give height, two elliptical radii and optional fore/aft and
// lateral offsets. The shared rings preserve highlights across seams.
export function sculpt(){
  const p=[],rgb=[],indices=[],parts=[];
  function solid(bone,tint,rings,n=8){
    const start=p.length/3,c=new T.Color(tint);
    let j=0;
    for(const [y,xr,zr,z=0,x=0] of rings){
      const base=p.length/3;
      for(let i=0;i<n;i++){
        const a=TAU*i/n;
        p.push(x+xr*Math.cos(a),y,z+zr*Math.sin(a));
        // Slight ambient occlusion at lower hems and overhangs.
        const k=j===0?.72:j===1?.94:1;
        rgb.push(k*c.r,k*c.g,k*c.b);
        const a0=base+i,b0=base+(i+1)%n;
        if(j>0)indices.push(a0-n,a0,b0,b0,b0-n,a0-n);
        if(i>0&&i<n-1){
          if(j===0)indices.push(base,a0,b0);
          if(j===rings.length-1)indices.push(base,b0,a0);
        }
      }
      j++;
    }
    parts.push({bone,start:start*3,end:p.length});
  }
  function finish(rig,material){
    const g=new T.BufferGeometry();
    g.setIndex(indices);
    const attr=new T.Float32BufferAttribute(p,3);
    const color=new T.Float32BufferAttribute(rgb,3);
    g.setAttribute('position',attr);
    g.setAttribute('color',color);
    const mesh=new T.Mesh(g,material);
    function pose(){
      rig.updateMatrixWorld(true);
      const out=attr.array;
      for(const {bone,start,end} of parts){
        const m=bone.matrixWorld.elements;
        for(let i=start;i<end;i+=3){
          const x=p[i],y=p[i+1],z=p[i+2];
          out[i]=m[0]*x+m[4]*y+m[8]*z+m[12];
          out[i+1]=m[1]*x+m[5]*y+m[9]*z+m[13];
          out[i+2]=m[2]*x+m[6]*y+m[10]*z+m[14];
        }
      }
      attr.needsUpdate=true;
      g.computeVertexNormals();
    }
    return {mesh,pose};
  }
  return {solid,finish};
}

export function pedestrian(seed,material){
  const body=joint(),chest=joint(body),head=joint(chest);
  const {solid,finish}=sculpt();
  const coat=choose(jackets,seed),pants=choose(jeans,seed>>>7);
  const face=choose(skin,seed>>>14),locks=choose(hair,seed>>>20);
  const brim=(seed>>>10)%5===0, bag=(seed>>>12)%4===1, short=seed%5<2;
  const width=.9+((seed>>>5)%7)*.032;
  const shoe=choose([0xe7e1d4,0x303237,0x4d3b37],seed>>>2);
  solid(body,pants,[[-.058,.129,.099],[.001,.16,.127],[.115,.153,.10]],10);
  solid(chest,coat,[
    [.041,.175,.126],[.065,.178,.13],[.17,.155,.108],
    [.325,.176,.123,-.011],[.443,.194,.112,-.009],[.498,.202,.093],
    [.544,.101,.075]],10);
  solid(chest,face,[[.49,.062,.061],[.61,.053,.049,-.009]]);
  solid(chest,0xece4d5,[[.531,.092,.073],[.55,.076,.065]]);
  if(bag){
    solid(chest,0x433832,[[.09,.119,.042,.155],[.115,.137,.084,.154],
      [.32,.142,.089,.155],[.459,.125,.061,.143],[.473,.103,.035,.14]]);
    solid(chest,0x665449,[[.123,.099,.036,.225],[.232,.106,.038,.232],[.248,.095,.023,.23]]);
  }
  head.position.set(0,.574,-.015);
  solid(head,face,[
    [-.003,.045,.048,-.048],[.038,.074,.071,-.027],[.105,.085,.093,-.013],
    [.17,.087,.089],[.209,.07,.075],[.228,.038,.049]],10);
  solid(head,locks,[[.133,.092,.092,.001],[.173,.098,.104],
    [.218,.091,.092],[.246,.056,.061]],10);
  if(brim){
    solid(head,pants,[[.146,.098,.112],[.207,.097,.101],[.25,.085,.083],
      [.262,.037,.059]],10);
    solid(head,pants,[[.146,.096,.078,-.097],[.155,.093,.076,-.098]],10);
  }else if(seed%3===1){
    solid(head,locks,[[.013,.056,.033,.068],[.086,.083,.052,.059],[.174,.09,.07,.043]]);
  }
  solid(head,face,[[.066,.014,.012,-.109],[.079,.016,.019,-.108],[.127,.007,.006,-.096]],6);
  solid(head,0x8c5646,[[.033,.017,.004,-.1],[.039,.019,.003,-.1]],6);
  const limbs=[];
  for(const side of [-1,1]){
    const u=joint(body),l=joint(u),foot=joint(l),a=joint(chest),b=joint(a);
    limbs.push({side,u,l,foot,a,b});
    u.position.set(.087*side,0,0);
    l.position.y=-.427;
    foot.position.y=-.417;
    a.position.set(.198*side,.448,0);
    b.position.y=-.29;
    solid(head,face,[[.058,.011,.011,.016,.082*side],[.107,.018,.019,.004,.082*side],
      [.119,.012,.011,.004,.081*side]],6);
    solid(head,0x362729,[[.102,.009,.003,-.099,.035*side],
      [.11,.01,.003,-.098,.035*side]],5);
    solid(u,pants,[[-.458,.062,.061],[-.408,.063,.069,-.006],[-.305,.067,.074],
      [-.14,.077,.096],[.029,.079,.108]],8);
    solid(l,pants,[[-.419,.056,.063],[-.395,.059,.063],[-.363,.051,.058],
      [-.192,.057,.066,.008],[-.118,.064,.071,.011],[.018,.061,.063]],8);
    solid(foot,shoe,[[-.071,.062,.141,-.058],[-.044,.061,.138,-.058],
      [-.02,.058,.107,-.026],[.018,.052,.065,.005]],8);
    solid(foot,0xdacdbd,[[-.083,.061,.141,-.059],[-.063,.064,.145,-.059]],8);
    solid(a,coat,[[short?-.189:-.31,.052,.057],[-.16,.057,.063],
      [-.098,.066,.07],[.007,.063,.067],[.034,.032,.042]],8);
    if(short)solid(a,face,[[-.311,.039,.044],[-.163,.046,.048]],7);
    solid(b,short?face:coat,[[-.243,.032,.035],[-.17,.035,.038],
      [-.069,.046,.054],[.018,.045,.044]],8);
    solid(b,face,[[-.351,.016,.018,-.028],[-.296,.031,.043,-.009],
      [-.267,.026,.04],[-.222,.027,.029]],7);
    if(bag)solid(chest,0x443b36,[[.183,.017,.02,-.069,.15*side],
      [.382,.022,.016,-.116,.119*side],[.483,.021,.022,-.075,.14*side],
      [.536,.017,.087,0,.138*side]]);
  }
  const {mesh,pose}=finish(body,material);
  const height=.925+.018*((seed>>>15)%9);
  mesh.scale.set(width,height,height);
  mesh.geometry.boundingSphere=new T.Sphere(new T.Vector3(0,.89,0),1.1);
  mesh.name='Pedestrian '+seed;
  mesh.castShadow=mesh.receiveShadow=true;
  function walk(phase,motion){
    // Alternating heel plants and bent-knee recovery. The ankle trajectory
    // drives a two-link solve, keeping the stance foot level on the pavement.
    const stride=Math.sin(phase)*motion;
    body.position.set(.03*stride,.914-.043*stride*stride,0);
    body.rotation.y=-stride*.096;
    chest.rotation.set(-.031,.22*stride,.031*stride);
    head.rotation.set(.008*Math.cos(2*phase),-.12*stride,.018*stride);
    for(const {side,u,l,foot,a,b} of limbs){
      const lift=Math.max(0,Math.cos(phase)*side)*motion;
      const d=.283*stride*side;
      const y=body.position.y-.083-.131*lift*lift;
      const bend=2*Math.acos(Math.min(1,Math.hypot(y,d)/.844));
      u.rotation.x=Math.atan2(d,y)+.5*bend;
      l.rotation.x=-bend;
      foot.rotation.x=-u.rotation.x+bend-.3*lift;
      a.rotation.set(-.337*stride*side-.09,0,.127*side);
      b.rotation.x=.27+.109*Math.max(0,-stride*side);
    }
    pose();
  }
  walk(0,0);
  return {mesh,walk,height};
}
