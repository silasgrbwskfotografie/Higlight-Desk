; Highlight Desk Setup. Bauen mit: python desk/installer/build.py
; Packt die Programmdateien und fragt die Auswahl ab, die Arbeit macht desk\install.ps1 -Setup.
Unicode true
SetCompressor /SOLID lzma
ManifestDPIAware true

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "nsDialogs.nsh"

!define PRODUCT "Highlight Desk"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDesk"
!define PS '"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass'

Name "${PRODUCT}"
OutFile "${OUT}"
InstallDir "$PROGRAMFILES64\Highlight Desk"
!ifdef TESTBUILD
RequestExecutionLevel user
!else
RequestExecutionLevel admin
!endif
BrandingText "silasgrbwsk.fotografie"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${PRODUCT}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "CompanyName" "silasgrbwsk.fotografie"
VIAddVersionKey "FileDescription" "${PRODUCT} Setup"
VIAddVersionKey "LegalCopyright" "silasgrbwsk.fotografie"

!define MUI_ICON "${STAGE}\highlight-desk.ico"
!define MUI_UNICON "${STAGE}\highlight-desk.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Highlight Desk jetzt starten"
!define MUI_FINISHPAGE_RUN_FUNCTION StartDesk
!define MUI_WELCOMEPAGE_TITLE "Highlight Desk ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "$Willkommen$\r$\n$\r$\n$_CLICK"

Var Willkommen
Var Neu        ; "1" = erste Installation, "" = Update (config.json vorhanden)
Var Clips
Var Aufnahmen
Var ObsPw
Var ObsPort
Var Puffer
Var Firewall
Var Zert
Var ObsInst
Var FF         ; "711", "neu" oder "alt" (vorhandene behalten)
Var FFEmpf
Var FFHinweis
Var C1
Var C2
Var C3
Var C4
Var C5

!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE PruefeZiel
!insertmacro MUI_PAGE_DIRECTORY
Page custom OrdnerSeite OrdnerWeiter
Page custom ObsSeite ObsWeiter
Page custom FFSeite FFWeiter
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Highlight Desk benötigt ein 64-Bit-Windows." /SD IDOK
    Abort
  ${EndIf}
  SetRegView 64
  ReadRegStr $0 HKLM "${UNINST_KEY}" "InstallLocation"
  ${If} $0 != ""
  ${AndIf} $INSTDIR == "$PROGRAMFILES64\Highlight Desk"   ; nicht, wenn /D= angegeben ist
    StrCpy $INSTDIR $0
  ${EndIf}
  StrCpy $Clips "$VIDEOS\Highlight Desk"
  StrCpy $Aufnahmen "$VIDEOS\Highlight Desk Aufnahmen"
  StrCpy $ObsPw "highlight-desk"
  StrCpy $ObsPort "4455"
  StrCpy $Puffer "50"
  StrCpy $Firewall "1"
  StrCpy $Zert "1"
  StrCpy $ObsInst "0"
  Call PruefeZiel
  ${If} $Neu == ""
    StrCpy $Willkommen "Highlight Desk ist schon installiert und wird auf Version ${VERSION} aktualisiert.$\r$\n$\r$\nSpielstände, Mannschaften, Replays und Einstellungen bleiben erhalten. Ein laufendes Highlight Desk wird dafür beendet, also nicht während eines Spiels installieren."
  ${Else}
    StrCpy $Willkommen "Dieses Setup installiert Highlight Desk und richtet Ordner, OBS und den Zugriff vom Handy ein.$\r$\n$\r$\nFehlt Python, wird es automatisch aus dem Internet installiert. Bitte OBS vorher schließen, damit die Einstellungen dort eingetragen werden können."
  ${EndIf}
FunctionEnd

