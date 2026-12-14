"""Verify street/door/room coverage and hosted links offline against the capture ledger."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
VIEWS = {
    17493: 'Café & bakery', 17424: 'Apartment lobby', 17508: 'Math classroom',
    17526: 'Project studio', 17971: 'Trail shop', 18115: 'Family home',
}


def images(root):
    ledger = json.loads((ROOT / 'reports/entries_gallery.json').read_text())
    assert [s['id'] for s in ledger['photos']] == list(VIEWS)
    assert [s['type'] for s in ledger['photos']] == ['cafe', 'mail', 'classroom', 'work', 'shop', 'living']
    assets = {}
    for s in ledger['photos']:
        keys = {'street', 'outside', 'inside'}
        if s['id'] == 17493:
            keys.add('lights')
        for k in keys:
            name = f'docs/entries/{s["id"]}-{k}.jpg'
            path = root / name
            assert sha256(path.read_bytes()).hexdigest() == s[k]['sha256'], path
            with Image.open(path) as im:
                assert im.size == (s[k]['width'], s[k]['height']) == (1184, 666)
                assert im.mode == 'RGB'
                im.verify()
            assets[name] = path
    assert len(assets) == 19
    with Image.open(root / 'docs/entries-comparison.jpg') as sheet:
        assert sheet.width == 1372 and sheet.height in (1744, 1748)
        sheet.verify()
    assert 'href="entries.html"' in (root / 'gallery/index.html').read_text()
    return assets


def exercise(page, root):
    origin = 'http://127.0.0.1/'
    url = origin + 'gallery/entries.html'
    assets = {origin + n: p for n, p in images(root).items()}
    assets[url] = root / 'gallery/entries.html'
    errors, requested = [], set()
    registry = json.loads((ROOT / 'reports/volume6.json').read_text())['buildings']

    def serve(route):
        address = route.request.url.split('#')[0]
        if address not in assets or route.request.method != 'GET':
            errors.append(('unexpected request', address))
            route.abort()
            return
        requested.add(address)
        route.fulfill(path=assets[address])

    page.route('**/*', serve)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.set_default_timeout(10000)
    page.goto(url)
    loc = page.locator
    assert not loc('form,iframe,script[src],object,embed,input[type=file]').count()
    for a in loc('.mast a,.tour a,.foot a').all():
        href = a.get_attribute('href')
        target = (root / 'gallery' / href).resolve()
        assert target.is_relative_to(root) and target.is_file(), href
    assert loc('#strip a').count() == len(VIEWS)

    def photo(selector, number, view):
        img = loc(selector)
        path = f'../docs/entries/{number}-{view}.jpg'
        assert img.get_attribute('src') == path and img.get_attribute('alt')
        size = img.evaluate('async im=>{await im.decode();return [im.naturalWidth,im.naturalHeight]}')
        assert size == [1184, 666]
        if selector != '#large':
            assert img.locator('..').get_attribute('href') == path
        rect = img.bounding_box()
        assert abs(rect['width']/rect['height'] - 16/9) < .01, rect

    def selected(number, width):
        page.wait_for_function('n=>document.getElementById("building").textContent===n', arg=str(number))
        assert loc('#title').text_content() == VIEWS[number]
        assert loc('#strip [aria-current]').get_attribute('href') == '#'+str(number)
        assert loc('#approach').get_attribute('href') == '../#door='+str(number)
        assert loc('#enter').get_attribute('href') == '../#inside='+str(number)
        assert loc('#enter').is_visible() and loc('#approach').is_visible()
        record = registry[number-1]
        assert record['layer'] == 'visits' and record['source'] == 'neighbors'
        assert loc('#area').text_content() == f"{record['area']:.0f} m²"
        assert loc('#height').text_content() == f"{record['height']:.1f} m"
        assert page.evaluate('document.documentElement.scrollWidth') == width
        photo('#left', number, 'street')
        photo('#right', number, 'inside')
        left, right = (loc(n).bounding_box() for n in ['#left', '#right'])
        if width > 720:
            assert left['y'] == right['y'] and left['x']+left['width'] < right['x']
        else:
            assert left['x'] == right['x'] and left['y']+left['height'] < right['y']

    for width in (1440, 900, 390, 320):
        page.set_viewport_size({'width': width, 'height': 900})
        for i, number in enumerate(VIEWS):
            selected(number, width)
            assert loc('#number').text_content() == f'{i+1:02d}'
            lights = loc('[data-view=lights]')
            assert lights.is_visible() == (i == 0)
            for view in (['outside', 'lights'] if i == 0 else ['outside']):
                button = loc(f'[data-view={view}]')
                assert button.get_attribute('href') == f'../docs/entries/{number}-{view}.jpg'
                button.click()
                assert button.get_attribute('aria-current') == 'true'
                photo('#left' if view == 'outside' else '#right', number, view)
            page.keyboard.press('ArrowRight')
        selected(17493, width)

    loc('#prev').click()
    selected(18115, 320)
    loc('#next').click()
    selected(17493, 320)
    for view in ['outside', 'street', 'lights', 'inside']:
        loc(f'[data-view={view}]').click()
        loc('#exterior' if view in ('street', 'outside') else '#interior').click()
        assert loc('dialog').is_visible()
        photo('#large', 17493, view)
        page.keyboard.press('ArrowRight')
        assert loc('#title').text_content() == VIEWS[17493]
        if view == 'street':
            loc('.close').click()
        else:
            page.keyboard.press('Escape')
        assert loc('dialog').is_hidden()

    loc('#strip a').nth(2).click()
    selected(17508, 320)
    page.go_back()
    selected(17493, 320)
    page.goto(url+'#17526')
    selected(17526, 320)
    page.goto(url+'#unknown')
    selected(17493, 320)
    assert not errors, errors
    assert set(assets) == requested, set(assets) ^ requested
    assert page.evaluate('localStorage.length + sessionStorage.length') == 0
    print('ENTRY GALLERY PASS   6 buildings · 19 frames · 4 widths · 12 sandbox links · zoom and keyboard')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true', help='Read the copy made by stage_gallery.py')
    root = ROOT/'.tmp/sandbox-public' if parser.parse_args().staged else ROOT
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get('CHROMIUM', shutil.which('chromium')),
            headless=True, args=['--disable-dev-shm-usage', '--disable-background-networking',
                                 '--no-first-run', '--disable-gpu', '--disable-breakpad'])
        try:
            exercise(browser.new_page(offline=True), root.resolve())
        finally:
            browser.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    main()
