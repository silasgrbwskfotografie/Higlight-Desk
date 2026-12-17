"""Test fuer "Spiel abschliessen" mit nachgebautem OBS in einem Temp Ordner. Braucht ffmpeg (PATH oder FFMPEG_DIR/latest).
Aufruf: python desk/tests/test_finish.py"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import start as hd  # noqa: E402

FF = os.path.join(os.environ.get("FFMPEG_DIR", ""), "latest", "ffmpeg.exe")
FF = FF if os.path.isfile(FF) else shutil.which("ffmpeg")
TMP = tempfile.mkdtemp(prefix="hd-finish-")
REC, REP, NAME = os.path.join(TMP, "rec"), os.path.join(TMP, "rep"), "FT Groß-Midlum gegen SV Test"


def video(path, sec):
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=%d" % sec, "-pix_fmt", "yuv420p", path], check=True)


class FakeObs:
    connected = True
    last_record = ""

    def __init__(self, recording=True, stuck=False):
        self.status, self.stuck = {"recording": recording, "durationMs": 60000}, stuck
        self.map = {"e7-1000": {"path": os.path.join(REP, "tor.mp4")}, "e7-99": {"path": os.path.join(REP, "altes spiel.mp4")}}

    def record(self, action):
        if not self.stuck:
            self.status["recording"], self.last_record = False, LIVE

    def refresh_status(self):
        pass

    def replay_map(self):
        return self.map


def finish(**d):
    ok, err = hd.finish_start(d)
    assert ok, err
    while hd.FINISH["state"] == "run":
        time.sleep(0.1)
    return dict(hd.FINISH)


def main():
    global LIVE
    for d in (REC, REP):
        os.makedirs(d)
    hd.BACKUP_DIR, hd.BASE, hd.find_ffmpeg = os.path.join(TMP, "backup"), TMP, lambda: FF
    hd.CFG = {"obs": {"record_folder": REC, "replay_folder": REP}}
    hd.STATE_TEXT = json.dumps({"sport": "fussball", "info": "Kreisliga | 14.12.2026", "teams": {"h": {"name": "FT Groß-Midlum"}, "a": {"name": "SV Test"}},
                                "score": "1:0", "h1": 0, "events": [{"id": 7, "wall": 1000, "t": 1, "type": "Tor", "side": "h"}]})
    part1, other, LIVE = (os.path.join(REC, n) for n in ("2026 " + NAME + ".mp4", "anderes.mp4", "laeuft " + NAME + ".mp4"))
    video(part1, 1)
    video(other, 1)
    os.utime(part1, (time.time() - 5000,) * 2)
    for n in ("tor.mp4", "altes spiel.mp4"):
        video(os.path.join(REP, n), 1)

    hd.OBS = FakeObs(recording=False)
    i = hd.finish_info()
    assert {r["name"]: r["sel"] for r in i["recs"]} == {os.path.basename(part1): True, "anderes.mp4": False} and i["replays"] == 1 and not i["ended"], i
    print("ok  richtige Aufnahmen und Replays vorgeschlagen")

    video(LIVE, 4)
    hd.OBS = FakeObs()
    r = finish(recs=[os.path.basename(part1), "..\\..\\boese.txt"], quality="klein", **{"for": "a"})
    assert r["state"] == "done" and not hd.OBS.status["recording"], r
    fo = r["folder"]
    assert os.path.basename(fo) == "2026-12-14 " + NAME, fo
    stem = NAME + " 2026-12-14"
    pack = stem + " Viewer und Spiel.zip"
    assert set(os.listdir(fo)) == {"Spielstand.json", "Replays", stem + ".hdspiel", pack, os.path.basename(part1), os.path.basename(LIVE)}, os.listdir(fo)
    assert os.listdir(os.path.join(fo, "Replays")) == ["tor.mp4"] and os.path.isfile(LIVE) and os.listdir(hd.BACKUP_DIR)
    assert os.path.samefile(LIVE, os.path.join(fo, os.path.basename(LIVE))), "belegt doppelten Platz"
    with zipfile.ZipFile(os.path.join(fo, pack)) as z:
        assert "SV Test" in z.read("NUTZUNGSHINWEIS.txt").decode("utf-8-sig").split("Für:")[1].split("\n")[0]
        with zipfile.ZipFile(io.BytesIO(z.read(stem + " Viewer-Paket.zip"))) as iz:
            g = json.loads(iz.read(stem + "/" + stem + ".hdspiel"))
            assert stem + "/" + g["video"] in iz.namelist() and len(g["tags"]) == 1 and iz.testzip() is None
    assert not os.listdir(hd.viewer_tmp_dir()), "Zwischendatei liegt noch da"
    print("ok  Aufnahme gestoppt, Ordner und Viewer Paket vollstaendig")

    r = finish(recs=[os.path.basename(LIVE)], quality="orig")
    assert r["state"] == "done" and len(os.listdir(fo)) == 6, r
    print("ok  zweiter Durchlauf ohne Doppel")

    hd.os.link, link = (lambda *a: (_ for _ in ()).throw(OSError())), os.link
    shutil.rmtree(fo)
    r = finish(recs=[os.path.basename(LIVE)])
    hd.os.link = link
    assert r["state"] == "done" and not os.path.samefile(LIVE, os.path.join(fo, os.path.basename(LIVE))), r
    print("ok  anderes Laufwerk: Kopie")

    hd.OBS, sleep = FakeObs(stuck=True), time.sleep
    hd.time.sleep = lambda s: sleep(0.001)
    r = finish()
    hd.time.sleep = sleep
    assert r["state"] == "error" and "nicht beendet" in r["msg"], r
    print("ok  OBS stoppt nicht: klare Meldung")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
