# Highlight Desk Spielformat (.hdspiel)

Formatversion 1 · Highlight Desk Viewer 3.0.0 · silasgrbwsk. Fotografie

## 1. Überblick

Eine .hdspiel-Datei ist eine einzelne Textdatei im JSON-Format
(UTF-8). Sie ist KEIN Archiv und enthält das Video NICHT. Das Video
bleibt eine eigene Datei und wird nur über seinen Dateinamen verknüpft.

Ein vollständiges Spiel besteht deshalb immer aus zwei Dateien im
selben Ordner:

```text
Mein Spiel\
  Spiel.mp4          das komplette Spielvideo
  Spiel.hdspiel      Teams, Spielstand, Abschnitte und alle Szenen
```

Zum Weitergeben wird der ganze Ordner verschickt.

## 2. Dateien

Spiel.hdspiel
```text
Name:    frei wählbar, Endung .hdspiel. Der Viewer schlägt beim
         Speichern den Namen des Videos vor (Spiel.mp4 wird zu
         Spiel.hdspiel).
Inhalt:  JSON-Objekt, Aufbau siehe Abschnitt 3.
Kodierung: UTF-8, ein BOM am Anfang wird ignoriert.
Der Viewer schreibt die Datei mit 2 Leerzeichen Einrückung.
```

Spiel.mp4 (oder .m4v, .mov, .mkv, .webm, .ogv)
```text
Das Spielvideo. Empfohlen: MP4 mit H.264. HEVC/H.265 wird nicht
abgespielt.
```

Weitere Dateien gibt es nicht. Standbilder (PNG) werden nur auf
Wunsch gespeichert und gehören nicht zum Format.

## 2a. Viewer-Paket (ZIP)

Zum Verschicken erzeugt das Highlight Desk ein ZIP-Paket:

```text
<Spiel> Viewer-Paket.zip
  <Spiel>\
    <Spiel>.hdspiel
    <Spiel>.mp4
```

`<Spiel>` ist der Name des Spiels, z. B.
"FT Groß-Midlum II gegen SV Concordia Suurhusen II 2026-10-25".
Das ZIP ist unkomprimiert ("stored"), nutzt bei großen Videos ZIP64 und
UTF-8-Dateinamen.

Der Viewer (ab 2.0.0) öffnet die ZIP-Datei direkt. Er entpackt sie neben
die ZIP-Datei (Ordner `<Spiel>`) oder, wenn das nicht geht, nach
%APPDATA%\Highlight Desk Viewer\Pakete. Danach öffnet er die .hdspiel.
Vorhandene Dateien gleicher Größe und eine vorhandene .hdspiel werden
nicht überschrieben.

## 3. Aufbau der JSON-Datei

Oberste Ebene (alle Felder außer "tags" sind optional):

```text
Feld          Typ       Bedeutung
------------  --------  ---------------------------------------------
format        Text      immer "highlight-desk-spiel"
version       Zahl      Formatversion, aktuell 1
erstelltMit   Text      Programm und Version, z. B.
                        "Highlight Desk Viewer 1.0.0" (nur Info)
titel         Text      eigener Titel des Spiels (optional)
sportart      Text      "fussball", "football", "handball" oder
                        "andere". Steuert die Ereignis-Auswahl.
heim          Objekt    Heimmannschaft, siehe 3.1
gast          Objekt    Gastmannschaft, siehe 3.1
datum         Text      Spieldatum als JJJJ-MM-TT, z. B. "2026-10-25"
wettbewerb    Text      Liga oder Info-Zeile, z. B.
                        "Herren, 3. Kreisklasse"
ergebnis      Text      Endstand, z. B. "2:1"
fps           Zahl      Bildrate des Videos (optional). Ohne Angabe
                        misst der Viewer sie selbst.
video         Text      Verknüpfung zum Video, siehe Abschnitt 5
abschnitte    Liste     Halbzeiten oder Viertel, siehe 3.2
nutzungshinweis Objekt  Angaben für den Nutzungshinweis, siehe 3.5
tags          Liste     alle Szenen, siehe 3.3
```

