"""Build the offline 25-plate daylight, comparison and night gallery.

Run from the repository root. The default writes HTML before all renders are
available. --check reads the generated HTML and verifies every JPEG on disk.
"""
import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import math
from pathlib import Path

from georef import wgs84
from limits import ORIGIN, limits

OUTPUT=Path('gallery/pass1.html')
GROUPS=['Daylight','Before & after','Night']
DAY=[
 ('bridges','Crystal Bridges','The north gallery spans two concrete supports. Pale folds follow the measured roof surface. Modeled windows fill the gap that should remain open below the span.'),
 ('amazeum','Scott Family Amazeum','The wood canopy above the orange entry is shallower than in the reference photograph. Narrow metal columns and a curved cedar screen frame the approach from the west.'),
 ('library','Public Library','A pale arcade sweeps around the circular brick drum. The upper windows and the projecting fascia follow the proportions in two porch photographs.'),
 ('peel','Peel Mansion','Look toward the east porch for pale corner blocks, rails and slender balusters. Trees obscure portions of the house in the source imagery.'),
 ('museum','The Momentary','The tower rises above a cluster of lower industrial roofs. Airborne measurements give the changes in height across the former factory.'),
 ('market','8th Street Market','A strip of glazing crosses the southern hall. The raised curb and glazing bars follow a roof opening traced in aerial imagery.'),
 ('campus','Thaden School','Five buildings form the southern part of the campus. Pale and sage seams run across the roofs. The building heights here are estimates.'),
 ('thaden','Thaden Field','The fieldhouse stands between the apron and the water at Bentonville Municipal Airport. The older canopy layer places some trees on the open apron.'),
 ('bhs','Bentonville High School','The main campus has broad gym roofs and narrower classroom wings. The rooftop equipment follows the 2025 aerial view, while older elevation data shape the roofs.'),
 ('west','Bentonville West','The school sits in neighboring Centerton. A separate 960 m square terrain model covers the campus beyond the Bentonville city boundary.'),
 ('memorial','Memorial Park','The aquatic center and the ball diamonds share a band of open ground east of the schools. The rails trace mapped fields. One tree appears inside a diamond.'),
 ('courts','Tennis courts','Twelve blue courts occupy the north side of Memorial Park. Open the full image to inspect the raised boundary lines, net tapes and posts.'),
 ('greenway','Razorback Greenway','At Mile 34, a bend in the greenway threads through a narrow strip of trees near The Momentary. The canopy is reconstructed from height measurements.'),
 ('bella','Lake Bella Vista Trail','The trail crosses a 27 m bridge in Bella Vista Park. July 2025 imagery shows gravel bars and a stream where older photographs show a lake.'),
 ('i49','Interstate 49','Follow the paired carriageways southeast. The crossing near the city boundary appears nearly level here. Aerial shadows suggest a raised overpass.'),
 ('southwest','Southwest Bentonville','Near Southwest Jasmine Street, repeated roof forms and the bends of the residential streets reveal the pattern of the subdivision.'),
]
PAIRS=[
 ('square_walk','City Square','At walking height, compare the pavement, parked cars and tree crowns at the edge of the square.','square',1.7,354),
 ('crystal_bridges','Crystal Bridges','Follow the transverse roof folds across the pond, then look at the treetops along the banks.','crystal_bridges',293,210),
 ('bcc','Community Center','Compare the roof planes, the drive around the entrance and the planted edges of the parking areas.','bcc',105,302),
 ('memorial_park','Memorial Park','Look across the aquatic center and the two groups of ball diamonds. Compare the courts and the edges of each field.','memorial_park',416,203),
 ('greenway','Greenway · Mile 35','The path turns beneath the trees north of downtown. Move the divider over the parallel paths and compare canopy density.','greenway',158,33),
 ('clarendon','Clarendon Heights','Follow the loop through the subdivision and compare the houses, driveways and street edges.','clarendon',246,346),
]
DARK=[
 ('square','City Square','The square anchors the downtown blocks. This Blender lighting study uses the same geographic model as the daylight views.','square'),
 ('bcc','Community Center','A second Blender study moves southwest to the recreation campus. Night lighting is illustrative and does not measure light levels on the site.','bcc'),
 ('sandbox','Downtown in the sandbox','The interactive model uses warm window lights against a cool sky. Compare this real-time view with the Blender study of City Square.','square'),
]


