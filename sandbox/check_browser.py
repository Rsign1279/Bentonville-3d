"""Exercise navigation and measurement in a clean, headless Chromium profile.

After npm run offline --prefix sandbox, use python sandbox/check_browser.py
for the served build or add --touch for the single-file mobile test.
"""
import os
import shutil
import sys
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

os.chdir(Path(__file__).resolve().parent.parent)
art=Path('.tmp/browser-tests')
art.mkdir(parents=True,exist_ok=True)
os.environ['TMPDIR']=str(art.resolve())
os.environ['HOME']=str(art.resolve())
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    local='--touch' in sys.argv
    if local:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path!='/':
                    self.send_error(404)
                    return
                scene=Path('packages/BentonvilleWalk.html')
                self.send_response(200)
                self.send_header('Content-Length',str(scene.stat().st_size))
                self.send_header('Content-Type','text/html')
                self.end_headers()
                self.wfile.write(scene.read_bytes())
    else:
        Handler=partial(SimpleHTTPRequestHandler,directory='.tmp/sandbox-public')
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    url='http://127.0.0.1:%d/'%server.server_port
    test='touch' if local else 'desktop'
    page=b.new_page(viewport={'width':390,'height':810} if local else {'width':1220,'height':760},has_touch=local)
    page.set_default_timeout(70000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def console(s):
        print(s.type,s.text[:260],flush=True)
        if 'VALIDATE_STATUS false' in s.text or 'Shader Error' in s.text or 'GL_INVALID_' in s.text:errors.append(s.text[:900])
    page.on('console',console)
    page.on('requestfailed',lambda r:print(r.url[:100],r.failure))
    start=time.time()
    page.goto(url,wait_until='domcontentloaded',timeout=80000)
    for i in range(140):
        if page.locator('#load').is_hidden():break
        if 'Unable' in page.locator('#loadingTitle').inner_text():
            print(page.locator('#status').inner_text());break
        page.wait_for_timeout(600)
    print('Loaded',time.time()-start,page.locator('#place option').count(),page.locator('#bearing').inner_text(),page.locator('#agl').inner_text(),errors,flush=True)
    assert page.locator('#load').is_hidden()
    page.wait_for_timeout(2600)
    def shot(k):
        page.screenshot(path=art/(test+k+'.jpg'),quality=86,timeout=60000)

    import json
    routes=json.loads(Path('reports/tours.json').read_text())
    assert page.locator('#place option:not([value^=tour_])').count()==44
    assert page.locator('#place option').count()==44+len(routes)
    assert len(routes)>=10 and {r['id'] for r in routes}==set(page.locator('#place option[value^=tour_]').evaluate_all('(a)=>a.map(x=>x.value)'))
    assert page.locator('#lot option').count()==73
    assert page.locator('#place').input_value()=='clarendon'
    go=lambda name:page.locator(name).tap() if local else page.locator(name).click()
    def flag(el):
        return not page.locator(el).is_hidden()
    def wait(t=450):
        page.wait_for_timeout(t)
        assert not errors, errors
    shot('clarendon')
    go('#twilight')
    wait()
    assert page.locator('#twilight').get_attribute('aria-pressed')=='true'
    shot('night')
    page.keyboard.press('n')
    wait()
    assert page.locator('#twilight').get_attribute('aria-pressed')=='false'
    go('#lots');wait()
    shot('lots')
    for lot in ('37','72') if not local else ('1',):
        page.select_option('#lot',lot)
        wait()
        print(page.locator('#inside').inner_text(),flush=True)
        assert flag('#inside') and 'Lot '+lot in page.locator('#shellName').inner_text()
        if lot=='37':
            assert 'frame' in page.locator('#shellNote').inner_text()
        if lot!='37':shot('home')
        go('#leave')
        assert not flag('#inside')
    page.select_option('#place','bcc')
    wait()
    shot('bcc')
    go('#enterBcc')
    wait()
    print('Indoor',page.locator('#shellName').inner_text(),page.locator('#agl').inner_text(),flush=True)
    assert 'Community Center' in page.locator('#shellName').inner_text()
    assert page.locator('#agl').inner_text()=='1.7 m'
    shot('bccroom')
    go('#glass')
    wait()
    if not local:
        page.keyboard.down('w')
        wait(1300)
        page.keyboard.up('w')
    go('#leave')
    page.select_option('#place','project2027_0')
    wait()
    assert flag('#record') and 'ESTIMATE' in page.locator('#year').inner_text()
    shot('estimate')
    page.select_option('#place','project2026_2')
    wait()
    assert flag('#record') and '2026' in page.locator('#year').inner_text()
    page.select_option('#place','square')
    wait()
    assert not flag('#record')
    if not local:
        page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
        shot('beforepick')
        page.mouse.click(420,284)
        wait(1000)
        shot('afterpick')
        assert flag('#enter')
        go('#enter')
        wait()
        print('Museum entry',page.locator('#shellName').inner_text())
        assert page.locator('#shellName').inner_text()=='Walmart Museum'
        page.keyboard.press('Escape')
        assert not flag('#inside')
    page.select_option('#place','clarendon')
    go('#walk');wait()
    shot('walk')
    assert page.locator('#agl').inner_text()=='1.7 m'
    go('#fly');wait()
    page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
    assert page.locator('#agl').inner_text()!='1.7 m'
    go('#buildings')
    assert flag('#directory')
    shot('directory')
    go('#survey')
    wait()
    assert flag('#inside') and not flag('#glass') and 'GROUND' in page.locator('#insideType').inner_text()
    print('Ground-only site',page.locator('#shellName').inner_text())
    shot('site')
    go('#aerial')
    page.evaluate('() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
    wait(1200)
    shot('above')
    assert page.locator('#agl').inner_text()!='1.7 m'
    vw, vh = (390,810) if local else (1220,760)
    if local:page.touchscreen.tap(vw//2,vh//2)
    else:page.mouse.click(vw//2,vh//2)
    wait(1000)
    print('survey pick',page.locator('#measure').inner_text())
    assert 'Unknown' in page.locator('#measure').inner_text()
    go('#enter')
    wait()
    assert 'GROUND' in page.locator('#insideType').inner_text()
    go('#leave')
    assert not flag('#inside')
    go('#buildings')
    page.fill('#number',page.locator('#number').get_attribute('max'))
    go('#lookup button')
    wait()
    assert 'Crystal Bridges' in page.locator('#shellName').inner_text()
    go('#leave')
    go('#buildings')
    go('#nearest')
    wait()
    assert flag('#inside') and flag('#glass') and 'OPEN SHELL' in page.locator('#insideType').inner_text()
    print('Nearest building',page.locator('#shellName').inner_text())
    go('#leave')
    page.select_option('#place','tour_west')
    wait()
    shot('west')
    go('#buildings')
    go('#nearest')
    wait()
    assert 'West High' in page.locator('#shellName').inner_text()
    go('#leave')
    # Exercise the same Drive controls in the hosted and touch builds.
    page.select_option('#place','square')
    go('#drive')
    wait()
    assert flag('#roadInfo') and not flag('#rise')
    assert page.locator('#drive').get_attribute('aria-pressed')=='true'
    assert page.locator('#roadName').inner_text()
    page.wait_for_function("document.getElementById('agl').textContent==='1.3 m'")
    assert page.locator('#agl').inner_text()=='1.3 m'
    go('#freeway')
    wait()
    assert 'I-49' in page.locator('#roadName').inner_text()
    assert page.locator('#mph').inner_text()=='0'
    if local:
        assert flag('#brake')
        joy=page.locator('#joy').bounding_box()
        x=joy['x']+joy['width']/2
        page.mouse.move(x,joy['y']+joy['height']/2)
        page.mouse.down()
        page.mouse.move(x,joy['y']+5)
    else:
        page.keyboard.down('w')
    page.wait_for_function("Number(document.getElementById('mph').textContent)>=2")
    if local:
        page.mouse.up()
        page.locator('#brake').hover()
        page.mouse.down()
    else:
        page.keyboard.up('w')
        page.keyboard.down('Space')
    page.wait_for_function("document.getElementById('mph').textContent==='0'")
    if local:page.mouse.up()
    else:page.keyboard.up('Space')
    shot('drive')
    print('Drive',page.locator('#roadInfo').inner_text(),flush=True)
    go('#reset')
    wait()
    assert flag('#roadInfo') and 'I-49' not in page.locator('#roadName').inner_text()
    go('#walk')
    page.wait_for_function("document.getElementById('walk').getAttribute('aria-pressed')==='true' && document.getElementById('agl').textContent==='1.7 m'")
    wait()
    assert not flag('#roadInfo') and page.locator('#agl').inner_text()=='1.7 m'
    if not local:
        page.keyboard.press('v')
        wait()
        assert flag('#roadInfo')
    else:
        go('#drive')
    page.select_option('#place','tour_west')
    wait()
    assert page.locator('#fly').get_attribute('aria-pressed')=='true'
    assert '700 m' in page.locator('#msg').text_content()
    go('#drive')
    wait()
    assert flag('#rise') and not flag('#roadInfo')
    print('PASS',test,errors,flush=True)
    assert not errors, errors
    b.close()
    server.shutdown()
    server.server_close()
