package core

// Updates über GitHub Releases. Es zählen nur Releases mit dem Tag cam-vX.Y.Z,
// die weder Entwurf noch Vorabversion sind. Das Repo ist öffentlich, es wird
// kein Token und keine Kundendaten gesendet.

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"mime"
	"net/http"
	"os"
	"path"
	"strconv"
	"strings"
	"time"
)

const (
	UpdateRepo      = "silasgrbwskfotografie/Higlight-Desk"
	UpdateTagPrefix = "cam-v"
	UpdateInterval  = 6 * time.Hour
)

type ReleaseAsset struct {
	Name string `json:"name"`
	Size int64  `json:"size"`
	URL  string `json:"browser_download_url"`
	// Digest ist "sha256:..." (liefert GitHub für Anhänge seit 2025). Fehlt er, wird nur die Größe geprüft.
	Digest string `json:"digest"`
}

type Release struct {
	Tag        string         `json:"tag_name"`
	Page       string         `json:"html_url"`
	Draft      bool           `json:"draft"`
	Prerelease bool           `json:"prerelease"`
	Assets     []ReleaseAsset `json:"assets"`
	Version    string         `json:"-"`
}

// UpdateAPI ist die GitHub API. HDCAM_UPDATE_API ersetzt sie (nur für Tests).
func UpdateAPI() string {
	if v := strings.TrimSpace(os.Getenv("HDCAM_UPDATE_API")); v != "" {
		return strings.TrimRight(v, "/")
	}
	return "https://api.github.com"
}

// parseVersion macht aus "1.10.2" die Zahlen {1,10,2}; nil, wenn es keine Version ist.
func parseVersion(v string) []int {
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

// NewerVersion meldet, ob a neuer als b ist (als Zahlen verglichen: 1.10.0 > 1.9.0).
func NewerVersion(a, b string) bool {
	x, y := parseVersion(a), parseVersion(b)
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

var updateClient = &http.Client{Timeout: 20 * time.Second}

// CheckUpdate liefert das neueste veröffentlichte Cam-Release, wenn es neuer
// als die laufende Version ist, sonst nil.
func CheckUpdate(ctx context.Context) (*Release, error) {
	req, _ := http.NewRequestWithContext(ctx, "GET", UpdateAPI()+"/repos/"+UpdateRepo+"/releases?per_page=100", nil)
	req.Header.Set("Accept", "application/vnd.github+json")
	req.Header.Set("User-Agent", "HighlightDeskCam/"+Version)
	resp, err := updateClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("GitHub antwortet mit %s", resp.Status)
	}
	var list []Release
	if err := json.NewDecoder(io.LimitReader(resp.Body, 8<<20)).Decode(&list); err != nil {
		return nil, fmt.Errorf("Antwort von GitHub unlesbar: %v", err)
	}
	var best *Release
	for i := range list {
		r := &list[i]
		if r.Draft || r.Prerelease || !strings.HasPrefix(r.Tag, UpdateTagPrefix) {
			continue
		}
		r.Version = strings.TrimPrefix(r.Tag, UpdateTagPrefix)
		if parseVersion(r.Version) != nil && (best == nil || NewerVersion(r.Version, best.Version)) {
			best = r
		}
	}
	if best == nil || !NewerVersion(best.Version, Version) {
		return nil, nil
	}
	return best, nil
}

// Asset sucht den Anhang mit genau diesem Namen.
func (r *Release) Asset(name string) (ReleaseAsset, error) {
	for _, a := range r.Assets {
		if a.Name == name {
			return a, nil
		}
	}
	return ReleaseAsset{}, fmt.Errorf("im Release %s fehlt die Datei %s", r.Tag, name)
}

// DownloadAsset lädt den Anhang nach dst und prüft Name, Größe und Prüfsumme (SHA-256).
// Bei einem Fehler wird dst wieder gelöscht.
func DownloadAsset(ctx context.Context, a ReleaseAsset, dst string) (err error) {
	if path.Base(a.URL) != a.Name {
		return fmt.Errorf("Download-Adresse passt nicht zur Datei %s", a.Name)
	}
	if a.Size <= 0 {
		return fmt.Errorf("Datei %s ist im Release leer", a.Name)
	}
	req, _ := http.NewRequestWithContext(ctx, "GET", a.URL, nil)
	req.Header.Set("User-Agent", "HighlightDeskCam/"+Version)
	resp, err := (&http.Client{Timeout: 15 * time.Minute}).Do(req)
	if err != nil {
		return fmt.Errorf("Download fehlgeschlagen: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("Download fehlgeschlagen: %s", resp.Status)
	}
	if _, p, err := mime.ParseMediaType(resp.Header.Get("Content-Disposition")); err == nil && p["filename"] != "" && p["filename"] != a.Name {
		return fmt.Errorf("Server liefert %q statt %s", p["filename"], a.Name)
	}
	f, err := os.Create(dst)
	if err != nil {
		return err
	}
	defer func() {
		if cerr := f.Close(); err == nil {
			err = cerr
		}
		if err != nil {
			os.Remove(dst)
		}
	}()
	h := sha256.New()
	n, err := io.Copy(io.MultiWriter(f, h), io.LimitReader(resp.Body, a.Size+1))
	if err != nil {
		return fmt.Errorf("Download abgebrochen: %v", err)
	}
	if n != a.Size {
		return fmt.Errorf("Datei %s ist unvollständig oder beschädigt (%d statt %d Bytes)", a.Name, n, a.Size)
	}
	if want, ok := strings.CutPrefix(a.Digest, "sha256:"); ok && !strings.EqualFold(want, hex.EncodeToString(h.Sum(nil))) {
		return fmt.Errorf("Datei %s ist beschädigt (Prüfsumme stimmt nicht)", a.Name)
	}
	return nil
}

// UpdateLoop prüft kurz nach dem Start und danach alle 6 Stunden. found wird
// nur bei einem neueren Release aufgerufen. Fehler (kein Netz) bleiben still,
// sie landen nur in logf.
func UpdateLoop(enabled func() bool, found func(*Release), logf func(string)) {
	time.Sleep(10 * time.Second)
	for {
		if enabled() {
			ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
			r, err := CheckUpdate(ctx)
			cancel()
			switch {
			case err != nil:
				logf("Update-Prüfung: " + err.Error())
			case r != nil:
				logf("Update gefunden: " + r.Tag)
				found(r)
			}
		}
		time.Sleep(UpdateInterval)
	}
}
