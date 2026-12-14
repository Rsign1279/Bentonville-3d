"""Exercise the six launch URLs against a running local sandbox preview."""
import os
import shutil
from argparse import ArgumentParser
from pathlib import Path
from playwright.sync_api import sync_playwright

def check(browser, port, output, key):
    errors = []
    page = browser.new_page(viewport={'width': 960, 'height': 600})
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text[:250]) if any(
        w in m.text for w in ('Shader Error', 'VALIDATE_STATUS false', 'GL_INVALID_', 'CONTEXT_LOST')
    ) else None)
    page.set_default_timeout(125000)
    page.goto(f'http://127.0.0.1:{port}/#swim={key}', wait_until='domcontentloaded')
    page.wait_for_selector('#load', state='hidden')
    page.wait_for_selector('#swimDock[data-state="tread"]')
    page.screenshot(path=output/(key+'.jpg'))
    if key == 'outdoor':
        assert page.locator('#destination').text_content() == 'Memorial Park pool'
        page.keyboard.down('w')
        page.wait_for_function("() => Number(document.getElementById('swimDock').dataset.distance) > 1")
        page.keyboard.up('w')
        page.keyboard.press('q')
        page.wait_for_function("() => parseFloat(document.getElementById('depthRead').textContent) >= .8")
        page.screenshot(path=output/'memorial-dive.jpg')
        page.keyboard.press('e')
        page.wait_for_selector('#swimDock[data-state="tread"]')
    assert not errors, errors
    print('LINK PASS', key, page.locator('#waterStatus').text_content(),
          page.locator('#depthRead').text_content(), flush=True)
    page.close()

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--port', type=int, default=3000)
    args = cli.parse_args()
    folder = Path(__file__).resolve().parents[1]/'.tmp/p3/link_browser'
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.update(HOME=str(folder), TMPDIR=str(folder.parents[1]))
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True, args=['--disable-dev-shm-usage','--disable-background-networking',
                                  '--disable-breakpad','--use-gl=angle','--use-angle=swiftshader',
                                  '--enable-unsafe-swiftshader'])
        try:
            for key in ('outdoor', 'lake', 'pool', 'creek', 'jackson', 'pond'):
                check(b, args.port, folder, key)
        finally:
            b.close()
