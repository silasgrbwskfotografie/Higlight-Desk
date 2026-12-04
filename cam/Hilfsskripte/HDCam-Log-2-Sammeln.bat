@echo off
chcp 65001 >nul
set AK=C:\Program Files\AkVirtualCamera
set OUT=%USERPROFILE%\Desktop\hdcam-logs
net session >nul 2>&1 || (echo Bitte mit Rechtsklick "Als Administrator ausfuehren" starten. & pause & exit /b 1)
"%AK%\x64\AkVCamManager.exe" set-loglevel 0
mkdir "%OUT%" >nul 2>&1
copy /Y "%USERPROFILE%\AppData\Local\Temp\AkV*.log" "%OUT%\" >nul 2>&1
copy /Y "%WINDIR%\Temp\AkV*.log" "%OUT%\" >nul 2>&1
tasklist > "%OUT%\prozesse.txt"
dir "%OUT%"
echo Fertig. Protokolle liegen in %OUT%
pause
