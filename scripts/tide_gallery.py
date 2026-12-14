"""Generate the offline swimming gallery. Use --check for a full image and link audit."""
import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PAGE = 'gallery/tide.html'
SECTIONS = {'tour': 'Swim tour', 'compare': 'Before & after', 'cycles': 'Blender'}
# Slug, place, heading, field note, illustration, water menu destination.
VIEWS = {
    'tour': (
        ('tread', 'Community Center', 'At the surface',
         'Pause in the lane to tread water. The low viewpoint brings the floats level with your hands. Look for the ceiling lights reflected in the ripples.', 'ladder', 'pool'),
        ('stroke', 'Community Center', 'Into the stroke',
         'Move forward to begin a stroke. Breaststroke uses both hands together. Switch to freestyle for alternating reaches and a faster glide.', 'ladder', 'pool'),
        ('dive', 'Community Center', 'Below the ropes',
         'Dive toward the blue lane markings. Light bends through the moving surface and gathers into bright lines on the tiles. The air gauge tracks each dive.', 'rays', 'pool'),
        ('ladder', 'Community Center', 'Back on deck',
         'Two ladders lead up to the deck. Use Climb out to approach a clear edge. After leaving the water, the shine on the sleeves slowly fades.', 'ladder', 'pool'),
        ('lake', 'Lake Bentonville', 'Open water',
         'Head out from the shallows and look back toward the shoreline. The view through the water changes with the angle of the surface.', 'fish', 'lake'),
        ('shoal', 'Lake Bentonville', 'Among the fish',
         'Look between the stones and submerged branches for movement. The animals follow their own paths while the swimmer watches.', 'fish', 'lake'),
        ('creek', 'Bentonville', 'In the channel',
         'The narrow banks bring the creek bed into view. Follow the changes in light across the gravel as the channel bends.', 'rays', 'creek'),
        ('bank', 'Bentonville', 'The water’s edge',
         'Approach the bank at the surface. A clear landing gives the swimmer a place to climb onto dry ground and continue on foot.', 'rays', 'creek'),
    ),
    'compare': (
        ('pool', 'Community Center', 'Lap pool',
         'The original display surface becomes a recessed eight-lane pool. Look through the water for the lane markings and the lower rungs of the ladders.', 'ladder', 'pool'),
        ('lake', 'Osage Park', 'Lake Bentonville',
         'Compare the repeated wave pattern with the changing view through the surface. Use the far shoreline as a reference while moving the divider.', 'fish', 'lake'),
        ('jackson', 'Bentonville', 'Jackson Lake',
         'This second lake shares the water treatment. Follow the reflections toward the bank and compare the color of the foreground.', 'rays', 'jackson'),
        ('crystal_bridges', 'Museum grounds', 'Crystal Bridges',
         'From above, the water traces the bend between the museum buildings. Its position follows the mapped basin in both versions.', 'rays', 'lake'),
    ),
    'cycles': (
        ('lake', 'Lake Bentonville', 'An underwater garden',
         'Blender renders the lake bed with ribbon leaves, rounded stones and fallen timber. Sunfish move through the gaps in the plants.', 'fish', 'lake'),
        ('turtle', 'Lake Bentonville', 'Pond slider',
         'A closer view of the modeled turtle shows its shell and outstretched limbs. The species and placement are illustrative.', 'turtle', 'lake'),
        ('pool', 'Community Center', 'Across eight lanes',
         'The pool study uses a modeled depth of 2.15 metres and a length of 22.86 metres. The recessed basin extends below the deck in the Blender scene.', 'ladder', 'pool'),
    ),
}

