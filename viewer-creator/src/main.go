//go:build windows

// Highlight Desk Viewer Creator: erstellt aus Spielvideo (MP4) und CSV das Viewer-Paket (ZIP).
// Lokaler Server auf 127.0.0.1, Oberfläche in Edge oder Chrome als App Fenster.
package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"
)

// Version ist eine Variable, damit Tests eine ältere Kopie bauen können (-ldflags -X main.Version=...).
var Version = "1.3.0"

//go:embed web/index.html web/icon.png
var web embed.FS

type Settings struct {
	Form      *Form  `json:"form,omitempty"`
	FFmpeg    string `json:"ffmpeg,omitempty"`
	OutDir    string `json:"outDir,omitempty"`
	VideoDir  string `json:"videoDir,omitempty"`
	CSVDir    string `json:"csvDir,omitempty"`
	UpdateOff bool   `json:"updateOff,omitempty"` // Updates nicht suchen
}

type Job struct {
	Running bool    `json:"running"`
	Pct     float64 `json:"pct"`
	Step    string  `json:"step"`
	Error   string  `json:"error,omitempty"`
	Result  string  `json:"result,omitempty"`
}

var (
	mu       sync.Mutex
	settings Settings
	video    string
	vinfo    *MP4Info
	csvd     *CSVData
	job      Job
	lastZip  string
	lastPing = time.Now()

	upd     *Release // neuere Version, falls gefunden
	updMsg  string   // Fehler oder Fortschritt der Installation
	updBusy bool
)

func settingsDir() string {
	d := os.Getenv("APPDATA")
	if d == "" {
		d, _ = os.UserConfigDir()
	}
	d = filepath.Join(d, "Highlight Desk Viewer Creator")
	os.MkdirAll(d, 0o755)
	return d
}

func templatePath() string { return filepath.Join(settingsDir(), "NUTZUNGSHINWEIS.txt") }

func loadSettings() {
	b, err := os.ReadFile(filepath.Join(settingsDir(), "settings.json"))
	if err == nil {
		json.Unmarshal(b, &settings)
	}
}

func saveSettings() {
	b, _ := json.MarshalIndent(settings, "", "  ")
	os.WriteFile(filepath.Join(settingsDir(), "settings.json"), b, 0o644)
}

func jsonOut(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	jsonOut(w, map[string]any{"ok": false, "error": err.Error()})
}

func readForm(r *http.Request) (*Form, error) {
	f := &Form{}
	if err := json.NewDecoder(r.Body).Decode(f); err != nil {
		return nil, fmt.Errorf("Formular nicht lesbar: %v", err)
	}
	return f, nil
}

func fileExists(p string) bool { st, err := os.Stat(p); return err == nil && !st.IsDir() }

// videoJSON beschreibt das gewählte Video für die Oberfläche. mu muss gehalten werden.
func videoJSON() map[string]any {
	if vinfo == nil {
		return map[string]any{"ok": false}
	}
	need := vinfo.VCodec != "H.264" || (vinfo.ACodec != "" && vinfo.ACodec != "AAC")
	return map[string]any{"ok": true, "name": filepath.Base(video), "vcodec": vinfo.VCodec, "acodec": vinfo.ACodec,
		"fps": vinfo.FPS, "duration": vinfo.Duration, "need": need, "ffmpeg": !need || findFFmpeg(settings.FFmpeg) != ""}
}