### 3.1 Teams ("heim" und "gast")

```text
{
  "name":  "FT Groß-Midlum II",
  "farbe": "#c8202f"
}

name    Text   Mannschaftsname, wird oben im Kopf angezeigt
farbe   Text   Vereinsfarbe als Hexwert #RRGGBB. Färbt Kopfzeile,
               Rand der Szenen und Markierungen in der Zeitleiste.

Beim Einlesen wird auch ein einfacher Text akzeptiert:
"heim": "FT Groß-Midlum II"
Ohne Angabe heißen die Teams "Heim" (#c8202f) und "Gast" (#1470b8).
```

### 3.2 Abschnitte ("abschnitte")

```text
Dienen nur der Anzeige der Spielminute und der Trennlinien in der
Zeitleiste. Ohne Abschnitte wird keine Minute berechnet.

{
  "name":        "1. Halbzeit",
  "start":       130.5,
  "minuteStart": 0,
  "laenge":      45
}

name         Text        Anzeigename ("1. Halbzeit", "2. Viertel" ...)
start        Zeitwert    Stelle im Video, an der der Abschnitt beginnt
                         (Zeitwerte siehe Abschnitt 4)
minuteStart  Zahl/null   Spielminute zu Beginn: 0 für die 1. Halbzeit,
                         45 für die 2. Halbzeit. null bedeutet: in
                         diesem Abschnitt keine Minute anzeigen
                         (z. B. "Halbzeitpause").
laenge       Zahl/null   reguläre Länge in Minuten. Danach wird die
                         Nachspielzeit angezeigt, z. B. 45+2'.

Berechnung der Minute für eine Videozeit t:
  letzter Abschnitt mit start <= t wird gesucht
  Minute = minuteStart + abrunden((t - start) / 60) + 1
  ist Minute > minuteStart + laenge, dann Anzeige
  "<minuteStart+laenge>+<Rest>'"

Beispiel Fußball:
  1. Halbzeit  start 130   minuteStart 0    laenge 45
  Halbzeitpause start 2930 minuteStart null
  2. Halbzeit  start 3850  minuteStart 45   laenge 45
```

### 3.3 Szenen ("tags")

```text
Jede Szene ist ein Objekt. Pflicht ist nur "zeit".

{
  "id":      "hd2",
  "zeit":    874.32,
  "typ":     "Tor",
  "team":    "heim",
  "titel":   "Tor zum 1:0",
  "stand":   "1:0",
  "spieler": "9 Müller / 7 Peters",
  "text":    "Kopfball nach Ecke",
  "dauer":   12,
  "minute":  "15'",
  "zeichnung": { ... }
}

Feld       Typ        Bedeutung
---------  ---------  -----------------------------------------------
id         Text       eindeutige Kennung. Fehlt sie, vergibt der
                      Viewer eine neue. Aus dem Highlight Desk
                      übernommene Szenen heißen "hd" + Ereignis-ID.
zeit       Zeitwert   PFLICHT. Stelle des Ereignisses im Video.
                      Szenen ohne gültige Zeit werden ignoriert.
typ        Text       Ereignis, z. B. "Tor", "Gelbe Karte",
                      "Touchdown". Ohne Angabe: "Szene". Kürzel aus
                      dem Highlight Desk (tor, gelb, td ...) werden
                      automatisch in den Namen übersetzt.
team       Text       "heim", "gast" oder leer (neutral)
titel      Text       eigene Überschrift. Ohne Titel zeigt der
                      Viewer typ + stand, z. B. "Tor 1 : 0".
stand      Text       Spielstand nach dieser Szene, z. B. "1:0".
                      Nur bei Toren/Punkten sinnvoll.
spieler    Text       Spieler, frei formuliert ("9 Müller").
                      Wird für den Spieler-Filter verwendet.
text       Text       Notiz oder Beschreibung
dauer      Zahl       Länge der Szene in Sekunden ab "zeit". Ohne
                      Angabe gilt die Standardlänge aus den
                      Einstellungen (10 s).
minute     Text       feste Spielminute, z. B. "15'" oder "45+2'".
                      Überschreibt die berechnete Minute. "-" oder
                      leer bedeutet: berechnen.
zeichnung  Objekt     gespeicherte Analyse-Zeichnung, siehe 3.4

Die Szenen werden beim Laden nach "zeit" sortiert. Die Reihenfolge
in der Datei ist daher egal.

Wie der Viewer mit den Zeiten arbeitet:
  Klick auf eine Szene springt auf  zeit - Vorlauf  (Standard 3 s)
  Die Szene gilt als aktiv von  zeit - 0,25 s  bis  zeit + dauer
  "Zum Ereignis" springt genau auf  zeit
```

