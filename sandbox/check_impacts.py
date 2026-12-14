"""Exercise production Rapier sweeps and driver in a separate Chromium page.

Run after npm ci --prefix sandbox --ignore-scripts. No web server, GPU,
browser extension, test hook in the viewer or preexisting browser profile
is required. --report updates reports/impacts.json. --check requires a
matching committed report, including the inputs and per-case outcomes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports/impacts.json"
PUBLIC = {
    "/creeks.glb": ROOT / "realtime/Creeks.glb",
    "/city.glb": ROOT / "realtime/Bentonville.glb",
    "/drive.json": ROOT / "reports/drive.json",
    "/habitat.bin": ROOT / "reports/habitat.bin",
}
CODE = [
    "impact_course.js", "check_impacts.py", "physics.js", "driving.js", "ground.js",
    "forest.js", "habitat.js", "package-lock.json",
]


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def run(working):
    bundle = working / "course.js"
    subprocess.run([
        str(ROOT / "sandbox/node_modules/.bin/esbuild"),
        "impact_course.js", "--bundle", "--minify", "--target=es2020",
        "--format=iife", "--outfile=" + str(bundle),
    ], cwd=ROOT / "sandbox", check=True)
    routes = {**PUBLIC, "/course.js": bundle}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == "/":
                page = (b'<!doctype html><title>Collision checks</title>'
                        b'<link rel="icon" href="data:,"><script src="/course.js"></script>')
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if self.path not in routes:
                self.send_error(404)
                return
            path = routes[self.path]
            self.send_response(200)
            mime = "text/javascript" if self.path == "/course.js" else "application/octet-stream"
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(path.stat().st_size))
            self.end_headers()
            with path.open("rb") as src:
                shutil.copyfileobj(src, self.wfile)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
                    headless=True,
                    args=["--disable-dev-shm-usage", "--disable-background-networking",
                          "--no-first-run", "--disable-breakpad"],
                )
                errors = []
                page = browser.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("console", lambda msg: print(msg.text[:350], flush=True))
                page.goto(f"http://127.0.0.1:{server.server_port}/", wait_until="load")
                page.wait_for_function("window.result || window.failure", timeout=240000)
                problem = page.evaluate("window.failure")
                if problem or errors:
                    raise RuntimeError(problem or errors)
                results = page.evaluate("window.result")
                browser.close()
                return results
        finally:
            server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    folder = ROOT / ".tmp/p3/impacts"
    folder.mkdir(exist_ok=True, parents=True)
    files = [*PUBLIC.values(), *(ROOT / "sandbox" / name for name in CODE)]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in files}
    if hashes["realtime/Bentonville.glb"] != json.loads(
            (ROOT / "reports/realtime.json").read_text())["readback"]["sha256"]:
        raise RuntimeError("Exterior GLB hash differs from the readback")
    if hashes["realtime/Creeks.glb"] != json.loads(
            (ROOT / "reports/creeks.json").read_text())["sha256"]:
        raise RuntimeError("Creek GLB hash differs from the source report")
    with TemporaryDirectory(dir=folder) as name:
        # Keep Chromium singleton socket paths short in nested verification clones.
        os.environ.update(TMPDIR=str(ROOT / ".tmp"), HOME=name)
        result = {"inputs": hashes, **run(Path(name))}
    if any(hashes[str(p.relative_to(ROOT))] != sha(p) for p in files):
        raise RuntimeError("Inputs changed during the run")
    text = json.dumps(result, indent=2) + "\n"
    (folder / "latest.json").write_text(text)
    if args.report:
        OUTPUT.write_text(text)
    if args.check and json.loads(OUTPUT.read_text()) != result:
        raise RuntimeError("Impact evidence changed. Compare reports/impacts.json "
                           "with .tmp/p3/impacts/latest.json")
    print("IMPACTS PASS", len(result["city"]), "city approaches,",
          len(result["fixtures"]), "fixture approaches,",
          len(result["casts"]), "sweeps,", len(result["extra"]), "extra controls,", result["interstate"]["metres_moved"],
          "m on I-49", flush=True)


if __name__ == "__main__":
    main()
