"""Replay fixed camera moves and time synchronized WebGL frames on the offline city."""
from pathlib import Path
import os,sys,json,threading,statistics,math,time,hashlib,shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
os.chdir(Path(__file__).resolve().parents[1])
out=Path('docs/inside')
out.mkdir(exist_ok=True)
stage=sys.argv[1]
assert stage in ('before','after')
tmp=Path('.tmp/indoor-'+stage).resolve()
tmp.mkdir(exist_ok=True)
os.environ.update(HOME=str(tmp),TMPDIR=str(tmp))
html=Path(sys.argv[2] if len(sys.argv)>2 else 'packages/BentonvilleWalk.html')
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.send_header('Content-Length',str(html.stat().st_size))
        self.end_headers()
        with html.open('rb') as f:shutil.copyfileobj(f,self.wfile)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':960,'height':600})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(150000)
    start=time.monotonic()
    page.goto('http://127.0.0.1:%s/'%server.server_port,wait_until='domcontentloaded')
    page.wait_for_selector('#load',state='hidden')
    def settle():
        page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))')
    settle()
    gl=page.evaluate("""() => {
      const c=document.querySelector('#world'),g=c.getContext('webgl2'),ext=g.getExtension('WEBGL_debug_renderer_info');
      return {width:g.drawingBufferWidth,height:g.drawingBufferHeight,renderer:ext?g.getParameter(ext.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)};
    }""")
    report=dict(phase=stage,browser=browser.version,gl=gl,load_s=round(time.monotonic()-start,2),html_sha256=hashlib.sha256(html.read_bytes()).hexdigest(),camera={})
    print(report,flush=True)
    def run(name, number,perf=True):
        page.locator('#buildings').click()
        page.fill('#number',str(number))
        page.locator('#lookup button').click()
        page.wait_for_selector('#inside:visible')
        settle()
        assert str(f'{number:,}') in page.locator('#insideType').inner_text()
        print(name,page.locator('#shellName').inner_text())
        if stage=='after':
            assert page.locator('#inside').get_attribute('data-kind')
            assert int(page.locator('#inside').get_attribute('data-actors'))>0
        page.screenshot(path=out/(name+'_'+stage+'.jpg'),quality=92)
        assert not errors,errors
        if not perf:
            page.locator('#leave').click()
            return
        result=page.evaluate("""async () => {
          const c=document.querySelector('#world'),gl=c.getContext('webgl2');
          const sample=new Uint8Array(4),t=[],calls=[],faces=[];
          let n=0,f=0;
          const saved={};
          for(const k of ['drawElements','drawElementsInstanced','drawArrays','drawArraysInstanced']){
           saved[k]=gl[k];
           gl[k]=function(...a){n++;f+=(k.includes('Elements')?a[1]:a[2])*(k.endsWith('Instanced')?a[a.length-1]:1)/3;return saved[k].apply(this,a)};
          }
          const next=()=>new Promise(done=>requestAnimationFrame(()=>{gl.readPixels(2,2,1,1,gl.RGBA,gl.UNSIGNED_BYTE,sample);done(performance.now());}));
          let prev=await next();
          for(let i=0;i<12;i++){
            n=0;f=0;
            window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
            const now=await next();
            window.dispatchEvent(new KeyboardEvent('keyup',{key:'ArrowRight',bubbles:true}));
            if(i>=2){t.push(Math.round((now-prev)*10)/10);calls.push(n);faces.push(Math.round(f));}
            prev=now;
          }
          Object.assign(gl,saved);
          return {times:t,calls,faces};
        }""")
        assert min(result['calls'])>0,result
        result['median_ms']=statistics.median(result['times'])
        result['p90_ms']=sorted(result['times'])[8]
        report['camera'][name]=result
        print(name,result,flush=True)
        page.locator('#leave').click()
        settle()
    for key,number in [('bhs',10),('west',17412),('bcc',17339),('home',17397),('library',2),('bridges',16)]:
        run(key,number)
    run('cafe',5685,False)
    run('museum',1,False)
    assert not errors,errors
    report['median_ms']=statistics.median(x for c in report['camera'].values() for x in c['times'])
    Path('reports/indoor_'+stage+'.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',stage,report['median_ms'],flush=True)
    browser.close()
server.shutdown()
