#!/usr/bin/env python3
"""
Highlight Desk: lokaler Server fuer Tagger und OBS-Scoreboard.

Was dieses Programm automatisch erledigt:
  1. Es stellt den Tagger (Handy oder Laptop) und das Scoreboard (OBS) bereit.
  2. Es haelt den Spielstand und die Uhr fuer alle Geraete synchron, auch ueber das WLAN.
  3. Es verbindet sich mit OBS (obs-websocket), legt Szene und Browserquelle fuer das
     Scoreboard selbst an und startet/beendet auf Knopfdruck die Aufnahme.
  4. Die Videozeit im Tagger folgt automatisch der Aufnahmezeit von OBS.

Es werden nur Module der Python-Standardbibliothek verwendet, es muss nichts installiert werden.
"""
import base64
import gzip
import hashlib
import io
import json
import os
import queue
import re
import secrets
import shutil
import socket
import ssl
import struct
import sys
import threading
import time
import webbrowser
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

if getattr(sys, "frozen", False):
    BASE = os.path.dirname(os.path.abspath(sys.executable))   # Ordner der installierten Anwendung (config.json, daten)
    RES = getattr(sys, "_MEIPASS", BASE)                      # mitgelieferte Seiten (HTML)
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
    RES = BASE
CONFIG_PATH = os.path.join(BASE, "config.json")
DATA_DIR = os.path.join(BASE, "daten")
TLS_DIR = os.path.join(DATA_DIR, "tls")
STATE_PATH = os.path.join(DATA_DIR, "state.json")

DEFAULT_CONFIG = {
    "port": 8765,
    "lan": True,
    "https": True,
    "domain": "highlight-desk.silasgrbwskfotografie.de",
    "short_url": True,
    "auto_quit": True,
    "trainer_open": True,
    "open_browser": True,
    "app_window": False,
    "obs": {
        "enabled": True,
        "host": "localhost",
        "port": 4455,
        "password": "",
        "scene": "Spiel",
        "source": "Scoreboard",
        "football_scene": True,
        "scene_football": "Spiel Football",
        "source_football": "Scoreboard Football",
        "width": 1920,
        "height": 1080,
        "replay_autostart": True,
        "obs_autostart": True,
        "camera_guide": True,
        "replay_rename": True,
        "replay_folder": "{Videos}/Highlight Desk",
        "record_folder": "{Videos}/Highlight Desk Aufnahmen",
        "replay_move": "move",
        "virtualcam_autostart": True,
        "info_scenes": True,
        "auto_scene": True,
        "scene_pre": "Vor dem Spiel",
        "scene_half": "Halbzeit",
        "scene_post": "Nach dem Spiel",
        "scene_replay": "Replay",
        "replay_source": "Replay-Clip",
        "fx_source": "Highlight-FX",
    },
}


def now_ms():
    return int(time.time() * 1000)


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                user = json.load(f)
            for k, v in user.items():
                if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                    cfg[k].update(v)
                else:
                    cfg[k] = v
        except Exception as e:  # noqa: BLE001
            print("config.json konnte nicht gelesen werden:", e)
    else:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
    # Tablet und Handy muessen immer gehen: "lan" wird nur ausgeschaltet, wenn ausdruecklich "nur_lokal": true steht.
    cfg["lan"] = not bool(cfg.get("nur_lokal", False))
    return cfg


# ----------------------------------------------------------------------------
# Zustand (wird vom Tagger geschrieben und vom Scoreboard gelesen)
# ----------------------------------------------------------------------------
STATE_LOCK = threading.Lock()
STATE_TEXT = "{}"


def load_state():
    global STATE_TEXT
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            STATE_TEXT = f.read() or "{}"
    except OSError:
        STATE_TEXT = "{}"


def bg_file(bid):
    bid = re.sub(r"[^0-9a-f]", "", str(bid or "").lower())[:16]
    return os.path.join(DATA_DIR, "bg-%s.jpg" % bid)


def bg_list():
    try:
        with open(os.path.join(DATA_DIR, "backgrounds.json"), "r", encoding="utf-8") as f:
            lst = json.load(f)
        return [x for x in lst if isinstance(x, dict) and x.get("id")]
    except (OSError, ValueError):
        return []


BACKUP_DIR = os.path.join(DATA_DIR, "backup")
BACKUP_KEEP = 80
BACKUP_LAST = [0.0]
RUN_FLAG = os.path.join(DATA_DIR, "running.flag")
CRASH = {"pending": False, "events": 0}


def _ev_count(text):
    try:
        d = json.loads(text)
        return len(d.get("events") or []) if isinstance(d, dict) else 0
    except (ValueError, AttributeError):
        return 0


def make_backup(text, tag=""):
    """Legt eine Sicherung des Spielstands an (nur wenn Markierungen enthalten sind) und raeumt alte auf."""
    try:
        if _ev_count(text) <= 0 and not tag.startswith("manuell"):
            return ""
        os.makedirs(BACKUP_DIR, exist_ok=True)
        base = "state-" + time.strftime("%Y%m%d-%H%M%S") + (("-" + tag) if tag else "")
        name, n = base + ".json", 1
        while os.path.exists(os.path.join(BACKUP_DIR, name)):
            n += 1
            name = "%s-%d.json" % (base, n)
        with open(os.path.join(BACKUP_DIR, name), "w", encoding="utf-8") as f:
            f.write(text)
        BACKUP_LAST[0] = time.time()
        files = sorted(x for x in os.listdir(BACKUP_DIR) if x.startswith("state-") and x.endswith(".json"))
        for old in files[:-BACKUP_KEEP]:
            try:
                os.remove(os.path.join(BACKUP_DIR, old))
            except OSError:
                pass
        return name
    except OSError:
        return ""


def backup_count():
    try:
        return len([x for x in os.listdir(BACKUP_DIR) if x.startswith("state-") and x.endswith(".json")])
    except OSError:
        return 0


def list_backups():
    out = []
    try:
        for n in sorted(os.listdir(BACKUP_DIR), reverse=True):
            if not (n.startswith("state-") and n.endswith(".json")):
                continue
            p = os.path.join(BACKUP_DIR, n)
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
                evs = d.get("events") or []
                goals = [e for e in evs if isinstance(e, dict) and e.get("sc")]
                out.append({"name": n, "mtime": int(os.path.getmtime(p) * 1000), "size": os.path.getsize(p), "events": len(evs),
                            "score": d.get("score") or "", "h": ((d.get("teams") or {}).get("h") or {}).get("name", ""),
                            "a": ((d.get("teams") or {}).get("a") or {}).get("name", "")})
            except (OSError, ValueError, AttributeError):
                continue
    except OSError:
        pass
    return out


STATE_VER = [int(time.time())]


def _write_state_locked(text):
    global STATE_TEXT
    STATE_TEXT = text
    STATE_VER[0] += 1
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, STATE_PATH)


def restore_backup(name):
    if not re.match(r"^state-[0-9a-z\-]+\.json$", name or ""):
        return False, "Name ungueltig"
    p = os.path.join(BACKUP_DIR, name)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False, "Sicherung nicht lesbar"
    if not isinstance(d, dict):
        return False, "Sicherung ungueltig"
    with STATE_LOCK:
        make_backup(STATE_TEXT, "vor-wiederherstellung")
        d["epoch"] = now_ms()
        d["cfgRev"] = now_ms()
        _write_state_locked(json.dumps(d, ensure_ascii=False))
    return True, ""


def store_state(text):
    new = json.loads(text)  # Pruefung: muss gueltiges JSON sein
    with STATE_LOCK:
        # Veraltete Tagger Fenster (vor einem Zuruecksetzen geoeffnet) duerfen den Stand nicht ueberschreiben
        try:
            old = json.loads(STATE_TEXT)
        except (ValueError, TypeError):
            old = {}
        if not isinstance(old, dict):
            old = {}
        try:
            old_ep = float(old.get("epoch") or 0)
        except (ValueError, TypeError, AttributeError):
            old_ep = 0
        try:
            new_ep = float(new.get("epoch") or 0) if isinstance(new, dict) else 0
        except (ValueError, TypeError):
            new_ep = 0
        if new_ep < old_ep:
            return False
        # Vereinswechsel (cfgRev): ein Fenster mit altem Stand darf Mannschaften, Kader und Sportart nicht zurueckschreiben
        if isinstance(new, dict):
            try:
                if float(new.get("cfgRev") or 0) < float(old.get("cfgRev") or 0):
                    for k in ("teams", "roster", "sport", "len", "info", "cfgRev"):
                        if k in old:
                            new[k] = old[k]
                    text = json.dumps(new, ensure_ascii=False)
            except (ValueError, TypeError):
                pass
        # Down und Distance (ddRev): ein Fenster mit aelterem Stand darf Down und Distance nicht zurueckschreiben
        if isinstance(new, dict):
            try:
                if float(new.get("ddRev") or 0) < float(old.get("ddRev") or 0):
                    new["dd"] = old.get("dd")
                    new["ddRev"] = old.get("ddRev")
                    text = json.dumps(new, ensure_ascii=False)
            except (ValueError, TypeError):
                pass
        # Ausfallschutz: vor jedem Verlust von Markierungen und sonst etwa jede Minute sichern
        old_n, new_n = len(old.get("events") or []), _ev_count(text)
        if old_n > 0 and (new_n == 0 or old_n - new_n >= 2):
            make_backup(STATE_TEXT, "vorher")
        elif new_n > 0 and time.time() - BACKUP_LAST[0] >= 60:
            make_backup(text)
        _write_state_locked(text)
    return True


# ----------------------------------------------------------------------------
# Handy Tagger: Eingang fuer Markierungen vom Telefon (der Tagger am Laptop holt sie ab)
# ----------------------------------------------------------------------------
INBOX = []
INBOX_LOCK = threading.Lock()
INBOX_SEQ = [0]
TAGGER_SEEN = [0.0]
TAG_CIDS = {}


def inbox_add(kind, typ="", side="h", p1="", p2="", ago=0):
    with INBOX_LOCK:
        INBOX_SEQ[0] += 1
        cutoff = now_ms() - 6 * 3600 * 1000
        INBOX[:] = [x for x in INBOX if x["ts"] > cutoff][-300:]
        item = {"seq": INBOX_SEQ[0], "kind": kind, "type": typ, "side": side, "p1": p1, "p2": p2, "ts": now_ms() - max(0, min(int(ago), 120000))}
        INBOX.append(item)
        return item["seq"]


def inbox_claim():
    TAGGER_SEEN[0] = time.time()
    with INBOX_LOCK:
        items = list(INBOX)
        del INBOX[:]
    return items


# ----------------------------------------------------------------------------
# Mannschaftsprofile
# ----------------------------------------------------------------------------
CLUBS_PATH = os.path.join(DATA_DIR, "vereine.json")
CLUBS_LOCK = threading.Lock()


def club_logo_path(cid):
    return os.path.join(DATA_DIR, "club-%s.png" % re.sub(r"[^a-z0-9]", "", str(cid or "").lower())[:16])


def clubs_load():
    try:
        with open(CLUBS_PATH, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("clubs"), list):
            for c in d["clubs"]:
                c["hasLogo"] = os.path.exists(club_logo_path(c.get("id")))
            d.setdefault("active", {})
            return d
    except (OSError, ValueError):
        pass
    return {"clubs": [], "active": {}}


def _txt(v, n):
    return str(v if v is not None else "").strip()[:n]


def _color(v, dflt):
    v = str(v or "")
    return v if re.match(r"^#[0-9a-fA-F]{6}$", v) else dflt


def clubs_clean(d):
    out = []
    for c in (d.get("clubs") or [])[:60]:
        if not isinstance(c, dict):
            continue
        cid = re.sub(r"[^a-z0-9]", "", str(c.get("id") or "").lower())[:16] or secrets.token_hex(4)
        teams = []
        for t in (c.get("teams") or [])[:30]:
            if not isinstance(t, dict):
                continue
            players = []
            for p in (t.get("players") or [])[:80]:
                if isinstance(p, dict) and (_txt(p.get("name"), 60) or _txt(p.get("n"), 3)):
                    players.append({"n": _txt(p.get("n"), 3), "name": _txt(p.get("name"), 60), "pos": _txt(p.get("pos"), 20)})
            sport = _txt(t.get("sport"), 12)
            teams.append({"id": re.sub(r"[^a-z0-9]", "", str(t.get("id") or "").lower())[:16] or secrets.token_hex(4),
                          "name": _txt(t.get("name"), 40) or "Mannschaft",
                          "sport": sport if sport in ("fussball", "handball", "football") else "", "liga": _txt(t.get("liga"), 80), "players": players})
        out.append({"id": cid, "name": _txt(c.get("name"), 50) or "Verein", "short": _txt(c.get("short"), 40),
                    "color": _color(c.get("color"), "#c8202f"), "color2": _color(c.get("color2"), "#ffffff"), "teams": teams})
    return out


def clubs_save(d):
    with CLUBS_LOCK:
        cur = clubs_load()
        data = {"clubs": clubs_clean(d), "active": d.get("active") if isinstance(d.get("active"), dict) else cur.get("active", {})}
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = CLUBS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CLUBS_PATH)
        keep = set(c["id"] for c in data["clubs"])
        try:
            for n in os.listdir(DATA_DIR):
                m = re.match(r"^club-([a-z0-9]+)\.png$", n)
                if m and m.group(1) not in keep:
                    os.remove(os.path.join(DATA_DIR, n))
        except OSError:
            pass
        return clubs_load()


def roster_text(team, with_pos=False):
    lines = []
    for p in team.get("players") or []:
        n, nm, pos = p.get("n", ""), p.get("name", ""), p.get("pos", "")
        if with_pos and pos and nm:
            nm = "%s, %s" % (nm, pos)
        lines.append(("%s %s" % (n, nm)).strip())
    return "\n".join(l for l in lines if l)


def clubs_apply(side, cid, tid):
    if side not in ("h", "a"):
        return False, "Seite fehlt"
    data = clubs_load()
    club = next((c for c in data["clubs"] if c["id"] == cid), None)
    if not club:
        return False, "Verein nicht gefunden"
    team = next((t for t in club["teams"] if t["id"] == tid), None)
    target = os.path.join(DATA_DIR, "logo-%s.png" % side)
    src = club_logo_path(cid)
    rev = now_ms()
    try:
        if os.path.exists(src):
            shutil.copyfile(src, target)
        elif os.path.exists(target):
            os.remove(target)
    except OSError as e:
        return False, str(e)
    with STATE_LOCK:
        try:
            st = json.loads(STATE_TEXT or "{}")
        except ValueError:
            st = {}
        tm = st.setdefault("teams", {}).setdefault(side, {})
        tm["name"] = club["name"]
        tm["short"] = club["short"] or club["name"][:3].upper()
        tm["color"] = club["color"]
        tm["logo"] = ("/logo/%s?v=%d" % (side, rev)) if os.path.exists(target) else ""
        if team:
            fb = (team.get("sport") or st.get("sport")) == "football"
            st.setdefault("roster", {})[side] = roster_text(team, fb)
            tm["squad"] = team["name"]
            if side == "h" and team.get("sport"):
                st["sport"] = team["sport"]
        st["cfgRev"] = rev
        _write_state_locked(json.dumps(st, ensure_ascii=False))
    with CLUBS_LOCK:
        data["active"][side] = {"club": cid, "team": tid}
        try:
            with open(CLUBS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        except OSError:
            pass
    return True, ""


PREP_PATH = os.path.join(DATA_DIR, "vorbereitung.json")

# ----------------------------------------------------------------------------
# Sponsoren: Verwaltung, Einblendung im Stream (Overlay /sponsor) und Automatik
# ----------------------------------------------------------------------------
SPONSOR_PATH = os.path.join(DATA_DIR, "sponsoren.json")
SPONSOR_LOCK = threading.Lock()
SPONSOR_KINDS = ("lower", "corner", "full")
SPONSOR_USES = ("any", "play", "half", "manual")
SPONSOR_DEFAULTS = {
    "auto": True, "playEnd": True, "playGap": 90, "halftime": True, "halfRepeat": 150,
    "interval": False, "intervalMin": 15, "scPlay": "", "scHalf": "", "scInt": "", "fixedOn": True, "fixedShow": 8, "fixedPos": "br",
}
SPONSOR_RT = {"seq": 0, "item": None, "t0": 0, "dur": 0, "last_auto": 0, "last_any": 0, "scene": None, "token": 0}


def _sp_int(v, lo, hi, dflt):
    try:
        return max(lo, min(hi, int(float(v))))
    except (ValueError, TypeError):
        return dflt


def sponsor_load():
    try:
        with open(SPONSOR_PATH, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("sponsors", [])
    d.setdefault("stats", {})
    if not isinstance(d.get("scenes"), list):
        d["scenes"] = []
    st = dict(SPONSOR_DEFAULTS)
    if isinstance(d.get("settings"), dict):
        st.update(d["settings"])
    d["settings"] = st
    return d


def _sponsor_write(d):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = SPONSOR_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, SPONSOR_PATH)


def sponsor_clean(x, old=None):
    old = old or {}
    kind = x.get("kind") if x.get("kind") in SPONSOR_KINDS else old.get("kind", "lower")
    use = x.get("use") if x.get("use") in SPONSOR_USES else old.get("use", "any")
    bg = x.get("bg") if x.get("bg") in ("white", "dark", "none") else old.get("bg", "white")
    return {
        "id": old.get("id") or re.sub(r"[^a-z0-9]", "", str(x.get("id") or ""))[:16] or ("s%d" % now_ms()),
        "name": _txt(x.get("name"), 60) or old.get("name", "Sponsor"),
        "slogan": _txt(x.get("slogan"), 90),
        "label": _txt(x.get("label"), 40) if "label" in x else old.get("label", ""),
        "pos": x.get("pos") if x.get("pos") in ("tr", "tl", "br", "bl") else old.get("pos", "tr"),
        "color": _color(x.get("color"), old.get("color", "#19b45a")),
        "kind": kind, "use": use, "bg": bg,
        "dur": _sp_int(x.get("dur"), 3, 60, old.get("dur", 8)),
        "fixed": bool(x.get("fixed")), "active": bool(x.get("active", True)),
        "logo": old.get("logo", ""),
    }


def sponsor_logo_path(sid, ext):
    return os.path.join(DATA_DIR, "sponsor-%s.%s" % (re.sub(r"[^a-z0-9]", "", str(sid))[:16], ext))


def sponsor_save(x):
    with SPONSOR_LOCK:
        d = sponsor_load()
        sid = str(x.get("id") or "")
        old = next((s for s in d["sponsors"] if s["id"] == sid), None)
        new = sponsor_clean(x, old)
        if old:
            d["sponsors"][d["sponsors"].index(old)] = new
        else:
            d["sponsors"].append(new)
        _sponsor_write(d)
        return new


def sponsor_delete(sid):
    with SPONSOR_LOCK:
        d = sponsor_load()
        gone = [s for s in d["sponsors"] if s["id"] == sid]
        d["sponsors"] = [s for s in d["sponsors"] if s["id"] != sid]
        d["stats"].pop(sid, None)
        _sponsor_write(d)
    for s in gone:
        if s.get("logo"):
            try:
                os.remove(sponsor_logo_path(sid, s["logo"]))
            except OSError:
                pass


def sponsor_set_logo(sid, data):
    """Logo speichern (PNG, JPG oder WebP). Leere Daten loeschen das Logo."""
    with SPONSOR_LOCK:
        d = sponsor_load()
        sp = next((s for s in d["sponsors"] if s["id"] == sid), None)
        if not sp:
            return False, "Sponsor nicht gefunden"
        if sp.get("logo"):
            try:
                os.remove(sponsor_logo_path(sid, sp["logo"]))
            except OSError:
                pass
            sp["logo"] = ""
        if data:
            try:
                raw = base64.b64decode(str(data).split(",", 1)[-1])
            except (ValueError, TypeError):
                return False, "Bild ungueltig"
            if len(raw) > 3 * 1024 * 1024:
                return False, "Bild zu gross (max. 3 MB)"
            if raw.startswith(b"\x89PNG"):
                ext = "png"
            elif raw.startswith(b"\xff\xd8"):
                ext = "jpg"
            elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
                ext = "webp"
            else:
                return False, "Bitte PNG, JPG oder WebP verwenden"
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(sponsor_logo_path(sid, ext), "wb") as fh:
                fh.write(raw)
            sp["logo"] = ext
        sp["logoV"] = now_ms()
        _sponsor_write(d)
    return True, ""


def sponsor_settings_save(x):
    with SPONSOR_LOCK:
        d = sponsor_load()
        st = d["settings"]
        for k in ("auto", "playEnd", "halftime", "interval", "fixedOn"):
            if k in x:
                st[k] = bool(x[k])
        st["playGap"] = _sp_int(x.get("playGap", st["playGap"]), 10, 900, 90)
        st["halfRepeat"] = _sp_int(x.get("halfRepeat", st["halfRepeat"]), 30, 900, 150)
        st["intervalMin"] = _sp_int(x.get("intervalMin", st["intervalMin"]), 1, 90, 15)
        st["fixedShow"] = _sp_int(x.get("fixedShow", st["fixedShow"]), 3, 60, 8)
        ids = {c["id"] for c in d["scenes"]}
        for k in ("scPlay", "scHalf", "scInt"):
            if k in x:
                st[k] = x[k] if x[k] in ids else ""
        if x.get("fixedPos") in ("br", "bl", "tr", "tl"):
            st["fixedPos"] = x["fixedPos"]
        _sponsor_write(d)
        return st


def _sponsor_pub(s):
    return {"id": s["id"], "name": s["name"], "slogan": s.get("slogan", ""), "label": s.get("label", ""), "pos": s.get("pos", "tr"), "color": s.get("color", "#19b45a"),
            "kind": s.get("kind", "lower"), "bg": s.get("bg", "white"), "dur": s.get("dur", 8),
            "logo": ("/sponsor-logo/%s?v=%s" % (s["id"], s.get("logoV", 0))) if s.get("logo") else ""}


def sponsor_public():
    """Alles, was das Overlay braucht (ohne Anmeldung abrufbar)."""
    d = sponsor_load()
    rt = SPONSOR_RT
    t = now_ms()
    item = rt["item"] if rt["item"] and t < rt["t0"] + rt["dur"] * 1000 else None
    fixed = [_sponsor_pub(s) for s in d["sponsors"] if s.get("fixed") and s.get("active", True)]
    st = d["settings"]
    return {"now": t, "seq": rt["seq"], "t0": rt["t0"], "dur": rt["dur"], "item": item,
            "fixed": fixed if st.get("fixedOn") else [], "preload": [_sponsor_pub(s)["logo"] for s in d["sponsors"] if s.get("logo") and s.get("active", True)], "half": sponsor_is_half(), "football": sponsor_game().get("sport") == "football", "sceneMore": bool(rt["scene"] and rt["scene"].get("more")), "fixedShow": st.get("fixedShow", 8), "fixedPos": st.get("fixedPos", "br")}


def sponsor_pick(reason, sid=None):
    """Waehlt den naechsten Sponsor (am seltensten gezeigt zuerst) passend zum Anlass."""
    d = sponsor_load()
    pool = [s for s in d["sponsors"] if s.get("active", True)]
    if sid:
        return next((s for s in pool if s["id"] == sid), None), d
    pool = [s for s in pool if not s.get("fixed")]
    ok = {"play": ("any", "play"), "half": ("any", "half"), "interval": ("any",), "manual": ("any", "play", "half", "manual")}.get(reason, ("any",))
    pool = [s for s in pool if s.get("use", "any") in ok]
    if not pool:
        return None, d
    pool.sort(key=lambda s: (d["stats"].get(s["id"], {}).get("n", 0), d["stats"].get(s["id"], {}).get("last", 0)))
    return pool[0], d


def sponsor_show(reason="manual", sid=None, force=False, dur_override=None):
    """Blendet einen Sponsor im Stream ein. Gibt (ok, Text) zurueck."""
    t = now_ms()
    rt = SPONSOR_RT
    if not force:
        if rt["item"] and t < rt["t0"] + rt["dur"] * 1000 + 400:
            return False, "Es laeuft schon eine Einblendung."
        try:
            if fx_state().get("air", {}).get("active"):
                return False, "Gerade laeuft ein Replay."
        except Exception:  # noqa: BLE001
            pass
    with SPONSOR_LOCK:
        sp, d = sponsor_pick(reason, sid)
        if not sp:
            return False, "Kein passender Sponsor vorhanden."
        dur = _sp_int(dur_override if dur_override else sp.get("dur"), 3, 60, 8)
        rt["seq"] += 1
        rt["item"] = _sponsor_pub(sp)
        rt["t0"] = t + 150
        rt["dur"] = dur
        rt["last_any"] = t
        if reason != "manual":
            rt["last_auto"] = t
        stt = d["stats"].setdefault(sp["id"], {"n": 0, "sec": 0, "last": 0})
        stt["n"] += 1
        stt["sec"] += dur
        stt["last"] = t
        try:
            _sponsor_write(d)
        except OSError:
            pass
    return True, sp["name"]


def scene_clean(x, old=None):
    old = old or {}
    ids = {s["id"] for s in sponsor_load()["sponsors"]}
    steps = []
    for st in (x.get("steps") or [])[:40]:
        if isinstance(st, dict) and st.get("sid") in ids:
            steps.append({"sid": st["sid"], "dur": _sp_int(st.get("dur"), 0, 60, 0) if st.get("dur") else 0, "gap": _sp_int(st.get("gap"), 0, 300, 3)})
    return {"id": old.get("id") or re.sub(r"[^a-z0-9]", "", str(x.get("id") or ""))[:16] or ("c%d" % now_ms()),
            "name": _txt(x.get("name"), 60) or old.get("name", "Szene"), "steps": steps, "seamless": bool(x.get("seamless")), "loop": bool(x.get("loop"))}


def scene_save(x):
    with SPONSOR_LOCK:
        d = sponsor_load()
        old = next((c for c in d["scenes"] if c["id"] == str(x.get("id") or "")), None)
        new = scene_clean(x, old)
        if old:
            d["scenes"][d["scenes"].index(old)] = new
        else:
            d["scenes"].append(new)
        _sponsor_write(d)
        return new


def scene_delete(cid):
    with SPONSOR_LOCK:
        d = sponsor_load()
        d["scenes"] = [c for c in d["scenes"] if c["id"] != cid]
        for k in ("scPlay", "scHalf", "scInt"):
            if d["settings"].get(k) == cid:
                d["settings"][k] = ""
        _sponsor_write(d)


def scene_running():
    return SPONSOR_RT["scene"] is not None


def _scene_run(sc, token, auto):
    rt = SPONSOR_RT
    try:
        n = len(sc["steps"])
        loop = bool(sc.get("loop"))
        while True:
            for i, stp in enumerate(sc["steps"]):
                if rt["token"] != token:
                    return
                if loop and auto and not sponsor_is_half():
                    return
                more = loop or i < n - 1
                rt["scene"] = {"id": sc["id"], "name": sc["name"], "step": i + 1, "total": n, "more": more}
                ok, _ = sponsor_show("manual", stp["sid"], force=True, dur_override=stp.get("dur") or None)
                dur = rt["dur"] if ok else 0
                if sc.get("seamless"):
                    end = time.time() + dur - (0.2 if more else 0)   # naechster Schritt startet nahtlos (Show Verzoegerung 150 ms)
                else:
                    end = time.time() + dur + (stp.get("gap", 3) if more else 0)
                while time.time() < end:
                    if rt["token"] != token:
                        return
                    time.sleep(0.25)
            if not loop:
                return
    finally:
        if rt["token"] == token:
            rt["scene"] = None
            if auto:
                rt["last_auto"] = now_ms()


def scene_play(cid, auto=False):
    d = sponsor_load()
    sc = next((c for c in d["scenes"] if c["id"] == cid), None)
    if not sc or not sc["steps"]:
        return False, "Die Szene hat keine Schritte."
    if auto:
        if scene_running() or (SPONSOR_RT["item"] and now_ms() < SPONSOR_RT["t0"] + SPONSOR_RT["dur"] * 1000 + 400):
            return False, "Es laeuft schon eine Einblendung."
        try:
            if fx_state().get("air", {}).get("active"):
                return False, "Gerade laeuft ein Replay."
        except Exception:  # noqa: BLE001
            pass
    SPONSOR_RT["token"] += 1
    tok = SPONSOR_RT["token"]
    SPONSOR_RT["scene"] = {"id": sc["id"], "name": sc["name"], "step": 0, "total": len(sc["steps"])}
    if auto:
        SPONSOR_RT["last_auto"] = now_ms()
    threading.Thread(target=_scene_run, args=(sc, tok, auto), daemon=True).start()
    return True, sc["name"]


def sponsor_stop():
    SPONSOR_RT["token"] += 1
    SPONSOR_RT["scene"] = None
    with SPONSOR_LOCK:
        SPONSOR_RT["seq"] += 1
        SPONSOR_RT["item"] = None
        SPONSOR_RT["dur"] = 0


def sponsor_trigger(event):
    """Vom Tagger gemeldet: 'play' = Spielzug beendet (American Football)."""
    st = sponsor_load()["settings"]
    if not st.get("auto"):
        return False, "Automatik ist aus."
    if event == "play":
        if not st.get("playEnd"):
            return False, "Spielzug Einblendung ist aus."
        if now_ms() - SPONSOR_RT["last_auto"] < st.get("playGap", 90) * 1000:
            return False, "Mindestabstand noch nicht erreicht."
        sc = sponsor_load()["settings"].get("scPlay")
        return scene_play(sc, True) if sc else sponsor_show("play")
    return False, "Unbekannt"


def sponsor_game():
    with STATE_LOCK:
        txt = STATE_TEXT
    try:
        g = json.loads(txt or "{}")
    except ValueError:
        g = {}
    return g if isinstance(g, dict) else {}


def sponsor_is_half(g=None):
    g = g if g is not None else sponsor_game()
    return g.get("h1End") is not None and g.get("h2") is None and g.get("h2End") is None


def sponsor_loop():
    """Automatik: Halbzeit und feste Zeitabstaende (der Spielzug Anlass kommt vom Tagger)."""
    half_last = 0
    last_interval = now_ms()
    prev_half = None
    prev_starts = (False, False, False, False)
    while True:
        time.sleep(2)
        try:
            # Tagger: Halbzeit -> OBS Szene Halbzeit, Start 1./2. Halbzeit (oder Viertel) -> OBS Szene Spiel
            g0 = sponsor_game()
            hf = sponsor_is_half(g0)
            starts = tuple(g0.get(k) is not None for k in ("h1", "q2", "h2", "q4"))
            if prev_half is not None and OBS is not None and OBS.connected:
                oc = CFG.get("obs") or {}
                if oc.get("auto_scene", True):
                    try:
                        if hf and not prev_half:
                            OBS.set_scene(oc.get("scene_half") or "Halbzeit")
                        elif any(n and not o for n, o in zip(starts, prev_starts)):
                            fsc = OBS.football_scene_name() if hasattr(OBS, "football_scene_name") else ""
                            use_fb = fsc and g0.get("sport") == "football" and fsc in (getattr(OBS, "scenes", None) or [])
                            OBS.set_scene(fsc if use_fb else (oc.get("scene") or "Spiel"))
                    except Exception:  # noqa: BLE001
                        pass
            prev_half = hf
            prev_starts = starts
            st = sponsor_load()["settings"]
            if not st.get("auto"):
                half_last = 0
                continue
            with STATE_LOCK:
                txt = STATE_TEXT
            try:
                g = json.loads(txt or "{}")
            except ValueError:
                g = {}
            t = now_ms()
            half = g.get("h1End") is not None and g.get("h2") is None and g.get("h2End") is None
            if half and st.get("halftime"):
                if half_last == 0:
                    half_last = t - st.get("halfRepeat", 150) * 1000 + 6000
                if t - half_last >= st.get("halfRepeat", 150) * 1000:
                    ok, _ = scene_play(st["scHalf"], True) if st.get("scHalf") else sponsor_show("half")
                    if ok:
                        half_last = t
            else:
                half_last = 0
            if st.get("interval") and g.get("startedAt") and not half:
                if t - max(last_interval, SPONSOR_RT["last_any"]) >= st.get("intervalMin", 15) * 60000:
                    ok, _ = scene_play(st["scInt"], True) if st.get("scInt") else sponsor_show("interval")
                    if ok:
                        last_interval = t
        except Exception:  # noqa: BLE001
            pass

KOM_PATH = os.path.join(DATA_DIR, "kommentar.json")
KOM_LOCK = threading.Lock()


def kom_load():
    try:
        with open(KOM_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def kom_apply(d):
    """Notizen und Merker des Kommentator-Panels speichern (je Schluessel, der neueste Stand gewinnt)."""
    with KOM_LOCK:
        cur = kom_load()
        if d.get("clear"):
            cur = {}
        items = d.get("items")
        if not isinstance(items, dict):
            items = {}
            if d.get("key") is not None:
                items[d.get("key")] = d.get("v")
        for k, v in list(items.items())[:60]:
            k = _txt(k, 80)
            if not k:
                continue
            v = _txt(v, 4000) if isinstance(v, str) else ("1" if v else "")
            if v:
                cur[k] = {"v": v, "t": now_ms()}
            else:
                cur.pop(k, None)
        if len(cur) > 800:
            for k in sorted(cur, key=lambda x: cur[x].get("t", 0))[:len(cur) - 800]:
                cur.pop(k, None)
        try:
            tmp = KOM_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cur, f, ensure_ascii=False)
            os.replace(tmp, KOM_PATH)
        except OSError:
            return cur, False
        return cur, True


def prep_load():
    try:
        with open(PREP_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# ----------------------------------------------------------------------------
# Fussball.de: Spieldaten aus einer Spielseite lesen
# ----------------------------------------------------------------------------
def _fd_text(h):
    import html as _h
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", _h.unescape(h)).strip()


def _fd_clean(v):
    import html as _h
    v = re.sub(r"(?s)<[^>]+>", " ", str(v or ""))
    return re.sub(r"\s+", " ", _h.unescape(v)).strip()


_FD_CUT = re.compile(r"\s+(?:Ergebnis|Spielbericht|Livetickerr?|Liveticker|Torsch\u00fctzen|Spielinfo|Spielverlauf|Aufstellung)\b.*$", re.I)
_FD_LABELS = ("umgebung", "ort", "spielort", "spielst\u00e4tte", "platz", "sportanlage", "adresse", "anfahrt", "karte", "route")


def _fd_name(v):
    v = _FD_CUT.sub("", _fd_clean(v)).strip(" -:|")
    return v[:120]


def _fd_time_near(text, pos):
    seg = text[pos:pos + 80]
    m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b(?!\.\d)", seg)
    return "%02d:%s" % (int(m.group(1)), m.group(2)) if m else ""


def fussballde_parse(html):
    """Liest Mannschaften, Datum, Anstoss, Liga, Ort und Spiel-ID aus dem Quelltext einer Fussball.de Spielseite."""
    out = {"home": "", "away": "", "datum": "", "zeit": "", "liga": "", "ort": "", "sid": "", "alt": ""}
    liga_title = ""
    # 1) strukturierte Daten (schema.org SportsEvent)
    for m in re.finditer(r'(?is)<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        for it in (data if isinstance(data, list) else [data]):
            if not isinstance(it, dict) or "Event" not in str(it.get("@type", "")):
                continue
            ht, at = it.get("homeTeam"), it.get("awayTeam")
            if isinstance(ht, dict) and isinstance(at, dict):
                out["home"] = out["home"] or _fd_name(ht.get("name"))
                out["away"] = out["away"] or _fd_name(at.get("name"))
            mm = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?", str(it.get("startDate") or ""))
            if mm:
                out["datum"] = out["datum"] or "%s-%s-%s" % mm.group(1, 2, 3)
                if mm.group(4) and not (mm.group(4) == "00" and mm.group(5) == "00"):
                    out["zeit"] = out["zeit"] or "%s:%s" % mm.group(4, 5)
            loc = it.get("location")
            if isinstance(loc, dict):
                out["ort"] = out["ort"] or _fd_clean(loc.get("name"))
    # 2) HTML Klassen der Spielseite
    if not (out["home"] and out["away"]):
        names = [_fd_name(x) for x in re.findall(r'(?is)<[^>]+class=["\'][^"\']*\bclub-name\b[^"\']*["\'][^>]*>(.*?)</', html)]
        names = [n for n in names if n]
        if len(names) >= 2:
            out["home"], out["away"] = names[0], names[1]
    # 3) Seitentitel: "Heim - Gast Ergebnis: Liga | ..."
    if not (out["home"] and out["away"]) or not out["liga"]:
        for pat in (r'(?is)<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', r"(?is)<title[^>]*>(.*?)</title>"):
            m = re.search(pat, html)
            if not m:
                continue
            t = _fd_clean(m.group(1))
            lm = re.search(r"Ergebnis:\s*([^|]+)", t)
            if lm:
                liga_title = lm.group(1).strip(" -,")
            t = t.split("|")[0].strip()
            mm = re.match(r"^(.+?)\s+(?:-|\u2013|:|vs\.?|gegen)\s+(.+?)$", t)
            if mm and not (out["home"] and out["away"]):
                out["home"], out["away"] = _fd_name(mm.group(1)), _fd_name(mm.group(2))
            if out["home"] and out["away"]:
                break
    text = _fd_text(html)
    # Datum und Anstoss
    dm = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if not out["datum"] and dm:
        out["datum"] = "%s-%02d-%02d" % (dm.group(3), int(dm.group(2)), int(dm.group(1)))
    if not out["zeit"]:
        m = re.search(r"(\d{1,2}):(\d{2})\s*Uhr", text)
        if m:
            out["zeit"] = "%02d:%s" % (int(m.group(1)), m.group(2))
        elif dm:
            out["zeit"] = _fd_time_near(text, dm.end())
        if not out["zeit"]:
            m = re.search(r"Ansto(?:ss|\u00df)\w*\s*:?\s*", text, re.I)
            if m:
                out["zeit"] = _fd_time_near(text, m.end())
    # Wettbewerb
    out["liga"] = liga_title
    if not out["liga"]:
        m = re.search(r"Ergebnis:\s*([^|]{3,60}?)(?:\s{2,}|\s+(?:Herren|Damen|Frauen|Senioren|Alte)\b|$)", text)
        if m:
            out["liga"] = m.group(1).strip(" -,")
    if not out["liga"]:
        for pat in (r'(?is)class=["\'][^"\']*\b(?:competition|stage-name|staffel|league)[^"\']*["\'][^>]*>(.*?)</', r"\b(\d\.\s?Kreisklasse|Kreisoberliga|Kreisliga|Bezirksliga|Landesliga|Oberliga|Regionalliga|Pokal|Freundschaftsspiel)\b"):
            m = re.search(pat, html if "class" in pat else text)
            if m:
                v = _fd_clean(m.group(1))
                if 2 < len(v) < 90:
                    out["liga"] = v
                    break
    # Ort (Beschriftungen wie "Umgebung:" sind kein Ort)
    def okort(v):
        v = _fd_clean(v).strip(" :-")
        return v if 3 < len(v) < 90 and v.lower().rstrip(":") not in _FD_LABELS else ""
    ort = okort(out["ort"])
    if not ort:
        m = re.search(r'(?is)class=["\'][^"\']*\b(?:location|venue|stadium)[^"\']*["\'][^>]*>(.*?)</', html)
        ort = okort(m.group(1)) if m else ""
    if not ort:
        m = re.search(r"(?:Spielst\u00e4tte|Austragungsort|Sportanlage|Spielort)\s*:?\s+([^|]{4,80}?)(?:\s{2,}|\s+(?:Spiel|Ansto|Schiedsrichter|Umgebung|Karte|Route|Herren|Damen|Frauen|Senioren)\b|$)", text)
        ort = okort(m.group(1)) if m else ""
    out["ort"] = ort
    m = re.search(r"Spiel-?\s?(?:ID|Kennung|Nr\.?)\s*:?\s*([0-9A-Z]{6,})", text)
    if m:
        out["sid"] = m.group(1)
    for k in ("home", "away", "liga", "ort"):
        out[k] = out[k][:120]
    am = re.search(r"\b(Herren|Damen|Frauen|Senioren|Alte Herren|[A-G]-(?:Junioren|Juniorinnen)|[A-G]-Jugend|Altliga)\b", " ".join([out["liga"], text[:3000]]))
    if am:
        out["alt"] = am.group(1)
    return out


def fussballde_fetch(url, pasted=""):
    """Holt die Spielseite von fussball.de (nur diese Domain) oder nutzt eingefuegten Quelltext."""
    html = ""
    if pasted and len(pasted) > 200:
        html = pasted[:3000000]
    else:
        url = str(url or "").strip()
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url.lstrip("/")
        host = (urlparse(url).hostname or "").lower()
        if not (host == "fussball.de" or host.endswith(".fussball.de")):
            return False, "Bitte einen Link von fussball.de einfügen.", {}
        import urllib.request
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml", "Accept-Language": "de-DE,de;q=0.9", "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                raw = r.read(3000000)
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                cs = r.headers.get_content_charset() or "utf-8"
            html = raw.decode(cs, "replace")
        except Exception as e:  # noqa: BLE001
            return False, "Fussball.de ist nicht erreichbar (%s). Du kannst den Quelltext der Seite unten einfügen." % (str(e)[:80]), {}
    data = fussballde_parse(html)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, "fussballde-letzte-seite.html"), "w", encoding="utf-8") as f:
            f.write(html[:1500000])
    except OSError:
        pass
    if not (data["home"] and data["away"]):
        return False, "Auf der Seite wurden keine Mannschaften gefunden. Ist es ein Link zu einem einzelnen Spiel? Sonst Quelltext einfügen.", {}
    return True, "", data



def _fd_http(url, binary=False, max_bytes=3000000):
    import urllib.request
    host = (urlparse(url).hostname or "").lower()
    if not (host == "fussball.de" or host.endswith(".fussball.de")) or not url.lower().startswith("https://"):
        raise ValueError("Nur fussball.de Adressen")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "image/*,*/*" if binary else "text/html,application/xhtml+xml", "Accept-Language": "de-DE,de;q=0.9", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=12) as r:
        raw = r.read(max_bytes)
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        ctype = r.headers.get("Content-Type", "")
        if binary:
            return raw, ctype.split(";")[0].strip()
        return raw.decode(r.headers.get_content_charset() or "utf-8", "replace"), ctype


def _fd_abs(base, u):
    from urllib.parse import urljoin
    return urljoin(base, _fd_clean(u).replace("&amp;", "&"))


def fussballde_players(html):
    """Spieler (Nummer, Name, Position) aus dem Quelltext einer Mannschaftsseite, soweit erkennbar."""
    names = [_fd_clean(x) for x in re.findall(r'(?is)<[^>]+class=["\'][^"\']*\b(?:player-name|spielername|name-player)\b[^"\']*["\'][^>]*>(.*?)</', html)]
    nums = [_fd_clean(x) for x in re.findall(r'(?is)<[^>]+class=["\'][^"\']*\b(?:player-number|shirt-number|trikotnummer|jersey)\b[^"\']*["\'][^>]*>(.*?)</', html)]
    names = [n for n in names if n]
    out = []
    for i, nm in enumerate(names[:80]):
        n = nums[i] if len(nums) == len(names) else ""
        out.append({"n": re.sub(r"\D", "", n)[:3], "name": nm[:60], "pos": ""})
    if not out:  # Tabellenzeilen "Nr. Name"
        for m in re.finditer(r"(?is)<tr[^>]*>\s*<td[^>]*>\s*(\d{1,3})\s*</td>\s*<td[^>]*>(.*?)</td>", html):
            nm = _fd_clean(m.group(2))
            if nm:
                out.append({"n": m.group(1), "name": nm[:60], "pos": ""})
    return out[:80]


def fussballde_facts(html):
    """Kennzahlen im Stil 'Wert, darunter Beschriftung' (Wettbewerb, Tabellenplatz, Punkte, Torverhaeltnis, Spielklasse)."""
    txt = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    txt = re.sub(r"(?is)<[^>]+>", "\n", txt)
    lines = [_fd_clean(x) for x in txt.split("\n")]
    lines = [x for x in lines if x]
    keys = {"wettbewerb": "liga", "spielklasse": "", "tabellenplatz": "", "punkte": "", "torverhältnis": "", "torverhaeltnis": ""}
    out = {}
    for i, ln in enumerate(lines):
        k = keys.get(ln.lower().strip(": "))
        if k == "liga" and i > 0 and k not in out:
            v = lines[i - 1]
            if v.lower().strip(": ") not in keys and len(v) < 80:
                out[k] = v
    return out


def fussballde_club_parse(html, base):
    """Verein aus der Vereinsseite (oder Mannschaftsseite): Name, Logo Adresse, Mannschaften, Spieler."""
    out = {"name": "", "logo": "", "teams": [], "players": [], "liga": ""}
    for pat in (r'(?is)<[^>]+class=["\'][^"\']*\bclub-name\b[^"\']*["\'][^>]*>(.*?)</', r"(?is)<h1[^>]*>(.*?)</h1>", r'(?is)<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', r"(?is)<title[^>]*>(.*?)</title>"):
        m = re.search(pat, html)
        if m:
            v = re.split(r"\s*[|]\s*|\s+-\s+(?:Verein|Mannschaft|Spielplan|Kader)", _fd_clean(m.group(1)))[0].strip()
            v = re.sub(r"^(?:Verein|Mannschaft)\s*:?\s*", "", v)
            if 2 < len(v) < 80:
                out["name"] = v
                break
    cands = []
    m = re.search(r'(?is)<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html)
    if m:
        cands.append(m.group(1))
    for m in re.finditer(r'(?is)<img[^>]+(?:class=["\'][^"\']*(?:club|logo|crest|wappen)[^"\']*["\'][^>]*)?src=["\']([^"\']*(?:getLogo|logo|wappen|crest)[^"\']*)["\']', html):
        cands.append(m.group(1))
    for m in re.finditer(r'(?is)<img[^>]+class=["\'][^"\']*(?:club|logo|crest|wappen)[^"\']*["\'][^>]*?(?:data-src|src)=["\']([^"\']+)["\']', html):
        cands.append(m.group(1))
    for c in cands:
        u = _fd_abs(base, c)
        if u.startswith("//"):
            u = "https:" + u
        if urlparse(u).hostname and (urlparse(u).hostname.endswith("fussball.de")) and "sprite" not in u and not u.endswith(".svg"):
            out["logo"] = u
            break
    seen = set()
    for m in re.finditer(r'(?is)<a[^>]+href=["\']([^"\']*?/mannschaft/[^"\']+)["\'][^>]*>(.*?)</a>', html):
        u = _fd_abs(base, m.group(1)).split("#")[0]
        if u in seen:
            continue
        seen.add(u)
        nm = _fd_clean(m.group(2)) or "Herren"
        out["teams"].append({"name": nm[:40], "url": u, "liga": "", "players": []})
    out["players"] = fussballde_players(html)
    lm = re.search(r"Ergebnis:\s*([^|]+)", _fd_clean(html[:6000]))
    if lm:
        out["liga"] = lm.group(1).strip(" -,")[:80]
    out["facts"] = fussballde_facts(html)
    if out["facts"].get("liga"):
        out["liga"] = out["facts"]["liga"]
    return out


def fussballde_club(url, pasted=""):
    """Verein von fussball.de einlesen: Name, Logo, Mannschaften, Kader."""
    base = "https://www.fussball.de/"
    if pasted and len(pasted) > 200:
        html = pasted[:3000000]
        url = ""
    else:
        url = str(url or "").strip()
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url.lstrip("/")
        url = re.sub(r"^http://", "https://", url, flags=re.I)
        try:
            html, _ct = _fd_http(url)
        except ValueError as e:
            return False, "Bitte einen Link von fussball.de einfügen.", {}
        except Exception as e:  # noqa: BLE001
            return False, "Fussball.de ist nicht erreichbar (%s). Du kannst den Quelltext der Seite unten einfügen." % str(e)[:80], {}
        base = url
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, "fussballde-letzte-seite.html"), "w", encoding="utf-8") as f:
            f.write(html[:1500000])
    except OSError:
        pass
    data = fussballde_club_parse(html, base)
    if not data["name"]:
        return False, "Auf der Seite wurde kein Verein gefunden. Ist es ein Link zur Vereinsseite? Sonst Quelltext einfügen.", {}
    mu = re.search(r'(?is)<(?:link[^>]+rel=["\']canonical["\'][^>]+href|meta[^>]+property=["\']og:url["\'][^>]+content)=["\']([^"\']+)', html)
    page_url = (url or "") + " " + (mu.group(1) if mu else "")
    is_team_page = "/mannschaft/" in page_url or (not data["teams"] and bool(data["players"]))
    if is_team_page:
        # Mannschaftsseite: Links zu Gegnern verwerfen, nur diese Mannschaft behalten
        data["teams"] = [dict({"name": data["name"], "url": url, "liga": data["liga"], "players": data["players"]}, **data.get("facts", {}))]
    elif data["teams"]:
        base_nm = re.sub(r"\s+(?:[IVX]{1,4}|\d{1,2}er)$", "", data["name"]).lower()
        key = base_nm.split()[-1] if base_nm.split() else base_nm
        mine = [t for t in data["teams"] if key and key in t["name"].lower()]
        if mine:
            data["teams"] = mine
    if is_team_page:
        pass
    elif url:
        for t in data["teams"][:6]:
            try:
                th, _c = _fd_http(t["url"])
                t["players"] = fussballde_players(th)
                lm = re.search(r"Ergebnis:\s*([^|]+)", _fd_clean(th[:6000]))
                if lm:
                    t["liga"] = lm.group(1).strip(" -,")[:80]
                t.update(fussballde_facts(th))
            except Exception:  # noqa: BLE001
                pass
    # Name aus der Adresse, falls der gelesene Name nicht dazu passt (z. B. Werbung oder naechster Gegner)
    sm = re.search(r"/mannschaft/([a-z0-9\-]+)/", page_url)
    if sm and is_team_page:
        slug = sm.group(1)
        tr = {"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "Ä": "a", "Ö": "o", "Ü": "u"}
        low = "".join(tr.get(ch, ch) for ch in data["name"]).lower()
        toks = [x for x in re.split(r"[^a-z0-9]+", low) if len(x) > 2]
        if toks and not any(x in slug for x in toks):
            nm = " ".join(w.upper() if re.fullmatch(r"[ivx]{1,4}", w) or w in ("sv", "fc", "tus", "tsv", "vfl", "vfb", "sg", "ft", "rsv", "tb", "spvgg") else w.capitalize() for w in slug.split("-"))
            data["name"] = nm
            for t in data["teams"]:
                t["name"] = nm
    # verschluesselte Namen (Private Use Zeichen) erkennen
    pua = re.compile("[\ue000-\uf8ff]")
    for t in data["teams"]:
        if any(pua.search(p["name"]) for p in t["players"]):
            t["players"] = []
            data["hint"] = "Fussball.de verschluesselt die Spielernamen auf dieser Seite. Der Kader konnte nicht gelesen werden. Bitte den Kader von Hand einfuegen."
    for t in data["teams"]:
        t.pop("url", None)
    if data["logo"]:
        try:
            raw, ct = _fd_http(data["logo"], True, 2000000)
            if raw and (ct.startswith("image/") or raw[:4] == b"\x89PNG"):
                data["logoData"] = "data:%s;base64,%s" % (ct if ct.startswith("image/") else "image/png", base64.b64encode(raw).decode("ascii"))
        except Exception:  # noqa: BLE001
            pass
    data.pop("players", None)
    return True, "", data



def prep_apply(d):
    """Richtet ein Spiel ein: Sportart, Mannschaften, Spielinfo, Spielzeit, Ablauf (optional neues Spiel)."""
    sport = d.get("sport") if d.get("sport") in ("fussball", "handball", "football") else "fussball"
    errs = []
    if d.get("reset"):
        with STATE_LOCK:
            make_backup(STATE_TEXT, "vor-neuem-spiel")
    sides = {"h": d.get("home") or {}, "a": d.get("away") or {}}
    for sd, t in sides.items():
        if not isinstance(t, dict):
            continue
        if t.get("club"):
            ok, err = clubs_apply(sd, str(t.get("club")), str(t.get("team") or ""))
            if not ok:
                errs.append(err)
        else:
            rev = now_ms()
            try:
                lg = os.path.join(DATA_DIR, "logo-%s.png" % sd)
                if os.path.exists(lg):
                    os.remove(lg)
            except OSError:
                pass
            with STATE_LOCK:
                try:
                    st = json.loads(STATE_TEXT or "{}")
                except ValueError:
                    st = {}
                tm = st.setdefault("teams", {}).setdefault(sd, {})
                tm["name"] = _txt(t.get("name"), 50) or ("Heim" if sd == "h" else "Gast")
                tm["short"] = _txt(t.get("short"), 40) or tm["name"]
                tm["color"] = _color(t.get("color"), "#c8202f" if sd == "h" else "#1470b8")
                tm["logo"] = ""
                st.setdefault("roster", {})[sd] = ""
                st["cfgRev"] = rev
                _write_state_locked(json.dumps(st, ensure_ascii=False))
    with STATE_LOCK:
        try:
            st = json.loads(STATE_TEXT or "{}")
        except ValueError:
            st = {}
        st["sport"] = sport
        try:
            ln = int(d.get("len") or 0)
        except (ValueError, TypeError):
            ln = 0
        if 1 <= ln <= 120:
            st.setdefault("len", {})[sport] = ln
        st["info"] = _txt(d.get("info"), 200)
        for k in ("askPlayer", "replay"):
            if k in d:
                st[k] = bool(d[k])
        if "goalOverlay" in d:
            st["goalOverlay"] = bool(d["goalOverlay"])
        st["cfgRev"] = now_ms()
        if d.get("reset"):
            for k in ("h1", "h2", "h1End", "h2End", "q2", "q4", "startedAt"):
                st[k] = None
            st["baseMs"] = 0
            st["stamps"] = {}
            st["events"] = []
            st["nextId"] = 1
            st["score"] = "0:0"
            st["epoch"] = now_ms()
        _write_state_locked(json.dumps(st, ensure_ascii=False))
    form = d.get("form")
    if isinstance(form, dict):
        form["templates"] = prep_load().get("templates") or []
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(PREP_PATH, "w", encoding="utf-8") as f:
                json.dump(form, f, ensure_ascii=False)
        except OSError:
            pass
    sp = d.get("sponsors")
    if isinstance(sp, list):
        with SPONSOR_LOCK:
            sd_ = sponsor_load()
            for x in sd_["sponsors"]:
                x["active"] = x["id"] in sp
            _sponsor_write(sd_)
    return (not errs), "; ".join(errs)


def prep_template(x):
    """Vorlagen pro Mannschaft: speichern oder loeschen (liegen in vorbereitung.json, reisen mit Uebertragen mit)."""
    name = _txt(x.get("name"), 40)
    if not name:
        return None, "Bitte einen Namen eingeben"
    d = prep_load()
    lst = [t for t in (d.get("templates") or []) if isinstance(t, dict) and t.get("name") != name]
    if x.get("action") == "save":
        data = x.get("data")
        if not isinstance(data, dict):
            return None, "Keine Daten"
        lst.append({"name": name, "data": data})
        lst.sort(key=lambda t: t["name"].lower())
    d["templates"] = lst
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(PREP_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError as e:
        return None, str(e)
    return lst, ""


# ----------------------------------------------------------------------------
# Ausfallschutz: Speicherplatz, OBS Aufnahme, Absturz Hinweis
# ----------------------------------------------------------------------------
def _disk_paths():
    """Ordner aus den Einstellungen (Replays und Aufnahmen), sonst Programmordner."""
    out = []
    for k in ("replay_folder", "record_folder"):
        try:
            cand = resolve_replay_dir(CFG.get("obs", {}).get(k) or "")
            while cand and not os.path.isdir(cand) and os.path.dirname(cand) != cand:
                cand = os.path.dirname(cand)
            if cand and os.path.isdir(cand) and cand not in out:
                out.append(cand)
        except (AttributeError, TypeError, OSError):
            pass
    return out or [BASE]


def health_info(obs_snap):
    warns = []
    free = total = 0.0
    drive = ""
    for p in _disk_paths():
        try:
            du = shutil.disk_usage(p)
        except OSError:
            continue
        if not total or du.free / 1e9 < free:
            free, total, drive = du.free / 1e9, du.total / 1e9, (os.path.splitdrive(p)[0] or p)
    warn_gb = float(CFG.get("disk_warn_gb", 15) or 15)
    crit_gb = float(CFG.get("disk_crit_gb", 5) or 5)
    if total:
        if free < crit_gb:
            warns.append({"key": "disk", "level": "crit", "text": "Speicher fast voll (%s): nur noch %.1f GB frei. Aufnahmen koennen abbrechen!" % (drive, free), "actions": [{"label": "Technik öffnen", "href": "/technik"}]})
        elif free < warn_gb:
            warns.append({"key": "disk", "level": "warn", "text": "Wenig Speicherplatz (%s): noch %.1f GB frei (ca. %d Min. Aufnahme)." % (drive, free, int(free * 1000 / 45)), "actions": [{"label": "Technik öffnen", "href": "/technik"}]})
    live = False
    try:
        with STATE_LOCK:
            st = json.loads(STATE_TEXT or "{}")
        live = st.get("startedAt") is not None
    except ValueError:
        pass
    if obs_snap is not None and CFG.get("obs", {}).get("enabled"):
        if not obs_snap.get("connected"):
            pw_a = {"label": "Passwort prüfen", "href": "/settings#wsWrap"}
            if "Anmeldung" in str(getattr(OBS, "last_error", "") or ""):
                warns.append({"key": "obs", "level": "warn", "text": "OBS läuft, aber das WebSocket Passwort passt nicht.", "actions": [pw_a]})
            else:
                warns.append({"key": "obs", "level": "warn", "text": "OBS ist nicht verbunden. Läuft OBS?",
                              "actions": [{"label": "OBS starten", "post": "/api/obs/launch"}, pw_a]})
        elif live and not obs_snap.get("recording"):
            warns.append({"key": "rec", "level": "crit", "text": "Das Spiel laeuft, aber OBS nimmt NICHT auf.",
                          "actions": [{"label": "Aufnahme starten", "post": "/api/record", "body": {"action": "start"}}]})
    try:
        if TECH["warns"] and tech_settings().get("warn", True):
            warns.extend(TECH["warns"])
    except Exception:  # noqa: BLE001
        pass
    try:
        warns.extend(cam_warns())
        warns.extend(update_warns())
    except Exception:  # noqa: BLE001
        pass
    if CRASH["pending"]:
        warns.append({"key": "crash", "level": "info", "text": "Das Programm wurde zuletzt nicht normal beendet. %d Markierungen sind wiederhergestellt." % CRASH["events"], "ack": True})
    rec = bool(obs_snap and obs_snap.get("connected") and obs_snap.get("recording"))
    return {"recording": rec, "obsConnected": bool(obs_snap and obs_snap.get("connected")), "freeGb": round(free, 1), "totalGb": round(total, 1), "drive": drive, "warnings": warns, "live": live,
            "taggerAlive": time.time() - TAGGER_SEEN[0] < 6, "backups": backup_count()}


# ----------------------------------------------------------------------------
# Minimaler WebSocket-Client fuer obs-websocket 5.x (Standardbibliothek)
# ----------------------------------------------------------------------------
# Zustand fuer die Uebergangs-Animation und das Replay-Banner (liest die Seite /fx)
FX_SWITCH = 0.9   # Sekunden nach Start der Animation: Szene wechseln (Flaeche ist komplett zu)
FX_TOTAL = 1.8    # Gesamtdauer der Animation in Sekunden
FX = {"seq": 0, "t0": 0, "kind": "", "air": {"active": False}, "lineup": {"seq": 0, "t0": 0, "dur": 0, "sides": []}}
FX_LOCK = threading.Lock()


def fx_state():
    with FX_LOCK:
        d = dict(FX)
        d["now"] = now_ms()
        return d


def fx_start(kind, lead_ms=160):
    """Startet die Uebergangs-Animation. Gibt den Startzeitpunkt (ms, Serverzeit) zurueck."""
    with FX_LOCK:
        FX["seq"] += 1
        FX["kind"] = kind
        FX["t0"] = now_ms() + lead_ms
        return FX["t0"]


ANALYSE = {"active": False, "uid": "", "path": "", "t": 0.0, "playing": False, "rate": 1.0, "ts": 0, "dur": 0.0, "seq": 0, "fseq": 0}
ANALYSE_FRAME = {"b": b""}


def _roster_parse(txt):
    out = []
    for line in str(txt or "").splitlines():
        line = line.strip()
        m = re.match(r"^(\d{1,3})\s*[.,;:|)\-]*\s*(.*)$", line)
        if m:
            nr, rest = m.group(1), m.group(2).strip()
        else:
            nr, rest = "", line
        name, _, pos = rest.partition(",")
        name, pos = name.strip(), pos.strip()
        if nr or name:
            out.append({"nr": nr, "name": name, "pos": pos})
    return out


# Aufstellung: wer spielt, steht getrennt vom Spielstand, damit kein Fenster mit altem Stand sie ueberschreibt
LINEUP_PATH = os.path.join(DATA_DIR, "aufstellung.json")
LINEUP_LOCK = threading.Lock()


def lineup_info():
    """Kader beider Mannschaften aus dem Spielstand, "on" = in der Aufstellung. Wer nicht mehr im Kader steht, faellt heraus."""
    try:
        with open(LINEUP_PATH, encoding="utf-8") as f:
            sel = json.load(f)
    except (OSError, ValueError):
        sel = {}
    try:
        st = json.loads(STATE_TEXT or "{}")
    except ValueError:
        st = {}
    teams = {}
    for k, dflt in (("h", "#c8202f"), ("a", "#1470b8")):
        tm = (st.get("teams") or {}).get(k) or {}
        on = set(sel.get(k) or [])
        players = [dict(p, on="%s|%s" % (p["nr"], p["name"]) in on) for p in _roster_parse((st.get("roster") or {}).get(k))]
        teams[k] = {"name": str(tm.get("name") or tm.get("short") or ("Heim" if k == "h" else "Gast")), "color": _color(tm.get("color"), dflt),
                    "logo": str(tm.get("logo") or ""), "players": players}
    return {"ok": True, "sport": str(st.get("sport") or "fussball"), "teams": teams, "now": now_ms(), "lineup": fx_state()["lineup"]}


def lineup_save(d):
    cur = {k: ["%s|%s" % (p["nr"], p["name"]) for p in t["players"] if p["on"]] for k, t in lineup_info()["teams"].items()}
    for k in ("h", "a"):
        if isinstance(d.get(k), list):
            cur[k] = [str(x)[:80] for x in d[k][:40]]
    os.makedirs(DATA_DIR, exist_ok=True)
    with LINEUP_LOCK:
        with open(LINEUP_PATH + ".tmp", "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False)
        os.replace(LINEUP_PATH + ".tmp", LINEUP_PATH)


def lineup_show(side, dur):
    """Blendet die Aufstellung ein (h, a oder both = nacheinander), alles andere blendet aus. Das Ende rechnet die Seite /fx selbst aus."""
    sides = {"h": ["h"], "a": ["a"], "both": ["h", "a"]}.get(side, [])
    have = {k: any(p["on"] for p in t["players"]) for k, t in lineup_info()["teams"].items()}
    show = [k for k in sides if have[k]]
    if sides and not show:
        return False, "Zuerst Spieler auswählen."
    with FX_LOCK:
        FX["lineup"] = {"seq": FX["lineup"]["seq"] + 1, "t0": now_ms() + 700, "dur": max(5, min(60, int(dur))) * 1000, "sides": show}
    return True, ""


def player_resolve(raw, side, st):
    """Macht aus dem Eintrag im Tagger (Nummer, Name oder beides) einen Spieler aus dem Kader."""
    raw = str(raw or "").split(" / ")[0].strip()
    if not raw:
        return None
    sides = [side] if side in ("h", "a") else ["h", "a"]
    m = re.match(r"^(\d{1,3})\b\s*(.*)$", raw)
    nr, rest = (m.group(1), m.group(2).strip()) if m else ("", raw)
    found = []
    for sd in sides:
        for p in _roster_parse((st.get("roster") or {}).get(sd)):
            if nr and p["nr"] == nr:
                found.append((sd, p))
            elif not nr and p["name"] and rest and (rest.lower() == p["name"].lower() or (len(rest) >= 3 and rest.lower() in p["name"].lower())):
                found.append((sd, p))
    if len(found) > 1 and rest:
        sub = [f for f in found if rest.lower() in f[1]["name"].lower()]
        found = sub or found
    if len(found) == 1:
        sd, p = found[0]
        return {"side": sd, "nr": p["nr"], "name": p["name"], "pos": p["pos"]}
    if nr or rest:  # nicht im Kader: Eintrag so zeigen, wie er getippt wurde
        return {"side": side if side in ("h", "a") else "", "nr": nr, "name": rest, "pos": ""}
    return None


def _ev_find(st, uid):
    m = re.match(r"^e(\d+)-(.*)$", str(uid or ""))
    if not m:
        return None
    for e in st.get("events") or []:
        if str(e.get("id")) == m.group(1) and str(e.get("wall") or "") == m.group(2):
            return e
    return None


def player_card(uid=None, info=None):
    """Spielerkarte fuer einen Clip: Nummer, Name, Position, Teamfarbe und wie oft er das im Spiel gemacht hat."""
    info = info or {}
    try:
        with STATE_LOCK:
            st = json.loads(STATE_TEXT or "{}")
    except ValueError:
        return None
    ev = _ev_find(st, uid)
    raw = (ev or {}).get("p1") or info.get("spieler") or ""
    side = (ev or {}).get("side")
    if side not in ("h", "a"):
        tn = str(info.get("team") or "").strip().lower()
        side = next((k for k in ("h", "a") if tn and tn in (str((st.get("teams") or {}).get(k, {}).get("name") or "").lower(), str((st.get("teams") or {}).get(k, {}).get("short") or "").lower())), "")
    pl = player_resolve(raw, side, st)
    if not pl:
        return None
    sd = pl["side"] or side
    tm = (st.get("teams") or {}).get(sd, {}) if sd else {}
    color = str(tm.get("color") or "")
    if not re.match(r"^#[0-9a-fA-F]{6}$", color):
        color = "#c8202f" if sd == "h" else "#1470b8"
    card = {"nr": pl["nr"], "name": pl["name"], "pos": pl["pos"], "side": sd, "team": str(tm.get("name") or info.get("team") or ""), "color": color, "stat": ""}
    if ev and ev.get("type"):
        n = 0
        for e in st.get("events") or []:
            if e.get("type") != ev.get("type") or e.get("side") != ev.get("side"):
                continue
            try:
                if int(e.get("id")) > int(ev.get("id")):
                    continue
            except (TypeError, ValueError):
                continue
            o = player_resolve(e.get("p1"), e.get("side"), st)
            if o and o["nr"] == pl["nr"] and o["name"] == pl["name"]:
                n += 1
        lab = str(info.get("ereignis") or "").strip()
        if n >= 2 and lab:
            card["stat"] = "%d. %s im Spiel" % (n, lab)
    return card


def fx_air(active, speed=100, title="", sub="", card=None):
    with FX_LOCK:
        FX["air"] = {"active": bool(active), "speed": int(speed), "title": title, "sub": sub, "card": card}


def videos_dir():
    """Windows Ordner Videos (C:\\Users\\Name\\Videos), sonst ~/Videos."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            class GUID(ctypes.Structure):
                _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]
            g = GUID(0x18989B1D, 0x99B5, 0x455B, (ctypes.c_ubyte * 8)(0x84, 0x1C, 0xAB, 0x7C, 0x74, 0xE4, 0xDD, 0xFC))
            p = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0 and p.value:
                v = p.value
                ctypes.windll.ole32.CoTaskMemFree(p)
                return v
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Videos")


def resolve_replay_dir(d):
    d = str(d if d is not None else "Replays").strip()
    if not d:
        return ""
    if d.lower() == "replays":
        d = "{Videos}/Highlight Desk"
    if "{Videos}" in d:
        d = d.replace("{Videos}", videos_dir())
    return os.path.normpath(d if os.path.isabs(d) else os.path.join(BASE, d))


def migrate_old_replays():
    """Verschiebt Clips aus dem alten Ordner Replays neben dem Programm in den neuen Ordner."""
    try:
        old = os.path.join(BASE, "Replays")
        new = resolve_replay_dir(CFG.get("obs", {}).get("replay_folder", "Replays"))
        if not new or not os.path.isdir(old) or os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(new)):
            return
        os.makedirs(new, exist_ok=True)
        import shutil
        for fn in os.listdir(old):
            src = os.path.join(old, fn)
            dst = os.path.join(new, fn)
            if os.path.isfile(src) and not os.path.exists(dst):
                shutil.move(src, dst)
        try:
            os.rmdir(old)
        except OSError:
            pass
    except Exception as e:
        print("  Alte Clips konnten nicht verschoben werden:", e)


_RB_CACHE = [0.0, None]


def obs_rb_seconds():
    """Liest aus den OBS Einstellungen die maximale Zeit des Replay-Puffers (Sekunden), sonst None."""
    if time.time() - _RB_CACHE[0] < 20:
        return _RB_CACHE[1]
    _RB_CACHE[0] = time.time()
    val = None
    try:
        import configparser
        root = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "obs-studio")

        def rd(p):
            cp = configparser.RawConfigParser(strict=False)
            cp.optionxform = str
            cp.read(p, encoding="utf-8-sig")
            return cp
        g = rd([os.path.join(root, "global.ini"), os.path.join(root, "user.ini")])  # ab OBS 31 steht das Profil in user.ini
        pdir = g.get("Basic", "ProfileDir", fallback="")
        if pdir:
            b = rd(os.path.join(root, "basic", "profiles", pdir, "basic.ini"))
            mode = b.get("Output", "Mode", fallback="Simple")
            sec = "AdvOut" if mode.lower().startswith("adv") else "SimpleOutput"
            if b.get(sec, "RecRB", fallback="false").lower() == "true":
                val = int(float(b.get(sec, "RecRBTime", fallback="20")))
    except Exception:  # noqa: BLE001
        val = None
    _RB_CACHE[1] = val
    return val


class ObsClient:
    def __init__(self, cfg, overlay_url):
        self.cfg = cfg
        self.overlay_url = overlay_url
        self.sock = None
        self.rbuf = b""
        self.lock = threading.RLock()
        self.connected = False
        self.status = {"recording": False, "paused": False, "durationMs": 0, "replay": False, "t": now_ms()}
        self.last_error = ""
        self.replay_q = queue.Queue()
        self.air_q = queue.Queue()
        self.air_ctl = queue.Queue()
        self.air_state = {"active": False}
        self.air_active = False
        self.air_abort = threading.Event()
        self.last_air = None
        self.scene = ""
        self.scenes = []
        self.shot_lock = threading.Lock()
        self.shot_cache = None
        self.shot_t = 0.0
        self.hint_shown = False

    # --- Transport ---
    def _read_exact(self, n):
        while len(self.rbuf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Verbindung geschlossen")
            self.rbuf += chunk
        data, self.rbuf = self.rbuf[:n], self.rbuf[n:]
        return data

    def _send_frame(self, payload, opcode=1):
        header = bytearray([0x80 | opcode])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        mask = os.urandom(4)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self):
        message = b""
        while True:
            b1, b2 = self._read_exact(2)
            fin, op, masked, n = b1 & 0x80, b1 & 0x0F, b2 & 0x80, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read_exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            data = self._read_exact(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8:
                code = struct.unpack(">H", data[:2])[0] if len(data) >= 2 else 0
                raise ConnectionError("OBS hat die Verbindung beendet (Code %s)" % code)
            if op == 9:
                self._send_frame(data, 10)
                continue
            if op == 10:
                continue
            message += data
            if fin:
                return message

    # --- Verbindung ---
    def connect(self):
        host, port = self.cfg["host"], int(self.cfg["port"])
        s = socket.create_connection((host, port), timeout=5)
        s.settimeout(8)
        key = base64.b64encode(os.urandom(16)).decode()
        request = (
            "GET / HTTP/1.1\r\n"
            "Host: %s:%d\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n" % (host, port, key)
        )
        s.sendall(request.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                raise ConnectionError("Kein Handshake von OBS")
            buf += chunk
        head, rest = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ConnectionError("WebSocket-Handshake abgelehnt")
        self.sock, self.rbuf = s, rest

        hello = json.loads(self._recv_message())
        d = hello.get("d", {})
        ident = {"rpcVersion": 1, "eventSubscriptions": 0}
        auth = d.get("authentication")
        if auth:
            pw = self.cfg.get("password", "")
            secret = base64.b64encode(hashlib.sha256((pw + auth["salt"]).encode()).digest()).decode()
            ident["authentication"] = base64.b64encode(
                hashlib.sha256((secret + auth["challenge"]).encode()).digest()
            ).decode()
        self._send_frame(json.dumps({"op": 1, "d": ident}).encode())
        try:
            reply = json.loads(self._recv_message())
        except ConnectionError as e:
            raise ConnectionError("Anmeldung bei OBS fehlgeschlagen, bitte das Passwort in config.json pruefen") from e
        if reply.get("op") != 2:
            raise ConnectionError("Anmeldung bei OBS fehlgeschlagen")
        self.connected = True

    def close(self):
        self.connected = False
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass
        self.sock = None
        self.rbuf = b""

    def request(self, rtype, data=None):
        with self.lock:
            if not self.connected:
                raise ConnectionError("OBS nicht verbunden")
            rid = secrets.token_hex(6)
            try:
                self._send_frame(
                    json.dumps({"op": 6, "d": {"requestType": rtype, "requestId": rid, "requestData": data or {}}}).encode()
                )
                while True:
                    m = json.loads(self._recv_message())
                    if m.get("op") == 7 and m["d"].get("requestId") == rid:
                        return m["d"]["requestStatus"], m["d"].get("responseData") or {}
            except (OSError, ConnectionError, ValueError):
                self.close()
                raise

    # --- Aufgaben ---
    def canvas(self):
        """Echte Aufloesung der OBS-Leinwand (Basisaufloesung)."""
        try:
            st, r = self.request("GetVideoSettings")
            if st.get("result") and r.get("baseWidth"):
                return int(r["baseWidth"]), int(r["baseHeight"])
        except Exception:  # noqa: BLE001
            pass
        return int(self.cfg["width"]), int(self.cfg["height"])

    def browser_size(self):
        """Aufloesung der Overlay-Quellen: wie die Leinwand, aber hoechstens 1920 breit."""
        cw, ch = self.canvas()
        bw = min(cw, 1920)
        return bw, max(1, round(bw * ch / cw))

    def fit_item(self, scene, source):
        """Streckt eine Overlay-Quelle auf die ganze Leinwand (noetig, wenn die Leinwand groesser als die Quelle ist)."""
        cw, ch = self.canvas()
        bw, bh = self.browser_size()
        if (cw, ch) == (bw, bh):
            return
        st, r = self.request("GetSceneItemId", {"sceneName": scene, "sourceName": source})
        if st.get("result") and r.get("sceneItemId") is not None:
            self.request("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": r["sceneItemId"], "sceneItemTransform": {
                "positionX": 0, "positionY": 0, "alignment": 5, "boundsType": "OBS_BOUNDS_STRETCH",
                "boundsAlignment": 0, "boundsWidth": float(cw), "boundsHeight": float(ch)}})

    def ensure_camera_guide(self, scene):
        """Legt in der Szene ganz unten ein Anleitungsbild an (Kamera hinzufuegen), solange noch keine Kamera oder Aufnahmequelle drin ist."""
        if not self.cfg.get("camera_guide", True):
            return
        try:
            img = os.path.join(BASE, "anleitung-kamera.png")
            if not os.path.isfile(img):
                return
            name = "Anleitung Kamera"
            st, r = self.request("GetSceneItemList", {"sceneName": scene})
            if not st.get("result"):
                return
            items = r.get("sceneItems", [])
            ex = [i for i in items if i.get("sourceName") == name]
            if ex:
                # Anleitung ist schon da: sicherstellen, dass sie die letzte Quelle (ganz unten) bleibt
                if ex[0].get("sceneItemIndex", 0) != 0:
                    self.request("SetSceneItemIndex", {"sceneName": scene, "sceneItemId": ex[0].get("sceneItemId"), "sceneItemIndex": 0})
                return
            overlay_kinds = ("browser_source", "image_source", "ffmpeg_source", "text_gdiplus_v3", "text_ft2_source_v2")
            if any(i.get("inputKind") and i.get("inputKind") not in overlay_kinds for i in items):
                return  # es gibt schon eine Kamera oder Aufnahmequelle
            _, lr = self.request("GetInputList", {"inputKind": "image_source"})
            exists = any(i.get("inputName") == name for i in lr.get("inputs", []))
            settings = {"file": img.replace("/", "\\") if os.name == "nt" else img}
            if exists:
                self.request("SetInputSettings", {"inputName": name, "inputSettings": settings, "overlay": True})
                st, r = self.request("CreateSceneItem", {"sceneName": scene, "sourceName": name, "sceneItemEnabled": True})
            else:
                st, r = self.request("CreateInput", {"sceneName": scene, "inputName": name, "inputKind": "image_source",
                                                     "inputSettings": settings, "sceneItemEnabled": True})
            if not st.get("result"):
                return
            sid = r.get("sceneItemId")
            if sid is None:
                return
            cw, ch = self.canvas()
            self.request("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": sid, "sceneItemTransform": {
                "positionX": 0, "positionY": 0, "alignment": 5, "boundsType": "OBS_BOUNDS_STRETCH",
                "boundsAlignment": 0, "boundsWidth": float(cw), "boundsHeight": float(ch)}})
            self.request("SetSceneItemIndex", {"sceneName": scene, "sceneItemId": sid, "sceneItemIndex": 0})
            self.request("SetSceneItemLocked", {"sceneName": scene, "sceneItemId": sid, "sceneItemLocked": True})
            print("  OBS: Kamera Anleitung in Szene '%s' eingefuegt." % scene)
        except Exception as e:  # noqa: BLE001
            print("  OBS: Kamera Anleitung:", e)

    def setup_scene(self):
        c = self.cfg
        scene, source = c["scene"], c["source"]
        settings = {
            "url": self.overlay_url,
            "width": self.browser_size()[0],
            "height": self.browser_size()[1],
            "fps": 30,
            "reroute_audio": False,
            "shutdown": False,
            "restart_when_active": False,
        }
        _, r = self.request("GetSceneList")
        names = [s.get("sceneName") for s in r.get("scenes", [])]
        created = scene not in names
        if created:
            self.request("CreateScene", {"sceneName": scene})
            print("  OBS: Szene '%s' angelegt." % scene)
        _, r = self.request("GetInputList", {"inputKind": "browser_source"})
        exists = any(i.get("inputName") == source for i in r.get("inputs", []))
        if exists:
            self.request("SetInputSettings", {"inputName": source, "inputSettings": settings, "overlay": True})
        else:
            st, _ = self.request(
                "CreateInput",
                {
                    "sceneName": scene,
                    "inputName": source,
                    "inputKind": "browser_source",
                    "inputSettings": settings,
                    "sceneItemEnabled": True,
                },
            )
            if not st.get("result"):
                raise RuntimeError("Scoreboard-Quelle konnte nicht angelegt werden: %s" % st.get("comment"))
            print("  OBS: Browserquelle '%s' angelegt." % source)
        st, _ = self.request("GetSceneItemId", {"sceneName": scene, "sourceName": source})
        if not st.get("result"):
            self.request("CreateSceneItem", {"sceneName": scene, "sourceName": source, "sceneItemEnabled": True})
        self.fit_item(scene, source)
        self.ensure_camera_guide(scene)
        if created:
            self.request("SetCurrentProgramScene", {"sceneName": scene})
        print("  OBS: Scoreboard ist eingerichtet (%s)." % self.overlay_url)

    def football_scene_name(self):
        c = self.cfg
        return (c.get("scene_football") or "Spiel Football") if c.get("football_scene", True) else ""

    def setup_football_scene(self):
        """Eigene Spiel-Szene fuer American Football: Scoreboard unten in der Mitte, Kamera wie in der Spiel-Szene."""
        scene = self.football_scene_name()
        if not scene:
            return
        try:
            c = self.cfg
            source = c.get("source_football") or "Scoreboard Football"
            sep = "&" if "?" in self.overlay_url else "?"
            bw, bh = self.browser_size()
            settings = {"url": self.overlay_url + sep + "pos=bc&margin=36", "width": bw, "height": bh, "fps": 30,
                        "reroute_audio": False, "shutdown": False, "restart_when_active": False}
            _, r = self.request("GetSceneList")
            names = [x.get("sceneName") for x in r.get("scenes", [])]
            created = scene not in names
            if created:
                self.request("CreateScene", {"sceneName": scene})
                print("  OBS: Szene '%s' angelegt." % scene)
                # Kamera und Aufnahmequellen aus der Spiel-Szene uebernehmen (gleiche Quelle, gleiche Lage)
                main = c["scene"]
                if main in names:
                    overlay_kinds = ("browser_source", "image_source", "text_gdiplus_v3", "text_ft2_source_v2")
                    _, lr = self.request("GetSceneItemList", {"sceneName": main})
                    items = sorted(lr.get("sceneItems", []), key=lambda i: i.get("sceneItemIndex", 0))
                    keys = ("positionX", "positionY", "rotation", "scaleX", "scaleY", "alignment", "boundsType", "boundsAlignment",
                            "boundsWidth", "boundsHeight", "cropTop", "cropBottom", "cropLeft", "cropRight")
                    for it in items:
                        kind = it.get("inputKind")
                        if not kind or kind in overlay_kinds:
                            continue
                        st, nr = self.request("CreateSceneItem", {"sceneName": scene, "sourceName": it.get("sourceName"),
                                                                  "sceneItemEnabled": bool(it.get("sceneItemEnabled", True))})
                        if not st.get("result"):
                            continue
                        _, tr = self.request("GetSceneItemTransform", {"sceneName": main, "sceneItemId": it.get("sceneItemId")})
                        tf = {k: v for k, v in (tr.get("sceneItemTransform") or {}).items() if k in keys}
                        if tf.get("boundsType") == "OBS_BOUNDS_NONE":
                            for k in ("boundsWidth", "boundsHeight"):
                                tf.pop(k, None)
                        if tf:
                            self.request("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": nr.get("sceneItemId"), "sceneItemTransform": tf})
            _, r = self.request("GetInputList", {"inputKind": "browser_source"})
            if any(i.get("inputName") == source for i in r.get("inputs", [])):
                self.request("SetInputSettings", {"inputName": source, "inputSettings": settings, "overlay": True})
            else:
                st, _ = self.request("CreateInput", {"sceneName": scene, "inputName": source, "inputKind": "browser_source",
                                                     "inputSettings": settings, "sceneItemEnabled": True})
                if not st.get("result"):
                    print("  OBS: Football Scoreboard nicht anlegbar: %s" % st.get("comment"))
                    return
                print("  OBS: Browserquelle '%s' angelegt." % source)
            st, _ = self.request("GetSceneItemId", {"sceneName": scene, "sourceName": source})
            if not st.get("result"):
                self.request("CreateSceneItem", {"sceneName": scene, "sourceName": source, "sceneItemEnabled": True})
            self.fit_item(scene, source)
            self.ensure_camera_guide(scene)
        except Exception as e:  # noqa: BLE001
            print("  OBS: Football Szene:", e)

    def setup_info_scenes(self):
        """Legt die Szenen Vor dem Spiel, Halbzeit und Nach dem Spiel mit Info-Overlay an (Kamera fuegst du selbst hinzu)."""
        c = self.cfg
        if not c.get("info_scenes", True):
            return
        base = self.overlay_url.rsplit("/", 1)[0]
        for mode, key, default in (("pre", "scene_pre", "Vor dem Spiel"), ("half", "scene_half", "Halbzeit"),
                                   ("post", "scene_post", "Nach dem Spiel")):
            scene = c.get(key) or default
            source = "Info " + scene
            settings = {"url": "%s/info?mode=%s" % (base, mode), "width": self.browser_size()[0], "height": self.browser_size()[1],
                        "fps": 30, "reroute_audio": False, "shutdown": False, "restart_when_active": False}
            _, r = self.request("GetSceneList")
            if scene not in [x.get("sceneName") for x in r.get("scenes", [])]:
                self.request("CreateScene", {"sceneName": scene})
                print("  OBS: Szene '%s' angelegt." % scene)
            _, r = self.request("GetInputList", {"inputKind": "browser_source"})
            if any(i.get("inputName") == source for i in r.get("inputs", [])):
                self.request("SetInputSettings", {"inputName": source, "inputSettings": settings, "overlay": True})
            else:
                st, _ = self.request("CreateInput", {"sceneName": scene, "inputName": source, "inputKind": "browser_source",
                                                     "inputSettings": settings, "sceneItemEnabled": True})
                if not st.get("result"):
                    print("  OBS: Info-Quelle '%s' nicht anlegbar: %s" % (source, st.get("comment")))
                    continue
                print("  OBS: Info-Overlay '%s' angelegt." % source)
            st, _ = self.request("GetSceneItemId", {"sceneName": scene, "sourceName": source})
            if not st.get("result"):
                self.request("CreateSceneItem", {"sceneName": scene, "sourceName": source, "sceneItemEnabled": True})
            self.fit_item(scene, source)
            self.ensure_camera_guide(scene)

    def setup_sponsor(self):
        """Legt die Sponsoren Quelle (Browser) an und blendet sie in Spiel- und Halbzeit-Szene ein (unter dem FX-Overlay)."""
        try:
            c = self.cfg
            src = c.get("sponsor_source") or "Highlight-Sponsor"
            fxsrc = c.get("fx_source") or "Highlight-FX"
            base = self.overlay_url.rsplit("/", 1)[0]
            bw, bh = self.browser_size()
            settings = {"url": base + "/sponsor", "width": bw, "height": bh, "fps": 30, "reroute_audio": False,
                        "shutdown": False, "restart_when_active": False}
            _, r = self.request("GetSceneList")
            names = [x.get("sceneName") for x in r.get("scenes", [])]
            scenes = [sc for sc in [c["scene"], self.football_scene_name(), c.get("scene_half") or "Halbzeit"] if sc and sc in names]
            if not scenes:
                return
            _, r = self.request("GetInputList", {"inputKind": "browser_source"})
            if any(i.get("inputName") == src for i in r.get("inputs", [])):
                self.request("SetInputSettings", {"inputName": src, "inputSettings": settings, "overlay": True})
            else:
                st, _ = self.request("CreateInput", {"sceneName": scenes[0], "inputName": src, "inputKind": "browser_source",
                                                     "inputSettings": settings, "sceneItemEnabled": True})
                if not st.get("result"):
                    print("  OBS: Sponsoren-Quelle nicht anlegbar: %s" % st.get("comment"))
                    return
                print("  OBS: Sponsoren-Overlay '%s' angelegt." % src)
            half = c.get("scene_half") or "Halbzeit"
            if c.get("info_scenes", True) and half in names:
                # In der Halbzeit zeigt das Info-Overlay die Sponsoren ueber dem Panel, die eigene Quelle wird dort entfernt
                st, r = self.request("GetSceneItemId", {"sceneName": half, "sourceName": src})
                if st.get("result"):
                    self.request("RemoveSceneItem", {"sceneName": half, "sceneItemId": r.get("sceneItemId")})
                scenes = [sc for sc in scenes if sc != half] or scenes[:1]
            for sc in scenes:
                st, _ = self.request("GetSceneItemId", {"sceneName": sc, "sourceName": src})
                if not st.get("result"):
                    self.request("CreateSceneItem", {"sceneName": sc, "sourceName": src, "sceneItemEnabled": True})
                self.fit_item(sc, src)
                # FX Overlay (Uebergang) soll ueber den Sponsoren liegen
                st, fr = self.request("GetSceneItemId", {"sceneName": sc, "sourceName": fxsrc})
                if st.get("result"):
                    _, lst = self.request("GetSceneItemList", {"sceneName": sc})
                    n = len(lst.get("sceneItems", []))
                    if n:
                        self.request("SetSceneItemIndex", {"sceneName": sc, "sceneItemId": fr.get("sceneItemId"), "sceneItemIndex": n - 1})
            self.sponsor_ready = True
        except Exception as e:  # noqa: BLE001
            print("  OBS: Sponsoren-Quelle: %s" % e)

    def setup_replay_scene(self):
        """Replay-Szene mit Medienquelle, Scoreboard und FX-Overlay; FX-Overlay (Uebergang) auch in die Spiel- und Info-Szenen."""
        c = self.cfg
        base = self.overlay_url.rsplit("/", 1)[0]
        w, h = self.canvas()
        bw, bh = self.browser_size()
        rscene = c.get("scene_replay") or "Replay"
        rsrc = c.get("replay_source") or "Replay-Clip"
        fxsrc = c.get("fx_source") or "Highlight-FX"
        _, r = self.request("GetSceneList")
        names = [x.get("sceneName") for x in r.get("scenes", [])]
        if rscene not in names:
            self.request("CreateScene", {"sceneName": rscene})
            print("  OBS: Szene '%s' angelegt." % rscene)
        _, r = self.request("GetInputList")
        inputs = [i.get("inputName") for i in r.get("inputs", [])]
        if rsrc not in inputs:
            st, _ = self.request("CreateInput", {
                "sceneName": rscene, "inputName": rsrc, "inputKind": "ffmpeg_source", "sceneItemEnabled": True,
                "inputSettings": {"local_file": "", "is_local_file": True, "looping": False, "restart_on_activate": True,
                                  "close_when_inactive": True, "clear_on_media_end": False, "speed_percent": 100}})
            if not st.get("result"):
                print("  OBS: Replay-Medienquelle nicht anlegbar: %s" % st.get("comment"))
                return
            print("  OBS: Medienquelle '%s' angelegt." % rsrc)
        st, r = self.request("GetSceneItemId", {"sceneName": rscene, "sourceName": rsrc})
        if not st.get("result"):
            st, r = self.request("CreateSceneItem", {"sceneName": rscene, "sourceName": rsrc, "sceneItemEnabled": True})
        item = r.get("sceneItemId")
        self.media_item = item
        if item is not None:
            self.request("SetSceneItemTransform", {"sceneName": rscene, "sceneItemId": item, "sceneItemTransform": {
                "positionX": 0, "positionY": 0, "alignment": 5, "boundsType": "OBS_BOUNDS_SCALE_INNER",
                "boundsAlignment": 0, "boundsWidth": float(w), "boundsHeight": float(h)}})
        # Analyse-Quelle (Browser mit dem steuerbaren Video), liegt ueber der Medienquelle, standardmaessig aus
        asrc = c.get("analyse_source") or "Replay-Analyse"
        asettings = {"url": base + "/analyse", "width": bw, "height": bh, "fps": 30, "reroute_audio": False,
                     "shutdown": False, "restart_when_active": False}
        _, r = self.request("GetInputList", {"inputKind": "browser_source"})
        if any(i.get("inputName") == asrc for i in r.get("inputs", [])):
            self.request("SetInputSettings", {"inputName": asrc, "inputSettings": asettings, "overlay": True})
        else:
            st, _ = self.request("CreateInput", {"sceneName": rscene, "inputName": asrc, "inputKind": "browser_source",
                                                 "inputSettings": asettings, "sceneItemEnabled": False})
            if st.get("result"):
                print("  OBS: Analyse-Quelle '%s' angelegt." % asrc)
            else:
                print("  OBS: Analyse-Quelle nicht anlegbar: %s" % st.get("comment"))
        st, r = self.request("GetSceneItemId", {"sceneName": rscene, "sourceName": asrc})
        if not st.get("result"):
            st, r = self.request("CreateSceneItem", {"sceneName": rscene, "sourceName": asrc, "sceneItemEnabled": False})
        self.analyse_item = r.get("sceneItemId") if st.get("result") else None
        if self.analyse_item is not None:
            self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": self.analyse_item, "sceneItemEnabled": False})
            self.request("SetSceneItemIndex", {"sceneName": rscene, "sceneItemId": self.analyse_item, "sceneItemIndex": 1})
            self.fit_item(rscene, asrc)
        # Scoreboard auch in der Replay-Szene sichtbar lassen
        st, _ = self.request("GetSceneItemId", {"sceneName": rscene, "sourceName": c["source"]})
        if not st.get("result"):
            self.request("CreateSceneItem", {"sceneName": rscene, "sourceName": c["source"], "sceneItemEnabled": True})
        self.fit_item(rscene, c["source"])
        # FX-Overlay (Uebergang und Replay-Banner)
        settings = {"url": base + "/fx", "width": bw, "height": bh, "fps": 30, "reroute_audio": False,
                    "shutdown": False, "restart_when_active": False}
        _, r = self.request("GetInputList", {"inputKind": "browser_source"})
        if any(i.get("inputName") == fxsrc for i in r.get("inputs", [])):
            self.request("SetInputSettings", {"inputName": fxsrc, "inputSettings": settings, "overlay": True})
        else:
            st, _ = self.request("CreateInput", {"sceneName": rscene, "inputName": fxsrc, "inputKind": "browser_source",
                                                 "inputSettings": settings, "sceneItemEnabled": True})
            if not st.get("result"):
                print("  OBS: FX-Overlay nicht anlegbar: %s" % st.get("comment"))
                return
            print("  OBS: Uebergangs-Overlay '%s' angelegt." % fxsrc)
        scenes = [rscene, c["scene"]] + ([self.football_scene_name()] if self.football_scene_name() else []) + ([c.get("scene_pre") or "Vor dem Spiel", c.get("scene_half") or "Halbzeit",
                                          c.get("scene_post") or "Nach dem Spiel"] if c.get("info_scenes", True) else [])
        for sc in scenes:
            if sc not in [x.get("sceneName") for x in self.request("GetSceneList")[1].get("scenes", [])]:
                continue
            st, _ = self.request("GetSceneItemId", {"sceneName": sc, "sourceName": fxsrc})
            if not st.get("result"):
                self.request("CreateSceneItem", {"sceneName": sc, "sourceName": fxsrc, "sceneItemEnabled": True})
            self.fit_item(sc, fxsrc)
        self.replay_ready = True
        print("  OBS: Replay-Szene '%s' ist eingerichtet." % rscene)

    def queue_air(self, path, info):
        if not info.get("again"):
            last = getattr(self, "_air_last", None)
            if last and last[0] == path and time.time() - last[1] < 120:
                print("  Replay im Stream: gleicher Clip wurde schon gezeigt.")
                return
            self._air_last = (path, time.time())
        if self.air_q.qsize() >= 2:
            print("  Replay im Stream: Warteschlange voll, Clip wird nur gespeichert.")
            return
        self.air_q.put((path, info))

    def air_worker(self):
        while True:
            path, info = self.air_q.get()
            try:
                self._do_air(path, info)
            except Exception as e:  # noqa: BLE001
                print("  Replay im Stream: Fehler:", e)
                try:
                    self.request("SetCurrentProgramScene", {"sceneName": getattr(self, "_air_back", None) or self.cfg["scene"]})
                    if getattr(self, "analyse_item", None) is not None:
                        self.request("SetSceneItemEnabled", {"sceneName": self.cfg.get("scene_replay") or "Replay",
                                                             "sceneItemId": self.analyse_item, "sceneItemEnabled": False})
                    if getattr(self, "media_item", None) is not None:
                        self.request("SetSceneItemEnabled", {"sceneName": self.cfg.get("scene_replay") or "Replay",
                                                             "sceneItemId": self.media_item, "sceneItemEnabled": True})
                    ANALYSE["active"] = False
                except Exception:  # noqa: BLE001
                    pass
                self.air_active = False
                fx_air(False)

    def _wait(self, secs):
        """Wartet und gibt True zurueck, wenn abgebrochen wurde."""
        return self.air_abort.wait(secs)

    def _media_status(self, src):
        st, r = self.request("GetMediaInputStatus", {"inputName": src})
        return r if st.get("result") else {}

    def _seek(self, src, target, dur, factor):
        """Springt im Clip zur Zielposition und prueft nach, wo OBS wirklich gelandet ist.
        Je nach OBS Version und Zeitlupe weicht die Position ab, dann wird einmal nachkorrigiert."""
        target = int(max(0, min(target, max(0, dur - 1000))))
        self.request("SetMediaInputCursor", {"inputName": src, "mediaCursor": target})
        got = target
        for _ in range(2):
            time.sleep(0.35)
            m = self._media_status(src)
            c = int(m.get("mediaCursor") or 0)
            if c <= 0:
                break
            got = c
            if abs(c - target) <= 2500 + 400 * factor:
                break
            target = int(max(0, min(target * target / float(c), max(0, dur - 1000))))
            print("  Replay: Position korrigiert auf %.1f s" % (target / 1000.0))
            self.request("SetMediaInputCursor", {"inputName": src, "mediaCursor": target})
        return got

    def _do_analyse(self, path, info):
        """Analyse live: OBS zeigt eine Browserquelle mit dem Video, der Editor steuert Position, Pause und Tempo."""
        c = self.cfg
        item = getattr(self, "analyse_item", None)
        if not self.connected or not getattr(self, "replay_ready", False) or item is None:
            print("  Analyse: Replay-Szene oder Analyse-Quelle ist nicht eingerichtet.")
            return
        rscene = c.get("scene_replay") or "Replay"
        self.refresh_scenes()
        back = self.scene if self.scene and self.scene != rscene else c["scene"]
        self._air_back = back
        self.air_abort.clear()
        self.air_active = True
        try:
            at = max(0.0, float(info.get("at_ms") or 0) / 1000.0)
        except (TypeError, ValueError):
            at = 0.0
        title = (str(info.get("ereignis") or "Replay") + ("  " + str(info.get("stand")).replace(":", " : ") if info.get("stand") else "")).upper()
        sub = " | ".join(x for x in (str(info.get("minute") or "") if info.get("minute") not in (None, "-") else "",
                                      str(info.get("spieler") or ""), str(info.get("team") or "")) if x)
        card = player_card(info.get("uid"), info)
        ANALYSE_FRAME["b"] = b""
        ANALYSE.update({"active": True, "uid": str(info.get("uid") or ""), "path": path, "t": at, "playing": False,
                        "rate": 1.0, "ts": now_ms(), "dur": 0.0, "seq": ANALYSE.get("seq", 0) + 1})
        mi = getattr(self, "media_item", None)
        if mi is not None:  # altes Replay Bild ausblenden, sonst scheint der Clip davor durch
            self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": mi, "sceneItemEnabled": False})
        self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": item, "sceneItemEnabled": True})
        try:
            _, mx = self.request("GetSceneItemIndex", {"sceneName": rscene, "sceneItemId": mi})
            self.request("SetSceneItemIndex", {"sceneName": rscene, "sceneItemId": item,
                                               "sceneItemIndex": int(mx.get("sceneItemIndex", 0)) + 1})
        except Exception:  # noqa: BLE001
            pass
        self.last_air = (path, info)
        fx_air(True, 100, title, sub, card)
        t0 = fx_start("replay")
        time.sleep(max(0.0, (t0 - now_ms()) / 1000.0 + FX_SWITCH))
        self.request("SetCurrentProgramScene", {"sceneName": rscene})
        self.scene = rscene
        self.shot_cache = None
        print("  Analyse: laeuft ab %.1f s" % at)
        while not self.air_abort.is_set():
            a = ANALYSE
            self.air_state = {"active": True, "analyse": True, "paused": not a["playing"], "cur": int(a["t"] * 1000),
                              "dur": int(a.get("dur", 0) * 1000), "start": 0, "end": int(a.get("dur", 0) * 1000),
                              "speed": int(a["rate"] * 100), "hold": True, "t": now_ms()}
            if now_ms() - a["ts"] > 180000:
                print("  Analyse: Editor meldet sich nicht mehr, zurueck zum Spiel.")
                break
            self._wait(0.2)
        t0 = fx_start("back")
        time.sleep(max(0.0, (t0 - now_ms()) / 1000.0 + FX_SWITCH))
        self.request("SetCurrentProgramScene", {"sceneName": back})
        self.scene = back
        self.shot_cache = None
        self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": item, "sceneItemEnabled": False})
        if mi is not None:
            self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": mi, "sceneItemEnabled": True})
        ANALYSE["active"] = False
        fx_air(False)
        self.air_state = {"active": False}
        time.sleep(FX_TOTAL - FX_SWITCH + 0.1)
        self.air_active = False
        self.air_abort.clear()

    def _do_air(self, path, info):
        c = self.cfg
        if not self.connected or not getattr(self, "replay_ready", False):
            print("  Replay im Stream: Replay-Szene ist nicht eingerichtet.")
            return
        rscene = c.get("scene_replay") or "Replay"
        rsrc = c.get("replay_source") or "Replay-Clip"
        game = c["scene"]
        if getattr(self, "media_item", None) is not None:
            self.request("SetSceneItemEnabled", {"sceneName": rscene, "sceneItemId": self.media_item, "sceneItemEnabled": True})
        try:
            speed = max(10, min(200, int(info.get("speed") or 100)))
        except (TypeError, ValueError):
            speed = 100
        self.refresh_scenes()
        back = self.scene if self.scene and self.scene != rscene else game
        self._air_back = back
        self.air_abort.clear()
        self.air_active = True
        while True:
            try:
                self.air_ctl.get_nowait()
            except queue.Empty:
                break
        title = (str(info.get("ereignis") or "Replay") + ("  " + str(info.get("stand")).replace(":", " : ") if info.get("stand") else "")).upper()
        sub = " | ".join(x for x in (str(info.get("minute") or "") if info.get("minute") not in (None, "-") else "",
                                      str(info.get("spieler") or ""), str(info.get("team") or "")) if x)
        card = player_card(info.get("uid"), info)
        try:
            length = max(0, min(120, int(info.get("length") or 0)))
        except (TypeError, ValueError):
            length = 0
        self.request("SetInputMute", {"inputName": rsrc, "inputMuted": speed < 100})  # Zeitlupe klingt verzerrt
        self.request("SetInputSettings", {"inputName": rsrc, "overlay": True, "inputSettings": {
            "local_file": path, "is_local_file": True, "looping": False, "restart_on_activate": True,
            "close_when_inactive": True, "clear_on_media_end": False, "speed_percent": speed}})
        self.last_air = (path, info)
        fx_air(True, speed, title, sub, card)
        t0 = fx_start("replay")
        time.sleep(max(0.0, (t0 - now_ms()) / 1000.0 + FX_SWITCH))
        self.request("SetCurrentProgramScene", {"sceneName": rscene})
        self.scene = rscene
        self.shot_cache = None
        # warten, bis der Clip laeuft, dann bis kurz vor dem Ende
        started = time.time()
        dur = cur = 0
        start_ms = 0
        end_ms = None
        t_play0 = time.time()
        playing = False
        analyse = bool(info.get("analyse"))
        if analyse:
            ANALYSE.pop("_last", None)
        ENDED = ("OBS_MEDIA_STATE_ENDED", "OBS_MEDIA_STATE_STOPPED", "OBS_MEDIA_STATE_ERROR", "OBS_MEDIA_STATE_NONE")
        nudged = False
        while time.time() - started < 8 and not self.air_abort.is_set():
            m = self._media_status(rsrc)
            if (not nudged) and time.time() - started > 2.5 and m.get("mediaState") != "OBS_MEDIA_STATE_PLAYING":
                nudged = True  # Clip hat noch nicht angefangen: Abspielen noch einmal anstossen
                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART"})
            if m.get("mediaState") == "OBS_MEDIA_STATE_PLAYING":
                playing = True
                dur = m.get("mediaDuration") or 0
                custom = info.get("in_ms") not in (None, "") and not analyse
                goal = (not custom) and (not analyse) and info.get("back") is not None and info.get("before") not in (None, "")
                if custom:
                    try:
                        start_ms = max(0, min(int(float(info.get("in_ms"))), max(0, dur - 500)))
                        end_ms = int(float(info.get("out_ms"))) if float(info.get("out_ms") or 0) > 0 else dur
                        end_ms = max(start_ms + 500, min(end_ms, dur))
                    except (TypeError, ValueError):
                        custom = False
                        start_ms, end_ms = 0, None
                    else:
                        print("  Replay: eigener Ausschnitt %.1f s bis %.1f s von %.1f s" % (start_ms / 1000.0, end_ms / 1000.0, dur / 1000.0))
                        if start_ms > 800:
                            start_ms = self._seek(rsrc, start_ms, dur, speed / 100.0)
                if goal:
                    try:
                        gback = float(info.get("back")); bef = float(info.get("before")); aft = float(info.get("after") or 0)
                        start_ms = max(0, int(dur - (gback + bef) * 1000))
                        end_ms = int(dur - max(0.0, gback - aft) * 1000)
                        want_ms = int((bef + aft) * 1000)
                        if end_ms - start_ms < min(dur, want_ms):
                            # Der Moment liegt (fast) ausserhalb des Puffers, z. B. wegen langer Eingabe: mindestens die gewollte Laenge zeigen
                            end_ms = min(dur, start_ms + want_ms)
                        if end_ms - start_ms < 3000:
                            end_ms = dur
                    except (TypeError, ValueError):
                        goal = False
                if analyse:
                    start_ms, end_ms = 0, dur
                    try:
                        at = max(0, min(int(float(info.get("at_ms") or 0)), max(0, dur - 300)))
                    except (TypeError, ValueError):
                        at = 0
                    print("  Replay: Analyse-Modus ab %.1f s von %.1f s" % (at / 1000.0, dur / 1000.0))
                    if at > 800:
                        self._seek(rsrc, at, dur, speed / 100.0)
                if goal:
                    print("  Replay: Antippen %.0f s vor Clipende, Ausschnitt %.0f s bis %.0f s von %.0f s" % (gback, start_ms / 1000.0, end_ms / 1000.0, dur / 1000.0))
                    if start_ms > 800:
                        start_ms = self._seek(rsrc, start_ms, dur, speed / 100.0)
                elif (not custom) and (not analyse) and length and dur > length * 1000 + 800:
                    # nur die letzten Sekunden des Clips zeigen
                    start_ms = self._seek(rsrc, int(dur - length * 1000), dur, speed / 100.0)
                t_play0 = time.time()
                break
            time.sleep(0.15)
        if not playing:
            print("  Replay im Stream: Der Clip startete nicht (%s)." % os.path.basename(path))
        else:
            factor = speed / 100.0
            if end_ms is None:
                end_ms = dur
            if (not analyse) and dur and end_ms - start_ms < min(dur - start_ms, 2500):
                end_ms = dur  # Ausschnitt waere zu kurz, sonst blendet das Replay sofort wieder aus
            hold = bool(info.get("hold")) or analyse
            bad_n = 0
            loop_n = 0
            near_n = 0
            sync_t = 0.0
            sync_tgt = -10000
            paused = False
            pause_t = 0.0
            ended = False
            if analyse:
                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                paused = True
                pause_t = time.time()
            last_cur = -1
            tick = time.time()
            while not self.air_abort.is_set():
                # Befehle vom Moderator (Pause, Springen, Tempo ...)
                cmds = []
                while True:
                    try:
                        cmds.append(self.air_ctl.get_nowait())
                    except queue.Empty:
                        break
                co = []
                for c_ in cmds:  # aufeinanderfolgende Spruenge zusammenfassen (Scrubben)
                    if co and c_.get("action") in ("seek", "sync") and co[-1].get("action") == c_.get("action"):
                        co[-1] = c_
                    else:
                        co.append(c_)
                for cmd in co:
                    act = cmd.get("action")
                    if analyse and act not in ("seek", "sync"):
                        print("  Analyse: Befehl %s" % act)
                    m0 = self._media_status(rsrc)
                    cur0 = int(m0.get("mediaCursor") or cur or 0)
                    if act in ("pause", "toggle") and not paused:
                        self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                        paused = True
                        pause_t = time.time()
                    elif act in ("play", "toggle") and paused:
                        if analyse and m0.get("mediaState") in ENDED:
                            self.request("SetMediaInputCursor", {"inputName": rsrc, "mediaCursor": 0})
                        if ended:
                            self.request("SetMediaInputCursor", {"inputName": rsrc, "mediaCursor": int(start_ms)})
                            ended = False
                            t_play0 = time.time()
                        self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY"})
                        paused = False
                    elif act == "sync" and analyse:
                        # Der Editor ist der Taktgeber: OBS wird nachgefuehrt, wenn es abweicht
                        try:
                            tgt = int(max(0, min(float(cmd.get("ms")), max(0, dur - 300))))
                        except (TypeError, ValueError):
                            continue
                        want_play = bool(cmd.get("playing"))
                        if want_play and paused:
                            self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY"})
                            paused = False
                        elif (not want_play) and not paused:
                            self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                            paused = True
                        drift = abs(cur0 - tgt)
                        now_s = time.time()
                        if want_play:
                            need = drift > 700 and now_s - sync_t > 1.0
                        else:
                            need = drift > 150 and abs(tgt - sync_tgt) > 80 and now_s - sync_t > 0.25
                        if need:
                            sync_t = now_s
                            sync_tgt = tgt
                            self.request("SetMediaInputCursor", {"inputName": rsrc, "mediaCursor": tgt})
                            if not want_play:
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY"})
                                time.sleep(0.06)
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                    elif act == "hold":
                        hold = bool(cmd.get("value"))
                    elif act in ("seek", "rel"):
                        try:
                            tgt = int(float(cmd.get("ms"))) if act == "seek" else cur0 + int(float(cmd.get("ms")))
                        except (TypeError, ValueError):
                            continue
                        tgt = max(0, min(tgt, max(0, dur - 300)))
                        if analyse and m0.get("mediaState") in ENDED:
                            self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY"})
                            time.sleep(0.05)
                            self.request("SetMediaInputCursor", {"inputName": rsrc, "mediaCursor": tgt})
                            if paused:
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                        else:
                            self.request("SetMediaInputCursor", {"inputName": rsrc, "mediaCursor": tgt})
                            if analyse and paused:
                                # OBS zeigt beim Springen im Pausenzustand oft kein neues Bild: kurz anspielen, dann wieder anhalten
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY"})
                                time.sleep(0.06)
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                        if act == "seek" and tgt < end_ms:
                            ended = False
                        if tgt >= end_ms:
                            end_ms = dur
                        if tgt < start_ms:
                            start_ms = tgt
                        t_play0 = time.time() - max(0, tgt - start_ms) / 1000.0 / factor
                        if ended and tgt < end_ms:
                            ended = False
                    elif act == "speed":
                        try:
                            nsp = max(10, min(200, int(cmd.get("value"))))
                        except (TypeError, ValueError):
                            continue
                        if nsp != speed:
                            self.request("SetInputMute", {"inputName": rsrc, "inputMuted": nsp < 100})
                            self.request("SetInputSettings", {"inputName": rsrc, "overlay": True, "inputSettings": {"speed_percent": nsp}})
                            time.sleep(0.3)
                            got = self._seek(rsrc, cur0, dur, nsp / 100.0)
                            speed = nsp
                            factor = speed / 100.0
                            start_ms = min(start_ms, got)
                            t_play0 = time.time() - max(0, got - start_ms) / 1000.0 / factor
                            fx_air(True, speed, title, sub, card)
                            if paused:
                                self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                m = self._media_status(rsrc)
                state = m.get("mediaState")
                dur = m.get("mediaDuration") or dur
                cur = m.get("mediaCursor") or 0
                now_t = time.time()
                if paused or ended:
                    t_play0 += now_t - tick  # Uhr des Ausschnitts steht still
                tick = now_t
                self.air_state = {"active": True, "paused": paused or ended, "cur": cur, "dur": dur, "start": start_ms,
                                  "end": end_ms, "speed": speed, "hold": hold, "analyse": analyse, "t": now_ms()}
                if analyse:
                    if not paused and state in ENDED:
                        paused = True  # am Ende angekommen: stehen bleiben
                    elif paused and state == "OBS_MEDIA_STATE_PLAYING":
                        self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                    cmd_wait = True
                elif not (paused or ended):
                    done = False
                    grace = now_t - t_play0 < 1.5  # kurz nach dem Start zaehlt kein kurzer Ausreisser von OBS
                    bad_n = bad_n + 1 if state in ENDED else 0
                    loop_n = loop_n + 1 if (last_cur >= 0 and cur < last_cur - 1500 and cur < start_ms + 1000) else 0
                    near_n = near_n + 1 if (dur and (min(end_ms, dur) - cur) / 1000.0 / factor <= FX_SWITCH + 0.2) else 0
                    if now_t - t_play0 >= max(0.5, (end_ms - start_ms) / 1000.0 / factor - FX_SWITCH - 0.2):
                        done = True  # Zeit des Ausschnitts ist um
                        why = "Zeit des Ausschnitts um (%.1f s)" % (now_t - t_play0)
                    elif not grace and loop_n >= 3:
                        done = True  # der Clip beginnt von vorn (Schleife)
                        why = "Clip begann von vorn (Position %d ms)" % cur
                    elif not grace and bad_n >= 3:
                        done = True
                        why = "OBS meldet Status " + str(state)
                    elif not grace and near_n >= 3:
                        done = True
                        why = "Ende des Ausschnitts erreicht (Position %d von %d ms)" % (cur, end_ms)
                    last_cur = cur
                    if done:
                        print("  Replay: zurueck ins Spiel, Grund: %s" % why)
                        if not hold:
                            break
                        self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE"})
                        paused = True
                        ended = True
                        pause_t = now_t
                if analyse:
                    try:
                        c_ = self.air_ctl.get(timeout=0.08)
                        with self.air_ctl.mutex:
                            self.air_ctl.queue.appendleft(c_)
                    except queue.Empty:
                        pass
                else:
                    self._wait(0.1)
        # zurueck ins Spiel mit Uebergang
        t0 = fx_start("back")
        time.sleep(max(0.0, (t0 - now_ms()) / 1000.0 + FX_SWITCH))
        self.request("SetCurrentProgramScene", {"sceneName": back})
        self.scene = back
        self.shot_cache = None
        self.request("TriggerMediaInputAction", {"inputName": rsrc, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_STOP"})
        fx_air(False)
        self.air_state = {"active": False}
        time.sleep(FX_TOTAL - FX_SWITCH + 0.1)
        self.air_active = False
        self.air_abort.clear()

    def cancel_air(self):
        if self.air_active:
            self.air_abort.set()
        while True:
            try:
                self.air_q.get_nowait()
            except queue.Empty:
                break

    def reload_browser_sources(self):
        """Laedt alle Overlay-Quellen in OBS neu (ohne Cache), damit immer die aktuelle Version laeuft."""
        names = ["Scoreboard"] + ["Info " + (self.cfg.get(k) or d) for k, d in
                                  (("scene_pre", "Vor dem Spiel"), ("scene_half", "Halbzeit"), ("scene_post", "Nach dem Spiel"))]
        names[0] = self.cfg.get("source", "Scoreboard")
        names.append(self.cfg.get("fx_source") or "Highlight-FX")
        names.append(self.cfg.get("sponsor_source") or "Highlight-Sponsor")
        for n in names:
            try:
                self.request("PressInputPropertiesButton", {"inputName": n, "propertyName": "refreshnocache"})
            except Exception:  # noqa: BLE001
                pass

    def refresh_scenes(self):
        st, r = self.request("GetCurrentProgramScene")
        if st.get("result"):
            self.scene = r.get("currentProgramSceneName") or r.get("sceneName") or ""
        st, r = self.request("GetSceneList")
        if st.get("result"):
            # OBS liefert die Szenen in umgekehrter Reihenfolge der Anzeige
            self.scenes = [x.get("sceneName") for x in reversed(r.get("scenes", [])) if x.get("sceneName")]

    def set_scene(self, name):
        if name not in self.scenes:
            return False
        st, _ = self.request("SetCurrentProgramScene", {"sceneName": name})
        if st.get("result"):
            self.scene = name
            self.shot_cache = None
            return True
        return False

    def screenshot(self, width=640, quality=50):
        """Vorschaubild der aktuellen Programmszene als JPEG (Bytes) oder None."""
        width = max(240, min(1280, int(width)))
        with self.shot_lock:
            if self.shot_cache and time.time() - self.shot_t < 0.15:
                return self.shot_cache
            if not self.connected or not self.scene:
                return None
            st, r = self.request(
                "GetSourceScreenshot",
                {"sourceName": self.scene, "imageFormat": "jpg", "imageWidth": width, "imageCompressionQuality": int(quality)},
            )
            if not st.get("result"):
                return None
            data = r.get("imageData") or ""
            if "," in data:
                data = data.split(",", 1)[1]
            try:
                self.shot_cache = base64.b64decode(data)
            except ValueError:
                return None
            self.shot_t = time.time()
            return self.shot_cache

    def refresh_status(self):
        try:
            self.refresh_scenes()
        except (OSError, ConnectionError, ValueError):
            raise
        except Exception:  # noqa: BLE001
            pass
        st, r = self.request("GetRecordStatus")
        if not st.get("result"):
            return
        replay = False
        st2, r2 = self.request("GetReplayBufferStatus")
        if st2.get("result"):
            replay = bool(r2.get("outputActive"))
        vcam = False
        st3, r3 = self.request("GetVirtualCamStatus")
        if st3.get("result"):
            vcam = bool(r3.get("outputActive"))
        streaming, sdur = False, 0
        try:
            st4, r4 = self.request("GetStreamStatus")
            if st4.get("result"):
                streaming = bool(r4.get("outputActive"))
                sdur = int(r4.get("outputDuration") or 0)
        except (OSError, RuntimeError, ValueError):
            pass
        self.status = {
            "streaming": streaming,
            "streamMs": sdur,
            "recording": bool(r.get("outputActive")),
            "paused": bool(r.get("outputPaused")),
            "durationMs": int(r.get("outputDuration") or 0),
            "replay": replay,
            "virtualcam": vcam,
            "t": now_ms(),
        }

    # --- Virtuelle Kamera ---
    def virtualcam(self, action):
        try:
            st, _ = self.request("StartVirtualCam" if action == "start" else "StopVirtualCam")
            if not st.get("result"):
                self.last_error = st.get("comment") or ""
                return False
            time.sleep(0.4)
            self.refresh_status()
            return True
        except Exception as e:  # noqa: BLE001
            self.last_error = str(e)
            return False

    def ensure_virtualcam(self):
        """Startet die virtuelle Kamera von OBS, damit sie im Tagger auswaehlbar ist."""
        if not self.cfg.get("virtualcam_autostart", True):
            return
        try:
            st, r = self.request("GetVirtualCamStatus")
            if st.get("result") and r.get("outputActive"):
                return
            st, _ = self.request("StartVirtualCam")
            if st.get("result"):
                print("  OBS: Virtuelle Kamera gestartet.")
            else:
                print("  OBS: Die virtuelle Kamera konnte nicht gestartet werden (%s)." % (st.get("comment") or "unbekannter Grund"))
        except Exception as e:  # noqa: BLE001
            self.last_error = str(e)

    # --- Replay-Puffer ---
    def ensure_replay(self):
        """Startet den Replay-Puffer, falls er nicht schon laeuft."""
        try:
            st, r = self.request("GetReplayBufferStatus")
            if st.get("result") and r.get("outputActive"):
                self.status["replay"] = True
                return True
            if not self.cfg.get("replay_autostart", True):
                return False
            st, _ = self.request("StartReplayBuffer")
            if st.get("result"):
                print("  OBS: Replay-Puffer gestartet.")
                self.status["replay"] = True
                return True
            if not self.hint_shown:
                self.hint_shown = True
                print("  OBS: Der Replay-Puffer konnte nicht gestartet werden (%s)." % (st.get("comment") or "unbekannter Grund"))
                print("       Aktiviere ihn in OBS unter Einstellungen, Ausgabe:")
                print("       Modus Einfach: Haken bei 'Replay-Puffer aktivieren' | Modus Erweitert: Reiter 'Replay-Puffer'.")
                print("       Maximale Zeit z. B. 40 Sekunden. Danach OK klicken und dieses Programm neu starten.")
        except Exception as e:  # noqa: BLE001
            self.last_error = str(e)
        return False

    def _last_replay(self):
        st, r = self.request("GetLastReplayBufferReplay")
        return r.get("savedReplayPath") if st.get("result") else None

    def queue_replay(self, info, delay):
        info["_treq"] = time.time()
        uid = str(info.get("uid") or "")
        if uid:
            seen = getattr(self, "_seen_uid", None)
            if seen is None:
                seen = self._seen_uid = {}
            nowt = time.time()
            for k in [k for k, v in seen.items() if nowt - v > 600]:
                seen.pop(k, None)
            if uid in seen:
                print("  Doppelte Replay-Anfrage ignoriert.")
                return
            seen[uid] = nowt
        if delay <= 0:
            self.replay_q.put(info)
        else:
            t = threading.Timer(delay, lambda: self.replay_q.put(info))
            t.daemon = True
            t.start()

    def replay_worker(self):
        while True:
            info = self.replay_q.get()
            try:
                self._do_replay(info)
            except Exception as e:  # noqa: BLE001
                print("  Replay-Fehler:", e)

    def set_replay_meta(self, uid, meta):
        """Spieler und Vorlage nachtragen (nach dem Antippen eingegeben). Klappt vor und nach dem Speichern des Replays."""
        uid = str(uid or "")
        if not uid:
            return False
        meta = {k: str(meta.get(k) or "") for k in ("spieler", "vorlage")}
        m = self.replay_map()
        rec = m.get(uid)
        if rec and os.path.exists(rec.get("path", "")):
            inf = rec.setdefault("info", {})
            inf.update(meta)
            if self.cfg.get("replay_rename", True):
                newp = self._rename_replay(rec["path"], inf)
                rec["path"] = newp
            try:
                with open(self._map_file(), "w", encoding="utf-8") as fh:
                    json.dump(m, fh, ensure_ascii=False)
            except OSError:
                pass
            return True
        pend = getattr(self, "_meta_pend", None)
        if pend is None:
            pend = self._meta_pend = {}
        pend[uid] = meta  # Replay ist noch nicht gespeichert: wird beim Speichern uebernommen
        return True

    def _do_replay(self, info):
        if not self.connected:
            return
        pend = getattr(self, "_meta_pend", None) or {}
        if info.get("uid") and str(info.get("uid")) in pend:
            info.update(pend.pop(str(info.get("uid"))))
        prev = self._last_replay()
        t_save = time.time()
        try:
            info["back"] = (t_save - float(info.get("_treq") or t_save)) + float(info.get("waited") or 0)
        except (TypeError, ValueError):
            info["back"] = None
        st, _ = self.request("SaveReplayBuffer")
        if not st.get("result"):
            print("  OBS konnte kein Replay speichern: %s" % st.get("comment"))
            return
        path = None
        for _ in range(60):
            time.sleep(0.5)
            p = self._last_replay()
            if p and p != prev:
                path = p
                break
        if not path:
            print("  Replay wurde gespeichert, der Dateiname ist aber unbekannt.")
            return
        self._finish_replay(path, info)

    def _finish_replay(self, path, info):
        pend = getattr(self, "_meta_pend", None) or {}
        if info.get("uid") and str(info.get("uid")) in pend:
            info.update(pend.pop(str(info.get("uid"))))
        final = self._rename_replay(path, info) if self.cfg.get("replay_rename", True) else path
        final = self._collect_replay(final)
        self._log_replay(info, final)
        self.store_replay(info, final)
        print("  Replay gespeichert: %s" % os.path.basename(final))
        if info.get("air"):
            self.queue_air(final, info)

    def _rename_replay(self, path, info):
        try:
            if not os.path.exists(path):
                return path
            folder, base = os.path.split(path)
            ext = os.path.splitext(base)[1]
            mn = str(info.get("minute") or "")
            parts = [("Min " + mn.replace("'", "")) if mn not in ("", "-") else "", info.get("zeit", ""), info.get("ereignis", ""), info.get("spieler", ""), info.get("team", "")]
            name = "Replay " + " ".join(str(p) for p in parts if p)
            name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name).strip()[:120]
            dst = os.path.join(folder, name + ext)
            n = 2
            while os.path.exists(dst):
                dst = os.path.join(folder, "%s (%d)%s" % (name, n, ext))
                n += 1
            os.rename(path, dst)
            return dst
        except OSError as e:
            print("  Umbenennen nicht moeglich:", e)
            return path

    def apply_record_dir(self):
        """Stellt in OBS den Ordner fuer die Spielaufnahme ein (Videos\\Highlight Desk Aufnahmen)."""
        d = str(self.cfg.get("record_folder", "{Videos}/Highlight Desk Aufnahmen") or "").strip()
        if not d:
            return
        d = d.replace("{Videos}", videos_dir())
        d = os.path.normpath(d if os.path.isabs(d) else os.path.join(BASE, d))
        try:
            os.makedirs(d, exist_ok=True)
            st, _r = self.request("SetRecordDirectory", {"recordDirectory": d})
            if not st.get("result"):
                print("  OBS Aufnahme Ordner konnte nicht gesetzt werden (OBS 30.2 oder neuer noetig):", st.get("comment", ""))
        except Exception as e:  # noqa: BLE001
            print("  OBS Aufnahme Ordner:", e)

    def replay_dir(self):
        return resolve_replay_dir(self.cfg.get("replay_folder", "Replays"))

    def _collect_replay(self, path):
        """Holt das Replay aus dem OBS Ordner in den Programmordner (verschieben oder kopieren)."""
        d = self.replay_dir()
        if not d or not os.path.exists(path):
            return path
        try:
            os.makedirs(d, exist_ok=True)
            if os.path.abspath(os.path.dirname(path)) == os.path.abspath(d):
                return path
            dst = os.path.join(d, os.path.basename(path))
            root, ext = os.path.splitext(dst)
            n = 2
            while os.path.exists(dst):
                dst = "%s (%d)%s" % (root, n, ext)
                n += 1
            copy = str(self.cfg.get("replay_move", "move")).lower() == "copy"
            for _ in range(8):
                try:
                    shutil.copy2(path, dst)
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                return path
            if not copy:
                try:
                    os.remove(path)
                except OSError:
                    print("  Hinweis: Original in OBS konnte nicht geloescht werden, die Kopie liegt in %s" % d)
            return dst
        except OSError as e:
            print("  Replay konnte nicht in den Programmordner: %s" % e)
            return path

    def _scan_folder(self):
        """Nimmt Dateien aus dem Replay Ordner auf, die noch nicht bekannt sind (z.B. manuell hineinkopiert)."""
        d = self.replay_dir()
        if not d or not os.path.isdir(d) or time.time() - getattr(self, "_scan_t", 0) < 5:
            return
        self._scan_t = time.time()
        m = self._rmap
        try:
            names = os.listdir(d)
        except OSError:
            return
        exts = (".mp4", ".mkv", ".mov", ".webm", ".flv", ".ts")
        infolder = {fn: os.path.join(d, fn) for fn in names if os.path.splitext(fn)[1].lower() in exts}
        changed = False
        # 1) Eintraege mit altem Pfad: Datei im Replay Ordner wiederfinden (gleicher Dateiname)
        for uid, v in list(m.items()):
            if uid.startswith("f"):
                continue
            pth = v.get("path", "")
            if pth and not os.path.exists(pth):
                fn = os.path.basename(pth)
                if fn in infolder:
                    v["path"] = infolder[fn]
                    changed = True
        # 2) Doppelte Eintraege aus dem Ordner Scan entfernen, wenn es einen echten Eintrag gibt
        real = {os.path.basename(v.get("path", "")) for u, v in m.items() if not u.startswith("f")}
        for uid in [u for u in m if u.startswith("f") and os.path.basename(m[u].get("path", "")) in real]:
            del m[uid]
            changed = True
        known = {os.path.normcase(os.path.abspath(v.get("path", ""))) for v in m.values()}
        try:
            with STATE_LOCK:
                teams = (json.loads(STATE_TEXT or "{}").get("teams") or {})
        except (ValueError, AttributeError):
            teams = {}
        evs = ("Schuss aufs Tor", "Touchdown", "Field Goal", "Tor", "Karte", "Gelbe Karte", "Rote Karte", "Wechsel", "Ecke", "Freistoss", "Foul",
               "Defensiv", "Run", "Pass", "Punt", "Interception", "Sack")

        def parse(fn):
            base = os.path.splitext(fn)[0]
            minute = zeit = team = ""
            rest = re.sub(r"^Replay\s*", "", base).strip()
            mm = re.match(r"^Min (.+?) (\d\d-\d\d-\d\d) (.*)$", rest) or re.match(r"^Min (\S+) ()(.*)$", rest)
            if mm:
                minute = mm.group(1).strip()
                if re.match(r"^\d+$", minute):
                    minute += "'"
                else:
                    minute = re.sub(r"(\d)-(\d)", r"\1:\2", minute)
                zeit = mm.group(2).replace("-", ":")
                rest = mm.group(3).strip()
            # Teamname am Ende des Dateinamens erkennen (Name oder Kurzname aus dem Spielstand)
            cands = []
            for k in ("h", "a"):
                t = teams.get(k) or {}
                for nm in (t.get("name"), t.get("short")):
                    if nm:
                        cands.append((len(nm), nm, t.get("name") or nm))
            for _, nm, full in sorted(cands, reverse=True):
                if rest.lower().endswith(nm.lower()):
                    team, rest = full, rest[:len(rest) - len(nm)].strip()
                    break
            ereignis, spieler = rest or "Replay", ""
            for e in sorted(evs, key=len, reverse=True):
                if rest.lower().startswith(e.lower()):
                    ereignis, spieler = e, rest[len(e):].strip()
                    break
            return {"zeit": zeit, "minute": minute, "team": team, "ereignis": ereignis, "spieler": spieler, "vorlage": "", "stand": "",
                    "length": "", "back": "", "before": "", "after": ""}

        # automatisch angelegte Eintraege ohne Team nachtraeglich auswerten
        for uid, v in m.items():
            if uid.startswith("f") and not (v.get("info") or {}).get("team") and v.get("path"):
                inf = parse(os.path.basename(v["path"]))
                if inf["team"]:
                    v["info"] = inf
                    changed = True
        for fn, fp in infolder.items():
            if os.path.normcase(os.path.abspath(fp)) in known:
                continue
            uid = "f" + hashlib.md5(fp.encode("utf-8", "replace")).hexdigest()[:10]
            m[uid] = {"path": fp, "info": parse(fn)}
            changed = True
        if changed:
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
                with open(self._map_file(), "w", encoding="utf-8") as fh:
                    json.dump(m, fh, ensure_ascii=False)
            except OSError:
                pass

    def _map_file(self):
        return os.path.join(DATA_DIR, "replay_map.json")

    def replay_map(self):
        m = getattr(self, "_rmap", None)
        if m is None:
            try:
                with open(self._map_file(), "r", encoding="utf-8") as fh:
                    m = json.load(fh)
            except (OSError, ValueError):
                m = {}
            for v in m.values():
                pth = v.get("path", "") if isinstance(v, dict) else ""
                if pth and not os.path.isabs(pth):
                    v["path"] = os.path.normpath(os.path.join(BASE, pth))
            self._rmap = m
        self._scan_folder()
        return m

    def store_replay(self, info, path):
        uid = str(info.get("uid") or "")
        if not uid:
            uid = "f" + hashlib.md5(path.encode("utf-8", "replace")).hexdigest()[:10]
        m = self.replay_map()
        npath = os.path.normcase(os.path.abspath(path))
        for k in [k for k, v in m.items() if k != uid and k.startswith("f") and os.path.normcase(os.path.abspath(v.get("path", ""))) == npath]:
            del m[k]  # vom Ordner Scan zu frueh angelegter Doppeleintrag
        m[uid] = {"path": path, "info": {k: info.get(k, "") for k in ("zeit", "minute", "team", "ereignis", "spieler", "vorlage", "stand", "length", "back", "before", "after")}}
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(self._map_file(), "w", encoding="utf-8") as fh:
                json.dump(m, fh, ensure_ascii=False)
        except OSError:
            pass

    def _log_replay(self, info, path):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            f = os.path.join(DATA_DIR, "replays.csv")
            new = not os.path.exists(f)
            with open(f, "a", encoding="utf-8-sig" if new else "utf-8") as fh:
                if new:
                    fh.write("Videozeit;Spielminute;Team;Ereignis;Spieler;Vorlage;Datei\n")
                fh.write("%s;%s;%s;%s;%s;%s;%s\n" % (info.get("zeit", ""), info.get("minute", ""), info.get("team", ""),
                                                  info.get("ereignis", ""), info.get("spieler", ""), info.get("vorlage", ""), path))
        except OSError:
            pass

    def apply_record_name(self):
        """OBS Dateiname mit Spielname, z. B. 2026-10-25 10-30-00 Heim gegen Gast."""
        fmt = self.record_name_fmt()
        if not fmt:
            return
        try:
            self.request("SetProfileParameter", {"parameterCategory": "Output", "parameterName": "FilenameFormatting", "parameterValue": fmt})
        except Exception:
            pass

    def record_name_fmt(self):
        try:
            tm = (json.loads(STATE_TEXT or "{}").get("teams") or {})
            h = safe_name((tm.get("h") or {}).get("name"))
            g = safe_name((tm.get("a") or {}).get("name"))
            if not (h and g):
                return ""
            return "%CCYY-%MM-%DD %hh-%mm-%ss " + h + " gegen " + g
        except Exception:
            return ""

    def record(self, action):
        try:
            if action == "start":
                self.apply_record_dir()
                self.apply_record_name()
            _, r = self.request("StartRecord" if action == "start" else "StopRecord")
            if action == "stop":
                self.last_record = os.path.normpath(r["outputPath"]) if r.get("outputPath") else ""
            time.sleep(0.4)
            self.refresh_status()
            return True
        except Exception as e:  # noqa: BLE001
            self.last_error = str(e)
            return False

    def stream(self, action):
        """Livestream starten oder beenden. Dienst und Schluessel stellst du einmal in OBS ein (Einstellungen, Ausgabe/Stream)."""
        self.stream_error = ""
        try:
            st, _ = self.request("StartStream" if action == "start" else "StopStream")
            if not st.get("result"):
                code = st.get("code")
                self.stream_error = {500: "Der Stream laeuft schon bzw. ist nicht aktiv"}.get(code) or st.get("comment") or "OBS hat abgelehnt"
            time.sleep(0.6)
            self.refresh_status()
            return not self.stream_error
        except Exception as e:  # noqa: BLE001
            self.stream_error = str(e)
            return False

    def snapshot(self):
        s = self.status
        return {
            "connected": self.connected,
            "streaming": bool(s.get("streaming")) if self.connected else False,
            "streamMs": s.get("streamMs", 0),
            "recording": s["recording"] if self.connected else False,
            "paused": s["paused"] if self.connected else False,
            "durationMs": s["durationMs"],
            "replay": bool(s.get("replay")) if self.connected else False,
            "air": bool(self.air_active),
            "airReady": bool(getattr(self, "replay_ready", False)) if self.connected else False,
            "virtualcam": bool(s.get("virtualcam")) if self.connected else False,
            "scene": self.scene if self.connected else "",
            "scenes": list(self.scenes) if self.connected else [],
            "serverTime": s["t"],
            "rbSec": obs_rb_seconds(),
        }

    def run(self):
        reported = ""
        while True:
            if not self.connected:
                try:
                    self.connect()
                    print("OBS verbunden.")
                    reported = ""
                    self.setup_scene()
                    self.setup_football_scene()
                    self.setup_info_scenes()
                    self.replay_ready = False
                    self.setup_replay_scene()
                    self.setup_sponsor()
                    self.reload_browser_sources()
                    self.ensure_replay()
                    self.ensure_virtualcam()
                    self.apply_record_dir()
                    self.refresh_status()
                except Exception as e:  # noqa: BLE001
                    self.close()
                    msg = str(e) or e.__class__.__name__
                    if msg != reported:
                        print("OBS: %s (neuer Versuch alle paar Sekunden)" % msg)
                        reported = msg
                    time.sleep(4)
                    continue
            try:
                self.refresh_status()
            except Exception as e:  # noqa: BLE001
                print("OBS-Verbindung verloren:", e)
            time.sleep(1)


class DemoObs(ObsClient):
    """Demo Modus: Tut so, als waere OBS verbunden. Neue Markierungen erzeugen sofort Clips aus dem Ordner demo/clips."""

    def __init__(self, cfg, overlay_url):
        ObsClient.__init__(self, cfg, overlay_url)
        self.connected = True
        self.replay_ready = True
        self.scene = cfg.get("scene", "Spiel")
        self.scenes = ["Vor dem Spiel", "Spiel", "Replay", "Halbzeit", "Nach dem Spiel"]
        self.status.update({"replay": True, "recording": False, "streaming": False, "virtualcam": True})
        self._rec_t0 = 0.0
        self._stream_t0 = 0.0
        self._n = 0

    def request(self, *a, **k):
        return {"result": False, "comment": "Demo Modus"}, {}

    def refresh_status(self):
        t = time.time()
        self.status["t"] = now_ms()
        self.status["durationMs"] = int((t - self._rec_t0) * 1000) if self.status.get("recording") else 0
        self.status["streamMs"] = int((t - self._stream_t0) * 1000) if self.status.get("streaming") else 0

    def run(self):
        while True:
            self.refresh_status()
            time.sleep(1)

    def record(self, action):
        if action == "start":
            self._rec_t0 = time.time()
        self.status["recording"] = action == "start"
        self.refresh_status()
        return True

    def stream(self, action):
        self.stream_error = ""
        if action == "start":
            self._stream_t0 = time.time()
        self.status["streaming"] = action == "start"
        self.refresh_status()
        return True

    def virtualcam(self, action):
        self.status["virtualcam"] = action == "start"
        return True

    def screenshot(self, width=640, quality=50):
        try:
            with open(os.path.join(BASE, "demo", "vorschau.jpg"), "rb") as fh:
                return fh.read()
        except OSError:
            return None

    def _do_replay(self, info):
        pend = getattr(self, "_meta_pend", None) or {}
        if info.get("uid") and str(info.get("uid")) in pend:
            info.update(pend.pop(str(info.get("uid"))))
        src_dir = os.path.join(BASE, "demo", "clips")
        try:
            clips = sorted(f for f in os.listdir(src_dir) if f.lower().endswith(".mp4"))
        except OSError:
            clips = []
        if not clips:
            print("  Demo: keine Clips in demo/clips")
            return
        time.sleep(1.2)  # wirkt wie echtes Speichern
        ev = str(info.get("ereignis") or "").lower().replace(" ", "-")
        cand = [c for c in clips if ev and (c.startswith(ev) or ev.startswith(c[:-4].split("-")[0]) and c[:-4].split("-")[0] != "allgemein")]
        if not cand:
            cand = [c for c in clips if c.startswith("allgemein")] or clips
        pick = cand[self._n % len(cand)]
        self._n += 1
        d = self.replay_dir()
        os.makedirs(d, exist_ok=True)
        tmp = os.path.join(d, "demo-%d.mp4" % int(time.time() * 1000))
        shutil.copy2(os.path.join(src_dir, pick), tmp)
        info["back"] = 6.0
        self._finish_replay(tmp, info)

    def _do_air(self, path, info):
        self.air_active = True
        self.last_air = (path, info)
        self.air_state = {"active": True}
        time.sleep(6)
        self.air_active = False
        self.air_state = {"active": False}

    def apply_record_dir(self):
        os.makedirs(record_dir_path(), exist_ok=True)


OBS = None


# ----------------------------------------------------------------------------
# HTTP-Server
# ----------------------------------------------------------------------------
TRAINER_GET = {"/trainer", "/login", "/api/auth", "/state", "/api/replay/list", "/api/clip", "/api/replays", "/favicon.ico", "/logo/h", "/logo/a", "/time"}
# Module, die sich einzeln abschalten lassen: (Schluessel, Name, Art, config Schluessel)
MODULES = [
    ("replays", "Replay-Editor", "page", "/replays"),
    ("highlights", "Highlight-Editor", "page", "/highlights"),
    ("export", "Export", "page", "/export"),
    ("trainer", "Trainer-Analyse", "page", "/trainer"),
    ("handy", "Handy-Tagger", "page", "/handy"),
    ("vereine", "Mannschaftsprofile", "page", "/vereine"),
    ("kommentar", "Kommentator-Panel", "page", "/kommentator"),
    ("sponsoren", "Sponsoren", "page", "/sponsoren"),
    ("technik", "Technik Monitor", "page", "/technik"),
    ("obsstart", "OBS beim Start automatisch mitstarten", "obs", "obs_autostart"),
    ("cameraguide", "Kamera Anleitung als Hintergrundbild in OBS", "obs", "camera_guide"),
    ("replaybuffer", "Replay-Puffer und Clips (OBS)", "obs", "replay_autostart"),
    ("virtualcam", "Virtuelle Kamera (Vorschau)", "obs", "virtualcam_autostart"),
    ("infoscenes", "Info-Szenen (Vor dem Spiel, Halbzeit, Nach dem Spiel)", "obs", "info_scenes"),
]
CFG = {}
HTTPD = [None]
PREP_PENDING = [True]


def modules_state():
    out = {}
    mc = CFG.get("modules") or {}
    for key, _name, kind, ref in MODULES:
        if kind == "page":
            out[key] = bool(mc.get(key, True))
        else:
            out[key] = bool((CFG.get("obs") or {}).get(ref, True))
    return out


def obs_ws_save(password, port):
    """OBS WebSocket Passwort und Port in config.json speichern und die OBS Verbindung neu aufbauen."""
    CFG.setdefault("obs", {})["password"] = password
    if port:
        CFG["obs"]["port"] = port
    try:
        raw = {}
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                raw = json.load(f)
        raw.setdefault("obs", {})["password"] = password
        if port:
            raw["obs"]["port"] = port
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(raw, f, indent=2, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return False, "config.json konnte nicht gespeichert werden: %s" % e, False
    wrote = False
    if OBS is not None:
        OBS.cfg["password"] = password
        if port:
            OBS.cfg["port"] = port
        running = bool(OBS.connected)
        OBS.close()
    else:
        running = False
    appdata = os.environ.get("APPDATA")
    if appdata and not running:  # OBS geschlossen: Einstellung gleich dort eintragen
        try:
            d = os.path.join(appdata, "obs-studio", "plugin_config", "obs-websocket")
            os.makedirs(d, exist_ok=True)
            fp = os.path.join(d, "config.json")
            m = {}
            if os.path.exists(fp):
                with open(fp, encoding="utf-8") as f:
                    m = json.load(f)
            m.update({"server_enabled": True, "server_password": password, "auth_required": True, "first_load": False, "alerts_enabled": False})
            if port:
                m["server_port"] = port
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(m, f, indent=4)
            wrote = True
        except Exception:  # noqa: BLE001
            wrote = False
    return True, "", wrote


def folders_list(path):
    """Unterordner eines Ordners (oder die Laufwerke) fuer die Ordnerauswahl in den Einstellungen."""
    path = str(path or "").strip()
    home = os.path.expanduser("~")
    quick = []
    for label, p in (("Videos", videos_dir()), ("Desktop", os.path.join(home, "Desktop")), ("Dokumente", os.path.join(home, "Documents")), ("Downloads", os.path.join(home, "Downloads"))):
        if os.path.isdir(p):
            quick.append({"name": label, "path": os.path.normpath(p)})
    if not path:
        drives = []
        if os.name == "nt":
            for c in "CDEFGHIJKLMNOPQRSTUVWXYZAB":
                d = c + ":\\"
                if os.path.exists(d):
                    drives.append({"name": c + ":", "path": d})
        else:
            drives = [{"name": "/", "path": "/"}]
        return {"ok": True, "path": "", "parent": None, "dirs": drives, "quick": quick}
    path = os.path.normpath(path.replace("{Videos}", videos_dir()))
    if not os.path.isdir(path):
        return {"ok": False, "error": "Ordner nicht gefunden: %s" % path, "quick": quick}
    dirs = []
    try:
        for n in sorted(os.listdir(path), key=lambda x: x.lower()):
            fp = os.path.join(path, n)
            if n.startswith(("$", ".")) or not os.path.isdir(fp):
                continue
            dirs.append({"name": n, "path": fp})
    except OSError as e:
        return {"ok": False, "error": "Kein Zugriff: %s" % e, "quick": quick}
    parent = os.path.dirname(path.rstrip("\\/"))
    if not parent or parent == path:
        parent = ""
    return {"ok": True, "path": path, "parent": parent, "dirs": dirs[:500], "quick": quick}


def folders_mkdir(base, name):
    name = str(name or "").strip()
    if not name or len(name) > 100 or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name in (".", ".."):
        return False, "Ungueltiger Ordnername."
    try:
        os.makedirs(os.path.join(str(base), name), exist_ok=True)
    except OSError as e:
        return False, "Ordner konnte nicht angelegt werden: %s" % e
    return True, ""


def folders_state():
    oc = CFG.get("obs") or {}
    rp = str(oc.get("replay_folder", "{Videos}/Highlight Desk") or "")
    rc = str(oc.get("record_folder", "{Videos}/Highlight Desk Aufnahmen") or "")
    rrec = os.path.normpath(rc.replace("{Videos}", videos_dir())) if rc else ""
    return {"replay": rp, "record": rc, "replayResolved": resolve_replay_dir(rp), "recordResolved": rrec}


def folders_save(replay, record, move_old):
    """Zielordner fuer Replay Clips und Spielaufnahmen speichern (optional vorhandene Clips mitnehmen)."""
    replay = str(replay or "").strip()
    record = str(record or "").strip()
    for v in (replay, record):
        if not v or len(v) > 400 or any(ord(c) < 32 for c in v):
            return False, "Bitte beide Ordner ausfuellen (Pfad ungueltig oder leer).", 0
        if not (os.path.isabs(v) or v.startswith("{Videos}")):
            return False, "Bitte einen kompletten Pfad angeben, z. B. D:\\Highlight Desk", 0
    old_dir = resolve_replay_dir(CFG.get("obs", {}).get("replay_folder", "{Videos}/Highlight Desk"))
    new_dir = resolve_replay_dir(replay)
    new_rec = os.path.normpath(record.replace("{Videos}", videos_dir()))
    try:
        os.makedirs(new_dir, exist_ok=True)
        os.makedirs(new_rec, exist_ok=True)
    except OSError as e:
        return False, "Ordner konnte nicht angelegt werden: %s" % e, 0
    moved = 0
    if move_old and old_dir and os.path.isdir(old_dir) and os.path.normcase(os.path.abspath(old_dir)) != os.path.normcase(os.path.abspath(new_dir)):
        m = OBS.replay_map() if OBS is not None else {}
        for name in os.listdir(old_dir):
            src = os.path.join(old_dir, name)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(new_dir, name)
            root_, ext = os.path.splitext(dst)
            n = 2
            while os.path.exists(dst):
                dst = "%s (%d)%s" % (root_, n, ext)
                n += 1
            try:
                shutil.move(src, dst)
                moved += 1
            except OSError:
                continue
            for rec in m.values():
                if os.path.normcase(os.path.abspath(rec.get("path", ""))) == os.path.normcase(os.path.abspath(src)):
                    rec["path"] = dst
        if OBS is not None and moved:
            try:
                with open(OBS._map_file(), "w", encoding="utf-8") as fh:
                    json.dump(m, fh, ensure_ascii=False)
            except OSError:
                pass
    CFG.setdefault("obs", {})["replay_folder"] = replay
    CFG["obs"]["record_folder"] = record
    try:
        raw = {}
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                raw = json.load(f)
        raw.setdefault("obs", {})["replay_folder"] = replay
        raw["obs"]["record_folder"] = record
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(raw, f, indent=2, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        return False, "config.json konnte nicht gespeichert werden: %s" % e, moved
    if OBS is not None:
        OBS.cfg["replay_folder"] = replay
        OBS.cfg["record_folder"] = record
        if OBS.connected:
            try:
                OBS.apply_record_dir()
            except Exception:  # noqa: BLE001
                pass
    return True, "", moved


def modules_set(d):
    mc = CFG.setdefault("modules", {})
    for key, _name, kind, ref in MODULES:
        if key in d:
            val = bool(d[key])
            if kind == "page":
                mc[key] = val
            else:
                CFG.setdefault("obs", {})[ref] = val
    # in config.json speichern, ohne andere Einstellungen anzufassen
    try:
        raw = {}
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                raw = json.load(f)
        raw["modules"] = dict(mc)
        raw.setdefault("obs", {})
        for key, _name, kind, ref in MODULES:
            if kind == "obs":
                raw["obs"][ref] = bool((CFG.get("obs") or {}).get(ref, True))
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(raw, f, indent=2, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001
        print("config.json konnte nicht gespeichert werden:", e)


DISABLED_PAGE = ("<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
                 "<title>Modul aus | Highlight Desk</title></head><body style='margin:0;background:#0a0e0c;color:#eef4f0;font-family:Segoe UI,system-ui,sans-serif;"
                 "display:grid;place-items:center;min-height:100vh;text-align:center'><div><h1 style='margin:0 0 8px'>Dieses Modul ist ausgeschaltet</h1>"
                 "<p style='color:#8c9d94'>Ein Admin kann es im Tagger unter Einstellungen, Module wieder einschalten.</p>"
                 "<p><a href='/' style='color:#19b45a;font-weight:700'>Zurueck zum Tagger</a></p></div></body></html>")


def run_quiet(cmd, timeout):
    """Startet ein Programm ohne Konsolenfenster und ohne Eingabe (sonst oeffnet Windows ein CMD Fenster und ffmpeg kann haengen)."""
    import subprocess
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            kw["startupinfo"] = si
        except AttributeError:
            pass
    return subprocess.run(cmd, timeout=timeout, **kw)


_NVENC = {}


def nvenc_ok(ff):
    """Prueft einmal, ob ffmpeg mit der Nvidia Grafikkarte (h264_nvenc) kodieren kann."""
    if ff in _NVENC:
        return _NVENC[ff]
    ok = False
    try:
        r = run_quiet([ff, "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=256x144:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"], 20)
        ok = r.returncode == 0
    except Exception:
        ok = False
    _NVENC[ff] = ok
    return ok


_FF_INFO = {}


def ffmpeg_info():
    """Pfad und Version des ffmpeg, das Highlight Desk benutzt (zwischengespeichert)."""
    ff = find_ffmpeg()
    if not ff:
        return {"path": "", "version": ""}
    try:
        key = (ff, os.path.getmtime(ff))
    except OSError:
        key = (ff, 0)
    if _FF_INFO.get("key") != key:
        ver = ""
        try:
            r = run_quiet([ff, "-version"], 10)
            m = re.search(r"ffmpeg version (\S+)", (r.stdout or b"").decode("utf-8", "replace"))
            ver = m.group(1) if m else ""
        except Exception:
            pass
        _FF_INFO.update({"key": key, "path": ff, "version": ver})
    return {"path": _FF_INFO.get("path", ""), "version": _FF_INFO.get("version", "")}


def find_ffmpeg():
    for n in ("ffmpeg.exe", "ffmpeg"):
        f = os.path.join(BASE, n)
        if os.path.isfile(f):
            return f
    return shutil.which("ffmpeg")


def record_dir_path():
    """Ordner der OBS Spielaufnahmen aus der Einstellung (Zielordner)."""
    d = str((CFG.get("obs") or {}).get("record_folder", "{Videos}/Highlight Desk Aufnahmen") or "").strip()
    d = d.replace("{Videos}", videos_dir())
    return os.path.normpath(d if os.path.isabs(d) else os.path.join(BASE, d))


REC_EXT = (".mp4", ".mkv", ".mov")


def list_recordings():
    out = []
    d = record_dir_path()
    try:
        for n in os.listdir(d):
            fp = os.path.join(d, n)
            if n.lower().endswith(REC_EXT) and os.path.isfile(fp) and " mit Kapiteln" not in n:
                out.append({"name": n, "size": os.path.getsize(fp), "mtime": os.path.getmtime(fp)})
    except OSError:
        pass
    out.sort(key=lambda x: -x["mtime"])
    return out[:40]


def safe_name(x):
    x = "".join(c if c not in '<>:"/\\|?*%' and ord(c) >= 32 else " " for c in str(x or ""))
    return " ".join(x.split()).strip(" .")[:90]


def add_chapters(name, chapters, title=""):
    """Schreibt Kapitelmarken in eine Kopie der Aufnahme (ohne neu zu berechnen). Gibt (ok, Text, Dateiname) zurueck."""
    ff = find_ffmpeg()
    if not ff:
        return False, "ffmpeg fehlt. Bitte ffmpeg.exe in den Programmordner legen (das Setup kann es installieren).", ""
    nm = os.path.basename(str(name or ""))
    src = os.path.join(record_dir_path(), nm)
    if not nm.lower().endswith(REC_EXT) or not os.path.isfile(src):
        return False, "Aufnahme nicht gefunden.", ""
    ch = []
    for c in chapters or []:
        try:
            t = max(0.0, float(c.get("t")))
        except (TypeError, ValueError):
            continue
        ch.append((t, " ".join(str(c.get("title") or "").split())[:120] or "Ereignis"))
    if not ch:
        return False, "Keine Zeitstempel vorhanden.", ""
    ch.sort(key=lambda x: x[0])
    dur = 0.0
    fp = os.path.join(os.path.dirname(ff), "ffprobe.exe" if os.name == "nt" else "ffprobe")
    if not os.path.isfile(fp):
        fp = shutil.which("ffprobe") or ""
    if fp:
        try:
            r = run_quiet([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], 60)
            dur = float((r.stdout or b"0").decode().strip() or 0)
        except Exception:
            dur = 0.0
    if dur > 0:
        ch = [c for c in ch if c[0] < dur - 0.5]
        if not ch:
            return False, "Die Zeitstempel liegen ausserhalb dieser Aufnahme (Dauer %d s). Falsche Datei gewaehlt?" % int(dur), ""
    lines = [";FFMETADATA1"]
    for i, (t, ti) in enumerate(ch):
        end = ch[i + 1][0] if i + 1 < len(ch) else max(dur, t + 5.0)
        if end <= t:
            end = t + 1.0
        ti = ti.replace("\\", "/").replace("=", "-").replace(";", ",").replace("#", "").replace("\n", " ")
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", "START=%d" % int(t * 1000), "END=%d" % int(end * 1000), "title=" + ti]
    import tempfile
    meta = os.path.join(tempfile.gettempdir(), "hd-chapters-%d.txt" % int(time.time() * 1000))
    stem, ext = os.path.splitext(nm)
    gt = safe_name(title)
    if gt:
        try:
            dt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(src)))
        except OSError:
            dt = ""
        outn = (gt + (" " + dt if dt else "") + " mit Kapiteln") + ext
    else:
        outn = stem + " mit Kapiteln" + ext
    outp = os.path.join(record_dir_path(), outn)
    tmp = outp + ".tmp" + ext
    try:
        with open(meta, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        cmd = [ff, "-y", "-nostdin", "-v", "error", "-i", src, "-i", meta, "-map", "0", "-map_metadata", "0", "-map_chapters", "1", "-c", "copy"]
        if gt:
            cmd += ["-metadata", "title=" + gt]
        if ext.lower() in (".mp4", ".mov"):
            cmd += ["-movflags", "+faststart"]
        cmd += [tmp]
        r = run_quiet(cmd, 1800)
        if r.returncode != 0 or not os.path.isfile(tmp):
            return False, "ffmpeg Fehler: " + (r.stderr or b"").decode("utf-8", "replace")[-300:], ""
        os.replace(tmp, outp)
        return True, "", outn
    except Exception as e:
        return False, "Fehler: %s" % e, ""
    finally:
        for x in (meta, tmp):
            try:
                if os.path.isfile(x):
                    os.remove(x)
            except OSError:
                pass


def viewer_game(rec=""):
    """Baut aus dem Spielstand die Daten fuer den Highlight Desk Viewer (.hdspiel, Format Version 1)."""
    import re
    try:
        st = json.loads(STATE_TEXT or "{}")
    except ValueError:
        st = {}
    tm = st.get("teams") or {}
    hn = str((tm.get("h") or {}).get("name") or "Heim")
    gn = str((tm.get("a") or {}).get("name") or "Gast")
    sport = str(st.get("sport") or "fussball")
    ln = st.get("len")
    dflt = {"fussball": 45, "handball": 30, "football": 12}.get(sport, 45)
    if isinstance(ln, dict):
        ln = ln.get(sport)
    try:
        ln = int(float(ln)) if ln else dflt
    except (TypeError, ValueError):
        ln = dflt
    info = str(st.get("info") or "")
    datum = ""
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", info)
    if m:
        datum = "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1)))
    if not datum and rec:
        try:
            datum = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(os.path.join(record_dir_path(), rec))))
        except OSError:
            pass
    data = {"format": "highlight-desk-spiel", "version": 1, "erstelltMit": "Highlight Desk " + VERSION, "titel": "%s gegen %s" % (hn, gn), "sportart": sport,
            "heim": {"name": hn, "farbe": str((tm.get("h") or {}).get("color") or "#c8202f")},
            "gast": {"name": gn, "farbe": str((tm.get("a") or {}).get("color") or "#1470b8")}}
    if datum:
        data["datum"] = datum
    if info:
        data["wettbewerb"] = info.split("|")[0].strip() or info
    if st.get("score"):
        data["ergebnis"] = str(st.get("score"))
    ab = []

    def sec(key, name, minute, length=None):
        v = st.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            o = {"name": name, "start": round(float(v), 3), "minuteStart": minute}
            if length:
                o["laenge"] = length
            ab.append(o)
    if sport == "football":
        sec("h1", "1. Viertel", 0, ln)
        sec("q2", "2. Viertel", ln, ln)
        sec("h1End", "Halbzeit", None)
        sec("h2", "3. Viertel", 2 * ln, ln)
        sec("q4", "4. Viertel", 3 * ln, ln)
        sec("h2End", "Nach dem Spiel", None)
    else:
        sec("h1", "1. Halbzeit", 0, ln)
        sec("h1End", "Halbzeitpause", None)
        sec("h2", "2. Halbzeit", ln, ln)
        sec("h2End", "Nach dem Spiel", None)
    ab.sort(key=lambda x: x["start"])
    if ab:
        data["abschnitte"] = ab
    tags = []
    for e in st.get("events") or []:
        try:
            t = float(e.get("t"))
        except (TypeError, ValueError):
            continue
        tg = {"id": "hd%s" % e.get("id"), "zeit": round(t, 3), "typ": str(e.get("type") or "Szene")}
        sd = e.get("side")
        if sd in ("h", "a"):
            tg["team"] = "heim" if sd == "h" else "gast"
        if e.get("sc") and e.get("st"):
            tg["stand"] = str(e.get("st"))
        who = " / ".join(x for x in (str(e.get("p1") or "").strip(), str(e.get("p2") or "").strip()) if x)
        if who:
            tg["spieler"] = who
        if str(e.get("note") or "").strip():
            tg["text"] = str(e.get("note")).strip()
        tags.append(tg)
    tags.sort(key=lambda x: x["zeit"])
    data["tags"] = tags
    stem = safe_name("%s gegen %s%s" % (hn, gn, (" " + datum) if datum else "")) or "Spiel"
    return data, stem


def viewer_json(rec=""):
    data, stem = viewer_game(rec)
    if rec:
        data["video"] = stem + os.path.splitext(rec)[1].lower()
    return json.dumps(data, ensure_ascii=False, indent=2), stem


_AMF = {}
VJOBS = {}
VJOB_LOCK = threading.Lock()


def amf_ok(ff):
    if ff in _AMF:
        return _AMF[ff]
    ok = False
    try:
        r = run_quiet([ff, "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=256x144:d=0.2", "-c:v", "h264_amf", "-f", "null", "-"], 20)
        ok = r.returncode == 0
    except Exception:
        ok = False
    _AMF[ff] = ok
    return ok


def gpu_encoder(ff):
    if not ff:
        return ""
    if nvenc_ok(ff):
        return "h264_nvenc"
    if amf_ok(ff):
        return "h264_amf"
    return ""


def viewer_dir():
    """Ordner viewer neben start.py: alles darin kommt in das Komplettpaket (Viewer Programm, Anleitung ...)."""
    d = os.path.join(BASE, "viewer")
    try:
        os.makedirs(d, exist_ok=True)
        hint = os.path.join(d, "_Hinweis.txt")
        if not os.path.exists(hint):
            with open(hint, "w", encoding="utf-8") as fh:
                fh.write("In diesem Ordner liegen die Dateien, die in jedes Viewer Komplettpaket kommen\n"
                         "(zum Beispiel Highlight-Desk-Viewer-Portable-x.x.x.exe und die Anleitung als PDF).\n"
                         "Du kannst Dateien jederzeit von Hand austauschen, hinzufuegen oder loeschen.\n"
                         "Dateien, deren Name mit _ oder ~ oder . beginnt, werden nicht mit eingepackt (wie diese hier).\n"
                         "Alternativ geht es im Tagger unter Einstellungen > System > Spiel fuer den Viewer.\n")
    except OSError:
        pass
    return d


def viewer_files():
    d = viewer_dir()
    out = []
    try:
        for n in sorted(os.listdir(d), key=lambda x: x.lower()):
            p = os.path.join(d, n)
            if os.path.isfile(p) and not n.startswith(("_", "~", ".")):
                out.append((n, os.path.getsize(p)))
    except OSError:
        pass
    return out


NUTZUNG_VORLAGE = 'NUTZUNGSHINWEIS ZU DIESEN AUFNAHMEN\nsilasgrbwsk.fotografie\n\nSpiel:   {SPIEL}\nDatum:   {DATUM}\nFür:     {FUER}\n\n\n1. ZWECK\nDie Aufnahmen sind ausschließlich für die interne Spielanalyse und die\nTrainingsarbeit der empfangenden Mannschaft bestimmt.\nErlaubt: Ansehen im Trainerteam, Zeigen in der Mannschaftsbesprechung sowie\nZuschneiden und Markieren von Szenen für die interne Analyse.\n\n2. KEINE WEITERGABE, KEINE VERÖFFENTLICHUNG\nEine Weitergabe an Dritte oder eine Veröffentlichung ist nur nach vorheriger\nAbsprache mit Silas Grabowski erlaubt. Das gilt insbesondere für Instagram,\nFacebook, TikTok, YouTube, WhatsApp-Status und Gruppen außerhalb des\nTrainerteams sowie für Vereinswebseiten. Das gilt auch für einzelne Clips,\nAusschnitte, Screenshots und Standbilder.\n\n3. PERSÖNLICHKEITSRECHTE\nAuf den Aufnahmen sind Spieler beider Mannschaften, Schiedsrichter und\ngegebenenfalls Zuschauer erkennbar. Bitte deren Persönlichkeitsrechte\nrespektieren. Die Clips dürfen nicht genutzt werden, um einzelne Personen\nbloßzustellen oder herabzusetzen.\n\n4. URHEBERRECHT UND NUTZUNGSRECHT\nAlle Rechte an Aufnahmen und Schnitt liegen bei Silas Grabowski\n(silasgrbwsk.fotografie). Der Empfänger erhält ein einfaches, nicht\nübertragbares Nutzungsrecht, das auf den oben genannten Zweck beschränkt ist.\n\n5. AUFBEWAHRUNG UND LÖSCHUNG\nBitte die Dateien geschützt speichern (keine öffentlich freigegebenen Ordner\noder Links) und den Zugriff auf das Trainerteam beschränken. Die Dateien sind\nspätestens zum Ende der laufenden Saison zu löschen.\nMöchte eine abgebildete Person nicht in den Aufnahmen erscheinen, bitte kurz\nBescheid geben. Die betroffenen Szenen werden dann entfernt.\n\n6. KONTAKT\nSilas Grabowski · silasgrbwsk.fotografie\nAlthusiusstraße 2B, 26723 Emden\ninfo@silasgrbwskfotografie.de · +49 170 8180514\n\nStand: 10/2026\n'


def viewer_notice(data, wer):
    """Nutzungshinweis fuer das Komplettpaket. Vorlage: viewer/_Nutzungshinweis-Vorlage.txt (von Hand aenderbar). wer: h, a oder none."""
    if wer == "none":
        return None
    d = viewer_dir()
    vp = os.path.join(d, "_Nutzungshinweis-Vorlage.txt")
    try:
        if not os.path.exists(vp):
            with open(vp, "w", encoding="utf-8") as fh:
                fh.write(NUTZUNG_VORLAGE)
        with open(vp, "r", encoding="utf-8-sig") as fh:
            t = fh.read()
    except OSError:
        t = NUTZUNG_VORLAGE
    hn = str((data.get("heim") or {}).get("name") or "Heim")
    gn = str((data.get("gast") or {}).get("name") or "Gast")
    dt = str(data.get("datum") or "")
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", dt)
    if m:
        dt = "%s.%s.%s" % (m.group(3), m.group(2), m.group(1))
    fuer = "Trainerteam " + (gn if wer == "a" else hn)
    t = t.replace("{SPIEL}", "%s gegen %s" % (hn, gn)).replace("{DATUM}", dt).replace("{FUER}", fuer)
    return t.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig")


SOCIAL_VORLAGE = 'NUTZUNGSBEDINGUNGEN FÜR HIGHLIGHT-CLIPS UND REELS\nsilasgrbwsk.fotografie · Social Media freigegeben\n\nSpiel:   {SPIEL}\nDatum:   {DATUM}\nFür:     {FUER}\n\n\n1. FREIGABE FÜR SOCIAL MEDIA\nDie Highlight-Clips und Reels in diesem Paket dürfen veröffentlicht werden:\n  ✓ auf den Social-Media-Kanälen des Vereins (z. B. Instagram, Facebook,\n    TikTok, YouTube, WhatsApp-Kanal)\n  ✓ auf der Vereinswebseite und in vereinseigenen Medien wie Newsletter\n    oder Stadionheft\n  ✓ von Spielern der eigenen Mannschaft in ihren privaten Profilen, auch als\n    Repost oder Story\nVollständige Spielaufnahmen gehören nicht zur Freigabe und bleiben für die\ninterne Nutzung.\n\n2. NAMENSNENNUNG\nBei jeder Veröffentlichung bitte Silas Grabowski nennen, am besten in der\nCaption und zusätzlich als Markierung im Beitrag:\n\n    🎥 @silasgrbwsk.fotografie\n\n3. BEARBEITUNG\nErlaubt:\n  ✓ Zuschneiden, Kürzen und Anpassen an das Format der Plattform\n  ✓ Text, Untertitel, Ergebnis, Vereinslogo und Sticker ergänzen\n  ✓ Musik aus der lizenzierten Bibliothek der jeweiligen Plattform hinzufügen\nNicht erlaubt:\n  ✕ Wasserzeichen oder Logo von silasgrbwsk.fotografie entfernen oder abdecken\n  ✕ Bearbeitungen, die das Geschehen verfälschen oder Personen herabsetzen\n\n4. NUR NACH ABSPRACHE\n  ✕ Nutzung für Sponsoren, Werbung oder bezahlte Anzeigen\n  ✕ Weitergabe an Dritte, z. B. Presse, Verband, andere Vereine oder\n    Medienportale\n  ✕ Verkauf oder sonstige kommerzielle Verwertung\n\n5. PERSÖNLICHKEITSRECHTE\nMit der Veröffentlichung ist der Verein für den jeweiligen Beitrag\nverantwortlich. Bitte sicherstellen, dass die eigenen Spieler mit der\nVeröffentlichung einverstanden sind, bei Minderjährigen deren\nErziehungsberechtigte.\nAuch Gegenspieler, Schiedsrichter und Zuschauer sind erkennbar. Keine\nabwertenden Captions oder Kommentare, kein Vorführen von Fehlern einzelner\nPersonen. Widerspricht eine abgebildete Person der Veröffentlichung, bitte den\nBeitrag zeitnah entfernen oder anpassen und kurz Bescheid geben.\n\n6. URHEBERRECHT UND NUTZUNGSRECHT\nAlle Rechte an Aufnahmen und Schnitt liegen bei Silas Grabowski\n(silasgrbwsk.fotografie). Der Verein erhält ein einfaches, nicht übertragbares\nund zeitlich unbegrenztes Nutzungsrecht für die oben genannten Zwecke. Bereits\nveröffentlichte Beiträge dürfen dauerhaft online bleiben.\n\n7. EIGENE NUTZUNG DURCH SILAS GRABOWSKI\nSilas Grabowski darf die Clips weiterhin selbst nutzen, insbesondere auf\neigenen Kanälen (@silasgrbwsk.fotografie), als Referenz und im Portfolio. Eine\nMarkierung des Vereins in solchen Beiträgen ist möglich.\n\n8. KONTAKT\nSilas Grabowski · silasgrbwsk.fotografie\nAlthusiusstraße 2B, 26723 Emden\ninfo@silasgrbwskfotografie.de · +49 170 8180514\n\nStand: 10/2026\n'


def club_short(name):
    """Vereinsname ohne Mannschaftszusatz (II, 2, U19 ...)."""
    n = re.sub(r"\s+(I{1,3}|IV|V|VI{0,3}|\d+\.?|U\d{2})$", "", str(name or "").strip())
    return n or str(name or "")


def terms_info():
    data, _stem = viewer_game("")
    return {"heim": str((data.get("heim") or {}).get("name") or ""), "gast": str((data.get("gast") or {}).get("name") or ""),
            "datum": str(data.get("datum") or "")}


def terms_social(fuer=""):
    """Nutzungsbedingungen fuer Social Media (Clips und Reels). Vorlage: viewer/_Nutzungsbedingungen-Social-Media-Vorlage.txt."""
    d = viewer_dir()
    vp = os.path.join(d, "_Nutzungsbedingungen-Social-Media-Vorlage.txt")
    try:
        if not os.path.exists(vp):
            with open(vp, "w", encoding="utf-8") as fh:
                fh.write(SOCIAL_VORLAGE)
        with open(vp, "r", encoding="utf-8-sig") as fh:
            t = fh.read()
    except OSError:
        t = SOCIAL_VORLAGE
    inf = terms_info()
    dt = inf["datum"]
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", dt)
    if m:
        dt = "%s.%s.%s" % (m.group(3), m.group(2), m.group(1))
    fuer = (fuer or "").strip() or club_short(inf["heim"])
    t = t.replace("{SPIEL}", "%s gegen %s" % (inf["heim"] or "Heim", inf["gast"] or "Gast")).replace("{DATUM}", dt).replace("{FUER}", fuer)
    return t.replace("\r\n", "\n").replace("\n", "\r\n")


def viewer_tmp_dir():
    return os.path.join(record_dir_path(), "_viewer")


def viewer_cleanup(max_age=3600):
    d = viewer_tmp_dir()
    try:
        for n in os.listdir(d):
            fp = os.path.join(d, n)
            if time.time() - os.path.getmtime(fp) > max_age:
                os.remove(fp)
    except OSError:
        pass


def viewer_job_run(jid, src, dst, quality, use_gpu):
    import subprocess
    job = VJOBS[jid]
    ff = find_ffmpeg()
    dur = 0.0
    fp = os.path.join(os.path.dirname(ff), "ffprobe.exe" if os.name == "nt" else "ffprobe")
    if not os.path.isfile(fp):
        fp = shutil.which("ffprobe") or ""
    if fp:
        try:
            r = run_quiet([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], 60)
            dur = float((r.stdout or b"0").decode().strip() or 0)
        except Exception:
            dur = 0.0
    h = 720 if quality == "klein" else 1080
    vf = "scale=-2:'min(%d,ih)'" % h
    enc = gpu_encoder(ff) if use_gpu else ""
    crf = "27" if quality == "klein" else "24"

    def build(encoder, hwdec):
        cmd = [ff, "-y", "-nostdin", "-v", "error", "-progress", "pipe:1"]
        if hwdec:
            cmd += ["-hwaccel", "auto"]  # Dekodieren auf der Grafikkarte, sonst bleibt der Prozessor trotz GPU Kodierung voll
        cmd += ["-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-r", "30"]
        if encoder == "h264_nvenc":
            cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "28" if quality == "klein" else "26", "-b:v", "0"]
        elif encoder == "h264_amf":
            cmd += ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "26", "-qp_p", "28"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", crf]
        cmd += ["-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst]
        return cmd

    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000
    # Versuche: Grafikkarte mit GPU Dekodierung, Grafikkarte mit CPU Dekodierung, nur Prozessor
    attempts = []
    if enc:
        attempts += [(enc, True, enc + " + GPU Dekodierung"), (enc, False, enc)]
    attempts.append(("", False, "libx264 (Prozessor)" if not use_gpu else "libx264 (Prozessor, Grafikkarte nicht nutzbar)"))
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        rc, err = 1, ""
        for encoder, hwdec, label in attempts:
            job["pct"] = 0
            pr = subprocess.Popen(build(encoder, hwdec), **kw)
            job["pid"] = pr.pid
            job["enc"] = label
            for raw in pr.stdout:
                line = raw.decode("utf-8", "replace").strip()
                if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                    try:
                        sec = int(line.split("=", 1)[1]) / 1000000.0
                        if dur > 0:
                            job["pct"] = max(0, min(99, int(sec * 100 / dur)))
                    except ValueError:
                        pass
                if job.get("cancel"):
                    pr.kill()
                    break
            err = (pr.stderr.read() or b"").decode("utf-8", "replace")[-300:]
            pr.wait()
            rc = pr.returncode
            if job.get("cancel") or (rc == 0 and os.path.isfile(dst)):
                break
        if job.get("cancel"):
            job.update(state="error", msg="Abgebrochen.")
        elif rc != 0 or not os.path.isfile(dst):
            job.update(state="error", msg="ffmpeg Fehler: " + err)
        else:
            job.update(state="done", pct=100, size=os.path.getsize(dst), file=dst)
    except Exception as e:
        job.update(state="error", msg="Fehler: %s" % e)
    if job.get("state") == "error":
        try:
            if os.path.isfile(dst):
                os.remove(dst)
        except OSError:
            pass


def viewer_job_start(rec, quality, use_gpu, src=""):
    ff = find_ffmpeg()
    if not ff:
        return None, "ffmpeg fehlt. Bitte ffmpeg.exe in den Programmordner legen (das Setup kann es installieren)."
    src = src or os.path.join(record_dir_path(), os.path.basename(rec or ""))
    if not os.path.isfile(src):
        return None, "Aufnahme nicht gefunden."
    with VJOB_LOCK:
        if any(j.get("state") == "run" for j in VJOBS.values()):
            return None, "Es wird gerade schon ein Paket berechnet."
        viewer_cleanup(0 if False else 3600)
        jid = secrets.token_hex(6)
        VJOBS[jid] = {"state": "run", "pct": 0, "msg": "", "rec": os.path.basename(src)}
    dst = os.path.join(viewer_tmp_dir(), jid + ".mp4")
    threading.Thread(target=viewer_job_run, args=(jid, src, dst, quality, use_gpu), daemon=True).start()
    return jid, ""


def viewer_pack(out, stem, body_b, vid_path, vid_ext, wer):
    """Schreibt das Komplettpaket: Viewer Dateien, Nutzungshinweis und darin die ZIP mit dem Spiel."""
    import zipfile
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
        vd = viewer_dir()
        for fn, _sz in viewer_files():
            zf.write(os.path.join(vd, fn), fn)
        nt = viewer_notice(json.loads(body_b.decode("utf-8")), wer)
        if nt:
            zf.writestr("NUTZUNGSHINWEIS.txt", nt)
        zi = zipfile.ZipInfo(stem + " Viewer-Paket.zip", time.localtime()[:6])
        zi.compress_type = zipfile.ZIP_STORED
        with zf.open(zi, "w", force_zip64=True) as inner_fp:
            with zipfile.ZipFile(inner_fp, "w", zipfile.ZIP_STORED, allowZip64=True) as iz:
                iz.writestr(stem + "/" + stem + ".hdspiel", body_b)
                iz.write(vid_path, stem + "/" + stem + vid_ext)


# ----------------------------------------------------------------------------
# Spiel abschliessen: Aufnahme stoppen, Stand sichern, alles in einen Ordner, auf Wunsch Viewer Paket
# ----------------------------------------------------------------------------
FINISH = {"state": "idle", "step": "", "pct": 0, "msg": "", "folder": "", "notes": []}
FINISH_LOCK = threading.Lock()


def finish_recs(recording_ms):
    """Aufnahmen der letzten 18 Stunden. sel = gehoert vermutlich zu diesem Spiel. Die laufende Datei fehlt, sie kommt von selbst dazu."""
    try:
        tm = json.loads(STATE_TEXT or "{}").get("teams") or {}
    except ValueError:
        tm = {}
    pair = "%s gegen %s" % tuple(safe_name((tm.get(k) or {}).get("name")) for k in ("h", "a"))
    now, out = time.time(), []
    for r in list_recordings():
        if now - r["mtime"] > 18 * 3600:
            continue
        if recording_ms is not None:
            try:
                if os.path.getctime(os.path.join(record_dir_path(), r["name"])) >= now - recording_ms / 1000.0 - 5:
                    continue
            except OSError:
                continue
        out.append(dict(r, sel=len(pair) > 9 and pair in r["name"]))
    if recording_ms is None and out and not any(r["sel"] for r in out) and now - out[0]["mtime"] < 6 * 3600:
        out[0]["sel"] = True
    return out


def finish_replays(st):
    """Replay Clips dieses Spiels: zu einer Markierung gehoerend oder seit der ersten Markierung neu im Ordner."""
    ev = [e for e in st.get("events") or [] if isinstance(e, dict)]
    uids = {"e%s-%s" % (e.get("id"), e.get("wall") or "") for e in ev}
    walls = [e["wall"] for e in ev if isinstance(e.get("wall"), (int, float))]
    out = []
    for uid, v in list((OBS.replay_map() if OBS is not None else {}).items()):
        p = v.get("path", "")
        try:
            if uid in uids or (walls and uid.startswith("f") and os.path.getmtime(p) * 1000 >= min(walls)):
                if os.path.isfile(p):
                    out.append(p)
        except OSError:
            pass
    return out


def finish_info():
    snap = OBS.status if OBS is not None and OBS.connected else {}
    rec = bool(snap.get("recording"))
    ff = find_ffmpeg()
    try:
        st = json.loads(STATE_TEXT or "{}")
    except ValueError:
        st = {}
    return {"ok": True, "job": FINISH, "obs": bool(OBS is not None and OBS.connected), "recording": rec, "streaming": bool(snap.get("streaming")),
            "recs": finish_recs(snap.get("durationMs") or 0 if rec else None), "replays": len(finish_replays(st)), "events": len(st.get("events") or []),
            "ended": st.get("h2End") is not None, "ffmpeg": bool(ff), "folder": record_dir_path()}


def finish_put(src, dst):
    """Datei in den Spielordner. Auf demselben Laufwerk als zweiter Eintrag derselben Datei (sofort da, kein doppelter Platz), sonst Kopie."""
    if os.path.exists(dst) and os.path.samefile(src, dst):
        return
    tmp = dst + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        os.link(src, tmp)
    except OSError:
        shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def finish_run(recs, quality, wer):
    def step(t):
        FINISH.update(step=t, pct=0)
    tmp = jid = None
    try:
        step("Spielstand wird gesichert")
        with STATE_LOCK:
            text = STATE_TEXT or "{}"
            make_backup(text, "spielende")
        paths = [os.path.join(record_dir_path(), r["name"]) for r in finish_recs(None) if r["name"] in recs]
        if OBS is not None and OBS.connected and OBS.status.get("recording"):
            step("Aufnahme wird gestoppt")
            OBS.last_record = ""
            OBS.record("stop")
            for _ in range(60):
                if not OBS.status.get("recording"):
                    break
                time.sleep(1)
                OBS.refresh_status()
            else:
                raise RuntimeError("OBS hat die Aufnahme nicht beendet. Bitte in OBS stoppen und nochmal versuchen.")
            lr = OBS.last_record
            if lr and os.path.isfile(lr):
                size = -1
                while size != os.path.getsize(lr):  # OBS schreibt die Datei noch fertig
                    size = os.path.getsize(lr)
                    time.sleep(2)
                if os.path.normcase(lr) not in [os.path.normcase(p) for p in paths]:
                    paths.append(lr)
            else:
                FINISH["notes"].append("Die gerade gestoppte Aufnahme wurde nicht gefunden. Bitte von Hand in den Ordner legen.")
        main_rec = max(paths, key=os.path.getsize) if paths else ""
        data, stem = viewer_game(os.path.basename(main_rec))
        if not data.get("datum"):
            data["datum"] = time.strftime("%Y-%m-%d")
            stem = safe_name(data["titel"] + " " + data["datum"])
        if main_rec:
            data["video"] = stem + (os.path.splitext(main_rec)[1].lower() if quality in ("", "orig") else ".mp4")
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        folder = os.path.join(record_dir_path(), safe_name(data["datum"] + " " + data["titel"]))
        os.makedirs(folder, exist_ok=True)
        FINISH["folder"] = folder
        with open(os.path.join(folder, "Spielstand.json"), "w", encoding="utf-8") as f:
            f.write(text)
        with open(os.path.join(folder, stem + ".hdspiel"), "wb") as f:
            f.write(body)
        for i, p in enumerate(paths):
            step("Aufnahme %d von %d kommt in den Ordner" % (i + 1, len(paths)))
            finish_put(p, os.path.join(folder, os.path.basename(p)))
        clips = finish_replays(json.loads(text))
        if clips:
            step("%d Replays kommen in den Ordner" % len(clips))
            os.makedirs(os.path.join(folder, "Replays"), exist_ok=True)
            for p in clips:
                finish_put(p, os.path.join(folder, "Replays", os.path.basename(p)))
        if not paths:
            FINISH["notes"].append("Keine Aufnahme dabei." + (" Deshalb gibt es auch kein Viewer Paket." if quality else ""))
        elif quality:
            vid = main_rec
            if quality != "orig":
                step("Video für das Viewer Paket wird umgerechnet")
                jid, err = viewer_job_start("", quality, True, src=main_rec)
                if not jid:
                    raise RuntimeError(err)
                jb = VJOBS[jid]
                while jb["state"] == "run":
                    if FINISH.get("cancel"):
                        jb["cancel"] = True
                    FINISH["pct"] = jb.get("pct", 0)
                    time.sleep(0.5)
                if jb["state"] != "done":
                    raise RuntimeError(jb.get("msg") or "Umrechnen fehlgeschlagen.")
                vid = jb["file"]
            step("Viewer Paket wird gepackt")
            out = os.path.join(folder, stem + " Viewer und Spiel.zip")
            tmp = out + ".tmp"
            with open(tmp, "wb") as f:
                viewer_pack(f, stem, body, vid, os.path.splitext(vid)[1].lower(), wer)
            os.replace(tmp, out)
            if not any(n.lower().endswith(".exe") for n, _ in viewer_files()):
                FINISH["notes"].append("Im Paket fehlt das Viewer Programm. Hinzufügen unter Einstellungen, System, Spiel für den Viewer.")
        FINISH.update(state="done", step="", pct=100)
    except Exception as e:  # noqa: BLE001
        FINISH.update(state="error", msg="%s" % e)
        print("Spiel abschliessen: %s" % e)
    finally:
        for x in (tmp, VJOBS.pop(jid, {}).get("file") if jid else None):
            try:
                if x and os.path.isfile(x):
                    os.remove(x)
            except OSError:
                pass


def finish_start(d):
    quality = d.get("quality") if d.get("quality") in ("mittel", "klein", "orig") else ""
    wer = d.get("for") if d.get("for") in ("h", "a", "none") else "h"
    with FINISH_LOCK:
        if FINISH["state"] == "run":
            return False, "Läuft schon."
        FINISH.clear()
        FINISH.update(state="run", step="", pct=0, msg="", folder="", notes=[])
    threading.Thread(target=finish_run, args=({str(x) for x in d.get("recs") or []}, quality, wer), daemon=True).start()
    return True, ""


# ----------------------------------------------------------------------------
# Export und Import: Vereine, Kader, Farben, Logos, Sponsoren, Szenen und Vorlagen als eine Datei (.hdexport)
# ----------------------------------------------------------------------------
TRANSFER_DIR = os.path.join(DATA_DIR, "export-sicherungen")
TRANSFER_FILES = (("vereine.json", CLUBS_PATH), ("sponsoren.json", SPONSOR_PATH), ("vorbereitung.json", PREP_PATH), ("kommentar.json", KOM_PATH))
TRANSFER_NAME = re.compile(r"^data/(club-[a-z0-9]{1,16}\.png|sponsor-[a-z0-9]{1,16}\.(png|jpg|webp)|vereine\.json|sponsoren\.json|vorbereitung\.json|kommentar\.json)$|^vorlagen/[A-Za-z0-9_.\- ]{1,120}\.txt$|^config\.json$")


def transfer_build(with_settings=False):
    import zipfile
    buf = io.BytesIO()
    counts = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for nm, p in TRANSFER_FILES:
            if os.path.exists(p):
                zf.write(p, "data/" + nm)
        try:
            for n in sorted(os.listdir(DATA_DIR)):
                if re.match(r"^(club-[a-z0-9]{1,16}\.png|sponsor-[a-z0-9]{1,16}\.(png|jpg|webp))$", n):
                    zf.write(os.path.join(DATA_DIR, n), "data/" + n)
        except OSError:
            pass
        try:
            vd = viewer_dir()
            for n in sorted(os.listdir(vd)):
                if n.lower().endswith(".txt") and n.startswith("_") and "vorlage" in n.lower():
                    zf.write(os.path.join(vd, n), "vorlagen/" + n)
        except OSError:
            pass
        if with_settings and os.path.exists(CONFIG_PATH):
            zf.write(CONFIG_PATH, "config.json")
        cl = clubs_load()
        sp = sponsor_load()
        counts = {"clubs": len(cl["clubs"]), "teams": sum(len(c.get("teams") or []) for c in cl["clubs"]),
                  "players": sum(len(t.get("players") or []) for c in cl["clubs"] for t in (c.get("teams") or [])),
                  "sponsors": len(sp["sponsors"]), "scenes": len(sp["scenes"]), "settings": bool(with_settings)}
        man = {"app": "Highlight Desk", "kind": "export", "version": VERSION, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "counts": counts}
        zf.writestr("manifest.json", json.dumps(man, ensure_ascii=False, indent=1))
    return buf.getvalue()


def transfer_read(b64):
    """Liest eine Export Datei und prueft sie. Gibt (zip, manifest, Fehler) zurueck."""
    import zipfile
    try:
        raw = base64.b64decode(str(b64).split(",", 1)[-1])
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except Exception:  # noqa: BLE001
        return None, None, "Das ist keine gueltige Export Datei."
    total = 0
    for zi in zf.infolist():
        total += zi.file_size
        if zi.filename != "manifest.json" and not TRANSFER_NAME.match(zi.filename):
            return None, None, "Die Datei enthaelt Unerwartetes (%s)." % zi.filename[:40]
    if total > 120 * 1024 * 1024:
        return None, None, "Die Datei ist zu gross."
    try:
        man = json.loads(zf.read("manifest.json").decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None, None, "Das ist keine Highlight Desk Export Datei."
    if not isinstance(man, dict) or man.get("app") != "Highlight Desk":
        return None, None, "Das ist keine Highlight Desk Export Datei."
    return zf, man, ""


def _zj(zf, name):
    try:
        d = json.loads(zf.read(name).decode("utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:  # noqa: BLE001
        return None


def transfer_inspect(b64):
    zf, man, err = transfer_read(b64)
    if err:
        return {"ok": False, "error": err}
    names = zf.namelist()
    cl = _zj(zf, "data/vereine.json") or {}
    sp = _zj(zf, "data/sponsoren.json") or {}
    clubs = clubs_clean(cl) if cl else []
    return {"ok": True, "version": man.get("version"), "created": man.get("created"),
            "clubs": len(clubs), "teams": sum(len(c["teams"]) for c in clubs), "players": sum(len(t["players"]) for c in clubs for t in c["teams"]),
            "clubLogos": len([n for n in names if n.startswith("data/club-")]),
            "sponsors": len(sp.get("sponsors") or []), "scenes": len(sp.get("scenes") or []),
            "prep": "data/vorbereitung.json" in names, "notes": "data/kommentar.json" in names,
            "templates": len([n for n in names if n.startswith("vorlagen/")]), "settings": "config.json" in names}


def transfer_snapshot():
    """Sichert den aktuellen Stand vor einem Import (die letzten 5 bleiben)."""
    try:
        os.makedirs(TRANSFER_DIR, exist_ok=True)
        nm = os.path.join(TRANSFER_DIR, "vor-import-%s.hdexport" % time.strftime("%Y%m%d-%H%M%S"))
        with open(nm, "wb") as fh:
            fh.write(transfer_build(True))
        old = sorted(n for n in os.listdir(TRANSFER_DIR) if n.startswith("vor-import-"))
        for n in old[:-5]:
            os.remove(os.path.join(TRANSFER_DIR, n))
    except OSError:
        pass


def transfer_import(b64, mode="merge", settings=False):
    zf, man, err = transfer_read(b64)
    if err:
        return {"ok": False, "error": err}
    transfer_snapshot()
    replace = mode == "replace"
    names = set(zf.namelist())
    res = {"clubs": 0, "sponsors": 0, "scenes": 0, "templates": 0}
    os.makedirs(DATA_DIR, exist_ok=True)
    # Vereine
    cj = _zj(zf, "data/vereine.json")
    if cj is not None:
        new = clubs_clean(cj)
        cur = clubs_load()
        if replace:
            merged = new
        else:
            ids = {c["id"] for c in new}
            merged = [c for c in cur["clubs"] if c["id"] not in ids] + new
        for c in merged:
            c.pop("hasLogo", None)
        active = cj.get("active") if (replace and isinstance(cj.get("active"), dict)) else cur.get("active", {})
        clubs_save({"clubs": merged, "active": active})
        for c in new:
            n = "data/club-%s.png" % c["id"]
            if n in names:
                raw = zf.read(n)
                if raw.startswith(b"\x89PNG") and len(raw) < 5 * 1024 * 1024:
                    with open(club_logo_path(c["id"]), "wb") as fh:
                        fh.write(raw)
        res["clubs"] = len(new)
    # Sponsoren und Szenen
    sj = _zj(zf, "data/sponsoren.json")
    if sj is not None:
        with SPONSOR_LOCK:
            cur = sponsor_load()
            new = []
            for x in (sj.get("sponsors") or [])[:200]:
                if not isinstance(x, dict):
                    continue
                c = sponsor_clean(x, None)
                c["fixed"] = bool(x.get("fixed"))
                for ext in ("png", "jpg", "webp"):
                    n = "data/sponsor-%s.%s" % (c["id"], ext)
                    if n in names:
                        raw = zf.read(n)
                        if len(raw) < 3 * 1024 * 1024:
                            with open(sponsor_logo_path(c["id"], ext), "wb") as fh:
                                fh.write(raw)
                            c["logo"] = ext
                            c["logoV"] = now_ms()
                        break
                new.append(c)
            ids = {c["id"] for c in new}
            sponsors = new if replace else [c for c in cur["sponsors"] if c["id"] not in ids] + new
            stats = dict(sj.get("stats") or {}) if replace else dict(cur["stats"])
            if not replace:
                for k, v in (sj.get("stats") or {}).items():
                    stats.setdefault(k, v)
            doc = {"sponsors": sponsors, "stats": stats, "scenes": [] if replace else cur["scenes"], "settings": cur["settings"]}
            _sponsor_write(doc)
            nsc = []
            sids = {c["id"] for c in sponsors}
            for x in (sj.get("scenes") or [])[:100]:
                if isinstance(x, dict):
                    c = scene_clean(x, None)
                    c["steps"] = [t for t in c["steps"] if t["sid"] in sids]
                    nsc.append(c)
            sc_ids = {c["id"] for c in nsc}
            doc["scenes"] = nsc if replace else [c for c in cur["scenes"] if c["id"] not in sc_ids] + nsc
            _sponsor_write(doc)
        if replace and isinstance(sj.get("settings"), dict):
            sponsor_settings_save(sj["settings"])
        res["sponsors"] = len(new)
        res["scenes"] = len(nsc)
    # Vorbereitung, Notizen
    for nm, p in (("data/vorbereitung.json", PREP_PATH), ("data/kommentar.json", KOM_PATH)):
        if nm in names and _zj(zf, nm) is not None:
            with open(p, "wb") as fh:
                fh.write(zf.read(nm))
    # Vorlagen
    vd = viewer_dir()
    for n in names:
        if n.startswith("vorlagen/"):
            with open(os.path.join(vd, os.path.basename(n)), "wb") as fh:
                fh.write(zf.read(n))
            res["templates"] += 1
    # Einstellungen (nur auf Wunsch)
    if settings and "config.json" in names and _zj(zf, "config.json") is not None:
        try:
            if os.path.exists(CONFIG_PATH):
                shutil.copyfile(CONFIG_PATH, CONFIG_PATH + ".vor-import")
            with open(CONFIG_PATH, "wb") as fh:
                fh.write(zf.read("config.json"))
            res["settings"] = True
        except OSError:
            pass
    return {"ok": True, "result": res}


# ----------------------------------------------------------------------------
# Technik Monitor: Upload Bitrate, verlorene Frames, CPU/GPU, Speicher und Vorwarnungen vor einem Streamabbruch
# ----------------------------------------------------------------------------
TECH_PATH = os.path.join(DATA_DIR, "technik.json")
TECH_DEFAULTS = {"targetKbps": 0, "warn": True, "sound": True}
TECH = {"s": [], "cur": {}, "warns": [], "prevB": None, "prevT": None, "cnt": {}, "cpu": None, "gpu": {"t": 0, "v": None},
        "streamEnded": 0, "wasStreaming": False, "streamStart": 0}
TECH_LOCK = threading.Lock()


def tech_settings():
    d = dict(TECH_DEFAULTS)
    try:
        with open(TECH_PATH, encoding="utf-8") as f:
            x = json.load(f)
        if isinstance(x, dict):
            d["targetKbps"] = _sp_int(x.get("targetKbps"), 0, 100000, 0)
            d["warn"] = bool(x.get("warn", True))
            d["sound"] = bool(x.get("sound", True))
    except (OSError, ValueError):
        pass
    return d


def tech_settings_save(x):
    d = tech_settings()
    if "targetKbps" in x:
        d["targetKbps"] = _sp_int(x.get("targetKbps"), 0, 100000, 0)
    for k in ("warn", "sound"):
        if k in x:
            d[k] = bool(x[k])
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(TECH_PATH, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return d


def _sys_cpu():
    """Gesamt CPU Last in Prozent seit dem letzten Aufruf (Windows: GetSystemTimes, sonst /proc/stat)."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            i, k, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
            f = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime  # noqa: E731
            idle, tot = f(i), f(k) + f(u)
        else:
            with open("/proc/stat") as fh:
                p = [int(v) for v in fh.readline().split()[1:8]]
            idle, tot = p[3] + p[4], sum(p)
        prev = TECH["cpu"]
        TECH["cpu"] = (idle, tot)
        if prev and tot > prev[1]:
            return round(100.0 * (1 - (idle - prev[0]) / float(tot - prev[1])), 1)
    except Exception:  # noqa: BLE001
        pass
    return None


def _gpu_read():
    """Nvidia Grafikkarte ueber nvidia-smi (alle 4 Sekunden), sonst None."""
    g = TECH["gpu"]
    if time.time() - g["t"] < 4:
        return g["v"]
    g["t"] = time.time()
    try:
        r = run_quiet(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"], 3)
        if r.returncode == 0:
            p = [float(v) for v in r.stdout.decode("utf-8", "ignore").splitlines()[0].split(",")]
            g["v"] = {"load": p[0], "temp": p[1], "memUsed": p[2], "memTotal": p[3]}
        else:
            g["v"] = None
    except Exception:  # noqa: BLE001
        g["v"] = None
    return g["v"]


def _tech_level(v, warn, crit, low=False):
    if v is None:
        return "ok"
    if low:
        return "crit" if v < crit else "warn" if v < warn else "ok"
    return "crit" if v > crit else "warn" if v > warn else "ok"


def tech_sample():
    st = tech_settings()
    t = time.time()
    cur = {"t": now_ms(), "connected": False, "streaming": False}
    stream = {}
    ostat = {}
    o = OBS
    if o is not None and o.connected:
        try:
            a, r = o.request("GetStreamStatus")
            if a.get("result"):
                stream = r
            a, r = o.request("GetStats")
            if a.get("result"):
                ostat = r
            cur["connected"] = True
        except Exception:  # noqa: BLE001
            pass
    streaming = bool(stream.get("outputActive"))
    cur["streaming"] = streaming
    kbps = None
    if streaming:
        b = stream.get("outputBytes")
        if TECH["prevB"] is not None and TECH["prevT"] and b is not None and b >= TECH["prevB"] and t > TECH["prevT"]:
            kbps = (b - TECH["prevB"]) * 8 / 1000.0 / (t - TECH["prevT"])
        TECH["prevB"], TECH["prevT"] = b, t
        if not TECH["wasStreaming"]:
            TECH["streamStart"] = t
    else:
        TECH["prevB"] = TECH["prevT"] = None
        if TECH["wasStreaming"]:
            TECH["streamEnded"] = t
    TECH["wasStreaming"] = streaming
    cur["kbps"] = round(kbps, 0) if kbps is not None else None
    cur["cong"] = round(float(stream.get("outputCongestion") or 0), 2) if streaming else None
    cur["skipped"] = int(stream.get("outputSkippedFrames") or 0) + int(ostat.get("outputSkippedFrames") or 0)
    cur["total"] = int(stream.get("outputTotalFrames") or 0) + int(ostat.get("outputTotalFrames") or 0)
    cur["rskip"] = int(ostat.get("renderSkippedFrames") or 0)
    cur["rtotal"] = int(ostat.get("renderTotalFrames") or 0)
    cur["obsCpu"] = round(float(ostat["cpuUsage"]), 1) if ostat.get("cpuUsage") is not None else None
    cur["fps"] = round(float(ostat["activeFps"]), 1) if ostat.get("activeFps") is not None else None
    cur["cpu"] = _sys_cpu()
    g = _gpu_read()
    cur["gpu"] = g["load"] if g else None
    cur["gpuTemp"] = g["temp"] if g else None
    try:
        h = health_info(None)
        cur["free"] = h["freeGb"]
        cur["drive"] = h.get("drive", "")
    except Exception:  # noqa: BLE001
        cur["free"] = None
    with TECH_LOCK:
        S = TECH["s"]
        S.append(cur)
        del S[:-900]
        # Verlorene Frames der letzten ca. 30 Sekunden in Prozent
        old = next((x for x in S if cur["t"] - x["t"] <= 30000), S[0])
        dt_ = max(0, cur["total"] - old["total"]) if streaming else 0
        ds_ = max(0, cur["skipped"] - old["skipped"]) if streaming else 0
        drt = max(0, cur["rtotal"] - old["rtotal"]) if streaming else 0
        drs = max(0, cur["rskip"] - old["rskip"]) if streaming else 0
        cur["drop"] = round(max(100.0 * ds_ / dt_ if dt_ else 0, 100.0 * drs / drt if drt else 0), 2) if streaming else None
        # Referenz Bitrate: eingestelltes Ziel oder das, was in den letzten 3 Minuten erreicht wurde
        base = float(st["targetKbps"] or 0)
        if not base and streaming and t - TECH["streamStart"] > 60:
            vals = sorted(x["kbps"] for x in S if x.get("kbps") and cur["t"] - x["t"] <= 180000)
            if len(vals) >= 20:
                base = vals[int(len(vals) * 0.9)]
        cur["base"] = round(base, 0) if base else None
        recent = [x["kbps"] for x in S[-5:] if x.get("kbps") is not None]
        avg = sum(recent) / len(recent) if recent else None
        cur["kbpsAvg"] = round(avg, 0) if avg is not None else None
        ratio = (avg / base) if (avg is not None and base) else None
        cur["lv"] = {
            "up": _tech_level(ratio, 0.8, 0.5, True) if streaming else "ok",
            "drop": _tech_level(cur["drop"], 1.0, 5.0),
            "cong": _tech_level(cur["cong"], 0.25, 0.6),
            "cpu": _tech_level(cur["cpu"], 85, 95),
            "gpu": _tech_level(cur["gpu"], 92, 98),
            "disk": _tech_level(cur["free"], 15, 5, True) if cur["free"] else "ok",
        }
        # Warnungen erst nach 3 Messungen in Folge (6 s), damit nichts flackert
        cnt = TECH["cnt"]
        wants = {}
        if streaming:
            if cur["lv"]["up"] != "ok" and avg is not None:
                wants["tech-up"] = (cur["lv"]["up"], "Upload bricht ein: nur noch %.1f Mbit/s (sonst %.1f). Der Stream kann abreissen." % (avg / 1000.0, base / 1000.0))
            if cur["lv"]["cong"] != "ok":
                wants["tech-cong"] = (cur["lv"]["cong"], "Netzwerk staut: OBS kann die Daten nicht schnell genug senden (%d%%)." % int(cur["cong"] * 100))
            if cur["lv"]["drop"] != "ok":
                wants["tech-drop"] = (cur["lv"]["drop"], "Frames gehen verloren: %.1f%% in den letzten 30 Sekunden." % cur["drop"])
        if cur["lv"]["cpu"] != "ok" and (streaming or cur["connected"]):
            wants["tech-cpu"] = ("warn", "CPU stark ausgelastet (%d%%). Bildruckeln und Frameverluste moeglich." % int(cur["cpu"]))
        if cur["lv"]["gpu"] == "crit":
            wants["tech-gpu"] = ("warn", "Grafikkarte am Limit (%d%%)." % int(cur["gpu"]))
        warns = []
        for k in ("tech-up", "tech-cong", "tech-drop", "tech-cpu", "tech-gpu"):
            if k in wants:
                cnt[k] = cnt.get(k, 0) + 1
                if cnt[k] >= 3:
                    warns.append({"key": k, "level": wants[k][0], "text": wants[k][1]})
            else:
                cnt[k] = 0
        if not streaming and TECH["streamEnded"] and t - TECH["streamEnded"] < 90 and cur["connected"]:
            warns.append({"key": "tech-end", "level": "warn", "text": "Der Stream ist beendet oder abgebrochen. In OBS pruefen und neu starten.", "actions": [{"label": "Technik öffnen", "href": "/technik"}]})
        TECH["warns"] = warns
        TECH["cur"] = cur
    return cur


def tech_loop():
    while True:
        time.sleep(2)
        try:
            tech_sample()
        except Exception:  # noqa: BLE001
            pass


def tech_public(short=False):
    with TECH_LOCK:
        S = list(TECH["s"][-300:])
        cur = dict(TECH["cur"])
        warns = list(TECH["warns"])
    d = {"now": now_ms(), "settings": tech_settings(), "cur": cur, "warns": warns}
    if not short:
        d["series"] = {k: [x.get(k) for x in S] for k in ("t", "kbps", "drop", "cong", "cpu", "gpu", "obsCpu", "fps")}
    return d


# ---------------------------------------------------------------- Kamera (Canon CCAPI): Status und Belichtung
CAM_PATH = os.path.join(DATA_DIR, "kamera.json")
CAM_KEYS = ("iso", "tv", "av", "wb")
CAM_PRESETS = ("sonne", "bewoelkt", "flutlicht")
CAM_FIND = {"battery": ("/devicestatus/batterylist", "/devicestatus/battery"), "storage": ("/devicestatus/storage",),
            "temp": ("/devicestatus/temperature",), "info": ("/deviceinformation",),
            "iso": ("/shooting/settings/iso",), "tv": ("/shooting/settings/tv",), "av": ("/shooting/settings/av",), "wb": ("/shooting/settings/wb",)}
CAM_TEMP = {"normal": "Normal", "warning": "Warnung", "frameratedown": "Bildrate reduziert", "disableliveview": "Live-Bild gesperrt",
            "disablerelease": "Auslösen gesperrt", "stillqualitydown": "Bildqualität reduziert", "restrictionmoviefunction": "Video eingeschränkt"}
CAM_LEVEL = {"full": 100, "high": 75, "half": 50, "quarter": 25, "low": 10}
CAM = {"ok": None, "err": "", "t": 0.0, "seen": False, "paths": {}, "model": "", "battery": None, "power": "",
       "freeGb": None, "card": False, "temp": "", "settings": {}}
CAM_LOCK = threading.Lock()
CAM_WAKE = threading.Event()


def cam_settings():
    d = {"enabled": False, "host": "", "presets": {}}
    try:
        with open(CAM_PATH, encoding="utf-8") as f:
            x = json.load(f)
        if isinstance(x, dict):
            d["enabled"] = bool(x.get("enabled"))
            d["host"] = str(x.get("host") or "")[:120]
            p = x.get("presets") or {}
            d["presets"] = {k: {kk: str(vv)[:40] for kk, vv in (p.get(k) or {}).items() if kk in CAM_KEYS} for k in CAM_PRESETS if isinstance(p.get(k), dict)}
    except (OSError, ValueError, AttributeError):
        pass
    return d


def _cam_write(d):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CAM_PATH, "w", encoding="utf-8") as f:
        json.dump(d, f)


def cam_settings_save(x):
    d = cam_settings()
    if "enabled" in x:
        d["enabled"] = bool(x["enabled"])
    if "host" in x:
        h = str(x.get("host") or "").strip()
        if h and not re.match(r"^(https?://)?[A-Za-z0-9.\-\[\]:]+/?$", h):
            return None, "Adresse ungueltig. Beispiel: 192.168.178.60 oder 192.168.178.60:8080"
        d["host"] = h.rstrip("/")
    _cam_write(d)
    with CAM_LOCK:
        CAM.update({"paths": {}, "ok": None, "err": "", "seen": False})
    CAM_WAKE.set()
    return d, ""


def _cam_base(host):
    h = host if host.startswith(("http://", "https://")) else "http://" + host
    u = urlparse(h)
    return h if u.port else h + ":8080"


def _cam_req(host, method, path, body=None, timeout=4):
    """Eine CCAPI Anfrage. Gibt (Status, JSON) zurueck, Status 0 = keine Verbindung."""
    import urllib.request
    import urllib.error
    data = json.dumps(body).encode("utf-8") if body is not None else None
    rq = urllib.request.Request(_cam_base(host) + path, data=data, method=method, headers={"Content-Type": "application/json"})
    ctx = None
    if rq.full_url.startswith("https://"):
        ctx = ssl.create_default_context()  # die Kamera hat ein selbst erstelltes Zertifikat
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(rq, timeout=timeout, context=ctx) as r:
            txt = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(txt) if txt.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8", "replace")).get("message", "")
        except Exception:  # noqa: BLE001
            msg = ""
        return e.code, {"message": msg or "HTTP %d" % e.code}
    except Exception as e:  # noqa: BLE001
        return 0, {"message": "Kamera nicht erreichbar (%s)" % (getattr(e, "reason", None) or e.__class__.__name__)}


def cam_discover(host):
    """Liest das Verzeichnis /ccapi und nimmt pro Funktion die neueste Version, die die Kamera anbietet."""
    code, idx = _cam_req(host, "GET", "/ccapi")
    if code != 200 or not isinstance(idx, dict):
        return None, idx.get("message") if isinstance(idx, dict) else "Keine Antwort"
    found = {}
    for ver in sorted(idx.keys()):
        for api in idx.get(ver) or []:
            p = urlparse(str((api or {}).get("path") or "")).path
            for key, ends in CAM_FIND.items():
                for i, e in enumerate(ends):
                    if p.endswith(e) and (key not in found or i <= found[key][1]):
                        found[key] = (p, i)
    return {k: v[0] for k, v in found.items()}, ""


def cam_battery(j):
    b = j
    if isinstance(j.get("batterylist"), list):
        b = next((x for x in j["batterylist"] if x.get("position", "camera") == "camera"), (j["batterylist"] or [{}])[0])
    lv, kind = str(b.get("level") or ""), str(b.get("kind") or "")
    pct = int(lv) if lv.isdigit() else CAM_LEVEL.get(lv)
    return pct, ("netz" if kind in ("ac_adapter", "dc_coupler", "usb_power") else kind)


def cam_poll(host, paths):
    out = {}
    if paths.get("battery"):
        code, j = _cam_req(host, "GET", paths["battery"])
        if code == 0:
            raise OSError(j.get("message", "Kamera nicht erreichbar"))
        if code == 200:
            out["battery"], out["power"] = cam_battery(j)
    if paths.get("storage"):
        code, j = _cam_req(host, "GET", paths["storage"])
        if code == 200:
            lst = j.get("storagelist") or []
            out["card"] = bool(lst)
            out["freeGb"] = round(sum(float(s.get("spacesize") or 0) for s in lst) / 1e9, 1) if lst else None
    if paths.get("temp"):
        code, j = _cam_req(host, "GET", paths["temp"])
        out["temp"] = str(j.get("status") or "") if code == 200 else ""
    sets = {}
    for k in CAM_KEYS:
        if paths.get(k):
            code, j = _cam_req(host, "GET", paths[k])
            if code == 200:
                sets[k] = {"value": str(j.get("value") if j.get("value") is not None else ""), "ability": [str(a) for a in (j.get("ability") or []) if not isinstance(a, dict)]}
    out["settings"] = sets
    if not sets and out.get("battery") is None and "freeGb" not in out and not out.get("temp"):
        raise OSError("Kamera antwortet nicht richtig (keine Daten). Adresse und CCAPI pruefen.")
    return out


def cam_refresh():
    d = cam_settings()
    if not d["enabled"] or not d["host"]:
        with CAM_LOCK:
            CAM.update({"ok": None, "err": ""})
        return
    with CAM_LOCK:
        paths = dict(CAM["paths"])
    try:
        if not paths:
            paths, err = cam_discover(d["host"])
            if paths is None:
                raise OSError(err or "Kamera nicht erreichbar")
            model = ""
            if paths.get("info"):
                code, j = _cam_req(d["host"], "GET", paths["info"])
                model = str(j.get("productname") or "") if code == 200 else ""
            with CAM_LOCK:
                CAM.update({"paths": paths, "model": model})
        st = cam_poll(d["host"], paths)
        with CAM_LOCK:
            CAM.update(st)
            CAM.update({"ok": True, "err": "", "t": time.time(), "seen": True})
    except Exception as e:  # noqa: BLE001
        with CAM_LOCK:
            CAM.update({"ok": False, "err": str(e) or e.__class__.__name__, "t": time.time(), "paths": {}})


def cam_loop():
    while True:
        try:
            cam_refresh()
        except Exception:  # noqa: BLE001
            pass
        CAM_WAKE.wait(10)
        CAM_WAKE.clear()


def cam_warns():
    """Warnungen fuer die Leiste oben: Akku, Karte, Temperatur, Verbindung verloren."""
    if not cam_settings()["enabled"]:
        return []
    with CAM_LOCK:
        c = dict(CAM)
    w = []
    if c["ok"] is False and c["seen"]:
        w.append({"key": "cam", "level": "warn", "text": "Kamera antwortet nicht mehr (WLAN oder Akku prüfen).", "actions": [{"label": "Kamera ansehen", "href": "/technik#camCard"}]})
    if not c["ok"]:
        return w
    b = c.get("battery")
    if b is not None and c.get("power") != "netz":
        if b <= 10:
            w.append({"key": "camakku", "level": "crit", "text": "Kamera Akku fast leer (%d %%). Jetzt wechseln!" % b})
        elif b <= 25:
            w.append({"key": "camakku", "level": "warn", "text": "Kamera Akku schwach (%d %%)." % b, "actions": [{"label": "Kamera ansehen", "href": "/technik#camCard"}]})
    t = c.get("temp") or ""
    if t and t != "normal":
        crit = t.startswith(("disable", "restriction")) or "down" in t
        w.append({"key": "camtemp", "level": "crit" if crit else "warn", "text": "Kamera wird zu warm: %s." % CAM_TEMP.get(t, t), "actions": [{"label": "Kamera ansehen", "href": "/technik#camCard"}]})
    if c.get("card") and c.get("freeGb") is not None and c["freeGb"] < 4:
        w.append({"key": "camkarte", "level": "warn", "text": "Speicherkarte der Kamera fast voll (%.1f GB frei)." % c["freeGb"], "actions": [{"label": "Kamera ansehen", "href": "/technik#camCard"}]})
    return w


def cam_public():
    d = cam_settings()
    with CAM_LOCK:
        c = {k: v for k, v in CAM.items() if k != "paths"}
        c["features"] = sorted(CAM["paths"].keys())
        c["tempText"] = CAM_TEMP.get(c.get("temp") or "", c.get("temp") or "")
    return {"settings": {"enabled": d["enabled"], "host": d["host"], "presets": d["presets"]}, "cam": c, "warns": cam_warns()}


def cam_set(key, value):
    d = cam_settings()
    with CAM_LOCK:
        p = CAM["paths"].get(key)
        ab = (CAM["settings"].get(key) or {}).get("ability") or []
    if key not in CAM_KEYS or not p:
        return False, "Die Kamera bietet diese Einstellung nicht an."
    if ab and value not in ab:
        return False, "Wert %s geht bei der Kamera gerade nicht." % value
    code, j = _cam_req(d["host"], "PUT", p, {"value": value})
    if code != 200:
        return False, j.get("message") or "Kamera hat abgelehnt"
    with CAM_LOCK:
        CAM["settings"].setdefault(key, {"ability": ab})["value"] = value
    return True, ""


def cam_preset(action, name):
    if name not in CAM_PRESETS:
        return False, "Unbekannte Voreinstellung"
    d = cam_settings()
    if action == "save":
        with CAM_LOCK:
            cur = {k: v.get("value", "") for k, v in CAM["settings"].items() if k in CAM_KEYS and v.get("value")}
        if not cur:
            return False, "Keine Kameraeinstellungen gelesen. Ist die Kamera verbunden?"
        d["presets"][name] = cur
        _cam_write(d)
        return True, ""
    pr = d["presets"].get(name)
    if not pr:
        return False, "Diese Voreinstellung ist noch leer. Erst Werte einstellen und speichern."
    errs = []
    for k in CAM_KEYS:
        if pr.get(k):
            ok, msg = cam_set(k, pr[k])
            if not ok:
                errs.append("%s: %s" % (k.upper(), msg))
    CAM_WAKE.set()
    return not errs, "; ".join(errs)


# ---------------------------------------------------------------- Updates von GitHub (Releases desk-vX.Y.Z)
UPD_REPO = "silasgrbwskfotografie/Higlight-Desk"
UPD_SKIP = ("daten/", "Replays/", "config.json", "Starten.vbs", "Highlight Desk.lnk")
UPD = {"latest": "", "tag": "", "url": "", "sha": "", "page": "", "checked": 0.0, "err": "", "busy": False, "msg": ""}
UPD_LOCK = threading.Lock()


def _ver(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("v").split("."))
    except ValueError:
        return ()


def _upd_cfg():
    return CFG.get("update_repo") or UPD_REPO, (CFG.get("update_api") or "https://api.github.com").rstrip("/")


def update_check():
    """Sucht auf GitHub das neueste Release desk-vX.Y.Z mit dem Anhang Highlight-Desk-X.Y.Z.zip. Kein Zugang noetig, das Repo ist oeffentlich."""
    import urllib.request
    repo, api = _upd_cfg()
    try:
        rq = urllib.request.Request("%s/repos/%s/releases?per_page=100" % (api, repo), headers={"User-Agent": "HighlightDesk/" + VERSION, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(rq, timeout=10) as r:
            rels = json.loads(r.read().decode("utf-8"))
        best, new = _ver(VERSION), {"latest": "", "tag": "", "url": "", "sha": "", "page": ""}
        for x in rels if isinstance(rels, list) else []:
            n = str(x.get("tag_name") or "")
            if not n.startswith("desk-v") or x.get("draft") or x.get("prerelease") or _ver(n[6:]) <= best:
                continue
            for f in x.get("assets") or []:
                if f.get("name") == "Highlight-Desk-%s.zip" % n[6:]:
                    best = _ver(n[6:])
                    new = {"latest": n[6:], "tag": n, "url": str(f.get("browser_download_url") or ""),
                           "sha": str(f.get("digest") or "").replace("sha256:", ""), "page": str(x.get("html_url") or "")}
        with UPD_LOCK:
            UPD.update(new, checked=time.time(), err="")
    except Exception as e:  # noqa: BLE001
        with UPD_LOCK:
            UPD.update({"checked": time.time(), "err": str(getattr(e, "reason", None) or e)})


def update_loop():
    time.sleep(15)
    while True:
        if CFG.get("update_check", True):
            update_check()
        time.sleep(6 * 3600)


def update_warns():
    with UPD_LOCK:
        u = dict(UPD)
    if u["busy"]:
        return [{"key": "update", "level": "info", "text": u["msg"] or "Update laeuft ..."}]
    if not u["latest"]:
        return []
    return [{"key": "update", "level": "info", "text": "Highlight Desk %s ist verfügbar (installiert: %s)." % (u["latest"], VERSION),
             "actions": [{"label": "Jetzt aktualisieren", "post": "/api/update/install", "restart": True,
                          "confirm": "Highlight Desk auf %s aktualisieren? Das Programm startet danach neu (etwa 30 Sekunden). Nicht während eines Spiels!" % u["latest"]},
                         {"label": "Was ist neu", "href": u["page"], "blank": True}]}]


def _upd_files(zf):
    """Programmdateien aus dem Release ZIP (Ordner Highlight-Desk/): (Name im ZIP, Pfad relativ zum Programmordner)."""
    out = []
    for n in zf.namelist():
        top, _, rel = n.partition("/")
        if top != "Highlight-Desk" or not rel or n.endswith("/"):
            continue
        if rel.startswith(UPD_SKIP) or "__pycache__" in rel or ".." in rel.split("/") or rel.startswith("/") or ":" in rel or "\\" in rel:
            continue
        out.append((n, rel))
    return out


def update_install():
    """Laedt den neuesten Stand, sichert die alten Programmdateien in daten/backup und startet neu.
    Daten, Replays und config.json bleiben unberuehrt. Es wird nie etwas geloescht."""
    import urllib.request
    import zipfile
    import ast
    if getattr(sys, "frozen", False):
        return False, "Diese Installation kann sich nicht selbst aktualisieren. Bitte das Setup nehmen."
    snap = OBS.snapshot() if OBS is not None else {}
    if snap.get("recording") or snap.get("streaming"):
        return False, "OBS nimmt auf oder streamt gerade. Update erst nach dem Spiel."
    if FINISH["state"] == "run":
        return False, "Das Spiel wird gerade abgeschlossen. Bitte danach aktualisieren."
    with UPD_LOCK:
        if UPD["busy"]:
            return False, "Update laeuft schon."
        tag, ver, url, sha = UPD["tag"], UPD["latest"], UPD["url"], UPD["sha"]
        if not tag:
            return False, "Kein neues Update gefunden."
        UPD.update({"busy": True, "msg": "Update %s wird geladen ..." % ver})
    work = os.path.join(DATA_DIR, "update")
    try:
        os.makedirs(work, exist_ok=True)
        zpath = os.path.join(work, tag + ".zip")
        rq = urllib.request.Request(url, headers={"User-Agent": "HighlightDesk/" + VERSION})
        with urllib.request.urlopen(rq, timeout=60) as r, open(zpath, "wb") as f:
            shutil.copyfileobj(r, f)
        if sha:
            with open(zpath, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != sha:
                    raise ValueError("Der Download ist beschädigt. Bitte nochmal versuchen.")
        with zipfile.ZipFile(zpath) as zf:
            files = _upd_files(zf)
            data = {rel: zf.read(n) for n, rel in files}
        # Pruefen, bevor etwas ueberschrieben wird
        if "start.py" not in data or data.get("VERSION.txt", b"").decode("utf-8", "replace").strip() != ver:
            raise ValueError("Das Paket passt nicht zur Version %s." % ver)
        ast.parse(data["start.py"].decode("utf-8"))
        bdir = os.path.join(DATA_DIR, "backup", "programm-%s" % VERSION)
        done = []
        try:
            for rel, b in data.items():
                dst = os.path.join(BASE, *rel.split("/"))
                if os.path.isfile(dst):
                    with open(dst, "rb") as f:
                        if f.read() == b:
                            continue
                    bk = os.path.join(bdir, *rel.split("/"))
                    os.makedirs(os.path.dirname(bk), exist_ok=True)
                    shutil.copy2(dst, bk)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + ".neu", "wb") as f:
                    f.write(b)
                os.replace(dst + ".neu", dst)
                done.append(rel)
        except OSError as e:
            for rel in done:  # zurueck auf den alten Stand
                bk = os.path.join(bdir, *rel.split("/"))
                try:
                    if os.path.isfile(bk):
                        shutil.copy2(bk, os.path.join(BASE, *rel.split("/")))
                except OSError:
                    pass
            raise OSError("Datei %s konnte nicht geschrieben werden (%s). Alter Stand ist wiederhergestellt." % (rel, e.strerror or e))
        try:
            os.remove(zpath)
        except OSError:
            pass
        print("Update auf %s: %d Dateien erneuert, alte Dateien in %s" % (ver, len(done), bdir))
    except Exception as e:  # noqa: BLE001
        with UPD_LOCK:
            UPD.update({"busy": False, "msg": ""})
        return False, "Update fehlgeschlagen: %s" % e
    with UPD_LOCK:
        UPD["msg"] = "Update %s installiert. Highlight Desk startet neu ..." % ver
    update_restart()
    return True, ""


def update_restart():
    """Startet Highlight Desk neu: ein kleiner Helfer wartet, bis der Port frei ist, und startet start.py wieder (ohne neues Browserfenster)."""
    import subprocess
    port = int(CFG.get("port") or 8765)
    helper = ("import socket,subprocess,sys,time,os\n"
              "for _ in range(60):\n"
              "    s=socket.socket()\n"
              "    try:\n"
              "        s.connect(('127.0.0.1',%d)); s.close(); time.sleep(0.5)\n"
              "    except OSError:\n"
              "        break\n"
              "time.sleep(1)\n"
              "subprocess.Popen(sys.argv[1:],cwd=os.path.dirname(sys.argv[2]))\n") % port
    env = dict(os.environ, HD_NO_BROWSER="1")
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([sys.executable, "-c", helper, sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:],
                     env=env, close_fds=True, creationflags=flags)
    threading.Timer(1.5, lambda: graceful_shutdown("Update")).start()


# ---------------------------------------------------------------- Webseite (Hub): Spielstand senden
HUB_PATH = os.path.join(DATA_DIR, "hub.json")
HUB_DEFAULTS = {"enabled": False, "url": "", "token": "", "us_side": "h", "game_id": 0, "insecure": False}
HUB = {"ok": None, "err": "", "last": 0.0, "sent": 0, "status": "", "prev": "", "prev_at": 0.0}
HUB_LOCK = threading.Lock()
HUB_LABELS = {"tor": "Tor", "eigentor": "Eigentor", "tor7": "7m-Tor", "td": "Touchdown", "fg": "Field Goal", "pat": "Extrapunkt",
              "twopt": "2-Punkte Conversion", "safety": "Safety"}
HUB_OWN = ("eigentor",)


def hub_settings():
    d = dict(HUB_DEFAULTS)
    try:
        with open(HUB_PATH, encoding="utf-8") as f:
            x = json.load(f)
        if isinstance(x, dict):
            d.update({k: x[k] for k in HUB_DEFAULTS if k in x})
    except (OSError, ValueError):
        pass
    return d


def hub_url_ok(u):
    m = re.match(r"^(https?)://([^/:?#]+)(:\d+)?/?$", u)
    if not m:
        return False
    if m.group(1) == "https":
        return True
    host = m.group(2)  # http nur im eigenen Netz oder zum Testen auf diesem PC
    return host in ("localhost", "127.0.0.1") or bool(re.match(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)", host))


def hub_settings_save(x):
    d = hub_settings()
    if "url" in x:
        u = str(x.get("url") or "").strip().rstrip("/")
        if u and not hub_url_ok(u):
            return None, "Die Adresse muss mit https:// beginnen (zum Testen im eigenen Netz geht auch http://)."
        d["url"] = u
    if str(x.get("token") or "").strip():
        t = str(x["token"]).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,80}", t):
            return None, "Das Token sieht ungueltig aus. Bitte genau so einfuegen, wie der Hub es angezeigt hat."
        d["token"] = t
    if x.get("clear_token"):
        d["token"] = ""
    if "enabled" in x:
        d["enabled"] = bool(x["enabled"])
    if "insecure" in x:
        d["insecure"] = bool(x["insecure"])
    if x.get("us_side") in ("h", "a"):
        d["us_side"] = x["us_side"]
    if "game_id" in x:
        try:
            d["game_id"] = max(0, int(x["game_id"] or 0))
        except (TypeError, ValueError):
            d["game_id"] = 0
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = HUB_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, HUB_PATH)
    with HUB_LOCK:
        HUB["prev"] = ""  # nach jeder Aenderung sofort neu senden
    return d, ""


def hub_public():
    d = hub_settings()
    with HUB_LOCK:
        st = {"ok": HUB["ok"], "err": HUB["err"], "last": HUB["last"], "sent": HUB["sent"], "status": HUB["status"]}
    return {"enabled": d["enabled"], "url": d["url"], "tokenSet": bool(d["token"]), "us_side": d["us_side"], "game_id": d["game_id"], "insecure": d["insecure"], "state": st}


def _hub_call(d, method, path, body=None):
    import urllib.request
    import urllib.error
    data = json.dumps(body).encode("utf-8") if body is not None else None
    rq = urllib.request.Request(d["url"] + path, data=data, method=method,
                                headers={"Authorization": "Bearer " + d["token"], "Content-Type": "application/json", "User-Agent": "HighlightDesk/" + VERSION})
    ctx = None
    if d.get("insecure") and d["url"].startswith("https://"):
        ctx = ssl.create_default_context()  # nur auf ausdruecklichen Wunsch (Testserver): Zertifikat nicht pruefen
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(rq, timeout=8, context=ctx) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error", "")
        except Exception:  # noqa: BLE001
            msg = ""
        return e.code, {"error": msg or "HTTP %d" % e.code}
    except Exception as e:  # noqa: BLE001
        return 0, {"error": "Keine Verbindung zum Hub (%s)" % (getattr(e, "reason", None) or e.__class__.__name__)}


def hub_payload(d):
    """Aktueller Spielstand aus dem Tagger Stand im Format fuer den Hub. None, solange das Spiel nicht angepfiffen ist."""
    try:
        with STATE_LOCK:
            st = json.loads(STATE_TEXT or "{}")
    except ValueError:
        return None
    if st.get("h1") is None:
        return None
    football = (st.get("sport") or "fussball") == "football"
    t = ((st.get("baseMs") or 0) + ((now_ms() - st["startedAt"]) if st.get("startedAt") else 0)) / 1000.0

    def half_at(x):
        if st.get("h2") is not None and x >= st["h2"]:
            return 4 if st.get("h2End") is not None and x >= st["h2End"] else 2
        if st.get("h1") is not None and x >= st["h1"]:
            return 3 if st.get("h1End") is not None and x >= st["h1End"] else 1
        return 0

    def period(x):
        hf = half_at(x)
        if hf not in (1, 2):
            return ""
        if football:
            if hf == 1:
                return "Q2" if st.get("q2") is not None and x >= st["q2"] else "Q1"
            return "Q4" if st.get("q4") is not None and x >= st["q4"] else "Q3"
        return "1. HZ" if hf == 1 else "2. HZ"

    hf = half_at(t)
    status = {1: "live", 2: "live", 3: "half", 4: "final"}.get(hf, "pre")
    evs = sorted([e for e in (st.get("events") or []) if isinstance(e, dict)], key=lambda e: (float(e.get("t") or 0), int(e.get("id") or 0)))
    sh = sa = 0
    out = []
    for e in evs:
        if not e.get("sc") or not isinstance(e.get("st"), str):
            continue
        m = re.match(r"^(\d+):(\d+)$", e["st"])
        if not m:
            continue
        sh, sa = int(m.group(1)), int(m.group(2))
        own = e.get("type") in HUB_OWN
        scorer = e.get("side")
        if own:
            scorer = "a" if scorer == "h" else "h"
        pl = player_resolve(e.get("p1"), e.get("side"), st) if e.get("p1") else None
        who = ""
        if pl and (pl["name"] or pl["nr"]):
            who = (pl["name"] + (" (%s)" % pl["nr"] if pl["nr"] else "")) if pl["name"] else "Nr. " + pl["nr"]
        out.append({"label": HUB_LABELS.get(e.get("type"), "Punkte"), "side": scorer, "period": period(float(e.get("t") or 0)), "player": who})
    dd = ""
    D = st.get("dd") or {}
    if football and st.get("ddEnabled") is not False and D.get("on") and status == "live":
        try:
            dd = "%s & %s" % (["1st", "2nd", "3rd", "4th"][int(D.get("down")) - 1], str(D.get("dist") or "?")[:6])
        except (TypeError, ValueError, IndexError):
            dd = ""
    teams = st.get("teams") or {}
    us, them = ("h", "a") if d["us_side"] == "h" else ("a", "h")
    return {"game_id": d["game_id"] or None, "us_side": d["us_side"], "status": status, "period": period(t) if status == "live" else "",
            "down": dd, "score": {"h": sh, "a": sa}, "events": out[-12:],
            "us_name": str((teams.get(us) or {}).get("name") or ""), "them_name": str((teams.get(them) or {}).get("name") or "")}


def hub_loop():
    while True:
        time.sleep(2)
        try:
            d = hub_settings()
            if not (d["enabled"] and d["url"] and d["token"]):
                continue
            pl = hub_payload(d)
            if pl is None:
                continue
            key = json.dumps(pl, sort_keys=True)
            with HUB_LOCK:
                same, age, ok = key == HUB["prev"], time.time() - HUB["prev_at"], HUB["ok"]
            beat = 60 if pl["status"] == "final" else 10
            if same and ok and age < beat:
                continue
            if same and not ok and age < 5:
                continue
            code, r = _hub_call(d, "POST", "/live/push", pl)
            with HUB_LOCK:
                HUB["prev_at"] = time.time()
                if code == 200:
                    HUB.update(ok=True, err="", last=time.time(), status=pl["status"], prev=key)
                    HUB["sent"] += 1
                else:
                    HUB.update(ok=False, err=str(r.get("error") or "Fehler %s" % code))
        except Exception as e:  # noqa: BLE001
            with HUB_LOCK:
                HUB.update(ok=False, err="Fehler: %s" % e)


# ---------------------------------------------------------------- Stream Deck (nur American Football)
SD_PATH = os.path.join(DATA_DIR, "streamdeck.json")
SD_PLAYS = ("run", "pass", "defense", "special")


def sd_token():
    try:
        with open(SD_PATH, encoding="utf-8") as f:
            t = str(json.load(f).get("token") or "")
        return t if re.fullmatch(r"[0-9a-f]{24}", t) else ""
    except (OSError, ValueError, AttributeError):
        return ""


def sd_token_set(t):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = SD_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"token": t}, f)
    os.replace(tmp, SD_PATH)


SD_TAGS = {"td": "Touchdown", "fg": "Field Goal", "pat": "Extrapunkt", "twopt": "2-Punkte", "safety": "Safety", "bigplay": "Big Play",
           "int": "Interception", "fumble": "Fumble", "sack": "Sack", "turnover": "Turnover", "flag": "Flag", "dq": "Disqualifikation", "review": "Challenge",
           "kickoff": "Kickoff", "punt": "Punt", "ret": "Return", "timeout": "Auszeit", "verletzung": "Verletzung"}
SD_PLAYN = {"run": "Run", "pass": "Pass", "defense": "Defensiv", "special": "Special Teams"}


def sd_pages():
    """Seiten des Stream Deck Profils: Hauptseite und Ordner. Jede Taste: (Platz 0-31, Art, Titel, Befehl oder Ordner)."""
    def web(i, title, cmd):
        return {"i": i, "kind": "web", "title": title, "cmd": cmd}

    def tagrow(start, ids, side):
        return [web(start + n, "%s %s" % (SD_TAGS[t], "Heim" if side == "h" else "Gast"), "tag/%s/%s" % (t, side)) for n, t in enumerate(ids)]

    back = {"i": 0, "kind": "back", "title": "Zurück", "cmd": ""}
    main = [web(0, "1st Down", "down/1"), web(1, "2nd Down", "down/2"), web(2, "3rd Down", "down/3"), web(3, "4th Down", "down/4"),
            web(4, "Neuer Versuch 1 & 10", "first"), web(5, "Nächster Down", "next"), web(6, "Goal", "dist/goal"), web(7, "Anzeige aus", "ddoff")]
    main += [web(8 + n, "Distance %d" % (n + 1), "dist/%d" % (n + 1)) for n in range(8)]
    main += [web(16, "Distance 9", "dist/9"), web(17, "Distance 10", "dist/10"), {"i": 18, "kind": "folder", "title": "Mehr Yards 11 bis 41", "cmd": "", "child": "yards"},
             web(19, "Spielzug vorbei", "over")]
    main += [web(20 + n, "%s Heim" % SD_PLAYN[k], "play/%s/h" % k) for n, k in enumerate(SD_PLAYN)]
    main += [{"i": 24, "kind": "folder", "title": "Punkte", "cmd": "", "child": "punkte"}, {"i": 25, "kind": "folder", "title": "Defense und Strafen", "cmd": "", "child": "defense"},
             {"i": 26, "kind": "folder", "title": "Standards und Unterbrechungen", "cmd": "", "child": "standards"}, web(27, "Abbrechen", "cancel")]
    main += [web(28 + n, "%s Gast" % SD_PLAYN[k], "play/%s/a" % k) for n, k in enumerate(SD_PLAYN)]
    yards = [back] + [web(n - 10, "Yards %d" % n, "dist/%d" % n) for n in range(11, 42)]
    pts = ["td", "fg", "pat", "twopt", "safety", "bigplay"]
    dfn = ["int", "fumble", "sack", "turnover", "flag", "dq", "review"]
    std = ["kickoff", "punt", "ret", "timeout", "verletzung"]
    return [
        {"id": "main", "name": "Hauptseite", "keys": main},
        {"id": "yards", "name": "Ordner Mehr Yards", "keys": yards},
        {"id": "punkte", "name": "Ordner Punkte", "keys": [back] + tagrow(8, pts, "h") + tagrow(16, pts, "a")},
        {"id": "defense", "name": "Ordner Defense und Strafen", "keys": [back] + tagrow(8, dfn, "h") + tagrow(16, dfn, "a")},
        {"id": "standards", "name": "Ordner Standards und Unterbrechungen", "keys": [back] + tagrow(8, std, "h") + tagrow(16, std, "a")},
    ]


def sd_icon(k):
    """Dateiname des Symbols (ohne .png) zu einer Taste."""
    return ("folder-" + k["child"]) if k["kind"] == "folder" else (k["cmd"].replace("/", "-") if k["kind"] == "web" else "")


def sd_profile(base, token):
    """Baut ein Stream Deck Profil (.streamDeckProfile, Format 3.0 der Stream Deck Software 7, XL mit 32 Tasten) mit Hauptseite und Ordnern."""
    import zipfile
    import uuid
    pid = str(uuid.uuid4()).upper()
    blank = str(uuid.uuid4()).upper()
    pages = sd_pages()
    ids = {p["id"]: str(uuid.uuid4()).upper() for p in pages}
    imgs = {}   # Seite -> {Dateiname: Bytes}
    man = {}

    def state(img, title):
        st = {"FontFamily": "", "FontSize": 16, "FontStyle": "", "FontUnderline": False, "OutlineThickness": 2, "ShowTitle": not img, "TitleAlignment": "middle", "TitleColor": "#ffffff"}
        if img:
            st["Image"] = img
        else:
            st["Title"] = title.replace(" ", "\n", 1)
        return st

    for pg in pages:
        acts = {}
        imgs[pg["id"]] = {}
        for k in pg["keys"]:
            pos = "%d,%d" % (k["i"] % 8, k["i"] // 8)       # Spalte,Reihe
            if k["kind"] == "back":
                acts[pos] = {"ActionID": str(uuid.uuid4()), "LinkedTitle": True, "Name": "Parent Folder",
                             "Plugin": {"Name": "Open Parent Folder", "UUID": "com.elgato.streamdeck.profile.backtoparent", "Version": "1.0"},
                             "Resources": None, "Settings": {}, "State": 0, "States": [{}], "UUID": "com.elgato.streamdeck.profile.backtoparent"}
                continue
            img = ""
            try:
                with open(os.path.join(BASE, "streamdeck", sd_icon(k) + ".png"), "rb") as f:
                    data = f.read()
                nm = base64.b32encode(hashlib.sha1((pg["id"] + sd_icon(k)).encode()).digest()).decode()[:26] + "Z"
                imgs[pg["id"]][nm] = data
                img = "Images/%s.png" % nm
            except OSError:
                pass
            if k["kind"] == "folder":
                acts[pos] = {"ActionID": str(uuid.uuid4()), "LinkedTitle": True, "Name": "Create Folder",
                             "Plugin": {"Name": "Create Folder", "UUID": "com.elgato.streamdeck.profile.openchild", "Version": "1.0"},
                             "Resources": None, "Settings": {"ProfileUUID": ids[k["child"]].lower()}, "State": 0, "States": [state(img, k["title"])],
                             "UUID": "com.elgato.streamdeck.profile.openchild"}
            else:
                web_act = {"ActionID": str(uuid.uuid4()), "LinkedTitle": True, "Name": "Website",
                           "Plugin": {"Name": "Website", "UUID": "com.elgato.streamdeck.system.website", "Version": "1.0"},
                           "Resources": None, "Settings": {"browser": "$GET", "openInBrowser": False, "path": "%s/sd/%s/%s" % (base, token, k["cmd"])},
                           "State": 0, "States": [{}], "UUID": "com.elgato.streamdeck.system.website"}
                if pg["id"] == "yards":
                    # Multi Action: erst die Yards senden, dann automatisch zur Hauptseite zurueck
                    back_act = {"ActionID": str(uuid.uuid4()), "LinkedTitle": True, "Name": "Parent Folder",
                                "Plugin": {"Name": "Open Parent Folder", "UUID": "com.elgato.streamdeck.profile.backtoparent", "Version": "1.0"},
                                "Resources": None, "Settings": {}, "State": 0, "States": [{}], "UUID": "com.elgato.streamdeck.profile.backtoparent"}
                    acts[pos] = {"ActionID": str(uuid.uuid4()), "Actions": [{"Actions": [web_act, back_act]}, {"Actions": []}], "LinkedTitle": True, "Name": "Multi Action",
                                 "Plugin": {"Name": "Multi Action", "UUID": "com.elgato.streamdeck.multiactions", "Version": "1.0"},
                                 "Resources": None, "Settings": {}, "State": 0, "States": [state(img, k["title"])],
                                 "UUID": "com.elgato.streamdeck.multiactions.routine"}
                else:
                    web_act["States"] = [state(img, k["title"])]
                    acts[pos] = web_act
        man[pg["id"]] = {"Controllers": [{"Actions": acts, "Type": "Keypad"}], "Icon": "", "Name": ""}
    top = {"Device": {"Model": "20GAT9902", "UUID": str(uuid.uuid4())}, "Name": "Highlight Desk Football",
           "Pages": {"Current": "00000000-0000-0000-0000-000000000000", "Default": blank.lower(), "Pages": [ids["main"].lower()]}, "Version": "3.0"}
    pkg = {"AppVersion": "7.6.0.23012", "DeviceModel": "20GAT9902", "DeviceSettings": None, "FormatVersion": 1, "OSType": "Windows", "OSVersion": "10.0.26200",
           "RequiredPlugins": ["com.elgato.streamdeck.system.website", "com.elgato.streamdeck.profile.backtoparent", "com.elgato.streamdeck.profile.openchild", "com.elgato.streamdeck.multiactions"]}
    root = "Profiles/%s.sdProfile/" % pid
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("package.json", json.dumps(pkg, separators=(",", ":")))
        dirs = ["Profiles/", root, root + "Profiles/", root + "Profiles/%s/" % blank, root + "Profiles/%s/Images/" % blank]
        for pg in pages:
            dirs += [root + "Profiles/%s/" % ids[pg["id"]], root + "Profiles/%s/Images/" % ids[pg["id"]]]
        for d in dirs:
            z.writestr(d, "")
        z.writestr(root + "manifest.json", json.dumps(top, separators=(",", ":")))
        z.writestr(root + "Profiles/%s/manifest.json" % blank, json.dumps({"Controllers": [{"Actions": None, "Type": "Keypad"}], "Icon": "", "Name": ""}, separators=(",", ":")))
        for pg in pages:
            d = root + "Profiles/%s/" % ids[pg["id"]]
            z.writestr(d + "manifest.json", json.dumps(man[pg["id"]], ensure_ascii=False, separators=(",", ":")))
            for nm, data in imgs[pg["id"]].items():
                z.writestr(d + "Images/%s.png" % nm, data)
    return buf.getvalue()


def sd_dd(c, arg=""):
    """Down und Distance vom Stream Deck: wird sofort und der Reihe nach im gemeinsamen Stand geaendert (kein Tagger Fenster dazwischen)."""
    with STATE_LOCK:
        try:
            st = json.loads(STATE_TEXT or "{}")
        except ValueError:
            st = {}
        if not isinstance(st, dict):
            st = {}
        if st.get("sport") != "football":
            return False, "Nur bei American Football"
        if st.get("ddEnabled") is False:
            return False, "Down und Distance ist ausgeschaltet"
        d = st.get("dd") if isinstance(st.get("dd"), dict) else {}
        try:
            down = max(1, min(4, int(d.get("down") or 1)))
        except (TypeError, ValueError):
            down = 1
        dist = str(d.get("dist") if d.get("dist") is not None else "10")[:4]
        on = bool(d.get("on"))
        if c == "down":
            down, on = int(arg), True
        elif c == "dist":
            dist, on = ("Goal" if arg == "goal" else str(int(arg))), True
        elif c == "first":
            down, dist, on = 1, "10", True
        elif c == "next":
            down = (1 if (not on or down >= 4) else down + 1)
            on = True
        elif c == "ddoff":
            on = False
        st["dd"] = {"on": on, "down": down, "dist": dist}
        st["ddRev"] = now_ms()
        _write_state_locked(json.dumps(st, ensure_ascii=False))
    return True, "ok"


def sd_command(parts):
    """Wandelt /sd/<token>/<Befehl> in einen Eintrag fuer den Tagger um. Gibt (ok, Meldung) zurueck."""
    c = parts[0] if parts else ""
    if c == "down" and len(parts) == 2 and parts[1] in ("1", "2", "3", "4"):
        return sd_dd("down", parts[1])
    elif c == "dist" and len(parts) == 2 and (parts[1] == "goal" or (parts[1].isdigit() and 1 <= int(parts[1]) <= 99)):
        return sd_dd("dist", parts[1])
    elif c in ("first", "next", "ddoff") and len(parts) == 1:
        return sd_dd(c)
    elif c in ("over", "cancel") and len(parts) == 1:
        inbox_add("sd", c)
    elif c == "play" and len(parts) == 3 and parts[1] in SD_PLAYN and parts[2] in ("h", "a"):
        inbox_add("sd", "play", parts[2], parts[1])
    elif c == "tag" and len(parts) == 3 and parts[1] in SD_TAGS and parts[2] in ("h", "a"):
        inbox_add("sd", "tag", parts[2], parts[1])
    else:
        return False, "Unbekannter Befehl"
    return True, "ok"


PAGES = {"/": "tagger.html", "/tagger": "tagger.html", "/scoreboard": "scoreboard.html", "/info": "info.html", "/login": "login.html", "/users": "users.html", "/fx": "fx.html", "/replays": "replays.html", "/highlights": "highlights.html", "/export": "export.html", "/trainer": "trainer.html", "/anleitung": "anleitung.html", "/handy": "handy.html", "/sicherung": "sicherung.html", "/vereine": "vereine.html", "/kommentator": "kommentator.html", "/sponsoren": "sponsoren.html", "/technik": "technik.html", "/sponsor": "sponsor.html", "/kommentar": "kommentator.html", "/vorbereitung": "vorbereitung.html", "/stream": "stream.html", "/analyse": "analyse.html", "/settings": "tagger.html"}
# Ohne Anmeldung erreichbar: Login und die Overlays fuer OBS (die laden nur Anzeige und Stand)
TRAINER_OPEN = True
TRAINER_PUBLIC = {"/trainer", "/trainer.webmanifest", "/trainer-icon.png", "/api/replay/list", "/api/clip", "/api/replays"}
TLS_CTX = None
ZERT_HTML = """<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Handy sicher verbinden | Highlight Desk</title>
<style>body{margin:0;background:#0b0f0d;color:#eef2ef;font:16px/1.5 system-ui,sans-serif}.w{max-width:620px;margin:0 auto;padding:18px 16px 40px}h1{font-size:1.4rem}h2{font-size:1.05rem;margin:22px 0 6px;color:#3ddc84}.c{background:#151b18;border:1px solid #2a352e;border-radius:14px;padding:14px 16px;margin:12px 0}a.b{display:block;text-align:center;background:#1fb85a;color:#04120a;font-weight:800;text-decoration:none;border-radius:12px;padding:16px;margin:14px 0}ol{padding-left:20px;margin:6px 0}li{margin:4px 0}small{color:#9aa8a0}code{background:#0b0f0d;padding:2px 6px;border-radius:6px}</style></head><body><div class="w">
<h1>Handy sicher verbinden</h1>
<p>Damit der Browser auf dem Handy keine Warnung "Nicht sicher" mehr zeigt, installierst du einmal das Zertifikat von diesem PC. Das Zertifikat gilt nur fuer Highlight Desk im eigenen WLAN.</p>
<a class="b" href="/ca.crt">1. Zertifikat herunterladen</a>
<div class="c"><h2>Android</h2><ol><li>Datei herunterladen (oben).</li><li>Einstellungen, Sicherheit (oder Sicherheit und Datenschutz), Weitere Sicherheitseinstellungen, Verschluesselung und Anmeldedaten.</li><li>Zertifikat installieren, dann CA Zertifikat, trotz Warnhinweis "Trotzdem installieren".</li><li>Die Datei "Highlight-Desk-Zertifikat.crt" auswaehlen.</li><li>Browser komplett schliessen und neu oeffnen.</li></ol></div>
<div class="c"><h2>iPhone und iPad</h2><ol><li>Diese Seite in Safari oeffnen und Zertifikat herunterladen, "Zulassen" waehlen.</li><li>Einstellungen, oben "Profil geladen", Installieren.</li><li>Einstellungen, Allgemein, Info, Zertifikatsvertrauenseinstellungen, bei "Highlight Desk Lokale CA" den Schalter einschalten.</li></ol></div>
<p><small>Diese Seite erreichst du immer unter <code>http://__HOST__/zertifikat</code>. Ohne Zertifikat funktioniert alles trotzdem, der Browser warnt nur und du kannst mit "Erweitert" und "Weiter" fortfahren.</small></p>
</div></body></html>"""


PUBLIC_GET = {"/api/alive", "/ca.crt", "/zertifikat", "/trainer.webmanifest", "/trainer-icon.png", "/analyse", "/api/analyse", "/api/analyse/frame", "/api/aclip", "/login", "/api/auth", "/scoreboard", "/info", "/fx", "/api/fx", "/api/lineup", "/sponsor", "/api/sponsor", "/time", "/state", "/logo/h", "/logo/a", "/favicon.ico"}


# ---------------------------------------------------------------- Benutzer und Anmeldung
USERS_PATH = os.path.join(DATA_DIR, "users.json")
USERS_LOCK = threading.Lock()
USERS = {}      # kleingeschriebener Name -> {name, salt, hash, role}
SESSIONS = {}   # SHA-256 des Tokens -> {user, exp, saved}; nie das Token selbst, es landet in sessions.json
SESSIONS_PATH = os.path.join(DATA_DIR, "sessions.json")
SESS_LOCK = threading.Lock()
FAILS = {}      # (ip, name) -> [Zeitstempel]
COOKIE = "hd_session"
SESSION_SECS = 7 * 24 * 3600
NAME_RE = re.compile(r"^[A-Za-z0-9ÄÖÜäöüß_. -]{2,32}$")


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200000).hex()


def load_users():
    USERS.clear()
    try:
        with open(USERS_PATH, "r", encoding="utf-8") as f:
            for u in json.load(f):
                USERS[u["name"].lower()] = {"name": u["name"], "salt": u["salt"], "hash": u["hash"], "role": u.get("role", "operator")}
    except (OSError, ValueError, KeyError):
        pass


def save_users():
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = USERS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(list(USERS.values()), f, indent=1, ensure_ascii=False)
    os.replace(tmp, USERS_PATH)


def make_user(name, pw, role):
    salt = secrets.token_bytes(16)
    return {"name": name, "salt": salt.hex(), "hash": hash_pw(pw, salt), "role": role}


def check_pw(u, pw):
    import hmac
    return hmac.compare_digest(hash_pw(pw, bytes.fromhex(u["salt"])), u["hash"])


def admin_count():
    return sum(1 for u in USERS.values() if u["role"] == "admin")


def sess_key(tok):
    return hashlib.sha256(tok.encode("utf-8")).hexdigest()


def save_sessions():
    """Anmeldungen merken, damit man nach Neustart oder Update angemeldet bleibt. Nur mit SESS_LOCK aufrufen."""
    now = time.time()
    for v in SESSIONS.values():
        v["saved"] = now
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SESSIONS_PATH + ".tmp", "w", encoding="utf-8") as f:
            json.dump({k: {"user": v["user"], "exp": v["exp"]} for k, v in SESSIONS.items() if v["exp"] > now}, f)
        os.replace(SESSIONS_PATH + ".tmp", SESSIONS_PATH)
    except OSError as e:
        print("Anmeldungen konnten nicht gespeichert werden:", e)


def load_sessions():
    try:
        with open(SESSIONS_PATH, encoding="utf-8") as f:
            d = json.load(f)
        now = time.time()
        with SESS_LOCK:
            SESSIONS.update({str(k): {"user": str(v["user"]), "exp": min(float(v["exp"]), now + SESSION_SECS), "saved": now}
                             for k, v in d.items() if float(v["exp"]) > now})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass


def drop_sessions(name):
    with SESS_LOCK:
        for t in [t for t, v in SESSIONS.items() if v["user"] == name.lower()]:
            del SESSIONS[t]
        save_sessions()


class QuietServer(ThreadingHTTPServer):
    """Wie ThreadingHTTPServer, meldet aber keine abgebrochenen Verbindungen (Browser oder OBS hat die Seite neu geladen)."""
    daemon_threads = True
    request_queue_size = 128

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, OSError)):
            return
        super().handle_error(request, client_address)


ALIVE = {}
ALIVE_LOCK = threading.Lock()
ALIVE_SEEN = [False]
POLL_ALIVE = {"/state", "/api/replay/list", "/api/sponsor", "/api/fx"}
PROBE_UNTIL = [0.0]   # Generalprobe: bis zu diesem Zeitpunkt schalten Scoreboards in OBS in den Probelauf


def alive_ping(cid, bye=False):
    with ALIVE_LOCK:
        if bye:
            ALIVE.pop(cid, None)
        else:
            ALIVE[cid] = time.time()
            ALIVE_SEEN[0] = True


def graceful_shutdown(reason, stop_recording=False):
    """Sichert den Stand und beendet das Programm (wie der Menuepunkt Programm beenden)."""
    rec_stopped = False
    if stop_recording and OBS is not None and OBS.connected:
        try:
            if OBS.status.get("recording"):
                rec_stopped = OBS.record("stop")
        except Exception:  # noqa: BLE001
            pass
    with STATE_LOCK:
        nm = make_backup(STATE_TEXT, "beim-beenden")
    print("Beenden (%s). Sicherung: %s" % (reason, nm or "keine Markierungen"))
    if HTTPD[0] is not None:
        threading.Timer(0.8, HTTPD[0].shutdown).start()
    return nm, rec_stopped


def alive_watch():
    """Beendet Highlight Desk, wenn alle Browserfenster am PC geschlossen sind."""
    empty_since = None
    warned = False
    while True:
        time.sleep(2)
        if not CFG.get("auto_quit", True):
            continue
        now = time.time()
        with ALIVE_LOCK:
            for k in [k for k, t in ALIVE.items() if now - t > (20 if k.startswith("poll:") else 150)]:
                del ALIVE[k]
            n = len(ALIVE)
            seen = ALIVE_SEEN[0]
        if not seen or n > 0:
            empty_since = None
            warned = False
            continue
        if empty_since is None:
            empty_since = now
        if now - empty_since < 12:
            continue
        busy = False
        if OBS is not None and OBS.connected:
            try:
                busy = bool(OBS.status.get("recording") or OBS.status.get("streaming"))
            except Exception:  # noqa: BLE001
                busy = False
        busy = busy or FINISH["state"] == "run"
        if busy:
            if not warned:
                print("Alle Fenster sind zu, aber OBS nimmt auf, streamt oder ein Spiel wird abgeschlossen. Highlight Desk bleibt an.")
                warned = True
            continue
        graceful_shutdown("alle Fenster geschlossen")
        return


def tls_prepare(cfg):
    """Erzeugt bei Bedarf das lokale Zertifikat (hd-tls) und liefert den SSL Kontext, sonst None (dann laeuft alles ueber HTTP)."""
    global TLS_CTX
    TLS_CTX = None
    if not cfg.get("https", True):
        return None
    tool = os.path.join(BASE, "hd-tls.exe" if os.name == "nt" else "hd-tls")
    if os.path.exists(tool):
        try:
            import subprocess
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
            dom = str(cfg.get("domain") or "").strip()
            args = [tool, "ensure", TLS_DIR] + (["domain=" + dom] if dom else [])
            r = subprocess.run(args, capture_output=True, text=True, timeout=20, **kw)
            if r.stdout.strip() in ("neu", "erneuert"):
                print("Zertifikat %s." % r.stdout.strip())
        except Exception as e:  # noqa: BLE001
            print("Zertifikat konnte nicht erneuert werden:", e)
    crt, key = os.path.join(TLS_DIR, "server.crt"), os.path.join(TLS_DIR, "server.key")
    if os.path.exists(crt) and os.path.exists(key):
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(crt, key)
            TLS_CTX = ctx
        except (ssl.SSLError, OSError) as e:
            print("HTTPS nicht moeglich, es wird HTTP genutzt:", e)
    return TLS_CTX


class Handler(BaseHTTPRequestHandler):
    server_version = "HighlightSystem/1.0"

    def setup(self):
        """Gleicher Port fuer HTTPS und HTTP: TLS wird erkannt. Unverschluesseltes gibt es nur vom eigenen PC (OBS), alles andere wird auf HTTPS umgeleitet."""
        if TLS_CTX is not None:
            sock = self.request
            sock.settimeout(10)
            first = sock.recv(1, socket.MSG_PEEK)
            if not first:
                raise ConnectionError("leer")
            if first[0] == 0x16:
                self.request = TLS_CTX.wrap_socket(sock, server_side=True)
            elif self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                data = sock.recv(4096, socket.MSG_PEEK)
                p = re.match(rb"[A-Z]+\s+(\S+)", data)
                if p and p.group(1).split(b"?")[0] in (b"/ca.crt", b"/zertifikat"):
                    self.request.settimeout(None)
                    super().setup()
                    return
                data = sock.recv(4096)
                m = re.search(rb"Host:\s*([^\r\n]+)", data, re.I)
                host = (m.group(1).decode("latin-1").strip() if m else "") or "localhost"
                loc = "https://%s%s" % (host, p.group(1).decode("latin-1") if p else "/")
                sock.sendall(("HTTP/1.1 301 Moved Permanently\r\nLocation: %s\r\nContent-Length: 0\r\nConnection: close\r\n\r\n" % loc).encode("latin-1"))
                raise ConnectionError("umgeleitet")
            self.request.settimeout(None)
        super().setup()

    def log_message(self, fmt, *args):  # ruhig bleiben
        pass

    def _send(self, code, body=b"", ctype="application/json; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        gz = False
        if len(body) > 1400 and ("text/" in ctype or "json" in ctype or "javascript" in ctype) and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            try:
                body = gzip.compress(body, 4)
                gz = True
            except OSError:
                pass
        self.send_response(code)
        if gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _session(self):
        # Seit 2.59.0 ohne Anmeldung: jedes Geraet im Netz ist Admin. Der alte Ablauf bleibt darunter stehen.
        return {"name": "Highlight Desk", "role": "admin", "token": ""}
        raw = self.headers.get("Cookie") or ""
        tok = ""
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE:
                tok = v
        if not tok:
            return None
        tok = sess_key(tok)
        with SESS_LOCK:
            se = SESSIONS.get(tok)
            if not se or se["exp"] < time.time():
                SESSIONS.pop(tok, None)
                return None
            se["exp"] = time.time() + SESSION_SECS
            if se["exp"] - SESSION_SECS - se.get("saved", 0) > 86400:
                save_sessions()
            u = USERS.get(se["user"])
        if not u:
            return None
        return {"name": u["name"], "role": u["role"], "token": tok}

    def _ip(self):
        return self.client_address[0]

    def _is_local(self):
        ip = self._ip()
        if ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            return True
        try:  # Aufruf ueber die eigene IP des Geraets zaehlt auch als lokal
            return ip == self.connection.getsockname()[0] or ip == "::ffff:" + self.connection.getsockname()[0]
        except (OSError, AttributeError):
            return False

    def _login_ok(self, u):
        tok = secrets.token_urlsafe(32)
        with SESS_LOCK:
            SESSIONS[sess_key(tok)] = {"user": u["name"].lower(), "exp": time.time() + SESSION_SECS}
            save_sessions()
        sec = "; Secure" if isinstance(self.request, ssl.SSLSocket) else ""
        return {"Set-Cookie": "%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d%s" % (COOKIE, tok, SESSION_SECS, sec)}

    def _json_body(self, body):
        try:
            d = json.loads(body or "{}")
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    def _auth_post(self, path, body, me):
        """Anmeldung, Benutzerverwaltung. Gibt True zurueck, wenn die Anfrage behandelt wurde."""
        d = self._json_body(body)
        if path == "/api/setup":
            with USERS_LOCK:
                if USERS:
                    self._send(403, json.dumps({"ok": False, "error": "Es gibt schon Benutzer."}))
                elif not self._is_local():
                    self._send(403, json.dumps({"ok": False, "error": "Die Ersteinrichtung geht nur am Laptop (localhost)."}))
                else:
                    name, pw = str(d.get("user", "")).strip(), str(d.get("password", ""))
                    if not NAME_RE.match(name) or len(pw) < 8:
                        self._send(400, json.dumps({"ok": False, "error": "Name 2 bis 32 Zeichen, Passwort mindestens 8 Zeichen."}))
                    else:
                        u = make_user(name, pw, "admin")
                        USERS[name.lower()] = u
                        save_users()
                        self._send(200, json.dumps({"ok": True}), headers=self._login_ok(u))
            return True
        if path == "/api/login":
            name, pw = str(d.get("user", "")).strip(), str(d.get("password", ""))
            key = (self._ip(), name.lower())
            now = time.time()
            recent = [t for t in FAILS.get(key, []) if now - t < 300]
            FAILS[key] = recent
            if len(recent) >= 5:
                self._send(429, json.dumps({"ok": False, "error": "Zu viele Versuche. Bitte 5 Minuten warten."}))
                return True
            u = USERS.get(name.lower())
            good = check_pw(u, pw) if u else (hash_pw(pw, b"x" * 16) and False)
            if not good:
                recent.append(now)
                time.sleep(0.6)
                self._send(401, json.dumps({"ok": False, "error": "Benutzer oder Passwort falsch."}))
            else:
                FAILS.pop(key, None)
                self._send(200, json.dumps({"ok": True, "user": u["name"], "role": u["role"]}), headers=self._login_ok(u))
            return True
        if path == "/api/logout":
            if me:
                with SESS_LOCK:
                    SESSIONS.pop(me["token"], None)
                    save_sessions()
            self._send(200, json.dumps({"ok": True}), headers={"Set-Cookie": "%s=; Path=/; HttpOnly; Max-Age=0" % COOKIE})
            return True
        if path == "/api/password":
            u = USERS.get(me["name"].lower())
            new = str(d.get("new", ""))
            if not check_pw(u, str(d.get("old", ""))):
                self._send(400, json.dumps({"ok": False, "error": "Das alte Passwort stimmt nicht."}))
            elif len(new) < 8:
                self._send(400, json.dumps({"ok": False, "error": "Das neue Passwort braucht mindestens 8 Zeichen."}))
            else:
                with USERS_LOCK:
                    USERS[u["name"].lower()] = make_user(u["name"], new, u["role"])
                    save_users()
                drop_sessions(u["name"])
                self._send(200, json.dumps({"ok": True}), headers=self._login_ok(USERS[u["name"].lower()]))
            return True
        if path.startswith("/api/users"):
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
                return True
            name = str(d.get("name", "")).strip()
            key = name.lower()
            err = ""
            with USERS_LOCK:
                if path == "/api/users":
                    pw, role = str(d.get("password", "")), d.get("role") if d.get("role") in ("admin", "operator", "trainer") else "operator"
                    if not NAME_RE.match(name):
                        err = "Name: 2 bis 32 Zeichen (Buchstaben, Zahlen, Leerzeichen, . _ -)."
                    elif key in USERS:
                        err = "Den Benutzer gibt es schon."
                    elif len(pw) < 8:
                        err = "Das Passwort braucht mindestens 8 Zeichen."
                    else:
                        USERS[key] = make_user(name, pw, role)
                elif path == "/api/users/update":
                    u = USERS.get(key)
                    if not u:
                        err = "Benutzer nicht gefunden."
                    else:
                        role = d.get("role")
                        pw = str(d.get("password", ""))
                        if role in ("admin", "operator", "trainer") and role != u["role"]:
                            if u["role"] == "admin" and admin_count() <= 1:
                                err = "Es muss mindestens ein Admin bleiben."
                            else:
                                u["role"] = role
                        if not err and pw:
                            if len(pw) < 8:
                                err = "Das Passwort braucht mindestens 8 Zeichen."
                            else:
                                USERS[key] = make_user(u["name"], pw, u["role"])
                                drop_sessions(u["name"])
                elif path == "/api/users/delete":
                    u = USERS.get(key)
                    if not u:
                        err = "Benutzer nicht gefunden."
                    elif key == me["name"].lower():
                        err = "Du kannst dich nicht selbst loeschen."
                    elif u["role"] == "admin" and admin_count() <= 1:
                        err = "Es muss mindestens ein Admin bleiben."
                    else:
                        del USERS[key]
                        drop_sessions(name)
                else:
                    err = "Unbekannt."
                if not err:
                    save_users()
            if err:
                self._send(400, json.dumps({"ok": False, "error": err}))
            else:
                self._send(200, json.dumps({"ok": True}))
            return True
        return False

    def _obs_payload(self):
        if OBS is None:
            return {"connected": False, "recording": False, "paused": False, "durationMs": 0, "replay": False,
                    "virtualcam": False, "streaming": False, "scene": "", "scenes": [], "serverTime": now_ms()}
        return OBS.snapshot()

    def _send_clip(self, fp):
        size = os.path.getsize(fp)
        ext = os.path.splitext(fp)[1].lower()
        ctype = {".mp4": "video/mp4", ".mov": "video/quicktime", ".mkv": "video/x-matroska", ".webm": "video/webm", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}.get(ext, "application/octet-stream")
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        code = 200
        if rng and rng.startswith("bytes="):
            try:
                a, b = rng[6:].split("-", 1)
                if a == "":
                    start = max(0, size - int(b))
                else:
                    start = int(a)
                    if b:
                        end = min(size - 1, int(b))
                code = 206
            except ValueError:
                start, end = 0, size - 1
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", "bytes */%d" % size)
            self.end_headers()
            return
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            with open(fp, "rb") as fh:
                fh.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = fh.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (OSError, ConnectionError):
            pass

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in POLL_ALIVE:  # Trainer Tablets und OBS Seiten haben kein hd-health.js, ihre Abfragen zaehlen als offenes Fenster
            alive_ping("poll:%s:%s" % (self.client_address[0], self.headers.get("User-Agent", "")[:80]))
        if path.startswith("/sd/"):
            parts = path.split("/")[2:]
            tk = sd_token()
            if not (tk and parts and secrets.compare_digest(parts[0].encode('utf-8', 'replace'), tk.encode())):
                time.sleep(0.4)
                self._send(401, json.dumps({"ok": False, "error": "Zugang falsch oder ausgeschaltet"}))
                return
            ok, msg = sd_command(parts[1:])
            self._send(200 if ok else 400, json.dumps({"ok": ok, "msg": msg, "alive": time.time() - TAGGER_SEEN[0] < 6}), headers={"Cache-Control": "no-store"})
            return
        if path in ("/login", "/users"):
            self._send(302, b"", "text/plain", headers={"Location": "/"})
            return
        me = self._session()
        if path not in PUBLIC_GET and not path.startswith("/sponsor-logo/") and not (TRAINER_OPEN and path in TRAINER_PUBLIC) and not me:
            if path in PAGES or path == "/users":
                self._send(302, b"", "text/plain", headers={"Location": "/login?next=" + path})
            else:
                self._send(401, json.dumps({"ok": False, "error": "Nicht angemeldet"}))
            return
        if me and me["role"] == "trainer" and path not in TRAINER_GET:
            if path in PAGES or path == "/users":
                self._send(302, b"", "text/plain", headers={"Location": "/trainer"})
            else:
                self._send(403, json.dumps({"ok": False, "error": "Fuer Trainer nicht freigegeben."}))
            return
        if path in ("/", "/tagger") and me and me["role"] in ("admin", "operator") and PREP_PENDING[0] and not CFG.get("demo"):
            ua = (self.headers.get("User-Agent") or "").lower()
            if not any(k in ua for k in ("mobi", "android", "iphone", "ipad")):
                PREP_PENDING[0] = False
                self._send(302, b"", "text/plain", headers={"Location": "/vorbereitung?start=1"})
                return
        if path == "/api/alive":
            q = parse_qs(urlparse(self.path).query)
            ua = (self.headers.get("User-Agent") or "").lower()
            if not any(k in ua for k in ("mobi", "android", "iphone", "ipad")):
                alive_ping((q.get("id") or [""])[0][:40], bool(q.get("bye")))
            self._send(200, b"{}")
        elif path == "/zertifikat":
            host = (self.headers.get("Host") or "").strip() or "IP-DES-PCS"
            html = ZERT_HTML.replace("__HOST__", host.replace("<", "").replace(">", "").replace('"', ""))
            self._send(200, html, "text/html; charset=utf-8")
        elif path == "/ca.crt":
            try:
                with open(os.path.join(TLS_DIR, "ca.crt"), "rb") as f:
                    self._send(200, f.read(), "application/x-x509-ca-cert", headers={"Content-Disposition": 'attachment; filename="Highlight-Desk-Zertifikat.crt"'})
            except OSError:
                self._send(404, "Kein Zertifikat vorhanden", "text/plain; charset=utf-8")
        elif path == "/api/auth":
            self._send(200, json.dumps({"user": me["name"] if me else None, "role": me["role"] if me else None,
                                        "setup": (not USERS) and self._is_local(), "nousers": not USERS, "version": VERSION}))
        elif path == "/api/users":
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                with USERS_LOCK:
                    self._send(200, json.dumps([{"name": u["name"], "role": u["role"]} for u in USERS.values()]))
        elif path == "/trainer.webmanifest":
            self._send(200, json.dumps({"name": "Highlight Desk Analyse", "short_name": "Analyse", "start_url": "/trainer", "scope": "/",
                                        "display": "fullscreen", "orientation": "any", "background_color": "#0a0e0c", "theme_color": "#0a0e0c",
                                        "icons": [{"src": "/trainer-icon.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}]}),
                       "application/manifest+json")
        elif path.startswith("/anleitung-bild/"):
            nm = os.path.basename(path[len("/anleitung-bild/"):])
            try:
                if not nm.lower().endswith((".jpg", ".png")):
                    raise OSError
                with open(os.path.join(RES, "anleitung", nm), "rb") as f:
                    self._send(200, f.read(), "image/png" if nm.lower().endswith(".png") else "image/jpeg", headers={"Cache-Control": "max-age=3600"})
            except OSError:
                self._send(404, "Bild fehlt", "text/plain; charset=utf-8")
        elif path == "/trainer-icon.png":
            try:
                with open(os.path.join(RES, "trainer-icon.png"), "rb") as f:
                    self._send(200, f.read(), "image/png")
            except OSError:
                self._send(404, "kein Icon", "text/plain; charset=utf-8")
        elif path in PAGES and any(m[3] == path and m[2] == "page" and not modules_state().get(m[0], True) for m in MODULES):
            self._send(200, DISABLED_PAGE, "text/html; charset=utf-8")
        elif path in PAGES:
            try:
                with open(os.path.join(RES, PAGES[path]), "rb") as f:
                    page = f.read()
                if path not in ("/scoreboard", "/info", "/fx", "/sponsor", "/users", "/trainer", "/analyse"):
                    page = page.replace(b"</body>", b'<script src="/hd-health.js"></script></body>', 1)
                if path not in ("/scoreboard", "/info", "/fx", "/sponsor", "/analyse"):
                    try:  # Broadcast Design fuer alle Bedienseiten, nach dem eigenen CSS der Seite
                        with open(os.path.join(RES, "hd-broadcast.css"), "rb") as f:
                            page = page.replace(b"</head>", b"<style>" + f.read() + b"</style></head>", 1)
                    except OSError:
                        pass
                self._send(200, page, "text/html; charset=utf-8")
            except OSError:
                self._send(404, "Datei fehlt: " + PAGES[path], "text/plain; charset=utf-8")
        elif path in ("/logo/h", "/logo/a"):
            f = os.path.join(DATA_DIR, "logo-%s.png" % path[-1])
            try:
                with open(f, "rb") as fh:
                    self._send(200, fh.read(), "image/png")
            except OSError:
                self._send(404, "kein Logo", "text/plain; charset=utf-8")
        elif path == "/hd-health.js":
            try:
                with open(os.path.join(RES, "hd-health.js"), "rb") as f:
                    self._send(200, f.read(), "application/javascript; charset=utf-8")
            except OSError:
                self._send(404, "", "text/plain")
        elif path == "/api/health":
            self._send(200, json.dumps(health_info(OBS.snapshot() if OBS is not None else None)))
        elif path == "/api/tag/inbox":
            items = inbox_claim()
            with STATE_LOCK:
                try:
                    st = json.loads(STATE_TEXT or "{}")
                except ValueError:
                    st = {}
            self._send(200, json.dumps({"items": items, "epoch": st.get("epoch") or 0, "cfgRev": st.get("cfgRev") or 0, "dd": st.get("dd"), "ddRev": st.get("ddRev") or 0, "now": now_ms()}))
        elif path == "/api/tag/status":
            with INBOX_LOCK:
                pend = len(INBOX)
            self._send(200, json.dumps({"alive": time.time() - TAGGER_SEEN[0] < 6, "pending": pend, "now": now_ms()}))
        elif path == "/api/transfer/export":
            q = parse_qs(urlparse(self.path).query)
            ws = (q.get("settings") or ["0"])[0] == "1" and bool(me and me["role"] == "admin")
            self._send(200, transfer_build(ws), "application/octet-stream", headers={"Content-Disposition": 'attachment; filename="Highlight-Desk-Export-%s.hdexport"' % time.strftime("%Y-%m-%d")})
        elif path == "/api/backups":
            self._send(200, json.dumps({"items": list_backups()}))
        elif path == "/api/backup/get":
            nm = (parse_qs(urlparse(self.path).query).get("name") or [""])[0]
            if re.match(r"^state-[0-9a-z\-]+\.json$", nm):
                try:
                    with open(os.path.join(BACKUP_DIR, nm), "rb") as f:
                        self._send(200, f.read(), "application/json", headers={"Content-Disposition": 'attachment; filename="%s"' % nm})
                except OSError:
                    self._send(404, "", "text/plain")
            else:
                self._send(400, "", "text/plain")
        elif path == "/api/sd":
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                pgs = sd_pages()
                allk = [k for p in pgs for k in p["keys"] if k["kind"] != "back"]
                n_ic = sum(1 for k in allk if os.path.isfile(os.path.join(BASE, "streamdeck", sd_icon(k) + ".png")))
                self._send(200, json.dumps({"token": sd_token(), "icons": n_ic, "keys": len(allk), "pages": pgs}), headers={"Cache-Control": "no-store"})
        elif path == "/api/sd/profile":
            tk = sd_token()
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            elif not tk:
                self._send(400, json.dumps({"ok": False, "error": "Bitte zuerst einen Zugang erzeugen."}))
            else:
                host = (self.headers.get("Host") or "").strip()
                host = host if re.fullmatch(r"[A-Za-z0-9.\-\[\]:]{1,80}", host) else "localhost:%s" % CFG.get("port", 8765)
                base = ("https://" if isinstance(self.connection, ssl.SSLSocket) else "http://") + host
                if self._is_local():
                    # Stream Deck auf diesem PC: einfaches http ueber localhost, kein Zertifikat noetig
                    base = "http://localhost:%s" % CFG.get("port", 8765)
                self._send(200, sd_profile(base, tk), "application/octet-stream", headers={"Content-Disposition": 'attachment; filename="Highlight-Desk-Football.streamDeckProfile"', "Cache-Control": "no-store"})
        elif path == "/api/hub":
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                self._send(200, json.dumps(hub_public()))
        elif path == "/api/hub/games":
            d = hub_settings()
            if not me:
                self._send(403, json.dumps({"ok": False, "error": "Nicht angemeldet."}))
            elif not (d["url"] and d["token"]):
                self._send(200, json.dumps({"ok": False, "error": "Adresse und Token fehlen noch."}))
            else:
                code, r = _hub_call(d, "GET", "/live/games")
                self._send(200, json.dumps({"ok": code == 200, "error": r.get("error", "") if code != 200 else "", "games": r.get("games", []), "club": r.get("club", "")}))
        elif path == "/api/cam":
            self._send(200, json.dumps(cam_public()), headers={"Cache-Control": "no-store"})
        elif path == "/api/tech":
            q = parse_qs(urlparse(self.path).query)
            self._send(200, json.dumps(tech_public((q.get("short") or ["0"])[0] == "1")), headers={"Cache-Control": "no-store"})
        elif path == "/api/prep":
            self._send(200, json.dumps(prep_load()))
        elif path == "/api/kommentator":
            self._send(200, json.dumps(kom_load()))
        elif path == "/api/clubs":
            self._send(200, json.dumps(clubs_load()))
        elif path.startswith("/club-logo/"):
            try:
                with open(club_logo_path(path.rsplit("/", 1)[-1].replace(".png", "")), "rb") as fh:
                    self._send(200, fh.read(), "image/png")
            except OSError:
                self._send(404, "kein Logo", "text/plain; charset=utf-8")
        elif path == "/api/lineup":
            self._send(200, json.dumps(lineup_info()))
        elif path == "/api/fx":
            self._send(200, json.dumps(fx_state()))
        elif path == "/api/playercards":
            m = OBS.replay_map() if OBS is not None else {}
            out = {}
            for k, v in list(m.items())[-400:]:
                c = player_card(k, (v or {}).get("info") or {})
                if c:
                    out[k] = c
            self._send(200, json.dumps(out))
        elif path == "/api/playercard":
            qs = parse_qs(urlparse(self.path).query)
            uid = (qs.get("uid") or [""])[0]
            rec = OBS.replay_map().get(uid) if OBS is not None else None
            self._send(200, json.dumps({"card": player_card(uid, (rec or {}).get("info") or {})}))
        elif path == "/api/sponsor":
            self._send(200, json.dumps(sponsor_public()), headers={"Cache-Control": "no-store"})
        elif path.startswith("/sponsor-logo/"):
            sid = re.sub(r"[^a-z0-9]", "", path.rsplit("/", 1)[-1])[:16]
            sp = next((x for x in sponsor_load()["sponsors"] if x["id"] == sid), None)
            try:
                if not sp or not sp.get("logo"):
                    raise OSError
                with open(sponsor_logo_path(sid, sp["logo"]), "rb") as fh:
                    self._send(200, fh.read(), {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}.get(sp["logo"], "image/png"), headers={"Cache-Control": "public, max-age=31536000, immutable"})
            except OSError:
                self._send(404, "kein Logo", "text/plain; charset=utf-8")
        elif path == "/api/sponsoren":
            d = sponsor_load()
            d["obs"] = {"source": (CFG.get("obs") or {}).get("sponsor_source") or "Highlight-Sponsor", "ready": bool(OBS and getattr(OBS, "sponsor_ready", False)), "connected": bool(OBS and OBS.connected)}
            d["running"] = SPONSOR_RT["scene"]
            self._send(200, json.dumps(d))
        elif path == "/time":
            self._send(200, json.dumps({"t": now_ms()}))
        elif path == "/state":
            q = parse_qs(urlparse(self.path).query).get("v")
            with STATE_LOCK:
                ver = STATE_VER[0]
                txt = STATE_TEXT
            hd = {"X-State-Ver": str(ver)}
            if time.time() < PROBE_UNTIL[0]:
                hd["X-Probe"] = "1"
            if q and q[0] == str(ver):
                hd["X-State-Same"] = "1"
                self._send(200, "", "application/json", headers=hd)
            else:
                self._send(200, txt, headers=hd)
        elif path == "/api/obs":
            self._send(200, json.dumps(self._obs_payload()))
        elif path in ("/api/viewer/hdspiel", "/api/viewer/pack"):
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            rec = os.path.basename((q.get("rec") or [""])[0])
            if rec and not os.path.isfile(os.path.join(record_dir_path(), rec)):
                self._send(404, "Aufnahme nicht gefunden", "text/plain; charset=utf-8")
                return
            txt, stem = viewer_json(rec)
            body_b = txt.encode("utf-8")
            if path == "/api/viewer/hdspiel":
                self._send(200, body_b, "application/json; charset=utf-8", headers={"Content-Disposition": "attachment; filename*=UTF-8''" + urllib.parse.quote(stem + ".hdspiel")})
                return
            if not rec:
                self._send(400, "Keine Aufnahme gewaehlt", "text/plain; charset=utf-8")
                return
            vid_path = os.path.join(record_dir_path(), rec)
            vid_ext = os.path.splitext(rec)[1].lower()
            jid = (q.get("job") or [""])[0]
            if jid:
                jb = VJOBS.get(jid)
                if not jb or jb.get("state") != "done" or not os.path.isfile(jb.get("file", "")):
                    self._send(404, "Paket nicht bereit", "text/plain; charset=utf-8")
                    return
                vid_path, vid_ext = jb["file"], ".mp4"
                body_b = json.dumps(dict(json.loads(txt), video=stem + ".mp4"), ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(stem + " Viewer und Spiel.zip"))
            self.send_header("Connection", "close")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.close_connection = True
            try:
                viewer_pack(self.wfile, stem, body_b, vid_path, vid_ext, (q.get("for") or ["h"])[0])
            except (OSError, ConnectionError):
                pass
            if jid:
                try:
                    os.remove(vid_path)
                except OSError:
                    pass
                VJOBS.pop(jid, None)
            return
        elif path == "/api/finish":
            self._send(200, json.dumps(finish_info()))
        elif path == "/api/viewer/job":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            jb = VJOBS.get((q.get("id") or [""])[0])
            if not jb:
                self._send(200, json.dumps({"ok": False, "state": "error", "msg": "Unbekannter Auftrag."}))
            else:
                self._send(200, json.dumps({"ok": True, "state": jb.get("state"), "pct": jb.get("pct", 0), "msg": jb.get("msg", ""), "size": jb.get("size", 0), "enc": jb.get("enc", "")}))
        elif path == "/api/netinfo":
            cfgn = CFG or {}
            port_n = int(cfgn.get("port", 8765) or 8765)
            ips = all_ips()
            urls = []
            for i in ips:
                urls.append(("https://%s/" % i) if SHORT["https"] else "%s://%s:%d/" % ("https" if TLS_CTX is not None else "http", i, port_n))
            dom = str(cfgn.get("domain") or "")
            self._send(200, json.dumps({"ok": True, "lan": bool(cfgn.get("lan")), "https": TLS_CTX is not None, "short": SHORT["https"], "port": port_n,
                                        "domain": dom, "domainOk": bool(domain_url_host(cfgn)), "ips": ips, "main": lan_ip(), "urls": urls}))
        elif path == "/api/viewer/terms":
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            if (q.get("info") or [""])[0]:
                inf = terms_info()
                inf["fuer"] = club_short(inf["heim"])
                self._send(200, json.dumps(inf))
            else:
                self._send(200, terms_social((q.get("fuer") or [""])[0]).encode("utf-8"), "text/plain; charset=utf-8")
        elif path == "/api/viewer/files":
            self._send(200, json.dumps({"ok": True, "folder": viewer_dir(), "files": [{"name": n, "size": z} for n, z in viewer_files()]}))
        elif path == "/api/recordings":
            ffx = find_ffmpeg()
            self._send(200, json.dumps({"ok": True, "folder": record_dir_path(), "items": list_recordings(), "ffmpeg": bool(ffx), "gpu": gpu_encoder(ffx) if ffx else ""}))
        elif path == "/api/replay/list":
            out = []
            if OBS is not None:
                for k, v in OBS.replay_map().items():
                    fp = v.get("path", "")
                    if os.path.exists(fp):
                        try:
                            mt = os.path.getmtime(fp)
                        except OSError:
                            mt = 0
                        out.append({"uid": k, "file": os.path.basename(fp), "mtime": mt, "info": v.get("info") or {}})
            out.sort(key=lambda x: -x["mtime"])
            self._send(200, json.dumps(out))
        elif path == "/api/analyse":
            a = dict(ANALYSE)
            a.pop("path", None)
            a["now"] = now_ms()
            self._send(200, json.dumps(a), headers={"Cache-Control": "no-store"})
        elif path == "/api/analyse/frame":
            fb = ANALYSE_FRAME.get("b") or b""
            if not fb or not ANALYSE.get("active"):
                self._send(404, "kein Bild", "text/plain; charset=utf-8")
            else:
                self._send(200, fb, "image/jpeg")
        elif path == "/api/aclip":
            fp = ANALYSE.get("path") if ANALYSE.get("active") else ""
            if not fp or not os.path.exists(fp):
                self._send(404, "kein Clip", "text/plain; charset=utf-8")
            else:
                self._send_clip(fp)
        elif path == "/api/air/state":
            st = dict(OBS.air_state) if OBS is not None else {"active": False}
            st["server"] = now_ms()
            self._send(200, json.dumps(st))
        elif path == "/api/clip":
            qs = parse_qs(urlparse(self.path).query)
            uid = (qs.get("uid") or [""])[0]
            rec = OBS.replay_map().get(uid) if OBS is not None else None
            fp = (rec or {}).get("path", "")
            if not rec or not os.path.exists(fp):
                self._send(404, "Clip nicht gefunden", "text/plain; charset=utf-8")
            else:
                self._send_clip(fp)
        elif path == "/api/music":
            names = []
            try:
                for fn in sorted(os.listdir(os.path.join(BASE, "Musik"))):
                    if os.path.splitext(fn)[1].lower() in (".mp3", ".wav", ".m4a", ".ogg"):
                        names.append(fn)
            except OSError:
                pass
            self._send(200, json.dumps({"files": names}))
        elif path == "/api/musicfile":
            qs = parse_qs(urlparse(self.path).query)
            fn = os.path.basename((qs.get("f") or [""])[0])
            fp = os.path.join(BASE, "Musik", fn)
            if not fn or not os.path.isfile(fp) or os.path.splitext(fn)[1].lower() not in (".mp3", ".wav", ".m4a", ".ogg"):
                self._send(404, "Titel nicht gefunden", "text/plain; charset=utf-8")
            else:
                self._send_clip(fp)
        elif path == "/api/modules":
            ms = modules_state()
            self._send(200, json.dumps({"modules": ms, "admin": bool(me and me["role"] == "admin"),
                                        "items": [{"key": k, "name": n, "kind": kd} for k, n, kd, _r in MODULES]}))
        elif path == "/api/obs/ws":
            if not me or me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                oc = CFG.get("obs") or {}
                self._send(200, json.dumps({"ok": True, "password": str(oc.get("password", "")), "port": int(oc.get("port", 4455) or 4455),
                                            "connected": bool(OBS is not None and OBS.connected), "enabled": bool(oc.get("enabled", True))}))
        elif path == "/api/folders/list":
            if not me or me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                qs = parse_qs(urlparse(self.path).query)
                self._send(200, json.dumps(folders_list((qs.get("path") or [""])[0])))
        elif path == "/api/folders":
            if not me or me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                st_ = folders_state(); st_["ok"] = True
                self._send(200, json.dumps(st_))
        elif path == "/api/trim/ok":
            self._send(200, json.dumps(dict(ffmpeg_info(), ffmpeg=bool(find_ffmpeg()))))
        elif path == "/api/trim":
            qs = parse_qs(urlparse(self.path).query)
            uid = (qs.get("uid") or [""])[0]
            rec = OBS.replay_map().get(uid) if OBS is not None else None
            fp = (rec or {}).get("path", "")
            ff = find_ffmpeg()
            try:
                t0 = max(0.0, float((qs.get("i") or ["0"])[0])); t1 = float((qs.get("o") or ["0"])[0])
            except ValueError:
                t0, t1 = 0.0, 0.0
            if not rec or not os.path.exists(fp):
                self._send(404, "Clip nicht gefunden", "text/plain; charset=utf-8")
            elif not ff or t1 - t0 < 0.2:
                self._send(400, "ffmpeg fehlt oder Zeiten ungueltig", "text/plain; charset=utf-8")
            else:
                import subprocess
                out = os.path.join(BASE, "daten", "trim-%s.mp4" % secrets.token_hex(4))
                try:
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    base = [ff, "-y", "-nostdin", "-v", "error", "-ss", "%.3f" % t0, "-i", fp, "-t", "%.3f" % (t1 - t0)]
                    tail = ["-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
                    r = None
                    if nvenc_ok(ff):  # Grafikkarte (Nvidia) ist viel schneller als der Prozessor
                        r = run_quiet(base + ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "19", "-b:v", "0"] + tail, 300)
                        if r.returncode != 0 or not os.path.exists(out):
                            r = None
                    if r is None:
                        r = run_quiet(base + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"] + tail, 300)
                    if r.returncode != 0 or not os.path.exists(out):
                        self._send(500, (r.stderr or b"ffmpeg Fehler")[-300:], "text/plain; charset=utf-8")
                    else:
                        with open(out, "rb") as fh:
                            data = fh.read()
                        self._send(200, data, "video/mp4")
                except Exception as e:
                    self._send(500, str(e), "text/plain; charset=utf-8")
                finally:
                    try:
                        os.remove(out)
                    except OSError:
                        pass
        elif path == "/api/backgrounds":
            self._send(200, json.dumps(bg_list()))
        elif path == "/api/bg":
            bid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            fp = bg_file(bid)
            try:
                with open(fp, "rb") as fh:
                    self._send(200, fh.read(), "image/jpeg")
            except OSError:
                self._send(404, "kein Bild", "text/plain; charset=utf-8")
        elif path == "/api/templates":
            try:
                with open(os.path.join(DATA_DIR, "templates.json"), "r", encoding="utf-8") as f:
                    self._send(200, f.read())
            except OSError:
                self._send(200, "[]")
        elif path == "/api/replays":
            out = {}
            if OBS is not None:
                for k, v in OBS.replay_map().items():
                    if os.path.exists(v.get("path", "")):
                        out[k] = os.path.basename(v["path"])
            self._send(200, json.dumps(out))
        elif path == "/api/preview":
            qs = parse_qs(urlparse(self.path).query)
            try:
                w = int((qs.get("w") or ["640"])[0])
                qlt = int((qs.get("q") or ["50"])[0])
            except ValueError:
                w, qlt = 640, 50
            img = None
            if OBS is not None and OBS.connected:
                try:
                    img = OBS.screenshot(w, qlt)
                except Exception:  # noqa: BLE001
                    img = None
            if img:
                self._send(200, img, "image/jpeg")
            else:
                self._send(503, "keine Vorschau", "text/plain; charset=utf-8")
        elif path == "/favicon.ico":
            self._send(204)
        else:
            self._send(404, "Nicht gefunden", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def _fix_video(self, length):
        """Nimmt ein im Browser aufgenommenes MP4 entgegen und gibt es mit Laufzeit und Zeitleiste zurueck."""
        import subprocess
        tmp = os.path.join(BASE, "daten", "fix-%s" % secrets.token_hex(4))
        src, dst = tmp + "-in.mp4", tmp + "-out.mp4"
        try:
            os.makedirs(os.path.dirname(tmp), exist_ok=True)
            left = length
            with open(src, "wb") as fh:
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    fh.write(chunk)
                    left -= len(chunk)
            ok = False
            ff = find_ffmpeg()
            if ff:
                try:
                    r = run_quiet([ff, "-y", "-nostdin", "-v", "error", "-i", src, "-c", "copy", "-movflags", "+faststart", dst], 120)
                    ok = r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 1000
                except Exception:
                    ok = False
            if not ok:
                try:
                    import mp4fix
                    with open(src, "rb") as fh:
                        raw = fh.read()
                    out = mp4fix.fix_fmp4(raw)
                    if out:
                        with open(dst, "wb") as fh:
                            fh.write(out)
                        ok = True
                except Exception as e:
                    print("MP4 Korrektur fehlgeschlagen:", e)
            fp = dst if ok else src
            with open(fp, "rb") as fh:
                data = fh.read()
            self._send(200, data, "video/mp4", {"X-Fixed": "1" if ok else "0"})
        except Exception as e:
            self._send(500, str(e), "text/plain; charset=utf-8")
        finally:
            for f in (src, dst):
                try:
                    os.remove(f)
                except OSError:
                    pass

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        if path == "/api/fix":
            me0 = self._session()
            if not me0 or me0["role"] == "trainer":
                self.close_connection = True
                self._send(401, json.dumps({"ok": False}))
                return
            self._fix_video(length)
            return
        if path == "/api/viewer/upload":
            me0 = self._session()
            if not me0 or me0["role"] == "trainer":
                self.close_connection = True
                self._send(401, json.dumps({"ok": False}))
                return
            q0 = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            nm = os.path.basename((q0.get("name") or [""])[0]).strip().strip(".")
            nm = re.sub(r'[\\/:*?"<>|]', "_", nm)
            if not nm:
                self.close_connection = True
                self._send(400, json.dumps({"ok": False, "error": "Dateiname fehlt"}))
                return
            dst = os.path.join(viewer_dir(), nm)
            tmpf = dst + ".part"
            try:
                left = length
                with open(tmpf, "wb") as fh:
                    while left > 0:
                        chunk = self.rfile.read(min(1 << 20, left))
                        if not chunk:
                            break
                        fh.write(chunk)
                        left -= len(chunk)
                if left > 0:
                    os.remove(tmpf)
                    self._send(400, json.dumps({"ok": False, "error": "Upload unvollstaendig"}))
                    return
                os.replace(tmpf, dst)
                self._send(200, json.dumps({"ok": True, "name": nm}))
            except OSError as e:
                self._send(500, json.dumps({"ok": False, "error": str(e)}))
            return
        body = self.rfile.read(length).decode("utf-8") if length else ""
        me = self._session()
        if me and me["role"] == "trainer" and path not in ("/api/logout", "/api/password"):
            self._send(403, json.dumps({"ok": False, "error": "Fuer Trainer nicht freigegeben."}))
            return
        if path in ("/api/login", "/api/setup"):
            self._auth_post(path, body, me)
            return
        if path == "/api/alive":
            q = parse_qs(urlparse(self.path).query)
            ua = (self.headers.get("User-Agent") or "").lower()
            if not any(k in ua for k in ("mobi", "android", "iphone", "ipad")):
                alive_ping((q.get("id") or [""])[0][:40], bool(q.get("bye")))
            self._send(200, b"{}")
            return
        if not me:
            self._send(401, json.dumps({"ok": False, "error": "Nicht angemeldet"}))
            return
        if path in ("/api/logout", "/api/password") or path.startswith("/api/users"):
            self._auth_post(path, body, me)
            return
        if path == "/api/obs/ws":
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
                return
            d = self._json_body(body)
            pw = str(d.get("password", "")).strip()
            try:
                port = int(d.get("port") or 0)
            except (TypeError, ValueError):
                port = 0
            if not pw or len(pw) > 64 or any(ord(c) < 32 for c in pw):
                self._send(200, json.dumps({"ok": False, "error": "Passwort fehlt oder ist ungueltig (1 bis 64 Zeichen)."}))
                return
            if port and not (1024 <= port <= 65535):
                self._send(200, json.dumps({"ok": False, "error": "Port muss zwischen 1024 und 65535 liegen."}))
                return
            ok, err, wrote = obs_ws_save(pw, port)
            self._send(200, json.dumps({"ok": ok, "error": err, "obsFileWritten": wrote}))
            return
        if path == "/api/folders/mkdir":
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
                return
            d = self._json_body(body)
            okm, errm = folders_mkdir(d.get("path"), d.get("name"))
            self._send(200, json.dumps({"ok": okm, "error": errm}))
            return
        if path == "/api/folders":
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
                return
            d = self._json_body(body)
            ok, err, moved = folders_save(d.get("replay"), d.get("record"), bool(d.get("move")))
            st_ = folders_state(); st_.update({"ok": ok, "error": err, "moved": moved})
            self._send(200, json.dumps(st_))
            return
        if path == "/api/modules":
            if me["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
                return
            try:
                d = json.loads(body or b"{}")
            except ValueError:
                d = {}
            modules_set(d if isinstance(d, dict) else {})
            self._send(200, json.dumps({"ok": True, "modules": modules_state()}))
            return
        if path == "/state":
            try:
                if store_state(body):
                    self._send(204)
                else:
                    with STATE_LOCK:
                        self._send(409, STATE_TEXT)
            except ValueError:
                self._send(400, json.dumps({"ok": False, "error": "kein gueltiges JSON"}))
        elif path == "/api/tag":
            d = self._json_body(body)
            kind = d.get("kind") if d.get("kind") in ("event", "undo") else "event"
            typ = re.sub(r"[^a-z0-9_]", "", str(d.get("type") or ""))[:20]
            side = d.get("side") if d.get("side") in ("h", "a") else "h"
            if kind == "event" and not typ:
                self._send(400, json.dumps({"ok": False, "error": "Ereignis fehlt"}))
            else:
                try:
                    ago = int(d.get("ago") or 0)
                except (ValueError, TypeError):
                    ago = 0
                cid = _txt(d.get("cid"), 24)
                if cid and cid in TAG_CIDS:
                    seq = TAG_CIDS[cid]
                else:
                    seq = inbox_add(kind, typ, side, _txt(d.get("p1"), 60), _txt(d.get("p2"), 60), ago)
                    if cid:
                        TAG_CIDS[cid] = seq
                        if len(TAG_CIDS) > 400:
                            for k in list(TAG_CIDS)[:200]:
                                TAG_CIDS.pop(k, None)
                self._send(200, json.dumps({"ok": True, "seq": seq, "alive": time.time() - TAGGER_SEEN[0] < 6}))
        elif path == "/api/health/ack":
            CRASH["pending"] = False
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/viewer/delete":
            d = self._json_body(body)
            nm = os.path.basename(str(d.get("name") or ""))
            fp = os.path.join(viewer_dir(), nm)
            if nm and not nm.startswith(("_", "~", ".")) and os.path.isfile(fp):
                try:
                    os.remove(fp)
                except OSError as e:
                    self._send(500, json.dumps({"ok": False, "error": str(e)}))
                    return
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/viewer/open":
            try:
                if os.name == "nt":
                    os.startfile(viewer_dir())  # noqa: S606
                    self._send(200, json.dumps({"ok": True}))
                else:
                    self._send(200, json.dumps({"ok": False, "error": "Nur unter Windows."}))
            except OSError as e:
                self._send(200, json.dumps({"ok": False, "error": str(e)}))
        elif path == "/api/finish":
            ok, err = finish_start(self._json_body(body))
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/lineup":
            try:
                lineup_save(self._json_body(body))
                self._send(200, json.dumps({"ok": True}))
            except OSError as e:
                self._send(200, json.dumps({"ok": False, "error": str(e)}))
        elif path == "/api/lineup/show":
            d = self._json_body(body)
            ok, err = lineup_show(d.get("side"), d.get("dur") if isinstance(d.get("dur"), (int, float)) else 12)
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/finish/cancel":
            FINISH["cancel"] = True
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/finish/open":
            try:
                os.startfile(FINISH["folder"])  # noqa: S606
                self._send(200, json.dumps({"ok": True}))
            except (OSError, AttributeError) as e:
                self._send(200, json.dumps({"ok": False, "error": str(e)}))
        elif path == "/api/viewer/prepare":
            d = self._json_body(body)
            jid, err = viewer_job_start(d.get("rec"), "klein" if d.get("quality") == "klein" else "mittel", bool(d.get("gpu")))
            self._send(200, json.dumps({"ok": bool(jid), "id": jid, "error": err}))
        elif path == "/api/viewer/cancel":
            jb = VJOBS.get(str(self._json_body(body).get("id") or ""))
            if jb:
                jb["cancel"] = True
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/chapters":
            d = self._json_body(body)
            ok, msg, outn = add_chapters(d.get("name"), d.get("chapters"), d.get("title"))
            self._send(200, json.dumps({"ok": ok, "error": msg, "file": outn, "folder": record_dir_path()}))
        elif path == "/api/backup/now":
            with STATE_LOCK:
                nm = make_backup(STATE_TEXT, "manuell")
            self._send(200, json.dumps({"ok": bool(nm), "name": nm}))
        elif path == "/api/backup/restore":
            ok, err = restore_backup(self._json_body(body).get("name"))
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/clubs":
            self._send(200, json.dumps({"ok": True, "data": clubs_save(self._json_body(body))}))
        elif path == "/api/clubs/logo":
            cid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            ok, err = False, ""
            try:
                data = self._json_body(body).get("data") or ""
                target = club_logo_path(cid)
                if not data:
                    if os.path.exists(target):
                        os.remove(target)
                    ok = True
                else:
                    raw = base64.b64decode(data.split(",", 1)[-1])
                    if len(raw) > 3 * 1024 * 1024 or not raw.startswith(b"\x89PNG"):
                        err = "Bild ungueltig oder zu gross"
                    else:
                        os.makedirs(DATA_DIR, exist_ok=True)
                        with open(target, "wb") as fh:
                            fh.write(raw)
                        ok = True
            except (ValueError, OSError) as e:
                err = str(e)
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/shutdown":
            if me["role"] != "admin" and not self._is_local():
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins oder direkt am Laptop."}))
                return
            d = self._json_body(body)
            nm, rec_stopped = graceful_shutdown("angefordert", bool(d.get("stopRecording")))
            self._send(200, json.dumps({"ok": True, "backup": nm, "recordingStopped": rec_stopped}))
        elif path == "/api/fussballde":
            d = self._json_body(body)
            ok, err, data = fussballde_fetch(d.get("url"), d.get("html") or "")
            self._send(200, json.dumps({"ok": ok, "error": err, "data": data}))
        elif path == "/api/sd/new":
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                t = secrets.token_hex(12)
                sd_token_set(t)
                self._send(200, json.dumps({"ok": True, "token": t}))
        elif path == "/api/sd/off":
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                sd_token_set("")
                self._send(200, json.dumps({"ok": True, "token": ""}))
        elif path == "/api/hub/select":
            if not me:
                self._send(403, json.dumps({"ok": False, "error": "Nicht angemeldet."}))
            else:
                x = self._json_body(body)
                dd_, err_ = hub_settings_save({"game_id": x.get("game_id"), "us_side": x.get("us_side")})
                self._send(200, json.dumps({"ok": dd_ is not None, "error": err_}))
        elif path == "/api/hub/save":
            if not (me and me["role"] == "admin"):
                self._send(403, json.dumps({"ok": False, "error": "Nur fuer Admins."}))
            else:
                dd_, err_ = hub_settings_save(self._json_body(body))
                self._send(200, json.dumps({"ok": dd_ is not None, "error": err_, "hub": hub_public()}))
        elif path == "/api/cam/settings":
            d_, err_ = cam_settings_save(self._json_body(body))
            self._send(200, json.dumps({"ok": d_ is not None, "error": err_}))
        elif path == "/api/cam/test":
            cam_refresh()
            self._send(200, json.dumps(cam_public()))
        elif path == "/api/cam/set":
            d0 = self._json_body(body)
            ok_, msg_ = cam_set(str(d0.get("key") or ""), str(d0.get("value") or ""))
            self._send(200, json.dumps({"ok": ok_, "error": msg_}))
        elif path == "/api/cam/preset":
            d0 = self._json_body(body)
            ok_, msg_ = cam_preset(str(d0.get("action") or ""), str(d0.get("name") or ""))
            self._send(200, json.dumps({"ok": ok_, "error": msg_, "settings": cam_settings()["presets"]}))
        elif path == "/api/tech/settings":
            self._send(200, json.dumps({"ok": True, "settings": tech_settings_save(self._json_body(body))}))
        elif path == "/api/transfer/inspect":
            self._send(200, json.dumps(transfer_inspect(self._json_body(body).get("data") or "")))
        elif path == "/api/transfer/import":
            d0 = self._json_body(body)
            self._send(200, json.dumps(transfer_import(d0.get("data") or "", "replace" if d0.get("mode") == "replace" else "merge",
                                                       bool(d0.get("settings")) and me["role"] == "admin")))
        elif path == "/api/sponsoren/save":
            self._send(200, json.dumps({"ok": True, "sponsor": sponsor_save(self._json_body(body))}))
        elif path == "/api/sponsoren/delete":
            sponsor_delete(str(self._json_body(body).get("id") or ""))
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/sponsoren/logo":
            d0 = self._json_body(body)
            ok, err = sponsor_set_logo(str(d0.get("id") or ""), d0.get("data") or "")
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/sponsoren/settings":
            self._send(200, json.dumps({"ok": True, "settings": sponsor_settings_save(self._json_body(body))}))
        elif path == "/api/probe":
            # Generalprobe: Scoreboards spielen 30 s lang alle Einblendungen mit Testdaten, danach eine Sponsor Einblendung
            PROBE_UNTIL[0] = time.time() + 6
            threading.Timer(32, lambda: sponsor_show("manual", force=True)).start()
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/sponsoren/show":
            d0 = self._json_body(body)
            SPONSOR_RT["token"] += 1
            SPONSOR_RT["scene"] = None
            ok, msg = sponsor_show("manual", str(d0.get("id") or "") or None, force=bool(d0.get("force", True)))
            self._send(200, json.dumps({"ok": ok, "msg": msg}))
        elif path == "/api/sponsoren/scene/save":
            self._send(200, json.dumps({"ok": True, "scene": scene_save(self._json_body(body))}))
        elif path == "/api/sponsoren/scene/delete":
            scene_delete(str(self._json_body(body).get("id") or ""))
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/sponsoren/scene/play":
            ok, msg = scene_play(str(self._json_body(body).get("id") or ""))
            self._send(200, json.dumps({"ok": ok, "msg": msg}))
        elif path == "/api/sponsoren/stop":
            sponsor_stop()
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/sponsoren/trigger":
            ok, msg = sponsor_trigger(str(self._json_body(body).get("event") or ""))
            self._send(200, json.dumps({"ok": ok, "msg": msg}))
        elif path == "/api/sponsoren/obs":
            ok, msg = (False, "OBS ist nicht verbunden.")
            if OBS is not None and OBS.connected:
                try:
                    OBS.setup_sponsor()
                    OBS.reload_browser_sources()
                    ok, msg = (bool(getattr(OBS, "sponsor_ready", False)), "OBS ist vorbereitet." if getattr(OBS, "sponsor_ready", False) else "Die Quelle konnte nicht angelegt werden.")
                except Exception as e:  # noqa: BLE001
                    ok, msg = False, str(e)
            self._send(200, json.dumps({"ok": ok, "msg": msg}))
        elif path == "/api/kommentator":
            cur, ok = kom_apply(self._json_body(body))
            self._send(200, json.dumps({"ok": ok, "data": cur}))
        elif path == "/api/update/install":
            me_ = self._session()
            if not me_ or me_["role"] != "admin":
                self._send(403, json.dumps({"ok": False, "error": "Nur Admins dürfen aktualisieren."}))
            else:
                ok_, err_ = update_install()
                self._send(200, json.dumps({"ok": ok_, "error": err_, "restart": ok_}))
        elif path == "/api/update/check":
            update_check()
            with UPD_LOCK:
                self._send(200, json.dumps({"ok": not UPD["err"], "error": UPD["err"], "latest": UPD["latest"], "version": VERSION}))
        elif path == "/api/obs/launch":
            threading.Thread(target=obs_autostart, args=(dict(CFG.get("obs") or {}, obs_autostart=True),), daemon=True).start()
            self._send(200, json.dumps({"ok": True, "msg": "OBS wird gestartet. Die Verbindung kommt nach ein paar Sekunden von selbst."}))
        elif path == "/api/prep/template":
            lst_, err_ = prep_template(self._json_body(body))
            self._send(200, json.dumps({"ok": lst_ is not None, "error": err_, "templates": lst_ or []}))
        elif path == "/api/prep":
            ok, err = prep_apply(self._json_body(body))
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/clubs/apply":
            d = self._json_body(body)
            ok, err = clubs_apply(d.get("side"), str(d.get("club") or ""), str(d.get("team") or ""))
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/logo":
            team = (parse_qs(urlparse(self.path).query).get("team") or [""])[0]
            ok, err = False, ""
            if team not in ("h", "a"):
                err = "Team fehlt"
            else:
                try:
                    data = json.loads(body or "{}").get("data") or ""
                    target = os.path.join(DATA_DIR, "logo-%s.png" % team)
                    if not data:
                        if os.path.exists(target):
                            os.remove(target)
                        ok = True
                    else:
                        raw = base64.b64decode(data.split(",", 1)[-1])
                        if len(raw) > 3 * 1024 * 1024 or not raw.startswith(b"\x89PNG"):
                            err = "Bild ungueltig oder zu gross"
                        else:
                            os.makedirs(DATA_DIR, exist_ok=True)
                            with open(target, "wb") as fh:
                                fh.write(raw)
                            ok = True
                    if ok:
                        # Der Server haelt die Logo Adresse im Spielstand selbst aktuell, damit der Stream sofort wechselt
                        try:
                            with STATE_LOCK:
                                st = json.loads(STATE_TEXT or "{}")
                            tm = st.setdefault("teams", {}).setdefault(team, {})
                            tm["logo"] = ("/logo/%s?v=%d" % (team, now_ms())) if data else ""
                            store_state(json.dumps(st, ensure_ascii=False))
                        except (ValueError, OSError):
                            pass
                except (ValueError, OSError) as e:
                    err = str(e)
            self._send(200, json.dumps({"ok": ok, "error": err}))
        elif path == "/api/record":
            try:
                action = json.loads(body or "{}").get("action")
            except ValueError:
                action = None
            ok = False
            if OBS is not None and OBS.connected and action in ("start", "stop"):
                ok = OBS.record(action)
            self._send(200, json.dumps({"ok": ok, "status": self._obs_payload()}))
        elif path == "/api/virtualcam":
            try:
                action = json.loads(body or "{}").get("action")
            except ValueError:
                action = None
            ok = False
            if OBS is not None and OBS.connected and action in ("start", "stop"):
                ok = OBS.virtualcam(action)
            self._send(200, json.dumps({"ok": ok, "status": self._obs_payload()}))
        elif path == "/api/stream":
            try:
                action = json.loads(body or "{}").get("action")
            except ValueError:
                action = None
            ok, reason = False, ""
            if OBS is not None and OBS.connected and action in ("start", "stop"):
                ok = OBS.stream(action)
                reason = getattr(OBS, "stream_error", "")
            else:
                reason = "OBS nicht verbunden"
            self._send(200, json.dumps({"ok": ok, "reason": reason, "status": self._obs_payload()}))
        elif path == "/api/scene":
            try:
                name = json.loads(body or "{}").get("name")
            except ValueError:
                name = None
            ok = False
            if OBS is not None and OBS.connected and name:
                try:
                    ok = OBS.set_scene(name)
                except Exception:  # noqa: BLE001
                    ok = False
            self._send(200, json.dumps({"ok": ok, "status": self._obs_payload()}))
        elif path == "/api/backgrounds":
            try:
                d = json.loads(body or "{}")
                act = d.get("action")
                lst = bg_list()
                name = str(d.get("name") or "").strip()[:40]
                if act == "add":
                    raw = base64.b64decode(str(d.get("data") or "").split(",", 1)[-1])
                    if not raw.startswith(b"\xff\xd8") or len(raw) > 6 * 1024 * 1024 or len(lst) >= 40 or not name:
                        raise ValueError("Bild ungueltig, zu gross oder Name fehlt")
                    bid = secrets.token_hex(5)
                    os.makedirs(DATA_DIR, exist_ok=True)
                    with open(bg_file(bid), "wb") as fh:
                        fh.write(raw)
                    lst.append({"id": bid, "name": name})
                elif act == "rename":
                    for x in lst:
                        if x["id"] == d.get("id") and name:
                            x["name"] = name
                elif act == "delete":
                    lst = [x for x in lst if x["id"] != d.get("id")]
                    try:
                        os.remove(bg_file(str(d.get("id") or "")))
                    except OSError:
                        pass
                else:
                    raise ValueError("unbekannte Aktion")
                os.makedirs(DATA_DIR, exist_ok=True)
                with open(os.path.join(DATA_DIR, "backgrounds.json"), "w", encoding="utf-8") as f:
                    json.dump(lst, f, ensure_ascii=False)
                self._send(200, json.dumps({"ok": True, "list": lst, "id": lst[-1]["id"] if act == "add" else ""}))
            except (ValueError, OSError) as e:
                self._send(400, json.dumps({"ok": False, "error": str(e)}))
        elif path == "/api/templates":
            try:
                lst = json.loads(body or "[]")
                if not isinstance(lst, list) or len(lst) > 40:
                    raise ValueError("ungueltig")
                os.makedirs(DATA_DIR, exist_ok=True)
                with open(os.path.join(DATA_DIR, "templates.json"), "w", encoding="utf-8") as f:
                    json.dump(lst, f)
                self._send(200, json.dumps({"ok": True}))
            except (ValueError, OSError):
                self._send(400, json.dumps({"ok": False, "error": "Templates konnten nicht gespeichert werden"}))
        elif path == "/api/analyse/frame":
            try:
                raw = body.split(",", 1)[1] if body.startswith("data:") else body
                fb = base64.b64decode(raw)
                if ANALYSE.get("active") and fb[:2] == b"\xff\xd8":
                    ANALYSE_FRAME["b"] = fb
                    ANALYSE["fseq"] = ANALYSE.get("fseq", 0) + 1
            except Exception:  # noqa: BLE001
                pass
            self._send(200, json.dumps({"ok": True}))
        elif path == "/api/analyse/state":
            # Der Editor ist der Taktgeber: OBS spielt den Clip selbst (fluessig) und wird nachgefuehrt
            try:
                d = json.loads(body or "{}")
            except ValueError:
                d = {}
            ok = bool(OBS is not None and OBS.air_active and (OBS.air_state or {}).get("analyse"))
            if ok:
                try:
                    t = max(0.0, float(d.get("t", 0)))
                    playing = bool(d.get("playing"))
                    rate = max(0.1, min(4.0, float(d.get("rate", 1.0))))
                    last = ANALYSE.setdefault("_last", {"t": -1, "playing": None, "rate": None, "ts": 0})
                    now = now_ms()
                    if last["rate"] is not None and abs(rate - last["rate"]) > 0.01:
                        OBS.air_ctl.put({"action": "speed", "value": int(round(rate * 100))})
                    exp = last["t"] + ((now - last["ts"]) / 1000.0 * last["rate"] if last["playing"] and last["rate"] else 0)
                    if (playing != last["playing"] or abs(t - exp) > 0.25 or now - last["ts"] > 600
                            or (not playing and abs(t - last["t"]) > 0.01)):
                        OBS.air_ctl.put({"action": "sync", "ms": t * 1000.0, "playing": playing})
                        last.update({"t": t, "playing": playing, "rate": rate, "ts": now})
                    elif last["rate"] is None or abs(rate - last["rate"]) > 0.01:
                        last["rate"] = rate
                    if d.get("dur"):
                        ANALYSE["dur"] = float(d.get("dur"))
                except (TypeError, ValueError):
                    pass
            self._send(200, json.dumps({"ok": ok}))
        elif path == "/api/air/control":
            try:
                cmd = json.loads(body or "{}")
            except ValueError:
                cmd = {}
            if OBS is None or not OBS.air_active:
                self._send(200, json.dumps({"ok": False, "reason": "Es läuft gerade kein Replay"}))
            elif cmd.get("action") == "stop":
                OBS.cancel_air()
                self._send(200, json.dumps({"ok": True}))
            else:
                OBS.air_ctl.put(cmd)
                self._send(200, json.dumps({"ok": True}))
        elif path == "/api/replay/meta":
            try:
                md = json.loads(body or "{}")
            except ValueError:
                md = {}
            okm = bool(OBS is not None and OBS.set_replay_meta(md.get("uid"), md))
            self._send(200, json.dumps({"ok": okm}))
        elif path == "/api/replay/cancel":
            if OBS is not None:
                OBS.cancel_air()
            self._send(200, json.dumps({"ok": True, "status": self._obs_payload()}))
        elif path == "/api/replay":
            try:
                info = json.loads(body or "{}")
            except ValueError:
                info = {}
            ok, reason = False, ""
            if OBS is None or not OBS.connected:
                reason = "OBS nicht verbunden"
            elif info.get("play"):
                rec = OBS.replay_map().get(str(info.get("play")))
                if not rec or not os.path.exists(rec.get("path", "")):
                    reason = "Der Clip wurde nicht gefunden"
                elif not getattr(OBS, "replay_ready", False):
                    reason = "Die Replay-Szene ist nicht eingerichtet"
                else:
                    play = dict(rec.get("info") or {})
                    play["speed"] = info.get("speed") or 100
                    play["length"] = (rec.get("info") or {}).get("length") or info.get("length", 0)
                    play["again"] = True
                    play["uid"] = str(info.get("play"))
                    for k in ("in_ms", "out_ms", "hold", "analyse", "at_ms"):
                        if info.get(k) not in (None, ""):
                            play[k] = info.get(k)
                    OBS.queue_air(rec["path"], play)
                    ok = True
            elif info.get("again"):
                if not OBS.last_air:
                    reason = "Es gibt noch kein Replay zum Wiederholen"
                elif not getattr(OBS, "replay_ready", False):
                    reason = "Die Replay-Szene ist nicht eingerichtet"
                else:
                    path_, old = OBS.last_air
                    again = dict(old)
                    again["speed"] = info.get("speed") or old.get("speed")
                    again["length"] = info.get("length", old.get("length"))
                    again["again"] = True
                    OBS.queue_air(path_, again)
                    ok = True
            elif not OBS.status.get("replay"):
                reason = "Replay-Puffer ist aus"
            elif info.get("air") and not getattr(OBS, "replay_ready", False):
                reason = "Die Replay-Szene ist nicht eingerichtet"
            else:
                try:
                    delay = max(0.0, min(90.0, float(info.get("delay") or 0)))
                except (TypeError, ValueError):
                    delay = 0.0
                OBS.queue_replay(info, delay)
                ok = True
            self._send(200, json.dumps({"ok": ok, "reason": reason, "status": self._obs_payload()}))
        else:
            self._send(404, "Nicht gefunden", "text/plain; charset=utf-8")


def _ip_ok(ip):
    return bool(ip) and not ip.startswith(("127.", "169.254.", "0."))


def all_ips():
    """Alle IPv4 Adressen der Netzwerkkarten des PCs (auch WLAN Hotspot), ohne localhost."""
    found = []

    def add(i):
        i = (i or "").strip()
        if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", i) and _ip_ok(i) and i not in found:
            found.append(i)
    try:
        for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(a[4][0])
    except OSError:
        pass
    try:
        if os.name == "nt":
            r = run_quiet(["ipconfig"], 10)
            txt = (r.stdout or b"").decode("cp850", "replace")
            for m in re.finditer(r"IPv4[^:\r\n]*:\s*(\d+\.\d+\.\d+\.\d+)", txt):
                add(m.group(1))
        else:
            r = run_quiet(["hostname", "-I"], 5)
            for x in (r.stdout or b"").decode("utf-8", "replace").split():
                add(x)
    except Exception:
        pass
    return found


def lan_ip():
    """IP des Geraets im Heimnetz. Erst ueber die Standardroute, sonst ueber die Netzwerkkarten des PCs."""
    for target in (("10.255.255.255", 1), ("192.168.255.255", 1), ("8.8.8.8", 80)):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(target)  # es wird nichts gesendet
            ip = s.getsockname()[0]
            s.close()
            if _ip_ok(ip):
                return ip
        except OSError:
            pass
    cand = all_ips()
    priv = [i for i in cand if i.startswith(("192.168.", "10.", "172."))]
    if priv:
        return priv[0]
    if cand:
        return cand[0]
    return None


def lan_ip_wait(sec=12):
    """Wie lan_ip, wartet aber kurz, falls das Netzwerk beim Start noch nicht bereit ist."""
    end = time.time() + sec
    ip = lan_ip()
    while not ip and time.time() < end:
        time.sleep(0.5)
        ip = lan_ip()
    return ip


VERSION = "2.59.0"


def setup_hidden_log():
    """Ohne Konsolenfenster (pythonw) oder mit --hidden: Ausgaben in daten/server.log schreiben."""
    if sys.stdout is not None and "--hidden" not in sys.argv:
        return
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        lp = os.path.join(DATA_DIR, "server.log")
        if os.path.exists(lp) and os.path.getsize(lp) > 2 * 1024 * 1024:
            os.replace(lp, lp + ".alt")
        f = open(lp, "a", encoding="utf-8", buffering=1)
        sys.stdout = f
        sys.stderr = f
        print("\n--- Start %s ---" % time.strftime("%Y-%m-%d %H:%M:%S"))
    except OSError:
        pass


def find_browser():
    cands = []
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        b = os.environ.get(env)
        if b:
            cands.append(os.path.join(b, "Microsoft", "Edge", "Application", "msedge.exe"))
            cands.append(os.path.join(b, "Google", "Chrome", "Application", "chrome.exe"))
    for n in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        w = shutil.which(n)
        if w:
            cands.append(w)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


SHORT = {"https": False}


class ShortServer(QuietServer):
    # Unter Windows darf ein zweites Programm denselben Port nicht mitnutzen, deshalb ohne SO_REUSEADDR.
    allow_reuse_address = (os.name != "nt")


def start_short_ports(cfg, host):
    """Zusaetzlich auf Port 443 (https) und 80 (http, leitet auf https um) lauschen, damit die Adresse ohne Portnummer geht."""
    SHORT["https"] = False
    if not cfg.get("short_url", True) or TLS_CTX is None:
        return
    for p in (443, 80):
        try:
            sv = ShortServer((host, p), Handler)
        except OSError as e:
            print("Port %d ist nicht frei (%s). Die Adresse braucht dann weiter die Portnummer." % (p, e))
            return
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        HTTPD.append(sv)
        if p == 443:
            SHORT["https"] = True


def domain_url_host(cfg):
    """Eigene Domain, aber nur wenn sie im DNS auf diesen PC zeigt (sonst None, dann wird die IP genutzt)."""
    d = str(cfg.get("domain") or "").strip().lower()
    if not d or TLS_CTX is None or not cfg.get("lan"):
        return None
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(d, None, socket.AF_INET)}
    except OSError:
        return None
    mine = {"127.0.0.1", lan_ip()}
    return d if addrs & mine else None


def desk_url(cfg, port):
    """Adresse zum Oeffnen im Browser: die eigene Domain (wenn sie auf diesen PC zeigt), sonst die IP des Geraets, sonst localhost."""
    if cfg.get("demo"):
        return "http://localhost:%d/" % int(port)
    d = domain_url_host(cfg)
    if d:
        return "https://%s/" % d if SHORT["https"] else "https://%s:%d/" % (d, int(port))
    ip = lan_ip_wait() if cfg.get("lan") else None
    if ip and SHORT["https"] and TLS_CTX is not None:
        return "https://%s/" % ip
    return "%s://%s:%d/" % ("https" if TLS_CTX is not None else "http", ip or "localhost", int(port))


def open_app_window(url):
    """Oeffnet Highlight Desk als eigenes App-Fenster (ohne Adressleiste). Ohne Edge oder Chrome ganz normal im Browser."""
    exe = find_browser()
    if exe:
        try:
            import subprocess
            prof = os.path.join(DATA_DIR, "appfenster")
            subprocess.Popen([exe, "--app=" + url, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check",
                              "--window-size=1500,950"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            pass
    webbrowser.open(url)


def already_running(port):
    try:
        import urllib.request
        with urllib.request.urlopen("http://127.0.0.1:%d/time" % port, timeout=1.5) as r:
            return r.status == 200 and "t" in json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return False


def obs_theme_install():
    """Kopiert das Highlight Desk Theme fuer OBS (ab Version 30) in den Theme Ordner von OBS, falls es fehlt oder veraltet ist."""
    try:
        appdata = os.environ.get("APPDATA")
        src = os.path.join(BASE, "obs-theme", "Yami_HighlightDesk.ovt")
        if os.name != "nt" or not appdata or not os.path.isfile(src):
            return
        d = os.path.join(appdata, "obs-studio", "themes")
        dst = os.path.join(d, "Yami_HighlightDesk.ovt")
        with open(src, "rb") as f:
            data = f.read()
        if os.path.isfile(dst):
            with open(dst, "rb") as f:
                if f.read() == data:
                    return
        os.makedirs(d, exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
        print("OBS Theme 'Highlight Desk' installiert (OBS: Einstellungen, Darstellung, Stil Highlight Desk).")
    except Exception as e:  # noqa: BLE001
        print("OBS Theme konnte nicht kopiert werden:", e)


def obs_autostart(oc):
    """Startet OBS Studio mit, falls es noch nicht laeuft (nur Windows). Nutzt immer die zuletzt benutzte OBS Version (auch portable)."""
    if os.name != "nt" or not oc.get("obs_autostart", True):
        return
    try:
        import subprocess
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/NH"], capture_output=True, text=True, timeout=15, creationflags=flags).stdout
        if "obs64.exe" in out.lower():
            # laufendes OBS merken, damit der naechste Start dieselbe Version nimmt
            try:
                p = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process obs64 -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
                                   capture_output=True, text=True, timeout=20, creationflags=flags).stdout.strip()
                if p and os.path.isfile(p) and p != oc.get("obs_path"):
                    oc["obs_path"] = p
                    raw = {}
                    if os.path.exists(CONFIG_PATH):
                        with open(CONFIG_PATH, encoding="utf-8") as f:
                            raw = json.load(f)
                    raw.setdefault("obs", {})["obs_path"] = p
                    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                        json.dump(raw, f, indent=2, ensure_ascii=False)
            except Exception:  # noqa: BLE001
                pass
            return
        exe = str(oc.get("obs_path") or "")
        if not (exe and os.path.isfile(exe)):
            exe = ""
            for pf in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles(x86)")):
                if pf:
                    p = os.path.join(pf, "obs-studio", "bin", "64bit", "obs64.exe")
                    if os.path.isfile(p):
                        exe = p
                        break
        if not exe:
            print("OBS Studio wurde nicht gefunden, es wird nicht automatisch gestartet. Starte OBS einmal selbst, dann merkt sich Highlight Desk den Pfad.")
            return
        subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        print("OBS Studio wurde gestartet:", exe)
    except Exception as e:  # noqa: BLE001
        print("OBS konnte nicht gestartet werden:", e)


def main():
    global OBS, TRAINER_OPEN
    setup_hidden_log()
    cfg = load_config()
    if cfg.get("demo"):  # Demo: immer nur http://localhost, nie die eigene Domain oder Webseite
        cfg.update({"domain": "", "https": False, "short_url": False, "lan": False, "app_window": False})
    CFG.update(cfg)
    if already_running(int(cfg["port"])):
        print("Highlight Desk laeuft schon, oeffne das Fenster.")
        if cfg.get("open_browser", True):
            (open_app_window if cfg.get("app_window", False) else webbrowser.open)(desk_url(cfg, cfg["port"]))
        return
    TRAINER_OPEN = bool(cfg.get("trainer_open", True))
    load_state()
    load_users()
    load_sessions()
    CRASH["pending"] = os.path.exists(RUN_FLAG) and _ev_count(STATE_TEXT) > 0
    CRASH["events"] = _ev_count(STATE_TEXT)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(RUN_FLAG, "w") as f:
            f.write(str(now_ms()))
    except OSError:
        pass
    port = int(cfg["port"])
    tls_prepare(cfg)
    host = "0.0.0.0" if cfg.get("lan") else "127.0.0.1"
    try:
        httpd = QuietServer((host, port), Handler)
        HTTPD[0] = httpd
        start_short_ports(cfg, host)
    except OSError as e:
        print("Der Server konnte nicht starten (Port %d belegt?): %s" % (port, e))
        print("Du kannst in config.json einen anderen Port eintragen.")
        sys.exit(1)

    print("=" * 60)
    print(" Highlight Desk %s laeuft" % VERSION)
    print("=" * 60)
    print(" Tagger (Laptop):  %s" % desk_url(cfg, port))
    try:
        print(" Netzwerk: lan=%s, Adressen=%s, Haupt IP=%s" % (bool(cfg.get("lan")), all_ips(), lan_ip()))
    except Exception:
        pass
    if not cfg.get("lan") and not cfg.get("demo"):
        print(" ACHTUNG: In config.json steht \"nur_lokal\": true. Dann ist Highlight Desk nur auf diesem PC erreichbar (kein Tablet, kein Handy).")
    elif not lan_ip():
        print(" ACHTUNG: Keine Netzwerk Adresse gefunden. PC mit WLAN/LAN oder dem Hotspot verbinden und Highlight Desk neu starten.")
    ip = lan_ip() if cfg.get("lan") else None
    dom = domain_url_host(cfg)
    if dom:
        print(" Domain:           %s" % desk_url(cfg, port))
    elif cfg.get("domain") and cfg.get("lan"):
        print(" Domain %s zeigt (noch) nicht auf diesen PC, es wird die IP genutzt." % cfg.get("domain"))
    if ip:
        if SHORT["https"]:
            print(" Tagger (Handy):   https://%s/" % ip)
        else:
            print(" Tagger (Handy):   %s://%s:%d/" % ("https" if TLS_CTX is not None else "http", ip, port))
    print(" Scoreboard (OBS): http://localhost:%d/scoreboard" % port)
    if not USERS:
        print(" Ersteinrichtung: Tagger am Laptop oeffnen und den Admin anlegen.")
    print(" Zum Beenden dieses Fenster schliessen oder Strg+C druecken.")
    print("-" * 60)

    threading.Thread(target=alive_watch, daemon=True).start()
    threading.Thread(target=sponsor_loop, daemon=True).start()
    threading.Thread(target=tech_loop, daemon=True).start()
    threading.Thread(target=hub_loop, daemon=True).start()
    threading.Thread(target=cam_loop, daemon=True).start()
    threading.Thread(target=update_loop, daemon=True).start()
    oc = cfg["obs"]
    if oc.get("enabled"):
        migrate_old_replays()
        obs_theme_install()
        threading.Thread(target=obs_autostart, args=(oc,), daemon=True).start()
        OBS = ObsClient(oc, "http://localhost:%d/scoreboard" % port)
        threading.Thread(target=OBS.run, daemon=True).start()
        threading.Thread(target=OBS.replay_worker, daemon=True).start()
        threading.Thread(target=OBS.air_worker, daemon=True).start()
    elif cfg.get("demo"):
        print(" DEMO MODUS: OBS wird simuliert, Clips kommen aus dem Ordner demo/clips.")
        OBS = DemoObs(oc, "http://localhost:%d/scoreboard" % port)
        threading.Thread(target=OBS.run, daemon=True).start()
        threading.Thread(target=OBS.replay_worker, daemon=True).start()
        threading.Thread(target=OBS.air_worker, daemon=True).start()
    else:
        print("OBS-Anbindung ist in config.json ausgeschaltet.")

    if cfg.get("open_browser") and not os.environ.pop("HD_NO_BROWSER", ""):
        opener = open_app_window if cfg.get("app_window", False) else webbrowser.open
        threading.Timer(1.0, lambda: opener(desk_url(cfg, port))).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")
    try:
        with STATE_LOCK:
            make_backup(STATE_TEXT, "beim-beenden")
    except Exception:  # noqa: BLE001
        pass
    print("Highlight Desk wurde ordnungsgemaess beendet. Du kannst dieses Fenster schliessen.")
    try:
        os.remove(RUN_FLAG)
    except OSError:
        pass


if __name__ == "__main__":
    main()
