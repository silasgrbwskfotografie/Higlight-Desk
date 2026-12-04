package core

import (
	"strings"
)

// ErrKind ordnet einen ffmpeg-Fehler grob ein, damit das Programm weiß,
// ob ein Wechsel von Encoder oder ffmpeg-Version helfen kann.
type ErrKind int

const (
	ErrOther   ErrKind = iota
	ErrEncoder         // Encoder startet nicht (Treiber, Hardware, Version)
	ErrNvencAPI        // NVIDIA-Treiber zu alt für diese ffmpeg-Version
	ErrSource          // Quelle (z. B. OBS Virtual Camera) fehlt oder ist belegt
)

var meaningfulKeys = []string{"Error", "does not support", "not found", "Invalid"}

// MeaningfulLine liefert die erste aussagekräftige ffmpeg-Zeile
// (enthält "Error", "does not support", "not found" oder "Invalid").
// Gibt es keine, wird die letzte Zeile genommen.
func MeaningfulLine(lines []string) string {
	for _, l := range lines {
		for _, k := range meaningfulKeys {
			if strings.Contains(l, k) {
				return strings.TrimSpace(l)
			}
		}
	}
	for i := len(lines) - 1; i >= 0; i-- {
		if t := strings.TrimSpace(lines[i]); t != "" {
			return t
		}
	}
	return ""
}

// Classify sucht in allen Zeilen nach bekannten Ursachen.
func Classify(lines []string) ErrKind {
	all := strings.ToLower(strings.Join(lines, "\n"))
	switch {
	case strings.Contains(all, "required nvenc api version") ||
		strings.Contains(all, "minimum required nvidia driver") ||
		strings.Contains(all, "driver does not support the required nvenc api"):
		return ErrNvencAPI
	case strings.Contains(all, "could not find video device") ||
		strings.Contains(all, "could not run graph") ||
		strings.Contains(all, "could not set video options") ||
		(strings.Contains(all, "dshow") && strings.Contains(all, "i/o error")) ||
		strings.Contains(all, "error opening input"):
		return ErrSource
	case strings.Contains(all, "nvenc") || strings.Contains(all, "qsv") || strings.Contains(all, "mfx") ||
		strings.Contains(all, "amf") || strings.Contains(all, "error while opening encoder") ||
		strings.Contains(all, "unknown encoder") || strings.Contains(all, "no capable devices") ||
		strings.Contains(all, "error initializing output stream") || strings.Contains(all, "no device available"):
		return ErrEncoder
	}
	return ErrOther
}

// Explain übersetzt einen ffmpeg-Fehler in einen verständlichen Satz.
// device ist der Name der Quelle (für die Meldung "nicht gefunden").
func Explain(lines []string, device string) string {
	kind := Classify(lines)
	line := MeaningfulLine(lines)
	low := strings.ToLower(strings.Join(lines, "\n"))
	switch kind {
	case ErrNvencAPI:
		return "NVIDIA-Treiber zu alt für NVENC mit dieser ffmpeg-Version. Bitte ffmpeg 7.1.1 oder den CPU-Encoder wählen."
	case ErrSource:
		if device == "" {
			device = "Die Quelle"
		}
		if strings.Contains(low, "could not run graph") {
			return device + " ist belegt oder liefert kein Bild."
		}
		return device + " nicht gefunden. Ist die virtuelle Kamera in OBS gestartet?"
	case ErrEncoder:
		switch {
		case strings.Contains(low, "no capable devices") || strings.Contains(low, "no nvenc capable"):
			return "Keine NVENC-fähige NVIDIA-Karte gefunden. Bitte den CPU-Encoder wählen."
		case strings.Contains(low, "unknown encoder"):
			return "Dieser Encoder ist in der gewählten ffmpeg-Version nicht vorhanden."
		case strings.Contains(low, "mfx") || strings.Contains(low, "qsv"):
			return "Intel QuickSync ist auf diesem PC nicht verfügbar. Bitte einen anderen Encoder wählen."
		case strings.Contains(low, "amf"):
			return "AMD AMF ist auf diesem PC nicht verfügbar. Bitte einen anderen Encoder wählen."
		}
		return "Encoder startet nicht (" + line + ")."
	}
	if line == "" {
		return "ffmpeg wurde unerwartet beendet."
	}
	return line
}
