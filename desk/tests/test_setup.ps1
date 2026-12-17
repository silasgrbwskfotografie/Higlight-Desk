# Testet das Setup mit Administratorrechten. Laeuft nur auf dem Wegwerf-Rechner von GitHub Actions,
# denn am Ende wird Highlight Desk dort wieder deinstalliert.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Nur fuer GitHub Actions, nicht auf einem echten PC starten.' }
$d = 'C:\Program Files\Highlight Desk'
$key = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDesk'
$log = "$env:TEMP\HighlightDeskSetup.log"
function Setup {
  $p = Start-Process "dist\Highlight-Desk-Setup-$env:VERSION.exe" '/S' -Wait -PassThru
  if ($p.ExitCode) { Get-Content $log; throw "Setup Code $($p.ExitCode)" }
}

Setup
foreach ($f in "$d\start.py", "$d\ffmpeg.exe", "$d\Deinstallieren.exe", "$d\daten\tls\ca.crt", 'C:\Users\Public\Desktop\Highlight Desk.lnk') {
  if (-not (Test-Path $f)) { Get-Content $log; throw "fehlt: $f" }
}
$k = Get-ItemProperty $key
if ($k.DisplayVersion -ne $env:VERSION -or $k.UninstallString -notlike '*Deinstallieren.exe*') { throw 'Eintrag unter Apps stimmt nicht' }
if (-not (Get-NetFirewallRule -DisplayName 'Highlight Desk')) { throw 'Firewall Regel fehlt' }

$c = Get-Content "$d\config.json" -Raw | ConvertFrom-Json
$c.open_browser = $false; $c.obs.enabled = $false; $c.auto_quit = $false
[IO.File]::WriteAllText("$d\config.json", ($c | ConvertTo-Json -Depth 5))
$h = (Get-FileHash "$d\config.json").Hash
Set-Content "$d\daten\merker.txt" 'x'
& wscript.exe "$d\Starten.vbs"
$v = ''
for ($i = 0; $i -lt 30 -and -not $v; $i++) { Start-Sleep 1; try { $v = (Invoke-RestMethod 'http://127.0.0.1:8765/api/auth').version } catch {} }
if ($v -ne $env:VERSION) { Get-Content "$d\daten\server.log" -ErrorAction SilentlyContinue; throw "Programm startet nicht ($v)" }

Setup   # Update ueber das laufende Programm
if ((Get-FileHash "$d\config.json").Hash -ne $h -or -not (Test-Path "$d\daten\merker.txt")) { throw 'Update hat Daten veraendert' }

Start-Process "$d\Deinstallieren.exe" '/S' -Wait
for ($i = 0; $i -lt 30 -and (Test-Path $key); $i++) { Start-Sleep 1 }
$rest = ((Get-ChildItem $d).Name | Sort-Object) -join ','
if ($rest -ne 'config.json,daten' -or (Test-Path $key)) { throw "Deinstallieren unvollstaendig: $rest" }
'Setup in Ordnung'
