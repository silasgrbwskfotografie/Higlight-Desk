@echo off
chcp 65001 >nul
set OUT=%USERPROFILE%\Desktop\hdcam-diagnose.txt
set M=C:\Program Files\AkVirtualCamera\x64\AkVCamManager.exe
set M86=C:\Program Files\AkVirtualCamera\x86\AkVCamManager.exe
echo Highlight-Desk Cam Diagnose %date% %time% > "%OUT%"
net session >nul 2>&1 && (echo Admin: ja >> "%OUT%") || (echo Admin: NEIN, bitte mit Rechtsklick "Als Administrator ausfuehren" >> "%OUT%")
ver >> "%OUT%"
echo. >> "%OUT%"
echo ===== devices ===== >> "%OUT%"
"%M%" devices >> "%OUT%" 2>&1
echo ===== system-api ===== >> "%OUT%"
"%M%" system-api >> "%OUT%" 2>&1
echo ===== loglevel 7 + update x64 ===== >> "%OUT%"
del /q "%TEMP%\AkVirtualCamera*.log" "%TEMP%\AkVCam*.log" >nul 2>&1
"%M%" set-loglevel 7 >> "%OUT%" 2>&1
"%M%" update >> "%OUT%" 2>&1
echo Code %errorlevel% >> "%OUT%"
echo ===== update x86 ===== >> "%OUT%"
"%M86%" update >> "%OUT%" 2>&1
echo Code %errorlevel% >> "%OUT%"
"%M%" set-loglevel 0 >nul 2>&1
echo ===== Registrierte DirectShow-Kameras 64 Bit ===== >> "%OUT%"
reg query "HKCR\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance" /s /v FriendlyName >> "%OUT%" 2>&1
echo ===== Registrierte DirectShow-Kameras 32 Bit ===== >> "%OUT%"
reg query "HKLM\SOFTWARE\WOW6432Node\Classes\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance" /s /v FriendlyName >> "%OUT%" 2>&1
echo ===== AkVCam Registry ===== >> "%OUT%"
reg query "HKLM\SOFTWARE\Webcamoid\VirtualCamera" /s >> "%OUT%" 2>&1
echo ===== ffmpeg DirectShow-Geraete ===== >> "%OUT%"
"C:\Program Files\Highlight-Desk Cam\Sender\ffmpeg\7.1.1\ffmpeg.exe" -hide_banner -list_devices true -f dshow -i dummy >> "%OUT%" 2>&1
"C:\Program Files\Highlight-Desk Cam\Empfaenger\ffmpeg\7.1.1\ffmpeg.exe" -hide_banner -list_devices true -f dshow -i dummy >> "%OUT%" 2>&1
echo ===== Windows Defender Blockierungen ===== >> "%OUT%"
powershell -NoProfile -Command "Get-WinEvent -LogName 'Microsoft-Windows-CodeIntegrity/Operational' -MaxEvents 30 -ErrorAction SilentlyContinue | Where-Object {$_.Message -match 'AkV'} | Format-List TimeCreated,Message" >> "%OUT%" 2>&1
echo ===== AkVCam Logs ===== >> "%OUT%"
for %%F in ("%TEMP%\AkVirtualCamera*.log" "%TEMP%\AkVCam*.log") do (echo --- %%F >> "%OUT%" & type "%%F" >> "%OUT%" 2>&1)
echo Fertig. Ergebnis: %OUT%
start notepad "%OUT%"
pause
