"""Exercise city streets, woodlands and buildings with real UI inputs.

Use 'before .tmp/p5/before.html --publish' on the Pass 4 portable build,
'after --publish' on the new portable page. 'check' tests graphics settings,
lighting, camera modes and driving. 'preview' produces temporary photos.
Both accept either a staged sandbox (default) or an HTML path.
Use 'check --touch' for a portrait phone layout or 'preview --view central'
for just the East Central Avenue shot.
Unpublished evidence goes under .tmp/p5/qa/.
"""
from argparse import ArgumentParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from statistics import mean, median
from threading import Thread
import time

from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright
from check_campuses import ROOT, DAY, Local, capture, digest, metrics, probe, readings, settle

SCRATCH = ROOT / '.tmp/p5/qa'
VIEWS = [
    dict(id='twining', mode='drive', eye=[-1046, -5455, 39.43], target=[-1046, -5400, 39.43], street='Southwest Twining Road'),
    dict(id='central', mode='drive', eye=[1130, 866, 41.57], target=[1078, 866, 41.57], street='East Central Avenue'),
    dict(id='interstate', mode='drive', eye=[3257.23, 2192.51, 41.75], target=[3362, 2095, 42.99], street='I-49 / US 71'),
    dict(id='square', mode='walk', place='walmart_museum'),
    dict(id='yards', mode='walk', place='clarendon'),
    dict(id='hills', mode='fly', eye=[860, 4290, 71], target=[747, 5660, -165])
]
# All submissions, including post effects, trees and shadow redraws, count.
LIMITS = dict(calls=1550, faces=1350000)
PRIOR = readings(ROOT / 'reports/campus_after.json')['html_sha256']


def navigate(page, v):
    # Move the regular fly destination, then press Drive at that position.
    # The production driver resolves the nearest legal starting lane and yaw.
    page.locator('#fly').click()
    if v.get('place'):
        page.select_option('#place', v['place'])
    else:
        page.evaluate("""v=>{
          const a=window.explorer.sites.find(p=>p.id==='osage_park');
          a.position=v.eye;
          a.target=v.target;
        }""", v)
        page.select_option('#place', 'osage_park')
    if v['mode'] in ('drive', 'walk'):
        page.locator('#' + v['mode']).click()
    if v['id'] == 'interstate':
        page.locator('#freeway').click()
    settle(page)
    assert page.locator('#' + v['mode']).get_attribute('aria-pressed') == 'true', v
    if v['mode'] == 'drive':
        assert page.locator('#roadName').text_content() == v['street'], v
        assert page.locator('#mph').text_content() == '0'
    assert page.locator('#twilight').get_attribute('aria-pressed') == 'false'
    return page.locator('#bearing').text_content()


def quality(page, selection):
    page.locator('#graphics').click()
    page.wait_for_selector('#settings[open]')
    page.select_option('#quality', selection)
    chosen = 'low' if selection == 'auto' else selection
    page.wait_for_selector('#world[data-quality=' + chosen + ']')
    assert page.locator('#quality').input_value() == selection
    page.locator('#graphicsClose').click()
    page.wait_for_selector('#settings', state='hidden')
    settle(page)
    gl = metrics(page)
    cascades = int(page.locator('#world').get_attribute('data-cascades'))
    width, height = gl['width'], gl['height']
    if chosen == 'high':
        assert (width, height, cascades) == (960, 600, 2)
    elif chosen == 'ultra':
        assert (width, height, cascades) == (960, 600, 3)
    elif chosen == 'medium':
        assert (width, height, cascades) == (960, 600, 1)
    else:
        assert (width, height, cascades) == (576, 360, 0)
    return dict(quality=chosen, width=width, height=height, cascades=cascades)


def chase_view(page, chase):
    mode = 'chase' if chase else 'driver'
    page.wait_for_selector('#world[data-camera=' + mode + ']')
    settle(page)
    assert page.locator('#chase').is_visible()
    assert page.locator('#chase').get_attribute('aria-pressed') == str(chase).lower()
    return float(page.locator('#world').get_attribute('data-speed-fov'))


