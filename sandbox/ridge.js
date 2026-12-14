import * as T from 'three';

// Sampled 3DEP relief. Recessed where the higher-resolution city grid takes over.
export function ridge(cfg,stride=1){
  const z=new Int16Array(Uint8Array.from(atob(cfg.ridge),c=>c.charCodeAt(0)).buffer);
  if(z.length!==40401)throw Error('Incomplete relief grid');
  const p=[],index=[],colors=[],n=200/stride,c=new T.Color();
  for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){
    const y=z[(j*201+i)*stride]*.1,k=j*(n+1)+i;
    p.push((i*stride-100)*320,y,(j*stride-100)*320);
    c.setHex(0x475c3c).lerp(new T.Color(0x879159),.15+.12*Math.sin(i*.86)*Math.cos(j*1.5));
    colors.push(...c.toArray());
    if(i*j)index.push(k-n-2,k-1,k,k-n-2,k,k-n-1);
  }
  const rim=[];
  for(let i=0;i<n;i++)rim.push(i);
  for(let j=0;j<n;j++)rim.push(n+j*(n+1));
  for(let i=n;i>0;i--)rim.push(n*(n+1)+i);
  for(let j=n;j>0;j--)rim.push(j*(n+1));
  const first=p.length/3,center=first+rim.length;
  for(const [k,a] of rim.entries()){
    const b=rim[(k+1)%rim.length],u=first+k,v=first+(k+1)%rim.length;
    p.push(p[3*a],-275,p[3*a+2]);colors.push(.06,.05,.04);
    index.push(a,b,u,b,v,u,u,v,center);
  }
  p.push(0,-275,0);colors.push(.06,.05,.04);
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(p,3));
  g.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  g.setIndex(index);g.computeVertexNormals();
  const m=new T.MeshStandardMaterial({name:'Ozark ridgelines',vertexColors:true,roughness:1});
  const o=new T.Mesh(g,m);o.name='Ozark regional terrain';return o;
}
