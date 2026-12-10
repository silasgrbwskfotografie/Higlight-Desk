; Highlight Desk Viewer Creator · Setup (pro Benutzer, ohne Admin)
; silasgrbwsk. Fotografie

Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"

!define APPNAME "Highlight Desk Viewer Creator"
!define EXE "Highlight-Desk-Viewer-Creator.exe"
!define COMPANY "silasgrbwsk. Fotografie"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDeskViewerCreator"

Name "${APPNAME} ${VERSION}"
OutFile "${OUTDIR}\Highlight-Desk-Viewer-Creator-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\${APPNAME}"
InstallDirRegKey HKCU "${UNINSTKEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "${COMPANY}"
ShowInstDetails nevershow
ShowUninstDetails nevershow

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1031 "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=1031 "CompanyName" "${COMPANY}"
VIAddVersionKey /LANG=1031 "FileDescription" "${APPNAME} Setup"
VIAddVersionKey /LANG=1031 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1031 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1031 "LegalCopyright" "${COMPANY}"

Var WelcomeText
Var OldVersion

!define MUI_ICON "assets\icon.ico"
!define MUI_UNICON "assets\icon.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "${APPNAME} ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "$WelcomeText"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "${APPNAME} jetzt starten"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\Update_Log.txt"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Update Log anzeigen"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"

Function .onInit
  ReadRegStr $OldVersion HKCU "${UNINSTKEY}" "DisplayVersion"
  ${If} $OldVersion == ""
    StrCpy $WelcomeText "Dieses Setup installiert den ${APPNAME} für deinen Benutzer (ohne Admin Rechte).$\r$\n$\r$\nDer Creator macht aus Spielvideo (MP4) und CSV mit den Szenen ein Viewer-Paket (ZIP) für den Highlight Desk Viewer.$\r$\n$\r$\nBenötigt Edge oder Chrome. ffmpeg nur für Videos, die umgerechnet werden müssen (z. B. HEVC).$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${ElseIf} $OldVersion == "${VERSION}"
    StrCpy $WelcomeText "Version ${VERSION} ist bereits installiert.$\r$\n$\r$\nDas Setup repariert die Installation. Einstellungen und die gespeicherte Vorlage bleiben erhalten.$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${Else}
    StrCpy $WelcomeText "Update erkannt: Version $OldVersion wird auf Version ${VERSION} aktualisiert.$\r$\n$\r$\nEinstellungen und die gespeicherte Vorlage NUTZUNGSHINWEIS.txt bleiben erhalten. Ein offener Creator wird dafür beendet.$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${EndIf}
FunctionEnd

; Update aus dem Programm (still, /S): danach den Creator wieder starten
Function .onInstSuccess
  IfSilent 0 +2
    Exec '"$INSTDIR\${EXE}"'
FunctionEnd

Section "Install"
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 500
  SetOutPath "$INSTDIR"
  File "build\${EXE}"
  File "Update_Log.txt"
  File "LIESMICH.txt"
  File "NUTZUNGSHINWEIS-Vorlage.txt"
  File "assets\icon.ico"
  WriteUninstaller "$INSTDIR\Deinstallieren.exe"

  ; Reste von 1.0.1 (Viewer und Dateizuordnung gehören jetzt zum Highlight Desk Viewer)
  Delete "$SMPROGRAMS\Highlight Desk Viewer.lnk"
  Delete "$DESKTOP\Highlight Desk Viewer.lnk"
  DeleteRegKey HKCU "Software\Classes\HighlightDeskViewerCreator.Paket"

  CreateShortcut "$SMPROGRAMS\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico"
  CreateShortcut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico"

  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "${COMPANY}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\icon.ico"
  WriteRegStr HKCU "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Deinstallieren.exe"'
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 500
  Delete "$SMPROGRAMS\${APPNAME}.lnk"
  Delete "$DESKTOP\${APPNAME}.lnk"
  Delete "$INSTDIR\${EXE}"
  Delete "$INSTDIR\Update_Log.txt"
  Delete "$INSTDIR\LIESMICH.txt"
  Delete "$INSTDIR\NUTZUNGSHINWEIS-Vorlage.txt"
  Delete "$INSTDIR\icon.ico"
  Delete "$INSTDIR\Deinstallieren.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTKEY}"
  ; Einstellungen in %APPDATA%\Highlight Desk Viewer Creator bleiben für eine spätere Installation erhalten.
SectionEnd
