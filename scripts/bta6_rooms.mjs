// Run the same room placement code as the sandbox. Avoid a second layout registry.
import {readFileSync} from 'node:fs';
import {installRooms6} from '../sandbox/rooms6.js';
import {types, sizes} from '../sandbox/studio/catalog.js';
import {X, Z, surface} from '../sandbox/studio/basin.js';

const report = name => JSON.parse(readFileSync(new URL('../reports/'+name+'.json',import.meta.url)));
const cfg = {interiors:report('interior_layouts'), use:report('interior_uses')};
const registry = report('volume6');
installRooms6(cfg,null,registry);
const round = x=>Math.round(x*100000)/100000;
const entries = registry.buildings.map(s=>{
  const rows=cfg.interiors.layout[s.id-1];
  const result={rooms:[]};
  for (const [kind,x,z,r,scale,dy=0] of rows){
    const type=types[kind], sn=Math.sin(r), cs=Math.cos(r);
    const at=(u,y,v)=>[round(x+scale*(u*cs+v*sn)),round(s.door[1]+dy+y),round(z+scale*(v*cs-u*sn))];
    const entry=at(0,0,sizes[type][1]/2-.48);
    result.entry??=entry;
    result.rooms.push([type,...entry,round(r+Math.PI)]);
    if(type==='pool'){
      if(scale!==1)throw Error('Pool scale');
      const [a,b,c,d]=[at(-X,surface,-Z),at(-X,surface,Z),at(X,surface,Z),at(X,surface,-Z)];
      result.pool=[[a,b,c],[a,c,d]];
    }
  }
  return result;
});
process.stdout.write(JSON.stringify(entries));
