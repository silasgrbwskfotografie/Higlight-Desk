package core

import (
	"io"
	"sync"
	"time"
)

// Frame ist ein Einzelbild im Format BGRX (4 Byte pro Pixel) oder YUY2.
type Frame struct {
	Data   []byte
	Width  int
	Height int
	Seq    uint64
	At     time.Time
}

// LatestFrame hält immer nur das neueste Bild. Langsame Abnehmer (Anzeige,
// virtuelle Kamera) überspringen Bilder, statt Verzögerung aufzubauen.
type LatestFrame struct {
	mu   sync.Mutex
	cond *sync.Cond
	cur  *Frame
	seq  uint64
	done bool
}

func NewLatestFrame() *LatestFrame {
	l := &LatestFrame{}
	l.cond = sync.NewCond(&l.mu)
	return l
}

func (l *LatestFrame) Put(f *Frame) {
	l.mu.Lock()
	l.seq++
	f.Seq = l.seq
	l.cur = f
	l.mu.Unlock()
	l.cond.Broadcast()
}

// Get liefert das aktuelle Bild ohne zu warten (oder nil).
func (l *LatestFrame) Get() *Frame {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.cur
}

// WaitNewer wartet auf ein Bild mit höherer Nummer als after.
// Liefert nil, wenn Close aufgerufen wurde.
func (l *LatestFrame) WaitNewer(after uint64) *Frame {
	l.mu.Lock()
	defer l.mu.Unlock()
	for !l.done && (l.cur == nil || l.cur.Seq <= after) {
		l.cond.Wait()
	}
	if l.done {
		return nil
	}
	return l.cur
}

func (l *LatestFrame) Close() {
	l.mu.Lock()
	l.done = true
	l.mu.Unlock()
	l.cond.Broadcast()
}

// ReadFrames liest feste Bildgrößen aus r und legt sie in dst ab.
// Es werden zwei Puffer abwechselnd benutzt, die Abnehmer bekommen jeweils
// eine eigene Kopie nur dann, wenn sie sie brauchen (siehe Frame.Clone).
func ReadFrames(r io.Reader, w, h, bpp int, dst *LatestFrame, onFrame func()) error {
	size := w * h * bpp
	for {
		buf := make([]byte, size)
		if _, err := io.ReadFull(r, buf); err != nil {
			return err
		}
		dst.Put(&Frame{Data: buf, Width: w, Height: h, At: time.Now()})
		if onFrame != nil {
			onFrame()
		}
	}
}

// RateCounter zählt Ereignisse pro Sekunde (Bilder, Bytes).
type RateCounter struct {
	mu    sync.Mutex
	count int64
	last  time.Time
	rate  float64
}

func (r *RateCounter) Add(n int64) {
	r.mu.Lock()
	r.count += n
	r.mu.Unlock()
}

// Rate liefert den Wert pro Sekunde seit dem letzten Aufruf.
func (r *RateCounter) Rate() float64 {
	r.mu.Lock()
	defer r.mu.Unlock()
	now := time.Now()
	if r.last.IsZero() {
		r.last = now
		r.count = 0
		return 0
	}
	d := now.Sub(r.last).Seconds()
	if d >= 0.5 {
		r.rate = float64(r.count) / d
		r.count = 0
		r.last = now
	}
	return r.rate
}
