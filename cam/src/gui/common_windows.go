//go:build windows

// Package gui enthält gemeinsame Teile der Windows-Oberflächen.
package gui

import (
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"
	"unsafe"

	"github.com/lxn/walk"
	"github.com/lxn/win"

	"hdcam/core"
)

var labelMax = map[win.HWND]int{}

// SetLabel ändert den Text eines Labels, ohne das ganze Fenster neu
// anzuordnen. walk ordnet bei jedem SetText alles neu an, das ließ Vorschau
// und Einstellungen im Sekundentakt flackern. Nur wenn der Text länger ist
// als je zuvor, wird neu angeordnet, damit er hineinpasst.
// shortcut: misst Zeichen statt Pixel, bei sehr unterschiedlich breiten Zeichen kann das Ende knapp abgeschnitten sein.
func SetLabel(l interface {
	Handle() win.HWND
	SetText(string) error
}, text string) {
	n := len([]rune(text))
	st := win.GetWindow(l.Handle(), win.GW_CHILD)
	if n > labelMax[l.Handle()] || st == 0 {
		labelMax[l.Handle()] = n
		l.SetText(text)
		return
	}
	p, err := syscall.UTF16PtrFromString(text)
	if err != nil {
		return
	}
	// beide setzen: walk vergleicht spätere SetText-Aufrufe mit dem Text des äußeren Fensters
	procSetWindowTextW.Call(uintptr(l.Handle()), uintptr(unsafe.Pointer(p)))
	procSetWindowTextW.Call(uintptr(st), uintptr(unsafe.Pointer(p)))
}

// ---------- Pfade ----------

func ExeDir() string {
	p, err := os.Executable()
	if err != nil {
		return "."
	}
	return filepath.Dir(p)
}

// ---------- ffmpeg-Versionen ----------
// Es werden zwei ffmpeg-Versionen mitgeliefert:
//   ffmpeg\latest\ffmpeg.exe  (neueste, gyan.dev essentials)
//   ffmpeg\7.1.1\ffmpeg.exe   (für ältere NVIDIA-Treiber, z. B. GTX 1060)
// Das Programm nutzt immer diese festen Pfade, nie ffmpeg aus dem PATH.

const (
	FFAuto   = 0
	FF711    = 1
	FFLatest = 2
)

var FFChoiceLabels = []string{"Automatisch", "7.1.1", "Neueste"}

func FFLatestVersion() core.FFVersion {
	dir := filepath.Join(ExeDir(), "ffmpeg", "latest")
	label := "neueste"
	if b, err := os.ReadFile(filepath.Join(dir, "version.txt")); err == nil {
		if t := strings.TrimSpace(string(b)); t != "" {
			label = t
		}
	}
	return core.FFVersion{Label: label, Path: filepath.Join(dir, "ffmpeg.exe")}
}

func FF711Version() core.FFVersion {
	return core.FFVersion{Label: "7.1.1", Path: filepath.Join(ExeDir(), "ffmpeg", "7.1.1", "ffmpeg.exe")}
}

// HardwareInfo enthält das Ergebnis der Prüfung durch das Setup (hardware.ini).
type HardwareInfo struct {
	Found   bool // hardware.ini da, also über das Setup installiert
	GPU     string
	Treiber string
	Auswahl string // "7.1.1" oder "latest"
	HwDec   string // "cuda", "d3d11va" oder "cpu"
}

func (h HardwareInfo) HasNvidia() bool {
	return strings.Contains(strings.ToLower(h.GPU), "nvidia")
}

func LoadHardware() HardwareInfo {
	var h HardwareInfo
	b, err := os.ReadFile(filepath.Join(ExeDir(), "hardware.ini"))
	if err != nil {
		return h
	}
	h.Found = true
	txt := strings.TrimPrefix(string(b), "\ufeff")
	for _, line := range strings.Split(txt, "\n") {
		k, v, ok := strings.Cut(strings.TrimSpace(line), "=")
		if !ok {
			continue
		}
		v = strings.TrimSpace(v)
		switch strings.TrimSpace(k) {
		case "GPU":
			h.GPU = v
		case "Treiber":
			h.Treiber = v
		case "Auswahl":
			h.Auswahl = v
		case "HwDec":
			h.HwDec = v
		}
	}
	return h
}

