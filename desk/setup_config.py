"""Wird vom Setup aufgerufen: traegt Ordner, OBS Passwort und Replaypuffer ein und erzeugt das HTTPS Zertifikat.
Auswahl aus HD_... Umgebungsvariablen. Bei einem Update ist HD_NEU leer, dann bleibt config.json unveraendert."""
import configparser
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
import start as hd  # noqa: E402


def obs_replay_buffer(root, seconds):
    """Schaltet den Replaypuffer im aktiven OBS Profil ein. False, wenn OBS noch kein Profil hat."""
    def rd(p):
        cp = configparser.RawConfigParser(strict=False)
        cp.optionxform = str
        cp.read(p, encoding="utf-8-sig")
        return cp
    prof = rd([os.path.join(root, "global.ini"), os.path.join(root, "user.ini")]).get("Basic", "ProfileDir", fallback="")
    ini = os.path.join(root, "basic", "profiles", prof, "basic.ini")
    if not prof or not os.path.isfile(ini):
        return False
    b = rd(ini)
    for sec in ("SimpleOutput", "AdvOut"):
        if not b.has_section(sec):
            b.add_section(sec)
        b.set(sec, "RecRB", "true")
        b.set(sec, "RecRBTime", str(seconds))
    with open(ini + ".neu", "w", encoding="utf-8-sig") as f:
        b.write(f, space_around_delimiters=False)
    os.replace(ini + ".neu", ini)
    return True


def obs_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/NH"], capture_output=True, timeout=15).stdout
        return b"obs64.exe" in out.lower()
    except (OSError, subprocess.SubprocessError):
        return False


def main():
    e = os.environ
    if e.get("HD_NEU") == "1":
        cfg = hd.load_config()
        cfg["obs"].update({"replay_folder": e["HD_CLIPS"].replace("\\", "/"), "record_folder": e["HD_AUFNAHMEN"].replace("\\", "/")})
        with open(hd.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        for d in (e["HD_CLIPS"], e["HD_AUFNAHMEN"]):
            try:
                os.makedirs(d, exist_ok=True)
            except OSError as ex:
                print("Ordner konnte nicht angelegt werden:", d, ex)
        run = obs_running()
        ok, err, _ = hd.obs_ws_save(e.get("HD_OBS_PW") or "highlight-desk", int(e.get("HD_OBS_PORT") or 4455))
        if not ok:
            print(err)
            return 1
        rb = False
        if not run and e.get("APPDATA"):
            try:
                rb = obs_replay_buffer(os.path.join(e["APPDATA"], "obs-studio"), int(e.get("HD_PUFFER") or 50))
            except (OSError, configparser.Error, UnicodeError) as ex:
                print("OBS Profil nicht lesbar:", ex)
        print("OBS: Passwort eingetragen" + (", Replaypuffer eingeschaltet." if rb else ". Replaypuffer bitte in OBS unter Einstellungen, Ausgabe einschalten."))
        if run:
            print("OBS war offen: OBS schliessen und Passwort in OBS pruefen (Werkzeuge, WebSocket Servereinstellungen).")
    hd.tls_prepare(hd.load_config())
    return 0


if __name__ == "__main__":
    sys.exit(main())
