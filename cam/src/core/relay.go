package core

import (
	"fmt"
	"net"
	"sort"
	"sync"
	"time"
)

// Relay verteilt den MPEG-TS-Strom an alle verbundenen Empfänger.
// Hängt ein Empfänger zu weit hinterher, wird er getrennt und verbindet sich
// neu. So wächst die Verzögerung nie unbegrenzt.
type Relay struct {
	ln       net.Listener
	info     StreamInfo
	maxQueue int // Bytes, die pro Empfänger höchstens warten dürfen
	log      func(string)

	mu      sync.Mutex
	clients map[*relayClient]struct{}
	closed  bool
}

type relayClient struct {
	conn   net.Conn
	ch     chan []byte
	mu     sync.Mutex
	queued int
	addr   string
	once   sync.Once
}

func NewRelay(port int, info StreamInfo, bitrate int, log func(string)) (*Relay, error) {
	ln, err := net.Listen("tcp", fmt.Sprintf(":%d", port))
	if err != nil {
		return nil, fmt.Errorf("Port %d ist belegt (läuft der Sender schon?): %w", port, err)
	}
	maxQ := bitrate / 16 // ca. 0,5 Sekunden Video
	if maxQ < 192*1024 {
		maxQ = 192 * 1024
	}
	r := &Relay{ln: ln, info: info, maxQueue: maxQ, log: log, clients: map[*relayClient]struct{}{}}
	go r.acceptLoop()
	return r, nil
}

func (r *Relay) acceptLoop() {
	for {
		c, err := r.ln.Accept()
		if err != nil {
			return
		}
		if tc, ok := c.(*net.TCPConn); ok {
			tc.SetNoDelay(true)
			tc.SetWriteBuffer(128 * 1024) // kleiner Puffer = wenig Verzögerung
		}
		if err := WriteHeader(c, r.info); err != nil {
			c.Close()
			continue
		}
		cl := &relayClient{conn: c, ch: make(chan []byte, 4096), addr: hostOnly(c.RemoteAddr().String())}
		r.mu.Lock()
		if r.closed {
			r.mu.Unlock()
			c.Close()
			return
		}
		r.clients[cl] = struct{}{}
		r.mu.Unlock()
		r.log(fmt.Sprintf("Empfänger verbunden: %s", cl.addr))
		go r.writeLoop(cl)
		go func() { // erkennt, wenn der Empfänger die Verbindung schließt
			b := make([]byte, 64)
			for {
				if _, err := c.Read(b); err != nil {
					r.drop(cl, "")
					return
				}
			}
		}()
	}
}

func (r *Relay) writeLoop(cl *relayClient) {
	for b := range cl.ch {
		cl.conn.SetWriteDeadline(time.Now().Add(3 * time.Second))
		if _, err := cl.conn.Write(b); err != nil {
			r.drop(cl, "Schreibfehler")
			return
		}
		cl.mu.Lock()
		cl.queued -= len(b)
		cl.mu.Unlock()
	}
}

func (r *Relay) drop(cl *relayClient, why string) {
	cl.once.Do(func() {
		r.mu.Lock()
		delete(r.clients, cl)
		r.mu.Unlock()
		cl.conn.Close()
		close(cl.ch)
		msg := "Empfänger getrennt: " + cl.addr
		if why != "" {
			msg += " (" + why + ")"
		}
		r.log(msg)
	})
}

// Write verteilt ein Stück des Stroms an alle Empfänger.
func (r *Relay) Write(p []byte) {
	b := make([]byte, len(p))
	copy(b, p)
	r.mu.Lock()
	list := make([]*relayClient, 0, len(r.clients))
	for c := range r.clients {
		list = append(list, c)
	}
	r.mu.Unlock()
	for _, cl := range list {
		cl.mu.Lock()
		over := cl.queued+len(b) > r.maxQueue
		if !over {
			cl.queued += len(b)
		}
		cl.mu.Unlock()
		if over {
			r.drop(cl, "zu langsam, verbindet neu")
			continue
		}
		func() {
			defer func() { recover() }() // Kanal kann gerade geschlossen werden
			select {
			case cl.ch <- b:
			default:
				r.drop(cl, "Puffer voll")
			}
		}()
	}
}

// Clients liefert die IP-Adressen der verbundenen Empfänger.
func (r *Relay) Clients() []string {
	r.mu.Lock()
	defer r.mu.Unlock()
	var out []string
	for c := range r.clients {
		out = append(out, c.addr)
	}
	sort.Strings(out)
	return out
}

func (r *Relay) Close() {
	r.mu.Lock()
	r.closed = true
	list := make([]*relayClient, 0, len(r.clients))
	for c := range r.clients {
		list = append(list, c)
	}
	r.mu.Unlock()
	r.ln.Close()
	for _, c := range list {
		r.drop(c, "")
	}
}

func hostOnly(a string) string {
	h, _, err := net.SplitHostPort(a)
	if err != nil {
		return a
	}
	return h
}
