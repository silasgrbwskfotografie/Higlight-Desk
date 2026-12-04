// simtest simuliert Sender und Empfänger unter Linux. Statt OBS liefert
// ffmpeg ein Testbild, das jede Sekunde zwischen Muster und Weiß wechselt.
// Gemessen wird die Zeit vom fertigen Bild im Sender bis zum dekodierten
// Bild im Empfänger.
package main

import (
	"flag"
	"fmt"
	"os"
	"sort"
	"sync"
	"time"

	"hdcam/core"
)

func white(f *core.Frame, bpp int) bool {
	// Mittelwert einiger Pixel in der Bildmitte
	sum, n := 0, 0
	for y := f.Height / 4; y < f.Height*3/4; y += f.Height / 8 {
		for x := f.Width / 4; x < f.Width*3/4; x += f.Width / 8 {
			sum += int(f.Data[(y*f.Width+x)*bpp])
			n++
		}
	}
	return sum/n > 200
}

func main() {
	w := flag.Int("w", 1280, "")
	h := flag.Int("h", 720, "")
	fps := flag.Int("fps", 30, "")
	dur := flag.Duration("d", 20*time.Second, "")
	disc := flag.Bool("disc", true, "Discovery testen")
	ffp := flag.String("ffmpeg", "ffmpeg", "")
	norecv := flag.Bool("norecv", false, "nur Sender")
	flag.Parse()
	core.FFmpegPath = *ffp

	logf := func(p string) func(string) {
		return func(s string) { fmt.Fprintf(os.Stderr, "%s %s %s\n", time.Now().Format("15:04:05.000"), p, s) }
	}
	src := fmt.Sprintf("testsrc2=s=%dx%d:r=%d,drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(mod(t\\,2)\\,1)'", *w, *h, *fps)
	s, err := core.StartSender(core.SenderConfig{
		Input: []string{"-re", "-f", "lavfi", "-i", src},
		Width: *w, Height: *h, FPS: *fps, Encoder: "libx264", Name: "simsender",
		LocalCam: true, CamPath: "./fakecam.sh", Preview: true, PvW: 320, PvH: 180,
		Log: logf("[S]"),
	})
	if err != nil {
		panic(err)
	}

	var d *core.Discovery
	if *disc && !*norecv {
		d, err = core.StartDiscovery()
		if err != nil {
			panic(err)
		}
	}
	target := func() (string, bool) {
		if d == nil {
			return "127.0.0.1", true
		}
		l := d.List()
		if len(l) == 0 {
			return "", false
		}
		return l[0].IP, true
	}
	if *norecv {
		for t0 := time.Now(); time.Since(t0) < *dur; time.Sleep(2 * time.Second) {
			st := s.Status()
			fmt.Println("Sender:", st.Message, st.Clients, int(st.KbitRate), "kbit/s")
		}
		s.Stop()
		return
	}
	r := core.StartReceiver(core.ReceiverConfig{Target: target, Log: logf("[E]"), LocalCam: true, CamPath: "./fakecam.sh"})

	var mu sync.Mutex
	var sOn, rOn []time.Time
	watch := func(lf *core.LatestFrame, bpp int, out *[]time.Time) {
		var seq uint64
		was := false
		for {
			f := lf.WaitNewer(seq)
			if f == nil {
				return
			}
			seq = f.Seq
			isW := white(f, bpp)
			if isW && !was {
				mu.Lock()
				*out = append(*out, f.At)
				mu.Unlock()
			}
			was = isW
		}
	}
	go watch(s.CamFrames, 2, &sOn)
	go watch(r.Frames, 4, &rOn)

	end := time.Now().Add(*dur)
	for time.Now().Before(end) {
		time.Sleep(2 * time.Second)
		ss, rs := s.Status(), r.Status()
		fmt.Printf("Sender: %s, Empfänger=%v, %.0f kbit/s, Vorschau %.1f fps, Kamera=%v | Empfänger: %s %s, %.0f kbit/s, %.1f fps, Kamera=%v\n",
			ss.Message, ss.Clients, ss.KbitRate, ss.FPS, ss.CamOK, rs.State, rs.Info, rs.KbitRate, rs.FPS, rs.CamOK)
	}
	r.Stop()
	s.Stop()

	mu.Lock()
	defer mu.Unlock()
	var lat []float64
	for _, rt := range rOn {
		// passenden Sender-Zeitpunkt suchen: letzter davor
		var best time.Time
		for _, st := range sOn {
			if st.Before(rt) {
				best = st
			}
		}
		if !best.IsZero() && rt.Sub(best) < time.Second {
			lat = append(lat, float64(rt.Sub(best).Milliseconds()))
		}
	}
	sort.Float64s(lat)
	if len(lat) == 0 {
		fmt.Println("ERGEBNIS: keine Messwerte")
		os.Exit(1)
	}
	sum := 0.0
	for _, v := range lat {
		sum += v
	}
	fmt.Printf("ERGEBNIS: %d Messungen, Verzögerung Sender->Empfänger: min %.0f ms, Median %.0f ms, max %.0f ms, Mittel %.0f ms\n",
		len(lat), lat[0], lat[len(lat)/2], lat[len(lat)-1], sum/float64(len(lat)))
}