; Beim Deinstallieren wird der Ordner geleert: deshalb immer ein eigener Ordner "Highlight Desk"
Function PruefeZiel
  StrCpy $0 $INSTDIR 1 -1
  ${If} $0 == "\"
    StrCpy $INSTDIR $INSTDIR -1
  ${EndIf}
  ${GetFileName} "$INSTDIR" $0
  StrLen $1 $INSTDIR
  ${If} $1 > 3
  ${AndIf} ${FileExists} "$INSTDIR\start.py"   ; alte Installation in einem anders benannten Ordner
    StrCpy $0 "Highlight Desk"
  ${EndIf}
  ${If} $0 != "Highlight Desk"
    StrCpy $INSTDIR "$INSTDIR\Highlight Desk"
  ${EndIf}
  StrCpy $Neu "1"
  ${If} ${FileExists} "$INSTDIR\config.json"
    StrCpy $Neu ""
  ${EndIf}
FunctionEnd

; ---------- Ordner ----------
Function OrdnerSeite
  ${If} $Neu == ""
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "Ordner für Videos" "Wo sollen Clips und Aufnahmen gespeichert werden?"
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateLabel} 0 0 100% 12u "Highlight Clips und Replays:"
  Pop $0
  ${NSD_CreateDirRequest} 0 13u 78% 13u "$Clips"
  Pop $C1
  ${NSD_CreateBrowseButton} 80% 12u 20% 15u "Auswählen"
  Pop $0
  ${NSD_OnClick} $0 WaehleClips
  ${NSD_CreateLabel} 0 40u 100% 12u "Komplette Spielaufnahme (OBS):"
  Pop $0
  ${NSD_CreateDirRequest} 0 53u 78% 13u "$Aufnahmen"
  Pop $C2
  ${NSD_CreateBrowseButton} 80% 52u 20% 15u "Auswählen"
  Pop $0
  ${NSD_OnClick} $0 WaehleAufnahmen
  ${NSD_CreateLabel} 0 80u 100% 24u "Beides lässt sich später in Highlight Desk unter Einstellungen, Zielordner ändern."
  Pop $0
  nsDialogs::Show
FunctionEnd
Function WaehleClips
  Pop $0
  nsDialogs::SelectFolderDialog "Ordner für Clips" "$Clips"
  Pop $0
  ${If} $0 != error
    ${NSD_SetText} $C1 $0
  ${EndIf}
FunctionEnd
Function WaehleAufnahmen
  Pop $0
  nsDialogs::SelectFolderDialog "Ordner für Aufnahmen" "$Aufnahmen"
  Pop $0
  ${If} $0 != error
    ${NSD_SetText} $C2 $0
  ${EndIf}
FunctionEnd
Function OrdnerWeiter
  ${NSD_GetText} $C1 $0
  ${NSD_GetText} $C2 $1
  ${If} $0 == ""
  ${OrIf} $1 == ""
    MessageBox MB_ICONEXCLAMATION "Bitte beide Ordner angeben."
    Abort
  ${EndIf}
  StrCpy $Clips $0
  StrCpy $Aufnahmen $1
FunctionEnd

; ---------- OBS, Handy, Zertifikat ----------
Function ObsSeite
  ${If} $Neu == ""
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "OBS und Handy einrichten" "Die Vorschläge passen für die meisten PCs."
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateLabel} 0 2u 45% 12u "OBS WebSocket Passwort:"
  Pop $0
  ${NSD_CreateText} 46% 0 54% 13u "$ObsPw"
  Pop $C1
  ${NSD_CreateLabel} 0 20u 45% 12u "OBS WebSocket Port:"
  Pop $0
  ${NSD_CreateNumber} 46% 18u 20% 13u "$ObsPort"
  Pop $C2
  ${NSD_CreateLabel} 0 38u 45% 12u "Replaypuffer in Sekunden:"
  Pop $0
  ${NSD_CreateNumber} 46% 36u 20% 13u "$Puffer"
  Pop $C3
  ${NSD_CreateCheckbox} 0 58u 100% 12u "Zugriff von Handy und Tablet im WLAN erlauben (Windows Firewall)"
  Pop $C4
  ${NSD_SetState} $C4 $Firewall
  ${NSD_CreateCheckbox} 0 74u 100% 12u "Zertifikat von Highlight Desk auf diesem PC vertrauen (sonst warnt der Browser)"
  Pop $C5
  ${NSD_SetState} $C5 $Zert
  ${IfNot} ${FileExists} "$PROGRAMFILES64\obs-studio\bin\64bit\obs64.exe"
    ${NSD_CreateCheckbox} 0 90u 100% 12u "OBS Studio fehlt: jetzt aus dem Internet mitinstallieren"
    Pop $9
    ${NSD_SetState} $9 $ObsInst
  ${Else}
    StrCpy $9 ""
  ${EndIf}
  nsDialogs::Show
