package main

import (
	"fmt"
	"os"
	"time"

	"hdcam/core"
)

func main() {
	core.FFmpegPath = os.Args[1]
	for _, e := range core.Encoders {
		t := time.Now()
		err := core.TestEncoder(e.ID, 1280, 720, 30)
		fmt.Printf("%-11s %-6v %v\n", e.ID, time.Since(t).Round(time.Millisecond), err)
	}
	t := time.Now()
	fmt.Println("Auto:", core.DetectEncoder(1280, 720, 30), time.Since(t).Round(time.Millisecond))
	d, err := core.ListDShowVideo()
	fmt.Printf("dshow: %q %v\n", d, err)
}
