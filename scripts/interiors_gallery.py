"""Make the self-contained interior atlas from original room scenes and captures.

Run with --check to validate the saved page and all source images in a clone.
The builder also works before rendering so display and render jobs can overlap.
"""
import argparse
import hashlib
import re
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'gallery/interiors.html'
SOURCE = ROOT / 'sandbox/studio/catalog.js'
CYCLES = ('classroom', 'west-gym', 'pool', 'living', 'gallery', 'cafe')
PAIRS = (
    ('bhs', 'classroom', 10, 'Bentonville High School'),
    ('west', 'west-classroom', 17412, 'Bentonville West High School'),
    ('bcc', 'welcome', 17339, 'Bentonville Community Center'),
    ('home', 'living', 17397, 'Clarendon Heights'),
    ('library', 'reading', 2, 'Bentonville Public Library'),
    ('bridges', 'gallery', 16, 'Crystal Bridges'),
    ('cafe', 'cafe', 5685, 'Neighborhood café'),
    ('museum', 'exhibit', 1, 'Walmart Museum'),
)
BRANCHES = (
    ('Bentonville High School', 'classroom hall gym cafeteria stacks office lab'),
    ('Bentonville West High School', 'west-classroom west-hall west-gym west-cafeteria west-stacks west-office west-lab'),
    ('Bentonville Community Center', 'welcome pool court fitness studio'),
    ('Bentonville Public Library', 'reading'),
    ('Arts & culture', 'gallery exhibit discovery'),
    ('Shops & workplaces', 'cafe shop market work workshop garage hangar'),
    ('At home', 'living kitchen bedroom loft nook shed micro'),
)
NOTES = {
    'classroom': 'An algebra lesson on slope fills the board. Paired desks face the diagram, with a broad aisle down the middle.',
    'west-classroom': 'Four groups of tables bring students face to face for a lesson on similar triangles. Look for the pencil cups between seats.',
    'hall': 'Charcoal lockers line the passage. A bulletin board and bench give students a place to check club notices between classes.',
    'west-hall': 'Blue locker doors and gold edging repeat along the corridor. Suspended signs point toward a reading lounge and student commons.',
    'gym': 'A marked basketball court sits between the team banners and stepped bleachers. The scoreboard is set for practice.',
    'west-gym': 'The West court carries blue and sand accents from the painted lines up to the banners above the bleachers.',
    'cafeteria': 'The serving counter opens onto groups of tables. Look for lunch trays and the overhead signs for fresh fruit and greens.',
    'stacks': 'Bookshelves frame places to sit, browse or study. Each shelf carries short runs of bindings in different heights and colors.',
    'office': 'A staff member greets visitors from behind the wood-trimmed reception counter. Oak slats frame a front office sign.',
    'lab': 'A leaf diagram introduces a life science activity. Microscopes and sample stations give students room to work in small groups.',
    'west-cafeteria': 'Round tables with blue chairs replace the long benches of the Bentonville High design. Each table seats four people.',
    'west-stacks': 'The bookcases angle inward toward staggered study tables. Look for the subject signs at the ends of the shelves.',
    'west-office': 'Twin pendant lights hang over a blue reception desk. A waiting bench sits beneath the campus calendar.',
    'west-lab': 'Long benches run parallel to the center aisle. Microscopes share the dark worktops with boxes of slides and color-coded sample jars.',
    'welcome': 'Visitors meet at a wood-trimmed check-in counter. The display of programs and the seats nearby share the lobby.',
    'pool': 'Numbered starting blocks and strings of floats divide the lap lanes. The surrounding deck has benches and walking reminders.',
    'court': 'Hoops, court markings and a scoreboard set the scene for an open gym session. A bench faces the playing area.',
    'fitness': 'Treadmills and stationary bicycles occupy separate rows. Look for the drive wheels, side rails and small control panels.',
    'studio': 'Open art tables invite visitors to sit and make something together. Supplies and colors carry through to the walls.',
    'reading': 'Bookcases, reading tables and individual seats offer different places to pause. Small signs mark the collections.',
    'gallery': 'Sculptures on plinths and a timber relief form an original exhibition called Ozark Light. The bench looks across the gallery.',
    'exhibit': 'A striped canopy and a five-and-dime counter evoke a historic shop. Display cases hold miniature scenes of town life.',
    'discovery': 'A marble run winds past exhibits about gears and bridges. Suspended planets bring a little of the solar system into the room.',
    'cafe': 'Pendant lights hang over the order counter. Three menu boards list espresso, coffee and baked goods.',
    'shop': 'Day packs, flasks and hiking supplies sit on display stands in a small shop inspired by the local trail network.',
    'market': 'Striped awnings mark four stalls. Under them, rows of produce, bread and potted flowers sit in labeled bins.',
    'work': 'A project team works at paired desks. Three columns on the planning board track ideas, work in progress and review.',
    'workshop': 'Pairs of worktables hold pottery wheels. Shelves behind the benches display rows of clay vessels in contrasting glazes.',
    'garage': 'A red car and tool cart stand beside a bicycle care station. Yellow stripes mark off the parking bay.',
    'hangar': 'An aircraft occupies the high central bay. Rolling carts, cabinets and crates sit around the edge of the hangar.',
    'living': 'A patterned rug, low table and shaded lamps define a reading area. A record player sits on the side cabinet.',
    'kitchen': 'A run of paneled cabinets wraps around the cooking area. Fruit and jars add color to the worktops.',
    'bedroom': 'Bedside furniture and a quiet reading spot share this compact bedroom. The textiles vary with the home palette.',
    'loft': 'Storage drawers tuck under a daybed opposite a small galley, keeping the center of the room open.',
    'nook': 'A monitor, keyboard and notes fit on a compact desk. A single chair faces the work surface.',
    'shed': 'A potting bench holds young plants and a hand trowel. Labeled bins organize pots, soil and seeds.',
    'micro': 'A seat and an open book make a small reading corner in the narrowest room study.',
}


