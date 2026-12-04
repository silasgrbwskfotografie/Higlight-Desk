package core

import (
	"context"
	"fmt"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// FFmpegPath wird von der Oberfläche auf die mitgelieferte ffmpeg.exe gesetzt.
var FFmpegPath = "ffmpeg"

// Encoder beschreibt einen H.264-Encoder.
type Encoder struct {
	ID    string // ffmpeg-Name
	Label string
}

var Encoders = []Encoder{
	{"h264_qsv", "Intel QuickSync"},
	{"h264_nvenc", "NVIDIA NVENC"},
	{"h264_amf", "AMD AMF"},
	{"libx264", "Software (x264)"},
}

func EncoderLabel(id string) string {
	for _, e := range Encoders {
		if e.ID == id {
			return e.Label
		}
	}
	return id
}

func encoderArgs(id string, w, h, fps, bitrate int) []string {
	b := strconv.Itoa(bitrate)
	half := strconv.Itoa(bitrate / 2)
	g := strconv.Itoa(fps) // jede Sekunde ein Schlüsselbild: schneller Einstieg
	switch id {
	case "h264_qsv":
		return []string{"-c:v", "h264_qsv", "-preset", "veryfast", "-b:v", b, "-maxrate", b,
			"-bufsize", half, "-g", g, "-bf", "0", "-async_depth", "1"}
	case "h264_nvenc":
		return []string{"-c:v", "h264_nvenc", "-preset", "p1", "-tune", "ull", "-zerolatency", "1",
			"-rc", "cbr", "-b:v", b, "-bufsize", half, "-g", g, "-bf", "0"}
	case "h264_amf":
		return []string{"-c:v", "h264_amf", "-usage", "ultralowlatency", "-quality", "speed",
			"-rc", "cbr", "-b:v", b, "-bufsize", half, "-g", g, "-bf", "0"}
	default:
		return []string{"-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
			"-b:v", b, "-maxrate", b, "-bufsize", half, "-g", g, "-bf", "0", "-profile:v", "main"}
	}
}

// SenderArgs baut den ffmpeg-Aufruf des Senders.
// tsAddr: lokaler TCP-Port für den MPEG-TS-Strom.
// camAddr: lokaler Port für Rohbilder (YUY2) der eigenen virtuellen Kamera, leer = aus.
// pvAddr: lokaler Port für die kleine Vorschau (BGRX), leer = aus.
func SenderArgs(input []string, w, h, fps int, enc string, tsAddr, camAddr, pvAddr string, pvW, pvH int) []string {
	a := []string{"-hide_banner", "-loglevel", "warning", "-nostats"}
	a = append(a, input...)

	outs := 1
	if camAddr != "" {
		outs++
	}
	if pvAddr != "" {
		outs++
	}
	fc := fmt.Sprintf("[0:v]fps=%d,scale=%d:%d:flags=bilinear,setsar=1", fps, w, h)
	if outs > 1 {
		fc += fmt.Sprintf(",split=%d", outs)
		labels := "[e]"
		if camAddr != "" {
			labels += "[c]"
		}
		if pvAddr != "" {
			labels += "[p]"
		}
		fc += labels + ";[e]format=nv12[enc]"
		if camAddr != "" {
			fc += ";[c]format=yuyv422[cam]"
		}
		if pvAddr != "" {
			fc += fmt.Sprintf(";[p]fps=15,scale=%d:%d,format=bgr0[pv]", pvW, pvH)
		}
	} else {
		fc += ",format=nv12[enc]"
	}
	a = append(a, "-filter_complex", fc)

	a = append(a, "-map", "[enc]")
	a = append(a, encoderArgs(enc, w, h, fps, Bitrate(w, h, fps))...)
	a = append(a, "-an", "-f", "mpegts", "-flush_packets", "1", "-muxdelay", "0", "-muxpreload", "0",
		"tcp://"+tsAddr+"?tcp_nodelay=1")
	if camAddr != "" {
		a = append(a, "-map", "[cam]", "-c:v", "rawvideo", "-f", "rawvideo", "tcp://"+camAddr)
	}
	if pvAddr != "" {
		a = append(a, "-map", "[pv]", "-c:v", "rawvideo", "-f", "rawvideo", "tcp://"+pvAddr)
	}
	return a
}

// ReceiverArgs baut den ffmpeg-Aufruf des Empfängers: MPEG-TS von stdin,
// Rohbilder BGRX in Originalgröße nach stdout.
// hw: "cuda", "d3d11va" oder "" (CPU).
func ReceiverArgs(w, h int, hw string) []string {
	a := []string{"-hide_banner", "-loglevel", "warning", "-nostats"}
	if hw != "" {
		a = append(a, "-hwaccel", hw)
	}
	return append(a,
		"-fflags", "nobuffer", "-flags", "low_delay",
		"-probesize", "500000", "-analyzeduration", "500000",
		"-f", "mpegts", "-i", "pipe:0",
		"-map", "0:v:0", "-an",
		"-vf", fmt.Sprintf("scale=%d:%d,format=bgr0", w, h),
		"-fps_mode", "passthrough",
		"-c:v", "rawvideo", "-f", "rawvideo", "pipe:1")
}

// DShowInput liefert die Eingabe-Argumente für eine DirectShow-Kamera (Windows).
func DShowInput(device string) []string {
	return DShowInputFmt(device, "")
}

// DShowInputFmt fordert bei der Quelle ein bestimmtes Farbformat an
// ("" = das, was ffmpeg selbst wählt).
func DShowInputFmt(device, pix string) []string {
	a := []string{"-f", "dshow", "-rtbufsize", "32M"}
	if pix != "" {
		a = append(a, "-pixel_format", pix)
	}
	return append(a, "-i", "video="+device)
}

// PixFormats sind die Farbformate, die beim Abgreifen probiert werden.
var PixFormats = []string{"", "yuyv422", "nv12", "yuv420p"}

func PixLabel(p string) string {
	switch p {
	case "yuyv422":
		return "YUY2"
	case "nv12":
		return "NV12"
	case "yuv420p":
		return "I420"
	}
	return "Standard"
}

// IsGreenFrame erkennt ein Bild mit kaputten Farbinformationen (BGRX):
// fehlen die Farbanteile, wird alles grün (Rot und Blau fast null).
func IsGreenFrame(f *Frame) bool {
	if f == nil || f.Width < 16 || f.Height < 16 {
		return false
	}
	n, green := 0, 0
	for y := f.Height / 16; y < f.Height; y += f.Height / 8 {
		for x := f.Width / 16; x < f.Width; x += f.Width / 8 {
			i := (y*f.Width + x) * 4
			b, g, r := int(f.Data[i]), int(f.Data[i+1]), int(f.Data[i+2])
			n++
			if r < 30 && b < 30 && g > 40 {
				green++
			}
		}
	}
	return n > 0 && green*10 >= n*8
}

var dshowRe = regexp.MustCompile(`"([^"]+)"\s*\((video|none)\)`)

// ListDShowVideo listet die Videogeräte, die ffmpeg unter Windows sieht.
func ListDShowVideo(ff string) ([]string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, ff, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy")
	prepareCmd(cmd)
	out, _ := cmd.CombinedOutput() // ffmpeg beendet sich hier immer mit Fehler
	var devs []string
	seen := map[string]bool{}
	for _, line := range strings.Split(string(out), "\n") {
		if strings.Contains(line, "Alternative name") {
			continue
		}
		if m := dshowRe.FindStringSubmatch(line); m != nil && !seen[m[1]] {
			seen[m[1]] = true
			devs = append(devs, m[1])
		}
	}
	if len(devs) == 0 && ctx.Err() != nil {
		return nil, fmt.Errorf("ffmpeg antwortet nicht")
	}
	return devs, nil
}

// TestEncoder kodiert eine Sekunde Testbild, um zu sehen, ob der Encoder
// mit dieser ffmpeg.exe auf diesem PC funktioniert. Bei Fehler werden die
// ffmpeg-Ausgabezeilen zurückgegeben (für Explain/Classify).
func TestEncoder(ff, id string, w, h, fps int) ([]string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	args := []string{"-hide_banner", "-loglevel", "error", "-f", "lavfi",
		"-i", fmt.Sprintf("testsrc=size=%dx%d:rate=%d", w, h, fps), "-t", "1", "-vf", "format=nv12"}
	args = append(args, encoderArgs(id, w, h, fps, Bitrate(w, h, fps))...)
	args = append(args, "-f", "null", "-")
	cmd := exec.CommandContext(ctx, ff, args...)
	prepareCmd(cmd)
	out, err := cmd.CombinedOutput()
	if err != nil {
		lines := strings.Split(strings.ReplaceAll(string(out), "\r", ""), "\n")
		if ctx.Err() != nil {
			lines = append(lines, "Error: Test dauerte zu lange")
		}
		return lines, fmt.Errorf("%s", MeaningfulLine(lines))
	}
	return nil, nil
}

// TestHwDecode prüft, ob ffmpeg mit -hwaccel hw ein kurzes H.264-Video
// wirklich in Hardware dekodieren kann. ffmpeg fällt sonst still auf die
// CPU zurück, deshalb wird die Ausgabe nach Fehlermeldungen durchsucht.
func TestHwDecode(ff, hw string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	enc := exec.CommandContext(ctx, ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
		"-i", "testsrc=size=1280x720:rate=30", "-t", "1", "-c:v", "libx264", "-preset", "ultrafast",
		"-pix_fmt", "yuv420p", "-f", "mpegts", "pipe:1")
	prepareCmd(enc)
	data, err := enc.Output()
	if err != nil || len(data) == 0 {
		return fmt.Errorf("Testvideo konnte nicht erzeugt werden")
	}
	dec := exec.CommandContext(ctx, ff, "-hide_banner", "-loglevel", "error", "-hwaccel", hw,
		"-f", "mpegts", "-i", "pipe:0", "-f", "null", "-")
	prepareCmd(dec)
	dec.Stdin = strings.NewReader(string(data))
	out, err := dec.CombinedOutput()
	o := strings.ToLower(string(out))
	if err != nil || strings.Contains(o, "failed setup for format") ||
		strings.Contains(o, "hwaccel initialisation returned error") ||
		strings.Contains(o, "failed to create") || strings.Contains(o, "no device available") {
		return fmt.Errorf("Hardware-Dekodierung %s nicht verfügbar", hw)
	}
	return nil
}

func lastLine(s string) string {
	lines := strings.Split(strings.TrimSpace(s), "\n")
	if len(lines) == 0 {
		return ""
	}
	return lines[len(lines)-1]
}
