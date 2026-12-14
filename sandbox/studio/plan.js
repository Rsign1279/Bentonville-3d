import {design,walkable} from './design.js';
import {types} from './catalog.js';
import {furnish as schools} from './schools.js';
import {furnish as center} from './center.js';
import {furnish as town} from './town.js';
import {furnish as homes} from './homes.js';

export function study(kind,id,west=false,name='Bentonville') {
 const s=design(kind,id,west,name);
 const index=types.indexOf(kind);
 (index<7?schools:index<13?center:index<23?town:homes)(s);
 const {w,d,h,wall}=s, x=w/2,z=d/2;
 if(!walkable(s,...s.camera.slice(0,2)))throw Error('Occupied entrance '+kind+' '+id);
 const base='#594d43', stone='#e2dbcc', trim='#fffae8';
 s.box(0,-.075,0,w,.15,d,'#ffffff',0,'floor');
 s.box(0,h+.07,0,w,.14,d,trim,0,'ceiling');
 for(const side of [-1,1]){
   s.box(side*(x+.015),h/2,0,.03,h,d,wall,0,'wall');
   s.box(0,h/2,side*(z+.015),w+.06,h,.03,wall,0,'wall');
   s.box(side*(x-.008),.056,0,.016,.112,d,base,0,'wood');
   s.box(0,.056,side*(z-.008),w-.032,.112,.016,base,0,'wood');
   s.box(side*(x-.024),h-.048,0,.048,.096,d,stone);
   s.box(0,h-.048,side*(z-.024),w-.096,.096,.048,stone);
 }
 // Daylight strip, transoms and sills behind the visitor. The window is an
 // illuminated architectural study and has no view of private surroundings.
 if(w>2.4){
   const n=Math.min(6,Math.max(1,Math.round(w/2.5))),b=w*.82/n;
   const y1=Math.min(.99,h*.36), y2=h-.29;
   for(let i=0;i<n;i++){
     const a=(i-(n-1)*.5)*b;
     s.box(a,(y1+y2)/2,z-.019,b-.09,y2-y1,.031,'#475d65',0,'metal');
     s.box(a,(y1+y2)/2,z-.043,b-.16,y2-y1-.08,.018,'#e5f8ff',0,'glow');
     s.box(a,y1,z-.074,b-.035,.046,.147,stone);
     s.box(a,(y1+y2)/2,z-.061,.043,y2-y1,.018,trim);
     s.box(a,y2-.31,z-.062,b-.12,.046,.017,trim);
   }
 }
 // Acoustic tiles and recessed light trays, warm practicals at home.
 const residential=index>=23;
 const m=Math.max(1,Math.floor(w/(residential?2.15:3.0)));
 const n=Math.max(1,Math.floor(d/(residential?2.5:3.2)));
 if(!residential){
   const step=h>5?2.5:1.2;
   for(let i=1;i<w/step;i++)s.box(i*step-x,h-.008,0,.022,.015,d,'#b3b0a2');
   for(let j=1;j<d/step;j++)s.box(0,h-.011,j*step-z,w,.021,.022,'#b3b0a2');
 }
 for(let i=0;i<m;i++)for(let j=0;j<n;j++){
   const u=w*((i+.5)/m-.5),v=d*((j+.5)/n-.5);
   if(residential){
     s.cyl(u,h-.021,v,.137,.04,'#b4a78d','metal');
     s.cyl(u,h-.045,v,.111,.012,'#fff4d7','glow');
   }else{
     s.box(u,h-.036,v,1.28,.077,.48,'#939a96',0,'metal');
     s.box(u,h-.079,v,1.17,.018,.40,'#fff7e7',0,'glow');
   }
 }
 // A tactile room label on the inner rear wall, also useful in small utility rooms.
 if(!s.items.some(i=>i.type==='sign'))s.sign(0,h-.293,z-.096,Math.min(w*.43,1.3),.20,s.title,s.accent,'#faf7eb',Math.PI);
 return s;
}

export const showcases={classroom:10,hall:10,gym:10,cafeteria:10,stacks:10,lab:10,office:10,
 welcome:17339,pool:17339,court:17339,fitness:17339,studio:17339,reading:2,
 cafe:5685,shop:342,gallery:16,exhibit:1,garage:2863,hangar:2530,market:6,
 work:2808,workshop:2998,discovery:6113,living:17397,kitchen:17397,bedroom:17397};
