//go:build windows

package main

import (
	"archive/zip"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
)

// Ende zu Ende mit echtem ffmpeg: Video erzeugen, erkennen, (umrechnen,) packen.
func TestEndToEnd(t *testing.T) {
	ff := findFFmpeg("")
	if ff == "" {
		t.Skip("kein ffmpeg")
	}
	t.Setenv("APPDATA", t.TempDir()) // echte Einstellungen nicht anfassen
	vorlage, _ := os.ReadFile("NUTZUNGSHINWEIS-Vorlage.txt")
	os.WriteFile(templatePath(), vorlage, 0o644)
	for _, codec := range []string{"libx264", "libx265"} {
		t.Run(codec, func(t *testing.T) {
			dir := t.TempDir()
			src := filepath.Join(dir, "in.mp4")
			out, err := exec.Command(ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=12",
				"-f", "lavfi", "-i", "sine=duration=12", "-c:v", codec, "-c:a", "aac", "-shortest", src).CombinedOutput()
			if err != nil {
				t.Skip(codec, string(out))
			}
			info, err := analyzeMP4(src)
			if err != nil {
				t.Fatal(err)
			}
			need := info.VCodec != "H.264"
			if info.FPS != 25 || info.Duration < 11.9 || (codec == "libx265") != need {
				t.Fatalf("%+v", info)
			}
			c, _ := parseCSV("r.csv", []byte(replaysCSV))
			b, err := buildSpiel(form(), c, info.Duration, Version)
			if err != nil {
				t.Fatal(err)
			}
			job = Job{Running: true}
			runJob(b, src, info, need, ff, dir)
			if job.Error != "" || job.Result == "" {
				t.Fatalf("%+v", job)
			}
			z, err := zip.OpenReader(job.Result)
			if err != nil {
				t.Fatal(err)
			}
			defer z.Close()
			for _, f := range z.File {
				if filepath.Ext(f.Name) == ".mp4" {
					r, _ := f.Open()
					tmp := filepath.Join(dir, "check.mp4")
					w, _ := os.Create(tmp)
					if _, err := w.ReadFrom(r); err != nil {
						t.Fatal(err)
					}
					w.Close()
					got, err := analyzeMP4(tmp)
					if err != nil || got.VCodec != "H.264" || got.ACodec != "AAC" {
						t.Fatalf("Video im Paket: %+v %v", got, err)
					}
				}
			}
			if len(z.File) != 4 {
				t.Errorf("%d Einträge", len(z.File))
			}
			if os.Getenv("HD_E2E_KEEP") != "" {
				exec.Command("cmd", "/c", "copy", job.Result, os.Getenv("HD_E2E_KEEP")).Run()
			}
		})
	}
}

// Während ein Paket erstellt wird, darf kein Update starten.
func TestUpdateNotDuringJob(t *testing.T) {
	mu.Lock()
	upd, job = &Release{Version: "9.9.9"}, Job{Running: true}
	mu.Unlock()
	defer func() { upd, job = nil, Job{} }()
	if err := updateInstall(); err == nil || updBusy {
		t.Fatalf("Update trotz laufender Erstellung: %v", err)
	}
}
