; Highlight-Desk Cam Setup (Sender oder Empfänger)
; Aufruf: makensis -DCOMP=Sender -DOTHER=Empfaenger -DEXE="Highlight-Desk Cam Sender.exe" -DICON=..\assets\sender.ico -DVERSION=1.0.0 setup.nsi
Unicode true
SetCompressor /SOLID lzma
ManifestDPIAware true

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "StrFunc.nsh"
${StrStr}

!define PRODUCT "Highlight-Desk Cam ${COMP}"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDeskCam${COMP}"
!define OTHER_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDeskCam${OTHER}"
!define CAMID "HighlightDeskCam"
!define CAMNAME "Highlight-Desk Cam"

Name "${PRODUCT}"
OutFile "..\dist\Highlight-Desk-Cam-${COMP}-Setup-${VERSION}.exe"
InstallDir "$PROGRAMFILES64\Highlight-Desk Cam\${COMP}"
RequestExecutionLevel admin
BrandingText "silasgrbwsk.fotografie"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${PRODUCT}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "CompanyName" "silasgrbwsk.fotografie"
VIAddVersionKey "FileDescription" "${PRODUCT} Setup"
VIAddVersionKey "LegalCopyright" "silasgrbwsk.fotografie"

!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "${PRODUCT} jetzt starten"
!define MUI_WELCOMEPAGE_TITLE "${PRODUCT} ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Dieses Setup installiert ${PRODUCT}.$\r$\n$\r$\nDabei werden zwei ffmpeg-Versionen (neueste und 7.1.1) mitinstalliert, die passende wird nach einer kurzen Prüfung der Grafikkarte vorgeschlagen. Außerdem wird die virtuelle Kamera $\"${CAMNAME}$\" eingerichtet (DirectShow, auf Basis der OBS Virtual Camera) und die Windows-Firewall für das Programm freigegeben.$\r$\n$\r$\n$_CLICK"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
Page custom FFPage FFPageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"

!include "ffdetect.nsh"

Var OldVersion
Var AkDir
Var CamDir
Var LogF
Var CamOK

!macro MoveAside F
  ${If} ${FileExists} "${F}"
    Delete "${F}.alt"
    ClearErrors
    Delete "${F}"
    ${If} ${Errors}
      ClearErrors
      Rename "${F}" "${F}.alt"
      Delete /REBOOTOK "${F}.alt"
      DetailPrint "In Benutzung, beiseite gelegt: ${F}"
    ${EndIf}
  ${EndIf}
!macroend

; führt einen Befehl aus und schreibt Ausgabe ins Protokoll
!macro Log CMD LABEL
  nsExec::ExecToStack '${CMD}'
  Pop $0
  Pop $1
  FileWrite $LogF `> ${LABEL}$\r$\nCode: $0$\r$\n$1$\r$\n$\r$\n`
  DetailPrint `${LABEL}: $0`
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Dieses Programm benötigt ein 64-Bit-Windows."
    Abort
  ${EndIf}
  SetRegView 64
  ReadRegStr $OldVersion HKLM "${UNINST_KEY}" "DisplayVersion"
  ${If} $OldVersion != ""
    ReadRegStr $INSTDIR HKLM "${UNINST_KEY}" "InstallLocation"
    ${If} $INSTDIR == ""
      StrCpy $INSTDIR "$PROGRAMFILES64\Highlight-Desk Cam\${COMP}"
    ${EndIf}
    ${If} $OldVersion == "${VERSION}"
      MessageBox MB_OKCANCEL|MB_ICONQUESTION "${PRODUCT} ${VERSION} ist bereits installiert.$\r$\nErneut installieren (reparieren)?" /SD IDOK IDOK +2
      Abort
    ${Else}
      MessageBox MB_OKCANCEL|MB_ICONINFORMATION "Update gefunden: Version $OldVersion wird auf ${VERSION} aktualisiert.$\r$\nEinstellungen bleiben erhalten." /SD IDOK IDOK +2
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd

