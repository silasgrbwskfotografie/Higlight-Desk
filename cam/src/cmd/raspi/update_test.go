package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"testing"

	"hdcam/core"
)

// Update an einer Kopie: nachgebautes GitHub liefert als neue Programmdatei
// diese Testdatei selbst, die auf --version mit HDCAM_FAKE_VERSION antwortet.
func TestInstallUpdate(t *testing.T) {
	self, _ := os.Executable()
	good, _ := os.ReadFile(self)
	name := "hdcam-raspi-" + runtime.GOARCH
	var body []byte
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write(body) }))
	defer srv.Close()
	rel := func(asset string, size int) *core.Release {
		return &core.Release{Tag: "cam-v9.9.9", Version: "9.9.9",
			Assets: []core.ReleaseAsset{{Name: asset, Size: int64(size), URL: srv.URL + "/" + asset}}}
	}
	for _, c := range []struct {
		name, asset, version string
		data                 []byte
		ok                   bool
	}{
		{"gut", name, "9.9.9", good, true},
		{"falscher Name", "hdcam-raspi-mips", "9.9.9", good, false},
		{"kaputter Inhalt", name, "9.9.9", []byte("kein Programm, nur Text ......"), false},
		{"falsche Version", name, "1.0.0", good, false},
	} {
		t.Run(c.name, func(t *testing.T) {
			dir := t.TempDir()
			exe := filepath.Join(dir, "hdcam-raspi")
			os.WriteFile(exe, []byte("ALT"), 0o755)
			body = c.data
			t.Setenv("HDCAM_FAKE_VERSION", c.version)
			err := installUpdate(rel(c.asset, len(c.data)), exe)
			now, _ := os.ReadFile(exe)
			if c.ok {
				if err != nil || len(now) != len(good) {
					t.Fatalf("Update nicht eingesetzt: %v", err)
				}
				if alt, _ := os.ReadFile(exe + ".alt"); string(alt) != "ALT" {
					t.Fatal("alte Datei nicht als .alt behalten")
				}
				return
			}
			if err == nil || string(now) != "ALT" {
				t.Fatalf("Fehler erwartet und alte Datei unverändert, bekam %v, %d Bytes", err, len(now))
			}
			if _, e := os.Stat(exe + ".neu"); e == nil {
				t.Fatal(".neu liegt noch da")
			}
			fmt.Println(c.name+":", err)
		})
	}
}
