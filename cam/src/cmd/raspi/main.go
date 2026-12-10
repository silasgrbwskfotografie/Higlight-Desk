// Highlight-Desk Cam Empfänger für den Raspberry Pi (Pi 4 und Pi 5).
//
// Läuft ohne Desktop als systemd-Dienst: sucht den Sender im Netz, zeigt das
// Bild mit mpv direkt auf dem Bildschirm (DRM/KMS) im Vollbild und zeigt
// "Kein Signal", solange keine Verbindung besteht. Bricht die Verbindung ab,
// wird von allein neu verbunden.
//
// Einstellungen über Umgebungsvariablen (siehe hdcam-raspi.conf):
//
//	HDCAM_SENDER  feste IP des Senders, leer = automatisch suchen
//	HDCAM_HWDEC   mpv-Dekodierung, Standard v4l2m2m-copy (Pi 4 Hardware,
//	              der Pi 5 fällt dabei von selbst auf die CPU zurück)
//	HDCAM_VO      mpv-Bildausgabe, Standard gpu (Grafikchip), drm = ohne
//	              Grafikbeschleunigung, z. B. in einer virtuellen Maschine
//	HDCAM_UPDATE  0 = nicht nach Updates suchen (Standard: suchen)
//	HDCAM_PLAYER  Pfad zu mpv (nur für Tests ändern)
//
// Updates: Gibt es auf GitHub ein neueres Release, steht auf dem Bild
// "Kein Signal" ein Hinweis mit der Adresse http://<IP des Pi>:9712. Dort
// startet ein Klick das Update (nie, solange ein Bild läuft).
package main

import (
	"bufio"
	"fmt"
	"log"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"hdcam/core"
)

// Kommt so lange nichts vom Sender oder nimmt mpv nichts mehr an, wird neu verbunden.
const stallTimeout = 5 * time.Second

type app struct {
	player   string
	hwdec    string
	vo       string
	manual   string
	noSignal string
	disc     *core.Discovery
	idle     *exec.Cmd // mpv mit dem Bild "Kein Signal"
	idleDone chan struct{}

	playing  atomic.Bool // gerade läuft ein Bild vom Sender
	osdDirty atomic.Bool // Hinweistext hat sich geändert, "Kein Signal" neu zeigen
	updMu    sync.Mutex
	updRel   *core.Release
	updMsg   string
	updBusy  bool
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "--version" {
		fmt.Println(core.Version) // dient beim Update als Startprüfung der neuen Datei
		return
	}
	log.SetFlags(0) // journald setzt die Zeit selbst
	log.Printf("%s Raspberry Pi Empfänger %s", core.AppName, core.Version)
	exe, _ := os.Executable()
	a := &app{
		player:   envOr("HDCAM_PLAYER", "mpv"),
		hwdec:    envOr("HDCAM_HWDEC", "v4l2m2m-copy"),
		vo:       envOr("HDCAM_VO", "gpu"),
		manual:   strings.TrimSpace(os.Getenv("HDCAM_SENDER")),
		noSignal: filepath.Join(filepath.Dir(exe), "kein-signal.png"),
	}
	d, err := core.StartDiscovery()
	if err != nil {
		log.Printf("Suche im Netz nicht möglich (UDP %d): %v", core.DiscoveryPort, err)
	} else {
		a.disc = d
	}
	if os.Getenv("HDCAM_UPDATE") != "0" {
		go a.serveUpdate()
		go core.UpdateLoop(func() bool { return true }, a.updateFound, func(s string) { log.Print(s) })
	}
	searching := false
	for {
		addr := a.target()
		if addr == "" {
			if !searching {
				log.Print("Suche Sender im Netzwerk ...")
				searching = true
			}
			a.showNoSignal()
			time.Sleep(500 * time.Millisecond)
			continue
		}
		searching = false
		start := time.Now()
		if err := a.play(addr); err != nil {
			log.Printf("%v, neuer Versuch ...", err)
		}
		a.showNoSignal()
		// Endet es sofort wieder (z. B. mpv startet nicht), nicht im Sekundentakt neu verbinden
		if time.Since(start) < 5*time.Second {
			time.Sleep(5 * time.Second)
		} else {
			time.Sleep(time.Second)
		}
	}
}

func envOr(k, def string) string {
	if v := strings.TrimSpace(os.Getenv(k)); v != "" {
		return v
	}
	return def
}

// target liefert die Adresse des Senders oder "", wenn noch keiner gefunden ist.
func (a *app) target() string {
	addr := a.manual
	if addr == "" && a.disc != nil {
		if l := a.disc.List(); len(l) > 0 {
			addr = fmt.Sprintf("%s:%d", l[0].IP, l[0].Port)
		}
	}
	if addr != "" && !strings.Contains(addr, ":") {
		addr = fmt.Sprintf("%s:%d", addr, core.StreamPort)
	}
	return addr
}