def plates():
    def read(key):
        return {p['id']:p for p in json.loads(Path('reports/'+key+'.json').read_text())}
    tours=read('tours')
    atlas=read('cameras')
    assert set(tours)=={'tour_'+key for key,*_ in DAY}
    for key,title,desc in DAY:
        camera=tours['tour_'+key]
        x,y,_=camera['target']
        a,b,_=camera['position']
        bearing=round(math.degrees(math.atan2(x-a,y-b)))%360
        yield 'tour-'+key,title,desc,0,[f'tour-{key}.jpg'],(x,y),camera['agl_m'],bearing
    for key,title,desc,ref,height,bearing in PAIRS:
        yield 'compare-'+key.replace('_','-'),title,desc,1,[key+'_before.jpg',key+'_after.jpg'],atlas[ref]['target'][:2],height,bearing
    for key,title,desc,ref in DARK:
        filename='square_night.jpg' if key=='sandbox' else 'night/'+key+'.jpg'
        yield 'night-'+key,title,desc,2,[filename],atlas[ref]['target'][:2],None,None


def project(x,y):
    return round((x+10150)/116+17,2),round((8420-y)/116+8,2)


def locator(rows):
    # A simplified locator from the actual municipal polygon, with north up.
    # A fresh checkout lacking the raw boundary can still use the site dots.
    border=''
    if Path('raw/city26915.geojson').is_file():
        geom=limits().simplify(41,preserve_topology=True)
        for poly in getattr(geom,'geoms',[geom]):
            for ring in [poly.exterior,*poly.interiors]:
                pts=[project(x-ORIGIN[0],y-ORIGIN[1]) for x,y in ring.coords]
                border+='M'+' '.join(f'{x:g},{y:g}' for x,y in pts)+'Z'
    dots=''.join(f'<circle cx="{x}" cy="{y}" r="1.9"/>' for x,y in sorted({project(*r[5]) for r in rows}))
    return f'''<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <g id="outline"><path d="{border}" stroke="#778e81" fill="#d8e0d6" fill-rule="evenodd" stroke-width=".8"/>
    <g fill="#5b776c">{dots}</g>
    <path d="M155 38v-17m-4 8 4-9 4 9" stroke="currentColor" fill="none" stroke-width="1.4"/>
    <text x="155" y="16" text-anchor="middle" font-size="11" font-family="monospace">N</text></g>
    </defs></svg>'''