def room_specs():
    # Only embedded, fixed numeric dimensions in the room catalog are used.
    source = SOURCE.read_text(encoding='utf-8')
    pattern = r"(\w+):\[([\d.]+),([\d.]+),([\d.]+),'([^']+)'\]"
    sizes = {k: (float(w), float(d), float(h), label) for k, w, d, h, label in re.findall(pattern, source)}
    assert len(sizes) == 30
    rooms = {key: (i, place, *sizes[key.removeprefix('west-')])
             for i, (place, keys) in enumerate(BRANCHES) for key in keys.split()}
    assert len(rooms) == 37 and set(sizes).issubset(rooms)
    assert all(w > 0 and d > 0 and h > 0 for _, _, w, d, h, _ in rooms.values())
    return rooms


def axon(w, d, h):
    """Show the virtual room volume at its relative proportions, without a plan."""
    k = min(113/((w+d)*.866), 83/((w+d)*.5+h))

    def point(x, z, y=0):
        a = 64 + ((x-w/2) - (z-d/2))*.866*k
        b = 48 + (((x-w/2)+(z-d/2))*.5 + h/2-y)*k
        return f'{a:.2f},{b:.2f}'

    a, b, c, e = (point(i, j) for i, j in [(0, 0), (w, 0), (w, d), (0, d)])
    u, v, t, r = (point(i, j, h) for i, j in [(0, 0), (w, 0), (w, d), (0, d)])
    return f'''<svg viewBox="0 0 128 96" fill="none" stroke="currentColor" stroke-linejoin="round" aria-hidden="true">
    <path d="M{e}L{a}L{u}L{r}Z" fill="currentColor" fill-opacity=".08"/>
    <path d="M{a}L{b}L{v}L{u}Z" fill="currentColor" fill-opacity=".18"/>
    <path d="M{a}L{b}L{c}L{e}Z" fill="currentColor" fill-opacity=".34"/>
    <path d="M{r}L{t}L{v}M{t}L{c}" stroke-dasharray="3 2"/>
    </svg>'''


