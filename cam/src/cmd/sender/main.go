//go:build windows

// Highlight-Desk Cam Sender: greift das OBS-Bild ab, schickt es ins Netz und
// stellt es als virtuelle Kamera "Highlight-Desk Cam" bereit.
package main

import (
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/lxn/walk"
	. "github.com/lxn/walk/declarative"

	"hdcam/core"
	"hdcam/gui"
)

type settings struct {
	Device    string
	Res       int // Index in resolutions
	FPS       int // Index in fpsList
	Encoder   int // 0 = automatisch, sonst Index+1 in core.Encoders
	LocalCam  bool
	FFChoice  int    // 0 automatisch, 1 = 7.1.1, 2 = neueste
	LastEnc   string // zuletzt erfolgreicher Encoder (bei automatisch)
	LastFF    string // "7.1.1" oder "latest"
	PixChoice int    // 0 automatisch, sonst Index in core.PixFormats
	LastPix   string // zuletzt funktionierendes Farbformat (bei automatisch)
	NoUpdate  bool   // nicht auf GitHub nach Updates suchen
}

var (
	resolutions = []struct {
		Label string
		W, H  int
	}{{"1280 x 720 (720p)", 1280, 720}, {"1920 x 1080 (1080p)", 1920, 1080}}
	fpsList = []int{25, 30, 50, 60}
)

const testLabel = "Testbild (zum Ausprobieren ohne OBS)"

type app struct {
	mw       *walk.MainWindow
	devCB    *walk.ComboBox
	resCB    *walk.ComboBox
	fpsCB    *walk.ComboBox
	encCB    *walk.ComboBox
	ffCB     *walk.ComboBox
	activeL  *walk.Label
	pixCB    *walk.ComboBox
	pixL     *walk.Label
	hintL    *walk.TextLabel
	gpuL     *walk.Label
	camChk   *walk.CheckBox
	updChk   *walk.CheckBox
	upd      *gui.Updater
	startBtn *walk.PushButton
	statusL  *walk.TextLabel
	ipL      *walk.Label
	clientsL *walk.Label
	rateL    *walk.Label
	camL     *walk.Label
	pvW      *walk.CustomWidget
	view     *gui.VideoView

	set     settings
	log     *gui.Logger
	sender  *core.Sender
	camMgr  string
	devices []string
	hw      gui.HardwareInfo
	failMsg bool
}