# Line drawings made for this atlas. No external icons or fonts are loaded.
ILLUSTRATIONS = {
    'ladder': '''<path d="M61 63V20a8 8 0 0 0-16 0v8m49 34V20a8 8 0 0 0-16 0v8M61 32h33m-33 12h33m-33 12h33"/>
        <path d="M7 65q9-7 18 0t18 0t18 0t18 0t18 0t18 0t18 0M7 73q9-7 18 0t18 0t18 0t18 0t18 0t18 0"/>''',
    'rays': '''<path d="M7 21q9-7 18 0t18 0t18 0t18 0t18 0t18 0t18 0"/>
        <path d="M47 28 26 53m44-25L38 68m52-40L65 58m43-30L80 65"/>
        <path d="M7 75q13-17 43-7t50-5q18-9 33-4M119 66q-2-8-9-10m9 10q1-13 10-17m-10 16q-4-17 3-24"/>''',
    'fish': '''<path d="M27 42q34-37 76-5l21-14-4 18 4 18-21-13Q66 76 27 42Z"/>
        <path d="M51 27q11 15 0 28m9-31 9-12 17 15M60 59l14 10 8-14m-19-14 14-3-6 9ZM39 46l-9-1"/>
        <circle cx="41" cy="39" r="2" fill="currentColor"/><circle cx="17" cy="33" r="4"/><circle cx="25" cy="17" r="2.5"/>''',
    'turtle': '''<path d="M37 44c0-27 60-31 69-2-12 28-69 27-69 2Z"/>
        <path d="M38 41C22 29 14 37 12 44c7 6 15 3 26 2m67-3 13-3-13 8M50 27C46 20 34 20 34 8c10-1 26 5 31 14M47 56Q33 61 32 74q23-4 30-13M91 29q9-16 21-15l-10 23m-10 19q7 10 19 10l-9-17M53 41l9-9h15l12 10-10 10H62Zm0 0-16 3m25-12-2-9m17 9 2-8m10 18h17M79 52l2 9m-19-9-3 8"/>
        <circle cx="21" cy="40" r="1.4" fill="currentColor"/>''',
}
ICON = '''<svg aria-hidden="true" viewBox="0 0 32 32"><path d="M2 9l14-7 14 7v14l-14 7-14-7ZM2 9l14 7 14-7M16 16v14M9 12.5V6l14 7v13.5M2 23l7-3.5V12"/></svg>'''


def curves():
    return ''.join(
        f'<path d="M0 {i*5}C120 {80+i*3} 130 {-42+i*7} 243 {13+i*5}S400 {27+i*4} 476 {6+i*4}"/>'
        for i in range(13)
    )


def artwork(group, key):
    if group == 'compare':
        return [(key+'_before.jpg', 'Before'), (key+'_after.jpg', 'After')]
    return [(('cycles/' if group == 'cycles' else '') + key + '.jpg', 'Full size')]


def picture(root, filename):
    path = root / 'docs/tide' / filename
    assert path.is_file() and not path.is_symlink(), path
    assert path.resolve().is_relative_to((root / 'docs/tide').resolve()), path
    with Image.open(path) as im:
        im.load()
        assert im.format == 'JPEG' and im.mode == 'RGB', path
        assert im.width >= 900 and im.height >= 500 and im.width > im.height, path
        assert max(b-a for a,b in im.getextrema()) > 50, path
        size = im.size
    return size, sha256(path.read_bytes()).hexdigest()