func handlers() *http.ServeMux {
	m := http.NewServeMux()
	m.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		b, _ := web.ReadFile("web/index.html")
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		w.Write(b)
	})
	m.HandleFunc("/icon.png", func(w http.ResponseWriter, r *http.Request) {
		b, _ := web.ReadFile("web/icon.png")
		w.Header().Set("Content-Type", "image/png")
		w.Write(b)
	})
	m.HandleFunc("/api/ping", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		lastPing = time.Now()
		mu.Unlock()
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/init", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		jsonOut(w, map[string]any{"version": Version, "template": fileExists(templatePath()), "form": settings.Form})
	})
	m.HandleFunc("/api/video", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		jsonOut(w, videoJSON())
	})
	m.HandleFunc("/api/pick/video", func(w http.ResponseWriter, r *http.Request) {
		p := nativeOpenFile("Spielvideo wählen", settings.VideoDir, "MP4 Video (*.mp4)", "*.mp4;*.m4v;*.mov", "Alle Dateien (*.*)", "*.*")
		if p == "" {
			jsonOut(w, map[string]any{"ok": false})
			return
		}
		info, err := analyzeMP4(p)
		if err != nil {
			fail(w, fmt.Errorf("%s: %v", filepath.Base(p), err))
			return
		}
		mu.Lock()
		defer mu.Unlock()
		video, vinfo = p, info
		settings.VideoDir = filepath.Dir(p)
		saveSettings()
		jsonOut(w, videoJSON())
	})
	m.HandleFunc("/api/pick/csv", func(w http.ResponseWriter, r *http.Request) {
		p := nativeOpenFile("CSV Datei mit den Szenen wählen", settings.CSVDir, "CSV Datei (*.csv;*.txt)", "*.csv;*.txt", "Alle Dateien (*.*)", "*.*")
		if p == "" {
			jsonOut(w, map[string]any{"ok": false})
			return
		}
		b, err := os.ReadFile(p)
		if err != nil {
			fail(w, err)
			return
		}
		c, err := parseCSV(filepath.Base(p), b)
		if err != nil {
			fail(w, err)
			return
		}
		mu.Lock()
		defer mu.Unlock()
		csvd = c
		settings.CSVDir = filepath.Dir(p)
		saveSettings()
		out := map[string]any{"ok": true}
		j, _ := json.Marshal(c)
		json.Unmarshal(j, &out)
		jsonOut(w, out)
	})
	m.HandleFunc("/api/pick/ffmpeg", func(w http.ResponseWriter, r *http.Request) {
		p := nativeOpenFile("ffmpeg.exe wählen", "", "ffmpeg.exe", "ffmpeg.exe", "Programme (*.exe)", "*.exe")
		if p == "" {
			jsonOut(w, map[string]any{"ok": false})
			return
		}
		cmd := exec.Command(p, "-version")
		hide(cmd)
		if out, err := cmd.Output(); err != nil || !strings.Contains(string(out), "ffmpeg") {
			fail(w, fmt.Errorf("Das ist kein lauffähiges ffmpeg"))
			return
		}
		mu.Lock()
		settings.FFmpeg = p
		saveSettings()
		mu.Unlock()
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/pick/template", func(w http.ResponseWriter, r *http.Request) {
		p := nativeOpenFile("Vorlage NUTZUNGSHINWEIS.txt wählen", "", "Textdatei (*.txt)", "*.txt")
		if p == "" {
			jsonOut(w, map[string]any{"ok": fileExists(templatePath())})
			return
		}
		b, err := os.ReadFile(p)
		if err == nil {
			err = os.WriteFile(templatePath(), b, 0o644)
		}
		if err != nil {
			fail(w, err)
			return
		}
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/save", func(w http.ResponseWriter, r *http.Request) {
		f, err := readForm(r)
		if err != nil {
			fail(w, err)
			return
		}
		f.Folders = nil
		mu.Lock()
		settings.Form = f
		saveSettings()
		mu.Unlock()
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/preview", func(w http.ResponseWriter, r *http.Request) {
		f, err := readForm(r)
		if err != nil {
			fail(w, err)
			return
		}
		mu.Lock()
		c, dur := csvd, 0.0
		if vinfo != nil {
			dur = vinfo.Duration
		}
		mu.Unlock()
		b, err := buildSpiel(f, c, dur, Version)
		if err != nil {
			fail(w, err)
			return
		}
		jsonOut(w, map[string]any{"ok": true, "name": b.Name, "tags": b.Spiel.Tags, "skipped": b.Skipped, "stand": b.Spiel.Ergebnis,
			"abschnitte": b.Spiel.Abschnitte, "problems": b.Problems})
	})
	m.HandleFunc("/api/build", func(w http.ResponseWriter, r *http.Request) {
		f, err := readForm(r)
		if err != nil {
			fail(w, err)
			return
		}
		mu.Lock()
		running, v, info, c, outDir := job.Running, video, vinfo, csvd, settings.OutDir
		mu.Unlock()
		switch {
		case running:
			fail(w, fmt.Errorf("Es läuft schon eine Erstellung"))
			return
		case info == nil:
			fail(w, fmt.Errorf("Bitte zuerst das Video wählen"))
			return
		case c == nil:
			fail(w, fmt.Errorf("Bitte zuerst die CSV Datei wählen"))
			return
		case !fileExists(templatePath()):
			fail(w, fmt.Errorf("Bitte einmal die Vorlage NUTZUNGSHINWEIS.txt wählen (Schritt 5)"))
			return
		}
		b, err := buildSpiel(f, c, info.Duration, Version)
		if err != nil {
			fail(w, err)
			return
		}
		need := info.VCodec != "H.264" || (info.ACodec != "" && info.ACodec != "AAC")
		ff := findFFmpeg(settings.FFmpeg)
		if need && ff == "" {
			fail(w, fmt.Errorf("Das Video muss umgerechnet werden, aber ffmpeg wurde nicht gefunden. Bitte ffmpeg.exe wählen (Schritt 1)"))
			return
		}
		dir := nativeFolder("Wohin soll das Viewer-Paket gespeichert werden?" + defaultHint(outDir))
		if dir == "" {
			jsonOut(w, map[string]any{"ok": false, "cancel": true})
			return
		}
		mu.Lock()
		settings.OutDir = dir
		saveSettings()
		job = Job{Running: true, Step: "Vorbereiten"}
		mu.Unlock()
		go runJob(b, v, info, need, ff, dir)
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/job", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		jsonOut(w, job)
	})
	m.HandleFunc("/api/update", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		jsonOut(w, map[string]any{"version": Version, "enabled": !settings.UpdateOff, "latest": upd, "busy": updBusy, "msg": updMsg})
	})
	m.HandleFunc("/api/update/set", func(w http.ResponseWriter, r *http.Request) {
		var b struct {
			On bool `json:"on"`
		}
		json.NewDecoder(r.Body).Decode(&b)
		mu.Lock()
		settings.UpdateOff = !b.On
		if !b.On {
			upd = nil
		}
		saveSettings()
		mu.Unlock()
		if b.On {
			go runUpdateCheck()
		}
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/update/install", func(w http.ResponseWriter, r *http.Request) {
		if err := updateInstall(); err != nil {
			fail(w, err)
			return
		}
		jsonOut(w, map[string]any{"ok": true})
	})
	m.HandleFunc("/api/reveal", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		p := lastZip
		mu.Unlock()
		if p != "" {
			revealFile(p)
		}
		jsonOut(w, map[string]any{"ok": p != ""})
	})
	return m
}

