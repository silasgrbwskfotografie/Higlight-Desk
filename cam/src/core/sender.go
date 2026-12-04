package core

import (
	"bufio"
	"fmt"
	"net"
	"os/exec"
	"strings"
	"sync"
	"time"
)

// Candidate ist eine Kombination aus ffmpeg.exe und Encoder.
type Candidate struct {
	FFmpeg  string // Pfad zur ffmpeg.exe
	FFLabel string // z. B. "7.1.1"
	Encoder string
}

func (c Candidate) String() string {
	return EncoderLabel(c.Encoder) + " mit ffmpeg " + c.FFLabel
}

type SenderConfig struct {
	FFmpeg   string     // Pfad zur ffmpeg.exe (fest, nie aus dem PATH)
	FFLabel  string     // angezeigte Version
	Device   string     // Name der Quelle für Meldungen
	Fallback *Candidate // einmaliger Ersatz, falls der Start scheitert
	Input    []string   // ffmpeg-Eingabe, z. B. DShowInput("OBS Virtual Camera")
	// Farbformate der Quelle, der Reihe nach. Ist InputFor gesetzt, wird bei
	// einem grünen Bild automatisch das nächste Format probiert.
	PixFmts  []string
	InputFor func(pix string) []string
	OnPixOK  func(pix string) // Format lieferte 5 Sekunden ein richtiges Bild
	Width    int
	Height   int
	FPS      int
	Encoder  string
	Name     string
	LocalCam bool   // eigene virtuelle Kamera auf dem Sender füttern
	CamPath  string // hdcam-vcam-feed.exe
	Preview  bool
	PvW, PvH int
	Log      func(string)
}

type SenderStatus struct {
	Running  bool
	Live     bool // ffmpeg liefert Bilder
	Message  string
	Clients  []string
	KbitRate float64
	FPS      float64
	CamOK    bool
	Failed   bool   // endgültig gescheitert, Sender ist angehalten
	Active   string // z. B. "NVIDIA NVENC mit ffmpeg 7.1.1"
	Note     string // Hinweis zu einem automatischen Wechsel
	Pix      string // aktives Farbformat der Quelle
}

type Sender struct {
	cfg     SenderConfig
	relay   *Relay
	stop    chan struct{}
	wg      sync.WaitGroup
	Preview *LatestFrame
	CamFrames  *LatestFrame
	sink    *ProcessSink

	mu      sync.Mutex
	cmd     *exec.Cmd
	live    bool
	msg     string
	bytes   RateCounter
	frames  RateCounter
	failed  bool
	liveAt  time.Time
	note    string
	pixIdx  int
	greenN  int
	greenSw bool
	pixOK   bool
	liveFr  int
}

func StartSender(cfg SenderConfig) (*Sender, error) {
	if cfg.Log == nil {
		cfg.Log = func(string) {}
	}
	if cfg.FFmpeg == "" {
		cfg.FFmpeg = FFmpegPath
	}
	info := StreamInfo{Width: cfg.Width, Height: cfg.Height, FPS: cfg.FPS, Name: cfg.Name}
	relay, err := NewRelay(StreamPort, info, Bitrate(cfg.Width, cfg.Height, cfg.FPS), cfg.Log)
	if err != nil {
		return nil, err
	}
	s := &Sender{cfg: cfg, relay: relay, stop: make(chan struct{}), Preview: NewLatestFrame(), CamFrames: NewLatestFrame()}
	if cfg.LocalCam && cfg.CamPath != "" {
		s.sink = &ProcessSink{Path: cfg.CamPath, Src: s.CamFrames, Log: cfg.Log,
			Args: []string{"YUY2", fmt.Sprint(cfg.Width), fmt.Sprint(cfg.Height), fmt.Sprint(cfg.FPS)}}
		s.sink.Start()
	}
	go Announce(Beacon{Name: cfg.Name, Port: StreamPort, Width: cfg.Width, Height: cfg.Height, FPS: cfg.FPS}, s.stop)
	s.wg.Add(1)
	go s.supervise()
	return s, nil
}

func (s *Sender) setMsg(m string) {
	s.mu.Lock()
	s.msg = m
	s.mu.Unlock()
}

func (s *Sender) stopped() bool {
	select {
	case <-s.stop:
		return true
	default:
		return false
	}
}