def volume(w, d, h):
    return f'''<div class="volume">{axon(w,d,h)}<div><span class="micro">Model dimensions</span>
    <dl><dt>Width</dt><dd>{w:g} m</dd><dt>Depth</dt><dd>{d:g} m</dd><dt>Height</dt><dd>{h:g} m</dd></dl></div></div>'''


def slides():
    rooms = room_specs()
    for group in ['tour', 'compare', 'cycles']:
        for key, room_id, number, site in (PAIRS if group == 'compare' else
                                          [(k, k, None, None) for k in (rooms if group == 'tour' else CYCLES)]):
            i, place, w, d, h, label = rooms[room_id]
            note = NOTES[room_id]
            extra = volume(w, d, h)
            if group == 'compare':
                label, place = site, f'Building {number:,}'
                files = [key+'_before.jpg', key+'_after.jpg']
                note = 'Compare the original shell with the furnished room at the same building. The entry viewpoint changes with the layout.'
                extra = f'<a class="return" href="#tour-{room_id}">See the {rooms[room_id][-1].lower()} study →</a>'
            else:
                files = [f'{group}/{key}.jpg']
            yield group, f'{group}-{key}', i, place, label, note, extra, files


def page(section, slug, category, place, name, note, extra, files, index):
    pair = section == 'compare'
    width, height = (960, 600) if pair else (1200, 750)
    images, links = [], []
    for j, path in enumerate(files):
        url = '../docs/inside/' + path
        title = ['Before', 'After'][j] if pair else 'Full image'
        alt = escape(f'{place}, {name} · {title if pair else "Blender render" if section=="cycles" else "sandbox view"}')
        images.append(f'<figure><img src="{url}" width="{width}" height="{height}" alt="{alt}" decoding="async">'
                      f'<figcaption>{title}</figcaption></figure>')
        links.append(f'<a target="_blank" rel="noopener" href="{url}" aria-label="Open {alt} in a new tab">{title} <svg width="11" height="11" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M1 11L10 2M2 2H10V10"/></svg></a>')
    if pair:
        images.append(f'''<div class="slider active"><span class="left">Before</span><span class="right">After</span>
        <div class="line"><b>‹ ›</b></div><input type="range" min="0" max="100" value="50"
        aria-label="Before portion of {escape(name)}" aria-valuetext="50% before, 50% after"></div>''')
    origin = {'compare':'Drag the divider or use arrow keys', 'tour':'Web sandbox', 'cycles':'Blender · Cycles'}[section]
    safe = '<div class="safe">Safe zone · Positive activities only</div>' if category < 3 else ''
    return f'''<article id="{slug}" data-section="{section}" data-category="{category}" aria-labelledby="label-{slug}">
    <div class="photo">
      <div class="frame{' pair' if pair else ''}">{''.join(images)}</div>
      <div class="under"><span>{origin}</span><div>{' '.join(links)}</div></div>
    </div>
    <div class="note">
      <div class="kicker micro"><span>{escape(place)}</span><span>{index:02d}</span></div>
      <h2 id="label-{slug}">{escape(name)}</h2><p>{escape(note)}</p>{safe}{extra}
    </div>
    </article>'''