### 3.4 Zeichnungen ("zeichnung")

```text
{
  "zeit": 876.0,
  "formen": [
    { "t": "arrow", "c": "#ff3b4e", "w": 5, "pts": [[0.40, 0.30], [0.55, 0.40]] },
    { "t": "text",  "c": "#ffd34d", "w": 5, "pts": [[0.20, 0.20]], "s": "Lücke im Zentrum" }
  ]
}

zeit     Zeitwert   Videobild, auf dem die Zeichnung liegt. Beim
                    Abspielen hält der Viewer genau hier an.
formen   Liste      die einzelnen Formen

Felder einer Form:
t      Art der Form:
         pen      Freihand (Stift)
         arrow    Pfeil, 2 Punkte (Start, Spitze)
         route    Laufweg, gestrichelt mit Pfeilspitze, viele Punkte
         line     Linie, 2 Punkte
         ellipse  Kreis/Ellipse, 2 Punkte (gegenüberliegende Ecken)
         zone     Rechteck/Zone, 2 Punkte (gegenüberliegende Ecken)
         spot     Spotlight, 2 Punkte wie ellipse, Rest wird abgedunkelt
         text     Text, 1 Punkt (linker Rand, Mitte der Zeile)
c      Farbe als #RRGGBB
w      Strichstärke: 3 dünn, 5 mittel, 8 dick (bezogen auf ein
       1080 Pixel hohes Bild, wird mitskaliert)
pts    Punkte als [x, y]. Werte von 0 bis 1 relativ zum Videobild:
       [0, 0] ist oben links, [1, 1] unten rechts. Dadurch passen
       Zeichnungen zu jeder Auflösung. Gespeichert mit 4
       Nachkommastellen.
s      nur bei "text": der Text
```

### 3.5 Nutzungshinweis ("nutzungshinweis", ab Viewer 3.0.0)

```text
{
  "paketId":    "2026-10-25-grossmidlum-suurhusen",
  "spiel":      "FT Groß-Midlum II gegen SV Concordia Suurhusen II",
  "datum":      "25.10.2026",
  "empfaenger": "Trainerteam FT Groß-Midlum II"
}

paketId     Text   eindeutige Kennung des Pakets. Die Zustimmung wird pro
                   paketId gespeichert. Ein neues Paket mit neuer paketId
                   muss neu bestätigt werden, dasselbe Paket nicht.
spiel       Text   Anzeige im Hinweis
datum       Text   Anzeige im Hinweis, frei formatiert (z. B. 25.10.2026)
empfaenger  Text   für wen das Paket bestimmt ist, steht im Text der
                   Bedingungen ("ausschließlich bestimmt für: ...")

Alle Felder sind optional. Fehlt das Objekt, nimmt der Viewer
"Heim gegen Gast" und das Datum aus den Spieldaten, die paketId wird aus
Datum und Spiel gebildet. Der Hinweis erscheint bei jeder .hdspiel-Datei
und jedem Viewer-Paket (ZIP), nicht beim Öffnen eines einzelnen Videos
oder der state.json.

Zusätzlich gehört die Datei NUTZUNGSHINWEIS.txt mit demselben Text in den
Paketordner, für den Fall, dass jemand das Video ohne Viewer öffnet:

<Spiel> Viewer-Paket.zip
  <Spiel>\
    <Spiel>.hdspiel
    <Spiel>.mp4
    NUTZUNGSHINWEIS.txt
```

