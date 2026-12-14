"""Run precisely the same two-preset probe on either Pass 5 or Pass 6."""
import argparse,json,os,time,shutil
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import check_world as w

ROOT=w.ROOT
BASE=json.loads((ROOT/'reports/world_after.json').read_text())
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('phase',choices=('before','after'))
    ap.add_argument('html',nargs='?',type=Path,default=ROOT/'packages/BentonvilleWalk.html')
    args=ap.parse_args()
    w.SCRATCH=ROOT/'.tmp/p6'/args.phase
    w.SCRATCH.mkdir(parents=True,exist_ok=True)
    os.environ.update(HOME=str(w.SCRATCH),TMPDIR=str(ROOT/'.tmp'))
    sha=w.digest(args.html)
    assert (sha==BASE['html_sha256'])==(args.phase=='before')
    with ThreadingHTTPServer(('127.0.0.1',0),w.Local) as server,sync_playwright() as pw:
        server.html=args.html
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run',
            '--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport=w.DAY,device_scale_factor=1)
        errors=[]
        page.on('pageerror',lambda e:errors.append(e.stack or str(e)))
        page.on('console',lambda m:errors.append(m.text[:700]) if any(n in m.text for n in
            ('Shader Error','VALIDATE_STATUS false','GL_INVALID_','CONTEXT_LOST')) else None)
        page.set_default_timeout(180000)
        begin=time.monotonic()
        page.goto('http://127.0.0.1:'+str(server.server_port),wait_until='domcontentloaded')
        page.wait_for_selector('#load',state='hidden')
        w.settle(page)
        data=dict(html_sha256=sha,phase=args.phase,browser=browser.version,load_s=round(time.monotonic()-begin,2),
                  views=w.VIEWS,limits=w.LIMITS)
        assert not errors,errors
        print('Ready',data['load_s'])
        data['auto']=w.benchmark(page,errors,'auto')
        w.quality(page,'high')
        data.update(w.benchmark(page,errors,'high'))
        for k in BASE['camera']:
            for r in (data,data['auto']):
                assert r['camera'][k]['bearing']==BASE['camera'][k]['bearing']
        assert not errors,errors
        browser.close()
    for mode in ('auto','high'):
        r=data['auto'] if mode=='auto' else data
        print(mode,r['median_ms'],r['p90_ms'])
    (ROOT/'reports'/('entries_'+args.phase+'.json')).write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':
    main()
