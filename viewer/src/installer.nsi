; Highlight Desk Viewer · Setup
; silasgrbwsk. Fotografie

Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"

!ifndef VERSION
  !define VERSION "1.0.0"
!endif
!define APPNAME "Highlight Desk Viewer"
!define EXE "Highlight Desk Viewer.exe"
!define COMPANY "silasgrbwsk. Fotografie"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDeskViewer"
!define APPKEY "Software\HighlightDeskViewer"

Name "${APPNAME} ${VERSION}"
OutFile "${OUTDIR}\Highlight-Desk-Viewer-Setup-${VERSION}.exe"
InstallDir "$PROGRAMFILES64\${APPNAME}"
InstallDirRegKey HKLM "${APPKEY}" "InstallDir"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
SetCompressorDictSize 64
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

!define MUI_ICON "build\icon.ico"
!define MUI_UNICON "build\icon.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "${APPNAME} ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "$WelcomeText"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "${APPNAME} jetzt starten"
!define MUI_FINISHPAGE_RUN_FUNCTION StartApp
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
  ${If} ${RunningX64}
    SetRegView 64
  ${EndIf}
  ReadRegStr $OldVersion HKLM "${UNINSTKEY}" "DisplayVersion"
  ${If} $OldVersion == ""
    StrCpy $WelcomeText "Dieses Setup installiert den ${APPNAME} auf deinem Computer.$\r$\n$\r$\nMit dem Viewer siehst du komplette Spiele mit allen markierten Szenen an, springst direkt zu jeder Szene und kannst mit den Analyse-Werkzeugen spulen, zoomen und ins Bild zeichnen. Viewer-Pakete (ZIP) aus dem Highlight Desk lassen sich direkt öffnen.$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${ElseIf} $OldVersion == "${VERSION}"
    StrCpy $WelcomeText "Version ${VERSION} ist bereits installiert.$\r$\n$\r$\nDas Setup repariert die Installation. Deine Einstellungen und Spiele bleiben erhalten.$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${Else}
    StrCpy $WelcomeText "Update erkannt: Version $OldVersion ist installiert und wird auf Version ${VERSION} aktualisiert.$\r$\n$\r$\nDeine Einstellungen und Spiele bleiben erhalten. Ein geöffneter Viewer wird dafür beendet.$\r$\n$\r$\nKlicke auf Weiter, um fortzufahren."
  ${EndIf}
FunctionEnd

Function un.onInit
  ${If} ${RunningX64}
    SetRegView 64
  ${EndIf}
FunctionEnd

Function StartApp
  ; ohne Admin-Rechte starten
  Exec '"$WINDIR\explorer.exe" "$INSTDIR\${EXE}"'
FunctionEnd

Section "Install"
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 700

  ; alte Programmdateien entfernen (Einstellungen liegen in AppData und bleiben)
  RMDir /r "$INSTDIR\resources"
  RMDir /r "$INSTDIR\locales"

  SetOutPath "$INSTDIR"
  File /r "${STAGE}\*.*"

  WriteUninstaller "$INSTDIR\Deinstallieren.exe"

  WriteRegStr HKLM "${APPKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "${APPKEY}" "Version" "${VERSION}"
  WriteRegStr HKLM "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKLM "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${UNINSTKEY}" "Publisher" "${COMPANY}"
  WriteRegStr HKLM "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\icon.ico"
  WriteRegStr HKLM "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Deinstallieren.exe"'
  WriteRegStr HKLM "${UNINSTKEY}" "QuietUninstallString" '"$INSTDIR\Deinstallieren.exe" /S'
  WriteRegDWORD HKLM "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINSTKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKLM "${UNINSTKEY}" "EstimatedSize" "$0"

  ; Dateizuordnung .hdspiel
  WriteRegStr HKLM "Software\Classes\.hdspiel" "" "HighlightDesk.Spiel"
  WriteRegStr HKLM "Software\Classes\HighlightDesk.Spiel" "" "Highlight Desk Spiel"
  WriteRegStr HKLM "Software\Classes\HighlightDesk.Spiel\DefaultIcon" "" "$INSTDIR\icon.ico"
  WriteRegStr HKLM "Software\Classes\HighlightDesk.Spiel\shell\open\command" "" '"$INSTDIR\${EXE}" "%1"'
  WriteRegStr HKLM "Software\Classes\Applications\${EXE}\shell\open\command" "" '"$INSTDIR\${EXE}" "%1"'
  WriteRegStr HKLM "Software\Classes\Applications\${EXE}" "FriendlyAppName" "${APPNAME}"
  WriteRegStr HKLM "Software\Classes\Applications\${EXE}\SupportedTypes" ".zip" ""
  WriteRegStr HKLM "Software\Classes\Applications\${EXE}\SupportedTypes" ".hdspiel" ""
  WriteRegStr HKLM "Software\Classes\Applications\${EXE}\SupportedTypes" ".mp4" ""
  WriteRegStr HKLM "Software\Classes\.zip\OpenWithList\${EXE}" "" ""
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'

  SetShellVarContext all
  CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico" 0
  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortCut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico" 0
  CreateShortCut "$SMPROGRAMS\${APPNAME}\Kurzanleitung.lnk" "$INSTDIR\LIESMICH.txt"
  CreateShortCut "$SMPROGRAMS\${APPNAME}\${APPNAME} deinstallieren.lnk" "$INSTDIR\Deinstallieren.exe"

  ; Update aus dem Viewer (still mit /S): Viewer danach ohne Admin-Rechte neu starten
  ${If} ${Silent}
    Call StartApp
  ${EndIf}
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 500
  SetShellVarContext all
  Delete "$DESKTOP\${APPNAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APPNAME}"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "${UNINSTKEY}"
  DeleteRegKey HKLM "${APPKEY}"
  ReadRegStr $0 HKLM "Software\Classes\.hdspiel" ""
  ${If} $0 == "HighlightDesk.Spiel"
    DeleteRegKey HKLM "Software\Classes\.hdspiel"
  ${EndIf}
  DeleteRegKey HKLM "Software\Classes\HighlightDesk.Spiel"
  DeleteRegKey HKLM "Software\Classes\Applications\${EXE}"
  DeleteRegKey HKLM "Software\Classes\.zip\OpenWithList\${EXE}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd
