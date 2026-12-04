Wir führen das Projekt **Highlight Desk** ab jetzt in einem Git Repo mit **Claude Code** weiter. Jeder Projektteil bekommt im Repo einen eigenen Ordner (`desk/` Hauptprogramm, `coach/`, `cam/`, `viewer/`, `viewer-creator/`, `film/`, `android/` Training App, `webseite/`, `design/`). Claude Code kennt diesen Chat nicht. Deine Aufgabe: Fasse **alles aus diesem Chat** so zusammen, dass Claude Code den Projektteil ohne Rückfragen weiterbauen kann.

Erstelle dafür **eine Markdown Datei** mit dem Namen `CLAUDE.md` für den passenden Ordner. Wenn du Dateien erstellen kannst, gib sie mir als Download. Sonst gib sie komplett in einem Codeblock aus.

Gliederung:

1. **Projektteil und Ordner im Repo** (z. B. `film/`), ein Satz, wofür das Programm da ist und wer es benutzt (ich, Trainer, Kommentator, Kunden).
2. **Aktueller Stand**: letzte Version, was fertig ist, was angefangen aber nicht fertig ist.
3. **Versionsverlauf**: alle Versionen aus diesem Chat mit den Änderungen in Stichpunkten.
4. **Alle Funktionen**: vollständige Liste, nach Bereichen bzw. Seiten sortiert. Bei Bedienelementen die echten Namen und Tastenkürzel.
5. **Technik**: Programmiersprache, Frameworks, Abhängigkeiten, wie gebaut wird (Build Befehle, Werkzeuge, Ausgabe als exe, Installer, ZIP, APK), wie gestartet und getestet wird.
6. **Dateien und Ordner**: Aufbau des Projekts, welche Datei was macht.
7. **Datenformate und Schnittstellen**: Dateiformate (z. B. `.hdspiel`, CSV Spalten, JSON Aufbau), API Adressen, Ports, Verbindungen zu Highlight Desk, OBS, ffmpeg oder anderen Teilen. Mit Beispielen.
8. **Design**: Farben, Schriften, Logo, Layout Regeln.
9. **Meine Entscheidungen und Wünsche**: alles, was ich festgelegt habe, auch was ich ausdrücklich **nicht** will. Trenne das klar von Vorschlägen, die nur von dir kamen und die ich nicht bestätigt habe.
10. **Bekannte Fehler, offene Punkte, nächste Schritte.**
11. **Quellcode**: Ist der vollständige Quellcode in diesem Chat noch abrufbar? Wenn ja, gib **jede Datei vollständig** aus (eigener Codeblock, Dateipfad darüber) oder als ZIP Download. Wenn nein, schreib das deutlich hin und beschreibe das Programm so genau, dass es neu gebaut werden kann.

Regeln:
- Nur was in diesem Chat wirklich vorkommt. Nichts erfinden. Was du nicht sicher weißt, markierst du mit **[unsicher]**.
- Keine echten Passwörter, Zugangsdaten oder Tokens. Standardwerte (z. B. OBS Passwort `highlight-desk`) sind ok.
- Alles auf Deutsch. Keine Gedankenstriche (–) verwenden.
- Lieber zu ausführlich als zu knapp. Claude Code hat nur diese Datei.