// PickFFLabel beschreibt, welche Version "Automatisch" nimmt.
func PickFFLabel(hw HardwareInfo) string {
	p, _ := PickFF(FFAuto, hw)
	return p.Label
}

// PickFF liefert die zu nutzende ffmpeg-Version und die andere als Ersatz.
func PickFF(choice int, hw HardwareInfo) (primary, other core.FFVersion) {
	latest, old := FFLatestVersion(), FF711Version()
	useOld := false
	switch choice {
	case FF711:
		useOld = true
	case FFLatest:
		useOld = false
	default:
		useOld = hw.Auswahl == "7.1.1"
	}
	if _, err := os.Stat(latest.Path); err != nil {
		useOld = true
	}
	if useOld {
		return old, latest
	}
	return latest, old
}

// CamManager sucht das Übergabeprogramm der virtuellen Kamera
// (hdcam-vcam-feed.exe). Der Name ist aus Kompatibilität geblieben.
func CamManager() string {
	for _, base := range []string{os.Getenv("ProgramFiles"), `C:\Program Files`} {
		if base == "" {
			continue
		}
		p := filepath.Join(base, "Highlight-Desk Cam", "Kamera", "x64", "hdcam-vcam-feed.exe")
		if _, err := os.Stat(p); err == nil {
			return p
		}
	}
	return ""
}

func containsWord(s, w string) bool {
	for i := 0; i+len(w) <= len(s); i++ {
		if s[i:i+len(w)] == w {
			return true
		}
	}
	return false
}

func DataDir() string {
	d := filepath.Join(os.Getenv("LOCALAPPDATA"), "Highlight-Desk Cam")
	os.MkdirAll(d, 0o755)
	return d
}

// ---------- Einstellungen ----------

func LoadJSON(name string, v any) {
	b, err := os.ReadFile(filepath.Join(DataDir(), name))
	if err == nil {
		json.Unmarshal(b, v)
	}
}

func SaveJSON(name string, v any) {
	b, _ := json.MarshalIndent(v, "", "  ")
	os.WriteFile(filepath.Join(DataDir(), name), b, 0o644)
}

// ---------- Log ----------

type Logger struct {
	mu   sync.Mutex
	f    *os.File
	Path string
}

