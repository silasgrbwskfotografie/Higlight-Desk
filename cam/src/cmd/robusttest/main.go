// robusttest: WLAN-Aussetzer (Proxy hält 3 s an) und Sender-Neustart.
package main

import (
	"fmt"
	"io"
	"net"
	"os"
	"sync/atomic"
	"time"

	"hdcam/core"
)

var paused atomic.Bool

func proxy(listen, target string) {
	ln, _ := net.Listen("tcp", listen)
	for {
		c, err := ln.Accept()
		if err != nil {
			return
		}
		go func() {
			t, err := net.Dial("tcp", target)
			if err != nil {
				c.Close()
				return
			}
			go io.Copy(t, c)
			buf := make([]byte, 16*1024)
			for {
				for paused.Load() {
					time.Sleep(10 * time.Millisecond)
				}
				n, err := t.Read(buf)
				if n > 0 {
					if _, e := c.Write(buf[:n]); e != nil {
						break
					}
				}
				if err != nil {
					break
				}
			}
			c.Close()
			t.Close()
		}()
	}
}

func main() {
	logf := func(p string) func(string) {
		return func(s string) { fmt.Printf("%s %s %s\n", time.Now().Format("15:04:05.000"), p, s) }
	}
	mk := func() *core.Sender {
		s, err := core.StartSender(core.SenderConfig{
			Input: []string{"-re", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30"},
			Width: 1280, Height: 720, FPS: 30, Encoder: "libx264", Name: "sim",
			Preview: true, PvW: 320, PvH: 180, Log: logf("[S]"),
		})
		if err != nil {
			panic(err)
		}
		return s
	}
	s := mk()
	go proxy("127.0.0.1:9720", "127.0.0.1:9710")
	r := core.StartReceiver(core.ReceiverConfig{Target: func() (string, bool) { return "127.0.0.1:9720", true }, Log: logf("[E]")})
	status := func(tag string) {
		st := r.Status()
		fmt.Printf("== %s: %s | %s | %.1f fps | Bildalter %v\n", tag, st.State, st.Message, st.FPS, st.Age.Round(time.Millisecond))
	}
	time.Sleep(6 * time.Second)
	status("normal")
	fmt.Println("== WLAN-Aussetzer 3 s")
	paused.Store(true)
	time.Sleep(3 * time.Second)
	status("während Aussetzer")
	paused.Store(false)
	time.Sleep(4 * time.Second)
	status("nach Aussetzer")
	fmt.Println("== Sender-Neustart")
	s.Stop()
	time.Sleep(2 * time.Second)
	status("Sender aus")
	s = mk()
	time.Sleep(8 * time.Second)
	status("nach Neustart")
	r.Stop()
	s.Stop()
	os.Exit(0)
}
