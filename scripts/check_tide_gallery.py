"""Exercise every water view, link, image, slider and mobile breakpoint in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
from threading import Thread

from playwright.sync_api import sync_playwright

from tide_gallery import PAGE, ROOT, VIEWS, check, document


class Local(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def exercise(page, url, snapshots=None):
    errors=[]
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status>=400 else None)
    page.goto(url)
    assert page.locator('article').count()==15
    assert page.locator('#strip a').count()==15
    page.evaluate('Array.from(document.images, i=>i.loading="eager")')
    page.wait_for_function('[...document.images].every(i=>i.complete && i.naturalWidth>0)',timeout=15000)
    page.evaluate('Promise.all([...document.images].map(i=>i.decode()))')
    assert page.locator('a[href="/#swim=lake"]:not([hidden])').count()>0
    ids=[f'{section}-{row[0]}' for section,entries in VIEWS.items() for row in entries]
    active=page.locator('article:not([hidden])')
    for width in [1360,768,390,320]:
        page.set_viewport_size({'width':width,'height':900})
        sliders=0
        for i,key in enumerate(ids):
            assert active.count()==1 and active.get_attribute('id')==key,(width,key,i)
            assert page.locator('#pick').input_value()==key
            assert page.locator('#strip [aria-current]').get_attribute('href')=='#'+key
            assert page.evaluate('document.documentElement.scrollWidth')<=width,(width,key)
            assert active.locator('.visit').is_visible()
            assert page.locator('#pick').bounding_box()['width']>=165,(width,key,'Jump menu clipped')
            frame=active.locator('.frame')
            assert frame.bounding_box()['width']>=width*.45
            slider=frame.locator('input')
            if slider.count():
                sliders+=1
                slider.focus()
                for move,expected in [('Home','0%'),('End','100%')]:
                    slider.press(move)
                    assert frame.evaluate("e=>e.style.getPropertyValue('--cut')")==expected
                    assert slider.get_attribute('aria-valuetext').startswith(expected)
                    assert active.get_attribute('id')==key
                slider.evaluate("e=>{e.value=50;e.dispatchEvent(new Event('input'));e.blur()}")
            if snapshots and i in [0,8,11,13]:
                page.evaluate('scrollTo(0,0)')
                page.screenshot(path=snapshots/f'{width}-{i}.jpg',quality=90,full_page=True)
            page.keyboard.press('ArrowRight')
        assert sliders==4
        assert active.get_attribute('id')==ids[0]
        page.locator('#prev').click()
        assert active.get_attribute('id')==ids[-1]
        page.locator('#next').click()
        assert active.get_attribute('id')==ids[0]
    for tab,tag in [('compare','compare-pool'),('cycles','cycles-lake'),('tour','tour-tread')]:
        page.locator(f'.tabs [data-section="{tab}"]').click()
        assert active.get_attribute('id')==tag
    page.select_option('#pick','tour-bank')
    assert active.get_attribute('id')=='tour-bank'
    page.locator('#strip a[href="#compare-jackson"]').click()
    assert active.get_attribute('id')=='compare-jackson'
    page.go_back()
    page.locator('#tour-bank').wait_for(state='visible')
    for tag in ('compare-crystal_bridges','tour-dive','cycles-turtle'):
        page.goto(url+'#'+tag)
        page.locator('#'+tag).wait_for(state='visible')
    assert not errors,errors
    print('WATER GALLERY PASS 15 views at four widths, 4 split controls, keyboard and link navigation')


def run(root=ROOT,snapshots=None):
    html=(root/PAGE).read_text(encoding='utf-8')
    assert html==document(root)
    check(root,html)
    handler=partial(Local,directory=str(root))
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM',shutil.which('chromium')),
              headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--disable-gpu',
                                  '--no-first-run','--disable-breakpad'])
        try:
            url=f'http://127.0.0.1:{server.server_port}/{PAGE}'
            exercise(browser.new_page(),url,snapshots)
        finally:
            browser.close()
            server.shutdown()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    run()
