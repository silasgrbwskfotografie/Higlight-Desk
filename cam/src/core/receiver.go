package core

import (
	"bufio"
	"fmt"
	"io"
	"net"
	"os/exec"
	"strings"
	"sync"
	"time"
)

type ReceiverConfig struct {
	// Target liefert die Adresse (IP oder IP:Port) des Senders.
	// ok=false heißt: noch keiner gefunden, später erneut fragen.
	Target   func() (addr string, ok bool)
	LocalCam bool
	CamPath  string
	FFmpeg   string // Pfad zur ffmpeg.exe (fest)
	FFLabel  string
	HwDec    string // "cuda", "d3d11va" oder "" für CPU
	Log      func(string)
}

// DecodeLabel beschreibt die Art der Dekodierung.
func DecodeLabel(hw string) string {
	switch hw {
	case "cuda":
		return "NVIDIA (CUDA)"
	case "d3d11va":
		return "Grafikkarte (D3D11)"
	}
	return "CPU"
}

type ReceiverStatus struct {
	State    string // "suche", "verbinde", "verbunden", "fehler"
	Message  string
	Addr     string
	Info     StreamInfo
	KbitRate float64
	FPS      float64
	CamOK    bool
	Age      time.Duration // Alter des letzten Bildes
	Decode   string        // aktive Dekodierung
	FFLabel  string
}

type Receiver struct {
	cfg    ReceiverConfig
	Frames *LatestFrame
	stop   chan struct{}
	wg     sync.WaitGroup

	mu     sync.Mutex
	st     ReceiverStatus
	conn   net.Conn
	cmd    *exec.Cmd
	sink   *ProcessSink
	camSrc *LatestFrame
	bytes  RateCounter
	frames RateCounter
	lastAt time.Time
}

func StartReceiver(cfg ReceiverConfig) *Receiver {
	if cfg.Log == nil {
		cfg.Log = func(string) {}
	}
	if cfg.FFmpeg == "" {
		cfg.FFmpeg = FFmpegPath
	}
	r := &Receiver{cfg: cfg, Frames: NewLatestFrame(), stop: make(chan struct{})}
	r.st.State = "suche"
	r.st.Message = "Suche Sender im Netzwerk ..."
	r.wg.Add(1)
	go r.loop()
	return r
}

func (r *Receiver) set(state, msg string) {
	r.mu.Lock()
	r.st.State, r.st.Message = state, msg
	r.mu.Unlock()
}

func (r *Receiver) stopped() bool {
	select {
	case <-r.stop:
		return true
	default:
		return false
	}
}

func (r *Receiver) sleep(d time.Duration) bool {
	select {
	case <-r.stop:
		return false
	case <-time.After(d):
		return true
	}
}

func (r *Receiver) loop() {
	defer r.wg.Done()
	for !r.stopped() {
		addr, ok := r.cfg.Target()
		if !ok {
			r.set("suche", "Suche Sender im Netzwerk ...")
			if !r.sleep(500 * time.Millisecond) {
				return
			}
			continue
		}
		if !strings.Contains(addr, ":") {
			addr = fmt.Sprintf("%s:%d", addr, StreamPort)
		}
		r.mu.Lock()
		r.st.Addr = addr
		r.mu.Unlock()
		r.set("verbinde", "Verbinde mit "+addr+" ...")
		err := r.session(addr)
		if r.stopped() {
			return
		}
		msg := "Verbindung getrennt, verbinde neu ..."
		if err != nil && err != io.EOF {
			msg = err.Error() + ", neuer Versuch ..."
		}
		r.cfg.Log(msg)
		r.set("fehler", msg)
		if !r.sleep(700 * time.Millisecond) {
			return
		}
	}
}

type countReader struct {
	r io.Reader
	c *RateCounter
}

func (c countReader) Read(p []byte) (int, error) {
	n, err := c.r.Read(p)
	c.c.Add(int64(n))
	return n, err
}

