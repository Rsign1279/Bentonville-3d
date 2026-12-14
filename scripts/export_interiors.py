"""Export the same room meshes used in the visitor. Requires Chromium, Playwright, npm ci."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from threading import Thread
import hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
os.chdir(root)
tmp=root/'.tmp/p2/export'
tmp.mkdir(exist_ok=True,parents=True)
os.environ.update(TMPDIR=str(tmp),HOME=str(tmp))
out=root/'realtime/interiors'
tour=root/'docs/inside/tour'
for folder in [out,tour]:folder.mkdir(parents=True,exist_ok=True)
class Writer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.end_headers()
        self.wfile.write(b'<!DOCTYPE html><body></body>')
    def do_POST(self):
        name=self.path[1:]
        n=int(self.headers['Content-Length'])
        assert self.headers.get('Origin')=='http://127.0.0.1:'+str(self.server.server_port)
        assert re.fullmatch('[a-z-]+',name) and name==self.server.expected and 0<n<100_000_000
        bs=self.rfile.read(n)
        assert bs[:4]==b'glTF' and len(bs)==n
        (out/(name+'.glb')).write_bytes(bs)
        self.send_response(204)
        self.end_headers()
    def log_message(self,*args):pass
def read(n):return json.loads((root/'reports'/f'{n}.json').read_bytes())
subprocess.run(['sandbox/node_modules/.bin/esbuild','sandbox/export_studio.js','--bundle','--format=iife','--outfile='+str(tmp/'view.js')],check=True)
with HTTPServer(('127.0.0.1',0),Writer) as server, sync_playwright() as pw:
    Thread(target=server.serve_forever,daemon=True).start()
    b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=b.new_page(viewport={'width':1200,'height':750})
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text[:2000]) if m.type=='error' else None)
    page.goto('http://127.0.0.1:'+str(server.server_port))
    page.add_script_tag(path=str(tmp/'view.js'))
    names=read('interior_uses')['names']
    layout=read('interior_layouts')['layout']
    page.evaluate('([a,b])=>{window.names=a;window.layouts=b}',[names,layout])
    manifest={}
    for slug in page.evaluate('catalog'):
        if sys.argv[1:] and slug not in sys.argv[1:]:continue
        server.expected=slug
        result=page.evaluate('async name=>await preview(name,names,layouts,true)',slug)
        assert not errors,errors
        page.screenshot(path=tour/(slug+'.jpg'),quality=94)
        data=(out/(slug+'.glb')).read_bytes()
        assert len(data)>=2000
        manifest[slug]=dict(**result,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        print(slug,result['solids'],result['actors'],len(data),flush=True)
    if not sys.argv[1:]:
        assert len(manifest)==37
        Path('reports/interior_models.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=1)+'\n')
    b.close()
    server.shutdown()
