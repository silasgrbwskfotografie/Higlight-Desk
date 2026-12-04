package core

import "strings"

// FFVersion ist eine mitgelieferte ffmpeg.exe.
type FFVersion struct {
	Label string // "7.1.1" oder z. B. "9.0.2"
	Path  string
}

// Selection ist das Ergebnis der Prüfung vor dem Start.
type Selection struct {
	Chosen   Candidate
	Fallback *Candidate // einmaliger Ersatz (CPU-Encoder), falls der echte Start scheitert
	Notes    []string   // verständliche Hinweise (z. B. Wechsel der ffmpeg-Version)
}

// SelectEncoder testet kurz den gewünschten Encoder und wählt bei Bedarf
// automatisch die andere ffmpeg-Version (nur NVENC) oder den CPU-Encoder.
//
//	primary:   gewählte ffmpeg-Version
//	other:     die zweite mitgelieferte Version (für NVENC-Fallback)
//	encPref:   gewünschter Encoder, "" = automatisch
//	preferred: zuletzt erfolgreiche Kombination (nur bei automatisch), wird zuerst getestet
func SelectEncoder(primary, other FFVersion, encPref string, hasNvidia bool, preferred *Candidate,
	w, h, fps int, log func(string)) (Selection, error) {
	if log == nil {
		log = func(string) {}
	}
	var sel Selection
	test := func(v FFVersion, enc string) ([]string, bool) {
		lines, err := TestEncoder(v.Path, enc, w, h, fps)
		if err != nil {
			log("Test " + EncoderLabel(enc) + " mit ffmpeg " + v.Label + ": fehlgeschlagen: " + MeaningfulLine(lines))
			return lines, false
		}
		log("Test " + EncoderLabel(enc) + " mit ffmpeg " + v.Label + ": ok")
		return nil, true
	}
	finish := func(c Candidate) (Selection, error) {
		sel.Chosen = c
		if c.Encoder != "libx264" {
			sel.Fallback = &Candidate{FFmpeg: primary.Path, FFLabel: primary.Label, Encoder: "libx264"}
		}
		return sel, nil
	}

	if encPref == "" && preferred != nil && preferred.FFmpeg != "" {
		v := FFVersion{Label: preferred.FFLabel, Path: preferred.FFmpeg}
		if _, ok := test(v, preferred.Encoder); ok {
			return finish(*preferred)
		}
	}

	var encs []string
	if encPref != "" {
		encs = []string{encPref}
	} else {
		if hasNvidia {
			encs = append(encs, "h264_nvenc")
		}
		encs = append(encs, "h264_qsv", "h264_amf")
		if !hasNvidia {
			encs = append(encs, "h264_nvenc")
		}
	}
	var firstFail []string
	for _, enc := range encs {
		if enc == "libx264" {
			break
		}
		versions := []FFVersion{primary}
		if enc == "h264_nvenc" && other.Path != "" && other.Path != primary.Path {
			versions = append(versions, other)
		}
		var prev []string
		for i, v := range versions {
			lines, ok := test(v, enc)
			if ok {
				if i > 0 {
					if Classify(prev) == ErrNvencAPI {
						sel.Notes = append(sel.Notes, "NVIDIA-Treiber zu alt für NVENC mit ffmpeg "+primary.Label+". Es wird ffmpeg "+v.Label+" verwendet.")
					} else {
						sel.Notes = append(sel.Notes, "NVENC läuft nur mit ffmpeg "+v.Label+". Es wird ffmpeg "+v.Label+" verwendet.")
					}
				}
				return finish(Candidate{FFmpeg: v.Path, FFLabel: v.Label, Encoder: enc})
			}
			prev = lines
			if firstFail == nil {
				firstFail = lines
			}
		}
	}
	// CPU-Encoder
	if lines, ok := test(primary, "libx264"); !ok {
		return sel, &selErr{Explain(lines, "")}
	}
	if encPref != "" && encPref != "libx264" {
		sel.Notes = append(sel.Notes, strings.Split(Explain(firstFail, ""), " Bitte")[0]+" Es wird der CPU-Encoder (x264) verwendet.")
	} else if encPref == "" {
		sel.Notes = append(sel.Notes, "Kein Hardware-Encoder verfügbar, es wird der CPU-Encoder (x264) verwendet.")
	}
	return finish(Candidate{FFmpeg: primary.Path, FFLabel: primary.Label, Encoder: "libx264"})
}

type selErr struct{ s string }

func (e *selErr) Error() string { return e.s }
