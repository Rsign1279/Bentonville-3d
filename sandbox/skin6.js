// Original procedural exteriors in local metres, east/up/south. The inferred
// shells use the actual plan, including concave boundaries and interior rings.
// Detail is optional. No door or window is a surveyed opening.
import * as T from 'three';

const clamp = (x, lo, hi) => Math.max(lo, Math.min(x, hi));
const f32 = Math.fround;
function hash(seed) {
  let a = Math.imul(seed ^ (seed >>> 16), 0x7feb352d);
  a = Math.imul(a ^ (a >>> 15), 0x846ca68b);
  return (a ^ (a >>> 16)) >>> 0;
}

function chart(ring) {
  // Align the pitch with the longer side of a footprint-aligned box.
  let u = 1, v = 0, longest = 0;
  for (let i = 1; i < ring.length; i++) {
    const dx = ring[i][0] - ring[i-1][0], dz = ring[i][1] - ring[i-1][1];
    const d = Math.hypot(dx, dz);
    if (d > longest) { u = dx / d; v = dz / d; longest = d; }
  }
  let lo = Infinity, hi = -Infinity, south = Infinity, north = -Infinity;
  for (const [x, z] of ring) {
    const a = x*u + z*v, b = z*u - x*v;
    lo = Math.min(lo, a); hi = Math.max(hi, a);
    south = Math.min(south, b); north = Math.max(north, b);
  }
  const x = ((lo+hi)*u - (south+north)*v)/2, z = ((lo+hi)*v + (south+north)*u)/2;
  if (hi-lo >= north-south) return {x,z,u,v,A:(hi-lo)/2,B:(north-south)/2};
  return {x,z,u:-v,v:u,A:(north-south)/2,B:(hi-lo)/2};
}

// Split a convex face, sharing the intersection between both sides. Snap at
// very close endpoints to avoid depositing thin slivers along the outline.
function split(poly, field, visit) {
  const left = [], right = [];
  const side = p => {
    const d = field(p);
    return Math.abs(d) < .0015 ? 0 : d;
  };
  let a = poly[poly.length-1], s = side(a);
  for (const b of poly) {
    const t = side(b);
    if (s*t < 0) {
      const f = s/(s-t);
      const p = [a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])];
      left.push(p); right.push(p);
    }
    if (t <= 0) left.push(b);
    if (t >= 0) right.push(b);
    a = b; s = t;
  }
  if (left.length > 2) visit(left,-1);
  if (right.length > 2 && right.some(p => side(p)>0)) visit(right,1);
}