FunctionEnd
Function ObsWeiter
  ${NSD_GetText} $C1 $0
  ${NSD_GetText} $C2 $1
  ${NSD_GetText} $C3 $2
  StrLen $3 $0
  ${If} $3 < 6
    MessageBox MB_ICONEXCLAMATION "Das Passwort braucht mindestens 6 Zeichen."
    Abort
  ${EndIf}
  ${If} $1 < 1024
  ${OrIf} $1 > 65535
    MessageBox MB_ICONEXCLAMATION "Der Port muss zwischen 1024 und 65535 liegen."
    Abort
  ${EndIf}
  ${If} $2 < 5
  ${OrIf} $2 > 600
    MessageBox MB_ICONEXCLAMATION "Der Replaypuffer muss zwischen 5 und 600 Sekunden liegen."
    Abort
  ${EndIf}
  StrCpy $ObsPw $0
  StrCpy $ObsPort $1
  StrCpy $Puffer $2
  ${NSD_GetState} $C4 $Firewall
  ${NSD_GetState} $C5 $Zert
  ${If} $9 != ""
    ${NSD_GetState} $9 $ObsInst
  ${EndIf}
FunctionEnd

; ---------- ffmpeg ----------
!macro NvencTest EXE
  nsExec::ExecToStack /TIMEOUT=30000 '"${EXE}" -hide_banner -loglevel error -f lavfi -i testsrc=size=1280x720:rate=30 -t 1 -c:v h264_nvenc -preset p1 -f null -'
  Pop $0
  Pop $1
!macroend
Function PruefeFF
  ${If} $FFEmpf != ""
    Return
  ${EndIf}
  ${IfNot} ${Silent}
    Banner::show /NOUNLOAD /set 76 "Prüfe Grafikkarte und ffmpeg ..." "Das dauert nur einige Sekunden."
  ${EndIf}
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\ff-neu"
  File "${FFDIR}\latest\ffmpeg.exe"
  SetOutPath "$PLUGINSDIR\ff-711"
  File "${FFDIR}\7.1.1\ffmpeg.exe"
  SetOutPath "$TEMP"
  StrCpy $FFEmpf "neu"
  !insertmacro NvencTest "$PLUGINSDIR\ff-neu\ffmpeg.exe"
  ${If} $0 == "0"
    StrCpy $FFHinweis "Die NVIDIA Karte funktioniert mit der neuesten Version."
  ${Else}
    !insertmacro NvencTest "$PLUGINSDIR\ff-711\ffmpeg.exe"
    ${If} $0 == "0"
      StrCpy $FFEmpf "711"
      StrCpy $FFHinweis "Die NVIDIA Karte funktioniert auf diesem PC nur mit ffmpeg 7.1.1."
    ${Else}
      StrCpy $FFHinweis "Keine passende NVIDIA Karte gefunden. Der Export nutzt dann eine andere Grafikkarte oder den Prozessor."
    ${EndIf}
  ${EndIf}
  ; Update: das vorhandene ffmpeg bleibt, wenn nichts anderes gewählt wird
  StrCpy $FF $FFEmpf
  ${If} ${FileExists} "$INSTDIR\ffmpeg.exe"
    StrCpy $FF "alt"
  ${EndIf}
  ${IfNot} ${Silent}
    Banner::destroy
  ${EndIf}
