"""Visit the two high schools, community center and library in Chromium.

Run from a rebuilt project with Python Playwright. Default checks the served
viewer at desktop size. Pass --touch to check the portable HTML at phone size.
"""
import argparse
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
from threading import Thread
import time

from playwright.sync_api import sync_playwright


VENUES = {
    10: ('Bentonville High School', 'classroom hall gym cafeteria stacks office lab stairs loft'),
    17412: ('Bentonville West High School', 'classroom office hall stacks gym lab cafeteria'),
    17339: ('Bentonville Community Center', 'welcome pool court fitness studio'),
    2: ('Bentonville Public Library', 'reading nook work'),
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.server.touch:
            if self.path != '/':
                self.send_error(404)
                return
            self.path = '/BentonvilleWalk.html'
            self.directory = 'packages'
        else:
            self.directory = '.tmp/sandbox-public'
        super().do_GET()


# Test each visible control's hit target as well as its bounds. Include the
# side panel itself in the bounds check to catch controls hidden by overflow.
BOUNDS = """ids => {
    const bad = [];
    for (const id of ids) {
        const e = document.getElementById(id), b = e.getBoundingClientRect();
        const hit = document.elementFromPoint(b.x+b.width/2, b.y+b.height/2);
        if (!b.width || !b.height || b.left < 0 || b.right > innerWidth ||
            b.top < 0 || b.bottom > innerHeight || !e.contains(hit) ||
            e.scrollWidth > e.clientWidth+1) bad.push([id, b.toJSON(), hit?.id, e.scrollWidth]);
    }
    return bad;
}"""


def exercise(page, url, touch):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda e: errors.append(e.text[:400]) if any(
        pattern in e.text for pattern in ('Shader Error', 'VALIDATE_STATUS false', 'GL_INVALID_', 'CONTEXT_LOST')
    ) else None)
    page.set_default_timeout(70000)
    page.goto(url + '#inside=10/gym', wait_until='domcontentloaded')
    page.wait_for_selector('#load', state='hidden')
    page.wait_for_selector('#inside.study')

    def click(selector):
        control = page.locator(selector)
        control.tap() if touch else control.click()

    def visible(*ids):
        clipped = page.evaluate(BOUNDS, ids)
        assert not clipped, clipped

    def room(number, index):
        title, program = VENUES[number]
        kinds = program.split()
        info = page.locator('#inside').evaluate("""e => {
            const q = id => document.getElementById(id);
            return {kind:e.dataset.kind, actors:Number(e.dataset.actors), study:e.classList.contains('study'),
                    name:q('shellName').textContent, label:q('insideType').firstChild.textContent,
                    idx:q('rooms').value, count:q('rooms').options.length, area:q('shellArea').textContent,
                    exit:q('glass').textContent, detail:q('shellNote').textContent};
        }""")
        # Additional stair circulation is deliberately clear. Every original
        # room and the added upper study must still have visitors.
        if number == 10 and index == 7:
            assert info['study'] and info['kind'] == 'stairs' and info['actors'] == 0, info
        else:
            assert info['study'] and info['kind'] == kinds[index] and info['actors'] > 0, info
        assert title in info['name'] and info['count'] == len(kinds), info
        assert info['idx'] == str(index) and info['area'].startswith(f'Room {index+1} / {len(kinds)}'), info
        tag = 'INTERIOR' if number == 2 else 'SAFE ZONE'
        assert info['label'] == f'{tag} · {number:,}' and 'Illustrative' in info['detail'], info
        assert info['exit'].upper() == 'OPEN SHELL' and not errors, (info, errors)
        visible('inside', 'priorRoom', 'rooms', 'nextRoom', 'glass', 'leave', 'aerial')
        return info['actors']

    print('Deep link opened', flush=True)
    room(10, 2)
    for number, (_, program) in VENUES.items():
        click('#buildings')
        visible('venue')
        page.select_option('#venue', str(number))
        assert page.locator('#directory').is_hidden()
        actors = room(number, 0)
        kinds = program.split()
        click('#nextRoom')
        actors += room(number, 1)
        click('#priorRoom')
        room(number, 0)
        for index in range(2, len(kinds)):
            page.select_option('#rooms', str(index))
            actors += room(number, index)
        if not touch:
            page.keyboard.press(']')
            room(number, 0)
            page.keyboard.press('[')
            room(number, len(kinds)-1)
        print(number, len(kinds), 'rooms,', actors, 'visitors', flush=True)
    click('#glass')
    assert page.locator('#inside').get_attribute('data-actors') == '0'
    assert page.locator('#insideType').inner_text().startswith('OPEN SHELL')
    assert page.locator('#rooms').input_value() == '-1'
    visible('inside', 'rooms', 'glass', 'leave', 'aerial')
    click('#glass')
    assert page.locator('#glass').get_attribute('aria-pressed') == 'false'
    page.select_option('#rooms', '0')
    room(2, 0)
    click('#leave')
    assert page.locator('#inside').is_hidden() and not errors, errors
    assert page.locator('#fly').get_attribute('aria-pressed') == 'true'


def main(touch):
    if not __debug__:
        raise RuntimeError('Python assertions must be enabled')
    os.chdir(Path(__file__).resolve().parents[1])
    start = time.monotonic()
    mode = 'touch' if touch else 'desktop'
    home = Path('.tmp/visitors-' + mode).resolve()
    home.mkdir(exist_ok=True, parents=True)
    os.environ.update(TMPDIR=str(home), HOME=str(home))
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server, sync_playwright() as p:
        server.touch = touch
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),
            headless=True, args=['--disable-dev-shm-usage','--disable-background-networking',
            '--no-first-run','--disable-breakpad','--use-gl=angle','--use-angle=swiftshader',
            '--enable-unsafe-swiftshader'])
        try:
            w, h = (390, 810) if touch else (960, 600)
            # Use the viewer's supported reduced-motion path so the CPU
            # browser only draws when the user changes the view.
            page = browser.new_page(viewport={'width':w, 'height':h},
                                    has_touch=touch, reduced_motion='reduce')
            exercise(page, f'http://127.0.0.1:{server.server_port}/', touch)
        finally:
            browser.close()
            server.shutdown()
    print('VISITORS PASS', mode, round(time.monotonic()-start, 1), 's')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--touch', action='store_true')
    main(parser.parse_args().touch)
