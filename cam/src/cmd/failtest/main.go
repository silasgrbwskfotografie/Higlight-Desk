// failtest: echter Senderstart scheitert -> einmal Fallback; Quelle fehlt -> Stopp.
package main

import (
	"fmt"
	"time"

	"hdcam/core"
)

func run(name string, input []string, enc string, ff string) {
	fmt.Println("==", name)
	s, err := core.StartSender(core.SenderConfig{
		FFmpeg: ff, FFLabel: "9.0.2", Device: "OBS Virtual Camera",
		Fallback: &core.Candidate{FFmpeg: "ffmpeg", FFLabel: "7.1.1(sim)", Encoder: "libx264"},
		Input: input, Width: 1280, Height: 720, FPS: 30, Encoder: enc, Name: "t",
		Preview: true, PvW: 320, PvH: 180, Log: func(s string) {
			if len(s) < 200 && (len(s) < 7 || s[:7] != "ffmpeg:") {
				fmt.Println("   log:", s)
			}
		},
	})
	if err != nil {
		fmt.Println("   err", err)
		return
	}
	for i := 0; i < 8; i++ {
		time.Sleep(time.Second)
		st := s.Status()
		fmt.Printf("   %ds: running=%v failed=%v live=%v aktiv=%q msg=%q\n", i+1, st.Running, st.Failed, st.Live, st.Active, st.Message)
		if st.Failed {
			break
		}
	}
	s.Stop()
	time.Sleep(500 * time.Millisecond)
}

func main() {
	lav := []string{"-re", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30"}
	run("NVENC scheitert beim echten Start", lav, "h264_nvenc", "cmd/seltest/ff902.sh")
	run("Quelle fehlt", []string{"-f", "lavfi", "-i", "nonexistent_source_xyz"}, "libx264", "ffmpeg")
}