def panel(root, group, entry, n):
    slug, location, title, caption, symbol, target = entry
    anchor = f'{group}-{slug}'
    images, sources, sizes = [], [], []
    pair = group == 'compare'
    for filename, label in artwork(group, slug):
        href = '../docs/tide/' + filename
        (w,h),digest = picture(root,filename)
        sizes.append((w,h))
        alt = escape(f'{location} · {title} · ' + (label if pair else 'Cycles render' if group=='cycles' else 'Sandbox view'))
        images.append(f'''<figure><img src="{href}" width="{w}" height="{h}" data-sha256="{digest}"
            alt="{alt}" decoding="async" draggable="false"><figcaption>{label}</figcaption></figure>''')
        sources.append(f'<a href="{href}" target="_blank" rel="noopener" aria-label="{alt} in a new tab">{label} ↗</a>')
    assert len(set(sizes)) == 1, anchor
    if pair:
        images.append(f'''<div class="slider js-only"><div class="rail"><b aria-hidden="true">‹ ›</b></div>
          <input type="range" min="0" max="100" value="50" aria-label="Show more of the earlier {escape(title)} image"></div>''')
    mode = {'tour':'Web sandbox','compare':'Before  /  After','cycles':'Blender · Cycles'}[group]
    return f'''<article id="{anchor}" data-section="{group}" aria-labelledby="name-{anchor}">
    <div class="visual">
      <div class="frame{' pair' if pair else ''}">{''.join(images)}</div>
      <div class="under"><span>{mode}</span><div>{''.join(sources)}</div></div>
    </div>
    <section class="card">
      <div class="where"><span>{escape(location)}</span><span>{n:02d} / 15</span></div>
      <h2 id="name-{anchor}">{escape(title)}</h2><p>{escape(caption)}</p>
      <div class="actions">
        <a class="visit" href="/#swim={target}" hidden>{'Swim here' if slug!='crystal_bridges' else 'Swim in the lake'} <span aria-hidden="true"><svg viewBox="0 0 12 12"><path d="M2 10L10 2H3m7 0v7"/></svg></span></a>
        <svg viewBox="0 0 140 84" aria-hidden="true">{ILLUSTRATIONS[symbol]}</svg>
      </div>
    </section>
    </article>'''


