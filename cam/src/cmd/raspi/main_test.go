package main

import (
	"bytes"
	"io"
	"net"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"hdcam/core"
)

// Als "mpv" startet der Test sich selbst: mit "-" wird der Strom in eine
// Datei geschrieben, sonst (Bild "Kein Signal") wartet er nur.
func TestMain(m *testing.M) {
	if len(os.Args) > 1 && os.Args[1] == "--version" { // als neue Programmdatei beim Update-Test
		os.Stdout.WriteString(os.Getenv("HDCAM_FAKE_VERSION") + "\n")
		os.Exit(0)
	}
	if out := os.Getenv("HDCAM_FAKE_OUT"); out != "" {
		if os.Args[len(os.Args)-1] == "-" {
			f, _ := os.Create(out)
			io.Copy(f, os.Stdin)
			f.Close()
		} else {
			time.Sleep(time.Hour)
		}
		os.Exit(0)
	}
	os.Exit(m.Run())
}

func fakeSender(t *testing.T, payload []byte, hold time.Duration) string {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	go func() {
		c, err := ln.Accept()
		ln.Close()
		if err != nil {
			return
		}
		c.Write([]byte("HDCAM1 1280 720 30 Test_PC\n"))
		c.Write(payload)
		time.Sleep(hold)
		c.Close()
	}()
	return ln.Addr().String()
}

func testApp(t *testing.T) (*app, string) {
	out := filepath.Join(t.TempDir(), "strom.ts")
	t.Setenv("HDCAM_FAKE_OUT", out)
	return &app{player: os.Args[0], hwdec: "no", noSignal: "kein-signal.png"}, out
}

func TestPlayForwardsStreamWithoutHeader(t *testing.T) {
	a, out := testApp(t)
	payload := bytes.Repeat([]byte{0x47, 1, 2, 3}, 50000)
	a.showNoSignal()
	err := a.play(fakeSender(t, payload, 0))
	if err == nil || !strings.Contains(err.Error(), "getrennt") {
		t.Fatalf("erwartet Trennung, bekommen %v", err)
	}
	if a.idle != nil {
		t.Fatal("Bild Kein Signal läuft noch während der Wiedergabe")
	}
	time.Sleep(200 * time.Millisecond)
	got, _ := os.ReadFile(out)
	if !bytes.Equal(got, payload) {
		t.Fatalf("mpv bekam %d Bytes, erwartet %d ohne Kopfzeile", len(got), len(payload))
	}
}

func TestPlayReconnectsWhenSenderStalls(t *testing.T) {
	a, _ := testApp(t)
	start := time.Now()
	err := a.play(fakeSender(t, []byte{0x47}, 30*time.Second))
	if err == nil || time.Since(start) > stallTimeout+3*time.Second {
		t.Fatalf("Hänger nicht erkannt: %v nach %v", err, time.Since(start))
	}
}

func TestTargetAddsPort(t *testing.T) {
	a := &app{manual: "192.168.178.20"}
	if got := a.target(); got != "192.168.178.20:9710" {
		t.Fatal(got)
	}
}

// Ende zu Ende mit dem echten Sender-Code: Rundruf (Announce) und Relay.
func TestFindsRealSenderAndPlays(t *testing.T) {
	a, out := testApp(t)
	d, err := core.StartDiscovery()
	if err != nil {
		t.Skip("UDP 9711 belegt: ", err)
	}
	defer d.Close()
	a.disc = d
	info := core.StreamInfo{Width: 1280, Height: 720, FPS: 30, Name: "Streaming PC"}
	r, err := core.NewRelay(19710, info, 4_000_000, func(string) {})
	if err != nil {
		t.Fatal(err)
	}
	stop := make(chan struct{})
	defer close(stop)
	go core.Announce(core.Beacon{Name: info.Name, Port: 19710, Width: 1280, Height: 720, FPS: 30}, stop)

	var addr string
	for i := 0; i < 30 && addr == ""; i++ {
		time.Sleep(100 * time.Millisecond)
		addr = a.target()
	}
	if addr == "" {
		t.Skip("Rundruf kommt auf diesem Rechner nicht an (z. B. GitHub-Runner ohne Broadcast)")
	}
	if !strings.HasSuffix(addr, ":19710") {
		t.Fatalf("Sender nicht gefunden: %q", addr)
	}
	go func() {
		for i := 0; i < 20; i++ { // warten, bis der Empfänger verbunden ist, dann senden
			time.Sleep(50 * time.Millisecond)
			if len(r.Clients()) > 0 {
				r.Write([]byte("TS-DATEN"))
				time.Sleep(100 * time.Millisecond)
				r.Close()
				return
			}
		}
	}()
	if err := a.play(addr); err == nil {
		t.Fatal("erwartet Trennung nach Relay.Close")
	}
	time.Sleep(200 * time.Millisecond)
	if got, _ := os.ReadFile(out); string(got) != "TS-DATEN" {
		t.Fatalf("mpv bekam %q", got)
	}
}

func TestMpvBaseFenster(t *testing.T) {
	a := &app{vo: "gpu"}
	t.Setenv("DISPLAY", "")
	t.Setenv("WAYLAND_DISPLAY", "")
	if s := strings.Join(a.mpvBase(), " "); !strings.Contains(s, "--gpu-context=drm") || !strings.Contains(s, "--fs") {
		t.Errorf("ohne Desktop erwartet DRM-Vollbild: %s", s)
	}
	t.Setenv("DISPLAY", ":10")
	if s := strings.Join(a.mpvBase(), " "); strings.Contains(s, "drm") || strings.Contains(s, "--fs") || !strings.Contains(s, "--vo=x11") {
		t.Errorf("im Desktop erwartet Fenster: %s", s)
	}
}
