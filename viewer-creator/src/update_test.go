package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// fakeGitHub liefert /releases und die Anhänge wie GitHub.
func fakeGitHub(t *testing.T, releases func(base string) string, files map[string][]byte) *httptest.Server {
	var srv *httptest.Server
	srv = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/repos/"+updRepo+"/releases" {
			fmt.Fprint(w, releases(srv.URL))
			return
		}
		if b, ok := files[r.URL.Path]; ok {
			w.Write(b)
			return
		}
		http.NotFound(w, r)
	}))
	t.Cleanup(srv.Close)
	t.Setenv("HD_UPDATE_API", srv.URL)
	return srv
}

func TestNewer(t *testing.T) {
	for _, c := range []struct {
		a, b string
		want bool
	}{{"2.10.0", "2.9.0", true}, {"1.3.0", "1.3.0", false}, {"1.3", "1.3.0", false}, {"1.3.1", "1.3", true}, {"1.2.9", "1.3.0", false}, {"x", "1.0.0", false}} {
		if got := newer(c.a, c.b); got != c.want {
			t.Errorf("newer(%s,%s)=%v", c.a, c.b, got)
		}
	}
}

func rel(tag string, draft, pre bool, assets string) string {
	return fmt.Sprintf(`{"tag_name":%q,"draft":%v,"prerelease":%v,"html_url":"https://example/%s","assets":[%s]}`, tag, draft, pre, tag, assets)
}

func asset(base, name string, size int) string {
	return fmt.Sprintf(`{"name":%q,"size":%d,"browser_download_url":"%s/dl/%s"}`, name, size, base, name)
}

func TestCheckUpdate(t *testing.T) {
	fakeGitHub(t, func(base string) string {
		return "[" + strings.Join([]string{
			rel("desk-v9.0.0", false, false, ""),
			rel("creator-v1.9.0", false, false, asset(base, setupName("1.9.0"), 10)),
			rel("creator-v1.10.0", false, false, asset(base, setupName("1.10.0"), 10)),
			rel("creator-v2.0.0", true, false, ""),
			rel("creator-v3.0.0", false, true, ""),
		}, ",") + "]"
	}, nil)
	r, err := checkUpdate("1.3.0")
	if err != nil || r == nil || r.Version != "1.10.0" || r.Name != setupName("1.10.0") || r.URL != "https://example/creator-v1.10.0" {
		t.Fatalf("%+v %v", r, err)
	}
	if r, _ := checkUpdate("1.10.0"); r != nil {
		t.Errorf("gleiche Version als Update gemeldet: %+v", r)
	}
	t.Setenv("HD_UPDATE_API", "http://127.0.0.1:1") // kein Netz
	if _, err := checkUpdate("1.3.0"); err == nil {
		t.Error("Fehler ohne Netz erwartet")
	}
}

func TestDownloadSetup(t *testing.T) {
	good := []byte("MZ....\xef\xbe\xad\xdeNullsoftInst....")
	bad := []byte("<html>Fehlerseite</html>")
	fakeGitHub(t, func(string) string { return "[]" }, map[string][]byte{
		"/dl/" + setupName("1.4.0"): good,
		"/dl/kaputt.exe":            bad,
	})
	base := os.Getenv("HD_UPDATE_API")
	dir := t.TempDir()
	ok := &Release{Version: "1.4.0", Tag: "creator-v1.4.0", Asset: base + "/dl/" + setupName("1.4.0"), Name: setupName("1.4.0"), Size: int64(len(good))}
	p, err := downloadSetup(ok, dir)
	if err != nil || filepath.Base(p) != setupName("1.4.0") {
		t.Fatalf("%s %v", p, err)
	}
	cases := map[string]*Release{
		"falscher Name": {Version: "1.4.0", Tag: "creator-v1.4.0", Asset: base + "/dl/x.exe", Name: "Anderes-Setup.exe", Size: 10},
		"kein Anhang":   {Version: "1.4.0", Tag: "creator-v1.4.0"},
		"falsche Größe": {Version: "1.4.0", Tag: "creator-v1.4.0", Asset: ok.Asset, Name: ok.Name, Size: ok.Size + 5},
		"kaputt":        {Version: "1.4.0", Tag: "creator-v1.4.0", Asset: base + "/dl/kaputt.exe", Name: setupName("1.4.0"), Size: int64(len(bad))},
		"404":           {Version: "1.4.0", Tag: "creator-v1.4.0", Asset: base + "/dl/fehlt.exe", Name: setupName("1.4.0"), Size: 10},
	}
	for name, r := range cases {
		os.Remove(p)
		if _, err := downloadSetup(r, dir); err == nil {
			t.Errorf("%s: kein Fehler", name)
		} else {
			t.Logf("%s: %v", name, err)
		}
		if left, _ := filepath.Glob(filepath.Join(dir, "*")); len(left) != 0 {
			t.Errorf("%s: Reste %v", name, left)
		}
	}
}