def article(row,i):
    slug,title,desc,group,photos,spot,height,bearing=row
    title,desc=escape(title),escape(desc)
    x,y=project(*spot)
    lon,lat=wgs84(spot[0]+ORIGIN[0],spot[1]+ORIGIN[1])
    series='Sandbox' if group==1 or slug=='night-sandbox' else 'Blender'
    pair=group==1
    frame=''
    links=[]
    for j,image in enumerate(photos):
        tag=['Before','After'][j] if pair else 'Full image'
        url='../docs/realism/'+image
        label=title+' · '+(tag if pair else GROUPS[group])+' · '+series
        frame+=f'<figure><img width="960" height="600" src="{url}" alt="{escape(label)}"><figcaption>{tag}</figcaption></figure>'
        links.append(f'<a href="{url}" target="_blank" rel="noopener" aria-label="Open {tag.lower()} of {title} in a new tab">{tag} ↗</a>')
    if pair:
        frame+=f'''<div class="split controls"><b>Before</b><b>After</b><div class="rule"><span>‹ ›</span></div>
        <input type="range" min="0" max="100" value="50" aria-label="Before portion of {title} image" aria-valuetext="50 percent before"></div>'''
    meta=(f'<dt>Height</dt><dd>{height:g} m</dd><dt>Heading</dt><dd>{bearing:03d}°</dd>'
          if height is not None else '<dt>Light</dt><dd>Simulated</dd>')
    how='Drag the divider or use the arrow keys.' if pair else ''
    return f'''<article id="{slug}" data-group="{group}" aria-labelledby="title-{slug}">
    <div class="sheet">
      <div class="frame {'pair' if pair else ''}">{frame}</div>
      <div class="under controls"><span>{how}</span><span>{' &nbsp; '.join(links)}</span></div>
    </div>
    <div class="caption"><div class="plate mono">Plate {i+1:02d} <span>/ 25</span> <i></i> {series}</div>
      <h2 id="title-{slug}">{title}</h2><p>{desc}</p>
      <div class="local"><svg role="img" aria-label="Site within the Bentonville area" viewBox="0 0 172 196">
      <use href="#outline"/><circle cx="{x}" cy="{y}" r="9" fill="none" stroke="#a43c21" stroke-width="1.6"/>
      <circle cx="{x}" cy="{y}" r="5.5" fill="#ac3d1c" stroke="#fff9ec" stroke-width="2"/></svg>
      <dl><dt>Site</dt><dd>{lat:.4f}° N<br>{abs(lon):.4f}° W</dd>{meta}</dl></div>
    </div></article>'''


