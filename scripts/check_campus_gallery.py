"""Exercise the seven-view gallery directly from disk with networking disabled.

Requires Playwright and Chromium. No user photos, GIS cache or local server
are required. The chooser receives a copy of an existing project render.
"""
import os
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
VIEWS = [
    ('crystal_dusk', 'Crystal Bridges', 1.5),
    ('crystal_day', 'Crystal Bridges', 1.5),
    ('bcc_entry', 'Bentonville Community Center', 1366/768),
    ('bcc_pool', 'Bentonville Community Center', 1366/768),
    ('bhs_aerial', 'Bentonville High School', 1823/1367),
    ('bhs_entry', 'Bentonville High School', 864/648),
    ('west_court', 'Bentonville West High School', 2048/926)
]


def exercise(page, root, snapshots=None):
    origin = 'http://127.0.0.1/'
    url = origin + 'gallery/campuses.html'
    files = root / 'docs' / 'campuses'
    names = {files / suffix for key, _, _ in VIEWS
             for suffix in (key + '_before.jpg', key + '_after.jpg', 'cycles/' + key + '.jpg')}
    assets = {origin + path.relative_to(root).as_posix(): path for path in names}
    assets[url] = root / 'gallery' / 'campuses.html'
    allowed = set(assets)
    errors = []
    requested = set()

    def request(r):
        if r.url.startswith('blob:'):
            return
        path = r.url.split('#')[0]
        if r.method != 'GET' or path not in allowed:
            errors.append((r.method, path))
        requested.add(path)

    def serve(route):
        # Avoid a file URI dependency on managed browsers. Interception
        # reads only these 22 local files. No HTTP server is listening.
        target = route.request.url.split('#')[0]
        if target not in assets:
            errors.append(('unexpected route', target))
            return route.abort()
        route.fulfill(path=assets[target])

    page.route('**/*', serve)
    page.on('request', request)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    page.add_init_script("""
        window.liveBlobs = new Set();
        const make = URL.createObjectURL.bind(URL);
        const drop = URL.revokeObjectURL.bind(URL);
        URL.createObjectURL = file => {
            const id = make(file);
            window.liveBlobs.add(id);
            return id;
        };
        URL.revokeObjectURL = id => {
            window.liveBlobs.delete(id);
            drop(id);
        };
    """)
    page.goto(url)
    page.set_default_timeout(6000)
    loc = page.locator
    assert loc('#strip a').count() == 7
    for link in loc('.mast a').all():
        target = link.get_attribute('href')
        assert target in {'index.html', 'tide.html', 'interiors.html', 'campuses.html'}
        assert (root / 'gallery' / target).is_file()
    assert loc('input[type=file]').count() == 1
    assert not loc('form,iframe,script[src],object,embed').count()

    def decoded(selector):
        return loc(selector).evaluate("""async img => {
            await img.decode();
            return [img.naturalWidth, img.naturalHeight];
        }""")

    def verify(i, width, mode='after', photo=False):
        key, title, ratio = VIEWS[i]
        page.wait_for_function("n=>document.querySelector('#position').textContent===n", arg=f'{i+1:02d}')
        assert loc('#title').inner_text() == title
        assert loc('#strip [aria-current]').get_attribute('href') == '#' + key
        assert loc('#detail').inner_text() and loc('#scene').inner_text()
        assert loc('[aria-pressed=true]').get_attribute('data-mode') == mode
        actual = loc('#reference').get_attribute('src')
        if photo:
            assert actual.startswith('blob:') and loc('#source').inner_text() == f'Photo {i+1:02d}'
            decoded('#reference')
        else:
            assert actual == '../docs/campuses/' + key + '_before.jpg'
            x, y = decoded('#reference')
            assert abs(x/y-ratio) < .01
        suffix = 'cycles/' + key if mode == 'cycles' else key + '_' + mode
        assert loc('#model').get_attribute('src') == '../docs/campuses/' + suffix + '.jpg'
        x, y = decoded('#model')
        assert abs(x/y-ratio) < .01 and x >= 500, (key, mode, x, y)
        assert loc('#remove').is_visible() == loc('[data-mode=before]').is_visible() == photo
        assert page.evaluate('liveBlobs.size') == int(photo)
        assert page.evaluate('document.documentElement.scrollWidth') == width, (width, key)
        left, right = [loc(s).bounding_box() for s in ('#left', '#right')]
        assert abs(left['width']/left['height'] - ratio) < .01
        assert abs(left['height'] - right['height']) < 2
        if width > 660:
            assert abs(left['y'] - right['y']) < 1
            assert left['x'] + left['width'] < right['x']
        else:
            assert left['width'] > width * .81
            assert left['y'] + left['height'] < right['y']
        for selector in ('#choose', '[data-mode=after]', '[data-mode=cycles]', '#prev', '#next'):
            rect = loc(selector).bounding_box()
            assert 0 <= rect['x'] < rect['x'] + rect['width'] <= width, (selector, rect)

    def choose(image):
        with page.expect_file_chooser() as event:
            loc('#choose').click()
        assert not event.value.is_multiple()
        event.value.set_files(image)
        if image.get('mimeType') == 'image/jpeg':
            loc('#remove').wait_for(state='visible')

    fixture = dict(name='test-render.jpg', mimeType='image/jpeg',
                   buffer=(files / 'west_court_before.jpg').read_bytes())
    for width in (1440, 768, 390, 320):
        page.set_viewport_size({'width': width, 'height': 930})
        for i in range(7):
            verify(i, width)
            if snapshots and i in (0, 3, 6):
                page.evaluate('scrollTo(0,0)')
                page.screenshot(path=snapshots / f'gallery-{width}-{i}.jpg', full_page=True)
            loc('[data-mode=cycles]').click()
            verify(i, width, 'cycles')
            loc('[data-mode=after]').click()
            choose(fixture)
            verify(i, width, photo=True)
            loc('[data-mode=before]').click()
            verify(i, width, 'before', True)
            page.keyboard.press('ArrowRight')
        verify(0, width)
        loc('#prev').click()
        verify(6, width)
        loc('#next').click()
        verify(0, width)
        for source in ('#left', '#right'):
            loc(source).click()
            assert loc('dialog').is_visible()
            decoded('dialog img')
            assert loc('dialog img').get_attribute('alt') == loc(source + ' img').get_attribute('alt')
            page.keyboard.press('Escape')
            loc('dialog').wait_for(state='hidden')

    loc('#strip a').nth(2).click()
    verify(2, 320)
    page.keyboard.press('ArrowLeft')
    verify(1, 320)
    page.go_back()
    verify(2, 320)
    page.goto(url + '#west_court')
    verify(6, 320)
    choose(fixture)
    previous = loc('#reference').get_attribute('src')
    choose(fixture)
    page.wait_for_function("u=>document.querySelector('#reference').src!==u", arg=previous)
    verify(6, 320, photo=True)
    choose(dict(name='invalid.svg', mimeType='image/svg+xml', buffer=b'<svg/>'))
    loc('#warning').wait_for(state='visible')
    verify(6, 320, photo=True)
    loc('#remove').click()
    verify(6, 320)
    assert loc('#warning').is_hidden()
    assert page.evaluate('localStorage.length + sessionStorage.length') == 0
    assert not errors, errors
    assert requested == allowed, requested ^ allowed
    print('LANDMARK GALLERY PASS   7 views · 21 renders · 4 widths · offline photo comparison and cleanup')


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