CSS = """
*{box-sizing:border-box}
:root{--ink:#eaf7ef;--dim:#9ebcb9;--rule:#345456;--sea:#80dfca;--deep:#0b262c;--mono:ui-monospace,'SFMono-Regular',Consolas,'Liberation Mono',monospace}
html{background:var(--deep);color:var(--ink);font:16px/1.5 system-ui,sans-serif;color-scheme:dark}
body{max-width:1520px;margin:0 auto;padding:0 clamp(16px,4.3vw,69px) 15px}
a{color:inherit;text-underline-offset:4px;text-decoration-color:var(--rule)}
a:hover{color:var(--sea);text-decoration-color:currentColor}
:focus-visible{outline:2px solid #ffe091;outline-offset:3px}
[hidden],html:not(.js) .js-only{display:none!important}
svg{fill:none;stroke:currentColor;stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round;display:block}
.top,.brand,.head,nav,.where,.actions,.under,footer{display:flex;align-items:center;justify-content:space-between;gap:15px}
.top,footer{color:var(--dim);font-size:13px}
.top{padding:14px 0;border-bottom:1px solid var(--rule)}
.top nav,footer nav{gap:22px}
.top a{text-decoration:none}
.brand{font-weight:700;color:var(--ink);gap:10px;font-size:16px;letter-spacing:-.04em}
.brand svg{width:28px;color:var(--sea)}
.brand small,.where,.under,.how,.pages,.tabs small{font:12px/1.3 var(--mono);text-transform:uppercase;letter-spacing:.09em}
.brand small{font-size:11px;padding-left:14px;margin-left:3px;color:var(--sea);border-left:1px solid var(--rule)}
.head{gap:24px;padding:16px 0 20px}
h1,h2{font:normal 68px/.98 Georgia,'DejaVu Serif',serif;letter-spacing:-.062em;margin:0}
h1 i{color:var(--sea);font-weight:normal}
.contours{width:40%;flex:1;min-width:0;color:#345c60;height:65px;stroke-width:1;mask-image:linear-gradient(90deg,transparent,#000 20% 80%,transparent)}
.tabs{align-self:flex-end;margin-bottom:4px;gap:clamp(19px,2.3vw,35px);font-size:15px;white-space:nowrap}
.tabs a{border-bottom:2px solid transparent;text-decoration:none;padding:7px 0;display:flex;align-items:baseline;gap:7px;color:var(--dim)}
.tabs a[aria-current],.tabs a:hover{color:var(--sea);border-color:currentColor}
.tabs small{font-size:10px}
article{display:grid;grid-template-columns:minmax(0,2.33fr) minmax(260px,1fr);gap:clamp(22px,3.3vw,50px)}
.visual,.card{min-width:0}
.frame{position:relative;background:#122f36;overflow:hidden;touch-action:pan-y}
figure{margin:0}
.frame img{display:block;width:100%;height:auto;user-select:none}
figcaption{font:13px var(--mono);padding:5px}
.js figcaption{display:none}
.js .pair figure:first-child{position:absolute;inset:0;z-index:1;clip-path:inset(0 calc(100% - var(--cut)) 0 0)}
.slider{position:absolute;inset:0;z-index:2}
.slider input{width:100%;height:100%;opacity:0;margin:0;position:absolute;inset:0;cursor:ew-resize;touch-action:pan-y}
.slider:focus-within{outline:3px solid #ffe091;outline-offset:-3px}
.rail{position:absolute;top:0;bottom:0;left:var(--cut);width:2px;transform:translateX(-50%);background:#f4fffc;box-shadow:0 0 7px #08292f}
.rail b{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font:24px/1 system-ui;white-space:pre;color:var(--deep);background:var(--sea);border:2px solid #eafffb;border-radius:100%;width:44px;height:44px;text-align:center;padding-top:5px}
.under{font-size:11px;letter-spacing:.07em;color:var(--dim);padding-top:11px}
.under a+a{margin-left:19px}
.under a{color:var(--ink)}
.card{display:flex;flex-direction:column;border-top:1px solid var(--rule);padding:19px 0 25px}
.where{color:var(--sea);font-size:11px;gap:3px;flex-wrap:wrap}
.where span+span{color:var(--dim);white-space:nowrap}
h2{font-size:clamp(42px,4vw,63px);line-height:1.05;text-wrap:balance;margin:.78em 0 .36em}
p{margin:0}
.card p{font-size:clamp(16px,1.28vw,19px);line-height:1.57;color:#c6dad6;max-width:39ch;text-wrap:pretty}
.actions{margin-top:auto;padding-top:20px;align-items:flex-end}
.actions svg{width:clamp(87px,9vw,139px);color:var(--sea);stroke-width:1.7;margin-left:auto}
.visit{font-size:14px;white-space:nowrap;color:var(--deep);background:var(--sea);font-weight:650;padding:11px 15px;border-radius:24px;text-decoration:none}
.visit span{padding-left:7px}.visit span svg{width:11px;display:inline;vertical-align:baseline;color:currentColor;stroke-width:1.5}
.visit:hover{color:var(--deep);background:#c1fced}
.controls{border-top:1px solid var(--rule);padding:13px 0 11px;margin-top:18px}
.controls>div{display:flex;align-items:center;gap:10px;min-width:0}
.how,.pages{font-size:11px;color:var(--dim)}
.how{letter-spacing:.045em;text-align:right}
button,select{font:14px/1.3 system-ui,sans-serif;border:1px solid var(--rule);color:var(--ink);background:var(--deep);height:40px;border-radius:22px;cursor:pointer}
button{font-size:20px;width:48px;flex:none}
button:hover,select:hover{border-color:var(--sea);color:var(--sea)}
select{padding:0 13px;min-width:0;width:clamp(233px,25vw,405px)}
#strip{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(74px,1fr);scroll-padding:4px;scrollbar-width:thin;scrollbar-color:var(--rule) transparent;overflow-x:auto;gap:8px;padding:4px 4px 9px}
#strip a{position:relative;opacity:.64}
#strip a[aria-current],#strip a:hover,#strip a:focus{opacity:1}
#strip a[aria-current]{outline:2px solid var(--sea);outline-offset:2px}
#strip img{display:block;width:100%;aspect-ratio:8/5;object-fit:cover;height:auto}
#strip span{position:absolute;bottom:0;left:0;padding:1px 4px;font:10px/1.4 var(--mono);background:#0b262cd9;color:white}
#strip [aria-current] span{background:var(--sea);color:#06242a}
footer{border-top:1px solid var(--rule);padding:13px 0;align-items:baseline;gap:24px;line-height:1.4;margin-top:9px}
footer nav{white-space:nowrap;flex-wrap:wrap;gap:14px}
footer p{max-width:87ch}
.sr{position:absolute;clip-path:inset(100%);width:1px;height:1px;overflow:hidden}
@media(min-width:881px) and (max-height:820px){
 body{max-width:1240px}.top{padding:8px 0}.head{padding:9px 0 14px}h1{font-size:54px}.contours{height:48px}
 h2{font-size:44px;margin-top:.53em}.card{padding-top:13px}.card p{font-size:16px}
 .controls{padding:9px 0 7px;margin-top:10px}
}
@media(max-width:990px){
 .head{gap:13px}h1{font-size:53px}.tabs{font-size:14px}
 article{grid-template-columns:minmax(0,1.95fr) minmax(227px,1fr);gap:20px}
 .card{padding:12px 0 20px}.where{font-size:10px;letter-spacing:.05em}
 h2{font-size:34px;margin-top:.6em}.card p{font-size:14px;line-height:1.45}
 .visit{font-size:13px;padding:10px 12px}.actions{gap:7px;padding-top:16px}.actions svg{width:68px}
 .how{font-size:10px}.controls{gap:8px}footer{flex-wrap:wrap;gap:10px}
}
@media(max-width:760px){
 .top{padding:11px 0}.top nav{gap:12px}.brand{font-size:14px;gap:5px}.brand svg{width:23px}.brand small{display:none}
 .head{flex-wrap:wrap;gap:5px 12px;padding:12px 0}
 h1{font-size:49px}.contours{height:43px}
 .tabs{width:100%;justify-content:flex-start;gap:23px;margin:0}.tabs a{padding:7px 0 5px;font-size:14px}
 article{display:block}.under{font-size:10px;padding-top:8px}
 .card{padding:15px 0 0;border:0;display:grid;grid-template-columns:1fr auto;gap:0 8px}
 .card p{max-width:65ch;font-size:15px;grid-column:1/-1}
 .where{font-size:11px;grid-column:1/-1}
 h2{font-size:clamp(32px,6vw,43px);margin:.22em 0 .28em;align-self:center}
 .actions{grid-column:2;grid-row:2;margin:0;padding:0;align-self:center}
 .actions svg{display:none}.visit{padding:8px 11px}.visit span{padding-left:2px}
 .controls{margin-top:13px;padding:10px 0}.controls>div{gap:6px}.controls .how{display:none}
 select{width:100%;padding:0 8px}.controls>div:first-child{flex:1}.pages{display:none}
 #strip{grid-auto-columns:85px}.rail b{width:36px;height:36px;font-size:21px;padding-top:3px}
}
@media(max-width:460px){
 .top{font-size:12px;gap:5px}.tabs{gap:12px;justify-content:space-between}.tabs small{display:none}
 .tabs a{font-size:13px}.under a+a{margin-left:10px}.under{letter-spacing:0}
 h2{font-size:30px}.visit{font-size:12px}.brand{font-size:13px}.brand svg{width:21px}
 .card p{font-size:14px}button{width:42px}
}
@media(max-width:375px){
 .top nav{gap:7px;font-size:11px}.brand svg{display:none}h1{font-size:44px}
 .where{font-size:10px}.tabs a{font-size:12px}.actions{grid-column:1/-1;grid-row:4;margin-top:11px}
 .visit{padding:9px 14px}.actions svg{display:block;width:60px}
}
@media print{
 html{background:white;color:black}.top,.head,.js-only,#strip,.under,.actions,footer{display:none!important}
 article,article[hidden]{display:block!important;break-before:page;break-inside:avoid}
 article:first-of-type{break-before:auto}.card{padding-top:6mm}h2{margin-top:.3em}
 .card p,.where,.where span+span{color:black;max-width:none}
 .js .pair figure:first-child{position:static;clip-path:none}.frame{background:none}
 .frame img{height:64mm;object-fit:contain}.js figcaption{display:block}
}
"""

