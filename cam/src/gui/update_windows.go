//go:build windows

package gui

// Update über GitHub Releases: Hinweisleiste mit "Jetzt aktualisieren" und
// "Was ist neu". Beim Klick wird das neue Setup geladen, geprüft und still
// (/S) ausgeführt; danach startet das Programm neu.

import (
	"bytes"
	"context"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/lxn/walk"
	. "github.com/lxn/walk/declarative"

	"hdcam/core"
)

type Updater struct {
	Comp    string        // "Sender" oder "Empfaenger", wie im Setup-Namen
	Enabled func() bool   // Einstellung "Nach Updates suchen"
	Busy    func() string // Grund, warum gerade nicht aktualisiert werden darf, sonst ""
	Log     *Logger

	mw    *walk.MainWindow
	bar   *walk.Composite
	label *walk.Label
	btn   *walk.PushButton
	rel   *core.Release
	full  bool
}

// SetFullscreen blendet die Leiste im Vollbild aus.
func (u *Updater) SetFullscreen(on bool) {
	u.full = on
	u.bar.SetVisible(u.rel != nil && !on)
}

// Widget ist die (anfangs unsichtbare) Hinweisleiste.
func (u *Updater) Widget() Widget {
	return Composite{
		AssignTo: &u.bar,
		Visible:  false,
		Layout:   HBox{Margins: Margins{Left: 8, Top: 4, Right: 8, Bottom: 4}},
		Children: []Widget{
			Label{AssignTo: &u.label, Font: Font{Family: "Segoe UI", PointSize: 9, Bold: true}},
			HSpacer{},
			PushButton{Text: "Was ist neu", OnClicked: u.openPage},
			PushButton{AssignTo: &u.btn, Text: "Jetzt aktualisieren", OnClicked: u.install},
		},
	}
}

// Start zeigt ggf. das Ergebnis eines fehlgeschlagenen Updates und prüft
// danach kurz nach dem Start und alle 6 Stunden.
func (u *Updater) Start(mw *walk.MainWindow) {
	u.mw = mw
	for _, a := range os.Args[1:] {
		if code, ok := strings.CutPrefix(a, "--update-fehler="); ok {
			msg := "Das Setup hat mit Fehler " + code + " beendet."
			if code == "-2" {
				msg = "Das Update wurde abgebrochen (keine Administratorrechte erteilt)."
			}
			u.Log.Log("Update nicht installiert: " + msg)
			walk.MsgBox(mw, "Update nicht installiert", msg+"\r\n\r\nDas Programm läuft mit der installierten Version "+core.Version+
				" weiter. Das Setup kann auch von Hand aus dem Release geladen werden.", walk.MsgBoxIconWarning)
		}
	}
	go core.UpdateLoop(u.Enabled, func(r *core.Release) {
		mw.Synchronize(func() {
			u.rel = r
			u.label.SetText(fmt.Sprintf("Highlight-Desk Cam %s ist verfügbar (installiert: %s).", r.Version, core.Version))
			u.btn.SetEnabled(true)
			u.bar.SetVisible(!u.full)
		})
	}, u.Log.Log)
}

func (u *Updater) openPage() {
	if u.rel != nil && strings.HasPrefix(u.rel.Page, "https://") {
		exec.Command("rundll32", "url.dll,FileProtocolHandler", u.rel.Page).Start()
	}
}

func (u *Updater) install() {
	rel := u.rel
	if rel == nil {
		return
	}
	if why := u.Busy(); why != "" {
		walk.MsgBox(u.mw, "Update", why, walk.MsgBoxIconInformation)
		return
	}
	if walk.MsgBox(u.mw, "Update", fmt.Sprintf("Auf Version %s aktualisieren?\r\n\r\nWindows fragt einmal nach Administratorrechten. "+
		"Das Programm startet danach von selbst neu. Einstellungen bleiben erhalten.", rel.Version),
		walk.MsgBoxYesNo|walk.MsgBoxIconQuestion) != walk.DlgCmdYes {
		return
	}
	u.btn.SetEnabled(false)
	u.label.SetText("Update " + rel.Version + " wird geladen ...")
	go func() {
		err := RunSetupUpdate(rel, u.Comp)
		u.mw.Synchronize(func() {
			if err != nil {
				u.Log.Log("Update fehlgeschlagen: " + err.Error())
				u.btn.SetEnabled(true)
				u.label.SetText(fmt.Sprintf("Highlight-Desk Cam %s ist verfügbar (installiert: %s).", rel.Version, core.Version))
				walk.MsgBox(u.mw, "Update fehlgeschlagen", err.Error()+"\r\n\r\nDie bisherige Version läuft weiter.", walk.MsgBoxIconWarning)
				return
			}
			u.Log.Log("Update " + rel.Version + ": Setup gestartet, Programm wird beendet")
			u.mw.Close()
		})
	}()
}

// Hilfsskript: wartet auf das Setup und startet das Programm danach wieder
// (ohne Administratorrechte). Schlägt das Setup fehl, bekommt das Programm
// --update-fehler=<Code> mit.
const updateScript = `param([string]$Setup, [string]$Exe)
$a = @{ FilePath = $Setup; ArgumentList = '/S'; Wait = $true; PassThru = $true }
if ($env:HDCAM_UPDATE_NOADMIN -ne '1') { $a.Verb = 'RunAs' }
try { $code = (Start-Process @a).ExitCode } catch { $code = -2 }
if ($code -eq 0) {
  Remove-Item -LiteralPath $Setup -ErrorAction SilentlyContinue
  Start-Process -FilePath $Exe
} else {
  Start-Process -FilePath $Exe -ArgumentList "--update-fehler=$code"
}
`

// RunSetupUpdate lädt das Setup aus dem Release, prüft Name, Größe und Inhalt
// und startet es über das Hilfsskript. Danach muss sich das Programm beenden.
func RunSetupUpdate(rel *core.Release, comp string) error {
	name := fmt.Sprintf("Highlight-Desk-Cam-%s-Setup-%s.exe", comp, rel.Version)
	asset, err := rel.Asset(name)
	if err != nil {
		return err
	}
	dir := filepath.Join(os.TempDir(), "hdcam-update")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	dst := filepath.Join(dir, name)
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Minute)
	defer cancel()
	if err := core.DownloadAsset(ctx, asset, dst); err != nil {
		return err
	}
	head := make([]byte, 2)
	if f, err := os.Open(dst); err == nil {
		f.Read(head)
		f.Close()
	}
	if !bytes.Equal(head, []byte("MZ")) {
		os.Remove(dst)
		return fmt.Errorf("die geladene Datei %s ist kein Setup", name)
	}
	script := filepath.Join(dir, "update-"+comp+".ps1")
	if err := os.WriteFile(script, []byte(updateScript), 0o644); err != nil {
		return err
	}
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	cmd := exec.Command("powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script, dst, exe)
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000 | 0x00000200} // CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP (mit DETACHED_PROCESS läuft PowerShell nicht)
	if err := cmd.Start(); err != nil {
		return fmt.Errorf("Setup konnte nicht gestartet werden: %v", err)
	}
	return nil
}
