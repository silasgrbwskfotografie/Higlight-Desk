@echo off
chcp 65001 >nul
rem Schaltet die virtuelle Kamera "Highlight-Desk Cam" ab (Registrierung entfernen).
set AK=C:\Program Files\AkVirtualCamera
net session >nul 2>&1 || (echo Bitte mit Rechtsklick "Als Administrator ausfuehren" starten. & pause & exit /b 1)
taskkill /F /IM AkVCamManager.exe >nul 2>&1
taskkill /F /IM AkVCamAssistant.exe >nul 2>&1
"%WINDIR%\System32\regsvr32.exe" /s /u "%AK%\x64\AkVirtualCamera.dll"
echo x64 abgemeldet: Code %errorlevel%
"%WINDIR%\SysWOW64\regsvr32.exe" /s /u "%AK%\x86\AkVirtualCamera.dll"
echo x86 abgemeldet: Code %errorlevel%
reg delete "HKCR\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance\{F64EF569-BCE8-F5D6-04F8-60C300BF7BE1}" /f >nul 2>&1
reg delete "HKCR\CLSID\{F64EF569-BCE8-F5D6-04F8-60C300BF7BE1}" /f >nul 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Classes\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance\{F64EF569-BCE8-F5D6-04F8-60C300BF7BE1}" /f >nul 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Classes\CLSID\{F64EF569-BCE8-F5D6-04F8-60C300BF7BE1}" /f >nul 2>&1
echo.
echo Highlight-Desk Cam ist abgeschaltet. Bitte Browser, OBS, Zoom usw. neu starten.
echo Die anderen Kameras sollten wieder erscheinen.
echo Wieder einschalten: Startmenue "Kamera reparieren (Empfaenger)".
pause
