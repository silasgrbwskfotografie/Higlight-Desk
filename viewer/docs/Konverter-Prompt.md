# Prompt: Konverter MP4 + CSV zu Highlight Desk Viewer-Paket (.hdspiel)

> Diesen Text komplett in den Chat kopieren, in dem der Konverter gebaut wird. Die Vorlage `NUTZUNGSHINWEIS.txt` dort mit anhängen.

Ich baue ein Programm, das ein Spielvideo (MP4) und eine CSV-Datei mit
markierten Szenen in mein eigenes Dateiformat umwandelt. Das Ergebnis
wird im "Highlight Desk Viewer" geöffnet, einem Windows-Programm, das ich
schon habe. Der Viewer darf nicht verändert werden. Der Konverter muss
genau das Format unten erzeugen.

Bitte halte dich exakt an diese Beschreibung. Erfinde keine zusätzlichen
Pflichtfelder, ändere keine Feldnamen und keine Schreibweisen.

## 1. Was der Konverter erzeugen soll

Ein Ordner und daraus ein ZIP-Paket. `<Spiel>` ist der Name des Spiels,
gebildet aus "Heim gegen Gast JJJJ-MM-TT", zum Beispiel
"FT Groß-Midlum II gegen SV Concordia Suurhusen II 2026-10-25".

```text
<Spiel> Viewer-Paket.zip
  <Spiel>/
    <Spiel>.hdspiel        die Spieldatei (JSON, siehe Abschnitt 3)
    <Spiel>.mp4            das Spielvideo
    NUTZUNGSHINWEIS.txt    Nutzungsbedingungen als Text (Abschnitt 6)
```

Regeln für das ZIP:
- Genau ein Ordner auf oberster Ebene, darin die drei Dateien.
- Video und .hdspiel heißen gleich, nur die Endung ist anders.
- Methode "stored" (ohne Kompression), weil das Video schon komprimiert
  ist. ZIP64 einschalten, damit Videos über 4 GB funktionieren.
