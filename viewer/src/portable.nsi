; Highlight Desk Viewer · Portable
; Eine einzelne Exe ohne Installation. Beim ersten Start wird das Programm
; einmalig in den Benutzerordner entpackt (ohne Adminrechte), danach startet
; es sofort.
; silasgrbwsk. Fotografie

Unicode true
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!ifndef VERSION
  !define VERSION "1.0.1"
!endif
!define APPNAME "Highlight Desk Viewer"
!define EXE "Highlight Desk Viewer.exe"
!define COMPANY "silasgrbwsk. Fotografie"

Name "${APPNAME}"
Caption "${APPNAME}"
OutFile "${OUTDIR}\Highlight-Desk-Viewer-Portable-${VERSION}.exe"
Icon "build\icon.ico"
RequestExecutionLevel user
SilentInstall silent
SetCompressor /SOLID lzma
SetCompressorDictSize 64
AutoCloseWindow true

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1031 "ProductName" "${APPNAME}"
VIAddVersionKey /LANG=1031 "CompanyName" "${COMPANY}"
VIAddVersionKey /LANG=1031 "FileDescription" "${APPNAME}"
VIAddVersionKey /LANG=1031 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1031 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1031 "LegalCopyright" "${COMPANY}"
VIAddVersionKey /LANG=1031 "OriginalFilename" "Highlight-Desk-Viewer-Portable-${VERSION}.exe"

LoadLanguageFile "${NSISDIR}\Contrib\Language files\German.nlf"

Section
  StrCpy $0 "$LOCALAPPDATA\${APPNAME}\Programm\${VERSION}"
  ${GetParameters} $1

  ${IfNot} ${FileExists} "$0\fertig.txt"
    Banner::show /NOUNLOAD /set 76 "${APPNAME} ${VERSION}" "Wird beim ersten Start vorbereitet ..."
    ; ältere Versionen entfernen (laufende Dateien bleiben einfach liegen)
    RMDir /r "$LOCALAPPDATA\${APPNAME}\Programm"
    SetOutPath "$0"
    File /r "${STAGE}\*.*"
    FileOpen $2 "$0\fertig.txt" w
    FileWrite $2 "${VERSION}"
    FileClose $2
    Banner::destroy
  ${EndIf}

  ${IfNot} ${FileExists} "$0\${EXE}"
    MessageBox MB_ICONSTOP "Der ${APPNAME} konnte nicht vorbereitet werden.$\r$\nBitte prüfen, ob auf Laufwerk C: genug Platz frei ist (ca. 400 MB)."
    Delete "$0\fertig.txt"
    Abort
  ${EndIf}

  SetOutPath "$0"
  Exec '"$0\${EXE}" $1'
SectionEnd