func main() {
	gui.Init()
	a := &app{log: gui.NewLogger("sender.log")}
	a.set = settings{Res: 0, FPS: 1, LocalCam: true, Device: "OBS Virtual Camera"}
	gui.LoadJSON("sender.json", &a.set)
	a.upd = &gui.Updater{Comp: "Sender", Log: a.log, Enabled: func() bool { return !a.set.NoUpdate }, Busy: func() string {
		if a.sender != nil {
			return "Der Sender läuft gerade. Update erst nach dem Spiel: zuerst auf Stop klicken."
		}
		return ""
	}}
	a.camMgr = gui.CamManager()
	go gui.EnsurePicture(a.camMgr)
	a.hw = gui.LoadHardware()
	a.log.Log(fmt.Sprintf("ffmpeg neueste: %s | ffmpeg 7.1.1: %s | Kamera: %s", gui.FFLatestVersion().Path, gui.FF711Version().Path, a.camMgr))
	a.log.Log(fmt.Sprintf("Setup-Prüfung: Grafik %q, Treiber %q, empfohlene ffmpeg-Version %q", a.hw.GPU, a.hw.Treiber, a.hw.Auswahl))

	encLabels := []string{"Automatisch"}
	for _, e := range core.Encoders {
		encLabels = append(encLabels, e.Label)
	}
	resLabels := []string{}
	for _, r := range resolutions {
		resLabels = append(resLabels, r.Label)
	}
	fpsLabels := []string{}
	for _, f := range fpsList {
		fpsLabels = append(fpsLabels, fmt.Sprintf("%d fps", f))
	}
	a.view = &gui.VideoView{Overlay: func() string {
		if a.sender == nil {
			return "Vorschau erscheint nach dem Start"
		}
		return "Warte auf Bild ..."
	}}

	bold := Font{Family: "Segoe UI", PointSize: 10, Bold: true}
	err := MainWindow{
		AssignTo: &a.mw,
		Title:    "Highlight-Desk Cam Sender " + core.Version,
		MinSize:  Size{Width: 560, Height: 660},
		Size:     Size{Width: 600, Height: 720},
		Font:     Font{Family: "Segoe UI", PointSize: 9},
		Layout:   VBox{},
		Children: []Widget{
			a.upd.Widget(),
			GroupBox{
				Title:  "Einstellungen",
				Layout: Grid{Columns: 3},
				Children: []Widget{
					Label{Text: "Quelle:"},
					ComboBox{AssignTo: &a.devCB, Editable: false},
					PushButton{Text: "Aktualisieren", OnClicked: a.refreshDevices},
					Label{Text: "Auflösung:"},
					ComboBox{AssignTo: &a.resCB, Model: resLabels, CurrentIndex: a.set.Res, ColumnSpan: 2},
					Label{Text: "Bildrate:"},
					ComboBox{AssignTo: &a.fpsCB, Model: fpsLabels, CurrentIndex: a.set.FPS, ColumnSpan: 2},
					Label{Text: "Encoder:"},
					ComboBox{AssignTo: &a.encCB, Model: encLabels, CurrentIndex: a.set.Encoder},
					Label{AssignTo: &a.activeL, Text: "aktiv: -"},
					Label{Text: "ffmpeg-Version:"},
					ComboBox{AssignTo: &a.ffCB, Model: a.ffLabels(), CurrentIndex: a.set.FFChoice, ColumnSpan: 2},
					Label{Text: "Farbformat:"},
					ComboBox{AssignTo: &a.pixCB, Model: []string{"Automatisch", "YUY2", "NV12", "I420"}, CurrentIndex: a.set.PixChoice},
					Label{AssignTo: &a.pixL, Text: "aktiv: -"},
					CheckBox{AssignTo: &a.camChk, ColumnSpan: 3, Checked: a.set.LocalCam,
						Text: "Highlight-Desk Cam auch auf diesem PC bereitstellen"},
					CheckBox{AssignTo: &a.updChk, ColumnSpan: 3, Checked: !a.set.NoUpdate,
						Text: "Automatisch nach Updates suchen (GitHub)", OnCheckedChanged: func() { a.set.NoUpdate = !a.updChk.Checked() }},
				},
			},
			PushButton{AssignTo: &a.startBtn, Text: "Start", MinSize: Size{Height: 44}, Font: Font{Family: "Segoe UI", PointSize: 12, Bold: true},
				OnClicked: a.toggle},
			GroupBox{
				Title:  "Status",
				Layout: Grid{Columns: 2},
				Children: []Widget{
					Label{Text: "Status:"}, TextLabel{AssignTo: &a.statusL, Text: "Bereit", Font: bold},
					Label{Text: "Eigene IP:"}, Label{AssignTo: &a.ipL, Text: strings.Join(core.LocalIPv4(), ", ")},
					Label{Text: "Empfänger:"}, Label{AssignTo: &a.clientsL, Text: "keiner verbunden"},
					Label{Text: "Datenrate:"}, Label{AssignTo: &a.rateL, Text: "-"},
					Label{Text: "Kamera:"}, Label{AssignTo: &a.camL, Text: a.camText()},
					Label{Text: "Grafikkarte:"}, Label{AssignTo: &a.gpuL, Text: a.gpuText()},
					Label{Text: "Hinweis:"}, TextLabel{AssignTo: &a.hintL, Text: "-"},
					HSpacer{ColumnSpan: 2},
				},
			},
			CustomWidget{AssignTo: &a.pvW, PaintPixels: a.view.Paint, PaintMode: PaintNoErase,
				InvalidatesOnResize: true, MinSize: Size{Width: 320, Height: 180}, StretchFactor: 1},
			Composite{
				Layout: HBox{MarginsZero: true},
				Children: []Widget{
					HSpacer{},
					PushButton{Text: "Log öffnen", OnClicked: func() { a.log.Open() }},
				},
			},
		},
	}.Create()
	if err != nil {
		walk.MsgBox(nil, "Fehler", err.Error(), walk.MsgBoxIconError)
		os.Exit(1)
	}
	a.view.Widget = a.pvW
	gui.SetIcon(a.mw)
	a.devCB.SetModel([]string{a.set.Device, testLabel})
	a.devCB.SetCurrentIndex(0)
	go a.loadDevices()
	go a.statusLoop()
	a.upd.Start(a.mw)

	a.mw.Closing().Attach(func(canceled *bool, _ walk.CloseReason) {
		a.saveSettings()
		if a.sender != nil {
			a.sender.Stop()
		}
	})
	a.mw.Run()
}