CSS = """
*{box-sizing:border-box}
:root{--paper:#f8f7f1;--ink:#162f2a;--muted:#53635e;--line:#bcc7bd;--red:#a34027;--mono:ui-monospace,'SFMono-Regular',Consolas,'Liberation Mono',monospace}
html{color:var(--ink);background:var(--paper);font:16px/1.48 system-ui,sans-serif}
body{margin:auto;max-width:min(1640px,max(1090px,156vh));padding:0 clamp(16px,3.4vw,55px) 28px}
a,button,select{color:inherit;font:inherit;cursor:pointer;touch-action:manipulation}
button,select{background:none;border:1px solid var(--line);border-radius:0}
button:hover,select:hover{border-color:var(--ink);background:#e9eee8}
a{text-underline-offset:.23em;text-decoration-thickness:1px}
a:hover{color:var(--red)}
:focus-visible{outline:3px solid var(--red);outline-offset:3px}
.micro,dt,.safe{font:600 11px/1.4 var(--mono);text-transform:uppercase;letter-spacing:.095em}
.brand,.top,.top nav,.head,.tabs,.under,.kicker,.volume,.navigation,.steer,footer,.count{display:flex;align-items:center;justify-content:space-between;gap:16px}
.top{padding:12px 0;border-bottom:1px solid var(--line)}
.brand{font-weight:725;gap:10px;font-size:16px;letter-spacing:-.045em}
.brand svg{width:27px;height:27px;color:var(--red)}
.brand small{margin-left:3px;border-left:1px solid var(--line);padding-left:14px;color:var(--muted)}
.top nav{gap:26px}
.top a,.tabs a{text-decoration:none}
.head{padding:14px 0 17px;align-items:baseline;border-bottom:2px solid}
h1,h2{font:400 clamp(44px,4.75vw,80px)/1 Georgia,'Times New Roman',serif;letter-spacing:-.054em;margin:0}
h1 i{color:var(--red)}
.tabs{gap:clamp(18px,2.45vw,39px)}
.tabs a{font-size:15px;padding-block:7px;border-bottom:3px solid transparent;white-space:nowrap}
.tabs a[aria-current=true]{color:var(--red);border-color:currentColor}
.tabs small{font:11px var(--mono);vertical-align:super;margin-left:5px}
article{display:grid;grid-template-columns:minmax(0,2.38fr) minmax(255px,1fr);gap:clamp(20px,3.35vw,62px);padding:18px 0 12px;border-bottom:1px solid var(--line);scroll-margin-top:200px}
[hidden],.active{display:none!important}
.js .active{display:flex!important}
.photo{align-self:start;min-width:0}
figure{margin:0}
.frame{isolation:isolate;position:relative;background:#e3e6dc;touch-action:pan-y pinch-zoom}
figure img{display:block;width:100%;height:auto;aspect-ratio:8/5;object-fit:contain}
figcaption{padding:.35rem 1rem}
.js figcaption,.frame:not(.pair) figcaption{display:none}
.js .frame.pair figure:first-child{position:absolute;inset:0;z-index:1;clip-path:inset(0 calc(100% - var(--cut,50%)) 0 0)}
.slider{position:absolute;inset:0;overflow:hidden;z-index:2;justify-content:space-between;align-items:flex-start;padding:14% 2% 0;pointer-events:none}
.slider:focus-within{outline:3px solid var(--red);outline-offset:3px}
.slider span{color:white;background:#142c28e8;letter-spacing:.1em;padding:7px 10px;text-transform:uppercase;font:600 11px var(--mono)}
.line{position:absolute;top:0;bottom:0;left:var(--cut,50%);background:white;width:2px;box-shadow:0 0 4px #0006}
.line b{position:absolute;top:50%;transform:translate(-50%,-50%);background:white;border-radius:50%;width:40px;height:40px;display:grid;place-items:center;color:var(--ink);font:23px/1 sans-serif;box-shadow:0 1px 8px #0006}
input[type=range]{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;pointer-events:auto;cursor:ew-resize;touch-action:pan-y}
.under{font-size:13px;color:var(--muted);padding-top:8px}
.under a{margin-left:14px;white-space:nowrap}
.under div{flex-shrink:0}
.note{display:flex;flex-direction:column;align-items:stretch;min-width:0;padding:5px 0 27px}
.kicker{gap:8px;color:var(--red)}
.kicker span:last-child{color:var(--muted);font-weight:400;display:flex;align-items:center;gap:9px}
.kicker span:last-child::before{content:'';display:block;width:25px;height:1px;background:var(--line)}
h2{font-size:clamp(36px,4vw,66px);line-height:.99;margin:.44em 0 .36em;text-wrap:balance;overflow-wrap:anywhere}
.note p{font-size:clamp(15px,1.18vw,20px);margin:0;max-width:40ch;text-wrap:pretty;line-height:1.56}
.safe{margin:14px 0 0;color:#2c6051;letter-spacing:.025em;font-size:11px;text-transform:none}
.safe::before{content:'';display:inline-block;width:7px;height:7px;border-radius:100%;background:#538669;margin-right:7px}
.volume{margin-top:auto;justify-content:flex-start;padding-top:18px;gap:7%}
.volume svg{width:44%;max-height:150px;color:#507e6f}
.volume>div{border-left:1px solid var(--line);padding-left:6%;color:var(--muted);flex:1}
.volume span{font-size:10px}
dl{display:grid;grid-template-columns:1fr auto;gap:3px 6px;margin:9px 0 0}
dt{font-size:10px;align-self:center}
dd{margin:0;text-align:right;color:var(--ink);font:14px/1.55 var(--mono)}
.return{display:block;margin-top:auto;padding-top:20px;font-weight:500;text-underline-offset:.38em;font-size:14px}
.navigation{padding:12px 0}
.count{gap:12px}
#page{white-space:nowrap}
select{max-width:35vw;padding:8px;font-size:14px;text-overflow:ellipsis}
.steer{gap:6px}
.steer button{padding:7px 14px;font-size:14px}
.js #strip.active{display:grid!important;grid-auto-flow:column;grid-auto-columns:clamp(113px,10vw,162px);gap:12px;overflow-x:auto;padding:4px 4px 12px;scroll-padding:4px;scrollbar-width:thin;scrollbar-color:#829988 transparent}
#strip a{display:block;position:relative;text-decoration:none}
#strip a img{display:block;width:100%;height:auto;aspect-ratio:8/5}
#strip a:hover img{opacity:.82}
#strip a[aria-current=true]{outline:3px solid var(--red);outline-offset:0}
#strip a[aria-current=true]:focus-visible{outline-offset:2px}
#strip span{position:absolute;bottom:0;left:0;background:#122722e8;color:white;padding:2px 7px;font:11px/1.5 var(--mono)}
#strip [aria-current=true] span{background:var(--red)}
footer{border-top:1px solid var(--line);margin-top:17px;padding:15px 0 3px;color:var(--muted);font-size:13px;gap:48px;align-items:baseline}
footer p{margin:0;max-width:87ch}
footer nav{white-space:nowrap}
footer a+a{margin-left:13px}
@media(max-height:790px) and (min-width:901px){
 .top{padding:8px 0}.head{padding:9px 0 13px}h1{font-size:48px}
 article{padding:13px 0 10px}.note{padding:4px 0 20px}.note p{font-size:15px}h2{font-size:42px}
 .navigation{padding:8px 0}.volume{padding-top:11px}.safe{margin-top:10px}
}
@media(max-width:960px){
 article{grid-template-columns:minmax(0,1.86fr) minmax(228px,1fr);gap:19px}
 h1{font-size:44px}.tabs a{font-size:14px}
 .note{padding-top:0;padding-bottom:8px}h2{font-size:33px}
 .note p{font-size:14px;line-height:1.45}
 .safe{margin-top:8px;font-size:10px}.volume{gap:5%;padding-top:10px}.volume svg{width:37%}.volume>div{padding-left:5%}
 .volume span{letter-spacing:.04em}dl{margin-top:4px;gap:2px 4px}dd{font-size:12px}
 .kicker{font-size:10px}.kicker span:last-child::before{display:none}
 footer{gap:12px;flex-wrap:wrap}
}
@media(max-width:760px){
 .top{padding:10px 0;gap:7px}.top nav{gap:15px;font-size:10px}.brand{gap:6px}.brand small{display:none}
 .head{display:block;padding:12px 0 7px}h1{font-size:clamp(39px,9vw,53px)}.tabs{justify-content:flex-start;gap:22px;margin-top:6px}
 .tabs a{font-size:14px;padding:7px 0}
 article{display:block;padding:11px 0 5px}
 .under{font-size:12px;padding-top:6px;gap:8px}.under a{margin-left:9px}
 .note{padding-top:13px}.kicker span:last-child::before{display:block}
 .note p{font-size:15px;max-width:67ch}
 h2{font-size:clamp(32px,7.3vw,42px);margin:.25em 0}
 .volume{gap:13px}.volume svg{width:71px}.volume>div{padding-left:13px;flex:0 1 245px}
 dl{grid-template-columns:1fr 1fr 1fr;grid-template-rows:auto auto;grid-auto-flow:column;gap:0 6px;margin-top:2px}
 dd{text-align:left}.volume span{font-size:10px}.safe{font-size:11px}
 .return{padding-top:10px}
 #page{font-size:10px}.navigation{padding:10px 0;gap:10px}
 .steer button{padding:7px 11px;font-size:13px}.count{min-width:0}.count select{max-width:48vw;min-width:0;font-size:13px}
 .js #strip.active{grid-auto-columns:106px;gap:10px}
}
@media(max-width:565px){
 .tabs{justify-content:space-between;gap:7px}#page{display:none}
 .steer button{padding:7px 10px;height:38px}.steer button span{display:none}.steer button b{font-size:17px;line-height:1}
 .count{flex:1}.count select{flex:1;max-width:100%;height:38px}
 .slider span{font-size:9px;padding:4px 6px}.line b{width:30px;height:30px;font-size:18px}
}
@media(max-width:415px){
 .tabs small{display:none}.tabs a{font-size:13px}.under{font-size:11px;align-items:baseline}
 .top nav{gap:11px;letter-spacing:.05em}.brand{font-size:14px}.brand svg{width:23px;height:23px}
 .volume>div{padding-left:9px}.volume{gap:10px}.safe{font-size:10px}.top{gap:0}
}
@media print{
 @page{size:landscape;margin:11mm}
 body{padding:0;max-width:none}.js .active,.js #strip.active,.tabs,.top nav,.under,.return,footer{display:none!important}
 .top{padding:0 0 4px}.head{padding:7px 0}h1{font-size:23pt}
 article,article[hidden]{display:grid!important;grid-template-columns:2.3fr 1fr;gap:9mm;break-before:page;break-inside:avoid;padding:6mm 0;border:0}
 article:first-of-type{break-before:auto}.note{padding:0}.note p{font-size:11pt}
 h2{font-size:25pt}.frame.pair{display:flex;flex-direction:column;gap:3mm;background:none}
 .js .frame.pair figure:first-child{clip-path:none;position:relative}
 .frame.pair img{height:67mm;object-fit:contain}.js .pair figcaption{display:block;padding:2px}
}
"""