func NewLogger(name string) *Logger {
	p := filepath.Join(DataDir(), name)
	if st, err := os.Stat(p); err == nil && st.Size() > 5<<20 {
		os.Rename(p, p+".alt")
	}
	f, _ := os.OpenFile(p, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	l := &Logger{f: f, Path: p}
	l.Log(fmt.Sprintf("===== %s %s gestartet =====", core.AppName, core.Version))
	return l
}

func (l *Logger) Log(s string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.f != nil {
		fmt.Fprintf(l.f, "%s %s\r\n", time.Now().Format("2006-01-02 15:04:05.000"), s)
	}
}

func (l *Logger) Open() {
	exec.Command("notepad.exe", l.Path).Start()
}

// ---------- Videoanzeige ----------

var (
	gdi32              = syscall.NewLazyDLL("gdi32.dll")
	user32             = syscall.NewLazyDLL("user32.dll")
	procStretchDIBits  = gdi32.NewProc("StretchDIBits")
	procFillRect       = user32.NewProc("FillRect")
	procSetWindowTextW = user32.NewProc("SetWindowTextW")
)

var (
	procCreateSolidBrush = gdi32.NewProc("CreateSolidBrush")
	darkBrushH           uintptr
	logoMu               sync.Mutex
	logoCache            = map[int]win.HICON{}
)

// darkBrush ist der Hintergrund im Highlight Desk Stil (#0d1310).
func darkBrush() uintptr {
	if darkBrushH == 0 {
		darkBrushH, _, _ = procCreateSolidBrush.Call(uintptr(0x10130d)) // COLORREF = 0x00BBGGRR
	}
	return darkBrushH
}

// logoIcon lädt das Programmsymbol (Highlight Desk Logo) in passender Größe.
func logoIcon(size int) win.HICON {
	logoMu.Lock()
	defer logoMu.Unlock()
	if ic, ok := logoCache[size]; ok {
		return ic
	}
	h := win.LoadImage(win.GetModuleHandle(nil), win.MAKEINTRESOURCE(2), win.IMAGE_ICON, int32(size), int32(size), win.LR_DEFAULTCOLOR)
	logoCache[size] = win.HICON(h)
	return win.HICON(h)
}

type bitmapInfo struct {
	Header win.BITMAPINFOHEADER
	Colors [1]uint32
}

// VideoView zeichnet BGRX-Bilder mit Seitenverhältnis in ein CustomWidget.
type VideoView struct {
	Widget  *walk.CustomWidget
	Src     *core.LatestFrame
	Overlay func() string // Text, wenn kein Bild da ist
	mu      sync.Mutex
	frame   *core.Frame
}

// Paint ist die PaintPixels-Funktion für das CustomWidget.
func (v *VideoView) Paint(c *walk.Canvas, _ walk.Rectangle) error {
	hdc := c.HDC()
	b := v.Widget.ClientBoundsPixels()
	v.mu.Lock()
	f := v.frame
	v.mu.Unlock()
	black := win.GetStockObject(win.BLACK_BRUSH)
	if f == nil {
		r := win.RECT{Left: 0, Top: 0, Right: int32(b.Width), Bottom: int32(b.Height)}
		procFillRect.Call(uintptr(hdc), uintptr(unsafe.Pointer(&r)), uintptr(darkBrush()))
		// Highlight Desk Logo in der Mitte
		size := b.Height / 4
		if size > 128 {
			size = 128
		}
		if size < 32 {
			size = 32
		}
		textY := b.Height / 2
		if ic := logoIcon(size); ic != 0 {
			ly := b.Height/2 - size + 0
			win.DrawIconEx(hdc, int32((b.Width-size)/2), int32(ly), ic, int32(size), int32(size), 0, 0, 0x0003 /*DI_NORMAL*/)
			textY = ly + size + 8
		}
		if v.Overlay != nil {
			if t := v.Overlay(); t != "" {
				font, _ := walk.NewFont("Segoe UI", 12, 0)
				if font != nil {
					defer font.Dispose()
					c.DrawTextPixels(t, font, walk.RGB(200, 210, 204), walk.Rectangle{X: 0, Y: textY, Width: b.Width, Height: 40},
						walk.TextCenter|walk.TextVCenter|walk.TextSingleLine)
				}
			}
		}
		return nil
	}
	// Seitenverhältnis beibehalten
	dw, dh := b.Width, b.Width*f.Height/f.Width
	if dh > b.Height {
		dh = b.Height
		dw = b.Height * f.Width / f.Height
	}
	x, y := (b.Width-dw)/2, (b.Height-dh)/2
	fill := func(l, t, r, bt int) {
		if r > l && bt > t {
			rc := win.RECT{Left: int32(l), Top: int32(t), Right: int32(r), Bottom: int32(bt)}
			procFillRect.Call(uintptr(hdc), uintptr(unsafe.Pointer(&rc)), uintptr(black))
		}
	}
	fill(0, 0, b.Width, y)
	fill(0, y+dh, b.Width, b.Height)
	fill(0, y, x, y+dh)
	fill(x+dw, y, b.Width, y+dh)

	bi := bitmapInfo{}
	bi.Header.BiSize = uint32(unsafe.Sizeof(bi.Header))
	bi.Header.BiWidth = int32(f.Width)
	bi.Header.BiHeight = -int32(f.Height) // von oben nach unten
	bi.Header.BiPlanes = 1
	bi.Header.BiBitCount = 32
	bi.Header.BiCompression = win.BI_RGB
	win.SetStretchBltMode(hdc, win.HALFTONE)
	win.SetBrushOrgEx(hdc, 0, 0, nil)
	procStretchDIBits.Call(uintptr(hdc),
		uintptr(x), uintptr(y), uintptr(dw), uintptr(dh),
		0, 0, uintptr(f.Width), uintptr(f.Height),
		uintptr(unsafe.Pointer(&f.Data[0])), uintptr(unsafe.Pointer(&bi)),
		0 /*DIB_RGB_COLORS*/, 0x00CC0020 /*SRCCOPY*/)
	return nil
}

// Run holt neue Bilder ab und zeichnet neu. stop beendet die Schleife.
func (v *VideoView) Run(form walk.Form, src *core.LatestFrame) {
	var seq uint64
	for {
		f := src.WaitNewer(seq)
		if f == nil {
			v.SetFrame(nil)
			form.Synchronize(func() { v.Widget.Invalidate() })
			return
		}
		seq = f.Seq
		v.SetFrame(f)
		done := make(chan struct{})
		form.Synchronize(func() {
			v.Widget.Invalidate()
			close(done)
		})
		<-done // nicht schneller zeichnen als die Oberfläche hinterherkommt
	}
}

func (v *VideoView) SetFrame(f *core.Frame) {
	v.mu.Lock()
	v.frame = f
	v.mu.Unlock()
}

// ---------- Fenster-Helfer ----------

// Fullscreen schaltet ein Fenster randlos auf den ganzen Bildschirm.
type Fullscreen struct {
	on        bool
	style     int32
	placement win.WINDOWPLACEMENT
}

func (fs *Fullscreen) On() bool { return fs.on }

func (fs *Fullscreen) Toggle(hwnd win.HWND) {
	if !fs.on {
		fs.style = win.GetWindowLong(hwnd, win.GWL_STYLE)
		fs.placement.Length = uint32(unsafe.Sizeof(fs.placement))
		win.GetWindowPlacement(hwnd, &fs.placement)
		mon := win.MonitorFromWindow(hwnd, win.MONITOR_DEFAULTTONEAREST)
		mi := win.MONITORINFO{}
		mi.CbSize = uint32(unsafe.Sizeof(mi))
		win.GetMonitorInfo(mon, &mi)
		win.SetWindowLong(hwnd, win.GWL_STYLE, fs.style&^win.WS_OVERLAPPEDWINDOW)
		r := mi.RcMonitor
		win.SetWindowPos(hwnd, win.HWND_TOP, r.Left, r.Top, r.Right-r.Left, r.Bottom-r.Top,
			win.SWP_NOOWNERZORDER|win.SWP_FRAMECHANGED)
		fs.on = true
	} else {
		win.SetWindowLong(hwnd, win.GWL_STYLE, fs.style)
		win.SetWindowPlacement(hwnd, &fs.placement)
		win.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
			win.SWP_NOMOVE|win.SWP_NOSIZE|win.SWP_NOZORDER|win.SWP_NOOWNERZORDER|win.SWP_FRAMECHANGED)
		fs.on = false
	}
}

// Init setzt den Standard-ffmpeg-Pfad (fest im Programmordner).
func Init() {
	core.FFmpegPath = FFLatestVersion().Path
}

// SetIcon setzt das Programmsymbol aus der Ressource (ID 2 von rsrc).
func SetIcon(mw *walk.MainWindow) {
	if ic, err := walk.NewIconFromResourceId(2); err == nil {
		mw.SetIcon(ic)
	}
}

// EnsurePicture: Das Ersatzbild liegt seit 1.0.8 als placeholder.png
// neben der Kamera-DLL, hier ist nichts mehr zu tun.
func EnsurePicture(mgr string) {}