def controls(page, output, errors):
    # Exercise actual preset transitions while the road scene stays loaded.
    assert not page.locator('#chase').is_visible()
    prior = readings(ROOT / 'reports/world_before.json')['camera']
    for view in VIEWS:
        if view['mode'] != 'drive':
            continue
        page.locator('#graphics').click()
        page.locator(f"#settings [data-road={view['id']}]").click()
        page.wait_for_selector('#settings', state='hidden')
        assert abs(chase_view(page, True) - 48) < .01
        assert page.locator('#roadName').text_content() == view['street']
        assert page.locator('#bearing').text_content() == prior[view['id']]['bearing']
        print('Scenic drive', view['street'], flush=True)
    modes = {}
    for opt in ('low', 'medium', 'high', 'ultra', 'auto'):
        modes[opt] = quality(page, opt)
        values = probe(page, short=True)
        for key, cap in LIMITS.items():
            assert max(values[key]) <= cap, (opt, key, max(values[key]), cap)
            modes[opt][key] = max(values[key])
        print('Graphics', opt, modes[opt], flush=True)
        assert not errors, errors
    # Verify a real visual change, independent of the button label.
    levels = {}
    for label in ('day', 'night', 'morning'):
        if label == 'night':
            page.keyboard.press('n')
        if label == 'morning':
            page.locator('#twilight').click()
        key = 'night' if label == 'night' else 'day'
        page.wait_for_selector('#world[data-light=' + key + ']')
        settle(page)
        assert page.locator('#twilight').get_attribute('aria-pressed') == str(key == 'night').lower()
        photo = output / (label + '.jpg')
        capture(page, photo)
        with Image.open(photo) as im:
            levels[label] = round(ImageStat.Stat(im.convert('L')).mean[0], 2)
    assert min(levels['day'], levels['morning']) > levels['night'] + 15, levels
    print('Lighting', levels, flush=True)
    page.keyboard.press('c')
    chase_view(page, False)
    page.locator('#chase').click()
    rest = chase_view(page, True)
    page.keyboard.down('w')
    try:
        page.wait_for_function("()=>Number(document.getElementById('mph').textContent)>=15", timeout=60000)
        state = page.evaluate("""()=>({
            mph:Number(document.getElementById('mph').textContent),
            fov:Number(document.getElementById('world').dataset.speedFov)
        })""")
        assert state['mph'] >= 15 and rest + .05 < state['fov'] < rest + 10, state
    finally:
        page.keyboard.up('w')
    page.keyboard.down('Space')
    try:
        page.wait_for_function("()=>document.getElementById('mph').textContent==='0'", timeout=30000)
    finally:
        page.keyboard.up('Space')
    assert chase_view(page, True) < state['fov']
    print('Driving', rest, 'deg at rest,', state, 'at speed, then stopped', flush=True)
    page.locator('#walk').click()
    settle(page)
    assert not page.locator('#chase').is_visible()
    assert page.locator('#walk').get_attribute('aria-pressed') == 'true'
    assert not errors, errors
    return dict(graphics=modes, light=levels, at_rest=rest, driving=state)


def phone(page, output, errors):
    # Auto on a touch display, then force High and return to Auto. Confirm
    # preset controls are accessible and the lens changes for portrait.
    assert page.evaluate('matchMedia("(pointer:coarse)").matches')
    assert page.locator('#quality').input_value() == 'auto'
    auto = metrics(page)
    assert (auto['width'], auto['height']) == (292, 607), auto
    page.locator('#drive').tap()
    page.locator('#freeway').tap()
    assert abs(chase_view(page, True) - 62) < .01
    page.locator('#chase').tap()
    chase_view(page, False)
    page.locator('#chase').tap()
    chase_view(page, True)
    for option, actual in (('high', 'high'), ('auto', 'low')):
        page.locator('#graphics').tap()
        page.wait_for_selector('#settings[open]')
        page.select_option('#quality', option)
        page.locator('#graphicsClose').tap()
        page.wait_for_selector('#world[data-quality=' + actual + ']')
        settle(page)
        if actual == 'high':
            assert metrics(page)['width'] > auto['width']
        else:
            assert metrics(page) == auto
        page.screenshot(path=output / ('phone_' + option + '.jpg'))
    assert not errors, errors
    print('Phone', auto, flush=True)
    return dict(auto=auto)


def benchmark(page, errors, mode):
    gl = metrics(page)
    if mode in ('original', 'high'):
        assert all(gl[k] == val for k, val in DAY.items()), gl
    else:
        assert (gl['width'], gl['height']) == (576, 360), gl
    camera = {}
    print('Timing', mode, gl, flush=True)
    for view in VIEWS:
        key = view['id']
        heading = navigate(page, view)
        # Finish the initial render and let new material batches upload before
        # timing the two warmups and ten identical heading changes.
        page.screenshot(path=SCRATCH / f'{key}_{mode}.jpg')
        record = probe(page)
        if mode != 'original':
            settings = page.locator('#world').evaluate('''c => ({
                preset: c.dataset.quality, cascades: Number(c.dataset.cascades),
                lens: c.dataset.camera, fov: Number(c.dataset.speedFov),
                light: c.dataset.light, selection: document.getElementById('quality').value
            })''')
            preset = ('low', 0) if mode == 'auto' else ('high', 2)
            assert (settings['preset'], settings['cascades']) == preset, settings
            assert settings['selection'] == mode and settings['light'] == 'day'
            camera_mode = ('chase', 48) if view['mode'] == 'drive' else (view['mode'], 58)
            assert (settings['lens'], settings['fov']) == camera_mode, settings
            record['settings'] = settings
        for field, cap in LIMITS.items():
            assert max(record[field]) <= cap, (key, field, max(record[field]), cap)
        record['bearing'] = heading
        camera[key] = record
        print(mode, key, heading, round(record['median_ms'], 2), 'ms',
              max(record['calls']), 'calls', max(record['faces']), 'faces', flush=True)
        assert not errors, errors
    times = sorted(t for rec in camera.values() for t in rec['times'])
    assert len(times) == 60
    return dict(gl=gl, camera=camera, median_ms=median(times), mean_ms=mean(times), p90_ms=times[53])


