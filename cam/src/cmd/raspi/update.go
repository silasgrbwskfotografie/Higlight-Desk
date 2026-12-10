package main

// Update des Pi-Empfängers: Hinweis auf dem Bild "Kein Signal" und eine
// kleine Seite auf Port 9712, auf der ein Klick das Update startet.

import (
	"bytes"
	"context"
	"fmt"
	"html"
	"log"
	"net/http"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"time"

	"hdcam/core"
)

const updatePort = 9712

func (a *app) updateFound(r *core.Release) {
	a.updMu.Lock()
	changed := a.updRel == nil || a.updRel.Tag != r.Tag
	a.updRel = r
	a.updMu.Unlock()
	if changed {
		a.osdDirty.Store(true)
	}
}

// updateHint ist der Text unten auf dem Bild "Kein Signal".
func (a *app) updateHint() string {
	a.updMu.Lock()
	defer a.updMu.Unlock()
	if a.updBusy {
		return "Update wird installiert ..."
	}
	if a.updRel == nil {
		return ""
	}
	addr := "die IP dieses Geräts"
	if ips := core.LocalIPv4(); len(ips) > 0 {
		addr = ips[0]
	}
	return fmt.Sprintf("Update %s verfügbar. Installieren im Browser: http://%s:%d", a.updRel.Version, addr, updatePort)
}

func (a *app) serveUpdate() {
	mux := http.NewServeMux()
	mux.HandleFunc("/", a.updatePage)
	mux.HandleFunc("/update", a.updatePost)
	if err := http.ListenAndServe(fmt.Sprintf(":%d", updatePort), mux); err != nil {
		log.Printf("Update-Seite nicht verfügbar (Port %d): %v", updatePort, err)
	}
}

func (a *app) updatePage(w http.ResponseWriter, r *http.Request) {
	if r.URL.Path != "/" {
		http.NotFound(w, r)
		return
	}
	a.updMu.Lock()
	rel, msg, busy := a.updRel, a.updMsg, a.updBusy
	a.updMu.Unlock()
	var b strings.Builder
	fmt.Fprintf(&b, "<p>Installiert: <b>%s</b>. Bild: %s.</p>", core.Version, map[bool]string{true: "läuft", false: "kein Signal"}[a.playing.Load()])
	switch {
	case busy:
		b.WriteString("<p><b>Update wird installiert.</b> Der Empfänger startet gleich neu, diese Seite in einer Minute neu laden.</p>")
	case rel != nil:
		fmt.Fprintf(&b, `<p>Neue Version <b>%s</b> ist verfügbar. <a href="%s" target="_blank">Was ist neu</a></p>`,
			html.EscapeString(rel.Version), html.EscapeString(rel.Page))
		b.WriteString(`<form method="post" action="/update"><button>Jetzt aktualisieren</button></form>`)
		b.WriteString("<p>Nicht möglich, solange ein Bild läuft. Vorher im Sender auf Stop klicken.</p>")
	default:
		b.WriteString("<p>Kein Update vorhanden.</p>")
	}
	if msg != "" {
		fmt.Fprintf(&b, "<p><b>%s</b></p>", html.EscapeString(msg))
	}
	writePage(w, b.String())
}

func writePage(w http.ResponseWriter, body string) {
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	fmt.Fprintf(w, `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Highlight-Desk Cam Raspberry Pi</title>
<style>body{font-family:sans-serif;background:#0a0e0c;color:#eee;max-width:640px;margin:2em auto;padding:0 1em}
a{color:#19b45a}button{background:#19b45a;color:#fff;border:0;padding:.8em 1.6em;font-size:1.1em;border-radius:6px}</style>
<h1>Highlight-Desk Cam Raspberry Pi</h1>%s<p><a href="/">Neu laden</a></p>`, body)
}

func (a *app) updatePost(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Redirect(w, r, "/", http.StatusSeeOther)
		return
	}
	a.updMu.Lock()
	rel := a.updRel
	var refuse string
	switch {
	case a.updBusy:
		refuse = "Das Update läuft schon."
	case rel == nil:
		refuse = "Kein Update vorhanden."
	case a.playing.Load():
		refuse = "Gerade läuft ein Bild. Update erst, wenn der Sender gestoppt ist."
	default:
		a.updBusy, a.updMsg = true, ""
	}
	a.updMu.Unlock()
	if refuse != "" {
		writePage(w, "<p><b>"+refuse+"</b></p>")
		return
	}
	a.osdDirty.Store(true)
	go func() {
		exe, _ := os.Executable()
		err := installUpdate(rel, exe)
		if err != nil {
			log.Printf("Update fehlgeschlagen: %v", err)
			a.updMu.Lock()
			a.updBusy, a.updMsg = false, "Update fehlgeschlagen: "+err.Error()+". Die bisherige Version läuft weiter."
			a.updMu.Unlock()
			a.osdDirty.Store(true)
			return
		}
		log.Printf("Update auf %s installiert, Neustart durch systemd", rel.Version)
		os.Exit(0) // systemd (Restart=always) beendet mpv und startet die neue Version
	}()
	writePage(w, "<p><b>Update wird geladen und installiert.</b> Der Empfänger startet danach neu. Diese Seite in einer Minute neu laden.</p>")
}

// installUpdate lädt die neue Programmdatei neben die alte, prüft sie und
// tauscht sie aus. Die alte bleibt als .alt liegen. Schlägt etwas fehl, bleibt
// die alte Datei unverändert.
func installUpdate(rel *core.Release, exe string) error {
	asset, err := rel.Asset("hdcam-raspi-" + runtime.GOARCH)
	if err != nil {
		return err
	}
	neu := exe + ".neu"
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Minute)
	defer cancel()
	if err := core.DownloadAsset(ctx, asset, neu); err != nil {
		return err
	}
	ok := false
	defer func() {
		if !ok {
			os.Remove(neu)
		}
	}()
	os.Chmod(neu, 0o755)
	head := make([]byte, 4)
	if f, err := os.Open(neu); err == nil {
		f.Read(head)
		f.Close()
	}
	magic := []byte("\x7fELF")
	if runtime.GOOS == "windows" { // nur für Tests auf dem Entwicklungs-PC
		magic = []byte("MZ")
	}
	if !bytes.HasPrefix(head, magic) {
		return fmt.Errorf("die geladene Datei ist kein Programm für dieses Gerät")
	}
	vctx, vcancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer vcancel()
	out, err := exec.CommandContext(vctx, neu, "--version").Output()
	if got := strings.TrimSpace(string(out)); err != nil || got != rel.Version {
		return fmt.Errorf("die neue Programmdatei startet nicht richtig (meldet %q statt %s)", got, rel.Version)
	}
	os.Remove(exe + ".alt")
	if err := os.Rename(exe, exe+".alt"); err != nil {
		return fmt.Errorf("alte Programmdatei lässt sich nicht beiseite legen: %v", err)
	}
	if err := os.Rename(neu, exe); err != nil {
		os.Rename(exe+".alt", exe)
		return fmt.Errorf("neue Programmdatei lässt sich nicht einsetzen: %v", err)
	}
	ok = true
	return nil
}
