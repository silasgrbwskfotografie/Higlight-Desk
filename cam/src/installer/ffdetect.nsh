; Hardware-Prüfung und Auswahl der ffmpeg-Version
; Wird vor der Auswahlseite (bzw. im Silent-Modus in der Section) ausgeführt.

!include "WordFunc.nsh"
!include "nsDialogs.nsh"

!define HDREG "Software\HighlightDeskCam\${COMP}"

Var Detected
Var GPU
Var Drv
Var NvLatest
Var Nv711
Var Recommend   ; "7.1.1" oder "latest"
Var Choice      ; "7.1.1" oder "latest"
Var HwDec       ; "cuda", "d3d11va", "cpu"
Var HintText
Var RadioOld
Var RadioNew
Var FFL         ; Pfad ffmpeg neueste (temporär)
Var FF7         ; Pfad ffmpeg 7.1.1 (temporär)

; NVENC-Test mit einer ffmpeg.exe, Ergebnis "1" oder "0" auf dem Stack
!macro NvencTest FF
  nsExec::ExecToStack /TIMEOUT=30000 '"${FF}" -hide_banner -loglevel error -f lavfi -i testsrc=size=1280x720:rate=30 -t 1 -c:v h264_nvenc -preset p1 -tune ull -f null -'
  Pop $0
  Pop $1
  DetailPrint "NVENC-Test (${FF}): Code $0"
  ${If} $0 == "0"
    Push "1"
  ${Else}
    Push "0"
  ${EndIf}
!macroend

; Hardware-Dekodierung testen, Ergebnis "1" oder "0" auf dem Stack
!macro DecTest FF HW
  nsExec::ExecToStack /TIMEOUT=30000 '"${FF}" -hide_banner -loglevel error -hwaccel ${HW} -i "$PLUGINSDIR\test.ts" -f null -'
  Pop $0
  Pop $1
  ${StrStr} $2 "$1" "Failed setup"
  ${StrStr} $3 "$1" "hwaccel initialisation returned error"
  ${StrStr} $4 "$1" "Device creation failed"
  ${If} $0 == "0"
  ${AndIf} $2 == ""
  ${AndIf} $3 == ""
  ${AndIf} $4 == ""
    Push "1"
  ${Else}
    Push "0"
  ${EndIf}
!macroend

Function ReadNvidia
  StrCpy $GPU ""
  StrCpy $Drv ""
  StrCpy $5 "$WINDIR\System32\nvidia-smi.exe"
  ${DisableX64FSRedirection}
  ${IfNot} ${FileExists} "$5"
    StrCpy $5 "$PROGRAMFILES64\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
  ${EndIf}
  ${If} ${FileExists} "$5"
    nsExec::ExecToStack /TIMEOUT=15000 '"$5" --query-gpu=name,driver_version --format=csv,noheader'
    Pop $0
    Pop $1
    ${If} $0 == "0"
      ${WordReplace} "$1" "$\r" "" "+" $1
      ${WordFind} "$1" "$\n" "+1" $1          ; nur die erste Karte
      ${WordFind} "$1" ", " "-1" $Drv
      ${WordFind} "$1" ", " "+1" $GPU
      ${If} $GPU == $1
        StrCpy $Drv ""
      ${EndIf}
    ${EndIf}
  ${EndIf}
  ${EnableX64FSRedirection}
FunctionEnd

