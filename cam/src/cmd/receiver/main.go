//go:build windows

// Highlight-Desk Cam Empfänger: zeigt das Bild vom Sender an und stellt es als
// virtuelle Kamera "Highlight-Desk Cam" bereit.
package main

import (
	"fmt"
	"net"
	"os"
	"strings"
	"sync/atomic"
	"time"

	"github.com/lxn/walk"
	. "github.com/lxn/walk/declarative"
	"github.com/lxn/win"

	"hdcam/core"
	"hdcam/gui"
)

type settings struct {
	Manual   string // feste IP, leer = automatisch suchen
	LastName string
	LocalCam bool
	AutoConn bool
	FFChoice int // 0 automatisch, 1 = 7.1.1, 2 = neueste
	NoUpdate bool // nicht auf GitHub nach Updates suchen
}

type app struct {
	mw       *walk.MainWindow
	top      *walk.Composite
	bottom   *walk.Composite
	senderCB *walk.ComboBox
	ipEdit   *walk.LineEdit
	connBtn  *walk.PushButton
	camChk   *walk.CheckBox
	updChk   *walk.CheckBox
	upd      *gui.Updater
	statusL  *walk.Label
	infoL    *walk.Label
	videoW   *walk.CustomWidget
	view     *gui.VideoView
	fs       gui.Fullscreen

	set    settings
	log    *gui.Logger
	discP  atomic.Pointer[core.Discovery]
	recv   *core.Receiver
	camMgr string
	found  []core.FoundSender
	hw     gui.HardwareInfo
	ffCB   *walk.ComboBox
}

const autoLabel = "Automatisch (ersten gefundenen Sender nehmen)"

