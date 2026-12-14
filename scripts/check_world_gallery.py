"""Check all world gallery renders, controls and layouts without a web server."""
import os
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIEWS = (
    ('twining', 'Southwest Twining Road', '002°', True),
    ('central', 'East Central Avenue', '272°', True),
    ('interstate', 'I-49 / US 71', '133°', False),
    ('square', 'Bentonville Square', '256°', True),
    ('yards', 'Clarendon Heights', '036°', False),
    ('hills', 'Slaughter Pen hills', '355°', True),
)


def exercise(page, root=ROOT, snapshots=None):
    origin = 'http://127.0.0.1/'
    url = origin + 'gallery/world.html'
    entries = {'gallery/world.html'}
    for key, _, _, has_cycles in VIEWS:
        entries.update(f'docs/world/{key}_{phase}.jpg' for phase in ('before', 'after'))
        if has_cycles:
            entries.add(f'docs/world/cycles/{key}.jpg')
    assets = {origin + name: root/name for name in entries}
    for path in assets.values():
        assert path.is_file(), path
    requests = set()
    errors = []

    # Fulfil only the exact local files listed above. No server is listening.
    def serve(route):
        path = route.request.url.split('#')[0]
        if route.request.method != 'GET' or path not in assets:
            errors.append(('unexpected request', route.request.method, path))
            route.abort()
            return
        requests.add(path)
        route.fulfill(path=assets[path])

    page.route('**/*', serve)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    page.set_default_timeout(6000)
    page.goto(url)
    loc = page.locator
    assert not loc('form,iframe,script[src],object,embed,input[type=file]').count()
    assert loc('#strip a').count() == len(VIEWS)
    assert loc('#cycles button').count() == 4
    for link in loc('.mast a').all():
        target = link.get_attribute('href')
        assert target in {'index.html', 'interiors.html', 'tide.html', 'campuses.html', 'world.html'}
        assert (root/'gallery'/target).is_file()

    def image(selector, name, cycles=False):
        item = loc(selector)
        assert item.get_attribute('src') == '../docs/world/' + name + '.jpg'
        size = item.evaluate('async im=>{await im.decode(); return [im.naturalWidth, im.naturalHeight]}')
        assert size == ([1200, 675] if cycles else [1280, 720]), (name, size)
        assert item.get_attribute('alt')

    def selected(i, width):
        key, title, bearing, cycles = VIEWS[i]
        page.wait_for_function('s=>document.getElementById("title").textContent===s', arg=title)
        assert loc('#strip [aria-current]').get_attribute('href') == '#'+key
        assert loc('#number').text_content() == f'{i+1:02d}'
        assert bearing in loc('#scene').text_content()
        assert loc('[aria-pressed=true]').get_attribute('data-mode') == 'split'
        assert loc('[data-mode=cycles]').is_visible() == cycles
        assert loc('#split').is_visible()
        image('#before', key+'_before')
        image('#after', key+'_after')
        assert page.evaluate('document.documentElement.scrollWidth') == width, (width, key)
        frame = loc('#view').bounding_box()
        assert abs(frame['width']/frame['height']-16/9) < .01

    def divider(amount):
        rule = loc('#rule').bounding_box()
        frame = loc('#view').bounding_box()
        x = rule['x']+rule['width']/2
        fraction = (x-frame['x'])/frame['width']
        assert abs(fraction-amount) < .01, (amount, fraction)
        assert abs(int(loc('#split').input_value())/100-amount) < .01

    for width in (1440, 960, 390, 320):
        page.set_viewport_size({'width': width, 'height': 925})
        selected(0, width)
        if snapshots:
            page.screenshot(path=snapshots/f'gallery-{width}.jpg', full_page=True)
        for i, (key, _, _, cycles) in enumerate(VIEWS):
            selected(i, width)
            loc('#split').press('Home')
            divider(0)
            loc('#split').press('End')
            divider(1)
            loc('#split').press('ArrowLeft')
            divider(.99)
            loc('#split').fill('42')
            divider(.42)
            for phase in ('before', 'after', 'cycles') if cycles else ('before', 'after'):
                loc(f'[data-mode={phase}]').click()
                assert loc('[aria-pressed=true]').get_attribute('data-mode') == phase
                assert loc('#split').is_hidden() and loc('#rule').is_hidden()
                value = loc('#view').evaluate('v=>v.style.getPropertyValue("--cut")')
                assert value == ('100%' if phase == 'before' else '0%')
                if phase == 'cycles':
                    image('#after', 'cycles/'+key, True)
            loc('[data-mode=split]').click()
            divider(.42)
            page.keyboard.press('ArrowRight')
        selected(0, width)

    page.set_viewport_size({'width': 1280, 'height': 900})
    loc('#prev').click()
    selected(5, 1280)
    loc('#next').click()
    selected(0, 1280)
    frame = loc('#view').bounding_box()
    page.mouse.move(frame['x']+frame['width']*.42, frame['y']+frame['height']/2)
    page.mouse.down()
    page.mouse.move(frame['x']+frame['width']*.68, frame['y']+frame['height']/2, steps=5)
    page.mouse.up()
    divider(.68)
    loc('#strip a').nth(1).click()
    selected(1, 1280)
    divider(.42)
    page.go_back()
    selected(0, 1280)
    divider(.68)
    for mode in ('before', 'after', 'cycles'):
        loc(f'[data-mode={mode}]').click()
        loc('.expand').click()
        assert loc('dialog').is_visible()
        image('#large', 'cycles/twining' if mode == 'cycles' else 'twining_'+mode, mode == 'cycles')
        page.keyboard.press('Escape')
        assert loc('dialog').is_hidden()
    for button, key in zip(loc('#cycles button').all(), [v[0] for v in VIEWS if v[3]], strict=True):
        button.click()
        image('#large', 'cycles/'+key, True)
        loc('#close').click()
    page.goto(url+'#square')
    selected(3, 1280)
    page.goto(url+'#invalid-view')
    selected(0, 1280)
    assert not errors, errors
    assert requests == set(assets), requests ^ set(assets)
    assert page.evaluate('localStorage.length + sessionStorage.length') == 0
    print('WORLD GALLERY PASS   6 comparisons · 4 Cycles renders · 4 widths · keys, swipe, zoom and local routes')


def run(root=ROOT, snapshots=None):
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get('CHROMIUM', shutil.which('chromium')),
            headless=True, args=['--disable-dev-shm-usage', '--disable-background-networking',
                                 '--disable-gpu', '--no-first-run', '--disable-breakpad'])
        try:
            exercise(browser.new_page(offline=True), root.resolve(), snapshots)
        finally:
            browser.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    run()