CSS="""
*{box-sizing:border-box}
:root{--paper:#f7f5ef;--ink:#172f2b;--muted:#52635b;--hair:#b4c1b6;--red:#a33e20;--mono:ui-monospace,'SFMono-Regular',Consolas,'Liberation Mono',monospace}
html{background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,-apple-system,sans-serif}
body{max-width:1640px;margin:auto;padding:0 clamp(16px,4vw,74px) 36px}
button,a{color:inherit;cursor:pointer;touch-action:manipulation}
button{border:0;background:none;font:inherit;padding:0}
a{text-decoration-thickness:1px;text-underline-offset:.25em}
a:hover,button:hover{color:var(--red)}
:focus-visible{outline:3px solid #a54323;outline-offset:4px}
.mono,dt,figcaption{font:600 11px/1.5 var(--mono);text-transform:uppercase;letter-spacing:.105em}
.ledger,.mast,.tabs,.index,.under,.plate,.links,footer,.steer{display:flex;justify-content:space-between;align-items:center;gap:14px}
.ledger{border-bottom:1px solid var(--hair);padding:17px 0 14px}
.ledger a{text-decoration:none}.ledger span{color:var(--muted)}
h1,h2{font-family:Georgia,'Times New Roman',serif;font-weight:400;line-height:1.02;letter-spacing:-.048em;margin:0}
.mast{padding:20px 0 22px;align-items:baseline}
h1{font-size:clamp(50px,5.4vw,92px)}
h1 em{font-size:.44em;letter-spacing:-.04em;color:var(--muted);margin-left:.35em}
.tabs{justify-content:flex-start;gap:clamp(16px,2.5vw,44px)}
.tabs a{font-size:15px;text-decoration:none;padding:8px 0;border-bottom:3px solid transparent;white-space:nowrap}
.tabs a[aria-current=true]{color:var(--red);border-color:currentColor}
.tabs small{margin-left:4px;font:11px var(--mono);vertical-align:super}
article{scroll-margin-block-start:250px;display:grid;grid-template-columns:minmax(0,2.35fr) minmax(266px,1fr);gap:clamp(22px,3.2vw,64px);border-top:2px solid var(--ink);padding:19px 0 14px}
article[hidden],.controls{display:none}
.under a{font-family:var(--mono);font-size:.95em}
.js .controls{display:flex}
.sheet{align-self:start;min-width:0}
.frame,figure{position:relative;margin:0}
.frame{background:#d9ddd7;isolation:isolate}
figure img{display:block;width:100%;height:auto;aspect-ratio:8/5;object-fit:contain}
figcaption{padding:6px 10px}
.frame:not(.pair) figcaption,.js figcaption{display:none}
.js .frame.pair figure:first-child{position:absolute;inset:0;z-index:1;clip-path:inset(0 calc(100% - var(--cut,50%)) 0 0)}
.split{position:absolute;inset:0;z-index:2;justify-content:space-between;align-items:flex-start;padding:12% 2% 0;overflow:hidden;pointer-events:none}
.split b{font:600 11px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;background:#152724e8;color:white;padding:7px 9px}
.split .rule{position:absolute;top:0;bottom:0;width:2px;left:var(--cut,50%);background:white;box-shadow:0 0 4px #0006}
.split .rule span{position:absolute;top:50%;transform:translate(-50%,-50%);display:grid;place-items:center;border-radius:50%;background:white;color:var(--ink);width:42px;height:42px;box-shadow:0 1px 9px #0005;font:23px/1 sans-serif}
.split input{position:absolute;inset:0;opacity:0;cursor:ew-resize;pointer-events:auto;width:100%;height:100%;margin:0;touch-action:pan-y}
.split:focus-within{outline:3px solid var(--red);outline-offset:3px}
.under{padding:8px 0 0;font-size:13px;color:var(--muted)}
.under span:last-child{white-space:nowrap}
.caption{display:flex;flex-direction:column;padding:4px 0 27px;align-items:stretch}
.plate{color:var(--red);gap:6px}
.plate span{color:var(--muted);font-weight:400}
.plate i{height:1px;flex:1;background:var(--hair);margin:0 .8em}
h2{font-size:clamp(34px,3.75vw,65px);margin:.45em 0 .34em;text-wrap:balance}
.caption p{font-size:clamp(15px,1.22vw,20px);max-width:40ch;line-height:1.55;margin:0;text-wrap:pretty}
.local{display:flex;gap:20px;align-items:center;margin-top:auto;padding-top:18px}
.local svg{width:44%;max-height:min(14vw,194px)}
dl{margin:0;flex:1;border-left:1px solid var(--hair);padding-left:16px}
dt{font-size:10px;color:var(--muted)}dd{margin:0 0 9px;font:14px/1.35 var(--mono);font-variant-numeric:tabular-nums}
dd:last-child{margin-bottom:0}
.index{border-top:1px solid var(--hair);padding:11px 0}
.index strong{font-weight:600}
.steer{gap:6px}
.steer button{border:1px solid var(--hair);padding:6px 13px;font-size:14px;line-height:1.5}
.steer button:hover{background:var(--ink);color:var(--paper);border-color:var(--ink)}
#strip{display:grid;grid-auto-flow:column;grid-auto-columns:clamp(112px,10.6vw,170px);gap:10px;overflow-x:auto;scroll-snap-type:x proximity;padding:3px 3px 13px;scrollbar-width:thin;scrollbar-color:#86958a transparent}
#strip a{scroll-snap-align:start;position:relative;display:block;text-decoration:none}
#strip img{width:100%;height:auto;display:block}
#strip a[aria-current=true]{outline:3px solid var(--red);outline-offset:0}
#strip a:hover img{opacity:.8}
#strip span{position:absolute;bottom:0;left:0;background:#122722e8;color:#fff;padding:2px 7px;font:11px/1.5 var(--mono)}
#strip a[aria-current=true] span{background:var(--red)}
#strip a[hidden]{display:none}
#strip.controls{display:none}.js #strip.controls{display:grid}
footer{margin-top:22px;padding-top:16px;border-top:1px solid var(--hair);color:var(--muted);font-size:13px;align-items:baseline;gap:32px}
footer p{margin:0;flex:1;max-width:80ch}.links{flex-shrink:0}
html:has(article[data-group="2"]:not([hidden])):has(#strip a[aria-current]){--paper:#142329;--ink:#f3f0e4;--muted:#c5d1cc;--hair:#52706f;--red:#f3be89}
@media(max-width:920px){
 .mast{padding:12px 0 15px}h1{font-size:47px}h1 em{display:none}
 article{grid-template-columns:minmax(0,1.8fr) minmax(228px,1fr);gap:20px}
 h2{font-size:34px}.caption p{font-size:14px}.local{padding-top:10px;gap:10px}
 .local svg{width:38%}dl{padding-left:10px;display:grid;grid-template-columns:auto 1fr;gap:3px 7px}dd{font-size:12px;margin:0}
 .caption{padding:0 0 9px}footer{flex-wrap:wrap;gap:14px}footer p{min-width:42%}
}
@media(max-width:730px){
 body{padding-inline:16px}.ledger{padding:13px 0}.ledger span{display:none}
 .mast{display:block;padding:13px 0 9px}h1{font-size:clamp(43px,11vw,59px)}
 h1 em{display:inline;font-size:.38em}.tabs{margin-top:9px;justify-content:space-between;gap:4px}
 .tabs a{font-size:14px;padding:6px 0}.tabs small{margin-left:2px;font-size:10px}
 article{display:block;padding:11px 0 5px}.caption{padding:10px 0 5px}
 .plate{font-size:10px}h2{font-size:clamp(32px,7.5vw,44px);margin:9px 0}
 .caption p{max-width:64ch;font-size:15px}
 .local{gap:14px;padding-top:9px}.local svg{width:66px;max-height:none}
 dl{display:flex;align-items:baseline;gap:4px 9px;flex-wrap:wrap}
 .index{padding:9px 0;gap:8px}.index strong{font-size:10px;letter-spacing:.07em}.steer button{padding:6px 10px;font-size:13px}
 .under{font-size:12px}.split .rule span{height:32px;width:32px;font-size:19px}
 footer{display:grid;gap:12px}.links{justify-content:flex-start}#strip{grid-auto-columns:108px}
}
@media(max-width:420px){
 dl{display:grid;grid-template-columns:1fr 1fr 1fr;grid-template-rows:auto 1fr;grid-auto-flow:column;gap:4px 9px}
 .under{align-items:flex-start;gap:4px;font-size:11px}.steer button{padding:5px 9px}
 .tabs small{display:none}.index strong{font-size:9px}h1 em{font-size:.34em}
}
@media(max-width:350px){
 dl{grid-template-columns:auto auto auto;gap:3px 5px;padding-left:6px}
 dd{font-size:11px;white-space:nowrap}.local{gap:7px}.local svg{width:58px}
}
@media screen and (min-width:960px) and (max-height:820px){
 body{max-width:min(100%,max(1040px,156vh));padding-inline:clamp(22px,3vw,58px)}
 .mast{padding:12px 0 15px}h1{font-size:clamp(49px,4vw,63px)}
 .ledger{padding:12px 0}h2{font-size:42px}.local svg{max-height:153px}.caption p{font-size:16px}
 article{padding:14px 0 10px}.index{padding:8px 0}
}
@media print{
 @page{size:landscape;margin:12mm}
 html,body{max-width:none;padding:0;--ink:#172f2b!important;--paper:white!important;--red:#903310!important;--muted:#385049!important;--hair:#acb4ad!important}
 .controls,.js .controls,.js #strip.controls,.ledger a,footer .links,.tabs{display:none!important}
 .ledger{padding:0 0 4mm}.ledger span{display:block}.mast{display:block;padding:3mm 0}h1{font-size:24pt}
 article,article[hidden]{display:grid!important;grid-template-columns:2.4fr 1fr;gap:8mm;break-before:page;break-inside:avoid;padding:4mm 0}
 article:first-child{break-before:auto}
 .caption{padding:0}h2{font-size:25pt}.caption p{font-size:11pt}
 .frame.pair{display:flex;flex-direction:column;align-items:center;gap:2mm;background:none}
 .js .frame.pair figure:first-child{position:relative;clip-path:none}
 .pair figure{width:100%}.pair img{height:68mm;object-fit:contain}
 .js .pair figcaption{display:block;padding:1mm;text-align:center}
 .local svg{width:40%}dl{display:block}dd{font-size:10pt}
 footer{font-size:9pt;break-inside:avoid}
}
"""

