@echo off
title Highlight Desk
cd /d "%~dp0"
if exist "Highlight Desk.lnk" goto lnkok
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%~dp0Highlight Desk.lnk');$s.TargetPath='%~dp0Highlight Desk.bat';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0highlight-desk.ico';$s.Save()" >nul 2>nul
:lnkok
where py >nul 2>nul && goto usepy
where python >nul 2>nul && goto usepython
echo Python wurde nicht gefunden.
echo Bitte Python installieren (Microsoft Store: "Python 3.12" oder python.org, Haken bei "Add python.exe to PATH").
pause
exit /b
:usepy
py -3 start.py
pause
exit /b
:usepython
python start.py
pause
exit /b
