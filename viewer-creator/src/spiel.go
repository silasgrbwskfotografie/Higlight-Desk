package main

// Aufbau der .hdspiel Datei aus CSV und Formular (Format: viewer/docs/hdspiel-Format.md).

import (
	"bytes"
	"encoding/csv"
	"encoding/json"
	"fmt"
	"math"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

type Team struct {
	Name  string `json:"name"`
	Farbe string `json:"farbe"`
}

type Abschnitt struct {
	Name        string  `json:"name"`
	Start       float64 `json:"start"`
	MinuteStart *int    `json:"minuteStart"`
	Laenge      *int    `json:"laenge,omitempty"`
}

type Tag struct {
	ID      string   `json:"id"`
	Zeit    float64  `json:"zeit"`
	Typ     string   `json:"typ"`
	Team    string   `json:"team,omitempty"`
	Titel   string   `json:"titel,omitempty"`
	Stand   string   `json:"stand,omitempty"`
	Spieler string   `json:"spieler,omitempty"`
	Text    string   `json:"text,omitempty"`
	Dauer   *float64 `json:"dauer,omitempty"`
	Minute  string   `json:"minute,omitempty"`
}

type Nutzung struct {
	PaketID    string `json:"paketId"`
	Spiel      string `json:"spiel"`
	Datum      string `json:"datum"`
	Empfaenger string `json:"empfaenger,omitempty"`
}

type Spiel struct {
	Format          string      `json:"format"`
	Version         int         `json:"version"`
	ErstelltMit     string      `json:"erstelltMit"`
	Sportart        string      `json:"sportart"`
	Heim            Team        `json:"heim"`
	Gast            Team        `json:"gast"`
	Datum           string      `json:"datum,omitempty"`
	Wettbewerb      string      `json:"wettbewerb,omitempty"`
	Ergebnis        string      `json:"ergebnis,omitempty"`
	Video           string      `json:"video"`
	Abschnitte      []Abschnitt `json:"abschnitte,omitempty"`
	Nutzungshinweis *Nutzung    `json:"nutzungshinweis,omitempty"`
	Tags            []Tag       `json:"tags"`
}

// Form sind die Eingaben der Oberfläche (IDs aus web/index.html).
type Form struct {
	HeimName    string   `json:"heimName"`
	HeimFarbe   string   `json:"heimFarbe"`
	GastName    string   `json:"gastName"`
	GastFarbe   string   `json:"gastFarbe"`
	Datum       string   `json:"datum"`
	Sportart    string   `json:"sportart"`
	Wettbewerb  string   `json:"wettbewerb"`
	Ergebnis    string   `json:"ergebnis"`
	Empfaenger  string   `json:"empfaenger"`
	Anpfiff1    string   `json:"anpfiff1"`
	Anpfiff2    string   `json:"anpfiff2"`
	Q1          string   `json:"q1"`
	Q2          string   `json:"q2"`
	Q3          string   `json:"q3"`
	Q4          string   `json:"q4"`
	Offset      string   `json:"offset"`
	Eigentor    string   `json:"eigentor"`
	ReplayKeep  bool     `json:"replayKeep"`
	KeepOutside bool     `json:"keepOutside"`
	Folders     []string `json:"folders,omitempty"`
}

type Problem struct {
	Line int    `json:"line"`
	Text string `json:"text"`
	Why  string `json:"why"`
}

// ---------------------------------------------------------------- CSV

type Folder struct {
	Name  string `json:"name"`
	Count int    `json:"count"`
}

type CSVData struct {
	Name    string     `json:"name"`
	Rows    int        `json:"rows"`
	Delim   string     `json:"delim"`
	Header  bool       `json:"header"`
	Cols    []string   `json:"cols"`
	Folders []Folder   `json:"folders,omitempty"`
	rows    [][]string // Datenzeilen ohne Kopfzeile
	first   int        // Zeilennummer der ersten Datenzeile (für Hinweise)
	col     map[string]int
}

// Spaltennamen (klein geschrieben) -> Feld. Alternativen laut hdspiel-Format.md Abschnitt 7.
var aliases = map[string][]string{
	"zeit":    {"zeit", "videozeit", "time", "t", "start", "sekunden", "seconds", "timestamp", "position", "sekunde", "sec"},
	"typ":     {"typ", "ereignis", "type", "kategorie", "category", "label", "art"},
	"team":    {"team", "mannschaft", "seite", "side"},
	"titel":   {"titel", "title", "name"},
	"stand":   {"stand", "st", "spielstand", "score"},
	"text":    {"text", "beschreibung", "description", "notiz", "note", "kommentar"},
	"spieler": {"spieler", "player", "p1"},
	"vorlage": {"vorlage", "p2", "assist"},
	"dauer":   {"dauer", "duration", "laenge", "länge"},
	"ende":    {"ende", "end"},
	"minute":  {"minute", "spielminute"},
	"datei":   {"datei", "file", "pfad", "path"},
}

// Reihenfolge ohne Kopfzeile.
var noHeader = []string{"zeit", "typ", "team", "titel", "text"}

func decodeText(b []byte) string {
	b = bytes.TrimPrefix(b, []byte("\xef\xbb\xbf"))
	if utf8.Valid(b) {
		return string(b)
	}
	// shortcut: Windows-1252 nur als Latin-1 gelesen (ohne €, „ usw.), reicht für Namen und Ereignisse.
	r := make([]rune, len(b))
	for i, c := range b {
		r[i] = rune(c)
	}
	return string(r)
}

func detectDelim(line string) rune {
	best, n := ';', -1
	for _, d := range []rune{';', ',', '\t'} {
		if c := strings.Count(line, string(d)); c > n {
			best, n = d, c
		}
	}
	return best
}

func delimName(d rune) string {
	switch d {
	case '\t':
		return "Tabulator"
	case ',':
		return "Komma"
	}
	return "Semikolon"
}

func parseCSV(name string, data []byte) (*CSVData, error) {
	text := strings.ReplaceAll(decodeText(data), "\r\n", "\n")
	if strings.TrimSpace(text) == "" {
		return nil, fmt.Errorf("Die CSV Datei ist leer")
	}
	firstLine := text
	if i := strings.IndexByte(text, '\n'); i >= 0 {
		firstLine = text[:i]
	}
	d := detectDelim(firstLine)
	r := csv.NewReader(strings.NewReader(text))
	r.Comma = d
	r.LazyQuotes = true
	r.FieldsPerRecord = -1
	all, err := r.ReadAll()
	if err != nil {
		return nil, fmt.Errorf("CSV nicht lesbar: %v", err)
	}
	var rows [][]string
	for _, row := range all {
		if strings.TrimSpace(strings.Join(row, "")) != "" {
			rows = append(rows, row)
		}
	}
	if len(rows) == 0 {
		return nil, fmt.Errorf("Die CSV Datei ist leer")
	}
	c := &CSVData{Name: name, Delim: delimName(d), col: map[string]int{}, first: 1}
	for i, h := range rows[0] {
		key := strings.ToLower(strings.TrimSpace(h))
		for field, names := range aliases {
			for _, a := range names {
				if key == a {
					if _, dup := c.col[field]; !dup {
						c.col[field] = i
					}
				}
			}
		}
	}
	if _, ok := c.col["zeit"]; ok {
		c.Header = true
		for _, h := range rows[0] {
			c.Cols = append(c.Cols, strings.TrimSpace(h))
		}
		rows = rows[1:]
		c.first = 2
	} else {
		c.col = map[string]int{}
		for i, f := range noHeader {
			c.col[f] = i
		}
	}
	c.rows = rows
	c.Rows = len(rows)
	if i, ok := c.col["datei"]; ok {
		count := map[string]int{}
		var order []string
		for _, row := range rows {
			f := folderOf(cell(row, i))
			if count[f] == 0 {
				order = append(order, f)
			}
			count[f]++
		}
		if len(order) > 1 {
			for _, f := range order {
				c.Folders = append(c.Folders, Folder{f, count[f]})
			}
		}
	}
	return c, nil
}

func cell(row []string, i int) string {
	if i < 0 || i >= len(row) {
		return ""
	}
	return strings.TrimSpace(row[i])
}

func (c *CSVData) get(row []string, field string) string {
	i, ok := c.col[field]
	if !ok {
		return ""
	}
	return cell(row, i)
}

// folderOf: Name des Ordners, in dem die Replay Datei liegt (eine Aufnahme pro Ordner).
func folderOf(p string) string {
	p = strings.ReplaceAll(p, "\\", "/")
	d := filepath.Base(filepath.Dir(filepath.FromSlash(p)))
	if d == "." || d == "" || d == string(filepath.Separator) {
		return "(ohne Ordner)"
	}
	return d
}

// ---------------------------------------------------------------- Zeiten

// parseTime liest Sekunden ("874,32", "874.3"), "mm:ss" oder "hh:mm:ss(.f)".
func parseTime(s string) (float64, bool) {
	s = strings.TrimSpace(strings.TrimSuffix(strings.TrimSpace(s), "s"))
	if s == "" {
		return 0, false
	}
	s = strings.ReplaceAll(s, ",", ".")
	neg := strings.HasPrefix(s, "-")
	s = strings.TrimPrefix(strings.TrimPrefix(s, "-"), "+")
	parts := strings.Split(s, ":")
	if len(parts) > 3 {
		return 0, false
	}
	var v float64
	for _, p := range parts {
		f, err := strconv.ParseFloat(p, 64)
		if err != nil || f < 0 || math.IsInf(f, 0) || math.IsNaN(f) {
			return 0, false
		}
		v = v*60 + f
	}
	if neg {
		v = -v
	}
	return v, true
}

func round3(f float64) float64 { return math.Round(f*1000) / 1000 }

// ---------------------------------------------------------------- Teams und Punkte

var nonAlnum = regexp.MustCompile(`[^\p{L}\p{N}]+`)

func norm(s string) string {
	return strings.TrimSpace(nonAlnum.ReplaceAllString(strings.ToLower(s), " "))
}

// matchTeam ordnet einen Eintrag der Team Spalte "heim", "gast" oder "" zu.
// Teilnamen passen in beide Richtungen ("Groß-Midlum II" passt zu "FT Groß-Midlum II").
func matchTeam(v, heim, gast string) (string, bool) {
	n := norm(v)
	switch n {
	case "":
		return "", true
	case "heim", "home", "h", "1", "heimteam", "heimmannschaft":
		return "heim", true
	case "gast", "away", "a", "g", "2", "gastteam", "gastmannschaft":
		return "gast", true
	}
	score := func(name string) int {
		m := norm(name)
		if m == "" {
			return 0
		}
		if m == n {
			return 1000
		}
		if strings.Contains(" "+m+" ", " "+n+" ") || strings.Contains(" "+n+" ", " "+m+" ") {
			return 100 + len(m)
		}
		return 0
	}
	h, g := score(heim), score(gast)
	switch {
	case h > g:
		return "heim", true
	case g > h:
		return "gast", true
	}
	return "", false
}

func words(t string) []string { return strings.Fields(norm(t)) }

// punkte für ein Ereignis je Sportart. Eigentor wird extra behandelt.
func punkte(sport, typ string) int {
	w := words(typ)
	j := strings.Join(w, " ")
	if sport == "football" {
		switch {
		case strings.Contains(j, "touchdown") || j == "td":
			return 6
		case strings.Contains(j, "field goal") || strings.Contains(j, "fieldgoal") || j == "fg":
			return 3
		case strings.Contains(j, "safety") || j == "sf":
			return 2
		case strings.Contains(j, "2 point") || strings.Contains(j, "two point") || strings.Contains(j, "2 punkte") || j == "2pt" || j == "2p":
			return 2
		case strings.Contains(j, "extrapunkt") || strings.Contains(j, "extra point") || j == "pat" || j == "xp":
			return 1
		}
		return 0
	}
	if strings.Contains(j, "verhindert") || strings.Contains(j, "aberkannt") || strings.Contains(j, "kein tor") {
		return 0
	}
	for _, x := range w {
		if x == "tor" || (strings.HasSuffix(x, "tor") && x != "motor") {
			return 1
		}
	}
	return 0
}

func isEigentor(typ string) bool { return strings.Contains(norm(typ), "eigentor") }

var standRe = regexp.MustCompile(`^\s*(\d+)\s*[:\-]\s*(\d+)\s*$`)

// ---------------------------------------------------------------- Spiel bauen

type Built struct {
	Spiel    *Spiel
	Name     string
	Problems []Problem
	Skipped  int
	Stand    string
}

func sportKey(s string) string {
	switch strings.ToLower(s) {
	case "american football", "football":
		return "football"
	case "handball":
		return "handball"
	case "andere":
		return "andere"
	}
	return "fussball"
}

func ip(i int) *int { return &i }

func offsetSeconds(f *Form) (float64, error) {
	if strings.TrimSpace(f.Offset) == "" {
		return 0, nil
	}
	v, ok := parseTime(f.Offset)
	if !ok {
		return 0, fmt.Errorf("Zeitversatz %q ist keine Zahl", f.Offset)
	}
	return v, nil
}

func abschnitte(f *Form, sport string, off float64) ([]Abschnitt, error) {
	var out []Abschnitt
	add := func(name, val string, ms, l *int) error {
		if strings.TrimSpace(val) == "" {
			return nil
		}
		t, ok := parseTime(val)
		if !ok {
			return fmt.Errorf("%s: %q ist keine Videozeit (hh:mm:ss)", name, val)
		}
		out = append(out, Abschnitt{Name: name, Start: round3(t + off), MinuteStart: ms, Laenge: l})
		return nil
	}
	var err error
	if sport == "football" {
		// Football: Spieluhr läuft nicht mit der Videozeit, daher keine Minute (minuteStart null).
		for i, v := range []string{f.Q1, f.Q2, f.Q3, f.Q4} {
			if e := add(fmt.Sprintf("%d. Viertel", i+1), v, nil, nil); e != nil && err == nil {
				err = e
			}
		}
		return out, err
	}
	l := map[string]int{"fussball": 45, "handball": 30}[sport]
	if l == 0 {
		err = add("1. Halbzeit", f.Anpfiff1, nil, nil)
		if e := add("2. Halbzeit", f.Anpfiff2, nil, nil); err == nil {
			err = e
		}
		return out, err
	}
	err = add("1. Halbzeit", f.Anpfiff1, ip(0), ip(l))
	if e := add("2. Halbzeit", f.Anpfiff2, ip(l), ip(l)); err == nil {
		err = e
	}
	return out, err
}

// minuteAt rechnet wie der Viewer (hdspiel-Format.md 3.2).
func minuteAt(ab []Abschnitt, t float64) string {
	var a *Abschnitt
	for i := range ab {
		if ab[i].Start <= t {
			a = &ab[i]
		}
	}
	if a == nil || a.MinuteStart == nil {
		return ""
	}
	m := *a.MinuteStart + int(math.Floor((t-a.Start)/60)) + 1
	if a.Laenge != nil && m > *a.MinuteStart+*a.Laenge {
		end := *a.MinuteStart + *a.Laenge
		return fmt.Sprintf("%d+%d'", end, m-end)
	}
	return fmt.Sprintf("%d'", m)
}

var unsafeChars = regexp.MustCompile(`[<>:"/\\|?*\x00-\x1f]`)

func safeName(s string) string {
	s = unsafeChars.ReplaceAllString(s, " ")
	s = strings.Join(strings.Fields(s), " ")
	return strings.Trim(s, ". ")
}

func spielName(f *Form) string {
	return safeName(fmt.Sprintf("%s gegen %s %s", strings.TrimSpace(f.HeimName), strings.TrimSpace(f.GastName), f.Datum))
}

var translit = strings.NewReplacer("ä", "ae", "ö", "oe", "ü", "ue", "ß", "ss", "é", "e", "è", "e", "á", "a", "à", "a", "ó", "o", "í", "i", "ç", "c", "ñ", "n")

// slug: längstes Wort des Namens, ohne Sonderzeichen ("FT Groß-Midlum II" -> "grossmidlum").
func slug(name string) string {
	best := ""
	for _, w := range strings.Fields(strings.ToLower(name)) {
		w = translit.Replace(w)
		w = strings.Map(func(r rune) rune {
			if (r >= 'a' && r <= 'z') || unicode.IsDigit(r) {
				return r
			}
			return -1
		}, w)
		if len(w) >= len(best) {
			best = w
		}
	}
	return best
}

func paketID(f *Form) string {
	parts := []string{f.Datum, slug(f.HeimName), slug(f.GastName)}
	var out []string
	for _, p := range parts {
		if p != "" {
			out = append(out, p)
		}
	}
	return strings.Join(out, "-")
}

func datumDE(iso string) string {
	if p := strings.Split(iso, "-"); len(p) == 3 {
		return p[2] + "." + p[1] + "." + p[0]
	}
	return iso
}

var hexColor = regexp.MustCompile(`^#[0-9a-fA-F]{6}$`)

func farbe(v, def string) string {
	if hexColor.MatchString(v) {
		return strings.ToLower(v)
	}
	return def
}

func validate(f *Form) error {
	switch {
	case strings.TrimSpace(f.HeimName) == "":
		return fmt.Errorf("Bitte die Heimmannschaft eintragen")
	case strings.TrimSpace(f.GastName) == "":
		return fmt.Errorf("Bitte die Gastmannschaft eintragen")
	case !regexp.MustCompile(`^\d{4}-\d{2}-\d{2}$`).MatchString(f.Datum):
		return fmt.Errorf("Bitte das Datum des Spiels eintragen")
	}
	return nil
}

// buildSpiel setzt das Spiel zusammen. duration = Videolänge in Sekunden (0 = unbekannt).
func buildSpiel(f *Form, c *CSVData, duration float64, version string) (*Built, error) {
	if err := validate(f); err != nil {
		return nil, err
	}
	off, err := offsetSeconds(f)
	if err != nil {
		return nil, err
	}
	sport := sportKey(f.Sportart)
	ab, err := abschnitte(f, sport, off)
	if err != nil {
		return nil, err
	}
	name := spielName(f)
	b := &Built{Name: name}
	s := &Spiel{
		Format: "highlight-desk-spiel", Version: 1,
		ErstelltMit: "Highlight Desk Viewer Creator " + version,
		Sportart:    sport,
		Heim:        Team{strings.TrimSpace(f.HeimName), farbe(f.HeimFarbe, "#c8202f")},
		Gast:        Team{strings.TrimSpace(f.GastName), farbe(f.GastFarbe, "#1470b8")},
		Datum:       f.Datum, Wettbewerb: strings.TrimSpace(f.Wettbewerb),
		Video:      name + ".mp4",
		Abschnitte: ab,
		Nutzungshinweis: &Nutzung{
			PaketID: paketID(f), Spiel: s2(f.HeimName) + " gegen " + s2(f.GastName),
			Datum: datumDE(f.Datum), Empfaenger: strings.TrimSpace(f.Empfaenger),
		},
		Tags: []Tag{},
	}
	b.Spiel = s
	if c == nil {
		return nil, fmt.Errorf("Bitte zuerst die CSV Datei wählen")
	}
	want := map[string]bool{}
	for _, x := range f.Folders {
		want[x] = true
	}
	_, hasDatei := c.col["datei"]
	var h, g int
	scored := false
	n := 0
	for i, row := range c.rows {
		line := c.first + i
		raw := strings.Join(row, " ")
		if len(want) > 0 && hasDatei && !want[folderOf(c.get(row, "datei"))] {
			b.Skipped++
			continue
		}
		t, ok := parseTime(c.get(row, "zeit"))
		if !ok {
			b.Skipped++
			b.Problems = append(b.Problems, Problem{line, raw, "Zeit nicht lesbar, übersprungen"})
			continue
		}
		typ := c.get(row, "typ")
		if typ == "" {
			typ = "Szene"
		}
		if strings.Contains(strings.ToLower(typ), "replay") && !f.ReplayKeep {
			b.Skipped++
			continue
		}
		t = round3(t + off)
		if t < 0 || (duration > 0 && t > duration) {
			if !f.KeepOutside {
				b.Skipped++
				b.Problems = append(b.Problems, Problem{line, raw, "außerhalb der Videolänge, weggelassen"})
				continue
			}
			b.Problems = append(b.Problems, Problem{line, raw, "außerhalb der Videolänge, trotzdem behalten"})
		}
		team, ok := matchTeam(c.get(row, "team"), s.Heim.Name, s.Gast.Name)
		if !ok {
			b.Problems = append(b.Problems, Problem{line, raw, fmt.Sprintf("%q passt zu keiner Mannschaft, ohne Team übernommen", c.get(row, "team"))})
		}
		n++
		tg := Tag{ID: fmt.Sprintf("hd%d", n), Zeit: t, Typ: typ, Team: team, Titel: c.get(row, "titel"), Text: c.get(row, "text")}
		sp, vo := c.get(row, "spieler"), c.get(row, "vorlage")
		switch {
		case sp != "" && vo != "":
			tg.Spieler = sp + " / " + vo
		default:
			tg.Spieler = sp + vo
		}
		if v, ok := parseTime(c.get(row, "dauer")); ok && v > 0 {
			tg.Dauer = &v
		} else if e, ok := parseTime(c.get(row, "ende")); ok && e+off > t {
			d := round3(e + off - t)
			tg.Dauer = &d
		}
		if m := c.get(row, "minute"); m != "" && m != "-" {
			tg.Minute = m
		} else {
			tg.Minute = minuteAt(ab, t)
		}
		if st := standRe.FindStringSubmatch(c.get(row, "stand")); st != nil {
			h, _ = strconv.Atoi(st[1])
			g, _ = strconv.Atoi(st[2])
			tg.Stand = fmt.Sprintf("%d:%d", h, g)
			scored = true
		} else if p := punkte(sport, typ); p > 0 && team != "" {
			side := team
			if isEigentor(typ) && f.Eigentor == "verursacht" {
				side = map[string]string{"heim": "gast", "gast": "heim"}[team]
			}
			if side == "heim" {
				h += p
			} else {
				g += p
			}
			tg.Stand = fmt.Sprintf("%d:%d", h, g)
			scored = true
		}
		s.Tags = append(s.Tags, tg)
	}
	if scored {
		b.Stand = fmt.Sprintf("%d:%d", h, g)
	}
	s.Ergebnis = strings.TrimSpace(f.Ergebnis)
	if s.Ergebnis == "" {
		s.Ergebnis = b.Stand
	}
	return b, nil
}

func s2(s string) string { return strings.TrimSpace(s) }

func marshalSpiel(s *Spiel) ([]byte, error) {
	var buf bytes.Buffer
	e := json.NewEncoder(&buf)
	e.SetEscapeHTML(false)
	e.SetIndent("", "  ")
	if err := e.Encode(s); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

// nutzungsText füllt die Vorlage: UTF-8 mit BOM, Zeilenende CRLF.
func nutzungsText(tpl []byte, n *Nutzung) []byte {
	t := decodeText(tpl)
	t = strings.NewReplacer("<spiel>", n.Spiel, "<datum>", n.Datum, "<empfaenger>", n.Empfaenger, "<paketId>", n.PaketID).Replace(t)
	t = strings.ReplaceAll(strings.ReplaceAll(t, "\r\n", "\n"), "\n", "\r\n")
	return append([]byte("\xef\xbb\xbf"), t...)
}
