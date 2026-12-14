// Ship collision triangles independently of the lazily fetched surface materials.
// Use the exact glTF corners, no approximating boxes at the four campuses.
import {gzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {writeFileSync} from 'node:fs';

export function buildCampuses(read,output) {
  const {views,sites}=JSON.parse(read('reports/campuses.json'));
  const art={},bundles={},colliders=[];
  for(const [site,record] of Object.entries(sites)){
    const data=read('realtime/campuses/'+site+'.glb');
    const sha=createHash('sha256').update(data).digest('hex');
    if(sha!==record.sha256)throw Error('Stale model '+site);
    const n=data.readUInt32LE(12),doc=JSON.parse(data.toString('utf8',20,20+n));
    const attr=i=>{
      const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];
      const ctor={5123:Uint16Array,5125:Uint32Array,5126:Float32Array}[a.componentType];
      return new ctor(data.buffer,data.byteOffset+n+28+v.byteOffset,a.count*(a.type==='VEC3'?3:1));
    };
    const xyz=[],indices=[],seen=new Map();
    for(const p of doc.meshes[0].primitives){
      const verts=attr(p.attributes.POSITION);
      for(const i of attr(p.indices)){
        const x=verts[3*i],y=verts[3*i+1],z=verts[3*i+2];
        const key=x+'|'+y+'|'+z;
        let index=seen.get(key);
        if(index===undefined){index=xyz.length/3;seen.set(key,index);xyz.push(x,y,z);}
        indices.push(index);
      }
    }
    if(indices.length!==record.triangles*3)throw Error('Incomplete geometry '+site);
    const words=a=>Buffer.from(a.buffer);
    colliders.push(words(new Uint32Array([xyz.length,indices.length])),
      words(new Float32Array(xyz)),words(new Uint32Array(indices)));
    const bytes=gzipSync(data,{level:6});
    const file='campus-'+site+'-'+sha.slice(0,12)+'.bin';
    writeFileSync(output+'/'+file,bytes);
    bundles[site]=bytes.toString('base64');
    art[site]={title:record.title,building:record.building,file,sha,triangles:record.triangles};
  }
  if(Object.keys(art).length!==4||views.length!==7)throw Error('Incomplete camera set');
  return {campuses:{views,art,hulls:gzipSync(Buffer.concat(colliders),{level:6}).toString('base64')},bundles};
}
