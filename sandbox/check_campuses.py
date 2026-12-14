"""Compare camera-matched sandbox builds and visit the four landmark interiors.

Run before/after to time a standalone HTML build served alone on loopback.
Use check to visit the live multi-file build or preview for quick captures.
Output stays under .tmp/p4/bench
unless --publish is supplied. For the before run supply the pass 3 HTML path.
"""
from argparse import ArgumentParser
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import shutil
from statistics import median
from threading import Thread
import time

from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT/'.tmp/p4/bench'
NAMES = {
    16: ('Crystal Bridges', 'gallery', 3),
    17339: ('Bentonville Community Center', 'welcome', 5),
    10: ('Bentonville High School', 'classroom', 7),
    17412: ('Bentonville West High School', 'classroom', 7),
}
DAY = {'width': 960, 'height': 600}
# One geometry batch per material, with headroom for culling at tile edges.
LIMITS = {'calls': 1550, 'faces': 1350000}
ADDED = {'calls': 128, 'faces': 130000}
VIEWS = ('crystal_dusk', 'crystal_day', 'bcc_entry', 'bcc_pool',
         'bhs_aerial', 'bhs_entry', 'west_court')


class Local(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.server.html is None:
            self.directory = str(ROOT/'.tmp/sandbox-public')
            return super().do_GET()
        if self.path != '/':
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.send_header('Content-Length', str(self.server.html.stat().st_size))
        self.end_headers()
        with self.server.html.open('rb') as f:
            shutil.copyfileobj(f, self.wfile)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def readings(path):
    return json.loads(path.read_text())


def settle(page):
    page.evaluate("""() => new Promise(done => requestAnimationFrame(
        () => requestAnimationFrame(() => requestAnimationFrame(() => done(true)))))""")


def metrics(page):
    return page.evaluate("""() => {
      const g=document.querySelector('#world').getContext('webgl2');
      const e=g.getExtension('WEBGL_debug_renderer_info');
      return {width:g.drawingBufferWidth,height:g.drawingBufferHeight,
              renderer:e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)};
    }""")


# Drive the normal pointer capture handler a fixed distance per frame. The
# timestamps include GPU work, readback and browser scheduling. Counting uses
# actual submitted indices including instance multipliers and additional passes.
PROBE = """async ([x,y,offsets]) => {
  const c=document.getElementById('world'),gl=c.getContext('webgl2');
  const times=[],calls=[],faces=[],headings=[],pixel=new Uint8Array(4);
  const saved={};
  let count=0,submitted=0;
  for(const k of ['drawElements','drawElementsInstanced','drawArrays','drawArraysInstanced']){
    saved[k]=gl[k];
    gl[k]=function(...a){
      count++;
      if(a[0]===gl.TRIANGLES)
        submitted+=(k.includes('Elements')?a[1]:a[2])*(k.endsWith('Instanced')?a[a.length-1]:1)/3;
      return saved[k].apply(this,a);
    };
  }
  const frame=()=>new Promise(done=>requestAnimationFrame(()=>{
    gl.readPixels(2,2,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    done(performance.now());
  }));
  try{
    let last=await frame();
    for(let i=0;i<offsets.length;i++){
      count=0;
      submitted=0;
      c.dispatchEvent(new PointerEvent('pointermove',{pointerId:1,pointerType:'mouse',
         buttons:1,clientX:x+offsets[i],clientY:y,bubbles:true}));
      const now=await frame();
      if(i>=2){
        times.push(Math.round((now-last)*10)/10);
        calls.push(count);
        faces.push(Math.round(submitted));
        headings.push(document.getElementById('bearing').textContent);
      }
      last=now;
    }
    return {times,calls,faces,headings};
  }finally{
    Object.assign(gl,saved);
  }
}"""


def probe(page, short=False):
    w, h = page.viewport_size.values()
    x, y = w//2, h//2
    assert page.evaluate('([x,y])=>document.elementFromPoint(x,y).id', [x,y]) == 'world'
    start = page.locator('#bearing').text_content()
    page.mouse.move(x, y)
    page.mouse.down()
    try:
        offsets = [8, 0] + ([8, 0] if short else [8, 16, 8, 0, -8, -16, -8, 0, 8, 0])
        values = page.evaluate(PROBE, [x,y,offsets])
    finally:
        page.mouse.up()
    assert len(set(values['headings'])) >= 2 and values['headings'][-1] == start, values
    for field in ('calls', 'faces', 'times'):
        assert min(values[field]) > 0, values
    values['median_ms'] = median(values['times'])
    values['p90_ms'] = sorted(values['times'])[math.ceil(.90*len(values['times']))-1]
    return values


def compare_budget(name, values, baseline=None):
    for key, cap in LIMITS.items():
        if baseline is not None:
            cap = min(cap, max(baseline[key]) + ADDED[key])
        used = max(values[key])
        assert used <= cap, (name, key, used, cap)


def at_site(page, view, authored=False):
    selector = '#world[data-campus="'+view['site']+'"]'
    if authored:
        selector += '[data-view="'+view['id']+'"]'
    page.wait_for_selector(selector)


def classic(page, view):
    # Reuse a destination on both builds. The release HTML stays unchanged.
    page.evaluate("""view=>{
      const v=window.explorer.sites.find(site=>site.id==='osage_park');
      v.position=view.eye;
      v.target=view.target;
    }""", view)
    page.select_option('#place', 'osage_park')
    settle(page)
    assert page.locator('#fly').get_attribute('aria-pressed') == 'true'
    assert page.locator('#twilight').get_attribute('aria-pressed') == 'false'
    return page.locator('#bearing').text_content()


def authored(page, view):
    page.locator('#campus').click()
    page.select_option('#campusView', view['id'])
    page.wait_for_selector('#campusView', state='hidden')
    at_site(page, view, True)
    page.wait_for_selector('#world[data-light="'+view['light']+'"]')
    settle(page)


def capture(page, path, clip=None):
    # Suppress floating controls for photography only. No projection, scene
    # or lighting changes occur between the displayed frame and the capture.
    clean = page.add_style_tag(content='body > :not(#world){visibility:hidden!important}')
    try:
        page.screenshot(path=path, quality=95, clip=clip)
    finally:
        clean.evaluate('e=>e.remove()')
    with Image.open(path) as im:
        assert im.mode == 'RGB' and min(im.size) > 480
        assert max(ImageStat.Stat(im).stddev) > 9, (path, 'Low contrast')
        return {'width': im.width, 'height': im.height, 'sha256': digest(path)}


def photograph(page, view, output, after):
    # The pass 3 lens is fixed. Match smaller vertical FOVs by centering a
    # browser capture on a larger viewport with the same optical center and
    # viewpoint. The new release selects the lens through its own view picker.
    w, h = 1280, round(1280/view['aspect'])
    path = output/(view['id']+('_after.jpg' if after else '_before.jpg'))
    if after:
        page.set_viewport_size({'width':w, 'height':h})
        authored(page, view)
        shot = capture(page, path)
        detail = probe(page, short=True)
        compare_budget(view['id'], detail)
        shot.update(light=view['light'], fov=view['fov'], draws=detail)
    else:
        ratio = math.tan(math.radians(view['fov']/2))/math.tan(math.radians(29))
        assert 0 < ratio <= 1, view
        x, y = round((w/ratio-w)/2), round((h/ratio-h)/2)
        size = {'width':w+2*x,'height':h+2*y}
        page.set_viewport_size(size)
        classic(page, view)
        shot = capture(page, path, {'x':x,'y':y,'width':w,'height':h})
        fov = math.degrees(2*math.atan(math.tan(math.radians(29))*h/size['height']))
        assert abs(fov-view['fov']) < .1
        shot.update(light='day', fov=round(fov,4), viewport=size)
    assert (shot['width'],shot['height']) == (w,h)
    return shot


def enter(page, view, touch):
    number = view['building']
    name, kind, count = NAMES[number]
    if number == 10:
        assert count == 7
        count += 2  # Original seven programs plus the stair hall and upper study.
    def activate(selector):
        item = page.locator(selector)
        item.tap() if touch else item.click()
    activate('#campusEnter')
    page.wait_for_selector('#inside.study')
    info = page.locator('#inside').evaluate("""e=>({
      kind:e.dataset.kind,visitors:Number(e.dataset.actors),
      label:document.getElementById('insideType').firstChild.textContent,
      name:document.getElementById('shellName').textContent,
      rooms:document.getElementById('rooms').options.length
    })""")
    zone = 'INTERIOR' if number == 16 else 'SAFE ZONE'
    assert info['label'] == f'{zone} · {number:,}' and name in info['name'], info
    assert info['kind'] == kind and info['rooms'] == count and info['visitors'] > 0, info
    activate('#leave')
    page.wait_for_selector('#inside', state='hidden')
    at_site(page, view, True)
    assert page.locator('#fly').get_attribute('aria-pressed') == 'true'
    return info


def illumination(page, view, output):
    # Verify visible changes on the canvas independently from the toolbar.
    # Preserve the same viewpoint when cycling the lights.
    readings = {}
    for light in ('day','dusk','night'):
        page.select_option('#campusLight',light)
        page.wait_for_selector('#world[data-light="'+light+'"]')
        at_site(page,view,True)
        settle(page)
        path = output/(view['site']+'_'+light+'.jpg')
        capture(page,path)
        with Image.open(path) as im:
            readings[light] = round(ImageStat.Stat(im.convert('L')).mean[0],3)
    assert readings['day'] > readings['dusk'] > readings['night'], readings
    print('Light sweep',view['site'],readings,flush=True)
    return readings


def depart(page):
    page.select_option('#place','vaughn')
    page.wait_for_function("() => !document.getElementById('world').dataset.campus")
    settle(page)
    assert page.locator('#campusEnter').is_hidden()
    assert not page.locator('#world').get_attribute('data-view')


def exercise(browser, url, views, args, output):
    testing = args.phase in ('check','preview')
    after = args.phase != 'before'
    errors = []
    page = browser.new_page(viewport={'width':390, 'height':810} if args.touch else DAY,
                            device_scale_factor=1.5 if args.touch else 1,
                            has_touch=args.touch, reduced_motion='reduce' if args.touch else 'no-preference')
    page.set_default_timeout(150000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:450]) if any(k in m.text for k in
            ('Shader Error','VALIDATE_STATUS false','GL_INVALID_','CONTEXT_LOST')) else None)
    begin = time.monotonic()
    page.goto(url, wait_until='domcontentloaded')
    page.wait_for_selector('#load', state='hidden')
    settle(page)
    report = dict(phase=args.phase, browser=browser.version, gl=metrics(page),
                  load_s=round(time.monotonic()-begin,2), views=views,
                  html_sha256=None if testing else digest(args.html),
                  camera={}, shots={}, entries={}, limits=LIMITS, added=ADDED)
    print('Loaded', report['gl'], report['load_s'], flush=True)
    if not testing:
        assert all(report['gl'][k] == v for k,v in DAY.items())
        if after:
            before = readings(ROOT/'reports/campus_before.json')
            for key in ('browser','gl','views'):
                assert report[key] == before[key], key
            assert report['html_sha256'] != before['html_sha256']
        else:
            assert report['html_sha256'] == readings(ROOT/'reports/tide_after.json')['html_sha256']
        for view in views:
            name = view['id']
            heading = classic(page, view)
            if after:
                at_site(page, view)
            page.screenshot(path=SCRATCH/(name+'_'+args.phase+'.jpg'), quality=93)
            record = probe(page)
            report['camera'][name] = record
            print('Daylight', name, heading, record['median_ms'], 'ms',
                  max(record['calls']), 'calls', max(record['faces']), 'triangles', flush=True)
            if after:
                original = before['camera'][name]
                assert record['headings'] == original['headings'], name
                compare_budget(name, record, original)
            assert not errors, errors
        times = sorted(t for c in report['camera'].values() for t in c['times'])
        assert len(times) == 70
        report.update(median_ms=median(times), p90_ms=times[62])
    for view in views:
        name = view['id']
        if args.phase == 'preview':
            page.set_viewport_size({'width':1280,'height':round(1280/view['aspect'])})
            authored(page,view)
            report['shots'][name] = capture(page,output/(name+'.jpg'))
            print('Preview', name, flush=True)
            assert not errors, errors
            continue
        if testing:
            authored(page, view)
        else:
            shot = photograph(page, view, output, after)
            report['shots'][name] = shot
            print('Photographed', name, shot['width'], shot['height'], flush=True)
        if after and view['site'] not in report['entries']:
            report['entries'][view['site']] = enter(page, view, args.touch)
            print('Visited', report['entries'][view['site']], flush=True)
            if testing:
                report.setdefault('lights',{})[view['site']]=illumination(page,view,output)
                depart(page)
        assert not errors, errors
    if args.phase=='preview':
        assert len(report['shots']) == len(VIEWS)
    elif after:
        assert len(report['entries']) == 4
    page.close()
    return report


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    os.chdir(ROOT)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['before','after','check','preview'])
    parser.add_argument('html', nargs='?', type=Path, default=Path('packages/BentonvilleWalk.html'))
    parser.add_argument('--touch', action='store_true')
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--views', type=Path, default=Path('reports/campuses.json'))
    args = parser.parse_args()
    testing = args.phase in ('check','preview')
    if testing and args.publish or args.phase != 'check' and args.touch:
        parser.error('Use --touch with check and --publish with before or after.')
    views = readings(args.views)['views']
    assert tuple(v['id'] for v in views) == VIEWS
    assert set(v['building'] for v in views) == set(NAMES)
    SCRATCH.mkdir(exist_ok=True, parents=True)
    # Keep Chromium socket names short even inside a nested verification clone.
    os.environ.update(HOME=str(SCRATCH), TMPDIR=str(ROOT/'.tmp'))
    output = ROOT/'docs/campuses' if args.publish else SCRATCH/(args.phase+('_touch' if args.touch else ''))
    output.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(('127.0.0.1',0), Local) as server, sync_playwright() as pw:
        server.html = None if testing else args.html
        Thread(target=server.serve_forever,daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
               headless=True,args=['--disable-dev-shm-usage','--disable-background-networking',
               '--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader',
               '--enable-unsafe-swiftshader'])
        try:
            report = exercise(browser, f'http://127.0.0.1:{server.server_port}/', views, args, output)
        finally:
            browser.close()
            server.shutdown()
    path = (ROOT/'reports' if args.publish else SCRATCH)/('campus_'+args.phase+('_touch' if args.touch else '')+'.json')
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print('CAMPUSES PASS', args.phase, 'touch' if args.touch else 'desktop',
          report.get('median_ms'), 'ms median', flush=True)


if __name__ == '__main__':
    main()
