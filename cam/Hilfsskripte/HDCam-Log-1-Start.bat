@echo off
chcp 65001 >nul
set AK=C:\Program Files\AkVirtualCamera
net session >nul 2>&1 || (echo Bitte mit Rechtsklick "Als Administrator ausfuehren" starten. & pause & exit /b 1)
del /q "%USERPROFILE%\AppData\Local\Temp\AkV*.log" >nul 2>&1
"%AK%\x64\AkVCamManager.exe" set-loglevel 7
echo Ausfuehrliches Kamera-Protokoll ist AN.
echo Jetzt das Programm (Browser, OBS, Zoom ...) neu starten, die Kamera auswaehlen,
echo bis die Meldung "wird von einer anderen Anwendung genutzt" kommt.
echo Danach HDCam-Log-2-Sammeln.bat als Administrator ausfuehren.
pause