JS="""
const all=(s,e=document)=>[...e.querySelectorAll(s)],one=(s,e=document)=>e.querySelector(s);
const plates=all('article'),strip=one('#strip'),tabs=all('.tabs a');
const ids=new Map();
let current=0;
const pad=n=>String(n).padStart(2,'0');
const thumbs=plates.map((card,i)=>{
  const key=card.id;
  ids.set(key,i);
  if(key.startsWith('tour-'))ids.set(key.slice(5),i);
  const link=document.createElement('a'),img=all('img',card).at(-1).cloneNode(),n=document.createElement('span');
  const title=one('h2',card).textContent;
  link.href='#'+key;
  link.title=title;
  link.setAttribute('aria-label',pad(i+1)+' '+title);
  img.alt='';
  n.textContent=pad(i+1);
  link.append(img,n); strip.append(link);
  const input=one('input',card);
  if(input){
    const update=()=>{
      const cut=input.value;
      one('.frame',card).style.setProperty('--cut',cut+'%');
      input.setAttribute('aria-valuetext',cut+' percent before, '+(100-cut)+' percent after');
      const [before,after]=all('.split b',card);
      before.style.visibility=cut<19?'hidden':'visible';
      after.style.visibility=cut>81?'hidden':'visible';
    };
    input.addEventListener('input',update); update();
  }
  return link;
});
function display(i){
  current=(i+plates.length)%plates.length;
  const site=plates[current], group=+site.dataset.group;
  plates.forEach((p,j)=>{
    p.hidden=j!==current;
    thumbs[j].hidden=p.dataset.group!==site.dataset.group;
    thumbs[j].setAttribute('aria-current',String(j===current));
  });
  tabs.forEach((a,j)=>a.setAttribute('aria-current',String(group===j)));
  const name=one('h2',site).textContent;
  document.title=name+' · Bentonville';
  one('#status').textContent='Plate '+(current+1)+' of '+plates.length+', '+name;
  one('#label').textContent=tabs[group].dataset.label+' · '+pad(thumbs.filter(a=>!a.hidden).length);
  const thumb=thumbs[current];
  strip.scrollLeft+=thumb.getBoundingClientRect().left-strip.getBoundingClientRect().left-(strip.clientWidth-thumb.clientWidth)/2;
}
function go(i){
  i=(i+plates.length)%plates.length;
  const hash='#'+plates[i].id;
  if(location.hash!==hash){
    try{history.pushState(null,'',hash)}catch{location.hash=hash}
  }
  display(i);
}
function openHash(){
  const key=location.hash.slice(1).replaceAll('_','-');
  if(ids.has(key))display(ids.get(key));else display(0);
}
function move(d){go(current+d)}
one('#prev').onclick=()=>move(-1);
one('#next').onclick=()=>move(1);
for(const a of [...tabs,...thumbs])a.addEventListener('click',e=>{
  if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
  e.preventDefault();go(ids.get(a.hash.slice(1)));
});
addEventListener('keydown',e=>{
  if(e.target.tagName==='INPUT'||e.metaKey||e.altKey||e.ctrlKey)return;
  if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return;
  e.preventDefault();
  if(e.key==='Home')go(0);
  else if(e.key==='End')go(plates.length-1);
  else move(e.key==='ArrowRight'?1:-1);
});
addEventListener('hashchange',openHash);
addEventListener('popstate',openHash);
document.documentElement.classList.add('js');
openHash();
"""
PAGE="""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>Bentonville · City model gallery</title>
<style>__CSS__</style></head><body>
__LOCATOR__
<header>
<div class="ledger mono"><a href="index.html">← Survey atlas</a><span>Northwest Arkansas &nbsp; / &nbsp; 3D city model</span><a href="../CREDITS.md">Image credits ↗</a></div>
<div class="mast"><h1>Bentonville <em>in 3D</em></h1>
<nav class="tabs" aria-label="Gallery sections">
<a href="#tour-bridges" data-label="Daylight">Daylight <small>16</small></a>
<a href="#compare-square-walk" data-label="Comparisons">Before &amp; after <small>06</small></a>
<a href="#night-square" data-label="Night">Night <small>03</small></a>
</nav></div></header>
<main>__PLATES__</main>
<nav class="controls index" aria-label="Plate navigation"><strong class="mono" id="label">Daylight</strong>
<span class="steer"><button id="prev" aria-keyshortcuts="ArrowLeft">← Previous</button><button id="next" aria-keyshortcuts="ArrowRight">Next →</button></span></nav>
<nav class="controls" id="strip" aria-label="Choose a plate"></nav>
<div id="status" aria-live="polite" aria-atomic="true" style="position:absolute;clip-path:inset(100%);width:1px;height:1px;overflow:hidden"></div>
<footer>
<p><strong>Reading the plates.</strong> Daylight views come from Blender. The paired screenshots compare two versions of the sandbox. Camera height is above local ground. The map marks the site within the city area.</p>
<p><strong>Limits and attribution.</strong> Roof and tree heights vary in accuracy. Facades, vegetation and lighting include artistic interpretation. © OpenStreetMap contributors (ODbL), City of Bentonville, Arkansas GIS Office, USGS 3DEP, USDA NAIP, Microsoft, Meta and WRI.</p>
<div class="links"><a href="../SOURCES.md">Data sources</a><a href="../CREDITS.md">Photo credits</a></div>
</footer>
<script>__JS__</script></body></html>
"""


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.photos=[]; self.anchors=[]; self.names=set(); self.sliders=0
    def handle_starttag(self,tag,attrs):
        node=dict(attrs)
        if 'id' in node:
            assert node['id'] not in self.names,node['id']
            self.names.add(node['id'])
        if tag=='img':
            self.photos.append(node['src'])
            assert node.get('alt')
        if tag=='a':self.anchors.append(node['href'])
        if tag=='input' and node['type']=='range':self.sliders+=1