// Output roof/base triangles in x,y,z triplets. Walls give the two eave
// endpoints in outer-ring order (outward = +dz,-dx). A projected copy of
// the split roof closes the foundation with exactly the same boundary.
export function roof6(site, simplify=false) {
  const {rings, top, roof:style} = site;
  // A GIS cut can insert intermediate collinear points so close to the
  // chord that quantizing the resulting sliver inverts it. In that case,
  // remove redundant samples within half a millimetre of their chord.
  function contour(ring) {
    const pts=ring.slice(0,-1);
    if (!simplify) return pts;
    for (let i=pts.length-1; i>=0 && pts.length>3; i--) {
      const [x,z]=pts[i], [a,b]=pts[(i+pts.length-1)%pts.length], [c,d]=pts[(i+1)%pts.length];
      const dx=c-a,dz=d-b, t=((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz);
      if (t>0 && t<1 && Math.hypot(x-a-t*dx,z-b-t*dz)<.0005) pts.splice(i,1);
    }
    return pts;
  }
  const points = [], loops = rings.map(r => contour(r).map(([x,z]) => {
    points.push([x,z]);
    return new T.Vector2(x,z);
  }));
  const faces = T.ShapeUtils.triangulateShape(loops[0],loops.slice(1));
  const {x,z,u,v,A,B} = chart(rings[0]);
  const along = p => (p[0]-x)*u+(p[1]-z)*v, across = p => (p[1]-z)*u-(p[0]-x)*v;
  const eave = style === 'flat' ? top : site.eave ??
    Math.min(top,Math.max(site.door[1]+2.76,top-Math.min(style==='shed'?1:2.7,
      Math.sqrt(site.area)*(style==='shed'?.084:.151))));
  const hip = style === 'hip', run = B*.91;
  const rise = p => style === 'flat' ? 1 : style === 'shed' ? .5+.5*across(p)/B :
    (hip ? Math.min(B-Math.abs(across(p)), (A-Math.abs(along(p)))*B/run) : B-Math.abs(across(p)))/B;
  const shoulder = p => Math.abs(across(p))<.0015 ? 0 : across(p)*run/B;
  const triangles = [], surface = new Map();
  let peak = 0;
  function vertex(p) {
    const a = f32(p[0]), b = f32(p[1]), key = a+','+b;
    if (!surface.has(key)) {
      for (const v of surface.values()) {
        if ((a-v.a)**2+(b-v.b)**2<.0013**2) return v;
      }
      const h = clamp(rise(p),0,1);
      peak = Math.max(peak,h);
      surface.set(key,{a,b,h,index:surface.size});
    }
    return surface.get(key);
  }
  function emit(poly) {
    const a = vertex(poly[0]);
    for (let j=2; j<poly.length; j++) {
      const b = vertex(poly[j-1]), c = vertex(poly[j]);
      if (a !== b && b !== c && a !== c) triangles.push([a,b,c]);
    }
  }
  for (const face of faces) {
    const poly = face.map(i=>points[i]);
    if (style !== 'gable' && !hip) emit(poly);
    else split(poly,across,(half,sign) => {
      if (!hip) return emit(half);
      // The end slopes are slightly steeper than the side slopes. A square
      // building retains a short ridge even with noisy survey corners.
      split(half,p=>along(p)-sign*shoulder(p)-(A-run),(part,end)=>{
        if (end>0) emit(part);
        else split(part,p=>-along(p)-sign*shoulder(p)-(A-run),emit);
      });
    });
  }
  for (const p of surface.values()) p.y = f32(eave+(top-eave)*p.h/(peak||1));
  const roof = [], base = [], edges = new Map();
  function edge(p,q) {
    const key = Math.min(p.index,q.index)*surface.size+Math.max(p.index,q.index);
    if (!edges.delete(key)) edges.set(key,[p.a,p.y,p.b,q.a,q.y,q.b]);
  }
  const y = f32(site.base);
  for (const [a,b,c] of triangles) {
    if ((c.b-a.b)*(b.a-a.a)<=(c.a-a.a)*(b.b-a.b)) {
      if (simplify) throw Error('Degenerate roof '+site.id);
      return roof6(site,true);
    }
    roof.push([a.a,a.y,a.b, c.a,c.y,c.b, b.a,b.y,b.b]);
    base.push([a.a,y,a.b, b.a,y,b.b, c.a,y,c.b]);
    edge(a,b); edge(b,c); edge(c,a);
  }
  return {roof,base,walls:[...edges.values()],eave};
}

export function collision6(sites) {
  const pos = [], index = [];
  for (const site of sites) {
    if (site.layer !== 'visits') continue;
    const {roof, base, walls} = roof6(site), vertices = new Map();
    function face(points) {
      for (let i=0; i<points.length; i+=3) {
        const x = points[i], y = points[i+1], z = points[i+2], key = x+','+y+','+z;
        if (!vertices.has(key)) {
          vertices.set(key,pos.length/3);
          pos.push(x,y,z);
        }
        index.push(vertices.get(key));
      }
    }
    for (const tri of roof) face(tri);
    for (const tri of base) face(tri);
    const low = f32(site.base);
    for (const [x,h,z,a,j,b] of walls) {
      face([x,low,z, x,h,z, a,j,b, x,low,z, a,j,b, a,low,b]);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3));
  g.setIndex(index);
  return g;
}

// Cool glass and dark shadow lines separate warm brick or painted clapboard
// from pale trim. Pick dimensions and paint independently per property.
const paint = {
  brick:[0xa2644a,0x99543e,0xba8763,0x865547,0x976250,0xcca98a,0xc07754],
  lap:[0xdedccf,0xb6b7a8,0x849595,0x879587,0xb3c2c4,0xcabc9e,0xd8c6ab,0x768591,0xb0ada8],
  panel:[0xbabbb9,0xb9b5ab,0x9fa9ae,0xacb9b6,0xd1cfc5],
  eave:[0xf6f2df,0xdedaca,0xc7c3b9,0xf1e9d8,0xe6e8e3],
  metal:[0x41413e,0x40494a,0x343f43,0x684d40],
  accent:[0x722e2a,0x1d4746,0x15465c,0x95432e,0x243a48,0x315444,0xb47436,0x425658],
  shingle:[0x584f47,0x474344,0x655e57,0x5f6063,0x4b535a,0x6c594f,0x3c4346],
  pane:[0x324652,0x404f54,0x3e565e,0x384754,0x47575b],
};
function palette(site) {
  const seed = hash(site.id);
  const shop = /^(cafe|shop|market|gallery|fitness)$/.test(site.kind);
  const utility = /^(garage|hangar|shed|workshop)$/.test(site.kind) || site.area < 31;
  const home = !utility && (site.kind==='home' || (site.kind==='generic' && site.area<370));
  const wall = utility ? 'panel' : home ? (seed%5<2?'brick':'lap') :
    shop || seed%3 ? 'brick':'panel';
  const pick = (group,k) => paint[group][hash(seed^k)%paint[group].length];
  return {
    seed,shop,home,utility,wall,
    surface:pick(wall,31),trim:pick(home?'eave':'metal',11), stone:pick('eave',27),
    dark:pick('metal',47),accent:pick('accent',119),glazing:pick('pane',55),
    roof:pick(site.roof==='flat'||utility?'panel':'shingle',83),
  };
}

const finishes = {
  brick:['Running bond brick',.85,0],
  lap:['Painted lap siding',.76,.01],
  panel:['Folded metal siding',.51,.22],
  shingle:['Roof shingles',.88,0],
  membrane:['Roof membrane',.82,.02],
  plinth:['Foundation',.91,0],
  trim:['Painted joinery',.66,.03],
  pane:['Window glass',.18,.32],
  pull:['Door hardware',.28,.45],
  hall:['Entrance recess',.84,0],
  fabric:['Awning canvas',.94,0],
};
const colors = new Map();
function rgb(hex) {
  if (!colors.has(hex)) colors.set(hex,new T.Color(hex));
  return colors.get(hex);
}

function materials(compact, decorate) {
  const mats = {};
  for (const [key,[name,roughness,metalness]] of Object.entries(finishes)) {
    const m = mats[key] = new T.MeshStandardMaterial({name,vertexColors:true,roughness,metalness});
    if (!compact) finishMap(key,m);
    if (key==='pane') {
      decorate?.(m);
      if (!compact) skyReflection(m);
    }
    if (key==='hall') vestibule(m);
  }
  return mats;
}

// Emit hard-edge indexed surfaces grouped by material. Keeping each material
// in one draw also makes vertex colour survive a regular glTF export.
function batches(mats) {
  const packets = new Map();
  function face(key,hex,xyz,uv,shell=false) {
    const slot = shell?'solid-'+key:key;
    let p = packets.get(slot);
    if (!p) {
      p = {pos:[],color:[],uv:[],index:[],shell,key};
      packets.set(slot,p);
    }
    const n = p.pos.length/3, c = rgb(hex);
    p.pos.push(...xyz);
    for (let i=0; i<xyz.length; i+=3) p.color.push(c.r,c.g,c.b);
    if (uv) p.uv.push(...uv);
    p.index.push(n,n+1,n+2);
    if (xyz.length===12) p.index.push(n,n+2,n+3);
  }
  function group(name) {
    const out = new T.Group();
    out.name=name;
    for (const {pos,color,uv,index,shell,key} of packets.values()) {
      const g = new T.BufferGeometry();
      g.setAttribute('position',new T.Float32BufferAttribute(pos,3));
      g.setAttribute('color',new T.Float32BufferAttribute(color,3));
      if (uv.length) g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
      g.setIndex(index);
      g.computeVertexNormals();
      const m = new T.Mesh(g,mats[key]);
      m.name=mats[key].name;
      m.userData={group:'skin6',shell};
      m.receiveShadow=true; m.castShadow=key!=='pane';
      out.add(m);
    }
    return out;
  }
  return {face,group};
}

function wallFace(out,style,x,z,a,b,low,highA,highB,shell) {
  // x,z -> a,b run back-to-front in the chart, as viewed from outside.
  const length = Math.hypot(a-x,b-z);
  const r = style.wall==='brick'?1.72:style.wall==='panel'?2.4:2.1;
  const s = style.wall==='brick'?1.28:style.wall==='panel'?2.4:1.6;
  out.face(style.wall,style.surface,
    [x,low,z,x,highA,z,a,highB,b,a,low,b],
    [length/r,low/s,length/r,highA/s,0,highB/s,0,low/s],shell);
}

function shell(out,site,style) {
  const {roof,base,walls} = roof6(site), {x,z,u,v} = chart(site.rings[0]);
  const material = site.roof==='flat' || style.utility ? 'membrane':'shingle';
  for (const tri of roof) {
    const uv = [];
    for (let i=0; i<9; i+=3) {
      const a = tri[i]-x, b = tri[i+2]-z;
      uv.push((a*u+b*v)/2.56,(a*v-b*u)/1.44);
    }
    out.face(material,style.roof,tri,uv,true);
  }
  for (const tri of base) out.face('plinth',0x82796c,tri,null,true);
  for (const [a,h,b,c,j,d] of walls) wallFace(out,style,a,b,c,d,f32(site.base),h,j,true);
}

// An outside view's +X points to the right, +Z points out of the facade.
function plane(out,x,y,z,nx,nz) {
  function point(s,h,d) { return [x+nz*s+nx*d,y+h,z-nx*s+nz*d]; }
  function front(key,color,c,h,w,height,d) {
    const a=c-w*.5, b=c+w*.5, lo=h-height*.5, hi=h+height*.5;
    out.face(key,color,[...point(a,lo,d),...point(b,lo,d),...point(b,hi,d),...point(a,hi,d)]);
  }
  return {point,front};
}

// Existing model trim depths, measured by the independent frontal ray sweep
// in check_skin6.mjs. Leave the entry trigger on the registered wall axis.
const reveals = {10:.33,16:.42,8574:.61,17339:.095,17412:.36,19367:.24};
export function doorOffset(site) {
  return site.layer==='clarendon' ? .095 : reveals[site.id] ?? 0;
}

function doorSize(site) {
  const i=site.edge, r=site.rings[0];
  const len=Math.hypot(r[i][0]-r[i+1][0],r[i][1]-r[i+1][1]);
  const slope=Math.abs(site.edgeY[i+1]-site.edgeY[i])/len;
  const clearance=site.doorTop-site.door[1]-slope*(site.width+.28)*.5;
  const hood=site.source.startsWith('microsoft') && clearance<2.19;
  const h=hood ? 2.04 : Math.min(site.width>1.3?2.28:2.1,clearance-.155);
  return {w:site.width,h,hood};
}

function doorPlane(out,s,p,lod) {
  const {w,h,hood}=doorSize(s), [x,y,z]=s.door,[nx,nz]=s.normal;
  const depth=doorOffset(s);
  const f=plane(out,x+nx*depth,y,z+nz*depth,nx,nz);
  // A small projected headhouse on under-height proxy roofs only. Extend
  // the rear behind the eave for a closed junction on all viewing sides.
  if (hood) {
    relief(out,f,'trim',p.trim,0,h*.5,w+.34,h+.35,.05,-.49,true);
    relief(out,f,'trim',p.dark,0,h+.212,w+.46,.099,.27,-.53,true);
  }
  if (depth && lod) {
    relief(out,f,'trim',p.dark,0,h*.5,w+.2,h+.16,.037,-depth-.012);
  }
  return {w,h,hood,f,depth};
}

function compactDoor(out,s,p) {
  const {w,h,f:{front}}=doorPlane(out,s,p,0);
  front('trim',p.stone,0,h*.5,w+.24,h+.24,.095);
  front('trim',p.accent,0,h*.5,w,h,.131);
}

function windows(site,style,ground,draw) {
  const {rings,edgeY,door,normal} = site, {home,shop,utility,seed} = style;
  const pitch = home ? 3.35+(seed%9)*.14 : utility ? 5.8 : shop ? 2.98 : 3.36;
  const ring = rings[0], spacing = home?3.06:3.43;
  let visible=0;
  for (let i=1; i<ring.length; i++) {
    const [a,b] = ring[i-1], dx = ring[i][0]-a, dz = ring[i][1]-b;
    const len = Math.hypot(dx,dz);
    if (len < 1.41) continue;
    const nx = dz/len, nz = -dx/len;
    const count = Math.max(1,Math.round(len/pitch));
    const w = Math.min(len/count-(home?.74:.45), home ? 1.05+.15*(seed%5) :
      shop ? 2.56 : utility ? 1.2 : 2.06);
    const grade = ground?.(a+dx*.5,b+dz*.5) ?? door[1];
    const base = Math.max(grade,door[1]-.98);
    for (let k=0; k<count; k++) {
      const t = (k+.5)/count, x = a+t*dx, z = b+t*dz;
      const floor = ground?.(x,z) ?? grade;
      const topAt = f => edgeY[i-1]+(edgeY[i]-edgeY[i-1])*f;
      const r = (w+.24)*.5/len;
      const top = Math.min(topAt(t-r),topAt(t+r))-.22;
      const facing = nx*normal[0]+nz*normal[1];
      const reserve = Math.hypot(x-door[0],z-door[2]) < w*.5+site.width*.5+.4;
      let sill = Math.max(base,floor)+(home?.78:shop?.36:utility?1.38:.69);
      for (let level=0; level<12 && sill+.7<=top; level++,sill+=spacing) {
        if (reserve && sill<door[1]+2.68) continue;
        const store = level===0 && shop && facing>.45;
        const h = Math.min(top-sill,store?2.18:home?1.27+.12*(seed%3):utility?.86:1.72);
        visible++;
        draw({x,y:sill+h*.5,z,nx,nz,w,h,store,facing,level,top,floor,edge:i-1});
        if (utility) break;
      }
    }
  }
  if (visible) return;
  // A shallow or narrow outbuilding may only fit a small fixed light.
  let best;
  for (let i=1;i<ring.length;i++) {
    const [a,b]=ring[i-1],[c,d]=ring[i],len=Math.hypot(c-a,d-b);
    const w=Math.min(.9,len-.37),x=(a+c)/2,z=(b+d)/2;
    if (w<.45 || Math.hypot(x-door[0],z-door[2])<w*.5+site.width*.5+.4) continue;
    const floor=ground?.(x,z)??door[1], top=Math.min(edgeY[i-1],edgeY[i])-.22;
    const h=Math.min(.53,top-floor-.35);
    if (h<.23 || (best && w*h<=best.w*best.h)) continue;
    best={x,y:top-h*.5,z,nx:(d-b)/len,nz:(a-c)/len,w,h,top,floor,edge:i-1,small:true};
  }
  if (best) draw(best);
}

export function skinTile6(sites, ground, options={}) {
  const {lod=2,compact=false,decorate} = options;
  const out = batches(options.mats ?? materials(compact,decorate));
  for (const site of sites) {
    const added = site.layer==='visits', style = palette(site);
    if (added && !options.detailOnly) shell(out,site,style);
    if (lod===0) continue;
    if (compact) compactDoor(out,site,style);
    else entrance(out,site,style,lod,options,ground);
    if (site.roof==='custom' || site.id===8574 || (compact && !added)) continue;
    if (!compact) clothe(out,site,style,lod);
    windows(site,style,ground,w=>{
      options.inspect?.(site,w);
      const f = plane(out,w.x,w.y,w.z,w.nx,w.nz);
      if (compact) f.front('pane',style.glazing,0,0,w.w,w.h,.06);
      else frame(out,style,w,f,lod);
    });
  }
  return out.group('Building exteriors');
}

// Four returns behind a facing strip. A reveal does not need a hidden back
// polygon. A hinged leaf uses a closed section because both sides are seen.
function relief(out,f,key,color,x,y,w,h,d,back,closed=false) {
  const a=x-w*.5,b=x+w*.5,lo=y-h*.5,hi=y+h*.5;
  const front = [f.point(a,lo,d),f.point(b,lo,d),f.point(b,hi,d),f.point(a,hi,d)];
  const rear = [f.point(a,lo,back),f.point(b,lo,back),f.point(b,hi,back),f.point(a,hi,back)];
  out.face(key,color,front.flat());
  for (let i=0; i<4; i++) {
    const j = (i+1)%4;
    out.face(key,color,[...rear[i],...rear[j],...front[j],...front[i]]);
  }
  if (closed) out.face(key,color,rear.reverse().flat());
}

function leaf(out,f,p,w,h,lod) {
  const color = p.home || p.utility || (p.shop && p.seed%2) ? p.accent : p.dark;
  relief(out,f,'trim',color,0,h*.5,w-.024,h-.024,.157,.095,true);
  const pane = p.home ? (p.seed%3===0?.31:.53) : p.utility ? .25 : p.shop && p.seed%3===0 ? .64:.78;
  const ph = pane*h, py=h*.91-ph*.5, pw=w*.74;
  f.front('trim',p.stone,0,py,pw+.044,ph+.046,.169);
  f.front('pane',p.glazing,0,py,pw,ph,.179);
  const pull = p.home ? 0xe9b776 : 0xe8e5d9;
  if (lod<2) {
    f.front('pull',pull,w*.412,h*.47,.068,.22,.181);
    return;
  }
  if (p.home || w>1.2) {
    f.front('trim',color,0,py,.035,ph+.02,.19);
    f.front('trim',color,0,py+ph*.16,pw+.02,.038,.191);
  }
  if (p.home) {
    // Shadow line and chamfer highlights on two raised panels.
    const py0 = py-ph*.5, height = py0*.71;
    for (const side of [-1,1]) {
      const x=w*.201*side;
      f.front('trim',0x262729,x,py0*.5,w*.34,height,.164);
      relief(out,f,'trim',color,x,py0*.5,w*.312,height-.033,.181,.162);
    }
    relief(out,f,'pull',0x564938,w*.404,h*.48,.072,.235,.185,.157);
    relief(out,f,'pull',pull,w*.404,h*.515,.05,.05,.209,.185);
    relief(out,f,'pull',pull,w*.404,h*.45,.048,.05,.227,.185);
    relief(out,f,'pull',pull,w*.404-.056,h*.45,.16,.03,.249,.222,true);
  } else {
    f.front('pull',pull,0,h*.056,w-.045,h*.071,.177);
    for (const y of [.39,.58]) relief(out,f,'pull',pull,w*.416,y*h,.027,.027,.238,.158,true);
    relief(out,f,'pull',pull,w*.416,h*.485,.032,.24*h,.259,.229,true);
    if (w>1.2) f.front('trim',color,0,h*.5,.06,h-.053,.195);
    if (p.shop && p.seed%3) {
      f.front('trim',color,0,h*.455,pw+.025,.089,.188);
      f.front('pull',pull,0,h*.455,pw+.025,.018,.192);
    }
  }
}

function entrance(out,site,p,lod,options,ground) {
  const {w,h,hood,f,depth}=doorPlane(out,site,p,lod);
  options.inspectDoor?.(site,{w,h,hood,depth});
  const lintel = p.home ? p.trim : p.stone;
  // The entrance view gives depth during the brief swing before the
  // viewer transitions to the independently modelled room at this wall.
  const r=w*.5+.011;
  out.face('hall',0x302720,[...f.point(-r,0,.061),...f.point(r,0,.061),
    ...f.point(r,h,.061),...f.point(-r,h,.061)],[-r,0,r,0,r,h,-r,h]);
  for (const side of [-1,1]) {
    relief(out,f,'trim',lintel,side*(w*.5+.053),h*.5,.106,h,.185,-.016);
  }
  relief(out,f,'trim',lintel,0,h+.055,w+.285,.11,.202,-.016);
  // Carry the downhill edge of the sill into grade on sloped sites.
  let low=-.04;
  if (ground) for (const side of [-1,0,1]) {
    const [x,,z]=f.point(side*(w*.5+.11),0,.224);
    low=Math.min(low,(ground(x,z)??site.door[1])-site.door[1]-.05);
  }
  relief(out,f,'trim',0x878479,0,(low+.041)*.5,w+.225,.041-low,.235,-.014);
  if (lod>=2) {
    for (const side of [-1,1]) {
      relief(out,f,'trim',p.dark,side*(w*.5+.084),h*.5,.018,h,.192,.18);
    }
    relief(out,f,'trim',p.dark,0,h+.121,w+.325,.022,.242,-.012);
    relief(out,f,'pull',0xada994,0,.037,w+.14,.023,.26,.17);
  }
  // Transoms or a canopy over the entrance, sized to the actual headroom.
  const room = (site.doorTop ?? site.eave)-site.door[1]-h;
  if (lod>=2 && room>.56 && site.roof!=='custom') {
    if (!p.home && !p.utility) {
      relief(out,f,'trim',p.dark,0,h+.32,w+.205,.377,.127,-.002);
      f.front('pane',p.glazing,0,h+.32,w+.079,.272,.135);
      if (p.seed%2) f.front('trim',p.dark,0,h+.32,.043,.283,.144);
      else for (const side of [-1,1]) f.front('trim',p.dark,side*w*.18,h+.32,.043,.283,.144);
      if (p.shop && room>.83) awning(out,f,p,w+.41,h+.59);
    } else if (!p.utility && (p.seed%4!==0)) {
      const width = w+.62;
      relief(out,f,'trim',p.trim,0,h+.357,width,.118,.68,-.015,true);
      relief(out,f,'trim',p.dark,0,h+.439,width+.093,.066,.72,-.015,true);
      for (const side of [-1,1]) {
        relief(out,f,'trim',p.trim,side*(w*.5+.08),h+.22,.083,.176,.396,-.012,true);
      }
    }
  }
  if (options.hinges) {
    const moving = batches(options.mats);
    leaf(moving,plane(moving,w/2,0,0,0,1),p,w,h,lod);
    const pivot = moving.group('Entrance leaf');
    const [nx,nz] = site.normal, [x,y,z] = site.door;
    pivot.position.set(x+nx*depth-nz*w/2,y,z+nz*depth+nx*w/2);
    pivot.rotation.y=Math.atan2(nx,nz);
    pivot.userData.id=site.id;
    for (const mesh of pivot.children) mesh.castShadow=false;
    options.hinges.push({site,pivot,yaw:pivot.rotation.y});
  } else leaf(out,f,p,w,h,lod);
}

function clothe(out,site,p,lod) {
  const ring = site.rings[0], ys = site.edgeY, added = site.layer==='visits';
  for (let i=1; i<ring.length; i++) {
    const [x,z] = ring[i-1],[a,b]=ring[i];
    const dx = a-x,dz=b-z,len=Math.hypot(dx,dz);
    if (len<.014) continue;
    const nx=dz/len,nz=-dx/len, f=plane(out,(x+a)/2,0,(z+b)/2,nx,nz);
    const low=site.base, A=ys[i-1], B=ys[i];
    // The archived material chart includes painted windows. Close-range
    // rainscreen panels cover that pattern, respecting the measured eave.
    if (!added && Math.min(A,B)>low+.032) {
      wallFace(out,p,x+nx*.024,z+nz*.024,a+nx*.024,b+nz*.024,low,A-.018,B-.018,false);
    }
    if (len<.33 || Math.min(A,B)<=low+.21) continue;
    const color=p.home?p.trim:p.dark;
    if (!added || site.roof==='flat') {
      out.face('trim',color,[...f.point(-len/2,B-.19,.05),...f.point(len/2,A-.19,.05),
        ...f.point(len/2,A-.031,.05),...f.point(-len/2,B-.031,.05)]);
    }
    if (lod<2) continue;
    if (p.home && len>1) {
      const prev=ring[i===1?ring.length-2:i-2];
      const turn=Math.abs((x-prev[0])*dz-(z-prev[1])*dx);
      if (turn>len*.03) {
        const top=Math.min(A,B)-.15;
        relief(out,f,'trim',p.trim,len*.5-.035,(low+top)*.5,.13,top-low,.064,-.02);
      }
    }
  }
  if (added && site.roof!=='flat') {
    for (const [x,h,z,a,j,b] of roof6(site).walls) {
      const len=Math.hypot(a-x,b-z);
      if (len<.025) continue;
      const f=plane(out,(x+a)/2,0,(z+b)/2,(b-z)/len,(x-a)/len);
      const lowA=f.point(-len/2,j-.17,.115),lowB=f.point(len/2,h-.17,.115);
      const hiA=f.point(-len/2,j-.015,.115),hiB=f.point(len/2,h-.015,.115);
      out.face('trim',p.trim,[...lowA,...lowB,...hiB,...hiA]);
      out.face('trim',p.roof,[...hiA,...hiB,x,h-.015,z,a,j-.015,b]);
      out.face('trim',p.dark,[...lowB,...lowA,a,j-.17,b,x,h-.17,z]);
    }
  }
}

function frame(out,p,w,f,lod) {
  const {w:width,h,store} = w;
  if (lod===1) {
    f.front('trim',p.trim,0,0,width+.144,h+.167,.061);
    f.front('pane',p.glazing,0,0,width,h,.082);
    f.front('trim',p.trim,0,0,.044,h,.093);
    return;
  }
  const casing = p.home?p.trim:p.dark;
  relief(out,f,'trim',casing,0,0,width+.154,h+.16,.09,.004);
  f.front('pane',p.glazing,0,0,width,h,.102);
  const divider = store?.24:(p.seed&1)?.04:.19;
  f.front('trim',casing,0,h*divider,width,.049,.12);
  const bars = width>2?2:width<1.25 && (p.seed&1)?0:1;
  for (let i=0; i<bars; i++) {
    f.front('trim',casing,width*((i+1)/(bars+1)-.5),0,.041,h,.127);
  }
  relief(out,f,'trim',p.stone,0,-h*.5-.068,width+.25,.093,.202,.004);
  if (p.home && !w.small && p.seed%5<2 && w.facing>.5 && width<1.72) {
    for (const side of [-1,1]) {
      const x=side*(width*.5+.205);
      relief(out,f,'trim',p.accent,x,0,.218,h+.106,.084,.015);
      for (const y of [-.37,0,.37]) f.front('trim',p.dark,x,h*y,.222,.065,.099);
    }
  }
  if (!store || w.top-w.y<h*.5+.13) return;
  awning(out,f,p,width+.265,h*.5+.18);
}

function awning(out,f,p,width2,hi) {
  const lo=hi-.355;
  const stripes=p.seed%3===0 ? 1:9;
  for (let i=0; i<stripes; i++) {
    const a=width2*(i/stripes-.5), b=width2*((i+1)/stripes-.5);
    const color=i%2?p.stone:p.accent;
    out.face('fabric',color,[...f.point(a,lo,.845),...f.point(b,lo,.845),
      ...f.point(b,hi,.02),...f.point(a,hi,.02)]);
    out.face('fabric',color,[...f.point(a,lo-.132,.845),...f.point(b,lo-.132,.845),
      ...f.point(b,lo,.845),...f.point(a,lo,.845)]);
  }
  for (const side of [-1,1]) {
    const x=side*width2/2;
    const corners=[f.point(x,lo,.02),f.point(x,hi,.02),f.point(x,lo,.845)];
    out.face('fabric',p.accent,(side>0?corners:corners.reverse()).flat());
  }
}

// Small seamless original material tiles. Each height field describes actual
// courses or folds in the UV scale set above, not random shading in screen space.
function finishMap(key,m) {
  if (key==='fabric') m.side=T.DoubleSide;
  if (!['brick','lap','panel','shingle','membrane'].includes(key)) return;
  const n=128, mask=n-1, height=new Float32Array(n*n);
  const albedo=new Uint8Array(n*n*4), normal=new Uint8Array(n*n*4);
  for (let j=0; j<n; j++) for (let i=0; i<n; i++) {
    const k=i+n*j, grit=(hash(k)%255)/255-.5;
    let h=0, value=.965;
    if (key==='brick'||key==='shingle') {
      const brick=key==='brick', dy=brick?8:16;
      const y=Math.floor(j/dy), a=(i+(y%2)*8)%128;
      const joint=a%16===0 || j%dy===0;
      h=joint?0:.84;
      const unit=hash(y*16+Math.floor(a/16))%256;
      value=joint?(brick?.72:.52):.83+.17*unit/255;
      if (!brick) h+=.47*(1-(j%dy)/dy);
    } else if (key==='lap') {
      const row=(j%16)/16;
      h=1-row;
      value=.995-.06*row-.22*(row>.85);
    } else if (key==='panel') {
      h=i%16<2?.9:.08;
      value=.92+.06*h;
    }
    height[k]=h+grit*.14;
    const tone=clamp(Math.round((value+.076*grit)*255),0,255);
    albedo.set([tone,tone,tone,255],4*k);
  }
  for (let j=0; j<n; j++) for (let i=0; i<n; i++) {
    const a=(height[n*j+((i-1)&mask)]-height[n*j+((i+1)&mask)])*.53;
    const b=(height[n*((j-1)&mask)+i]-height[n*((j+1)&mask)+i])*.53;
    const r=127/Math.hypot(a,b,1);
    normal.set([128+a*r,128+b*r,128+r,255],4*(i+j*n));
  }
  function texture(bytes,label) {
    const t=new T.DataTexture(bytes,n,n);
    t.name=m.name+' '+label;
    t.generateMipmaps=true;
    t.wrapS=t.wrapT=T.RepeatWrapping;
    t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;
    t.anisotropy=4;t.needsUpdate=true;
    return t;
  }
  m.map=texture(albedo,'color');
  m.map.colorSpace=T.SRGBColorSpace;
  m.normalMap=texture(normal,'normal');
}

function cells(sites,size) {
  const bins=new Map();
  for (const s of sites) {
    const key=Math.floor(s.start[0]/size)*65536+Math.floor(s.start[1]/size);
    let c=bins.get(key);
    if (!c) {
      c={sites:[],x0:Infinity,x1:-Infinity,y0:Infinity,y1:-Infinity,z0:Infinity,z1:-Infinity,lod:-1};
      bins.set(key,c);
    }
    c.sites.push(s);
    for (const [x,z] of s.rings[0]) {
      c.x0=Math.min(c.x0,x);c.x1=Math.max(c.x1,x);
      c.z0=Math.min(c.z0,z);c.z1=Math.max(c.z1,z);
    }
    c.y0=Math.min(c.y0,s.base);c.y1=Math.max(c.y1,s.top);
  }
  return [...bins.values()];
}

function distance2(c,p) {
  return Math.max(0,c.x0-p.x,p.x-c.x1)**2+Math.max(0,c.z0-p.z,p.z-c.z1)**2;
}

function release(cell) {
  if (!cell.group) return;
  cell.group.removeFromParent();
  cell.group.traverse(o=>o.geometry?.dispose());
  cell.group=null;
  cell.lod=-1;
}

// The city colliders and persistent IDs are independent of visual streaming.
// Batch the entire shell tier into broad cells. Rebuild a small cell of
// joinery only on a tier transition. Turning the camera does no streaming work.
export function skin6(scene,registry,ground,decorateMaterial) {
  const root=new T.Group(), sites=registry.buildings;
  root.name='Building upgrades';
  scene.add(root);
  const mats=materials(false,decorateMaterial);
  const solids=cells(sites.filter(s=>s.layer==='visits'),422);
  const details=cells(sites,52);
  const active=new Set();
  let px=Infinity,py=Infinity,pz=Infinity,last=-1;
  function update(p,quality=2,openID) {
    let changed=false;
    if (last!==quality || (p.x-px)**2+(p.z-pz)**2+(p.y-py)**2>=9**2) {
      px=p.x;py=p.y;pz=p.z;last=quality;
      const agl=py-(ground?.(px,pz)??0);
      const range=1340*[.42,.7,1,1.12][quality]+Math.max(0,agl-160)*1.55;
      for (const cell of solids) {
        const active=distance2(cell,p)<=range**2;
        if (active && !cell.group) {
          cell.group=skinTile6(cell.sites,ground,{mats,lod:0});
          root.add(cell.group);
          changed=true;
        }
        if (cell.group && cell.group.visible!==active) {
          cell.group.visible=active;
          changed=true;
        }
      }
      const near=[32,45,61,77][quality], mid=[73,110,148,181][quality];
      for (const cell of details) {
        const d2=distance2(cell,p)+Math.max(0,p.y-cell.y1,cell.y0-p.y)**2;
        const want=d2<near**2?2:d2<mid**2?1:-1;
        if (cell.lod===want) continue;
        if (cell.hinges) for (const h of cell.hinges) active.delete(h);
        release(cell);
        cell.hinges=null;
        if (want>0) {
          cell.lod=want;
          const hinges=want===2?[]:null;
          cell.group=skinTile6(cell.sites,ground,{mats,detailOnly:true,lod:want,hinges});
          if (hinges) {
            cell.hinges=hinges;
            for (const h of hinges) { cell.group.add(h.pivot);active.add(h); }
          }
          root.add(cell.group);
        }
        changed=true;
      }
    }
    for (const {site,pivot,yaw} of active) {
      const [x,y,z]=site.door, [nx,nz]=site.normal;
      const d=Math.hypot(p.x-x,p.z-z);
      const outside=(p.x-x)*nx+(p.z-z)*nz;
      const t=openID!=null ? Number(site.id===openID) :
        outside>-.1 && Math.abs(p.y-y-1.35)<2.1 ? clamp((2.78-d)/1.39,0,1):0;
      const angle=yaw-t*t*(3-2*t)*1.57;
      if (pivot.rotation.y!==angle) {
        pivot.rotation.y=angle;
        changed=true;
      }
    }
    return changed;
  }
  function dispose() {
    for (const c of solids) release(c);
    for (const c of details) release(c);
    for (const m of Object.values(mats)) {
      m.map?.dispose();m.normalMap?.dispose();m.dispose();
    }
    active.clear();
    root.removeFromParent();
  }
  return {root,update,dispose};
}

// Preserve the viewer's daylight and night-window shader while adding the
// horizon and treeline reflection at grazing angles, even on the low preset.
function skyReflection(m) {
  const decorate=m.onBeforeCompile;
  m.customProgramCacheKey=()=> 'skin6 glazing';
  m.onBeforeCompile=(shader,renderer)=>{
    decorate.call(m,shader,renderer);
    shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 reflection6=inverseTransformDirection(reflect(-normalize(vViewPosition),normal),viewMatrix);
      float azimuth6=atan(reflection6.x,reflection6.z);
      float crown6=.06*sin(azimuth6*17.)+.09*cos(azimuth6*8.)+.03*sin(azimuth6*42.);
      float sky6=smoothstep(crown6-.06,crown6+.08,reflection6.y);
      float gloss6=pow(1.-abs(dot(normal,normalize(vViewPosition))),3.);
      vec3 env6=mix(vec3(.018,.029,.022),vec3(.36,.51,.64),sky6);
      outgoingLight+=env6*(.15+.49*gloss6)*${shader.uniforms.dark?'(1.-.925*dark)':'1.'};
      #include <opaque_fragment>`);
  };
}

// A ray into a shallow virtual vestibule keeps the floor, skirting and far
// wall in perspective through the rotating door. This is a brief transition,
// not geometry for inspection or collision, and not a second interior plan.
function vestibule(m) {
  m.customProgramCacheKey=()=> 'skin6 entrance';
  m.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec2 aperture6;\n'+shader.vertexShader
      .replace('#include <begin_vertex>','#include <begin_vertex>\n aperture6=uv;');
    shader.fragmentShader='varying vec2 aperture6;\n'+shader.fragmentShader
      .replace('#include <opaque_fragment>',`
        vec3 v6=inverseTransformDirection(-vViewPosition,viewMatrix);
        vec3 n6=inverseTransformDirection(normal,viewMatrix);
        vec3 ro6=vec3(aperture6,0.);
        vec3 rd6=vec3(dot(v6,vec3(n6.z,0.,-n6.x)),v6.y,max(.001,-dot(v6,n6)));
        vec3 to6=mix(vec3(-1.54,0.,0.),vec3(1.54,2.55,3.9),step(vec3(0.),rd6));
        vec3 ray6=abs(to6-ro6)/max(abs(rd6),vec3(.0001));
        float t6=min(min(ray6.x,ray6.y),ray6.z);
        vec3 p6=ro6+t6*rd6;
        float a6=abs(p6.x),b6=abs(p6.z-2.);
        vec3 c6=vec3(.193,.135,.087);
        if (t6==ray6.y && rd6.y<0.){
          float line6=fract(5.5*p6.x);
          c6=vec3(.102,.055,.031)*(.78+.22*smoothstep(.0,.042,line6));
          c6*=.82+.18*sin(floor(p6.x*5.5)*7.+p6.z*.68);
          if(a6<.55 && b6<1.57){
            c6=vec3(.077,.028,.018);
            float e6=min(.55-a6,1.57-b6);
            if(abs(e6-.061)<.012 || abs(e6-.093)<.006) c6=vec3(.185,.108,.074);
          }
          c6*=1.-.63*smoothstep(1.,1.54,a6);
        }else if (t6==ray6.y){
          c6=vec3(.17,.135,.107);
        }else{
          float u6=t6==ray6.z?p6.x:p6.z-1.95;
          if(p6.y<.92)c6=vec3(.053,.027,.016)*(.88+.12*fract(u6*4.));
          if(abs(p6.y-.89)<.035 || p6.y<.115)c6=vec3(.026,.016,.011);
          if (t6==ray6.z){
            float edge6=max(abs(p6.x)/.57,abs(p6.y-1.59)/.41);
            if(edge6<1.) c6=vec3(.021,.012,.006);
            if(edge6<.89) c6=vec3(.30,.212,.135);
            if(edge6<.73) c6=p6.y<1.6+.09*sin(5.*p6.x)?vec3(.039,.071,.066):vec3(.22,.13,.075);
          }else{
            float glow6=length(vec2(u6,p6.y-1.86));
            c6+=vec3(.45,.265,.099)*exp(-glow6*4.);
            if(abs(u6)<.094 && abs(p6.y-1.86)<.159)c6=vec3(1.2,.79,.42);
          }
          c6*=.8+.2*sin(p6.y*1.24);
        }
        outgoingLight=c6*(.95-.42*smoothstep(.2,3.9,p6.z));
        #include <opaque_fragment>`);
  };
}
