# Highlight Desk deinstallieren
$ErrorActionPreference = 'SilentlyContinue'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  Write-Host 'Fuer C:\Program Files werden Administratorrechte gebraucht. Bitte im Windows Fenster mit Ja bestaetigen ...' -ForegroundColor Yellow
  try { Start-Process powershell -Verb RunAs -Wait -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"') }
  catch { Write-Host 'Ohne Administratorrechte kann Highlight Desk nicht entfernt werden.' -ForegroundColor Red }
  exit
}
$dest = Join-Path $env:ProgramFiles 'Highlight Desk'
Write-Host ''
Write-Host 'Highlight Desk wird deinstalliert.' -ForegroundColor Yellow
$a = Read-Host 'Sicher? (J/N)'
if ($a -notmatch '^[jJyY]') { Write-Host 'Abgebrochen.'; exit 0 }
$keep = Read-Host 'Spielstaende, Vereine, Replays und Einstellungen behalten? (J/N, empfohlen: J)'

Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*start.py*' -and $_.CommandLine -like '*Highlight Desk*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep -Milliseconds 800

Remove-Item (Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'Highlight Desk.lnk') -Force
Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Highlight Desk.lnk') -Force
Remove-Item (Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'Highlight Desk.lnk') -Force
Remove-Item 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDesk' -Recurse -Force

$cmd = Join-Path $env:TEMP 'hd-remove.cmd'
if ($keep -match '^[jJyY]') {
  $lines = @('@echo off', 'timeout /t 2 /nobreak >nul', "for /d %%D in (`"$dest\*`") do (if /i not `"%%~nxD`"==`"daten`" if /i not `"%%~nxD`"==`"Replays`" rmdir /s /q `"%%D`")",
             "for %%F in (`"$dest\*`") do (if /i not `"%%~nxF`"==`"config.json`" del /q `"%%F`")")
} else {
  $lines = @('@echo off', 'timeout /t 2 /nobreak >nul', "rmdir /s /q `"$dest`"")
}
Set-Content -Path $cmd -Value $lines -Encoding ASCII
Start-Process cmd -ArgumentList "/c `"$cmd`"" -WindowStyle Hidden
Write-Host ''
Write-Host 'Highlight Desk wurde entfernt.' -ForegroundColor Green
if ($keep -match '^[jJyY]') { Write-Host "Deine Daten liegen weiter in: $dest" }
Write-Host 'Eine Windows Firewall Regel (falls angelegt) kannst du in der Systemsteuerung entfernen.'
$null = Read-Host 'Enter zum Schliessen'
