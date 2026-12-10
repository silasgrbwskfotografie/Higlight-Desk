// Package core enthält die plattformunabhängige Logik von Highlight-Desk Cam:
// Netzwerk (Relay, Discovery), ffmpeg-Argumente und Bildpuffer.
package core

import (
	"bufio"
	"fmt"
	"net"
	"strconv"
	"strings"
)

const (
	AppName       = "Highlight-Desk Cam"
	Version       = "1.2.1"
	StreamPort    = 9710 // TCP: Videostrom vom Sender zum Empfänger
	DiscoveryPort = 9711 // UDP: Sender kündigt sich im Netz an
	CamDeviceID   = "HighlightDeskCam"
	CamDeviceName = "Highlight-Desk Cam"
	headerMagic   = "HDCAM1"
)

// StreamInfo beschreibt den laufenden Videostrom.
type StreamInfo struct {
	Width  int
	Height int
	FPS    int
	Name   string
}

func (s StreamInfo) String() string {
	return fmt.Sprintf("%dx%d @ %d fps", s.Width, s.Height, s.FPS)
}

// WriteHeader schickt dem Empfänger direkt nach dem Verbinden eine Zeile mit
// Auflösung und Bildrate.
func WriteHeader(c net.Conn, s StreamInfo) error {
	name := strings.ReplaceAll(s.Name, " ", "_")
	if name == "" {
		name = "sender"
	}
	_, err := fmt.Fprintf(c, "%s %d %d %d %s\n", headerMagic, s.Width, s.Height, s.FPS, name)
	return err
}

// ReadHeader liest die Kopfzeile. Der zurückgegebene Reader enthält den Rest
// des Stroms (MPEG-TS).
func ReadHeader(r *bufio.Reader) (StreamInfo, error) {
	line, err := r.ReadString('\n')
	if err != nil {
		return StreamInfo{}, err
	}
	f := strings.Fields(strings.TrimSpace(line))
	if len(f) < 4 || f[0] != headerMagic {
		return StreamInfo{}, fmt.Errorf("unbekannter Sender (Kopfzeile %q)", strings.TrimSpace(line))
	}
	w, e1 := strconv.Atoi(f[1])
	h, e2 := strconv.Atoi(f[2])
	fps, e3 := strconv.Atoi(f[3])
	if e1 != nil || e2 != nil || e3 != nil || w <= 0 || h <= 0 || w > 4096 || h > 4096 || fps <= 0 || fps > 120 {
		return StreamInfo{}, fmt.Errorf("ungültige Kopfzeile %q", strings.TrimSpace(line))
	}
	name := ""
	if len(f) > 4 {
		name = strings.ReplaceAll(f[4], "_", " ")
	}
	return StreamInfo{Width: w, Height: h, FPS: fps, Name: name}, nil
}

// LocalIPv4 liefert alle IPv4-Adressen dieses Rechners (ohne Loopback).
func LocalIPv4() []string {
	var out []string
	ifs, _ := net.Interfaces()
	for _, i := range ifs {
		if i.Flags&net.FlagUp == 0 || i.Flags&net.FlagLoopback != 0 {
			continue
		}
		addrs, _ := i.Addrs()
		for _, a := range addrs {
			if n, ok := a.(*net.IPNet); ok {
				if ip4 := n.IP.To4(); ip4 != nil && !ip4.IsLinkLocalUnicast() {
					out = append(out, ip4.String())
				}
			}
		}
	}
	return out
}

// Bitrate in Bit/s passend zu Auflösung und Bildrate.
func Bitrate(w, h, fps int) int {
	px := w * h
	base := 4_000_000 // 720p30
	if px > 1280*720 {
		base = 8_000_000 // 1080p30
	}
	if fps > 30 {
		base = base * 3 / 2
	}
	return base
}
