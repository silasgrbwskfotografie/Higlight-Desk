# Highlight Desk Training (Android App, Tablet)

Training mit Kamera oder Capture Card auf externe SSD aufnehmen und auswerten. Aktuelle Version **0.6.0**
(steht nur in `app/build.gradle.kts` als `appVersion`, `versionCode` wird daraus berechnet). Änderungen in `Update_Log.txt`.

| Version | Inhalt |
|---|---|
| 0.3.0 | Analyse im Vollbild wie im Highlight Desk (Schleife A/B, Merkliste, Zum Ereignis, Zeichnen) |
| 0.4.0 | USB Kamera (UVC) über "Extern (USB)". Hat gebaut. |
| 0.5.0 | Clip pro Play |
| 0.5.1 | Analyse zeigt alle Plays der aktuellen Session |
| 0.6.0 | Updates über GitHub Releases (Tag `android-v`) |

**Clip pro Play (0.5.0):**
- Feld "Play" optional (frei oder aus `playbook.txt` im SSD Ordner, ein Play pro Zeile).
- Offense Run, Offense Pass, Defense Run, Defense Pass oder Special Teams startet sofort einen eigenen Clip.
- Danach nur Ergebnis Knöpfe (z. B. Touchdown, Komplett, Unvollständig, Sack, Interception, Fumble). Ein Tipp beendet und speichert.
- Dateiname: `007 Offense Run Power.mp4`, fortlaufend.
- Ein Ordner pro Session mit `Plays.csv` (Nr, Seite, Typ, Play, Ergebnis, Datei, Dauer).
- "Neue Session" setzt den Zähler zurück.

**Analyse (0.5.1):**
- Links alle Plays der Session, Tipp lädt den Clip.
- Filter Alle, Offense, Defense, Allgemein, Merkliste. "Marker zurück/weiter" springt zum vorherigen oder nächsten Play.
- "Session neu laden" holt neue Plays nach. Es wird die zuletzt aufgenommene Session gezeigt.

**Updates (0.6.0):**
- Prüft kurz nach dem Start und alle 6 Stunden `api.github.com/repos/silasgrbwskfotografie/Higlight-Desk/releases`.
  Zählt nur Releases mit Tag `android-vX.Y.Z`, keine Entwürfe und keine Vorabversionen, mit Anhang `Highlight-Desk-Training-X.Y.Z.apk`.
- Hinweis mit "Jetzt aktualisieren" und "Was ist neu". Nie ohne Tipp, nie während ein Play läuft.
- Lädt die APK in den Cache, prüft Größe, ZIP, Paketname, höheren versionCode und gleichen Schlüssel, öffnet dann den Android Installationsdialog.
- Abschaltbar unten im Bedienfeld ("Nach Updates suchen (GitHub)").
- Code: `Updater.kt` (ohne Android, mit Unit-Tests in `app/src/test/`), Oberfläche in `MainActivity.kt` (Abschnitt Updates).

## APK bauen

- Bei jedem Push auf `main` mit Änderungen unter `android/` baut `.github/workflows/android-apk.yml`
  Tests und eine Debug APK (Artefakt "Highlight-Desk-Training-APK"). Nur zum Ausprobieren, Updates gehen damit nicht.
- Lokal: Ordner in Android Studio öffnen, Build, APK aufs Tablet (Samsung SM-P610).

## Update veröffentlichen

Einmalig vorher: festen Schlüssel anlegen (siehe unten). Dann für jede Version:

1. `appVersion` in `app/build.gradle.kts` erhöhen (neue Funktion: mittlere Zahl, Bugfix: hintere Zahl).
2. Eintrag oben in `Update_Log.txt` (beginnt mit `Version X.Y.Z`). Er wird der Text bei "Was ist neu".
3. Committen und nach `main` pushen. Warten, bis "Training App APK bauen" grün ist.
4. **Erst nach Freigabe von Silas** den Tag setzen und pushen (geht sofort an alle Tablets):
   ```
   git tag android-vX.Y.Z
   git push origin android-vX.Y.Z
   ```
5. Workflow "Training App Release" baut die signierte APK und legt das Release an. Er bricht ab, wenn Tag und `appVersion` nicht gleich sind.

### Fester Schlüssel (einmalig)

Android installiert ein Update nur, wenn es mit demselben Schlüssel signiert ist. Deshalb braucht der Release Workflow
vier Secrets (GitHub, Repository, Settings, Secrets and variables, Actions):

| Secret | Inhalt |
|---|---|
| `ANDROID_KEYSTORE_B64` | Schlüsseldatei als Base64 |
| `ANDROID_KEYSTORE_PASS` | Passwort der Schlüsseldatei |
| `ANDROID_KEY_ALIAS` | Name des Schlüssels, z. B. `training` |
| `ANDROID_KEY_PASS` | Passwort des Schlüssels |

Anlegen mit `keytool` (liegt bei Android Studio im Ordner `jbr\bin`):
```
keytool -genkeypair -v -keystore training-release.jks -alias training -keyalg RSA -keysize 4096 -validity 36500
[Convert]::ToBase64String([IO.File]::ReadAllBytes("training-release.jks")) | Set-Clipboard
```
Die Datei `training-release.jks` und die Passwörter sicher aufheben und **nie** ins Repo legen. Geht sie verloren,
kann keine bestehende Installation mehr aktualisiert werden.

Beim Wechsel von einer Debug APK auf die erste Release APK muss die App einmal deinstalliert werden. Clips, die nur
intern liegen (ohne SSD), vorher sichern, sie werden dabei gelöscht.

## Offen

- 0.5.0, 0.5.1 und 0.6.0 bauen in GitHub Actions (10.12.2026), sind aber noch nie auf dem Tablet getestet.
- Secrets für den Schlüssel fehlen noch, ohne sie bricht der Release Workflow mit Meldung ab.
- Ideen: Filter nach Typ und Ergebnis, Sessionauswahl, Playbook richtig einpflegen.
- `LIESMICH.txt` beschreibt noch Version 0.2.2.
