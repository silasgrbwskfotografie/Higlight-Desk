//go:build windows

package main

// Windows Dialoge (Datei öffnen, Ordner wählen, Meldung) über die System DLLs, ohne fremde Pakete.

import (
	"os/exec"
	"runtime"
	"strings"
	"syscall"
	"unsafe"
)

var (
	comdlg32 = syscall.NewLazyDLL("comdlg32.dll")
	shell32  = syscall.NewLazyDLL("shell32.dll")
	user32   = syscall.NewLazyDLL("user32.dll")
	ole32    = syscall.NewLazyDLL("ole32.dll")

	pGetOpenFileName   = comdlg32.NewProc("GetOpenFileNameW")
	pSHBrowseForFolder = shell32.NewProc("SHBrowseForFolderW")
	pSHGetPathFromID   = shell32.NewProc("SHGetPathFromIDListW")
	pMessageBox        = user32.NewProc("MessageBoxW")
	pForeground        = user32.NewProc("GetForegroundWindow")
	pCoInit            = ole32.NewProc("CoInitializeEx")
	pCoTaskMemFree     = ole32.NewProc("CoTaskMemFree")
)

type openFileName struct {
	lStructSize       uint32
	hwndOwner         uintptr
	hInstance         uintptr
	lpstrFilter       *uint16
	lpstrCustomFilter *uint16
	nMaxCustFilter    uint32
	nFilterIndex      uint32
	lpstrFile         *uint16
	nMaxFile          uint32
	lpstrFileTitle    *uint16
	nMaxFileTitle     uint32
	lpstrInitialDir   *uint16
	lpstrTitle        *uint16
	flags             uint32
	nFileOffset       uint16
	nFileExtension    uint16
	lpstrDefExt       *uint16
	lCustData         uintptr
	lpfnHook          uintptr
	lpTemplateName    *uint16
	pvReserved        uintptr
	dwReserved        uint32
	flagsEx           uint32
}

type browseInfo struct {
	hwndOwner      uintptr
	pidlRoot       uintptr
	pszDisplayName *uint16
	lpszTitle      *uint16
	ulFlags        uint32
	lpfn           uintptr
	lParam         uintptr
	iImage         int32
}

// Dialoge laufen auf einem eigenen, festen Thread (COM braucht das).
var uiCalls = make(chan func())

func init() {
	go func() {
		runtime.LockOSThread()
		pCoInit.Call(0, 2) // COINIT_APARTMENTTHREADED
		for f := range uiCalls {
			f()
		}
	}()
}

func onUI(f func()) {
	done := make(chan struct{})
	uiCalls <- func() { f(); close(done) }
	<-done
}

func u16(s string) *uint16 { p, _ := syscall.UTF16PtrFromString(s); return p }

// utf16Multi baut den Filter "Name\0Muster\0...\0\0".
func utf16Multi(parts ...string) *uint16 {
	r := syscall.StringToUTF16(strings.Join(parts, "\x00") + "\x00")
	return &r[0]
}

func owner() uintptr { h, _, _ := pForeground.Call(); return h }

// nativeOpenFile zeigt "Datei öffnen". filter: Paare aus Name und Muster. "" = abgebrochen.
func nativeOpenFile(title, initDir string, filter ...string) string {
	var res string
	onUI(func() {
		buf := make([]uint16, 32768)
		o := openFileName{
			hwndOwner:    owner(),
			lpstrFilter:  utf16Multi(filter...),
			nFilterIndex: 1,
			lpstrFile:    &buf[0],
			nMaxFile:     uint32(len(buf)),
			lpstrTitle:   u16(title),
			flags:        0x00080000 | 0x00001000 | 0x00000800 | 0x00000008, // EXPLORER, FILEMUSTEXIST, PATHMUSTEXIST, NOCHANGEDIR
		}
		if initDir != "" {
			o.lpstrInitialDir = u16(initDir)
		}
		o.lStructSize = uint32(unsafe.Sizeof(o))
		if r, _, _ := pGetOpenFileName.Call(uintptr(unsafe.Pointer(&o))); r != 0 {
			res = syscall.UTF16ToString(buf)
		}
	})
	return res
}

func nativeFolder(title string) string {
	var res string
	onUI(func() {
		name := make([]uint16, 260)
		bi := browseInfo{hwndOwner: owner(), pszDisplayName: &name[0], lpszTitle: u16(title), ulFlags: 0x0001 | 0x0040} // RETURNONLYFSDIRS, NEWDIALOGSTYLE
		pidl, _, _ := pSHBrowseForFolder.Call(uintptr(unsafe.Pointer(&bi)))
		if pidl == 0 {
			return
		}
		defer pCoTaskMemFree.Call(pidl)
		path := make([]uint16, 32768)
		if r, _, _ := pSHGetPathFromID.Call(pidl, uintptr(unsafe.Pointer(&path[0]))); r != 0 {
			res = syscall.UTF16ToString(path)
		}
	})
	return res
}

func messageBox(title, text string) {
	pMessageBox.Call(owner(), uintptr(unsafe.Pointer(u16(text))), uintptr(unsafe.Pointer(u16(title))), 0x40|0x10000) // INFO, SETFOREGROUND
}

func hide(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000} // CREATE_NO_WINDOW
}

func revealFile(p string) {
	cmd := exec.Command("explorer.exe")
	cmd.SysProcAttr = &syscall.SysProcAttr{CmdLine: `explorer.exe /select,"` + p + `"`}
	cmd.Start()
}

func openURL(u string) {
	cmd := exec.Command("rundll32.exe", "url.dll,FileProtocolHandler", u)
	cmd.Start()
}