// mpvBase sind die Einstellungen für beide mpv-Aufrufe: Vollbild direkt auf
// dem Bildschirm, ohne Bedienelemente und ohne Tastatur. In einer
// Desktop-Sitzung (z. B. RDP auf eine Test-VM) stattdessen ein Fenster.
func (a *app) mpvBase() []string {
	out := []string{"--vo=" + a.vo, "--gpu-context=drm", "--fs"}
	if os.Getenv("DISPLAY") != "" || os.Getenv("WAYLAND_DISPLAY") != "" {
		// gpu und drm gehen in VMs und über RDP nicht (keine Grafikbeschleunigung), x11 immer
		vo := a.vo
		if vo == "gpu" || vo == "drm" {
			vo = "x11"
		}
		out = []string{"--vo=" + vo, "--title=Highlight-Desk Cam Empfänger", "--force-window=yes"}
	}
	return append(out, "--no-osc", "--osd-level=0",
		"--no-input-default-bindings", "--input-terminal=no", "--msg-level=all=error", "--no-audio")
}

func (a *app) showNoSignal() {
	if a.osdDirty.Swap(false) {
		a.hideNoSignal()
	}
	if a.idle != nil {
		return
	}
	args := append(a.mpvBase(), "--image-display-duration=inf", "--loop-file=inf")
	if t := a.updateHint(); t != "" {
		args = append(args, "--osd-level=1", "--osd-font-size=36", "--osd-align-y=bottom", "--osd-msg1="+t)
	}
	args = append(args, a.noSignal)
	cmd := exec.Command(a.player, args...)
	errs := &mpvErrors{}
	cmd.Stdout, cmd.Stderr = errs, errs
	if err := cmd.Start(); err != nil {
		log.Printf("mpv startet nicht (%s): %v", a.player, err)
		return
	}
	done := make(chan struct{})
	a.idle, a.idleDone = cmd, done
	go func() { cmd.Wait(); errs.log(); close(done) }()
}

func (a *app) hideNoSignal() {
	if a.idle == nil {
		return
	}
	a.idle.Process.Kill()
	// Bildschirm (DRM) ist erst frei, wenn mpv wirklich beendet ist.
	select {
	case <-a.idleDone:
	case <-time.After(2 * time.Second):
	}
	a.idle = nil
}

// play verbindet mit dem Sender und gibt den MPEG-TS-Strom an mpv weiter,
// bis die Verbindung oder mpv endet.
func (a *app) play(addr string) error {
	conn, err := net.DialTimeout("tcp", addr, 3*time.Second)
	if err != nil {
		return fmt.Errorf("Sender %s nicht erreichbar", addr)
	}
	defer conn.Close()
	if tc, ok := conn.(*net.TCPConn); ok {
		tc.SetNoDelay(true)
		tc.SetReadBuffer(256 * 1024)
	}
	conn.SetReadDeadline(time.Now().Add(stallTimeout))
	br := bufio.NewReaderSize(conn, 64*1024)
	info, err := core.ReadHeader(br)
	if err != nil {
		return err
	}
	log.Printf("Verbunden mit %s (%s), %s, Dekodierung %s", info.Name, addr, info, a.hwdec)

	args := append(a.mpvBase(), "--profile=low-latency", "--untimed", "--no-cache",
		"--hwdec="+a.hwdec, "--demuxer-lavf-format=mpegts", "-")
	cmd := exec.Command(a.player, args...)
	errs := &mpvErrors{}
	cmd.Stdout, cmd.Stderr = errs, errs
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return err
	}
	a.hideNoSignal()
	if err := cmd.Start(); err != nil {
		return fmt.Errorf("mpv startet nicht (%s): %v", a.player, err)
	}
	a.playing.Store(true)
	defer a.playing.Store(false)
	exited := make(chan struct{})
	go func() { cmd.Wait(); errs.log(); close(exited) }()
	defer func() {
		stdin.Close()
		cmd.Process.Kill()
		<-exited
	}()

	var lastWrite atomic.Int64
	lastWrite.Store(time.Now().UnixNano())
	copyErr := make(chan error, 1)
	go func() {
		buf := make([]byte, 32*1024)
		for {
			conn.SetReadDeadline(time.Now().Add(stallTimeout))
			n, err := br.Read(buf)
			if n > 0 {
				if _, werr := stdin.Write(buf[:n]); werr != nil {
					copyErr <- fmt.Errorf("mpv nimmt kein Bild mehr an")
					return
				}
				lastWrite.Store(time.Now().UnixNano())
			}
			if err != nil {
				copyErr <- fmt.Errorf("Verbindung zu %s getrennt (%v)", addr, err)
				return
			}
		}
	}()

	tick := time.NewTicker(time.Second)
	defer tick.Stop()
	for {
		select {
		case err := <-copyErr:
			return err
		case <-exited:
			return fmt.Errorf("mpv wurde beendet")
		case <-tick.C:
			if time.Since(time.Unix(0, lastWrite.Load())) > stallTimeout {
				return fmt.Errorf("seit %d Sekunden kein Bild", int(stallTimeout.Seconds()))
			}
		}
	}
}

// mpvErrors sammelt die Fehlermeldungen von mpv (höchstens 4 KB), damit im Log
// steht, warum mpv sich beendet hat.
type mpvErrors struct {
	mu  sync.Mutex
	buf []byte
}

func (m *mpvErrors) Write(p []byte) (int, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.buf = append(m.buf, p...)
	if len(m.buf) > 4096 {
		m.buf = m.buf[len(m.buf)-4096:]
	}
	return len(p), nil
}

func (m *mpvErrors) log() {
	m.mu.Lock()
	defer m.mu.Unlock()
	if t := strings.TrimSpace(string(m.buf)); t != "" {
		log.Printf("mpv meldet: %s", t)
	}
}