// supervise startet ffmpeg. Scheitert der Start, wird genau einmal auf den
// Ersatz (Fallback) gewechselt, danach gibt es eine klare Meldung und Stopp.
// Bricht ein bereits laufender Strom ab (z. B. OBS-Kamera kurz aus), wird
// bis zu 30 Sekunden lang neu versucht.
func (s *Sender) supervise() {
	defer s.wg.Done()
	fallbackUsed := false
	var lastDrop time.Time
	for !s.stopped() {
		lines, wasLive := s.runOnce()
		s.mu.Lock()
		s.live = false
		sw := s.greenSw
		s.greenSw = false
		s.mu.Unlock()
		if s.stopped() {
			return
		}
		if sw {
			s.mu.Lock()
			s.pixIdx++
			s.greenN, s.pixOK, s.liveFr = 0, false, 0
			p := s.curPix()
			s.msg = "Bild der Quelle ist grün, probiere Farbformat " + PixLabel(p) + " ..."
			s.mu.Unlock()
			s.cfg.Log("Grünes Bild erkannt (Farbanteile fehlen). Neuer Versuch mit Farbformat " + PixLabel(p))
			continue
		}
		if wasLive {
			lastDrop = time.Now()
			m := "Quelle unterbrochen, neuer Versuch ..."
			s.setMsg(m)
			s.cfg.Log(m + " (" + MeaningfulLine(lines) + ")")
			if !s.sleep(2 * time.Second) {
				return
			}
			continue
		}
		kind := Classify(lines)
		msg := Explain(lines, s.cfg.Device)
		s.cfg.Log("Start fehlgeschlagen: " + MeaningfulLine(lines))
		if kind == ErrSource && !lastDrop.IsZero() && time.Since(lastDrop) < 30*time.Second {
			s.setMsg(msg + " Neuer Versuch ...")
			if !s.sleep(3 * time.Second) {
				return
			}
			continue
		}
		if kind != ErrSource && !fallbackUsed && s.cfg.Fallback != nil {
			fallbackUsed = true
			fb := *s.cfg.Fallback
			note := msg
			if kind == ErrNvencAPI && fb.Encoder == "h264_nvenc" {
				note = "NVIDIA-Treiber zu alt für NVENC mit dieser ffmpeg-Version. Es wird ffmpeg " + fb.FFLabel + " verwendet."
			} else {
				note = strings.Split(msg, " Bitte")[0] + " Es wird " + fb.String() + " verwendet."
			}
			s.cfg.Log(note)
			s.mu.Lock()
			s.cfg.FFmpeg, s.cfg.FFLabel, s.cfg.Encoder = fb.FFmpeg, fb.FFLabel, fb.Encoder
			s.msg = note
			s.note = note
			s.mu.Unlock()
			continue
		}
		s.mu.Lock()
		s.failed = true
		s.msg = msg
		s.mu.Unlock()
		s.cfg.Log("Gestoppt: " + msg)
		return
	}
}

func (s *Sender) sleep(d time.Duration) bool {
	select {
	case <-s.stop:
		return false
	case <-time.After(d):
		return true
	}
}

func listenLocal() (net.Listener, string, error) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, "", err
	}
	return ln, ln.Addr().String(), nil
}

// runOnce startet ffmpeg einmal. Rückgabe: alle ffmpeg-Meldungen und ob
// der Strom zwischendurch lief.
func (s *Sender) runOnce() (lines []string, wasLive bool) {
	fail := func(e error) ([]string, bool) { return []string{"Error: " + e.Error()}, false }
	tsLn, tsAddr, err := listenLocal()
	if err != nil {
		return fail(err)
	}
	defer tsLn.Close()
	var camLn, pvLn net.Listener
	var camAddr, pvAddr string
	if s.sink != nil {
		if camLn, camAddr, err = listenLocal(); err != nil {
			return fail(err)
		}
		defer camLn.Close()
	}
	if s.cfg.Preview {
		if pvLn, pvAddr, err = listenLocal(); err != nil {
			return fail(err)
		}
		defer pvLn.Close()
	}

	input := s.cfg.Input
	if s.cfg.InputFor != nil {
		s.mu.Lock()
		p := s.curPix()
		s.mu.Unlock()
		input = s.cfg.InputFor(p)
		s.cfg.Log("Farbformat der Quelle: " + PixLabel(p))
	}
	args := SenderArgs(input, s.cfg.Width, s.cfg.Height, s.cfg.FPS, s.cfg.Encoder,
		tsAddr, camAddr, pvAddr, s.cfg.PvW, s.cfg.PvH)
	s.cfg.Log(s.cfg.FFmpeg + " " + strings.Join(args, " "))
	cmd := exec.Command(s.cfg.FFmpeg, args...)
	prepareCmd(cmd)
	stderr, _ := cmd.StderrPipe()
	if err := cmd.Start(); err != nil {
		return fail(fmt.Errorf("ffmpeg startet nicht (%s): %w", s.cfg.FFmpeg, err))
	}
	afterStart(cmd)
	s.mu.Lock()
	s.cmd = cmd
	s.mu.Unlock()
	s.setMsg("Starte mit " + EncoderLabel(s.cfg.Encoder) + " (ffmpeg " + s.cfg.FFLabel + ") ...")

	var all []string
	var lastMu sync.Mutex
	errDone := make(chan struct{})
	go func() {
		defer close(errDone)
		sc := bufio.NewScanner(stderr)
		for sc.Scan() {
			t := strings.TrimSpace(sc.Text())
			if t == "" {
				continue
			}
			lastMu.Lock()
			if len(all) < 300 {
				all = append(all, t)
			}
			lastMu.Unlock()
			s.cfg.Log("ffmpeg: " + t)
		}
	}()

	exited := make(chan error, 1)
	go func() { exited <- cmd.Wait() }()

	// Verbindungen von ffmpeg annehmen
	accept := func(ln net.Listener, handle func(net.Conn)) {
		if ln == nil {
			return
		}
		go func() {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			if tc, ok := c.(*net.TCPConn); ok {
				tc.SetReadBuffer(1 << 20)
			}
			handle(c)
			c.Close()
		}()
	}
	accept(tsLn, func(c net.Conn) {
		buf := make([]byte, 64*1024)
		for {
			n, err := c.Read(buf)
			if n > 0 {
				s.relay.Write(buf[:n])
				s.bytes.Add(int64(n))
				if pvLn == nil {
					s.mu.Lock()
					if !s.live {
						s.live, s.msg, s.liveAt = true, "Läuft", time.Now()
					}
					s.mu.Unlock()
				}
			}
			if err != nil {
				return
			}
		}
	})
	accept(camLn, func(c net.Conn) {
		ReadFrames(c, s.cfg.Width, s.cfg.Height, 2, s.CamFrames, nil)
	})
	accept(pvLn, func(c net.Conn) {
		ReadFrames(c, s.cfg.PvW, s.cfg.PvH, 4, s.Preview, func() {
			s.frames.Add(1)
			s.checkGreen(cmd)
			s.mu.Lock()
			if !s.live {
				s.live, s.msg, s.liveAt = true, "Läuft", time.Now()
			}
			s.mu.Unlock()
		})
	})
	var exitErr error
	select {
	case <-s.stop:
		cmd.Process.Kill()
		<-exited
		return nil, true
	case exitErr = <-exited:
	}
	select {
	case <-errDone:
	case <-time.After(time.Second):
	}
	lastMu.Lock()
	lines = append([]string(nil), all...)
	lastMu.Unlock()
	s.mu.Lock()
	// nur als "lief" werten, wenn der Strom mindestens 3 Sekunden stabil war
	wasLive = s.live && time.Since(s.liveAt) > 3*time.Second
	s.mu.Unlock()
	if len(lines) == 0 && exitErr != nil {
		lines = []string{"Error: ffmpeg beendet (" + exitErr.Error() + ")"}
	}
	return lines, wasLive
}

