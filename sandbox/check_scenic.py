"""Verify the public road launch URL, real cascades and the HDR water capture."""
from pathlib import Path
import os
import shutil
import argparse
from playwright.sync_api import sync_playwright
from check_campuses import settle

def verify(browser, url, sink):
    errors=[]
    page=browser.new_page(viewport={'width':800,'height':520})
    page.set_default_timeout(150000)
    page.on('pageerror',lambda e:errors.append(e.stack[:600]))
    page.on('console',lambda m:errors.append(m.text[:600]) if
            any(k in m.text for k in ('Shader Error','GL_INVALID_','CONTEXT_LOST','INVALID_OPERATION','VALIDATE_STATUS false')) else None)
    # Observe actual depth-pass resolutions. Do not change any material,
    # clear command, scene, profile, pose or shader for this test.
    page.add_init_script("""(()=>{
      window.shadowSizes=new Set();
      const p=WebGL2RenderingContext.prototype,viewport=p.viewport;
      p.viewport=function(x,y,w,h){
        if(w===h && w>=1024)window.shadowSizes.add(w);
        return viewport.apply(this,arguments);
      };
    })()""")
    page.goto(url+'#road=central&quality=high',wait_until='domcontentloaded')
    page.wait_for_selector('#load',state='hidden')
    page.wait_for_selector('#world[data-camera="chase"][data-cascades="2"][data-quality="high"]')
    settle(page)
    assert page.locator('#roadName').text_content()=='East Central Avenue'
    sizes=page.evaluate('Array.from(window.shadowSizes)')
    assert {1536,2048}.issubset(sizes),sizes
    page.screenshot(path=sink/'central.jpg')
    assert not errors,errors
    print('SCENIC PASS Central Avenue, 2 shadow maps',sizes,flush=True)
    page.locator('#walk').click()
    page.locator('#swim').click()
    page.locator('#waterChoices [data-id=lake]').click()
    page.wait_for_selector('#swimDock[data-state="tread"]')
    settle(page)
    page.screenshot(path=sink/'lake.jpg')
    page.keyboard.press('q')
    page.wait_for_function("parseFloat(document.getElementById('depthRead').textContent) >= .8")
    page.screenshot(path=sink/'dive.jpg')
    page.keyboard.press('e')
    page.wait_for_selector('#swimDock[data-state="tread"]')
    assert page.locator('#world').get_attribute('data-quality')=='high'
    assert not errors,errors
    page.close()
    print('HDR WATER PASS High, lake, dive, surface',flush=True)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Enable assertions')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--port',type=int,default=3000)
    output=Path('.tmp/p5/scenic')
    output.mkdir(exist_ok=True,parents=True)
    url='http://127.0.0.1:'+str(ap.parse_args().port)+'/'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True,args=['--disable-dev-shm-usage','--disable-background-networking',
              '--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        try:verify(browser,url,output)
        finally:browser.close()