FunctionEnd
Function FFSeite
  Call PruefeFF
  !insertmacro MUI_HEADER_TEXT "ffmpeg Version" "Wird für den schnellen Video Export gebraucht."
  nsDialogs::Create 1018
  Pop $0
  StrCpy $1 ""
  StrCpy $2 ""
  ${If} $FFEmpf == "711"
    StrCpy $1 " (empfohlen für diesen PC)"
  ${Else}
    StrCpy $2 " (empfohlen für diesen PC)"
  ${EndIf}
  ${NSD_CreateRadioButton} 10u 4u 90% 12u "ffmpeg 7.1.1$1"
  Pop $C1
  ${NSD_AddStyle} $C1 ${WS_GROUP}
  ${NSD_CreateRadioButton} 10u 20u 90% 12u "ffmpeg neueste Version ${FFLATEST}$2"
  Pop $C2
  StrCpy $C3 ""
  ${If} ${FileExists} "$INSTDIR\ffmpeg.exe"
    ${NSD_CreateRadioButton} 10u 36u 90% 12u "Vorhandenes ffmpeg behalten"
    Pop $C3
  ${EndIf}
  ${If} $FF == "711"
    ${NSD_Check} $C1
  ${ElseIf} $FF == "alt"
  ${AndIf} $C3 != ""
    ${NSD_Check} $C3
  ${Else}
    ${NSD_Check} $C2
  ${EndIf}
  ${NSD_CreateLabel} 0 60u 100% 30u "Ergebnis der Prüfung: $FFHinweis"
  Pop $0
  nsDialogs::Show
FunctionEnd
Function FFWeiter
  StrCpy $FF "neu"
  ${NSD_GetState} $C1 $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $FF "711"
  ${EndIf}
  ${If} $C3 != ""
    ${NSD_GetState} $C3 $0
    ${If} $0 == ${BST_CHECKED}
      StrCpy $FF "alt"
    ${EndIf}
  ${EndIf}
FunctionEnd

; Über die Umgebung statt als Parameter: keine Probleme mit Leerzeichen, Umlauten und Anführungszeichen
!macro Env NAME WERT
  StrCpy $0 "${WERT}"
  System::Call 'kernel32::SetEnvironmentVariable(t "${NAME}", t r0)'
!macroend

Section "Programm"
  SetRegView 64
  Call PruefeFF
  DetailPrint "Programmdateien werden entpackt ..."
  SetDetailsPrint none
  SetOutPath "$PLUGINSDIR\app"
  File /r "${STAGE}\*"
  SetDetailsPrint both
  SetOutPath "$TEMP"
  !insertmacro Env "HD_DEST" "$INSTDIR"
  !insertmacro Env "HD_NEU" "$Neu"
  !insertmacro Env "HD_CLIPS" "$Clips"
  !insertmacro Env "HD_AUFNAHMEN" "$Aufnahmen"
  !insertmacro Env "HD_OBS_PW" "$ObsPw"
  !insertmacro Env "HD_OBS_PORT" "$ObsPort"
  !insertmacro Env "HD_PUFFER" "$Puffer"
  !insertmacro Env "HD_FIREWALL" "$Firewall"
  !insertmacro Env "HD_CERT" "$Zert"
  !insertmacro Env "HD_OBS" "$ObsInst"
  nsExec::ExecToLog '${PS} -File "$PLUGINSDIR\app\install.ps1" -Setup'
  Pop $0
  ${If} $0 != "0"
    ${If} $0 == "2"
      MessageBox MB_ICONSTOP "Python konnte nicht automatisch installiert werden.$\r$\nBitte Python 3.12 von python.org installieren und das Setup nochmal starten." /SD IDOK
    ${Else}
      MessageBox MB_ICONSTOP "Die Installation ist fehlgeschlagen. Einzelheiten stehen in:$\r$\n$TEMP\HighlightDeskSetup.log" /SD IDOK
    ${EndIf}
    SetErrorLevel 1
    Abort "Installation fehlgeschlagen."
  ${EndIf}
  ${If} $FF == "711"
    CopyFiles /SILENT "$PLUGINSDIR\ff-711\ffmpeg.exe" "$INSTDIR\ffmpeg.exe"
  ${ElseIf} $FF == "neu"
    CopyFiles /SILENT "$PLUGINSDIR\ff-neu\ffmpeg.exe" "$INSTDIR\ffmpeg.exe"
  ${EndIf}
  WriteUninstaller "$INSTDIR\Deinstallieren.exe"
  WriteRegStr HKLM "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Deinstallieren.exe"'