Function DetectHardware
  ${If} $Detected == "1"
    Return
  ${EndIf}
  ${IfNot} ${Silent}
    Banner::show /NOUNLOAD /set 76 "Prüfe Grafikkarte und ffmpeg ..." "Das dauert nur einige Sekunden."
  ${EndIf}
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\ff-latest"
  File "..\third_party\ffmpeg\latest\ffmpeg.exe"
  SetOutPath "$PLUGINSDIR\ff-711"
  File "..\third_party\ffmpeg\7.1.1\ffmpeg.exe"
  StrCpy $FFL "$PLUGINSDIR\ff-latest\ffmpeg.exe"
  StrCpy $FF7 "$PLUGINSDIR\ff-711\ffmpeg.exe"

  Call ReadNvidia
  StrCpy $NvLatest "0"
  StrCpy $Nv711 "0"

  ; Update: Wahl übernehmen, wenn Karte und Treiber gleich geblieben sind
  SetRegView 64
  ReadRegStr $6 HKLM "${HDREG}" "Auswahl"
  ReadRegStr $7 HKLM "${HDREG}" "GPU"
  ReadRegStr $8 HKLM "${HDREG}" "Treiber"
  ${If} $6 != ""
  ${AndIf} $7 == $GPU
  ${AndIf} $8 == $Drv
    StrCpy $Choice $6
    ReadRegStr $Recommend HKLM "${HDREG}" "Empfehlung"
    ReadRegStr $HwDec HKLM "${HDREG}" "HwDec"
    ReadRegStr $HintText HKLM "${HDREG}" "Hinweis"
    ${If} $Recommend == ""
      StrCpy $Recommend $6
    ${EndIf}
    StrCpy $HintText "$HintText$\r$\nAuswahl von der vorherigen Installation übernommen (Karte und Treiber unverändert)."
    StrCpy $Detected "1"
    ${IfNot} ${Silent}
      Banner::destroy
    ${EndIf}
    Return
  ${EndIf}

  ${If} $GPU != ""
    DetailPrint "Erkannt: $GPU, Treiber $Drv"
    !insertmacro NvencTest $FFL
    Pop $NvLatest
    ${If} $NvLatest == "0"
      !insertmacro NvencTest $FF7
      Pop $Nv711
    ${EndIf}
    ${If} $NvLatest == "1"
      StrCpy $Recommend "latest"
      StrCpy $HintText "Erkannt: $GPU, Treiber $Drv. NVENC funktioniert mit der neuesten ffmpeg-Version."
    ${ElseIf} $Nv711 == "1"
      StrCpy $Recommend "7.1.1"
      StrCpy $HintText "Erkannt: $GPU, Treiber $Drv. NVENC funktioniert nur mit ffmpeg 7.1.1."
    ${Else}
      StrCpy $Recommend "latest"
      StrCpy $HintText "Erkannt: $GPU, Treiber $Drv. NVENC funktioniert mit keiner Version, es wird ein anderer Encoder genutzt."
    ${EndIf}
  ${Else}
    StrCpy $Recommend "latest"
    StrCpy $HintText "Keine NVIDIA-Karte erkannt. Empfohlen ist die neueste ffmpeg-Version."
  ${EndIf}

!if "${COMP}" == "Empfaenger"
  ; Hardware-Dekodierung mit der empfohlenen Version prüfen
  ${If} $Recommend == "7.1.1"
    StrCpy $9 $FF7
  ${Else}
    StrCpy $9 $FFL
  ${EndIf}
  nsExec::ExecToStack /TIMEOUT=30000 '"$9" -hide_banner -loglevel error -f lavfi -i testsrc=size=1280x720:rate=30 -t 1 -c:v libx264 -preset ultrafast -pix_fmt yuv420p -y "$PLUGINSDIR\test.ts"'
  Pop $0
  Pop $1
  StrCpy $HwDec "cpu"
  ${If} $0 == "0"
    ${If} $GPU != ""
      !insertmacro DecTest $9 cuda
      Pop $0
      ${If} $0 == "1"
        StrCpy $HwDec "cuda"
      ${EndIf}
    ${EndIf}
    ${If} $HwDec == "cpu"
      !insertmacro DecTest $9 d3d11va
      Pop $0
      ${If} $0 == "1"
        StrCpy $HwDec "d3d11va"
      ${EndIf}
    ${EndIf}
  ${EndIf}
  ${If} $HwDec == "cuda"
    StrCpy $HintText "$HintText Hardware-Dekodierung: NVIDIA (CUDA)."
  ${ElseIf} $HwDec == "d3d11va"
    StrCpy $HintText "$HintText Hardware-Dekodierung: Grafikkarte (D3D11)."
  ${Else}
    StrCpy $HintText "$HintText Hardware-Dekodierung nicht verfügbar, es wird die CPU genutzt."
  ${EndIf}
!else
  StrCpy $HwDec ""