func (s *Sender) curPix() string {
	if len(s.cfg.PixFmts) == 0 {
		return ""
	}
	if s.pixIdx >= len(s.cfg.PixFmts) {
		return s.cfg.PixFmts[0]
	}
	return s.cfg.PixFmts[s.pixIdx]
}

// checkGreen prüft jedes 5. Vorschaubild. Ist das Bild etwa 3 Sekunden lang
// komplett grün, wird ffmpeg mit dem nächsten Farbformat neu gestartet.
func (s *Sender) checkGreen(cmd *exec.Cmd) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.cfg.InputFor == nil || s.pixOK {
		return
	}
	s.liveFr++
	if s.liveFr%5 != 0 {
		return
	}
	if IsGreenFrame(s.Preview.Get()) {
		s.greenN++
	} else {
		s.greenN = 0
	}
	if s.greenN >= 9 {
		if s.pixIdx+1 < len(s.cfg.PixFmts) {
			s.greenSw = true
			if cmd.Process != nil {
				cmd.Process.Kill()
			}
		} else {
			s.pixOK = true
			s.note = "Das Bild der Quelle ist grün, auch mit allen Farbformaten. Bitte in OBS die virtuelle Kamera neu starten."
			s.cfg.Log(s.note)
		}
		return
	}
	if s.greenN == 0 && s.liveFr >= 75 { // ca. 5 s gutes Bild
		s.pixOK = true
		if s.cfg.OnPixOK != nil {
			go s.cfg.OnPixOK(s.curPix())
		}
	}
}

func (s *Sender) Status() SenderStatus {
	s.mu.Lock()
	defer s.mu.Unlock()
	st := SenderStatus{Running: !s.failed, Live: s.live, Message: s.msg, Clients: s.relay.Clients(),
		KbitRate: s.bytes.Rate() * 8 / 1000, FPS: s.frames.Rate(), Failed: s.failed,
		Active: EncoderLabel(s.cfg.Encoder) + " mit ffmpeg " + s.cfg.FFLabel, Note: s.note}
	if s.cfg.InputFor != nil {
		st.Pix = PixLabel(s.curPix())
	}
	if s.sink != nil {
		st.CamOK = s.sink.Active
	}
	return st
}

func (s *Sender) Stop() {
	select {
	case <-s.stop:
		return
	default:
	}
	close(s.stop)
	s.mu.Lock()
	if s.cmd != nil && s.cmd.Process != nil {
		s.cmd.Process.Kill()
	}
	s.mu.Unlock()
	if s.sink != nil {
		s.sink.Stop()
	}
	s.CamFrames.Close()
	s.Preview.Close()
	s.relay.Close()
	s.wg.Wait()
}