- Dateinamen als UTF-8 speichern (Umlaute wie ß, ö, ü kommen vor).
- Zeichen, die Windows in Dateinamen verbietet (< > : " / \ | ? *),
  durch Leerzeichen ersetzen.

Der Empfänger entpackt das ZIP NICHT selbst. Er öffnet die ZIP-Datei im
Viewer, der entpackt sie und öffnet die .hdspiel.

## 2. Eingaben

### a) Das Spielvideo (MP4)

```text
Der Viewer spielt MP4 mit H.264 und AAC-Ton. HEVC/H.265 spielt er
NICHT ab. Der Konverter soll den Codec prüfen (z. B. mit ffprobe) und
bei HEVC oder anderem Format mit ffmpeg nach H.264 umrechnen. Für
flüssiges Springen und Einzelbild-Schritte im Viewer:
  ffmpeg -i eingabe -c:v libx264 -preset veryfast -crf 21
         -pix_fmt yuv420p -g 60 -keyint_min 30 -c:a aac -b:a 160k
         -movflags +faststart ausgabe.mp4
Ist das Video schon H.264 + AAC in MP4, nur kopieren, nicht umrechnen.
Die Bildrate (fps) aus ffprobe lesen und ins Feld "fps" schreiben.
```

### b) Die CSV-Datei mit den Szenen

```text
Hauptfall ist die replays.csv aus meinem Highlight Desk:
  Videozeit;Spielminute;Team;Ereignis;Spieler;Vorlage;Datei
  00:03:13;3';Groß-Midlum II;Tor;;;C:\...\Replay Min 3 ....mp4
Eigenschaften dieser Datei:
- Trennzeichen Semikolon, UTF-8 mit BOM am Anfang (BOM entfernen).
- Videozeit als hh:mm:ss.
- Spielminute wie 3' oder 45+2', "-" bedeutet unbekannt.
- Team ist der Mannschaftsname (Kurzname), nicht heim/gast.
- Ereignis ist der Name des Ereignisses, z. B. Tor, Eigentor, Replay.
- Spieler und Vorlage sind oft leer.
- Datei ist der Pfad zum einzelnen Replay-Clip. Diese Spalte wird für
  das Paket NICHT gebraucht.
Andere CSV-Dateien sollen auch gehen: Trennzeichen (; , Tab) selbst
erkennen, Spalten über die Kopfzeile zuordnen (Namen siehe Abschnitt
4.4). Ohne Kopfzeile gilt die Reihenfolge zeit, typ, team, titel, text.
```

### c) Angaben, die der Nutzer im Programm eingibt

```text
- Heimmannschaft: Name und Farbe (#RRGGBB)
- Gastmannschaft: Name und Farbe (#RRGGBB)
- Datum des Spiels
- Sportart: Fußball, American Football, Handball oder Andere
- Wettbewerb/Liga (optional), Endstand (optional)
- Empfänger des Pakets, z. B. "Trainerteam FT Groß-Midlum II"
- Anpfiff 1. und 2. Halbzeit als Videozeit (optional, für die
  Spielminute im Viewer)
- Zeitversatz in Sekunden (optional), siehe Abschnitt 5
```

## 3. Die .hdspiel-Datei

Eine einzelne Textdatei, JSON, UTF-8 ohne BOM, mit 2 Leerzeichen
eingerückt. Leere Felder WEGLASSEN statt leere Texte zu schreiben.

### 3.1 Oberste Ebene

```text
format           Text    immer "highlight-desk-spiel"  (Pflicht)
version          Zahl    immer 1                        (Pflicht)
erstelltMit      Text    Name und Version des Konverters
sportart         Text    "fussball", "football", "handball", "andere"
heim             Objekt  { "name": "...", "farbe": "#RRGGBB" }
gast             Objekt  { "name": "...", "farbe": "#RRGGBB" }
datum            Text    JJJJ-MM-TT, z. B. "2026-10-25"
wettbewerb       Text    z. B. "Herren, 3. Kreisklasse"
ergebnis         Text    Endstand, z. B. "2:1"
fps              Zahl    Bildrate des Videos, z. B. 30 oder 29.97
video            Text    NUR der Dateiname des Videos, z. B.
                         "FT Groß-Midlum II gegen ... 2026-10-25.mp4"
abschnitte       Liste   Halbzeiten oder Viertel (3.2)
nutzungshinweis  Objekt  Angaben für den Nutzungshinweis (3.4)
tags             Liste   alle Szenen (3.3)                (Pflicht)
```

### 3.2 Abschnitte (nur für die Anzeige der Spielminute)

```text
{ "name": "1. Halbzeit", "start": 130, "minuteStart": 0, "laenge": 45 }

name         Anzeigename
start        Videozeit in Sekunden, an der der Abschnitt beginnt
minuteStart  Spielminute zu Beginn (0, 45 ...) oder null = keine
             Minute anzeigen (z. B. "Halbzeitpause")
laenge       reguläre Länge in Minuten oder null. Danach zeigt der
             Viewer Nachspielzeit an (45+2')

Fußball:   1. Halbzeit minuteStart 0 laenge 45,
           2. Halbzeit minuteStart 45 laenge 45
Handball:  laenge 30, 2. Halbzeit minuteStart 30
Football:  Abschnitte "1. Viertel" bis "4. Viertel" mit
           minuteStart null (keine Minutenanzeige)
Fehlen die Anpfiff-Zeiten, "abschnitte" ganz weglassen. Dann nutzt
der Viewer die Spielminute aus den Szenen (Feld "minute").
```

### 3.3 Szenen ("tags")

```text
{
  "id":      "csv7",
  "zeit":    193,
  "typ":     "Tor",
  "team":    "heim",
  "stand":   "1:0",
  "spieler": "9 Müller / 7 Peters",
  "text":    "Kopfball nach Ecke",
  "minute":  "3'",
  "dauer":   12
}

id        Text   eindeutig im Paket, z. B. "csv" + Zeilennummer
zeit      Zahl   PFLICHT. Videozeit in Sekunden ab Anfang der
                 Videodatei, bis zu 3 Nachkommastellen. Keine
                 Uhrzeit, keine Spielminute.
typ       Text   Ereignis, so wie es angezeigt werden soll, z. B.
                 "Tor", "Gelbe Karte", "Touchdown". Ohne Angabe "Szene".
team      Text   NUR "heim" oder "gast". Neutral: Feld weglassen.
titel     Text   eigene Überschrift (optional). Ohne Titel zeigt der
                 Viewer typ + stand.
stand     Text   Spielstand nach dieser Szene, z. B. "1:0", nur bei
                 Toren oder Punkten
spieler   Text   frei formuliert. Wird für den Spielerfilter genutzt,
                 also für denselben Spieler immer gleich schreiben.
text      Text   Notiz
minute    Text   Spielminute wie "3'" oder "45+2'". Bei "-" oder leer
                 das Feld weglassen.
dauer     Zahl   Länge der Szene in Sekunden (optional, Standard 10)

Die Reihenfolge der Szenen ist egal, der Viewer sortiert nach zeit.
Das Feld "zeichnung" schreibt nur der Viewer selbst, der Konverter
lässt es weg.
```

### 3.4 Nutzungshinweis

```text
{
  "paketId":    "2026-10-25-ft-gross-midlum-ii-gegen-sv-concordia-suurhusen-ii",
  "spiel":      "FT Groß-Midlum II gegen SV Concordia Suurhusen II",
  "datum":      "25.10.2026",
  "empfaenger": "Trainerteam FT Groß-Midlum II"
}

paketId     eindeutig pro Paket: Datum + Spiel klein geschrieben,
            Umlaute ersetzt (ä ae, ö oe, ü ue, ß ss), alles andere
            außer a bis z und 0 bis 9 durch "-" ersetzt. Der Viewer
            fragt die Zustimmung pro paketId einmal ab. Ein neues
            Paket braucht eine neue paketId.
spiel       "Heim gegen Gast"
datum       TT.MM.JJJJ (nur Anzeige)
empfaenger  Eingabe aus dem Programm
```

## 4. Umwandlung CSV zu tags

### 4.1 Zeit

```text
hh:mm:ss, mm:ss, Sekunden als Zahl und Komma als Dezimaltrenner
("874,32") einlesen und in Sekunden umrechnen. Dann den Zeitversatz
aus Abschnitt 5 addieren. Negative Ergebnisse auf 0 setzen. Zeilen
ohne gültige Zeit überspringen und dem Nutzer melden.
```

### 4.2 Team

```text
Den Text aus der Spalte Team mit den eingegebenen Mannschaftsnamen
vergleichen (Groß/Kleinschreibung egal, Teilübereinstimmung zulassen,
z. B. "Groß-Midlum II" passt zu "FT Groß-Midlum II"). Passt er zur
Heimmannschaft: "heim", zur Gastmannschaft: "gast". Werte wie heim,
home, h, 1 bzw. gast, away, a, g, 2 direkt übernehmen. Passt nichts:
Feld weglassen und dem Nutzer die Zeile anzeigen.
```

### 4.3 Spieler, Vorlage, Spielstand

```text
- spieler = Spieler, bei vorhandener Vorlage "Spieler / Vorlage".
- Ereignis "Replay" ist nur eine Wiederholung. Im Programm eine
  Option anbieten: weglassen (Standard) oder als typ "Replay" behalten.
- Spielstand: Steht keiner in der CSV, für Tore mitzählen und in
  "stand" schreiben (Heimtore:Gasttore, nach Zeit sortiert). Bei
  "Eigentor" ist unklar, welchem Team die CSV es zuordnet. Den Nutzer
  im Programm fragen, ob die Team-Spalte bei Eigentoren das Team
  nennt, das das Tor bekommt, oder das Team, das es verursacht hat.
- "ergebnis" = letzter Spielstand, außer der Nutzer gibt einen ein.
```

### 4.4 Erkannte Spaltennamen (Groß/Kleinschreibung egal)

```text
zeit:     zeit, videozeit, time, t, start, sekunden, seconds,
          timestamp, position
typ:      typ, ereignis, type, kategorie, category, label, art
team:     team, mannschaft, seite, side
titel:    titel, title, name
stand:    stand, st, spielstand, score
text:     text, beschreibung, description, notiz, note, kommentar
spieler:  spieler, player
vorlage:  vorlage, assist
minute:   minute, spielminute
dauer:    dauer, duration, laenge (oder ende minus zeit)
```

## 5. Zeitversatz (wichtig)

Die Zeiten in der CSV müssen zur Position im fertigen MP4 passen. In der
replays.csv aus dem Highlight Desk bezieht sich "Videozeit" auf die
Aufnahme, in der die Szene entstand. Wurde die Aufnahme neu gestartet
oder später gestartet, passen die Zeiten nicht mehr zum Video. In
meiner Beispieldatei stehen zum Beispiel Zeilen mit 00:00:08 bei
Spielminute 45'.

Der Konverter soll deshalb:
- einen Zeitversatz in Sekunden zulassen, der auf alle Szenen und
  Abschnitte addiert wird,
- Zeilen mit Zeiten außerhalb der Videolänge markieren und nicht
  stillschweigend übernehmen,
- optional nach der Spalte "Datei" (Ordner bzw. Aufnahme) filtern,
  damit nur Szenen einer Aufnahme ins Paket kommen,
- vor dem Packen eine Vorschau der Szenenliste mit Zeit, Minute, Team,
  Ereignis anzeigen.

## 6. NUTZUNGSHINWEIS.txt

UTF-8 mit BOM, Zeilenende CRLF (für Windows-Editor). Oben Spiel, Datum,
Empfänger und Paket-ID, darunter die Bedingungen. Den Text der
Bedingungen nehme ich aus meiner Vorlage NUTZUNGSHINWEIS.txt und füge
ihn an, nur die vier Kopfangaben werden pro Spiel ersetzt:

```text
Spiel:      <spiel>
Datum:      <datum>
Empfänger:  <empfaenger>
Paket:      <paketId>
```

In den Bedingungen steht der Empfänger zusätzlich im Satz
"Das Paket ist ausschließlich bestimmt für: `<empfaenger>`."

## 7. Vollständiges Beispiel einer .hdspiel

{
  "format": "highlight-desk-spiel",
  "version": 1,
  "erstelltMit": "hdspiel Konverter 1.0.0",
  "sportart": "fussball",
  "heim": { "name": "FT Groß-Midlum II", "farbe": "#c8202f" },
  "gast": { "name": "SV Concordia Suurhusen II", "farbe": "#1470b8" },
  "datum": "2026-10-25",
  "wettbewerb": "Herren, 3. Kreisklasse",
  "ergebnis": "2:1",
  "fps": 30,
  "video": "FT Groß-Midlum II gegen SV Concordia Suurhusen II 2026-10-25.mp4",
  "abschnitte": [
```text
 { "name": "1. Halbzeit", "start": 130, "minuteStart": 0, "laenge": 45 },
 { "name": "Halbzeitpause", "start": 2930, "minuteStart": null },
 { "name": "2. Halbzeit", "start": 3850, "minuteStart": 45, "laenge": 45 }
```

  ],
  "nutzungshinweis": {
```text
 "paketId": "2026-10-25-ft-gross-midlum-ii-gegen-sv-concordia-suurhusen-ii",
 "spiel": "FT Groß-Midlum II gegen SV Concordia Suurhusen II",
 "datum": "25.10.2026",
 "empfaenger": "Trainerteam FT Groß-Midlum II"
```

  },
  "tags": [
```text
 { "id": "csv1", "zeit": 323, "typ": "Tor", "team": "gast",
   "stand": "0:1", "minute": "4'" },
 { "id": "csv2", "zeit": 1213, "typ": "Tor", "team": "heim",
   "stand": "1:1", "spieler": "9 Müller / 7 Peters", "minute": "19'" },
 { "id": "csv3", "zeit": 4410.5, "typ": "Tor", "team": "heim",
   "stand": "2:1", "spieler": "9 Müller", "minute": "55'" }
```

  ]
}

## 8. Prüfliste vor dem Packen

- "format" ist "highlight-desk-spiel", "version" ist 1.
- Jede Szene hat eine Zahl in "zeit" zwischen 0 und der Videolänge.
- "team" ist nur "heim", "gast" oder fehlt.
- "video" ist genau der Dateiname des MP4 im selben Ordner.
- Video ist H.264 in MP4 (sonst umrechnen).
- Keine leeren Textfelder, keine Felder mit null außer minuteStart
  und laenge in "abschnitte".
- Die JSON-Datei lässt sich fehlerfrei einlesen.
- ZIP enthält genau einen Ordner mit .hdspiel, .mp4 und
  NUTZUNGSHINWEIS.txt, Methode stored, ZIP64, UTF-8-Namen.

Programmiersprache, Oberfläche und Aufbau des Konverters kannst du
vorschlagen. Frag mich, bevor du etwas am Format oben änderst.
