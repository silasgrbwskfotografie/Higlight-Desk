"""Baut Highlight-Desk-VERSION.zip und Highlight-Desk-Setup-VERSION.exe nach dist/.
Aufruf: python desk/installer/build.py [--test]   (--test: Setup ohne Administratorrechte, nur zum Ausprobieren)
ffmpeg liegt nicht im Repo: Ordner mit latest/ und 7.1.1/ ueber FFMPEG_DIR oder cam/src/third_party/ffmpeg."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESK, DIST = os.path.join(REPO, "desk"), os.path.join(REPO, "dist")


def read(p):
    with open(os.path.join(DESK, p), encoding="utf-8") as f:
        return f.read()


def main():
    ver = read("VERSION.txt").strip()
    if re.search(r'^VERSION = "(.+)"', read("start.py"), re.M).group(1) != ver:
        sys.exit("VERSION in start.py und VERSION.txt sind verschieden.")
    if not re.search(r"^Version %s\s" % re.escape(ver), read("Update_Log.txt"), re.M):
        sys.exit("Update_Log.txt hat keinen Eintrag fuer %s." % ver)
    os.makedirs(DIST, exist_ok=True)
    # git kennt .gitignore: daten/, config.json und Ausgaben sind damit nie dabei
    out = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard", "--", "desk"], cwd=REPO, capture_output=True, check=True).stdout
    files = [f[5:] for f in out.decode("utf-8").split("\0") if f and not f.startswith(("desk/installer/", "desk/tests/")) and os.path.isfile(os.path.join(REPO, f))]
    bad = [f for f in files if f == "config.json" or f.startswith(("daten/", "Replays/"))]
    if bad:
        sys.exit("Gehoert nicht in die Auslieferung: %s" % bad)
    zp = os.path.join(DIST, "Highlight-Desk-%s.zip" % ver)
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(DESK, f), "Highlight-Desk/" + f)
    print(zp)
    ff = os.environ.get("FFMPEG_DIR") or os.path.join(REPO, "cam", "src", "third_party", "ffmpeg")
    for v in ("latest", "7.1.1"):
        if not os.path.isfile(os.path.join(ff, v, "ffmpeg.exe")):
            sys.exit("ffmpeg fehlt: %s" % os.path.join(ff, v, "ffmpeg.exe"))
    with open(os.path.join(ff, "latest", "version.txt")) as f:
        fv = f.read().strip()
    nsis = shutil.which("makensis") or r"C:\Program Files (x86)\NSIS\makensis.exe"
    test = "--test" in sys.argv
    exe = os.path.join(DIST, "Highlight-Desk-Setup-%s%s.exe" % (ver, "-TEST" if test else ""))
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zp) as z:
            z.extractall(tmp)
        subprocess.run([nsis, "-V2", "-INPUTCHARSET", "UTF8", "-DVERSION=" + ver, "-DOUT=" + exe, "-DSTAGE=" + os.path.join(tmp, "Highlight-Desk"),
                        "-DFFDIR=" + os.path.abspath(ff), "-DFFLATEST=" + fv] + (["-DTESTBUILD"] if test else []) +
                       [os.path.join(DESK, "installer", "setup.nsi")], check=True)
    shutil.copy(os.path.join(DESK, "Update_Log.txt"), DIST)
    print(exe)


if __name__ == "__main__":
    main()
