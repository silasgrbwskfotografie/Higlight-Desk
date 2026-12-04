@echo off
chcp 65001 >nul
rem Highlight-Desk Cam: virtuelle Kamera pruefen und reparieren (als Administrator)
set K=C:\Program Files\Highlight-Desk Cam\Kamera
set OUT=%USERPROFILE%\Desktop\hdcam-kamera-bericht.txt
net session >nul 2>&1 || (echo Bitte mit Rechtsklick "Als Administrator ausfuehren" starten. & pause & exit /b 1)
echo Highlight-Desk Cam Kamera-Bericht %date% %time% > "%OUT%"
ver >> "%OUT%"
if not exist "%K%\x64\hdcam-vcam.dll" (echo Kamera-Dateien fehlen: %K% >> "%OUT%" & echo Kamera-Dateien fehlen. Bitte Setup erneut ausfuehren. & start notepad "%OUT%" & pause & exit /b 1)
echo Pruefe und repariere die Kamera ...
if exist "C:\Program Files\AkVirtualCamera" (
  echo Alte AkVirtualCamera gefunden, wird abgemeldet >> "%OUT%"
  taskkill /F /IM AkVCamAssistant.exe >nul 2>&1
  "%WINDIR%\System32\regsvr32.exe" /u /s "C:\Program Files\AkVirtualCamera\x64\AkVirtualCamera.dll"
  "%WINDIR%\SysWOW64\regsvr32.exe" /u /s "C:\Program Files\AkVirtualCamera\x86\AkVirtualCamera.dll"
)
"%WINDIR%\System32\regsvr32.exe" /s "%K%\x64\hdcam-vcam.dll"
echo regsvr32 x64 Code %errorlevel% >> "%OUT%"
"%WINDIR%\SysWOW64\regsvr32.exe" /s "%K%\x86\hdcam-vcam.dll"
echo regsvr32 x86 Code %errorlevel% >> "%OUT%"
echo ===== Windows DirectShow-Kameras ===== >> "%OUT%"
reg query "HKCR\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance" /s /v FriendlyName >> "%OUT%" 2>&1
echo ===== ffmpeg sieht ===== >> "%OUT%"
for %%D in ("C:\Program Files\Highlight-Desk Cam\Sender" "C:\Program Files\Highlight-Desk Cam\Empfaenger") do if exist "%%~D\ffmpeg\7.1.1\ffmpeg.exe" "%%~D\ffmpeg\7.1.1\ffmpeg.exe" -hide_banner -list_devices true -f dshow -i dummy >> "%OUT%" 2>&1
echo Fertig. Bericht: %OUT%
start notepad "%OUT%"
pause
