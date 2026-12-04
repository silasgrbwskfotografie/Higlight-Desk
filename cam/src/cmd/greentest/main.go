// greentest: Quelle liefert mit Standardformat grünes Bild, mit YUY2 ein richtiges.
package main

import (
	"fmt"
	"time"

	"hdcam/core"
)

func main() {
	core.FFmpegPath = "ffmpeg"
	s, err := core.StartSender(core.SenderConfig{
		FFmpeg: "ffmpeg", FFLabel: "sim", Device: "OBS Virtual Camera",
		PixFmts: []string{"", "yuyv422", "nv12"},
		InputFor: func(p string) []string {
			src := "testsrc2=s=1280x720:r=30"
			if p == "" {
				src += ",format=yuv420p,lutyuv=u=0:v=0"
			}
			return []string{"-re", "-f", "lavfi", "-i", src}
		},
		OnPixOK: func(p string) { fmt.Println("   OnPixOK:", core.PixLabel(p)) },
		Width: 1280, Height: 720, FPS: 30, Encoder: "libx264", Name: "t",
		Preview: true, PvW: 480, PvH: 270, Log: func(l string) {
			if len(l) < 160 && (len(l) < 7 || l[:7] != "ffmpeg:") {
				fmt.Println("   log:", l)
			}
		},
	})
	if err != nil {
		panic(err)
	}
	for i := 0; i < 14; i++ {
		time.Sleep(time.Second)
		st := s.Status()
		g := core.IsGreenFrame(s.Preview.Get())
		fmt.Printf("%2ds msg=%q pix=%s grün=%v\n", i+1, st.Message, st.Pix, g)
	}
	s.Stop()
}