func defaultHint(d string) string {
	if d == "" {
		return ""
	}
	return "\nZuletzt: " + d
}

func setStep(step string, pct float64) {
	mu.Lock()
	job.Step, job.Pct = step, pct
	mu.Unlock()
}

func runJob(b *Built, src string, info *MP4Info, need bool, ff, dir string) {
	finish := func(err error, result string) {
		mu.Lock()
		defer mu.Unlock()
		job.Running = false
		if err != nil {
			job.Error = err.Error()
			log.Println("Fehler:", err)
			return
		}
		job.Pct, job.Result, lastZip = 1, result, result
		log.Println("Fertig:", result)
	}
	tpl, err := os.ReadFile(templatePath())
	if err != nil {
		finish(fmt.Errorf("Vorlage NUTZUNGSHINWEIS.txt nicht lesbar: %v", err), "")
		return
	}
	hd, err := marshalSpiel(b.Spiel)
	if err != nil {
		finish(err, "")
		return
	}
	mp4 := src
	// Anteile am Balken: Umrechnen 0..0.6, Prüfen, Packen bis 1.
	conv, crcW := 0.0, 0.5
	if need {
		conv, crcW = 0.6, 0.2
		tmp := filepath.Join(dir, "."+b.Name+".umrechnen.mp4")
		defer os.Remove(tmp)
		err := transcode(ff, src, tmp, info, func(p float64) { setStep("Video wird umgerechnet", p*conv) })
		if err != nil {
			finish(err, "")
			return
		}
		mp4 = tmp
	}
	dest := freeZipName(dir, b.Name)
	files := []packFile{
		{name: b.Name + ".hdspiel", data: hd},
		{name: "NUTZUNGSHINWEIS.txt", data: nutzungsText(tpl, b.Spiel.Nutzungshinweis)},
		{name: b.Name + ".mp4", path: mp4},
	}
	err = writeZip(dest, b.Name, files,
		func(p float64) { setStep("Video wird geprüft", conv+p*crcW) },
		func(p float64) { setStep("Paket wird gepackt", conv+crcW+p*(1-conv-crcW)) })
	finish(err, dest)
}

