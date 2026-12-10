package main

// Updates über GitHub Releases (Tags creator-vX.Y.Z), nach dem Muster von desk/start.py (update_check, update_install).
// Nie ohne Klick, nie während ein Paket erstellt wird. Fehler lassen die alte Version unverändert.

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const (
	updRepo   = "silasgrbwskfotografie/Higlight-Desk"
	updPrefix = "creator-v"
)

// updAPI kann für Tests auf einen nachgebauten GitHub Server zeigen.
func updAPI() string {
	if v := os.Getenv("HD_UPDATE_API"); v != "" {
		return strings.TrimRight(v, "/")
	}
	return "https://api.github.com"
}

type Release struct {
	Version string `json:"version"`
	Tag     string `json:"tag"`
	URL     string `json:"url"` // Seite "Was ist neu"
	Asset   string `json:"-"`   // Download des Setups
	Name    string `json:"-"`
	Size    int64  `json:"-"`
}

// verParts: "2.10.0" -> [2 10 0]; nil bei Unsinn.
func verParts(v string) []int {
	var out []int
	for _, p := range strings.Split(strings.TrimSpace(v), ".") {
		n, err := strconv.Atoi(p)
		if err != nil || n < 0 {
			return nil
		}
		out = append(out, n)
	}
	return out
}

// newer: ist a neuer als b (Zahlen, nicht Text: 2.10.0 > 2.9.0)?
func newer(a, b string) bool {
	x, y := verParts(a), verParts(b)
	if x == nil {
		return false
	}
	for i := 0; i < len(x) || i < len(y); i++ {
		var p, q int
		if i < len(x) {
			p = x[i]
		}
		if i < len(y) {
			q = y[i]
		}
		if p != q {
			return p > q
		}
	}
	return false
}

func setupName(ver string) string { return "Highlight-Desk-Viewer-Creator-Setup-" + ver + ".exe" }

var httpc = &http.Client{Timeout: 20 * time.Second}

// checkUpdate liefert das neueste Release mit eigenem Präfix, wenn es neuer ist als current, sonst nil.
func checkUpdate(current string) (*Release, error) {
	req, _ := http.NewRequest("GET", updAPI()+"/repos/"+updRepo+"/releases?per_page=50", nil)
	req.Header.Set("Accept", "application/vnd.github+json")
	req.Header.Set("User-Agent", "HighlightDeskViewerCreator/"+current)
	resp, err := httpc.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("GitHub antwortet mit %s", resp.Status)
	}
	var list []struct {
		Tag        string `json:"tag_name"`
		Draft      bool   `json:"draft"`
		Prerelease bool   `json:"prerelease"`
		HTML       string `json:"html_url"`
		Assets     []struct {
			Name string `json:"name"`
			URL  string `json:"browser_download_url"`
			Size int64  `json:"size"`
		} `json:"assets"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 8<<20)).Decode(&list); err != nil {
		return nil, fmt.Errorf("Antwort von GitHub nicht lesbar: %v", err)
	}
	var best *Release
	for _, r := range list {
		v, ok := strings.CutPrefix(r.Tag, updPrefix)
		if !ok || r.Draft || r.Prerelease || verParts(v) == nil || (best != nil && !newer(v, best.Version)) {
			continue
		}
		rel := &Release{Version: v, Tag: r.Tag, URL: r.HTML}
		for _, a := range r.Assets {
			if a.Name == setupName(v) {
				rel.Asset, rel.Name, rel.Size = a.URL, a.Name, a.Size
			}
		}
		best = rel
	}
	if best == nil || !newer(best.Version, current) {
		return nil, nil
	}
	return best, nil
}

// downloadSetup lädt das Setup nach dir und prüft Name, Größe und Inhalt (Windows Programm mit NSIS Setup).
func downloadSetup(rel *Release, dir string) (string, error) {
	if rel.Asset == "" || rel.Name != setupName(rel.Version) {
		return "", fmt.Errorf("Im Release %s fehlt die Datei %s.", rel.Tag, setupName(rel.Version))
	}
	if rel.Size <= 0 || rel.Size > 500<<20 {
		return "", fmt.Errorf("Die Größe des Setups (%d Bytes) ist unplausibel.", rel.Size)
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	dest := filepath.Join(dir, rel.Name)
	part := dest + ".part"
	defer os.Remove(part)
	req, _ := http.NewRequest("GET", rel.Asset, nil)
	req.Header.Set("User-Agent", "HighlightDeskViewerCreator")
	c := &http.Client{Timeout: 15 * time.Minute}
	resp, err := c.Do(req)
	if err != nil {
		return "", fmt.Errorf("Download nicht möglich: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return "", fmt.Errorf("Download nicht möglich: %s", resp.Status)
	}
	f, err := os.Create(part)
	if err != nil {
		return "", err
	}
	n, err := io.Copy(f, io.LimitReader(resp.Body, rel.Size+1))
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err != nil {
		return "", fmt.Errorf("Download abgebrochen: %v", err)
	}
	if n != rel.Size {
		return "", fmt.Errorf("Download unvollständig (%d von %d Bytes).", n, rel.Size)
	}
	if err := checkSetupFile(part); err != nil {
		return "", err
	}
	os.Remove(dest)
	if err := os.Rename(part, dest); err != nil {
		return "", err
	}
	return dest, nil
}

func checkSetupFile(p string) error {
	b, err := os.ReadFile(p)
	if err != nil {
		return err
	}
	if !bytes.HasPrefix(b, []byte("MZ")) || !bytes.Contains(b, []byte("NullsoftInst")) {
		return fmt.Errorf("Die geladene Datei ist kein gültiges Setup.")
	}
	return nil
}