func main() {
	gui.Init()
	a := &app{log: gui.NewLogger("empfaenger.log")}
	a.set = settings{LocalCam: true, AutoConn: true}
	gui.LoadJSON("empfaenger.json", &a.set)
	a.upd = &gui.Updater{Comp: "Empfaenger", Log: a.log, Enabled: func() bool { return !a.set.NoUpdate }, Busy: func() string {
		if a.recv != nil {
			return "Gerade läuft ein Bild. Bitte zuerst die Verbindung trennen."
		}
		return ""
	}}
	a.camMgr = gui.CamManager()
	go gui.EnsurePicture(a.camMgr)
	a.hw = gui.LoadHardware()
	a.log.Log(fmt.Sprintf("ffmpeg neueste: %s | ffmpeg 7.1.1: %s | Kamera: %s", gui.FFLatestVersion().Path, gui.FF711Version().Path, a.camMgr))
	a.log.Log(fmt.Sprintf("Setup-Prüfung: Grafik %q, Treiber %q, ffmpeg %q, Dekodierung %q", a.hw.GPU, a.hw.Treiber, a.hw.Auswahl, a.hw.HwDec))

	d, err := core.StartDiscovery()
	if err == nil {
		a.discP.Store(d)
	} else {
		a.log.Log("Suche im Netz nicht möglich: " + err.Error())
	}

	a.view = &gui.VideoView{Overlay: func() string {
		if a.recv == nil {
			return "Nicht verbunden. Auf \"Verbinden\" klicken."
		}
		return a.recv.Status().Message
	}}

	err = MainWindow{
		AssignTo: &a.mw,
		Title:    "Highlight-Desk Cam Empfänger " + core.Version,
		MinSize:  Size{Width: 640, Height: 420},
		Size:     Size{Width: 1024, Height: 680},
		Font:     Font{Family: "Segoe UI", PointSize: 9},
		Layout:   VBox{MarginsZero: true, SpacingZero: true},
		Children: []Widget{
			a.upd.Widget(),
			Composite{
				AssignTo: &a.top,
				Layout:   HBox{Margins: Margins{Left: 8, Top: 6, Right: 8, Bottom: 6}},
				Children: []Widget{
					Label{Text: "Sender:"},
					ComboBox{AssignTo: &a.senderCB, Model: []string{autoLabel}, CurrentIndex: 0, MinSize: Size{Width: 260}},
					Label{Text: "oder IP:"},
					LineEdit{AssignTo: &a.ipEdit, Text: a.set.Manual, MaxSize: Size{Width: 120}, CueBanner: "z. B. 192.168.178.20"},
					PushButton{AssignTo: &a.connBtn, Text: "Verbinden", OnClicked: a.toggle, MinSize: Size{Width: 100}},
					CheckBox{AssignTo: &a.camChk, Text: "Als Kamera bereitstellen", Checked: a.set.LocalCam},
					Label{Text: "ffmpeg:"},
					ComboBox{AssignTo: &a.ffCB, Model: []string{"Automatisch (" + gui.PickFFLabel(a.hw) + ")", "7.1.1", "Neueste (" + gui.FFLatestVersion().Label + ")"}, CurrentIndex: a.set.FFChoice},
					HSpacer{},
					PushButton{Text: "Vollbild", OnClicked: a.toggleFS},
				},
			},
			CustomWidget{AssignTo: &a.videoW, PaintPixels: a.view.Paint, PaintMode: PaintNoErase,
				InvalidatesOnResize: true, StretchFactor: 1,
				OnMouseDown: func(x, y int, b walk.MouseButton) {},
			},
			Composite{
				AssignTo: &a.bottom,
				Layout:   HBox{Margins: Margins{Left: 8, Top: 4, Right: 8, Bottom: 4}},
				Children: []Widget{
					Label{AssignTo: &a.statusL, Text: "Nicht verbunden", Font: Font{Family: "Segoe UI", PointSize: 9, Bold: true}},
					HSpacer{},
					Label{AssignTo: &a.infoL, Text: ""},
					CheckBox{AssignTo: &a.updChk, Text: "Nach Updates suchen", Checked: !a.set.NoUpdate,
						OnCheckedChanged: func() { a.set.NoUpdate = !a.updChk.Checked() }},
					PushButton{Text: "Log", OnClicked: func() { a.log.Open() }},
				},
			},
		},
	}.Create()
	if err != nil {
		walk.MsgBox(nil, "Fehler", err.Error(), walk.MsgBoxIconError)
		os.Exit(1)
	}
	a.view.Widget = a.videoW
	gui.ClipChildren(a.videoW.Parent())
	gui.SetIcon(a.mw)

	// Doppelklick ins Bild = Vollbild, Esc = zurück
	var lastClick time.Time
	a.videoW.MouseDown().Attach(func(x, y int, b walk.MouseButton) {
		if b != walk.LeftButton {
			return
		}
		if time.Since(lastClick) < 400*time.Millisecond {
			a.toggleFS()
			lastClick = time.Time{}
			return
		}
		lastClick = time.Now()
	})
	a.mw.KeyDown().Attach(a.onKey)
	a.videoW.KeyDown().Attach(a.onKey)

	if a.camMgr == "" {
		a.camChk.SetChecked(false)
		a.camChk.SetEnabled(false)
		a.camChk.SetToolTipText("Virtuelle Kamera nicht installiert. Bitte Setup erneut ausführen.")
	}

	a.mw.Closing().Attach(func(canceled *bool, _ walk.CloseReason) {
		a.saveSettings()
		if a.recv != nil {
			a.recv.Stop()
		}
		if a.discP.Load() != nil {
			a.discP.Load().Close()
		}
	})
	go a.statusLoop()
	a.upd.Start(a.mw)
	if a.set.AutoConn {
		a.toggle()
	}
	a.mw.Run()
}

func (a *app) onKey(k walk.Key) {
	switch k {
	case walk.KeyEscape:
		if a.fs.On() {
			a.toggleFS()
		}
	case walk.KeyF11:
		a.toggleFS()
	}
}

func (a *app) toggleFS() {
	goingFull := !a.fs.On()
	a.top.SetVisible(!goingFull)
	a.bottom.SetVisible(!goingFull)
	a.upd.SetFullscreen(goingFull)
	a.fs.Toggle(a.mw.Handle())
	win.SetFocus(a.videoW.Handle())
}

func (a *app) saveSettings() {
	a.set.Manual = strings.TrimSpace(a.ipEdit.Text())
	a.set.LocalCam = a.camChk.Checked()
	a.set.FFChoice = a.ffCB.CurrentIndex()
	gui.SaveJSON("empfaenger.json", a.set)
}

// target entscheidet, mit welchem Sender verbunden wird.
func (a *app) target(manual string, chosen string) func() (string, bool) {
	return func() (string, bool) {
		if manual != "" {
			return manual, true
		}
		if a.discP.Load() == nil {
			return "", false
		}
		list := a.discP.Load().List()
		if len(list) == 0 {
			return "", false
		}
		if chosen != "" {
			for _, f := range list {
				if f.IP == chosen {
					return fmt.Sprintf("%s:%d", f.IP, f.Port), true
				}
			}
			return "", false
		}
		for _, f := range list { // zuletzt benutzten Sender bevorzugen
			if f.Name == a.set.LastName {
				return fmt.Sprintf("%s:%d", f.IP, f.Port), true
			}
		}
		return fmt.Sprintf("%s:%d", list[0].IP, list[0].Port), true
	}
}

