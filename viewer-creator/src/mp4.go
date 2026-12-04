package main

// Liest Codec, Länge und Bildrate direkt aus der MP4 Datei (ohne ffprobe).

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"os"
)

type MP4Info struct {
	VCodec, ACodec string
	Duration, FPS  float64
}

type box struct {
	typ        string
	start, end int64 // Inhalt (ohne Kopf)
}

func readBoxes(r io.ReaderAt, start, end int64) ([]box, error) {
	var out []box
	h := make([]byte, 16)
	for p := start; p+8 <= end; {
		if _, err := r.ReadAt(h[:8], p); err != nil {
			return out, err
		}
		size := int64(binary.BigEndian.Uint32(h[:4]))
		typ := string(h[4:8])
		hdr := int64(8)
		switch size {
		case 1:
			if _, err := r.ReadAt(h[8:16], p+8); err != nil {
				return out, err
			}
			size = int64(binary.BigEndian.Uint64(h[8:16]))
			hdr = 16
		case 0:
			size = end - p
		}
		if size < hdr || p+size > end {
			return out, fmt.Errorf("Box %q kaputt", typ)
		}
		out = append(out, box{typ, p + hdr, p + size})
		p += size
	}
	return out, nil
}

func find(bs []box, typ string) *box {
	for i := range bs {
		if bs[i].typ == typ {
			return &bs[i]
		}
	}
	return nil
}

func child(r io.ReaderAt, b *box, path ...string) *box {
	for _, t := range path {
		if b == nil {
			return nil
		}
		bs, _ := readBoxes(r, b.start, b.end)
		b = find(bs, t)
	}
	return b
}

func readAt(r io.ReaderAt, b *box, off, n int64) []byte {
	if b == nil || b.start+off+n > b.end {
		return nil
	}
	buf := make([]byte, n)
	if _, err := r.ReadAt(buf, b.start+off); err != nil {
		return nil
	}
	return buf
}

func codecName(fourcc string, objType byte) string {
	switch fourcc {
	case "avc1", "avc3":
		return "H.264"
	case "hvc1", "hev1":
		return "HEVC"
	case "av01":
		return "AV1"
	case "vp09":
		return "VP9"
	case "mp4v":
		return "MPEG-4"
	case "mp4a":
		switch objType {
		case 0x40, 0x66, 0x67, 0x68, 0:
			return "AAC"
		case 0x69, 0x6B:
			return "MP3"
		}
		return "mp4a"
	case "ac-3":
		return "AC-3"
	case "ec-3":
		return "E-AC-3"
	case "Opus":
		return "Opus"
	case "lpcm", "sowt", "twos":
		return "PCM"
	}
	return fourcc
}

// esdsObjType sucht im esds die Kennung des Audioformats (0x40 = AAC).
func esdsObjType(b []byte) byte {
	k := bytes.Index(b, []byte("esds"))
	if k < 0 {
		return 0
	}
	b = b[k+8:] // nach Version/Flags, dann ES_Descriptor (0x03)
	for i := 1; i+2 < len(b); i++ {
		if b[i] == 0x04 { // DecoderConfigDescriptor
			j := i + 1
			for j < len(b) && b[j]&0x80 != 0 {
				j++
			}
			if j+1 < len(b) {
				return b[j+1]
			}
		}
	}
	return 0
}

func analyzeMP4(path string) (*MP4Info, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return nil, err
	}
	top, _ := readBoxes(f, 0, st.Size())
	if find(top, "ftyp") == nil {
		return nil, fmt.Errorf("Keine gültige MP4 Datei")
	}
	moov := find(top, "moov")
	if moov == nil {
		return nil, fmt.Errorf("Keine gültige MP4 Datei (moov fehlt, Aufnahme evtl. nicht fertig geschrieben)")
	}
	info := &MP4Info{}
	if mvhd := child(f, moov, "mvhd"); mvhd != nil {
		info.Duration = mdDuration(f, mvhd)
	}
	traks, _ := readBoxes(f, moov.start, moov.end)
	for i := range traks {
		if traks[i].typ != "trak" {
			continue
		}
		parseTrak(f, &traks[i], info)
	}
	if info.VCodec == "" {
		return nil, fmt.Errorf("Keine Videospur in der Datei")
	}
	return info, nil
}

// mdDuration liest timescale/duration aus mvhd oder mdhd (Version 0 und 1).
func mdDuration(r io.ReaderAt, b *box) float64 {
	v := readAt(r, b, 0, 1)
	if v == nil {
		return 0
	}
	if v[0] == 1 {
		d := readAt(r, b, 20, 12)
		if d == nil {
			return 0
		}
		ts := binary.BigEndian.Uint32(d[:4])
		if ts == 0 {
			return 0
		}
		return float64(binary.BigEndian.Uint64(d[4:12])) / float64(ts)
	}
	d := readAt(r, b, 12, 8)
	if d == nil {
		return 0
	}
	ts := binary.BigEndian.Uint32(d[:4])
	if ts == 0 {
		return 0
	}
	return float64(binary.BigEndian.Uint32(d[4:8])) / float64(ts)
}

func parseTrak(r io.ReaderAt, trak *box, info *MP4Info) {
	mdia := child(r, trak, "mdia")
	hdlr := readAt(r, child(r, mdia, "hdlr"), 8, 4)
	if hdlr == nil {
		return
	}
	kind := string(hdlr)
	stbl := child(r, mdia, "minf", "stbl")
	stsd := child(r, stbl, "stsd")
	head := readAt(r, stsd, 8, 8) // erster Eintrag: Größe + fourcc
	if head == nil {
		return
	}
	fourcc := string(head[4:8])
	switch kind {
	case "vide":
		if info.VCodec != "" {
			return
		}
		info.VCodec = codecName(fourcc, 0)
		mdhd := child(r, mdia, "mdhd")
		dur := mdDuration(r, mdhd)
		if dur > info.Duration {
			info.Duration = dur
		}
		if stts := child(r, stbl, "stts"); stts != nil && dur > 0 {
			if n := readAt(r, stts, 4, 4); n != nil {
				var samples uint64
				cnt := int64(binary.BigEndian.Uint32(n))
				for i := int64(0); i < cnt && i < 1<<20; i++ {
					e := readAt(r, stts, 8+i*8, 4)
					if e == nil {
						break
					}
					samples += uint64(binary.BigEndian.Uint32(e))
				}
				info.FPS = float64(int(float64(samples)/dur*100+0.5)) / 100
			}
		}
	case "soun":
		if info.ACodec != "" {
			return
		}
		var obj byte
		if fourcc == "mp4a" {
			entrySize := int64(binary.BigEndian.Uint32(head[:4]))
			obj = esdsObjType(readAt(r, stsd, 8+36, entrySize-36))
		}
		info.ACodec = codecName(fourcc, obj)
	}
}
