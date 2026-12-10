//go:build windows

package gui

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"hdcam/core"
)

// Die Testdatei spielt selbst das Setup (Aufruf mit /S) und das neu
// gestartete Programm. Beide schreiben ihre Argumente in eine Markierungsdatei.
func TestMain(m *testing.M) {
	if mark := os.Getenv("HDCAM_TEST_MARK"); mark != "" && len(os.Args) > 1 && !strings.HasPrefix(os.Args[1], "-test.") {
		if os.Args[1] == "/S" {
			os.WriteFile(mark+".setup", []byte("/S"), 0o644)
			if os.Getenv("HDCAM_TEST_SETUP_FAIL") == "1" {
				os.Exit(2)
			}
			os.Exit(0)
		}
		os.WriteFile(mark+".start", []byte(strings.Join(os.Args[1:], " ")), 0o644)
		os.Exit(0)
	}
	if mark := os.Getenv("HDCAM_TEST_MARK"); mark != "" && len(os.Args) == 1 {
		os.WriteFile(mark+".start", []byte("ohne Argumente"), 0o644)
		os.Exit(0)
	}
	os.Exit(m.Run())
}

func waitFile(p string) string {
	for i := 0; i < 300; i++ {
		if b, err := os.ReadFile(p); err == nil {
			return string(b)
		}
		time.Sleep(100 * time.Millisecond)
	}
	return "(fehlt)"
}

func TestRunSetupUpdate(t *testing.T) {
	self, _ := os.Executable()
	good, _ := os.ReadFile(self)
	var body []byte
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write(body) }))
	defer srv.Close()
	name := "Highlight-Desk-Cam-Sender-Setup-9.9.9.exe"
	rel := func(asset string, size int) *core.Release {
		return &core.Release{Tag: "cam-v9.9.9", Version: "9.9.9",
			Assets: []core.ReleaseAsset{{Name: asset, Size: int64(size), URL: srv.URL + "/" + asset}}}
	}
	t.Setenv("HDCAM_UPDATE_NOADMIN", "1") // im Test keine Admin-Abfrage

	for _, c := range []struct {
		name, fail, want string
	}{{"Setup ok", "0", "ohne Argumente"}, {"Setup scheitert", "1", "--update-fehler=2"}} {
		t.Run(c.name, func(t *testing.T) {
			dir := t.TempDir()
			t.Setenv("TMP", dir)
			t.Setenv("HDCAM_TEST_MARK", filepath.Join(dir, "mark"))
			t.Setenv("HDCAM_TEST_SETUP_FAIL", c.fail)
			body = good
			if err := RunSetupUpdate(rel(name, len(good)), "Sender"); err != nil {
				t.Fatal(err)
			}
			if got := waitFile(filepath.Join(dir, "mark.setup")); got != "/S" {
				t.Fatalf("Setup nicht still gestartet: %q", got)
			}
			if got := waitFile(filepath.Join(dir, "mark.start")); got != c.want {
				t.Fatalf("Neustart mit %q, erwartet %q", got, c.want)
			}
		})
	}

	t.Run("falscher Name und kaputter Inhalt", func(t *testing.T) {
		dir := t.TempDir()
		t.Setenv("TMP", dir)
		body = good
		if err := RunSetupUpdate(rel("Highlight-Desk-Cam-Empfaenger-Setup-9.9.9.exe", len(good)), "Sender"); err == nil {
			t.Error("falscher Name nicht erkannt")
		}
		body = []byte("<html>Fehlerseite statt Setup</html>")
		if err := RunSetupUpdate(rel(name, len(body)), "Sender"); err == nil || !strings.Contains(err.Error(), "kein Setup") {
			t.Errorf("kaputter Inhalt nicht erkannt: %v", err)
		}
		if _, err := os.Stat(filepath.Join(dir, "hdcam-update", name)); err == nil {
			t.Error("kaputtes Setup liegt noch da")
		}
	})
}