func browserPath() string {
	var c []string
	for _, env := range []string{"ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"} {
		if b := os.Getenv(env); b != "" {
			c = append(c, filepath.Join(b, `Microsoft\Edge\Application\msedge.exe`), filepath.Join(b, `Google\Chrome\Application\chrome.exe`))
		}
	}
	for _, p := range c {
		if fileExists(p) {
			return p
		}
	}
	return ""
}

func openWindow(url string) {
	if b := browserPath(); b != "" {
		prof := filepath.Join(settingsDir(), "Fenster")
		cmd := exec.Command(b, "--app="+url, "--window-size=1100,860", "--no-first-run", "--no-default-browser-check", "--user-data-dir="+prof)
		if cmd.Start() == nil {
			return
		}
	}
	openURL(url)
}

func main() {
	lf, err := os.OpenFile(filepath.Join(settingsDir(), "creator.log"), os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o644)
	if err == nil {
		log.SetOutput(lf)
	}
	log.Println("Highlight Desk Viewer Creator", Version)
	loadSettings()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		messageBox("Highlight Desk Viewer Creator", "Start nicht möglich: "+err.Error())
		os.Exit(1)
	}
	url := "http://" + ln.Addr().String() + "/"
	log.Println("Oberfläche:", url)
	go func() {
		// Beenden, wenn das Fenster zu ist (keine Pings mehr) und nichts mehr läuft.
		for range time.Tick(5 * time.Second) {
			mu.Lock()
			idle := time.Since(lastPing) > 30*time.Second && !job.Running
			mu.Unlock()
			if idle {
				log.Println("Fenster geschlossen, Ende")
				os.Exit(0)
			}
		}
	}()
	go func() {
		time.Sleep(10 * time.Second)
		for {
			runUpdateCheck()
			time.Sleep(6 * time.Hour)
		}
	}()
	if os.Getenv("HD_NO_BROWSER") == "" {
		openWindow(url)
	}
	log.Fatal(http.Serve(ln, handlers()))
}

func runUpdateCheck() {
	mu.Lock()
	off := settings.UpdateOff
	mu.Unlock()
	if off {
		return
	}
	rel, err := checkUpdate(Version)
	if err != nil {
		log.Println("Update Prüfung:", err) // kein Netz o. Ä.: still weiterlaufen
		return
	}
	mu.Lock()
	if !updBusy {
		upd = rel
	}
	mu.Unlock()
	if rel != nil {
		log.Println("Neue Version verfügbar:", rel.Version)
	}
}

// updateInstall lädt das Setup, prüft es und startet es still in den Programmordner. Danach beendet sich der Creator;
// das Setup startet ihn neu. Bis das Setup läuft, wird nichts verändert.
func updateInstall() error {
	mu.Lock()
	rel, busy, running := upd, updBusy, job.Running
	if rel != nil && !busy && !running {
		updBusy, updMsg = true, "Update "+rel.Version+" wird geladen ..."
	}
	mu.Unlock()
	switch {
	case running:
		return fmt.Errorf("Gerade wird ein Paket erstellt. Bitte danach aktualisieren.")
	case busy:
		return fmt.Errorf("Das Update läuft schon.")
	case rel == nil:
		return fmt.Errorf("Kein neues Update gefunden.")
	}
	failed := func(err error) error {
		mu.Lock()
		updBusy, updMsg = false, ""
		mu.Unlock()
		log.Println("Update fehlgeschlagen:", err)
		return fmt.Errorf("Update fehlgeschlagen: %v Die installierte Version bleibt unverändert.", err)
	}
	setup, err := downloadSetup(rel, filepath.Join(os.TempDir(), "Highlight Desk Viewer Creator Update"))
	if err != nil {
		return failed(err)
	}
	exe, err := os.Executable()
	if err != nil {
		return failed(err)
	}
	// /D= muss das letzte Argument sein und ohne Anführungszeichen stehen (NSIS Regel).
	cmd := exec.Command(setup)
	cmd.SysProcAttr = &syscall.SysProcAttr{CmdLine: `"` + setup + `" /S /D=` + filepath.Dir(exe)}
	if err := cmd.Start(); err != nil {
		return failed(fmt.Errorf("Setup startet nicht: %v.", err))
	}
	log.Println("Update", rel.Version, "gestartet:", setup)
	mu.Lock()
	updMsg = "Update " + rel.Version + " wird installiert. Der Creator startet gleich neu ..."
	mu.Unlock()
	go func() { time.Sleep(1500 * time.Millisecond); os.Exit(0) }()
	return nil
}