func (r *Receiver) session(addr string) error {
	conn, err := net.DialTimeout("tcp", addr, 3*time.Second)
	if err != nil {
		return fmt.Errorf("Sender %s nicht erreichbar", addr)
	}
	defer conn.Close()
	if tc, ok := conn.(*net.TCPConn); ok {
		tc.SetNoDelay(true)
		tc.SetReadBuffer(256 * 1024)
	}
	conn.SetReadDeadline(time.Now().Add(5 * time.Second))
	br := bufio.NewReaderSize(conn, 64*1024)
	info, err := ReadHeader(br)
	if err != nil {
		return err
	}
	conn.SetReadDeadline(time.Time{})
	r.mu.Lock()
	r.conn = conn
	r.st.Info = info
	r.mu.Unlock()
	r.cfg.Log(fmt.Sprintf("Verbunden mit %s (%s), %s", info.Name, addr, info))

	// virtuelle Kamera passend zur Auflösung (neu) starten
	r.ensureSink(info)

	r.mu.Lock()
	hw := r.cfg.HwDec
	r.mu.Unlock()
	args := ReceiverArgs(info.Width, info.Height, hw)
	r.cfg.Log(fmt.Sprintf("Dekodierung: %s, ffmpeg %s", DecodeLabel(hw), r.cfg.FFLabel))
	cmd := exec.Command(r.cfg.FFmpeg, args...)
	prepareCmd(cmd)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return err
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	stderr, _ := cmd.StderrPipe()
	if err := cmd.Start(); err != nil {
		return fmt.Errorf("ffmpeg startet nicht (%s)", r.cfg.FFmpeg)
	}
	afterStart(cmd)
	r.mu.Lock()
	r.cmd = cmd
	r.lastAt = time.Now()
	r.mu.Unlock()
	var errLines []string
	var errMu sync.Mutex
	go func() {
		sc := bufio.NewScanner(stderr)
		for sc.Scan() {
			t := strings.TrimSpace(sc.Text())
			if t == "" {
				continue
			}
			r.cfg.Log("ffmpeg: " + t)
			errMu.Lock()
			if len(errLines) < 200 {
				errLines = append(errLines, t)
			}
			errMu.Unlock()
			lt := strings.ToLower(t)
			if hw != "" && (strings.Contains(lt, "failed setup for format") || strings.Contains(lt, "hwaccel initialisation returned error")) {
				// ffmpeg dekodiert dann selbst auf der CPU weiter; künftig gleich CPU nehmen
				r.mu.Lock()
				r.cfg.HwDec = ""
				r.mu.Unlock()
				r.cfg.Log("Hardware-Dekodierung (" + hw + ") nicht möglich, verwende CPU")
			}
		}
	}()
	gotFrame := false
	defer func() {
		if !gotFrame && hw != "" {
			r.mu.Lock()
			if r.cfg.HwDec == hw {
				r.cfg.HwDec = ""
				r.cfg.Log("Kein Bild mit Hardware-Dekodierung (" + hw + "), nächster Versuch mit CPU")
			}
			r.mu.Unlock()
		}
	}()
	r.set("verbinde", "Warte auf Bild ...")

	// Netzwerk -> eigener Puffer -> ffmpeg. Wir lesen das Netz immer sofort
	// aus. Kommt ffmpeg nicht hinterher, wächst nur unser Puffer: dann werfen
	// wir den Rückstand weg (das Bild springt kurz), statt Verzögerung
	// aufzubauen. Ist dagegen der Sender langsam, bleibt der Puffer leer.
	q := &byteQueue{ch: make(chan []byte, 8192)}
	netErr := make(chan error, 1)
	go func() {
		src := countReader{br, &r.bytes}
		for {
			b := make([]byte, 32*1024)
			n, err := src.Read(b)
			if n > 0 {
				q.push(b[:n])
			}
			if err != nil {
				q.close()
				netErr <- err
				return
			}
		}
	}()
	go func() {
		for {
			b, ok := q.pop()
			if !ok {
				stdin.Close()
				return
			}
			if _, err := stdin.Write(b); err != nil {
				return
			}
		}
	}()
	maxBacklog := int64(Bitrate(info.Width, info.Height, info.FPS) / 8 * 7 / 10) // ca. 0,7 s
	if maxBacklog < 256*1024 {
		maxBacklog = 256 * 1024
	}

	readErr := make(chan error, 1)
	go func() {
		first := true
		readErr <- ReadFrames(stdout, info.Width, info.Height, 4, r.Frames, func() {
			r.frames.Add(1)
			r.mu.Lock()
			r.lastAt = time.Now()
			gotFrame = true
			r.mu.Unlock()
			if first {
				first = false
				r.set("verbunden", "Verbunden")
			}
			if c := r.camSource(); c != nil {
				if f := r.Frames.Get(); f != nil {
					c.Put(&Frame{Data: f.Data, Width: f.Width, Height: f.Height, At: f.At})
				}
			}
		})
	}()

	// Wächter: kommt zu lange kein Bild, neu verbinden
	tick := time.NewTicker(500 * time.Millisecond)
	defer tick.Stop()
	lagCount := 0
	defer func() {
		q.close()
		conn.Close()
		cmd.Process.Kill()
		cmd.Wait()
		r.mu.Lock()
		r.cmd, r.conn = nil, nil
		r.mu.Unlock()
	}()
	for {
		select {
		case <-r.stop:
			return nil
		case err := <-readErr:
			r.mu.Lock()
			got := gotFrame
			r.mu.Unlock()
			if !got {
				time.Sleep(300 * time.Millisecond)
				errMu.Lock()
				l := append([]string(nil), errLines...)
				errMu.Unlock()
				if MeaningfulLine(l) != "" && Classify(l) != ErrOther || strings.Contains(MeaningfulLine(l), "Error") {
					return fmt.Errorf("%s", Explain(l, ""))
				}
			}
			if err == io.EOF || err == io.ErrUnexpectedEOF {
				return io.EOF
			}
			return err
		case err := <-netErr:
			if err == io.EOF {
				return io.EOF
			}
			return fmt.Errorf("Verbindung unterbrochen")
		case <-tick.C:
			r.mu.Lock()
			age := time.Since(r.lastAt)
			r.mu.Unlock()
			if age > 6*time.Second {
				return fmt.Errorf("seit %d Sekunden kein Bild", int(age.Seconds()))
			}
			if q.size() > maxBacklog {
				lagCount++
			} else {
				lagCount = 0
			}
			if lagCount >= 2 {
				n := q.drain()
				lagCount = 0
				r.cfg.Log(fmt.Sprintf("Rückstand von %d KB verworfen, damit das Bild aktuell bleibt", n/1024))
			}
		}
	}
}