JS = """
const one=(q,p=document)=>p.querySelector(q);
const all=(q,p=document)=>[...p.querySelectorAll(q)];
const pages=all('article'), tabs=all('.tabs a'), pick=one('#pick'), strip=one('#strip');
const pad=v=>String(v).padStart(2,'0');
let current=0;
function go(i){
  const next=pages[(i+pages.length)%pages.length];
  if(next===pages[current])return;
  try {history.pushState(null,'','#'+next.id);}
  catch {location.hash=next.id;}
  display();
}
const thumbs=pages.map((page,i)=>{
  const thumb=document.createElement('a'), index=document.createElement('span');
  const img=all('img',page).at(-1).cloneNode();
  const label=pick.options[i].text;
  img.alt='';img.loading='eager';img.decoding='sync';thumb.href='#'+page.id;thumb.title=label;
  thumb.setAttribute('aria-label',label);
  index.textContent=pad(i+1);thumb.append(img,index);strip.append(thumb);
  const range=one('input',page), frame=one('.frame',page);
  if(range){
    function split(){
      const n=Number(range.value);
      frame.style.setProperty('--cut',n+'%');
      range.setAttribute('aria-valuetext',n+'% before, '+(100-n)+'% after');
    }
    range.addEventListener('input',split);split();
  }else{
    let touch;
    frame.addEventListener('touchstart',e=>{touch=e.touches.length===1?e.touches[0]:null},{passive:true});
    frame.addEventListener('touchend',e=>{
      if(!touch||!e.changedTouches.length)return;
      const end=e.changedTouches[0],dx=end.clientX-touch.clientX,dy=end.clientY-touch.clientY;
      if(Math.abs(dx)>54 && Math.abs(dx)>Math.abs(dy)*1.5)go(i+(dx<0?1:-1));
      touch=null;
    },{passive:true});
  }
  if(/^https?:$/.test(location.protocol))one('.visit',page).hidden=false;
  return thumb;
});
function active(link,yes){
  if(yes)link.setAttribute('aria-current','page');
  else link.removeAttribute('aria-current');
}
function display(){
  current=Math.max(0,pages.findIndex(p=>p.id===location.hash.slice(1)));
  pick.selectedIndex=current;
  const selected=pages[current], mode=selected.dataset.section;
  for(const [i,p] of pages.entries()){
    p.hidden=i!==current;
    active(thumbs[i],i===current);
  }
  for(const tab of tabs)active(tab,tab.dataset.section===mode);
  const thumb=thumbs[current], box=thumb.getBoundingClientRect(), parent=strip.getBoundingClientRect();
  if(box.left<parent.left+4||box.right>parent.right-4)
    strip.scrollLeft+=box.left-parent.left+(box.width-parent.width)/2;
  one('.how').textContent=mode==='compare'?'Drag the divider or use arrow keys':'Use ← and → to browse';
  one('#announce').textContent=pick.options[current].text;
  document.title=one('h2',selected).textContent+' · Waterline · Bentonville 3D';
}
for(const anchor of [...tabs,...thumbs])anchor.addEventListener('click',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.shiftKey)return;
  e.preventDefault();go(pages.findIndex(p=>p.id===anchor.hash.slice(1)));
});
pick.addEventListener('change',()=>go(pick.selectedIndex));
one('#prev').onclick=()=>go(current-1);one('#next').onclick=()=>go(current+1);
addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,select'))return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    e.preventDefault();go(current+(e.key==='ArrowLeft'?-1:1));
  }
});
addEventListener('hashchange',display);addEventListener('popstate',display);
display();
"""

TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Waterline · Bentonville 3D</title>
<meta name="description" content="Swim at the Community Center and explore Bentonville’s lakes. Compare the model before and after the water update.">
<script>document.documentElement.classList.add('js')</script><style>__STYLE__</style></head>
<body>
<header>
  <div class="top">
    <div class="brand">__ICON__ Bentonville 3D <small>Study 03</small></div>
    <nav aria-label="Other galleries"><a href="index.html">City atlas</a><a href="pass1.html">Districts</a><a href="interiors.html">Interiors</a></nav>
  </div>
  <div class="head">
    <h1>Water<i>line</i></h1>
    <svg class="contours" viewBox="0 0 476 80" preserveAspectRatio="none" aria-hidden="true">__CURVES__</svg>
    <nav class="tabs" aria-label="Water gallery">__TABS__</nav>
  </div>
</header>
<main>__SLIDES__</main>
<nav class="controls js-only" aria-label="Browse views">
  <div><span class="pages">Jump to</span><select id="pick" aria-label="Choose a view">__OPTIONS__</select></div>
  <div class="how"></div>
  <div><button id="prev" aria-label="Previous view" aria-keyshortcuts="ArrowLeft">←</button>
    <button id="next" aria-label="Next view" aria-keyshortcuts="ArrowRight">→</button></div>
