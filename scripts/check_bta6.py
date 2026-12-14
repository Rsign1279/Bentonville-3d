"""Validate the shipped loader's Vite build, real textures, WebGL and Rapier over loopback."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT/'.tmp/p6/bta6-probe'
DEST = ROOT/'.tmp/p6/export'


class Files(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def main():
    ART.mkdir(exist_ok=True,parents=True)
    os.environ.update(HOME=str(ART),TMPDIR=str(ROOT/'.tmp'))
    subprocess.run(['npm','--prefix','streaming','run','build'],cwd=ROOT,check=True)
    # Serve exactly the package layout without persisting generated JS in the distribution.
    shutil.copytree(ROOT/'streaming/dist',ART/'dist',dirs_exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Files,directory=DEST)) as server,sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run',
            '--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport=dict(width=960,height=540))
        page.set_default_timeout(90000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(e.stack or str(e)))
        page.on('console',lambda m:errors.append(m.text[:700]) if m.type=='error' or any(n in m.text for n in
            ('Shader Error','GL_INVALID_','CONTEXT_LOST','INVALID_OPERATION','VALIDATE_STATUS false')) else None)
        page.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
        origin='http://127.0.0.1:'+str(server.server_port)
        def built(route):
            path=route.request.url.removeprefix(origin+'/loader/dist/')
            route.fulfill(path=ART/'dist'/path)
        page.route(origin+'/loader/dist/**',built)
        page.goto(origin+'/loader/dist/index.html',wait_until='domcontentloaded')
        manifest=json.loads((DEST/'manifest.json').read_bytes())
        for i,s in enumerate(manifest['spawns']):
            if i:
                page.locator('select').select_option(s['id'])
            page.wait_for_function('id=>document.body.dataset.error || document.body.dataset.spawn===id',arg=s['id'])
            assert not errors,errors
            draws=int(page.locator('body').get_attribute('data-draws'))
            assert draws>0
            page.screenshot(path=ART/(s['id']+'.jpg'),quality=82)
            print(s['id'],draws,'draws',page.locator('output').inner_text(),flush=True)
        assert not errors,errors
        print('Validated',manifest['id'],'using Chromium',browser.version)
        browser.close()
        server.shutdown()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    main()