// byteQueue ist ein Puffer mit Größenanzeige, den man leeren kann.
type byteQueue struct {
	ch     chan []byte
	mu     sync.Mutex
	n      int64
	closed bool
}

func (q *byteQueue) push(b []byte) {
	defer func() { recover() }() // Kanal kann gerade geschlossen werden
	q.mu.Lock()
	if q.closed {
		q.mu.Unlock()
		return
	}
	q.n += int64(len(b))
	q.mu.Unlock()
	select {
	case q.ch <- b:
	default: // voll: Rückstand verwerfen
		q.drain()
		select {
		case q.ch <- b:
		default:
		}
	}
}

func (q *byteQueue) pop() ([]byte, bool) {
	b, ok := <-q.ch
	if ok {
		q.mu.Lock()
		q.n -= int64(len(b))
		q.mu.Unlock()
	}
	return b, ok
}

func (q *byteQueue) size() int64 {
	q.mu.Lock()
	defer q.mu.Unlock()
	return q.n
}

func (q *byteQueue) drain() int64 {
	var total int64
	for {
		select {
		case b, ok := <-q.ch:
			if !ok {
				return total
			}
			total += int64(len(b))
			q.mu.Lock()
			q.n -= int64(len(b))
			q.mu.Unlock()
		default:
			return total
		}
	}
}

func (q *byteQueue) close() {
	q.mu.Lock()
	defer q.mu.Unlock()
	if !q.closed {
		q.closed = true
		close(q.ch)
	}
}

func (r *Receiver) camSource() *LatestFrame {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.camSrc
}

func (r *Receiver) ensureSink(info StreamInfo) {
	if !r.cfg.LocalCam || r.cfg.CamPath == "" {
		return
	}
	r.mu.Lock()
	old, oldSrc := r.sink, r.camSrc
	r.mu.Unlock()
	if old != nil && len(old.Args) >= 4 && old.Args[1] == fmt.Sprint(info.Width) && old.Args[2] == fmt.Sprint(info.Height) && old.Args[3] == fmt.Sprint(info.FPS) {
		return
	}
	if old != nil {
		old.Stop()
		oldSrc.Close()
	}
	src := NewLatestFrame()
	s := &ProcessSink{Path: r.cfg.CamPath, Src: src, Log: r.cfg.Log,
		Args: []string{"BGRX", fmt.Sprint(info.Width), fmt.Sprint(info.Height), fmt.Sprint(info.FPS)}}
	s.Start()
	r.mu.Lock()
	r.sink, r.camSrc = s, src
	r.mu.Unlock()
}

func (r *Receiver) Status() ReceiverStatus {
	r.mu.Lock()
	st := r.st
	if r.sink != nil {
		st.CamOK = r.sink.Active
	}
	if !r.lastAt.IsZero() {
		st.Age = time.Since(r.lastAt)
	}
	st.Decode = DecodeLabel(r.cfg.HwDec)
	st.FFLabel = r.cfg.FFLabel
	r.mu.Unlock()
	st.KbitRate = r.bytes.Rate() * 8 / 1000
	st.FPS = r.frames.Rate()
	return st
}

func (r *Receiver) Stop() {
	select {
	case <-r.stop:
		return
	default:
	}
	close(r.stop)
	r.mu.Lock()
	if r.conn != nil {
		r.conn.Close()
	}
	if r.cmd != nil && r.cmd.Process != nil {
		r.cmd.Process.Kill()
	}
	sink, src := r.sink, r.camSrc
	r.mu.Unlock()
	if sink != nil {
		sink.Stop()
		src.Close()
	}
	r.Frames.Close()
	r.wg.Wait()
}
