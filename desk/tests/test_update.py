"""Test an einer Kopie mit nachgebautem GitHub: angemeldet bleiben, Update finden, kaputten Download ablehnen, installieren.
Aufruf: python desk/tests/test_update.py ORDNER   (ORDNER = installiertes oder entpacktes Highlight Desk, wird nicht veraendert)"""
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile

PORT, GH = 8797, 8093
SRC = os.path.abspath(sys.argv[1])
TMP = tempfile.mkdtemp(prefix="hd-test-")
APP = os.path.join(TMP, "Highlight Desk")
REL = {"sha": "0" * 64, "zip": b""}


def rel(tag, **kw):
    v = tag.split("-v")[1]
    a = [{"name": "Highlight-Desk-%s.zip" % v, "browser_download_url": "http://127.0.0.1:%d/dl" % GH, "digest": "sha256:" + REL["sha"]}]
    return dict({"tag_name": tag, "draft": False, "prerelease": False, "html_url": "http://127.0.0.1/rel/" + v, "assets": a}, **kw)


class Mock(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/dl":
            b = REL["zip"]
        else:
            b = json.dumps([rel("cam-v99.9.9"), rel("desk-v98.0.0", prerelease=True), rel("desk-v97.0.0", draft=True), rel("desk-v96.0.0", assets=[]),
                            rel("desk-v9.2.0"), rel("desk-v9.10.0"), rel("desk-v1.0.0")]).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def make_zip():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("start.py", "technik.html"):
            with open(os.path.join(APP, f), encoding="utf-8") as h:
                t = h.read()
            z.writestr("Highlight-Desk/" + f, re.sub(r'(?m)^VERSION = ".*"', 'VERSION = "9.10.0"', t) if f == "start.py" else t + "<!-- neu -->")
        z.writestr("Highlight-Desk/VERSION.txt", "9.10.0")
        for boese in ("daten/users.json", "config.json", "../boese.txt"):
            z.writestr("Highlight-Desk/" + boese, "BOESE")
    return out.getvalue()


def call(path, body=None, cookie=""):
    rq = urllib.request.Request("http://127.0.0.1:%d%s" % (PORT, path), data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json", "Cookie": cookie})
    with urllib.request.urlopen(rq, timeout=90) as r:
        return json.loads(r.read()), (r.headers.get("Set-Cookie") or "").split(";")[0]


def wait(version, sec=60):
    for _ in range(sec * 2):
        try:
            if call("/api/auth")[0]["version"] == version:
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.5)
    raise AssertionError("Server mit Version %s kam nicht hoch" % version)


def down():
    for _ in range(60):
        try:
            call("/api/auth")
        except urllib.error.HTTPError:
            pass
        except OSError:
            return
        time.sleep(0.5)
    raise AssertionError("Server beendet sich nicht")


def start():
    return subprocess.Popen([sys.executable, os.path.join(APP, "start.py")], cwd=APP, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def read(p):
    with open(os.path.join(APP, p), encoding="utf-8") as f:
        return f.read()


def main():
    shutil.copytree(SRC, APP, ignore=shutil.ignore_patterns("daten", "config.json", "Musik", "ffmpeg.exe", "__pycache__"))
    os.makedirs(os.path.join(APP, "daten"))
    cfg = {"port": PORT, "open_browser": False, "auto_quit": False, "short_url": False, "domain": "", "obs": {"enabled": False, "obs_autostart": False},
           "update_api": "http://127.0.0.1:%d" % GH}
    with open(os.path.join(APP, "config.json"), "w") as f:
        json.dump(cfg, f)
    sys.path.insert(0, APP)
    sys.dont_write_bytecode = True
    import start as hd
    pw = os.urandom(9).hex()
    with open(os.path.join(APP, "daten", "users.json"), "w") as f:
        json.dump([hd.make_user("Test", pw, "admin")], f)
    old, users = hd.VERSION, read("daten/users.json")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", GH), Mock)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = start()
    try:
        wait(old)
        _, ck = call("/api/login", {"user": "Test", "password": pw})
        _, ck2 = call("/api/login", {"user": "Test", "password": pw})
        assert ck and ck.split("=")[1] not in read("daten/sessions.json"), "Token steht im Klartext in sessions.json"
        call("/api/logout", {}, ck2)
        p.kill()
        p.wait()
        p = start()
        wait(old)
        assert call("/api/auth", cookie=ck)[0]["user"] == "Test", "nach Neustart abgemeldet"
        assert call("/api/auth", cookie=ck2)[0]["user"] is None, "abgemeldete Sitzung lebt wieder"
        print("ok  angemeldet bleiben")

        r, _ = call("/api/update/check", {}, ck)
        assert r["latest"] == "9.10.0", r
        print("ok  neueste Version gefunden")
        REL["zip"] = make_zip()
        r, _ = call("/api/update/install", {}, ck)
        assert not r["ok"] and "beschädigt" in r["error"] and read("VERSION.txt").strip() == old, r
        print("ok  kaputter Download abgelehnt")
        REL["sha"] = hashlib.sha256(REL["zip"]).hexdigest()
        call("/api/update/check", {}, ck)
        r, _ = call("/api/update/install", {}, ck)
        assert r["ok"], r
        p.wait(60)
        wait("9.10.0")
        assert call("/api/auth", cookie=ck)[0]["user"] == "Test", "nach Update abgemeldet"
        assert read("daten/users.json") == users and "BOESE" not in read("config.json") and not os.path.exists(os.path.join(TMP, "boese.txt"))
        assert read("technik.html").endswith("<!-- neu -->") and os.path.isfile(os.path.join(APP, "daten", "backup", "programm-" + old, "start.py"))
        print("ok  Update installiert, neu gestartet, Daten unveraendert")
        call("/api/shutdown", {}, ck)
        down()
    finally:
        p.kill()
        srv.shutdown()
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
