// seltest: prüft die Auswahl- und Fallback-Logik mit simulierten ffmpeg-Versionen.
package main

import (
	"fmt"
	"os"

	"hdcam/core"
)

func main() {
	latest := core.FFVersion{Label: "9.0.2", Path: os.Args[1]}
	old := core.FFVersion{Label: "7.1.1", Path: os.Args[2]}
	log := func(s string) { fmt.Println("   log:", s) }
	for _, c := range []struct {
		name string
		enc  string
		nv   bool
	}{{"Auto, NVIDIA", "", true}, {"NVENC fest", "h264_nvenc", true}, {"QSV fest", "h264_qsv", false}, {"Auto ohne NVIDIA", "", false}} {
		fmt.Println("==", c.name)
		sel, err := core.SelectEncoder(latest, old, c.enc, c.nv, nil, 1280, 720, 30, log)
		fmt.Printf("   gewählt: %v, Fallback: %v, Hinweise: %q, Fehler: %v\n", sel.Chosen, sel.Fallback, sel.Notes, err)
	}
}