func (a *app) camText() string {
	if a.camMgr == "" {
		return "Virtuelle Kamera nicht installiert, Setup erneut ausführen"
	}
	return "Highlight-Desk Cam bereit (Ersatzbild bis Start)"
}

func (a *app) gpuText() string {
	if !a.hw.Found {
		return "nicht geprüft (das prüft das Setup bei der Installation)"
	}
	if a.hw.GPU == "" {
		return "keine NVIDIA-Karte erkannt"
	}
	t := a.hw.GPU
	if a.hw.Treiber != "" {
		t += ", Treiber " + a.hw.Treiber
	}
	return t
}

func (a *app) ffLabels() []string {
	return []string{
		"Automatisch (" + gui.PickFFLabel(a.hw) + ")",
		"7.1.1 (für ältere NVIDIA-Treiber)",
		"Neueste (" + gui.FFLatestVersion().Label + ")",
	}
}

func (a *app) refreshDevices() { go a.loadDevices() }

func (a *app) loadDevices() {
	primary, _ := gui.PickFF(a.set.FFChoice, a.hw)
	devs, err := core.ListDShowVideo(primary.Path)
	a.mw.Synchronize(func() {
		if err != nil {
			a.statusL.SetText("Geräteliste: " + err.Error())
			return
		}
		var list []string
		for _, d := range devs {
			if d == core.CamDeviceName { // eigene Kamera nicht als Quelle (Rückkopplung)
				continue
			}
			list = append(list, d)
		}
		if len(list) == 0 {
			list = []string{"OBS Virtual Camera"}
		}
		list = append(list, testLabel)
		a.devices = list
		a.devCB.SetModel(list)
		idx := 0
		for i, d := range list {
			if d == a.set.Device {
				idx = i
				break
			}
			if d == "OBS Virtual Camera" && a.set.Device == "" {
				idx = i
			}
		}
		a.devCB.SetCurrentIndex(idx)
	})
}

func (a *app) saveSettings() {
	if t := a.devCB.Text(); t != "" {
		a.set.Device = t
	}
	if i := a.pixCB.CurrentIndex(); i >= 0 {
		a.set.PixChoice = i
	}
	a.set.Res = a.resCB.CurrentIndex()
	a.set.FPS = a.fpsCB.CurrentIndex()
	a.set.Encoder = a.encCB.CurrentIndex()
	a.set.FFChoice = a.ffCB.CurrentIndex()
	a.set.LocalCam = a.camChk.Checked()
	gui.SaveJSON("sender.json", a.set)
}

func (a *app) setControls(running bool) {
	for _, w := range []walk.Widget{a.devCB, a.resCB, a.fpsCB, a.encCB, a.ffCB, a.pixCB, a.camChk} {
		w.SetEnabled(!running)
	}
	if running {
		a.startBtn.SetText("Stop")
	} else {
		a.startBtn.SetText("Start")
	}
}

