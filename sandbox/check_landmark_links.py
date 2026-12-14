"""Boot the served viewer at each landmark and exercise the keyboard reset."""
from argparse import ArgumentParser
import os
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright
from check_campuses import ROOT, VIEWS, readings, settle, at_site


def check(browser, port, v, folder):
    failures, requests = [], []
    page=browser.new_page(viewport={'width':960,'height':600})
    page.set_default_timeout(150000)
    page.on('pageerror',lambda e: failures.append(str(e)))
    page.on('request',lambda r: requests.append(r.url.split('/')[-1]) if '/campus-' in r.url else None)
    page.on('response',lambda r: failures.append((r.url,r.status)) if r.status>=400 else None)
    page.goto(f'http://127.0.0.1:{port}/#campus='+v['id'],wait_until='domcontentloaded')
    page.wait_for_selector('#load',state='hidden')
    at_site(page,v,True)
    settle(page)
    assert page.locator('#campusEnter').is_visible()
    assert page.locator('#campusLight').input_value()==v['light']
    assert len(requests)==1 and requests[0].startswith('campus-'+v['site']+'-'),requests
    bearing=page.locator('#bearing')
    original=bearing.text_content()
    page.mouse.move(460,300)
    page.mouse.down()
    page.mouse.move(535,300,steps=2)
    page.mouse.up()
    settle(page)
    assert original!=bearing.text_content()
    page.keyboard.press('r')
    settle(page)
    at_site(page,v,True)
    assert original==bearing.text_content()
    page.screenshot(path=folder/(v['id']+'.jpg'))
    page.keyboard.press('l')
    page.wait_for_selector('#campusMenu[open]')
    page.keyboard.press('Escape')
    page.wait_for_selector('#campusMenu',state='hidden')
    assert not failures,failures
    page.close()
    print('LANDMARK LINK PASS',v['id'],original,requests[0],flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('--port',type=int,default=3000)
    args=cli.parse_args()
    folder=ROOT/'.tmp/p4/links'
    folder.mkdir(parents=True,exist_ok=True)
    os.environ.update(HOME=str(folder),TMPDIR=str(ROOT/'.tmp'))
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
             headless=True,args=['--disable-dev-shm-usage','--disable-background-networking',
               '--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader',
               '--enable-unsafe-swiftshader'])
        try:
            views=readings(ROOT/'reports/campuses.json')['views']
            assert tuple(v['id'] for v in views)==VIEWS
            for v in views:
                check(b,args.port,v,folder)
        finally:
            b.close()