def verify(content,strict):
    links=Links();links.feed(content);links.close()
    assert len(links.photos)==len(set(links.photos))==31 and links.sliders==6
    for path in links.anchors:
        if path.startswith('#'):assert path[1:] in links.names
        elif not path.endswith('.jpg'):assert (OUTPUT.parent/path).is_file(),path
        else:assert path in links.photos
    from PIL import Image
    missing=[]
    digest=set()
    sizes={}
    for path in links.photos:
        file=OUTPUT.parent/path
        if not file.is_file() and not strict:
            missing.append(path)
            continue
        if not strict:continue
        data=file.read_bytes()
        assert data[:2]==b'\xff\xd8' and data[-2:]==b'\xff\xd9',path
        key=sha256(data).hexdigest()
        assert key not in digest,('repeated image',path)
        digest.add(key)
        with Image.open(file) as im:
            im.load()
            assert im.format=='JPEG' and im.mode=='RGB' and im.width>=480
            sizes[path]=im.size
    if strict:
        for path,size in sizes.items():
            if path.endswith('_before.jpg'):
                assert sizes[path.replace('_before.jpg','_after.jpg')]==size
        print('Verified 31 distinct JPEGs, 6 matched sizes, section links and source links')
    elif missing:print('Awaiting',len(missing),'renders. Run scripts/realism_gallery.py --check after rendering.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Verify the existing offline gallery and all required images')
    args=parser.parse_args()
    if args.check:
        verify(OUTPUT.read_text(),True)
        return
    rows=list(plates())
    assert len(rows)==25
    content=(PAGE.replace('__CSS__',CSS).replace('__LOCATOR__',locator(rows))
             .replace('__PLATES__','\n'.join(article(r,i) for i,r in enumerate(rows))).replace('__JS__',JS))
    verify(content,False)
    OUTPUT.write_text(content,encoding='utf-8')
    print('Built',OUTPUT)

if __name__=='__main__':
    main()
