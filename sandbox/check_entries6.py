"""Exercise sidewalk approaches without selecting the room or using Enter."""
import argparse, json, os, shutil, sys, time
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from check_campuses import Local, ROOT, capture, digest, settle
from PIL import Image, ImageChops, ImageStat
import check_world

def run(page,output,ids,errors,high,photos,touch):
    page.set_default_timeout(120000)
    page.on('pageerror',lambda e:(errors.append(str(e)),print('JS error',e.stack[:540],flush=True)))
    page.on('console',lambda m: print('Console',m.text[:300],flush=True) if m.type=='error' else None)
    page.wait_for_selector('#load',state='hidden')
    assert not errors,errors
    print('Loaded')
    if high:
        check_world.quality(page,'high')
        page.set_viewport_size({'width':1184,'height':666})
        settle(page)
    results=[]
    world=page.locator('#world')
    for j,i in enumerate(ids):
        if j:
            page.locator('#buildings').click()
            page.locator('#number').fill(str(i))
            page.locator('#approach').click()
        settle(page)
        assert world.get_attribute('data-approach')==str(i),(i,page.locator('#msg').text_content())
        assert page.locator('#inside').is_hidden()
        record={'id':i}
        print('Front',i,flush=True)
        if photos:
            record['outside']=capture(page,output/(str(i)+'-outside.jpg'))
            page.keyboard.press('h')
            settle(page)
            if page.locator('#fly').get_attribute('aria-pressed')=='true':
                record['street']=capture(page,output/(str(i)+'-street.jpg'))
                page.locator('#buildings').click()
                page.locator('#number').fill(str(i))
                page.locator('#approach').click()
                settle(page)
        if touch:
            box=page.locator('#joy').bounding_box()
            def stick(forward):
                x,y=box['x']+box['width']/2,box['y']+box['height']/2
                page.mouse.move(x,y)
                page.mouse.down()
                page.mouse.move(x,y+forward*box['height']*.43,steps=3)
            stick(-1)
        else:page.keyboard.down('w')
        try:page.wait_for_selector(f'#world[data-interior="{i}"]',timeout=40000)
        finally:
            if touch:page.mouse.up()
            else:page.keyboard.up('w')
        settle(page)
        panel=page.locator('#inside')
        assert panel.is_visible() and panel.get_attribute('data-kind')
        record['type']=panel.get_attribute('data-kind')
        print('Entered',i,record['type'],flush=True)
        if photos:
            record['inside']=capture(page,output/(str(i)+'-inside.jpg'))
        assert page.locator('#lamp').is_visible()
        if touch:page.locator('#lamp').click()
        else:page.keyboard.press('i')
        settle(page)
        assert page.locator('#lamp').get_attribute('aria-pressed')=='false'
        if j==0 and photos:
            dark=output/(str(i)+'-lights.jpg')
            record['lights']=capture(page,dark)
            with Image.open(output/(str(i)+'-inside.jpg')) as a,Image.open(dark) as b:
                delta=ImageStat.Stat(ImageChops.difference(a,b)).mean
                assert sum(delta)>10,delta
        if touch:page.locator('#lamp').click()
        else:page.keyboard.press('i')
        assert page.locator('#lamp').get_attribute('aria-pressed')=='true'
        if touch:stick(1)
        else:page.keyboard.down('s')
        try:page.wait_for_selector('#inside',state='hidden',timeout=35000)
        finally:
            if touch:page.mouse.up()
            else:page.keyboard.up('s')
        assert page.locator('#walk').get_attribute('aria-pressed')=='true'
        assert not errors,errors
        print('Exit',i,flush=True)
        results.append(record)
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ids',nargs='*',type=int,default=[17449,17424,17971,17526])
    p.add_argument('--portable',action='store_true')
    p.add_argument('--touch',action='store_true')
    p.add_argument('--low',action='store_true')
    p.add_argument('--photos',action='store_true')
    p.add_argument('--publish',action='store_true')
    args=p.parse_args()
    scratch=ROOT/'.tmp/p6'/('touch' if args.touch else 'street')
    scratch.mkdir(exist_ok=True,parents=True)
    os.environ.update(HOME=str(scratch),TMPDIR=str(ROOT/'.tmp'))
    with ThreadingHTTPServer(('127.0.0.1',0),Local) as server,sync_playwright() as pw:
        server.html=ROOT/'packages/BentonvilleWalk.html' if args.portable else None
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=[
          '--disable-dev-shm-usage','--disable-background-networking','--no-first-run','--disable-breakpad',
          '--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':390,'height':810} if args.touch else {'width':960,'height':600},has_touch=args.touch)
        errors=[]
        page.on('pageerror',lambda e:print('Page:',str(e)[:325]))
        page.goto(f'http://127.0.0.1:{server.server_port}/#door={args.ids[0]}',wait_until='domcontentloaded',timeout=120000)
        try:results=run(page,scratch,args.ids,errors,not args.low,args.photos,args.touch)
        except Exception:
            print('Status',page.locator('#status').text_content(),page.locator('#msg').text_content())
            page.screenshot(path=scratch/'failure.jpg')
            raise
        browser.close()
    if args.publish:
        assert args.photos and not args.low and args.portable
        path=ROOT/'docs/entries'
        path.mkdir(exist_ok=True)
        for item in results:
            for picture in ('outside','inside','lights','street'):
                if picture in item:
                    name=str(item['id'])+'-'+picture+'.jpg'
                    shutil.copyfile(scratch/name,path/name)
        (ROOT/'reports/entries_gallery.json').write_text(json.dumps(dict(photos=results,html=digest(server.html)),indent=2)+'\n')
    print('ENTRY WALK PASS',len(results),'touch' if args.touch else 'desktop','portable' if args.portable else 'served')
if __name__=='__main__':main()
