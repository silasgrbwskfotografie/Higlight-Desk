# Nachgebautes GitHub: /repos/<repo>/releases und Anhänge
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = int(sys.argv[1])
B = "http://127.0.0.1:%d" % PORT
GOOD = b"MZ" + b"\0" * 4000
FILES = {"/dl/good": GOOD, "/dl/short": GOOD[:2000], "/dl/broken": b"<html>Fehler</html>" + b"\0" * 3983}
SCEN = {"setup": "good"}
def rel(tag, draft=False, pre=False, asset=None, size=len(GOOD), path="/redir/good"):
    a = [{"name": asset, "size": size, "browser_download_url": B + path}] if asset else []
    return {"tag_name": tag, "draft": draft, "prerelease": pre, "html_url": "https://github.com/x/releases/tag/" + tag, "assets": a}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/szenario/"):
            SCEN["setup"] = p.split("/")[-1]; return self.send(200, b"ok")
        if p == "/repos/silasgrbwskfotografie/Higlight-Desk/releases":
            s = SCEN["setup"]
            name = "Highlight-Desk-Viewer-Setup-3.9.0.exe" if s != "falscher-name" else "Highlight-Desk-Viewer-Setup-3.8.0.exe"
            path = {"good": "/redir/good", "falscher-name": "/redir/good", "kurz": "/dl/short", "kaputt": "/dl/broken"}[s]
            data = [rel("viewer-v3.0.5", asset="Highlight-Desk-Viewer-Setup-3.0.5.exe"),
                    rel("viewer-v3.10.0", draft=True, asset="Highlight-Desk-Viewer-Setup-3.10.0.exe"),
                    rel("viewer-v3.20.0", pre=True, asset="Highlight-Desk-Viewer-Setup-3.20.0.exe"),
                    rel("desk-v9.0.0", asset="Highlight-Desk-Setup-9.0.0.exe"),
                    rel("viewer-v3.9.0", asset=name, path=path),
                    rel("viewer-vkaputt")]
            return self.send(200, json.dumps(data).encode())
        if p.startswith("/redir/"):
            self.send_response(302); self.send_header("Location", B + "/dl/" + p.split("/")[-1]); self.end_headers(); return
        if p in FILES: return self.send(200, FILES[p])
        self.send(404, b"nicht gefunden")
    def send(self, code, body):
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