def exercise(browser, url, args, output):
    errors = []
    screen = {'width': 390, 'height': 810} if args.touch else DAY
    page = browser.new_page(viewport=screen, device_scale_factor=1, has_touch=args.touch)
    page.set_default_timeout(180000)

    def record(problem):
        print('Browser error', problem, flush=True)
        errors.append(problem)

    page.on('pageerror', lambda e: record(e.stack or str(e)))
    problems = ('Shader Error', 'VALIDATE_STATUS false', 'GL_INVALID_', 'CONTEXT_LOST')
    page.on('console', lambda m: record(m.text[:700]) if any(k in m.text for k in problems) else None)
    begin = time.monotonic()
    page.goto(url, wait_until='domcontentloaded')
    page.wait_for_selector('#load', state='hidden')
    page.set_default_timeout(60000)
    settle(page)
    prior = args.phase == 'before'
    testing = args.phase in ('preview', 'check')
    report = dict(
        phase=args.phase, browser=browser.version, load_s=round(time.monotonic() - begin, 2),
        views=VIEWS, limits=LIMITS, shots={}, html_sha256=None if args.html is None else digest(args.html)
    )
    print('Loaded', args.phase, report['load_s'], flush=True)
    if prior:
        assert report['html_sha256'] == PRIOR
        report.update(benchmark(page, errors, 'original'))
    else:
        assert page.locator('#quality').input_value() == 'auto'
        page.wait_for_selector('#world[data-quality=low]')
        if args.phase == 'check':
            test = phone if args.touch else controls
            report.update(test(page, output, errors))
            page.close()
            return report
        if not testing:
            before = readings(ROOT / 'reports/world_before.json')
            assert before['html_sha256'] == PRIOR != report['html_sha256']
            assert before['views'] == VIEWS and before['browser'] == browser.version
            report['auto'] = benchmark(page, errors, 'auto')
        quality(page, 'high')
        if not testing:
            report.update(benchmark(page, errors, 'high'))
            assert report['gl'] == before['gl']
            for key, rec in before['camera'].items():
                for run in (report, report['auto']):
                    assert run['camera'][key]['bearing'] == rec['bearing'], key
    page.set_viewport_size({'width': 1280, 'height': 720})
    for view in VIEWS:
        key = view['id']
        if args.view and key not in args.view:
            continue
        heading = navigate(page, view)
        if not prior and view['mode'] == 'drive':
            assert abs(chase_view(page, True) - 48) < .01
        if not testing:
            assert heading == report['camera'][key]['bearing'], key
        result = capture(page, output / f'{key}_{args.phase}.jpg')
        assert (result['width'], result['height']) == (1280, 720)
        result['bearing'] = heading
        report['shots'][key] = result
        print('Photographed', key, heading, flush=True)
        assert not errors, errors
    page.close()
    return report


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    os.chdir(ROOT)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['before', 'after', 'preview', 'check'])
    parser.add_argument('html', nargs='?', type=Path)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--touch', action='store_true')
    parser.add_argument('--view', action='append', choices=[v['id'] for v in VIEWS])
    args = parser.parse_args()
    if args.touch and args.phase != 'check':
        parser.error('Touch mode runs with check.')
    if args.view and args.phase != 'preview':
        parser.error('Use --view with preview only.')
    if args.phase == 'before' and not args.html:
        parser.error('Supply the original portable HTML for before tests.')
    if args.phase == 'after' and not args.html:
        args.html = ROOT / 'packages/BentonvilleWalk.html'
    if args.phase in ('preview', 'check') and args.publish:
        parser.error('Previews and smoke tests are always temporary.')
    if args.html and not args.html.is_file():
        parser.error('Missing HTML page ' + str(args.html))
    os.environ.update(HOME=str(SCRATCH), TMPDIR=str(ROOT / '.tmp'))
    run = args.phase + ('_touch' if args.touch else '')
    output = SCRATCH / run
    output.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        server.html = args.html
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True, args=[
                '--disable-dev-shm-usage', '--disable-background-networking', '--no-first-run',
                '--disable-breakpad', '--use-gl=angle', '--use-angle=swiftshader',
                '--enable-unsafe-swiftshader'
            ]
        )
        try:
            data = exercise(browser, f'http://127.0.0.1:{server.server_port}/', args, output)
        finally:
            browser.close()
            server.shutdown()
    # A failed run should leave all published photos and timings untouched.
    if args.publish:
        gallery = ROOT / 'docs/world'
        gallery.mkdir(exist_ok=True, parents=True)
        for key in data['shots']:
            src = output / f'{key}_{args.phase}.jpg'
            shutil.copyfile(src, gallery / src.name)
    path = (ROOT / 'reports' if args.publish else SCRATCH) / f'world_{run}.json'
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    if 'median_ms' in data:
        print(data['median_ms'], 'ms median', data['p90_ms'], 'ms p90', flush=True)
    print('WORLD PASS', args.phase, flush=True)


if __name__ == '__main__':
    main()