JS = """
const all = (query,root=document) => [...root.querySelectorAll(query)];
const one = (query,root=document) => root.querySelector(query);
const slides=all('article'), tabs=all('.tabs a'), strip=one('#strip'), pick=one('#pick');
const ids=new Map(), pad=n=>String(n).padStart(2,'0');
let current=0;
const thumbs=slides.map((article,i)=>{
  ids.set('#'+article.id,i);
  const title=pick.options[i].text, tag=document.createElement('a');
  const thumb=all('img',article).at(-1).cloneNode(), n=document.createElement('span');
  tag.title=title;tag.href='#'+article.id;
  tag.setAttribute('aria-label',pad(i+1)+' '+title);
  n.textContent=pad(i+1);thumb.alt='';thumb.loading='lazy';
  tag.append(thumb,n);strip.append(tag);
  const frame=one('.frame',article), slider=one('input',article);
  if(slider){
    function move(){
      const cut=Number(slider.value);
      frame.style.setProperty('--cut',cut+'%');
      slider.setAttribute('aria-valuetext',cut+'% before, '+(100-cut)+'% after');
      one('.left',frame).style.visibility=cut<23?'hidden':'visible';
      one('.right',frame).style.visibility=cut>77?'hidden':'visible';
    }
    slider.addEventListener('input',move);move();
  }else{
    let start;
    frame.addEventListener('touchstart',e=>{
      start=e.touches.length===1 ? e.touches[0] : null;
    },{passive:true});
    frame.addEventListener('touchend',e=>{
      if(!start || e.touches.length)return;
      const dx=e.changedTouches[0].clientX-start.clientX, dy=e.changedTouches[0].clientY-start.clientY;
      if(Math.abs(dx)>52 && Math.abs(dx)>1.8*Math.abs(dy))go(current+(dx<0?1:-1));
      start=null;
    },{passive:true});
  }
  return tag;
});
function show(i) {
  current=i;
  const target=slides[i], section=target.dataset.section;
  slides.forEach((slide,j)=>{
    slide.hidden=i!==j;
    thumbs[j].hidden=slide.dataset.section!==section;
    thumbs[j].setAttribute('aria-current',String(i===j));
  });
  tabs.forEach(tab=>tab.setAttribute('aria-current',String(tab.dataset.section===section)));
  pick.selectedIndex=i;
  const title=pick.options[i].text;
  document.title=title+' · Inside Bentonville';
  one('#announce').textContent=title+', image '+(i+1)+' of '+slides.length;
  one('#page').textContent=pad(i+1)+' / '+slides.length;
  const t=thumbs[i].getBoundingClientRect(), b=strip.getBoundingClientRect();
  strip.scrollLeft+=t.left-b.left+(t.width-b.width)/2;
}
function go(i){
  i=(i+slides.length)%slides.length;
  const hash='#'+slides[i].id;
  if(hash!==location.hash){
    try{history.pushState(null,'',hash)}catch{location.hash=hash}
  }
  show(i);
}
const fromHash=()=>show(ids.get(location.hash)??0);
one('#prev').onclick=()=>go(current-1);
one('#next').onclick=()=>go(current+1);
pick.onchange=()=>go(pick.selectedIndex);
for(const link of [...tabs,...thumbs,...all('.return')])link.onclick=e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.shiftKey)return;
  e.preventDefault();go(ids.get(link.hash));
  if(link.classList.contains('return'))pick.focus({preventScroll:true});
};
addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.target.matches('input,select'))return;
  const jump={ArrowRight:current+1,ArrowLeft:current-1,Home:0,End:slides.length-1};
  if(!Object.hasOwn(jump,e.key))return;
  e.preventDefault();go(jump[e.key]);
});
addEventListener('hashchange',fromHash);
addEventListener('popstate',fromHash);
document.documentElement.classList.add('js');
fromHash();
"""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inside Bentonville · Room studies</title>
<style>__CSS__</style></head><body>
<header>
  <div class="top">
    <div class="brand"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
      <path d="M2 9l14-7 14 7v14l-14 7-14-7ZM2 9l14 7 14-7M16 16v14M9 12.5V6l14 7v13.5M2 23l7-3.5V12"/></svg>
      Bentonville 3D <small class="micro">Study 02</small></div>
    <nav class="micro" aria-label="Other galleries"><a href="index.html">City atlas</a><a href="pass1.html">Districts</a></nav>
  </div>
  <div class="head"><h1>Inside <i>Bentonville</i></h1>
    <nav class="tabs" aria-label="Interior galleries">
      <a data-section="tour" href="#tour-classroom">Room tour<small>37</small></a>
      <a data-section="compare" href="#compare-bhs">Before &amp; after<small>08</small></a>
      <a data-section="cycles" href="#cycles-classroom">Blender<small>06</small></a>
    </nav>
  </div>
