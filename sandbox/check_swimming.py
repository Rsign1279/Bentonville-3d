"""Exercise swimming in the served city and the portable viewer.

Run python sandbox/check_swimming.py after npm run offline --prefix sandbox.
Add --touch to test the standalone HTML on a phone-sized touch viewport.
All interaction uses the displayed viewer controls and their public state.
"""
from argparse import ArgumentParser
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import shutil
from threading import Thread
from time import monotonic

from playwright.sync_api import sync_playwright

from check_visitors import BOUNDS, Handler


def exercise(page, url, touch):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:420]) if any(
        x in m.text for x in ('Shader Error', 'VALIDATE_STATUS false', 'GL_INVALID_', 'CONTEXT_LOST')
    ) else None)
    page.set_default_timeout(125000)
    page.goto(url + '#inside=17339/pool', wait_until='domcontentloaded')
    page.wait_for_selector('#load', state='hidden')
    deck = page.locator('#inside.study[data-kind="pool"]')
    dock = page.locator('#swimDock')
    oxygen = page.locator('#oxygen')

    def visible(*ids):
        clipped = page.evaluate(BOUNDS, ids)
        assert not clipped, clipped
        assert not errors, errors

    def click(selector):
        control = page.locator(selector)
        if touch:
            control.tap()
        else:
            control.click()

    def capture(view):
        page.screenshot(path=Path(os.environ['HOME'])/(view + '.jpg'),quality=90)

    def state(action):
        page.wait_for_selector('#swimDock[data-state="' + action + '"]')
        assert page.locator('body.afloat').count() == 1
        assert page.locator('#waterStatus').inner_text().strip()
        assert dock.get_attribute('data-under') == ('true' if action == 'dive' else 'false')
        assert not errors, errors

    def air():
        value = float(oxygen.get_attribute('aria-valuenow'))
        assert 0 <= value <= 100
        return value

    def tread():
        state('tread')
        visible('swimDock', 'stroke', 'dive', 'climb', 'backDry')
        assert oxygen.is_visible() and oxygen.get_attribute('role') == 'meter'

    @contextmanager
    def forward():
        if touch:
            # Keep a real contact on the same joystick used for driving.
            visible('joy')
            box = page.locator('#joy').bounding_box()
            x = box['x'] + box['width'] / 2
            cdp = page.context.new_cdp_session(page)
            def drag(kind, points):
                cdp.send('Input.dispatchTouchEvent', {'type':kind, 'touchPoints':points})
            drag('touchStart', [{'x':x, 'y':box['y'] + box['height']/2}])
            drag('touchMove', [{'x':x, 'y':box['y'] + 6}])
        else:
            page.keyboard.down('w')
        try:
            yield
        finally:
            if touch:
                drag('touchEnd', [])
                cdp.detach()
            else:
                page.keyboard.up('w')

    def stroke():
        label = page.locator('#stroke').inner_text().strip().lower()
        assert label in ('freestyle', 'breaststroke'), label
        return 'free' if label == 'freestyle' else 'breast'

    def swim(action):
        before = float(dock.get_attribute('data-distance'))
        with forward():
            state(action)
            page.wait_for_function(
                'start => Number(document.querySelector("#swimDock").dataset.distance) >= start + 0.25',
                arg=before)
            state(action)
            after = float(dock.get_attribute('data-distance'))
        assert after >= before + .25
        print(action, round(after-before,3), 'metres', flush=True)

    def dive(keyboard=False):
        initial = air()
        assert initial == 100, initial
        depth = page.locator('#depthRead').inner_text()
        if keyboard:
            page.keyboard.press('q')
        else:
            click('#dive')
        state('dive')
        page.wait_for_function('() => Number(document.querySelector("#oxygen").getAttribute("aria-valuenow")) < 99')
        low = air()
        assert 0 < low < initial
        submerged = page.locator('#depthRead').inner_text()
        assert submerged != depth and submerged.endswith(' m')
        assert float(submerged.split()[0]) > 0
        print('Dived', initial, 'to', low, 'air remaining', flush=True)

    deck.wait_for()
    assert 'Community Center' in page.locator('#shellName').inner_text()
    visible('swimGo')
    click('#swimGo')
    tread()
    assert deck.is_hidden()
    capture('pool-tread')
    first = stroke()
    swim(first)
    tread()
    click('#stroke')
    second = stroke()
    assert {first,second} == {'breast','free'}
    swim(second)
    tread()
    print('Surface strokes passed', first, second, flush=True)
    dive(keyboard=not touch)
    capture('pool-submerged')
    swim('dive')
    if touch:
        click('#dive')
    else:
        page.keyboard.press('e')
    tread()
    page.wait_for_function('() => document.getElementById("oxygen").getAttribute("aria-valuenow") === "100"')
    assert air() == 100
    print('Recovered air at surface', flush=True)

    # Wait on UI transitions, never on a fixed assumed stroke duration.
    click('#climb')
    state('climb')
    page.wait_for_selector('body.wet #inside.study[data-kind="pool"]')
    assert dock.is_hidden() and deck.is_visible()
    assert not page.locator('body.afloat').count()
    print('Pool climb and wet clothing passed', flush=True)

    capture('pool-wet')
    click('#swimGo')
    tread()
    click('#backDry')
    deck.wait_for()
    assert dock.is_hidden()
    click('#leave')
    visible('swim')
    click('#swim')
    assert page.locator('#swimMenu').is_visible()
    lake = '#waterChoices button[data-id="lake"]'
    assert 'Bentonville' in page.locator(lake).inner_text()
    click(lake)
    tread()
    assert page.locator('#swimMenu').is_hidden()
    dive()
    capture('lake-submerged')
    page.keyboard.press('Escape')
    dock.wait_for(state='hidden')
    visible('swim')
    assert not page.locator('body.afloat').count()
    assert not errors, errors
    print('Lake entry, dive and exit passed', flush=True)


def main(touch):
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled')
    os.chdir(Path(__file__).resolve().parents[1])
    start = monotonic()
    mode = 'touch' if touch else 'desktop'
    home = Path('.tmp/p3/swim-' + mode).resolve()
    home.mkdir(parents=True, exist_ok=True)
    os.environ.update(HOME=str(home), TMPDIR=str(home))
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server, sync_playwright() as p:
        server.touch = touch
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(
            executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'), headless=True,
            args=['--disable-dev-shm-usage','--disable-background-networking','--no-first-run',
                  '--disable-breakpad','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        try:
            w,h = (390,810) if touch else (960,600)
            page = browser.new_page(viewport={'width':w,'height':h}, has_touch=touch,
                                    reduced_motion='reduce' if touch else 'no-preference')
            exercise(page, f'http://127.0.0.1:{server.server_port}/', touch)
        except Exception:
            page.screenshot(path=home/'last-view.jpg')
            print('Last view saved to', home/'last-view.jpg')
            raise
        finally:
            browser.close()
            server.shutdown()
    print('SWIMMING PASS', mode, round(monotonic()-start, 1), 's')


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--touch', action='store_true')
    main(parser.parse_args().touch)