func (a *app) toggle() {
	if a.sender != nil {
		s := a.sender
		a.sender = nil
		a.startBtn.SetEnabled(false)
		go func() {
			s.Stop()
			a.mw.Synchronize(func() {
				a.startBtn.SetEnabled(true)
				a.setControls(false)
				a.statusL.SetText("Gestoppt")
				a.view.SetFrame(nil)
				a.pvW.Invalidate()
			})
		}()
		return
	}
	a.saveSettings()
	res := resolutions[a.set.Res]
	fps := fpsList[a.set.FPS]
	a.setControls(true)
	a.startBtn.SetEnabled(false)
	a.statusL.SetText("Prüfe Encoder ...")
	a.hintL.SetText("-")
	a.activeL.SetText("aktiv: wird geprüft ...")
	a.failMsg = false
	go func() {
		primary, other := gui.PickFF(a.set.FFChoice, a.hw)
		encPref := ""
		if a.set.Encoder > 0 {
			encPref = core.Encoders[a.set.Encoder-1].ID
		}
		var preferred *core.Candidate
		if encPref == "" && a.set.LastEnc != "" {
			v := gui.FFLatestVersion()
			if a.set.LastFF == "7.1.1" {
				v = gui.FF711Version()
			}
			// zuletzt erfolgreiche Kombination nur nutzen, wenn sie zur gewählten Version passt
			if a.set.FFChoice == gui.FFAuto || v.Path == primary.Path {
				preferred = &core.Candidate{FFmpeg: v.Path, FFLabel: v.Label, Encoder: a.set.LastEnc}
			}
		}
		sel, err := core.SelectEncoder(primary, other, encPref, a.hw.HasNvidia(), preferred, res.W, res.H, fps, a.log.Log)
		if err != nil {
			a.mw.Synchronize(func() {
				a.startBtn.SetEnabled(true)
				a.setControls(false)
				a.statusL.SetText("Fehler: " + err.Error())
				a.activeL.SetText("aktiv: -")
				walk.MsgBox(a.mw, "Start nicht möglich", "ffmpeg funktioniert nicht:\n"+err.Error()+"\n\nDetails stehen im Log.", walk.MsgBoxIconError)
			})
			return
		}
		for _, n := range sel.Notes {
			a.log.Log("Hinweis: " + n)
		}
		if encPref == "" {
			a.set.LastEnc = sel.Chosen.Encoder
			a.set.LastFF = "latest"
			if sel.Chosen.FFmpeg == gui.FF711Version().Path {
				a.set.LastFF = "7.1.1"
			}
			gui.SaveJSON("sender.json", a.set)
		}
		a.log.Log("Gewählt: " + sel.Chosen.String())
		host, _ := os.Hostname()
		input := core.DShowInput(a.set.Device)
		device := a.set.Device
		if a.set.Device == testLabel {
			input = []string{"-re", "-f", "lavfi", "-i", fmt.Sprintf("testsrc2=s=%dx%d:r=%d", res.W, res.H, fps)}
			device = "Testbild"
		}
		// Farbformate der Quelle: bei "Automatisch" zuerst das zuletzt gute,
		// dann alle anderen. Ein grünes Bild führt zum nächsten Format.
		var pixFmts []string
		if a.set.PixChoice > 0 && a.set.PixChoice < len(core.PixFormats) {
			pixFmts = []string{core.PixFormats[a.set.PixChoice]}
		} else {
			seen := map[string]bool{}
			for _, p := range append([]string{a.set.LastPix}, core.PixFormats...) {
				if !seen[p] {
					seen[p] = true
					pixFmts = append(pixFmts, p)
				}
			}
		}
		var inputFor func(string) []string
		if device != "Testbild" {
			dev := a.set.Device
			inputFor = func(p string) []string { return core.DShowInputFmt(dev, p) }
		}
		cfg := core.SenderConfig{
			PixFmts: pixFmts, InputFor: inputFor,
			OnPixOK: func(p string) {
				if a.set.PixChoice == 0 && a.set.LastPix != p {
					a.set.LastPix = p
					gui.SaveJSON("sender.json", a.set)
					a.log.Log("Farbformat " + core.PixLabel(p) + " liefert ein richtiges Bild, wird gemerkt.")
				}
			},
			FFmpeg: sel.Chosen.FFmpeg, FFLabel: sel.Chosen.FFLabel, Fallback: sel.Fallback, Device: device,
			Input: input,
			Width: res.W, Height: res.H, FPS: fps, Encoder: sel.Chosen.Encoder, Name: host,
			LocalCam: a.set.LocalCam && a.camMgr != "", CamPath: a.camMgr,
			Preview: true, PvW: 480, PvH: 270,
			Log: a.log.Log,
		}
		s, err := core.StartSender(cfg)
		a.mw.Synchronize(func() {
			a.startBtn.SetEnabled(true)
			if err != nil {
				a.setControls(false)
				a.statusL.SetText("Fehler")
				walk.MsgBox(a.mw, "Start nicht möglich", err.Error(), walk.MsgBoxIconError)
				return
			}
			a.sender = s
			if len(sel.Notes) > 0 {
				a.hintL.SetText(strings.Join(sel.Notes, " "))
			}
			a.activeL.SetText("aktiv: " + sel.Chosen.String())
			go a.view.Run(a.mw, s.Preview)
		})
	}()
}

