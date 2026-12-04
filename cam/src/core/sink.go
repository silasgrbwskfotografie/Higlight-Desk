package core

import (
	"bufio"
	"io"
	"os/exec"
	"sync"
	"time"
)

// ProcessSink schreibt Bilder in die Standardeingabe eines Programms
// (hier: "hdcam-vcam-feed.exe FORMAT W H FPS"), immer nur das neueste Bild.
// Beendet sich das Programm, wird es nach kurzer Pause neu gestartet.
type ProcessSink struct {
	Path string
	Args []string
	Src  *LatestFrame
	Log  func(string)

	mu      sync.Mutex
	stopped bool
	cmd     *exec.Cmd
	done    chan struct{}
	Active  bool
}

func (s *ProcessSink) Start() {
	s.done = make(chan struct{})
	go s.loop()
}

func (s *ProcessSink) loop() {
	defer close(s.done)
	backoff := time.Second
	for {
		s.mu.Lock()
		if s.stopped {
			s.mu.Unlock()
			return
		}
		cmd := exec.Command(s.Path, s.Args...)
		prepareCmd(cmd)
		stdin, err := cmd.StdinPipe()
		var stderr io.ReadCloser
		if err == nil {
			stderr, err = cmd.StderrPipe()
		}
		if err == nil {
			err = cmd.Start()
		}
		if err != nil {
			s.mu.Unlock()
			s.Log("Virtuelle Kamera: Start fehlgeschlagen: " + err.Error())
			if !s.sleep(backoff * 5) {
				return
			}
			continue
		}
		afterStart(cmd)
		s.cmd = cmd
		s.Active = true
		s.mu.Unlock()
		go func() {
			sc := bufio.NewScanner(stderr)
			for sc.Scan() {
				s.Log("Kamera: " + sc.Text())
			}
		}()

		start := time.Now()
		var seq uint64
		for {
			f := s.Src.WaitNewer(seq)
			if f == nil {
				break
			}
			seq = f.Seq
			if _, err := stdin.Write(f.Data); err != nil {
				break
			}
		}
		// Erst Eingabe schließen, damit das Übergabeprogramm die Kamera
		// sauber abmeldet (Ersatzbild statt eingefrorenem Bild).
		stdin.Close()
		waited := make(chan error, 1)
		go func() { waited <- cmd.Wait() }()
		var werr error
		select {
		case werr = <-waited:
		case <-time.After(1500 * time.Millisecond):
			cmd.Process.Kill()
			werr = <-waited
		}
		if ee, ok := werr.(*exec.ExitError); ok && ee.ExitCode() == 3 {
			s.Log("Virtuelle Kamera ist schon von einem anderen Programm belegt (Sender und Empfänger auf demselben PC?)")
			backoff = 10 * time.Second
		}
		s.mu.Lock()
		s.Active = false
		stop := s.stopped
		s.mu.Unlock()
		if stop {
			return
		}
		if time.Since(start) < 5*time.Second {
			s.Log("Virtuelle Kamera: Übergabe beendet, neuer Versuch")
			if backoff < 10*time.Second {
				backoff *= 2
			}
		} else {
			backoff = time.Second
		}
		if !s.sleep(backoff) {
			return
		}
	}
}

func (s *ProcessSink) sleep(d time.Duration) bool {
	end := time.Now().Add(d)
	for time.Now().Before(end) {
		time.Sleep(100 * time.Millisecond)
		s.mu.Lock()
		st := s.stopped
		s.mu.Unlock()
		if st {
			return false
		}
	}
	return true
}

// Stop beendet die Übergabe. Src muss vom Aufrufer geschlossen werden,
// damit ein wartendes WaitNewer zurückkehrt.
func (s *ProcessSink) Stop() {
	s.mu.Lock()
	s.stopped = true
	cmd := s.cmd
	s.mu.Unlock()
	// Normalerweise beendet sich das Übergabeprogramm, sobald Src
	// geschlossen ist (Eingabe zu). Nur falls nicht: hart beenden.
	if cmd != nil && cmd.Process != nil {
		go func() {
			time.Sleep(3 * time.Second)
			cmd.Process.Kill()
		}()
	}
}
