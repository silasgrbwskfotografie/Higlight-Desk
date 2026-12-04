package main

// Video umrechnen (ffmpeg) und das Viewer-Paket als ZIP packen.

import (
	"archive/zip"
	"bufio"
	"fmt"
	"hash/crc32"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// findFFmpeg: gemerkter Pfad, Programmordner, PATH, Highlight Desk.
func findFFmpeg(saved string) string {
	var c []string
	if saved != "" {
		c = append(c, saved)
	}
	if exe, err := os.Executable(); err == nil {
		d := filepath.Dir(exe)
		c = append(c, filepath.Join(d, "ffmpeg.exe"), filepath.Join(d, "ffmpeg", "bin", "ffmpeg.exe"))
	}
	if p, err := exec.LookPath("ffmpeg"); err == nil {
		c = append(c, p)
	}
	c = append(c, highlightDeskFFmpeg()...)
	for _, p := range c {
		if st, err := os.Stat(p); err == nil && !st.IsDir() {
			return p
		}
	}
	return ""
}

func highlightDeskFFmpeg() []string {
	var out []string
	for _, env := range []string{"ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"} {
		if b := os.Getenv(env); b != "" {
			out = append(out, filepath.Join(b, "Highlight Desk", "ffmpeg.exe"))
			if env == "LOCALAPPDATA" {
				out = append(out, filepath.Join(b, "Programs", "Highlight Desk", "ffmpeg.exe"))
			}
		}
	}
	return out
}

// transcode rechnet nach H.264/AAC um. Kopiert das Video, wenn nur der Ton falsch ist.
func transcode(ffmpeg, in, out string, info *MP4Info, progress func(float64)) error {
	args := []string{"-y", "-hide_banner", "-nostats", "-loglevel", "error", "-progress", "pipe:1", "-i", in,
		"-map", "0:v:0", "-map", "0:a:0?"}
	if info.VCodec == "H.264" {
		args = append(args, "-c:v", "copy")
	} else {
		args = append(args, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-g", "50", "-keyint_min", "25")
	}
	args = append(args, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out)
	cmd := exec.Command(ffmpeg, args...)
	hide(cmd)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	var stderr strings.Builder
	cmd.Stderr = &stderr
	if err := cmd.Start(); err != nil {
		return fmt.Errorf("ffmpeg startet nicht: %v", err)
	}
	sc := bufio.NewScanner(stdout)
	for sc.Scan() {
		l := sc.Text()
		if v, ok := strings.CutPrefix(l, "out_time_us="); ok && info.Duration > 0 {
			if us, err := strconv.ParseFloat(v, 64); err == nil {
				progress(min(1, us/1e6/info.Duration))
			}
		}
	}
	if err := cmd.Wait(); err != nil {
		msg := strings.TrimSpace(stderr.String())
		if len(msg) > 400 {
			msg = msg[len(msg)-400:]
		}
		return fmt.Errorf("ffmpeg Fehler: %v %s", err, msg)
	}
	return nil
}

type progressReader struct {
	r    io.Reader
	n    int64
	size int64
	fn   func(float64)
	last time.Time
}

func (p *progressReader) Read(b []byte) (int, error) {
	n, err := p.r.Read(b)
	p.n += int64(n)
	if p.size > 0 && time.Since(p.last) > 200*time.Millisecond {
		p.last = time.Now()
		p.fn(float64(p.n) / float64(p.size))
	}
	return n, err
}

func fileCRC(path string, fn func(float64)) (uint32, int64, error) {
	f, err := os.Open(path)
	if err != nil {
		return 0, 0, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return 0, 0, err
	}
	h := crc32.NewIEEE()
	n, err := io.Copy(h, &progressReader{r: f, size: st.Size(), fn: fn})
	return h.Sum32(), n, err
}

// freeZipName: "<Spiel> Viewer-Paket.zip", sonst "(2)", "(3)" ...
func freeZipName(dir, name string) string {
	p := filepath.Join(dir, name+" Viewer-Paket.zip")
	for i := 2; ; i++ {
		if _, err := os.Stat(p); os.IsNotExist(err) {
			return p
		}
		p = filepath.Join(dir, fmt.Sprintf("%s Viewer-Paket (%d).zip", name, i))
	}
}

type packFile struct {
	name string
	data []byte // klein: im Speicher
	path string // groß: von der Platte
}

// writeZip schreibt alle Dateien unkomprimiert in den Ordner <name>/.
// Die CRC wird vorher berechnet, damit kein Data Descriptor nötig ist (ZIP64 setzt Go selbst).
func writeZip(dest, folder string, files []packFile, crcProgress, copyProgress func(float64)) error {
	tmp := dest + ".part"
	out, err := os.Create(tmp)
	if err != nil {
		return fmt.Errorf("ZIP konnte nicht angelegt werden: %v", err)
	}
	ok := false
	defer func() {
		if !ok {
			out.Close()
			os.Remove(tmp)
		}
	}()
	zw := zip.NewWriter(out)
	now := time.Now()
	dh := &zip.FileHeader{Name: folder + "/", Method: zip.Store, Modified: now, Flags: 0x800}
	dh.SetMode(os.ModeDir | 0o755)
	if _, err := zw.CreateRaw(dh); err != nil {
		return err
	}
	for _, f := range files {
		h := &zip.FileHeader{Name: folder + "/" + f.name, Method: zip.Store, Modified: now, Flags: 0x800}
		h.SetMode(0o644)
		var src io.Reader
		if f.path != "" {
			crc, size, err := fileCRC(f.path, crcProgress)
			if err != nil {
				return fmt.Errorf("Video konnte nicht gelesen werden: %v", err)
			}
			h.CRC32, h.CompressedSize64, h.UncompressedSize64 = crc, uint64(size), uint64(size)
			vf, err := os.Open(f.path)
			if err != nil {
				return err
			}
			defer vf.Close()
			src = &progressReader{r: vf, size: size, fn: copyProgress}
		} else {
			h.CRC32 = crc32.ChecksumIEEE(f.data)
			h.CompressedSize64, h.UncompressedSize64 = uint64(len(f.data)), uint64(len(f.data))
			src = strings.NewReader(string(f.data))
		}
		w, err := zw.CreateRaw(h)
		if err != nil {
			return err
		}
		n, err := io.Copy(w, src)
		if err != nil {
			return fmt.Errorf("Video konnte nicht gepackt werden: %v", err)
		}
		if uint64(n) != h.UncompressedSize64 {
			return fmt.Errorf("Video konnte nicht gepackt werden: Datei hat sich beim Packen geändert")
		}
	}
	if err := zw.Close(); err != nil {
		return err
	}
	if err := out.Close(); err != nil {
		return err
	}
	ok = true
	if err := os.Rename(tmp, dest); err != nil {
		os.Remove(tmp)
		return err
	}
	return nil
}