</header>
<main>__SLIDES__</main>
<nav class="navigation active" aria-label="View controls">
  <div class="count"><span class="micro" id="page"></span>
    <select aria-label="Jump to an interior view" id="pick">__OPTIONS__</select>
  </div>
  <div class="steer"><button id="prev" aria-label="Previous view" aria-keyshortcuts="ArrowLeft"><b aria-hidden="true">←</b><span> Previous</span></button>
  <button id="next" aria-label="Next view" aria-keyshortcuts="ArrowRight"><span>Next </span><b aria-hidden="true">→</b></button></div>
</nav>
<nav class="active" id="strip" aria-label="Gallery thumbnails"></nav>
<div id="announce" aria-live="polite" aria-atomic="true" style="height:1px;width:1px;position:absolute;overflow:hidden;clip-path:inset(100%)"></div>
<footer>
  <p>These interiors are original interpretations. Room sizes describe the models. Floor plans, furnishings and activities are illustrative.
  Use the left and right arrow keys to browse. On a touch screen, swipe a single view or drag the divider between paired views.</p>
  <nav aria-label="Credits and data"><a href="../CREDITS.md">Credits</a><a href="../SOURCES.md">Data sources</a></nav>
</footer><script>__JS__</script></body></html>
"""


def document():
    groups = {'tour': 'Room tour', 'compare': 'Before and after', 'cycles': 'Blender'}
    sections = []
    options = []
    inventory = list(slides())
    for section, text in groups.items():
        options.append(f'<optgroup label="{text}">')
        for i, item in enumerate(inventory, 1):
            group, key, _, place, title, _, _, _ = item
            if group != section:
                continue
            sections.append(page(*item, i))
            label = title if group == 'compare' else f'{place} · {title}'
            options.append(f'<option value="{key}">{i:02d}  {escape(label)}</option>')
        options.append('</optgroup>')
    return (PAGE.replace('__SLIDES__', '\n'.join(sections)).replace('__OPTIONS__', '\n'.join(options))
            .replace('__CSS__', CSS).replace('__JS__', JS))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.urls, self.images, self.views, self.options, self.ranges = set(), [], [], [], [], 0

    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        if 'id' in at:
            assert at['id'] not in self.ids
            self.ids.add(at['id'])
        if tag == 'img':
            assert at['alt'] and at['src'].startswith('../docs/inside/')
            self.images.append(at['src'])
        if tag == 'a':
            self.urls.append(at['href'])
        if tag == 'input' and at.get('type') == 'range':
            self.ranges += 1
        if tag == 'article':
            self.views.append(at['id'])
        if tag == 'option':
            self.options.append(at['value'])


def check(html, strict):
    links = Links()
    links.feed(html)
    links.close()
    assert links.options == links.views and len(links.views) == 51
    assert len(links.images) == len(set(links.images)) == 59
    assert links.ranges == 8
    assert set(links.images).issubset(links.urls)
    for url in links.urls:
        if url.startswith('#'):
            assert url[1:] in links.ids
        elif url not in links.images:
            assert (OUT.parent / url).is_file(), url
    if not strict:
        return
    from PIL import Image
    hashes = set()
    for url in links.images:
        path = OUT.parent / url
        data = path.read_bytes()
        digest = hashlib.sha256(data).digest()
        assert digest not in hashes, url
        hashes.add(digest)
        with Image.open(path) as image:
            image.load()
            assert image.mode == 'RGB' and image.format == 'JPEG', url
            if '/tour/' in url:
                assert image.size == (1200, 750), (url, image.size)
            elif '/cycles/' in url:
                assert image.width * 5 == image.height * 8 and image.width >= 900, (url, image.size)
            else:
                assert image.size == (960, 600), (url, image.size)
            assert max(hi-lo for lo, hi in image.getextrema()) > 50, url
    print('Verified 51 interior views, 59 distinct JPEGs, 8 before/after controls, anchors and source links')


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions for this command')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check the saved gallery and all rendered images')
    args = parser.parse_args()
    html = document()
    if args.check:
        assert OUT.read_text(encoding='utf-8') == html, 'Rebuild the interior gallery'
        check(html, True)
    else:
        check(html, False)
        OUT.write_text(html, encoding='utf-8')
        print('Built gallery/interiors.html')


if __name__ == '__main__':
    main()