func (a *app) statusLoop() {
	for range time.Tick(time.Second) {
		a.mw.Synchronize(func() {
			gui.SetLabel(a.ipL, strings.Join(core.LocalIPv4(), ", "))
			s := a.sender
			if s == nil {
				gui.SetLabel(a.clientsL, "keiner verbunden")
				gui.SetLabel(a.rateL, "-")
				return
			}
			st := s.Status()
			gui.SetLabel(a.statusL, st.Message)
			gui.SetLabel(a.activeL, "aktiv: "+st.Active)
			if st.Pix != "" {
				gui.SetLabel(a.pixL, "aktiv: "+st.Pix)
			}
			if st.Failed {
				// Start endgültig gescheitert: anhalten, Meldung zeigen, kein Endlos-Neustart
				a.set.LastEnc, a.set.LastFF = "", ""
				gui.SaveJSON("sender.json", a.set)
				a.sender = nil
				a.setControls(false)
				gui.SetLabel(a.statusL, "Gestoppt: "+st.Message)
				gui.SetLabel(a.activeL, "aktiv: -")
				go s.Stop()
				if !a.failMsg {
					a.failMsg = true
					walk.MsgBox(a.mw, "Sender gestoppt", st.Message+"\n\nDas vollständige Protokoll gibt es über \"Log öffnen\".", walk.MsgBoxIconWarning)
				}
				return
			}
			if st.Note != "" {
				gui.SetLabel(a.hintL, st.Note)
			}
			if len(st.Clients) == 0 {
				gui.SetLabel(a.clientsL, "keiner verbunden")
			} else {
				gui.SetLabel(a.clientsL, fmt.Sprintf("%d verbunden (%s)", len(st.Clients), strings.Join(st.Clients, ", ")))
			}
			gui.SetLabel(a.rateL, fmt.Sprintf("%.1f Mbit/s, Vorschau %.0f fps", st.KbitRate/1000, st.FPS))
			if a.set.LocalCam && a.camMgr != "" {
				if st.CamOK {
					gui.SetLabel(a.camL, "Highlight-Desk Cam erhält Bild")
				} else {
					gui.SetLabel(a.camL, "Highlight-Desk Cam startet ...")
				}
			}
		})
	}
}
