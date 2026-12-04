package core

import (
	"encoding/json"
	"fmt"
	"net"
	"sort"
	"sync"
	"time"
)

// Beacon wird vom Sender jede Sekunde per UDP-Broadcast verschickt.
type Beacon struct {
	App    string `json:"app"`
	Name   string `json:"name"`
	Port   int    `json:"port"`
	Width  int    `json:"w"`
	Height int    `json:"h"`
	FPS    int    `json:"fps"`
}

// FoundSender ist ein im Netz gefundener Sender.
type FoundSender struct {
	Beacon
	IP   string
	Seen time.Time
}

func (f FoundSender) Label() string {
	return fmt.Sprintf("%s (%s) %dx%d@%d", f.Name, f.IP, f.Width, f.Height, f.FPS)
}

// Announce schickt Beacons, bis stop geschlossen wird.
func Announce(b Beacon, stop <-chan struct{}) {
	b.App = "hdcam"
	data, _ := json.Marshal(b)
	conn, err := net.ListenUDP("udp4", &net.UDPAddr{})
	if err != nil {
		return
	}
	defer conn.Close()
	t := time.NewTicker(time.Second)
	defer t.Stop()
	for {
		for _, dst := range broadcastAddrs() {
			conn.WriteToUDP(data, &net.UDPAddr{IP: dst, Port: DiscoveryPort})
		}
		select {
		case <-stop:
			return
		case <-t.C:
		}
	}
}

func broadcastAddrs() []net.IP {
	out := []net.IP{net.IPv4bcast}
	ifs, _ := net.Interfaces()
	for _, i := range ifs {
		if i.Flags&net.FlagUp == 0 || i.Flags&net.FlagLoopback != 0 || i.Flags&net.FlagBroadcast == 0 {
			continue
		}
		addrs, _ := i.Addrs()
		for _, a := range addrs {
			n, ok := a.(*net.IPNet)
			if !ok || n.IP.To4() == nil {
				continue
			}
			ip := n.IP.To4()
			m := n.Mask
			if len(m) == 16 {
				m = m[12:]
			}
			bc := make(net.IP, 4)
			for k := 0; k < 4; k++ {
				bc[k] = ip[k] | ^m[k]
			}
			out = append(out, bc)
		}
	}
	return out
}

// Discovery sammelt gefundene Sender.
type Discovery struct {
	mu    sync.Mutex
	found map[string]FoundSender
	conn  *net.UDPConn
}

func StartDiscovery() (*Discovery, error) {
	conn, err := net.ListenUDP("udp4", &net.UDPAddr{Port: DiscoveryPort})
	if err != nil {
		return nil, err
	}
	d := &Discovery{found: map[string]FoundSender{}, conn: conn}
	go func() {
		buf := make([]byte, 2048)
		for {
			n, from, err := conn.ReadFromUDP(buf)
			if err != nil {
				return
			}
			var b Beacon
			if json.Unmarshal(buf[:n], &b) != nil || b.App != "hdcam" {
				continue
			}
			ip := from.IP.String()
			d.mu.Lock()
			d.found[ip] = FoundSender{Beacon: b, IP: ip, Seen: time.Now()}
			d.mu.Unlock()
		}
	}()
	return d, nil
}

// List liefert alle Sender, die in den letzten 4 Sekunden gesehen wurden.
func (d *Discovery) List() []FoundSender {
	d.mu.Lock()
	defer d.mu.Unlock()
	var out []FoundSender
	for k, f := range d.found {
		if time.Since(f.Seen) > 4*time.Second {
			delete(d.found, k)
			continue
		}
		out = append(out, f)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].IP < out[j].IP })
	return out
}

func (d *Discovery) Close() { d.conn.Close() }
