# -*- coding: utf-8 -*-
"""Pruefstand fuer alle Einblendungen im Stream: python desk/tests/einblendungen.py, dann http://localhost:8798

Zeigt die echten Seiten (scoreboard, info, fx, sponsor) mit Testdaten: normal, extrem, leer.
Liest und schreibt nichts in daten/ und spricht nicht mit OBS. Wird nicht mit ausgeliefert.
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

DESK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8798
LOADED = {}   # Adresse der Seite -> Ladezeit, damit Ereignisse kurz nach dem Laden passieren


def now():
    return int(time.time() * 1000)


def svg(w, h, body):
    return "data:image/svg+xml," + quote("<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 0 %d %d'>%s</svg>" % (w, h, w, h, body))


def crest(a, b, t):
    return svg(200, 220, "<path d='M10 10h180v110q0 60-90 92Q10 180 10 120z' fill='%s' stroke='%s' stroke-width='12'/><text x='100' y='130' font-family='Arial' font-weight='900' font-size='72' text-anchor='middle' fill='%s'>%s</text>" % (a, b, b, t))


WIDE = svg(900, 180, "<text x='450' y='130' font-family='Arial' font-weight='900' font-size='98' text-anchor='middle' fill='#0a3d8f'>AUTOHAUS NORD</text>")
TALL = svg(160, 480, "<rect x='10' y='10' width='140' height='460' fill='#7a1020'/><text x='80' y='270' font-family='Arial' font-weight='900' font-size='90' text-anchor='middle' fill='#fff'>K</text>")

TEAMS = {
    "normal": {"h": {"name": "Emden Tigers", "short": "Emden Tigers", "color": "#c8202f", "logo": crest("#fff", "#c8202f", "ET")},
               "a": {"name": "Oldenburg Knights", "short": "Oldenburg Knights", "color": "#1470b8", "logo": crest("#1470b8", "#fff", "OK")}},
    "extrem": {"h": {"name": "SG Wiesmoor/Großefehn/Aurich-Oldendorf II", "short": "SG Wiesmoor/Großefehn/Aurich-Oldendorf II", "color": "#ffffff", "logo": WIDE},
               "a": {"name": "TuS", "short": "TuS", "color": "#f4e04d", "logo": ""}},
    "leer": {"h": {"name": "", "short": "", "color": "", "logo": ""}, "a": {"name": "", "short": "", "color": "", "logo": ""}},
}
NAMES = {
    "normal": ["Jan Beispiel", "Max Muster", "Ole Janssen", "Tim Harms", "Keno Wilken", "Jonas Peters", "Lars Meyer", "Finn de Vries", "Tom Becker", "Nils Ahrens", "Ben Schulte"],
    "extrem": ["Karl-Friedrich von Oldersum-Petkum", "Jo", "Aleksandra Wiśniewska-Kowalczyk", "Þórður Guðjohnsen", "Max-Alexander Müller-Lüdenscheidt", "Bo Li", "Nguyễn Thị Phương", "Sebastian Kleinschmidt-Hohenfels", "Al", "Ömer Çağlayan", "Christopher Montgomery III"],
}
NAMES["leer"] = NAMES["normal"]


def state(q, age):
    d, sp, ev = q.get("data", "normal"), q.get("sport", "fussball"), q.get("ev", "")
    nm, x = NAMES[d], d == "extrem"
    P = lambda i: "%d %s" % ([10, 9, 7, 99, 3, 14, 21, 5, 77, 18, 1][i % 11], nm[i % 11])
    t, per = now(), {"football": 12 * 2, "handball": 30}.get(sp, 45) * 60
    play = per + 252 if x and sp != "football" else 1421
    goal, card = {"football": ("td", "dq"), "handball": ("tor", "zeit2")}.get(sp, ("tor", "gelb"))
    S = {"sport": sp, "teams": TEAMS[d], "goalSeconds": 600, "goalOverlay": True, "events": [], "roster": {"h": "", "a": ""},
         "boardTheme": q.get("theme", "dark"), "h1": 0, "h2": None, "h1End": None, "h2End": None,
         "baseMs": play * 1000 + (age if not q.get("mode") else 0), "startedAt": None,
         "dd": {"on": True, "down": 3, "dist": "Goal" if x else "7"}, "info": "" if d == "leer" else "Herren, 3. Kreisklasse | So, 20.12.2026, 10:30 | Spiel-ID 011026081"}
    if x:
        S["info"] = "B-Juniorinnen Landesliga Weser-Ems Staffel Nord, 14. Spieltag (Nachholspiel) | So, 20.12.2026, 10:30 | Sportanlage an der Früchteburger Schule"
    E = S["events"]

    def add(tp, side, at, p1="", p2="", wall=0):
        E.append({"id": len(E) + 1, "type": tp, "side": side, "t": at, "p1": p1, "p2": p2, "wall": wall})
    if d != "leer":
        n = {"football": (2, 1), "handball": (34, 31)}.get(sp, (12, 10) if x else (2, 1))
        if x and sp == "football":
            n = (9, 8)
        for k, s in enumerate("ha"):
            for i in range(n[k]):
                add(goal, s, 120 + i * (min(per, play) - 400) // n[k], P(i * (k + 1)))
        add(card, "a", 900, P(3)); add(card, "h", 1300, P(4))
        if x:
            for i in range(7):
                add(card, "ah"[i % 2], 1000 + i * 60, P(i))
        if q.get("serie"):   # zwei Tore davor und ein gehaltener Wurf, der als Wurf und Parade getaggt ist
            add("wurf", "h", play - 203, P(0)); add("parade", "a", play - 200, "1 Torwart", P(0))
            add(goal, "h", play - 90, P(1)); add(goal, "h", play - 45, P(2))
    if q.get("mode") == "post":
        S.update(h1End=per, h2=per + 900, h2End=2 * per + 900, baseMs=(2 * per + 1000) * 1000)
        if d != "leer":
            add(goal, "h", per + 1500, P(2)); add({"football": "fg"}.get(sp, goal), "a", per + 2500, P(5))
    if q.get("mode") == "half":
        S.update(h1End=per, baseMs=(per + 60) * 1000)
    if q.get("mode") == "pre":
        S.update(h1=None, baseMs=0)
    if not q.get("mode") and age > 900:
        at = play
        for one in ev.split(","):
            s = "a" if one.endswith("-a") else "h"
            one = one.split("-")[0]
            p = "" if d == "leer" else P(0)
            if one == "tor":
                add(q.get("typ") or goal, s, at, p, wall=t)
            elif one == "karte":
                add(q.get("typ") or card, s, at, p or "4", wall=t)
            elif one == "rot":
                add({"football": card}.get(sp, "rot"), s, at + 1, P(1) if d != "leer" else "7", wall=t)
            elif one == "wechsel":
                add("wechsel", s, at, p or "4", "" if d == "leer" else P(2), wall=t)
            elif one in ("timeout", "flag"):
                add(one, s, at, p if one == "flag" else "", wall=t)
    return S


def lineup(q):
    d, sp, out = q.get("data", "normal"), q.get("sport", "fussball"), {}
    n = int(q.get("n") or {"handball": 7, "football": 22}.get(sp, 11))
    for k in "ha":
        tm = TEAMS[d][k]
        out[k] = {"name": tm["name"] or {"h": "Heim", "a": "Gast"}[k], "color": tm["color"] or "#c8202f", "logo": tm["logo"],
                  "players": [{"nr": "" if d == "leer" else str(i * 4 + 1), "name": NAMES[d][i % 11], "pos": "QB" if sp == "football" else "", "on": True} for i in range(n)]}
    return {"sport": sp, "teams": out}


def sponsor(q):
    d, kind = q.get("data", "normal"), q.get("sp", "")
    it = {"id": "s1", "kind": kind, "pos": q.get("ecke", "tr"), "dur": 600, "bg": "white", "color": "#0a3d8f", "label": "Unterstützt von", "name": "Autohaus Nord", "slogan": "Dein Partner in Emden", "logo": WIDE}
    if d == "extrem":
        it.update(name="Ingenieurbüro Müller-Lüdenscheidt & Partner mbB", slogan="Vermessung, Tragwerksplanung und Bauleitung für Emden, Aurich und das ganze Ostfriesland", label="Präsentiert die erste Halbzeit", color="#05070a", bg="dark", logo=TALL)
    if d == "leer":
        it.update(slogan="", logo="", label="", color="")
    run = kind in ("lower", "corner", "full")
    return {"now": now(), "seq": 1 if run else 0, "t0": now() - 100, "dur": 600, "item": it if run else None, "half": False, "football": q.get("sport") == "football", "sceneMore": False,
            "fixed": [it] if kind == "fix" else [], "fixedShow": 8, "fixedPos": "br", "preload": []}


def fx(q, age):
    d, kind = q.get("data", "normal"), q.get("fx", "")
    n = NAMES[d][0]
    air = {"active": kind in ("titel", "karte", "nur"), "title": "", "sub": "", "speed": 50, "card": None}
    if kind == "titel":
        air.update(title="Touchdown Emden Tigers" if d != "extrem" else "Platzverweis nach Videobeweis und Rudelbildung vor der Trainerbank", sub="Q2 4:12 | 14:7")
    if kind == "karte":
        air.update(title="Tor", sub="23' | 2:1", card={"nr": "" if d == "leer" else "10", "name": n, "pos": "" if d == "leer" else "Mittelfeld", "team": "" if d == "leer" else TEAMS[d]["h"]["name"], "color": TEAMS[d]["h"]["color"] or "#c8202f", "stat": "" if d == "leer" else "3. Tor im Spiel, 14. Saisontor"})
    out = {"now": now(), "seq": 0, "t0": 0, "kind": "", "air": air, "lineup": {"seq": 0, "t0": 0, "dur": 600000, "sides": []}}
    if kind == "wischer":     # Uebergang, eingefroren bei ?at=ms
        out.update(seq=1, kind="replay", t0=now() - int(q.get("at") or 900))
    if kind.startswith("lu"):
        out["lineup"] = {"seq": 1, "t0": now() - 2000, "dur": 600000, "sides": [kind[-1]]}
    return out


SHOTS = [
    ("Scoreboard Fußball", "/scoreboard?pos=tl"), ("Tor", "/scoreboard?pos=tl&ev=tor"),
    ("Karte", "/scoreboard?pos=tl&ev=karte"), ("Tor, Gelb und Rot gestaffelt", "/scoreboard?pos=tl&ev=tor,karte,rot"), ("Vier zugleich, drei sichtbar", "/scoreboard?pos=tl&ev=tor,karte,rot,wechsel"),
    ("Football, drei gestaffelt", "/scoreboard?pos=bc&margin=36&sport=football&ev=tor,timeout-a,flag"), ("Wechsel", "/scoreboard?pos=tl&ev=wechsel"),
    ("Scoreboard Handball", "/scoreboard?sport=handball"), ("Handball Tor mit Serie und Quote", "/scoreboard?sport=handball&serie=1&ev=tor"),
    ("Handball, drei zugleich", "/scoreboard?sport=handball&ev=tor-a,karte,wechsel"), ("Handball, Auszeit, Leiste oben links", "/scoreboard?pos=tl&sport=handball&ev=timeout,karte-a"),
    ("Football ohne Positionsangabe", "/scoreboard?sport=football&ev=karte-a"),
    ("Scoreboard Football", "/scoreboard?pos=bc&margin=36&sport=football"), ("Touchdown", "/scoreboard?pos=bc&margin=36&sport=football&ev=tor"),
    ("Timeout und Flag", "/scoreboard?pos=bc&margin=36&sport=football&ev=timeout-a,flag"), ("Helles Scoreboard", "/scoreboard?pos=tl&theme=light&ev=tor,karte-a"),
    ("Football klassisch", "/scoreboard?pos=tc&margin=36&sport=football&style=classic&ev=tor"),
    ("Vor dem Spiel", "/info?mode=pre"), ("Halbzeit mit Sponsor", "/info?mode=half&sp=lower"), ("Nach dem Spiel", "/info?mode=post"),
    ("Nach dem Spiel, Handball", "/info?mode=post&sport=handball"), ("Nach dem Spiel, Football", "/info?mode=post&sport=football"), ("Nach dem Spiel, hell", "/info?mode=post&theme=light"),
    ("Replay mit Titel", "/fx?fx=titel"), ("Replay mit Spieler", "/fx?fx=karte"), ("Replay Übergang", "/fx?fx=wischer"),
    ("Aufstellung Fußball", "/fx?fx=lu-h"), ("Aufstellung Gast, Handball", "/fx?fx=lu-a&sport=handball"), ("Aufstellung Football", "/fx?fx=lu-h&sport=football"),
    ("Sponsor unten", "/sponsor?sp=lower"), ("Sponsor Ecke", "/sponsor?sp=corner"), ("Sponsor Vollbild", "/sponsor?sp=full"), ("Sponsor dauerhaft", "/sponsor?sp=fix"),
    ("Zusammen: Football, Sponsor unten und dauerhaft", "/scoreboard?pos=bc&margin=36&sport=football + /sponsor?sp=lower&sport=football + /sponsor?sp=fix&sport=football"),
    ("Zusammen: Fußball, Sponsor unten und dauerhaft", "/scoreboard?pos=tl&ev=tor + /sponsor?sp=lower + /sponsor?sp=fix"),
    ("Zusammen: Handball, Sponsor oben rechts und links", "/scoreboard?sport=handball&ev=tor + /sponsor?sp=corner&sport=handball + /sponsor?sp=corner&ecke=tl&sport=handball"),
    ("Zusammen: Fußball, Sponsor oben links", "/scoreboard?pos=tl + /sponsor?sp=corner&ecke=tl"),
    ("Zusammen: Football, Sponsor unten rechts", "/scoreboard?pos=bc&margin=36&sport=football&ev=tor + /sponsor?sp=corner&ecke=br&sport=football"),
]


def gallery(q):
    d, pick, bg = q.get("data", "normal"), q.get("nur"), q.get("bg", "rasen")
    shots = [s for i, s in enumerate(SHOTS) if not pick or str(i) in pick.split(",")]
    cols = 1 if len(shots) == 1 else 2
    href = lambda **k: "/?" + "&".join("%s=%s" % i for i in dict({"data": d, "bg": bg, **({"nur": pick} if pick else {})}, **k).items())
    bar = "".join("<a href='%s'%s>%s</a>" % (href(data=k), " class=on" if k == d else "", n) for k, n in (("normal", "Normal"), ("extrem", "Extrem"), ("leer", "Leer")))
    bar += "".join("<a href='%s'%s>%s</a>" % (href(bg=k), " class=on" if k == bg else "", n) for k, n in (("rasen", "Rasen"), ("hell", "Hell")))
    return """<!doctype html><meta charset=utf-8><title>Einblendungen</title><style>body{margin:0;background:#222;color:#ddd;font:14px Segoe UI;padding-bottom:50px}
main{display:grid;grid-template-columns:repeat(%d,1fr);gap:8px;padding:8px}figure{margin:0;position:relative}figcaption{height:20px}
.f{position:relative;aspect-ratio:16/9;overflow:hidden;background:%s}iframe{position:absolute;left:0;top:0;width:1920px;height:1080px;border:0;transform-origin:0 0}
nav{position:fixed;bottom:8px;left:50%%;transform:translateX(-50%%);background:#555;padding:3px;display:flex}nav a{color:#fff;padding:5px 12px;text-decoration:none}nav .on{background:#fff;color:#111}</style>
<main>%s</main><nav>%s</nav><script>function f(){document.querySelectorAll('.f').forEach(function(e){e.querySelectorAll('iframe').forEach(function(i){i.style.transform='scale('+e.clientWidth/1920+')'})})}f();onresize=f</script>""" % (
        cols, {"hell": "linear-gradient(#f4f7fa,#dfe6df 60%,#cfd8c8)"}.get(bg, "linear-gradient(#8fa6b5 0 22%,#39543a 22% 30%,#4f7d3f 30%,#3c6a30)"),
        "".join("<figure><figcaption>%s</figcaption><div class=f>%s</div></figure>" % (n, "".join("<iframe src='%s&amp;data=%s'></iframe>" % (x.replace("&", "&amp;"), d) for x in u.split(" + "))) for n, u in shots), bar)


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        ref = self.headers.get("Referer") or ""
        rq = {k: v[0] for k, v in parse_qs(urlsplit(ref).query).items()}
        age = now() - LOADED.get(urlsplit(ref).path + urlsplit(ref).query, 0)
        ct = "application/json"
        if u.path == "/":
            ct, body = "text/html; charset=utf-8", gallery(q)
        elif u.path in ("/scoreboard", "/info", "/fx", "/sponsor"):
            LOADED[u.path + u.query] = now()
            with open(os.path.join(DESK, u.path[1:] + ".html"), encoding="utf-8") as f:
                ct, body = "text/html; charset=utf-8", f.read()
        else:
            fn = {"/state": lambda: state(rq, age), "/time": lambda: {"t": now()}, "/api/lineup": lambda: lineup(rq),
                  "/api/sponsor": lambda: sponsor(rq), "/api/fx": lambda: fx(rq, age)}.get(u.path)
            if not fn:
                return self.send_error(404)
            body = json.dumps(fn())
        b = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Einblendungen: http://localhost:%d" % PORT, flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