## 4. Zeitstempel

Alle Zeiten beziehen sich auf die Position im VIDEO (Videozeit), nicht
auf die Uhrzeit und nicht auf die Spielminute. 0 ist der Anfang der
Videodatei.

Der Viewer speichert Zeiten als Zahl in Sekunden mit bis zu 3
Nachkommastellen:
```text
"zeit": 874.32
```

Beim Einlesen werden außerdem akzeptiert:
```text
"874,32"        Komma als Dezimaltrenner
"14:34"         Minuten:Sekunden
"0:14:34.3"     Stunden:Minuten:Sekunden
```

Passen Video und Zeiten nicht zusammen (z. B. weil die Aufnahme später
gestartet wurde), lassen sich im Viewer unter Spielinfos alle Szenen,
Zeichnungen und Abschnitte gemeinsam um X Sekunden verschieben.

## 5. Einbindung des Videos

Das Feld "video" enthält den Pfad zum Video RELATIV zur .hdspiel-Datei,
mit "/" als Trenner:

```text
"video": "Spiel.mp4"              Video liegt im selben Ordner
"video": "Videos/Spiel.mp4"       Video liegt im Unterordner
```

Liegt das Video beim Speichern auf einem anderen Laufwerk oder in einem
übergeordneten Ordner, schreibt der Viewer den vollständigen Pfad (z. B. "H:\\Highlight Desk\\Spiel.mp4").
Für das Weitergeben sollte das Video immer im selben Ordner liegen.

So sucht der Viewer das Video beim Öffnen, in dieser Reihenfolge:
```text
1. Pfad aus "video" (relativ zur .hdspiel-Datei oder absolut)
2. nur der Dateiname aus "video" im Ordner der .hdspiel-Datei
3. ein Video mit gleichem Namen wie die .hdspiel-Datei
   (Spiel.hdspiel findet Spiel.mp4, .m4v, .mov, .mkv, .webm, .ogv)
4. das einzige Video im Ordner, falls dort genau eines liegt
Wird nichts gefunden, fragt der Viewer nach dem Video.
```

Umgekehrt: Wird ein Video geöffnet, sucht der Viewer im selben Ordner
nach Spiel.hdspiel, Spiel.tags.json, Spiel.json oder Spiel.csv, danach
nach einer .hdspiel-Datei, deren "video" auf dieses Video zeigt.

## 6. Vollständiges Beispiel

{
  "format": "highlight-desk-spiel",
  "version": 1,
  "erstelltMit": "Highlight Desk Viewer 1.0.0",
  "sportart": "fussball",
  "heim": { "name": "FT Groß-Midlum II", "farbe": "#c8202f" },
  "gast": { "name": "SV Concordia Suurhusen II", "farbe": "#1470b8" },
  "datum": "2026-10-25",
  "wettbewerb": "Herren, 3. Kreisklasse",
  "ergebnis": "2:1",
  "video": "Spiel.mp4",
  "abschnitte": [
```text
 { "name": "1. Halbzeit", "start": 130, "minuteStart": 0, "laenge": 45 },
 { "name": "Halbzeitpause", "start": 2930, "minuteStart": null },
 { "name": "2. Halbzeit", "start": 3850, "minuteStart": 45, "laenge": 45 }
```

  ],
  "tags": [
```text
 { "id": "hd1", "zeit": 874.32, "typ": "Tor", "team": "heim",
   "stand": "1:0", "spieler": "9 Müller / 7 Peters",
   "text": "Kopfball nach Ecke",
   "zeichnung": {
     "zeit": 876.0,
     "formen": [
       { "t": "route", "c": "#ffd34d", "w": 5,
         "pts": [[0.62, 0.70], [0.66, 0.62], [0.71, 0.55], [0.78, 0.42]] },
       { "t": "ellipse", "c": "#ff3b4e", "w": 5,
         "pts": [[0.74, 0.38], [0.83, 0.46]] }
     ]
   } },
 { "id": "hd2", "zeit": 1650, "typ": "Gelbe Karte", "team": "gast",
   "spieler": "5 Ahrens" },
 { "id": "hd3", "zeit": 4410.5, "typ": "Tor", "team": "gast",
   "stand": "1:1", "spieler": "11 Behrends" },
 { "id": "hd4", "zeit": 5200, "typ": "Tor", "team": "heim",
   "stand": "2:1", "titel": "Siegtreffer", "dauer": 15 }
```

  ]
}