func (a *app) toggle() {
	if a.recv != nil {
		r := a.recv
		a.recv = nil
		a.set.AutoConn = false
		a.connBtn.SetEnabled(false)
		go func() {
			r.Stop()
			a.mw.Synchronize(func() {
				a.connBtn.SetEnabled(true)
				a.connBtn.SetText("Verbinden")
				a.setInputs(true)
				a.statusL.SetText("Nicht verbunden")
				a.view.SetFrame(nil)
				a.videoW.Invalidate()
			})
		}()
		return
	}
	a.saveSettings()
	manual := strings.TrimSpace(a.ipEdit.Text())
	if manual != "" && net.ParseIP(strings.Split(manual, ":")[0]) == nil {
		walk.MsgBox(a.mw, "IP-Adresse", "Bitte eine gültige IP-Adresse eingeben, z. B. 192.168.178.20, oder das Feld leer lassen.", walk.MsgBoxIconWarning)
		return
	}
	chosen := ""
	if i := a.senderCB.CurrentIndex(); i > 0 && i-1 < len(a.found) {
		chosen = a.found[i-1].IP
	}
	a.set.AutoConn = true
	ff, _ := gui.PickFF(a.set.FFChoice, a.hw)
	hwdec := a.hw.HwDec
	if hwdec == "cpu" {
		hwdec = ""
	}
	a.recv = core.StartReceiver(core.ReceiverConfig{
		Target:   a.target(manual, chosen),
		LocalCam: a.camChk.Checked() && a.camMgr != "",
		CamPath:  a.camMgr,
		FFmpeg:   ff.Path,
		FFLabel:  ff.Label,
		HwDec:    hwdec,
		Log:      a.log.Log,
	})
	a.connBtn.SetText("Trennen")
	a.setInputs(false)
	go a.view.Run(a.mw, a.recv.Frames)
}

func (a *app) setInputs(on bool) {
	a.senderCB.SetEnabled(on)
	a.ipEdit.SetEnabled(on)
	a.ffCB.SetEnabled(on)
	a.camChk.SetEnabled(on && a.camMgr != "")
}

func (a *app) statusLoop() {
	for range time.Tick(time.Second) {
		var list []core.FoundSender
		if a.discP.Load() == nil {
			if d, err := core.StartDiscovery(); err == nil {
				a.discP.Store(d)
			}
		}
		if a.discP.Load() != nil {
			list = a.discP.Load().List()
		}
		a.mw.Synchronize(func() {
			if a.senderCB.Enabled() {
				a.updateSenderList(list)
			}
			r := a.recv
			if r == nil {
				a.infoL.SetText(fmt.Sprintf("%d Sender im Netz gefunden", len(list)))
				return
			}
			st := r.Status()
			switch st.State {
			case "verbunden":
				name := st.Info.Name
				if name == "" {
					name = st.Addr
				}
				a.statusL.SetText("Verbunden mit " + name)
				a.set.LastName = st.Info.Name
				cam := ""
				if a.camChk.Checked() && a.camMgr != "" {
					if st.CamOK {
						cam = " | Kamera aktiv"
					} else {
						cam = " | Kamera startet"
					}
				}
				a.infoL.SetText(fmt.Sprintf("%s | %.1f Mbit/s | %.0f fps | Dekodierung: %s | ffmpeg %s%s", st.Info, st.KbitRate/1000, st.FPS, st.Decode, st.FFLabel, cam))
			default:
				if a.discP.Load() == nil && st.State == "suche" {
					st.Message = "Automatische Suche nicht möglich (Port 9711 belegt). Bitte IP des Senders eintragen."
				}
				a.statusL.SetText(st.Message)
				a.infoL.SetText("")
				a.videoW.Invalidate()
			}
		})
	}
}

func (a *app) updateSenderList(list []core.FoundSender) {
	labels := []string{autoLabel}
	for _, f := range list {
		labels = append(labels, f.Label())
	}
	old := a.senderCB.Model()
	if ol, ok := old.([]string); ok && strings.Join(ol, "|") == strings.Join(labels, "|") {
		return
	}
	cur := a.senderCB.CurrentIndex()
	curIP := ""
	if cur > 0 && cur-1 < len(a.found) {
		curIP = a.found[cur-1].IP
	}
	a.found = list
	a.senderCB.SetModel(labels)
	idx := 0
	for i, f := range list {
		if f.IP == curIP {
			idx = i + 1
		}
	}
	a.senderCB.SetCurrentIndex(idx)
}