; Alte AkVirtualCamera (bis Version 1.0.7) abmelden und entfernen.
; Sie hat auf manchen PCs OBS und Browser zum Absturz gebracht.
Function RemoveAkVCam
  StrCpy $AkDir ""
  SetRegView 64
  ReadRegStr $0 HKLM "SOFTWARE\Webcamoid\VirtualCamera" "installPath"
  ${If} $0 != ""
  ${AndIf} ${FileExists} "$0\x64\AkVirtualCamera.dll"
    StrCpy $AkDir $0
  ${ElseIf} ${FileExists} "$PROGRAMFILES64\AkVirtualCamera\x64\AkVirtualCamera.dll"
    StrCpy $AkDir "$PROGRAMFILES64\AkVirtualCamera"
  ${EndIf}
  ${If} $AkDir == ""
    Return
  ${EndIf}
  DetailPrint "Entferne alte virtuelle Kamera (AkVirtualCamera) ..."
  nsExec::Exec 'taskkill /F /IM AkVCamAssistant.exe'
  ${If} ${FileExists} "$AkDir\x64\AkVCamManager.exe"
    !insertmacro Log '"$AkDir\x64\AkVCamManager.exe" set-loglevel 0' "AkVCamManager set-loglevel 0"
    !insertmacro Log '"$AkDir\x64\AkVCamManager.exe" remove-devices' "AkVCamManager remove-devices"
    !insertmacro Log '"$AkDir\x64\AkVCamManager.exe" update' "AkVCamManager update"
  ${EndIf}
  nsExec::Exec 'taskkill /F /IM AkVCamAssistant.exe'
  !insertmacro Log '"$WINDIR\Sysnative\regsvr32.exe" /u /s "$AkDir\x64\AkVirtualCamera.dll"' "regsvr32 /u AkVirtualCamera x64"
  !insertmacro Log '"$WINDIR\SysWOW64\regsvr32.exe" /u /s "$AkDir\x86\AkVirtualCamera.dll"' "regsvr32 /u AkVirtualCamera x86"
  nsExec::Exec 'sc stop AkVCamAssistant'
  nsExec::Exec 'sc delete AkVCamAssistant'
  !insertmacro MoveAside "$AkDir\x64\AkVirtualCamera.dll"
  !insertmacro MoveAside "$AkDir\x86\AkVirtualCamera.dll"
  RMDir /r /REBOOTOK "$AkDir"
  SetRegView 64
  DeleteRegKey HKLM "SOFTWARE\Webcamoid\VirtualCamera"
  DeleteRegKey /ifempty HKLM "SOFTWARE\Webcamoid"
FunctionEnd

Section "Programm" SecMain
  SectionIn RO
  SetRegView 64
  DetailPrint "Beende laufende Programme ..."
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 500

  SetOutPath "$INSTDIR"
  File "..\build\${EXE}"
  File "..\assets\kein-signal.png"
  File "Kamera-reparieren.bat"
  File "..\dist\Anleitung.txt"
  File "..\dist\Update_Log.txt"
  Call InstallFFmpeg
  SetOutPath "$INSTDIR\Lizenzen"
  File "..\third_party\licenses\*.txt"

  ; ---- virtuelle Kamera "Highlight-Desk Cam" (DirectShow) ----
  ; Gemeinsamer Ordner für Sender und Empfänger.
  FileOpen $LogF "$INSTDIR\setup-kamera.log" w
  Call RemoveAkVCam
  StrCpy $CamDir "$PROGRAMFILES64\Highlight-Desk Cam\Kamera"
  DetailPrint "Installiere virtuelle Kamera nach $CamDir ..."
  nsExec::Exec 'taskkill /F /IM hdcam-vcam-feed.exe'
  Sleep 300
  ; Die Kamera-DLL kann von OBS, Zoom, Teams oder dem Browser geladen sein.
  ; Eine geladene DLL lässt sich umbenennen, aber nicht überschreiben.
  !insertmacro MoveAside "$CamDir\x64\hdcam-vcam.dll"
  !insertmacro MoveAside "$CamDir\x86\hdcam-vcam.dll"
  SetOutPath "$CamDir\x64"
  File "..\third_party\hdvcam\x64\hdcam-vcam.dll"
  File "..\third_party\hdvcam\x64\hdcam-vcam-feed.exe"
  File /oname=placeholder.png "..\assets\kein-signal.png"
  SetOutPath "$CamDir\x86"
  File "..\third_party\hdvcam\x86\hdcam-vcam.dll"
  File /oname=placeholder.png "..\assets\kein-signal.png"
  SetOutPath "$INSTDIR"

  DetailPrint "Registriere Kamera $\"${CAMNAME}$\" ..."
  !insertmacro Log '"$WINDIR\Sysnative\regsvr32.exe" /s "$CamDir\x64\hdcam-vcam.dll"' "regsvr32 x64"
  StrCpy $CamOK $0
  !insertmacro Log '"$WINDIR\SysWOW64\regsvr32.exe" /s "$CamDir\x86\hdcam-vcam.dll"' "regsvr32 x86"
  FileClose $LogF
  ${If} $CamOK != "0"
    MessageBox MB_ICONEXCLAMATION "Die Kamera $\"${CAMNAME}$\" konnte nicht registriert werden.$\r$\nDas Programm funktioniert trotzdem, nur ohne virtuelle Kamera.$\r$\nDetails stehen in setup-kamera.log im Programmordner." /SD IDOK
  ${EndIf}

  ; ---- Firewall ----
  DetailPrint "Firewall-Regel für ${PRODUCT} ..."
  nsExec::ExecToLog 'netsh advfirewall firewall delete rule name="${PRODUCT}"'
  nsExec::ExecToLog 'netsh advfirewall firewall add rule name="${PRODUCT}" dir=in action=allow program="$INSTDIR\${EXE}" enable=yes profile=any'

  ; ---- Verknüpfungen ----
  SetShellVarContext all
  CreateDirectory "$SMPROGRAMS\Highlight-Desk Cam"
  CreateShortCut "$SMPROGRAMS\Highlight-Desk Cam\${PRODUCT}.lnk" "$INSTDIR\${EXE}"
  CreateShortCut "$SMPROGRAMS\Highlight-Desk Cam\Anleitung ${COMP}.lnk" "$INSTDIR\Anleitung.txt"
  CreateShortCut "$SMPROGRAMS\Highlight-Desk Cam\Kamera reparieren (${COMP}).lnk" "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" `-NoProfile -WindowStyle Hidden -Command "Start-Process -Verb RunAs -FilePath '$INSTDIR\Kamera-reparieren.bat'"` "$INSTDIR\${EXE}" 0
  CreateShortCut "$DESKTOP\${PRODUCT}.lnk" "$INSTDIR\${EXE}"

  ; ---- Deinstallation ----
  WriteUninstaller "$INSTDIR\Deinstallieren.exe"
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayName" "${PRODUCT}"
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${UNINST_KEY}" "Publisher" "silasgrbwsk.fotografie"
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKLM "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Deinstallieren.exe"'
  WriteRegDWORD HKLM "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINST_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKLM "${UNINST_KEY}" "EstimatedSize" $0