## 7. Was der Viewer sonst noch einliest

Diese Dateien kann der Viewer öffnen. Mit "Speichern" wird daraus
immer eine .hdspiel-Datei im Format oben.

a) Spielstand aus dem Highlight Desk (daten\state.json)
```text
Erkannt an den Feldern "events" und "teams". Übernommen wird:
  teams.h / teams.a      name, short, color  ->  heim / gast
  sport                  ->  sportart
  info                   ->  wettbewerb
  score                  ->  ergebnis
  len[sportart]          ->  Länge eines Abschnitts in Minuten
  h1, h1End, h2, h2End   ->  Abschnitte (Fußball, Handball)
  h1, q2, h1End, h2, q4  ->  Viertel (American Football)
  events[]:
    id      ->  id ("hd" + id)
    t       ->  zeit (Videozeit in Sekunden)
    type    ->  typ (Kürzel wird übersetzt, z. B. gelb = Gelbe Karte)
    side    ->  team (h = heim, a = gast)
    st      ->  stand (nur wenn sc = true)
    p1, p2  ->  spieler ("p1 / p2")
    note    ->  text
```

b) Einfache Liste
```text
Eine JSON-Datei, die nur aus einer Liste von Szenen besteht:
[ { "zeit": "14:34", "typ": "Tor", "team": "heim" }, ... ]
```

c) CSV-Datei
```text
Trennzeichen Semikolon, Komma oder Tabulator (wird erkannt).
Erste Zeile mit Spaltennamen, z. B.:
  zeit;typ;team;titel;text
Auch die replays.csv aus dem Highlight Desk funktioniert
(Videozeit;Spielminute;Team;Ereignis;Spieler;Vorlage;Datei).
Ohne erkennbare Kopfzeile gilt die Reihenfolge
zeit, typ, team, titel, text.
```

Alternative Feldnamen beim Einlesen (für Daten aus anderen Programmen):
```text
zeit     auch: videozeit, time, t, start, sekunden, seconds,
               timestamp, position
typ      auch: ereignis, type, kategorie, category, label, art
team     auch: mannschaft, seite, side. Werte: heim, home, h, 1 /
               gast, away, a, g, 2 oder der Mannschaftsname
titel    auch: title, name
stand    auch: st, spielstand, score
text     auch: beschreibung, description, notiz, note, kommentar
spieler  auch: player, p1
dauer    auch: duration, laenge, oder "ende"/"end" minus zeit
minute   auch: spielminute
heim     auch: home, heimteam, heimmannschaft
gast     auch: away, gastteam, gastmannschaft
tags     auch: szenen, markierungen, events, markers, highlights
abschnitte auch: perioden, halbzeiten, sections
Statt "abschnitte" geht auch "anpfiff" (und "anpfiff2") als
Videozeit des Anpfiffs der 1. (und 2.) Halbzeit.
```

## 8. Regeln für Programme, die .hdspiel schreiben

- Immer "format": "highlight-desk-spiel" und "version": 1 setzen.
- Zeiten als Sekunden (Zahl) bezogen auf den Anfang der Videodatei.
- team nur als "heim", "gast" oder weglassen.
- "video" als Dateiname relativ zur .hdspiel-Datei, Video in denselben
  Ordner legen.
- Leere Felder weglassen statt leere Texte zu schreiben.
- Unbekannte zusätzliche Felder stören den Viewer nicht, werden beim
  Speichern aber nicht übernommen.
