@echo off
chcp 65001 >nul
set OUT=%~dp0hdcam-test.txt
set AK=C:\Program Files\AkVirtualCamera
set FF=C:\Program Files\Highlight-Desk Cam\Empfaenger\ffmpeg\7.1.1\ffmpeg.exe
echo Highlight-Desk Cam Test %date% %time% > "%OUT%"
echo ===== ffmpeg Geraete ===== >> "%OUT%"
"%FF%" -hide_banner -list_devices true -f dshow -i dummy >> "%OUT%" 2>&1
echo ===== Formate der Kamera ===== >> "%OUT%"
"%FF%" -hide_banner -list_options true -f dshow -i "video=Highlight-Desk Cam" >> "%OUT%" 2>&1
echo ===== Bildtest ===== >> "%OUT%"
start "" /b cmd /c ""%FF%" -hide_banner -loglevel error -re -f lavfi -i testsrc2=s=1280x720:r=30 -t 15 -pix_fmt bgr0 -f rawvideo - | "%AK%\x64\AkVCamManager.exe" stream HighlightDeskCam BGRX 1280 720 2>>"%~dp0hdcam-stream.txt""
timeout /t 4 >nul
"%FF%" -hide_banner -f dshow -i "video=Highlight-Desk Cam" -frames:v 30 -update 1 -y "%~dp0hdcam-testbild.png" >> "%OUT%" 2>&1
echo Bildtest Code %errorlevel% >> "%OUT%"
echo ===== Prozesse ===== >> "%OUT%"
tasklist | findstr /I "AkVCam obs64 Zoom Teams chrome msedge" >> "%OUT%"
timeout /t 12 >nul
echo Fertig.
