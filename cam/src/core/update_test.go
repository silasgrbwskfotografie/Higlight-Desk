package core

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func TestNewerVersion(t *testing.T) {
	for _, c := range []struct {
		a, b string
		want bool
	}{{"1.10.0", "1.9.0", true}, {"1.9.0", "1.10.0", false}, {"1.2.0", "1.2.0", false},
		{"1.2", "1.1.9", true}, {"1.2.0.1", "1.2.0", true}, {"x", "1.0.0", false}, {"2.0.0", "1.99.99", true}} {
		if got := NewerVersion(c.a, c.b); got != c.want {
			t.Errorf("NewerVersion(%q,%q)=%v", c.a, c.b, got)
		}
	}
}

// fakeGitHub liefert /releases wie GitHub und einen Anhang.
func fakeGitHub(t *testing.T, releases string, body []byte) *httptest.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("/repos/"+UpdateRepo+"/releases", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, releases) })
	mux.HandleFunc("/dl/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/dl/umbenannt.exe" { // Server meldet einen anderen Dateinamen
			w.Header().Set("Content-Disposition", "attachment; filename=boese.exe")
		}
		w.Write(body)
	})
	s := httptest.NewServer(mux)
	t.Cleanup(s.Close)
	t.Setenv("HDCAM_UPDATE_API", s.URL)
	return s
}

func TestCheckUpdate(t *testing.T) {
	// neuestes gültiges cam-Release ist 99.10.0; Entwurf, Vorabversion und fremde Präfixe zählen nicht
	fakeGitHub(t, `[
	 {"tag_name":"desk-v999.0.0"},
	 {"tag_name":"cam-v999.0.0","draft":true},
	 {"tag_name":"cam-v998.0.0","prerelease":true},
	 {"tag_name":"cam-v99.9.0"},
	 {"tag_name":"cam-v99.10.0","html_url":"https://example/rel"},
	 {"tag_name":"cam-vkaputt"}]`, nil)
	r, err := CheckUpdate(context.Background())
	if err != nil || r == nil || r.Version != "99.10.0" || r.Page != "https://example/rel" {
		t.Fatalf("CheckUpdate = %+v, %v", r, err)
	}
}

func TestCheckUpdateNichtNeuer(t *testing.T) {
	fakeGitHub(t, `[{"tag_name":"cam-v`+Version+`"},{"tag_name":"cam-v0.9.0"}]`, nil)
	if r, err := CheckUpdate(context.Background()); r != nil || err != nil {
		t.Fatalf("erwartet nichts, bekam %+v, %v", r, err)
	}
}

func TestCheckUpdateKeinNetz(t *testing.T) {
	t.Setenv("HDCAM_UPDATE_API", "http://127.0.0.1:1")
	if _, err := CheckUpdate(context.Background()); err == nil {
		t.Fatal("Fehler erwartet")
	}
}

func TestDownloadAsset(t *testing.T) {
	body := []byte("MZ Inhalt des Setups")
	s := fakeGitHub(t, "[]", body)
	dir := t.TempDir()
	dst := filepath.Join(dir, "setup.exe")
	sum := sha256.Sum256(body)
	digest := "sha256:" + hex.EncodeToString(sum[:])
	ok := ReleaseAsset{Name: "setup.exe", Size: int64(len(body)), URL: s.URL + "/dl/setup.exe", Digest: digest}
	if err := DownloadAsset(context.Background(), ok, dst); err != nil {
		t.Fatal(err)
	}
	if b, _ := os.ReadFile(dst); string(b) != string(body) {
		t.Fatal("Inhalt falsch")
	}
	for name, a := range map[string]ReleaseAsset{
		"falsche Größe":   {Name: "setup.exe", Size: int64(len(body)) + 5, URL: s.URL + "/dl/setup.exe"},
		"zu groß":         {Name: "setup.exe", Size: 3, URL: s.URL + "/dl/setup.exe"},
		"falscher Name":   {Name: "setup.exe", Size: int64(len(body)), URL: s.URL + "/dl/anderes.exe"},
		"leer im Release": {Name: "setup.exe", Size: 0, URL: s.URL + "/dl/setup.exe"},
		"kaputter Inhalt": {Name: "setup.exe", Size: int64(len(body)), URL: s.URL + "/dl/setup.exe", Digest: "sha256:" + hex.EncodeToString(make([]byte, 32))},
		"Server-Name":     {Name: "umbenannt.exe", Size: int64(len(body)), URL: s.URL + "/dl/umbenannt.exe", Digest: digest},
	} {
		os.Remove(dst)
		if err := DownloadAsset(context.Background(), a, dst); err == nil {
			t.Errorf("%s: Fehler erwartet", name)
		}
		if _, err := os.Stat(dst); err == nil {
			t.Errorf("%s: kaputte Datei liegt noch da", name)
		}
	}
	r := &Release{Tag: "cam-v9.9.9", Assets: []ReleaseAsset{ok}}
	if _, err := r.Asset("fehlt.exe"); err == nil {
		t.Error("fehlender Anhang nicht erkannt")
	}
}
