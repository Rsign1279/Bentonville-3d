"""Walk all three local galleries on desktop and at phone widths using Chromium."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
import shutil
from threading import Thread
from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def check(page, root):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    for name, count in [('index',37),('pass1',25),('interiors',51)]:
        page.goto(root + '/gallery/' + name + '.html')
        if name=='index':
            assert page.locator('nav button').count()==count
            links=page.locator('header a').evaluate_all("nodes=>nodes.map(a=>a.getAttribute('href'))")
            assert links==['pass1.html','interiors.html','tide.html','campuses.html','world.html','entries.html']
        else:
            assert page.locator('article').count()==count
            assert page.locator('input[type=range]').count()==(6 if name=='pass1' else 8)
        page.evaluate("Array.from(document.images, img => img.loading='eager')")
        sliders=0
        for i in range(count):
            page.wait_for_function('[...document.images].every(img=>img.complete && img.naturalWidth>0)',timeout=10000)
            if name=='index':
                assert page.locator('#pick').evaluate('(e)=>e.selectedIndex')==i
            else:
                active=page.locator('article:not([hidden])')
                assert active.count()==1
                assert page.locator('article').nth(i).is_visible()
                slider=active.locator('input[type=range]')
                if slider.count():
                    sliders+=1
                    for v in (0,100,50):
                        slider.evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input'))}",v)
                        assert active.locator('.frame').evaluate("e=>e.style.getPropertyValue('--cut')")==f'{v}%'
            for width in [1360,768,390,320]:
                page.set_viewport_size({'width':width,'height':900})
                assert page.evaluate('document.body.scrollWidth')<=width,(name,i,width)
            page.keyboard.press('ArrowRight')
        if name=='pass1':
            assert sliders==6
            for tag in ('compare-square-walk','tour-amazeum','night-sandbox'):
                page.goto(root + '/gallery/pass1.html#' + tag)
                page.locator('#'+tag).wait_for(state='visible',timeout=5000)
        if name=='interiors':
            assert sliders==8
            for tag in ('tour-west-hall','compare-bhs','cycles-pool'):
                page.goto(root + '/gallery/interiors.html#' + tag)
                page.locator('#'+tag).wait_for(state='visible',timeout=5000)
        print(name, count,'plates passed at four widths',sliders,'comparison sliders')
    assert not errors,errors


if __name__ == '__main__':
    if not __debug__: raise RuntimeError('Run with assertions enabled')
    with ThreadingHTTPServer(('127.0.0.1',0),QuietHandler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever,daemon=True).start()
        b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM',shutil.which('chromium')),headless=True,
                           args=['--disable-dev-shm-usage','--disable-background-networking','--disable-gpu','--no-first-run','--disable-breakpad'])
        check(b.new_page(viewport={'width':1360,'height':940}),f'http://127.0.0.1:{server.server_port}')
        b.close()
        server.shutdown()
