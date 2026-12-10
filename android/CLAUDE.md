# Highlight Desk Training (android/): Hinweise für Claude

Erst `README.md` und die `CLAUDE.md` im Wurzelordner lesen.

- Version nur in `app/build.gradle.kts` (`val appVersion`). `versionCode` wird daraus berechnet (X.Y.Z → X*10000+Y*100+Z),
  jede Zahl muss unter 100 bleiben. Jede Version bekommt einen Eintrag oben in `Update_Log.txt` (Zeile beginnt mit `Version X.Y.Z`).
- Auf silas-pc gibt es kein Java und kein Android SDK. Gebaut und getestet wird in GitHub Actions
  (`.github/workflows/android-apk.yml` bei Push auf main, `android-release.yml` bei Tag). Logik, die getestet werden soll,
  ohne Android Abhängigkeiten schreiben (wie `Updater.kt`) und Unit-Tests in `app/src/test/` ablegen.
- Ergebnis eines Laufs ohne gh CLI abfragen: `curl -s "https://api.github.com/repos/silasgrbwskfotografie/Higlight-Desk/actions/runs?per_page=5"`.

## Update veröffentlichen

1. `appVersion` erhöhen, `Update_Log.txt` oben ergänzen, committen, nach main pushen, Build abwarten.
2. Silas um Freigabe fragen. **Nie selbst einen Tag `android-v...` setzen**: ein Tag geht sofort an alle Tablets.
3. Nach Freigabe: `git tag android-vX.Y.Z` und `git push origin android-vX.Y.Z`. Der Release Workflow baut die signierte APK
   `Highlight-Desk-Training-X.Y.Z.apk` und legt das Release an. Die App findet nur Releases mit genau diesem Anhangnamen.
4. Die Release Signatur kommt aus den Secrets `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASS`, `ANDROID_KEY_ALIAS`,
   `ANDROID_KEY_PASS` (Anleitung in README.md). Schlüssel nie ins Repo.