!endif

  StrCpy $Choice $Recommend
  StrCpy $Detected "1"
  ${IfNot} ${Silent}
    Banner::destroy
  ${EndIf}
FunctionEnd

; ---------- Auswahlseite ----------
Function FFPage
  Call DetectHardware
  !insertmacro MUI_HEADER_TEXT "ffmpeg-Version" "Welche ffmpeg-Version soll ${PRODUCT} verwenden?"
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  StrCpy $1 "ffmpeg 7.1.1"
  StrCpy $2 "ffmpeg neueste Version (${FFLATEST})"
  ${If} $Recommend == "7.1.1"
    StrCpy $1 "$1 (empfohlen für diesen PC)"
  ${Else}
    StrCpy $2 "$2 (empfohlen für diesen PC)"
  ${EndIf}

  ${NSD_CreateLabel} 0 0 100% 24u "Es werden beide Versionen installiert. Hier wird festgelegt, welche das Programm standardmäßig nutzt. Im Programm kann das unter $\"ffmpeg-Version$\" jederzeit geändert werden."
  Pop $0
  ${NSD_CreateRadioButton} 10u 32u 90% 12u "$1"
  Pop $RadioOld
  ${NSD_AddStyle} $RadioOld ${WS_GROUP}
  ${NSD_CreateRadioButton} 10u 48u 90% 12u "$2"
  Pop $RadioNew
  ${If} $Choice == "7.1.1"
    ${NSD_Check} $RadioOld
  ${Else}
    ${NSD_Check} $RadioNew
  ${EndIf}
  ${NSD_CreateGroupBox} 0 70u 100% 66u "Ergebnis der Prüfung"
  Pop $0
  ${NSD_CreateLabel} 8u 82u 95% 50u "$HintText"
  Pop $0
  nsDialogs::Show
FunctionEnd

Function FFPageLeave
  ${NSD_GetState} $RadioOld $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $Choice "7.1.1"
  ${Else}
    StrCpy $Choice "latest"
  ${EndIf}
FunctionEnd

; Dateien und Ergebnis ablegen (in der Section aufrufen)
Function InstallFFmpeg
  Call DetectHardware
  DetailPrint "Installiere ffmpeg (neueste Version und 7.1.1) ..."
  CreateDirectory "$INSTDIR\ffmpeg\latest"
  CreateDirectory "$INSTDIR\ffmpeg\7.1.1"
  CopyFiles /SILENT "$FFL" "$INSTDIR\ffmpeg\latest"
  CopyFiles /SILENT "$FF7" "$INSTDIR\ffmpeg\7.1.1"
  SetOutPath "$INSTDIR\ffmpeg\latest"
  File "..\third_party\ffmpeg\latest\version.txt"
  ; Altlast aus 1.0.0 bis 1.0.2 entfernen
  Delete "$INSTDIR\ffmpeg\ffmpeg.exe"

  Delete "$INSTDIR\hardware.ini"
  WriteINIStr "$INSTDIR\hardware.ini" "Erkennung" "GPU" "$GPU"
  WriteINIStr "$INSTDIR\hardware.ini" "Erkennung" "Treiber" "$Drv"
  WriteINIStr "$INSTDIR\hardware.ini" "Erkennung" "Empfehlung" "$Recommend"
  WriteINIStr "$INSTDIR\hardware.ini" "Erkennung" "Auswahl" "$Choice"
  WriteINIStr "$INSTDIR\hardware.ini" "Erkennung" "HwDec" "$HwDec"
  SetRegView 64
  WriteRegStr HKLM "${HDREG}" "GPU" "$GPU"
  WriteRegStr HKLM "${HDREG}" "Treiber" "$Drv"
  WriteRegStr HKLM "${HDREG}" "Empfehlung" "$Recommend"
  WriteRegStr HKLM "${HDREG}" "Auswahl" "$Choice"
  WriteRegStr HKLM "${HDREG}" "HwDec" "$HwDec"
  ${WordFind} "$HintText" "$\r$\n" "+1" $0
  WriteRegStr HKLM "${HDREG}" "Hinweis" "$0"
  DetailPrint "ffmpeg-Auswahl: $Choice (Empfehlung: $Recommend)"
FunctionEnd
