"""Capture the water gallery using actual viewer controls and exercise a creek landing."""
from http.server import ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import os, shutil,sys
from playwright.sync_api import sync_playwright
from check_visitors import Handler

base=Path(__file__).resolve().parents[1]
os.chdir(base)
folder=Path('.tmp/p3/capture').resolve()
folder.mkdir(parents=True,exist_ok=True)
os.environ.update(HOME=str(folder),TMPDIR=str(folder))
output=Path('docs/tide') if '--publish' in sys.argv else folder
output.mkdir(parents=True,exist_ok=True)
if not __debug__:raise RuntimeError('Enable Python assertions')
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.touch=False
Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%d/'%server.server_port
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=[
        '--disable-dev-shm-usage','--disable-background-networking','--disable-breakpad',
        '--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    p=browser.new_page(viewport={'width':1088,'height':680})
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text[:250]) if any(w in m.text for w in
         ('Shader Error','VALIDATE_STATUS false','GL_INVALID_','CONTEXT_LOST')) else None)
    p.set_default_timeout(150000)
    p.goto(url+('#swim=creek' if '--shore' in sys.argv else '#swim=pool'),wait_until='domcontentloaded')
    p.wait_for_selector('#load',state='hidden')
    def state(key):
        p.wait_for_selector('#swimDock[data-state="'+key+'"]')
    def shot(key):
        assert not errors,errors
        p.screenshot(path=output/(key+'.jpg'),quality=94)
        print('Captured',key,p.locator('#waterStatus').text_content(),p.locator('#depthRead').text_content(),flush=True)
    def wet():
        p.wait_for_selector('body.wet',state='attached')
        assert p.locator('#swimDock').is_hidden()
    def visit(key):
        p.locator('#swim').click()
        p.locator('#waterChoices button[data-id="'+key+'"]').click()
        state('tread')
    def dive(depth):
        p.keyboard.press('q')
        state('dive')
        p.wait_for_function("d=>parseFloat(document.getElementById('depthRead').textContent)>=d",arg=depth)
    if '--shore' not in sys.argv:
        state('tread')
        shot('tread')
        p.keyboard.press('t')
        p.keyboard.down('w')
        state('free')
        shot('stroke')
        p.keyboard.up('w')
        dive(.9)
        shot('dive')
        p.keyboard.press('x')
        wet()
        shot('ladder')
        p.locator('#leave').click()
        visit('lake')
        shot('lake')
        dive(.8)
        shot('shoal')
        p.keyboard.press('Escape')
        visit('creek')
    else:
        state('tread')
        p.keyboard.press('t')
    shot('creek')
    p.keyboard.press('x')
    wet()
    assert p.locator('#walk').get_attribute('aria-pressed')=='true'
    # Look back at the bank after climbing up, then re-enter on foot.
    p.mouse.move(940,315)
    p.mouse.down()
    p.mouse.move(155,334)
    p.mouse.up()
    p.wait_for_function("()=>document.getElementById('agl').textContent==='1.7 m'")
    shot('bank')
    p.keyboard.down('w')
    p.wait_for_selector('body.afloat',state='attached')
    p.keyboard.up('w')
    state('tread')
    print('SHORE WALK PASS',flush=True)
    assert not errors,errors
    browser.close()
    print('WATER CAPTURE PASS')
server.shutdown()
