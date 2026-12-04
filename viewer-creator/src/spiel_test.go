package main

import (
	"archive/zip"
	"encoding/binary"
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const replaysCSV = "\xef\xbb\xbfVideozeit;Spielminute;Team;Ereignis;Spieler;Vorlage;Datei\n" +
	"0:02:10;3';Groß-Midlum II;Tor;9 Müller;7 Peters;C:\\Replays\\Spiel1\\a.mp4\n" +
	"0:05:00;6';SV Concordia Suurhusen II;Gelbe Karte;5 Ahrens;;C:\\Replays\\Spiel1\\b.mp4\n" +
	"0:06:00;7';Groß-Midlum II;Replay;;;C:\\Replays\\Spiel1\\c.mp4\n" +
	"0:07:00;8';Suurhusen;Eigentor;4 Behrends;;C:\\Replays\\Spiel1\\d.mp4\n" +
	"kaputt;;;Tor;;;C:\\Replays\\Spiel1\\e.mp4\n" +
	"2:00:00;;Groß-Midlum II;Tor;;;C:\\Replays\\Spiel1\\f.mp4\n" +
	"0:08:00;;Irgendwer;Tor;;;C:\\Replays\\Spiel2\\g.mp4\n"

func form() *Form {
	return &Form{HeimName: "FT Groß-Midlum II", HeimFarbe: "#C8202F", GastName: "SV Concordia Suurhusen II", GastFarbe: "#1470b8",
		Datum: "2026-10-25", Sportart: "Fußball", Empfaenger: "Trainerteam", Anpfiff1: "0:01:00", Anpfiff2: "1:00:00", Eigentor: "bekommt"}
}

func TestReplaysCSV(t *testing.T) {
	c, err := parseCSV("replays.csv", []byte(replaysCSV))
	if err != nil {
		t.Fatal(err)
	}
	if !c.Header || c.Delim != "Semikolon" || c.Rows != 7 || len(c.Folders) != 2 || c.Folders[0] != (Folder{"Spiel1", 6}) {
		t.Fatalf("CSV falsch erkannt: %+v", c)
	}
	b, err := buildSpiel(form(), c, 3600, "test")
	if err != nil {
		t.Fatal(err)
	}
	tags := b.Spiel.Tags
	// Replay, kaputte Zeit und 2:00:00 (> Videolänge) fallen weg.
	if len(tags) != 4 || b.Skipped != 3 {
		t.Fatalf("Szenen %d, übersprungen %d: %+v", len(tags), b.Skipped, tags)
	}
	if g := tags[0]; g.Zeit != 130 || g.Team != "heim" || g.Stand != "1:0" || g.Spieler != "9 Müller / 7 Peters" || g.Minute != "3'" || tags[3].Minute != "8'" {
		t.Errorf("Tor falsch: %+v", g)
	}
	if g := tags[1]; g.Team != "gast" || g.Stand != "" {
		t.Errorf("Karte falsch: %+v", g)
	}
	// Eigentor, Team Spalte = Team, das das Tor bekommt -> zählt für Gast.
	if g := tags[2]; g.Team != "gast" || g.Stand != "1:1" {
		t.Errorf("Eigentor falsch: %+v", g)
	}
	if g := tags[3]; g.Team != "" || g.Stand != "" {
		t.Errorf("unbekanntes Team: %+v", g)
	}
	if b.Spiel.Ergebnis != "1:1" || b.Name != "FT Groß-Midlum II gegen SV Concordia Suurhusen II 2026-10-25" {
		t.Errorf("Ergebnis/Name: %q %q", b.Spiel.Ergebnis, b.Name)
	}
	if b.Spiel.Nutzungshinweis.PaketID != "2026-10-25-grossmidlum-suurhusen" || b.Spiel.Heim.Farbe != "#c8202f" {
		t.Errorf("Nutzung/Farbe: %+v %+v", b.Spiel.Nutzungshinweis, b.Spiel.Heim)
	}
	if len(b.Problems) != 3 {
		t.Errorf("Hinweise: %+v", b.Problems)
	}

	f := form()
	f.Eigentor = "verursacht"
	f.Folders = []string{"Spiel1"}
	f.Offset = "-10"
	f.ReplayKeep = true
	b, _ = buildSpiel(f, c, 3600, "test")
	if len(b.Spiel.Tags) != 4 || b.Spiel.Tags[0].Zeit != 120 || b.Spiel.Tags[3].Stand != "2:0" || b.Spiel.Abschnitte[0].Start != 50 {
		t.Errorf("Optionen falsch: %+v %+v", b.Spiel.Tags, b.Spiel.Abschnitte)
	}
}

func TestFootballAndPlainCSV(t *testing.T) {
	c, err := parseCSV("x.csv", []byte("100,td,heim\n200,FG,2\n250.5,Safety,a\n"))
	if err != nil || c.Header || c.Delim != "Komma" {
		t.Fatal(err, c)
	}
	f := form()
	f.Sportart = "American Football"
	f.Q1, f.Q3 = "0:00:30", "0:40:00"
	b, err := buildSpiel(f, c, 0, "test")
	if err != nil {
		t.Fatal(err)
	}
	if b.Spiel.Sportart != "football" || b.Spiel.Ergebnis != "6:5" || len(b.Spiel.Abschnitte) != 2 || b.Spiel.Abschnitte[1].Name != "3. Viertel" || b.Spiel.Tags[0].Minute != "" {
		t.Errorf("Football: %+v", b.Spiel)
	}
}

func TestMinuteAndTime(t *testing.T) {
	ab := []Abschnitt{{Start: 100, MinuteStart: ip(0), Laenge: ip(45)}, {Start: 4000, MinuteStart: ip(45), Laenge: ip(45)}}
	for in, want := range map[float64]string{50: "", 100: "1'", 159.9: "1'", 160: "2'", 100 + 46*60: "45+2'", 4000: "46'"} {
		if got := minuteAt(ab, in); got != want {
			t.Errorf("minuteAt(%v) = %q, will %q", in, got, want)
		}
	}
	for in, want := range map[string]float64{"874,32": 874.32, "14:34": 874, "0:14:34.3": 874.3, "12s": 12} {
		if got, ok := parseTime(in); !ok || got != want {
			t.Errorf("parseTime(%q) = %v", in, got)
		}
	}
	if _, ok := parseTime("abc"); ok {
		t.Error("abc ist keine Zeit")
	}
	if team, ok := matchTeam("Groß-Midlum", "FT Groß-Midlum II", "SV Concordia Suurhusen II"); team != "heim" || !ok {
		t.Error("Teilname")
	}
	if got := decodeText([]byte("Gro\xdf")); got != "Groß" {
		t.Errorf("Latin-1: %q", got)
	}
}

func TestNutzungsText(t *testing.T) {
	out := string(nutzungsText([]byte("Spiel:      <spiel>\nPaket:      <paketId>\n"), &Nutzung{Spiel: "A gegen B", PaketID: "p1"}))
	if out != "\xef\xbb\xbfSpiel:      A gegen B\r\nPaket:      p1\r\n" {
		t.Errorf("%q", out)
	}
}

// Minimale MP4 Datei: ftyp + moov mit einer H.264 Spur (25 fps, 10 s) und AAC Ton.
func fakeMP4(t *testing.T) string {
	bx := func(typ string, parts ...[]byte) []byte {
		n := 8
		for _, p := range parts {
			n += len(p)
		}
		b := binary.BigEndian.AppendUint32(nil, uint32(n))
		b = append(b, typ...)
		for _, p := range parts {
			b = append(b, p...)
		}
		return b
	}
	u32 := func(v ...uint32) []byte {
		var b []byte
		for _, x := range v {
			b = binary.BigEndian.AppendUint32(b, x)
		}
		return b
	}
	mdhd := bx("mdhd", u32(0, 0, 0, 1000, 10000, 0))
	trak := func(h, fourcc string, extra []byte) []byte {
		entry := bx(fourcc, make([]byte, 28), extra)
		stbl := bx("stbl", bx("stsd", u32(0, 1), entry), bx("stts", u32(0, 1, 250, 40)))
		return bx("trak", bx("mdia", mdhd, bx("hdlr", u32(0, 0), []byte(h), make([]byte, 12)), bx("minf", stbl)))
	}
	esds := bx("esds", u32(0), []byte{0x03, 0x19, 0x00, 0x01, 0x00, 0x04, 0x11, 0x40})
	data := append(bx("ftyp", []byte("isom"), u32(0)), bx("moov", bx("mvhd", u32(0, 0, 0, 1000, 10000)), trak("vide", "avc1", nil), trak("soun", "mp4a", esds))...)
	p := filepath.Join(t.TempDir(), "v.mp4")
	os.WriteFile(p, data, 0o644)
	return p
}

func TestAnalyzeMP4(t *testing.T) {
	info, err := analyzeMP4(fakeMP4(t))
	if err != nil {
		t.Fatal(err)
	}
	if info.VCodec != "H.264" || info.ACodec != "AAC" || info.Duration != 10 || info.FPS != 25 {
		t.Errorf("%+v", info)
	}
	p := filepath.Join(t.TempDir(), "x.mp4")
	os.WriteFile(p, []byte("kein video"), 0o644)
	if _, err := analyzeMP4(p); err == nil {
		t.Error("Textdatei als MP4 erkannt")
	}
}

func TestWriteZip(t *testing.T) {
	dir := t.TempDir()
	vid := fakeMP4(t)
	name := "A gegen B 2026-10-25"
	dest := freeZipName(dir, name)
	err := writeZip(dest, name, []packFile{{name: name + ".hdspiel", data: []byte(`{"a":1}`)}, {name: name + ".mp4", path: vid}}, func(float64) {}, func(float64) {})
	if err != nil {
		t.Fatal(err)
	}
	if filepath.Base(freeZipName(dir, name)) != name+" Viewer-Paket (2).zip" {
		t.Error("zweiter Name")
	}
	z, err := zip.OpenReader(dest)
	if err != nil {
		t.Fatal(err)
	}
	defer z.Close()
	var names []string
	for _, f := range z.File {
		names = append(names, f.Name)
		if f.Method != zip.Store || f.Flags&0x800 == 0 || f.Flags&0x8 != 0 {
			t.Errorf("%s: Methode %d Flags %x", f.Name, f.Method, f.Flags)
		}
		if !strings.HasSuffix(f.Name, "/") {
			r, _ := f.Open()
			if _, err := io.Copy(io.Discard, r); err != nil {
				t.Errorf("%s: %v", f.Name, err) // prüft die CRC
			}
		}
	}
	if strings.Join(names, "|") != name+"/|"+name+"/"+name+".hdspiel|"+name+"/"+name+".mp4" {
		t.Errorf("Inhalt: %v", names)
	}
}

func TestMarshal(t *testing.T) {
	c, _ := parseCSV("r.csv", []byte(replaysCSV))
	b, _ := buildSpiel(form(), c, 3600, "1.2.0")
	j, err := marshalSpiel(b.Spiel)
	if err != nil {
		t.Fatal(err)
	}
	var back map[string]any
	if err := json.Unmarshal(j, &back); err != nil || back["format"] != "highlight-desk-spiel" || back["version"].(float64) != 1 || back["video"] != b.Name+".mp4" {
		t.Errorf("%s", j)
	}
	if strings.Contains(string(j), `"titel": ""`) || strings.Contains(string(j), `\u003c`) {
		t.Error("leere Felder oder HTML Escapes in der Datei")
	}
}