</nav>
<nav id="strip" class="js-only" aria-label="Thumbnails"></nav>
<div id="announce" class="sr" aria-live="polite" aria-atomic="true"></div>
<footer>
<p>These views show a simulation. Water depths, clarity and wildlife are illustrative. Local access and swimming conditions vary.</p>
<nav aria-label="Attribution"><a href="../CREDITS.md">Credits</a><a href="../SOURCES.md">Data sources</a></nav>
</footer>
<script>__JS__</script></body></html>
"""


def document(root=ROOT):
    articles, tabs, options = [], [], []
    for group, label in SECTIONS.items():
        first = VIEWS[group][0][0]
        tabs.append(f'<a href="#{group}-{first}" data-section="{group}">{escape(label)}<small>{len(VIEWS[group]):02d}</small></a>')
        options.append(f'<optgroup label="{escape(label)}">')
        for entry in VIEWS[group]:
            key, _, title, *_ = entry
            n = len(articles)+1
            articles.append(panel(root,group,entry,n))
            options.append(f'<option value="{group}-{key}">{n:02d} · {escape(title)}</option>')
        options.append('</optgroup>')
    return (TEMPLATE.replace('__SLIDES__','\n'.join(articles)).replace('__OPTIONS__','\n'.join(options))
            .replace('__TABS__','\n'.join(tabs)).replace('__STYLE__',CSS).replace('__JS__',JS)
            .replace('__CURVES__',curves()).replace('__ICON__',ICON))


class Ledger(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.files = set(), [], {}
        self.articles, self.options, self.sliders = [], [], []

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            assert a['id'] and a['id'] not in self.ids
            self.ids.add(a['id'])
        if tag=='article':
            self.articles.append(a['id'])
        elif tag=='a':
            self.refs.append(a['href'])
        elif tag=='option':
            self.options.append(a['value'])
        elif tag=='input':
            assert a['type']=='range' and a['aria-label'] and a['value']=='50'
            self.sliders.append(self.articles[-1])
        elif tag=='img':
            assert a['alt'] and a['src'].startswith('../docs/tide/') and a['src'] not in self.files
            self.files[a['src']]=a['data-sha256']


def check(root,html):
    ledger=Ledger()
    ledger.feed(html)
    ledger.close()
    assert len(ledger.articles)==15 and ledger.articles==ledger.options
    assert ledger.sliders==['compare-pool','compare-lake','compare-jackson','compare-crystal_bridges']
    assert len(ledger.files)==len(set(ledger.files.values()))==19
    assert set(ledger.files).issubset(ledger.refs)
    for ref in ledger.refs:
        if ref.startswith('#'):
            assert ref[1:] in ledger.ids
        elif ref.startswith('/#swim='):
            assert ref.split('=')[-1] in {'lake','pool','jackson','creek'}
        else:
            target=(root/'gallery'/ref).resolve()
            assert target.is_relative_to(root.resolve()) and target.is_file(),ref
            if ref in ledger.files:
                assert sha256(target.read_bytes()).hexdigest()==ledger.files[ref],ref
    print('Verified 15 water views, 19 distinct JPEG hashes, 4 comparison sliders and gallery paths')


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args=parser.parse_args()
    html=document()
    check(ROOT,html)
    out=ROOT/PAGE
    if args.check:
        assert out.read_bytes()==html.encode('utf-8'), 'Rebuild gallery/tide.html after changing images'
    else:
        out.write_text(html,encoding='utf-8')
        print('Built',PAGE)


if __name__=='__main__':
    main()