SectionEnd

Section "Uninstall"
  SetRegView 64
  nsExec::Exec 'taskkill /F /IM "${EXE}"'
  Sleep 500
  nsExec::ExecToLog 'netsh advfirewall firewall delete rule name="${PRODUCT}"'
  ; Kamera nur entfernen, wenn der andere Teil nicht installiert ist
  ReadRegStr $0 HKLM "${OTHER_KEY}" "DisplayVersion"
  ${If} $0 == ""
    StrCpy $CamDir "$PROGRAMFILES64\Highlight-Desk Cam\Kamera"
    nsExec::Exec 'taskkill /F /IM hdcam-vcam-feed.exe'
    nsExec::ExecToLog '"$WINDIR\Sysnative\regsvr32.exe" /u /s "$CamDir\x64\hdcam-vcam.dll"'
    nsExec::ExecToLog '"$WINDIR\SysWOW64\regsvr32.exe" /u /s "$CamDir\x86\hdcam-vcam.dll"'
    RMDir /r /REBOOTOK "$CamDir"
  ${EndIf}
  SetShellVarContext all
  Delete "$SMPROGRAMS\Highlight-Desk Cam\${PRODUCT}.lnk"
  Delete "$SMPROGRAMS\Highlight-Desk Cam\Anleitung ${COMP}.lnk"
  RMDir "$SMPROGRAMS\Highlight-Desk Cam"
  Delete "$DESKTOP\${PRODUCT}.lnk"
  Delete "$INSTDIR\${EXE}"
  Delete "$INSTDIR\kein-signal.png"
  Delete "$INSTDIR\Anleitung.txt"
  Delete "$INSTDIR\Update_Log.txt"
  Delete "$INSTDIR\setup-kamera.log"
  Delete "$INSTDIR\Kamera-reparieren.bat"
  Delete "$SMPROGRAMS\Highlight-Desk Cam\Kamera reparieren (${COMP}).lnk"
  Delete "$INSTDIR\ffmpeg\ffmpeg.exe"
  Delete "$INSTDIR\ffmpeg\latest\ffmpeg.exe"
  Delete "$INSTDIR\ffmpeg\latest\version.txt"
  RMDir "$INSTDIR\ffmpeg\latest"
  Delete "$INSTDIR\ffmpeg\7.1.1\ffmpeg.exe"
  RMDir "$INSTDIR\ffmpeg\7.1.1"
  RMDir "$INSTDIR\ffmpeg"
  Delete "$INSTDIR\hardware.ini"
  Delete "$INSTDIR\Lizenzen\*.txt"
  RMDir "$INSTDIR\Lizenzen"
  Delete "$INSTDIR\Deinstallieren.exe"
  RMDir "$INSTDIR"
  RMDir "$PROGRAMFILES64\Highlight-Desk Cam"
  DeleteRegKey HKLM "${UNINST_KEY}"
  DeleteRegKey HKLM "Software\HighlightDeskCam\${COMP}"
  DeleteRegKey /ifempty HKLM "Software\HighlightDeskCam"
SectionEnd