SectionEnd

; Über den Explorer, damit Highlight Desk und OBS nicht mit Administratorrechten laufen
Function StartDesk
  Exec '"$WINDIR\explorer.exe" "$INSTDIR\Starten.vbs"'
FunctionEnd

Section "Uninstall"
  SetRegView 64
  ; Nur einen echten Highlight Desk Ordner leeren
  ${IfNot} ${FileExists} "$INSTDIR\start.py"
    MessageBox MB_ICONSTOP "In $INSTDIR liegt kein Highlight Desk. Es wurde nichts gelöscht." /SD IDOK
    Abort
  ${EndIf}
  StrCpy $R9 "behalten"
  MessageBox MB_YESNO|MB_ICONQUESTION "Spielstände, Mannschaften und Einstellungen behalten?$\r$\n(Clips und Aufnahmen im Videos Ordner bleiben immer.)" /SD IDYES IDYES +2
  StrCpy $R9 "alles"
  System::Call 'kernel32::SetEnvironmentVariable(t "HD_DEST", t "$INSTDIR")'
  nsExec::ExecToLog `${PS} -Command "Get-CimInstance Win32_Process | Where-Object { $$_.CommandLine -like '*start.py*' -and $$_.CommandLine -like ('*' + $$env:HD_DEST + '*') } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }; $$c = Join-Path $$env:HD_DEST 'daten\tls\ca.crt'; if (Test-Path $$c) { $$t = (New-Object Security.Cryptography.X509Certificates.X509Certificate2 $$c).Thumbprint; certutil -delstore Root $$t }"`
  Pop $0
  Sleep 800
  nsExec::Exec 'netsh advfirewall firewall delete rule name="Highlight Desk"'
  SetOutPath "$TEMP"
  FindFirst $0 $1 "$INSTDIR\*"
  ${DoWhile} $1 != ""
    StrCpy $2 "weg"
    ${If} $1 == "."
    ${OrIf} $1 == ".."
      StrCpy $2 "bleibt"
    ${EndIf}
    ${If} $R9 == "behalten"
      ${If} $1 == "daten"
      ${OrIf} $1 == "Replays"
      ${OrIf} $1 == "config.json"
        StrCpy $2 "bleibt"
      ${EndIf}
    ${EndIf}
    ${If} $2 == "weg"
      ${If} ${FileExists} "$INSTDIR\$1\*.*"
        RMDir /r "$INSTDIR\$1"
      ${Else}
        Delete "$INSTDIR\$1"
      ${EndIf}
    ${EndIf}
    FindNext $0 $1
  ${Loop}
  FindClose $0
  RMDir "$INSTDIR"
  SetShellVarContext all
  Delete "$DESKTOP\Highlight Desk.lnk"
  Delete "$SMPROGRAMS\Highlight Desk.lnk"
  DeleteRegKey HKLM "${UNINST_KEY}"
SectionEnd
