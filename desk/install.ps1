# Highlight Desk Installation (Windows 10 und 11) nach C:\Program Files
$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  Write-Host 'Fuer C:\Program Files werden Administratorrechte gebraucht. Bitte im Windows Fenster mit Ja bestaetigen ...' -ForegroundColor Yellow
  try { Start-Process powershell -Verb RunAs -Wait -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"') }
  catch { Write-Host 'Ohne Administratorrechte ist keine Installation nach Program Files moeglich.' -ForegroundColor Red }
  exit
}
$src  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ver  = ''
try { $ver = (Get-Content (Join-Path $src 'VERSION.txt') -ErrorAction Stop | Select-Object -First 1).Trim() } catch {}
$dest = Join-Path $env:ProgramFiles 'Highlight Desk'
$old  = Join-Path $env:LOCALAPPDATA 'Highlight Desk'

Write-Host ''
Write-Host '=============================================' -ForegroundColor Green
Write-Host "  Highlight Desk $ver  -  Installation" -ForegroundColor Green
Write-Host '=============================================' -ForegroundColor Green
Write-Host "Installationsordner: $dest"
Write-Host ''

function Test-Py($p) {
  if (-not $p -or -not (Test-Path $p)) { return $false }
  try { & $p -c "import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)" 2>$null; return ($LASTEXITCODE -eq 0) } catch { return $false }
}
function Find-Pythonw {
  $c = @()
  $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
  if ($cmd) { $c += $cmd.Source }
  $py = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($py) {
    try { $p = (& py -3 -c "import sys;print(sys.executable)" 2>$null); if ($p) { $c += (Join-Path (Split-Path $p) 'pythonw.exe') } } catch {}
  }
  foreach ($g in @("$env:LOCALAPPDATA\Programs\Python\Python3*\pythonw.exe", "$env:ProgramFiles\Python3*\pythonw.exe")) {
    $c += (Get-ChildItem $g -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $_.FullName })
  }
  foreach ($p in $c) { if (Test-Py $p) { return $p } }
  return $null
}

# 1. Python
Write-Host '[1/6] Python pruefen ...'
$pyw = Find-Pythonw
if (-not $pyw) {
  Write-Host '      Python fehlt. Es wird jetzt automatisch installiert ...' -ForegroundColor Yellow
  $wg = Get-Command winget.exe -ErrorAction SilentlyContinue
  if ($wg) {
    try { & winget install -e --id Python.Python.3.12 --scope machine --silent --accept-package-agreements --accept-source-agreements } catch {}
    $pyw = Find-Pythonw
  }
  if (-not $pyw) {
    Write-Host ''
    Write-Host 'Python konnte nicht automatisch installiert werden.' -ForegroundColor Red
    Write-Host 'Bitte Python 3.12 von python.org installieren (Haken bei "Add python.exe to PATH") und diese Installation danach nochmal starten.'
    Start-Process 'https://www.python.org/downloads/'
    exit 1
  }
}
Write-Host "      OK: $pyw" -ForegroundColor Green

# 2. laufende Version beenden
Write-Host '[2/6] Laufendes Programm beenden ...'
try {
  Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like '*start.py*' -and $_.CommandLine -like '*Highlight Desk*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Milliseconds 800
} catch {}

# 3. Dateien kopieren (Daten, Replays und config.json bleiben bei Updates erhalten)
Write-Host '[3/6] Programmdateien kopieren ...'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
if ((Resolve-Path $src).Path -ne (Resolve-Path $dest).Path) {
  $null = & robocopy $src $dest /E /XD daten Replays __pycache__ /XF config.json "Highlight Desk.lnk" /NFL /NDL /NJH /NJS /NP
  if ($LASTEXITCODE -ge 8) { Write-Host 'Kopieren fehlgeschlagen.' -ForegroundColor Red; exit 1 }
  if (-not (Test-Path (Join-Path $dest 'config.json')) -and (Test-Path (Join-Path $src 'config.json'))) { Copy-Item (Join-Path $src 'config.json') $dest }
}
$global:LASTEXITCODE = 0
# Alte Installation (frueherer Ordner AppData) uebernehmen
if ((Test-Path $old) -and ((Resolve-Path $old).Path -ne (Resolve-Path $dest).Path)) {
  Write-Host '      Daten der alten Installation werden uebernommen ...'
  foreach ($d in 'daten','Replays') { if ((Test-Path (Join-Path $old $d)) -and -not (Test-Path (Join-Path $dest $d))) { Copy-Item (Join-Path $old $d) $dest -Recurse -Force } }
  if (Test-Path (Join-Path $old 'config.json')) { Copy-Item (Join-Path $old 'config.json') (Join-Path $dest 'config.json') -Force }
  Remove-Item $old -Recurse -Force -ErrorAction SilentlyContinue
  Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Highlight Desk.lnk') -Force -ErrorAction SilentlyContinue
  Remove-Item (Join-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs" 'Highlight Desk.lnk') -Force -ErrorAction SilentlyContinue
  Remove-Item 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDesk' -Recurse -Force -ErrorAction SilentlyContinue
}
# Alle Benutzer duerfen im Ordner schreiben (Spielstaende, Einstellungen, Logos)
& icacls $dest /grant '*S-1-5-32-545:(OI)(CI)M' /T /C /Q | Out-Null
$global:LASTEXITCODE = 0

# 4. Starter ohne schwarzes Fenster
Write-Host '[4/6] Starter und Verknuepfungen anlegen ...'
$vbs = @"
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "$dest"
sh.Run """$pyw"" ""$dest\start.py"" --hidden", 0, False
"@
$enc = [System.Text.Encoding]::GetEncoding([Globalization.CultureInfo]::CurrentCulture.TextInfo.ANSICodePage)
[System.IO.File]::WriteAllText((Join-Path $dest 'Starten.vbs'), $vbs, $enc)

$ws = New-Object -ComObject WScript.Shell
$links = @(
  (Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'Highlight Desk.lnk'),
  (Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'Highlight Desk.lnk')
)
foreach ($l in $links) {
  $s = $ws.CreateShortcut($l)
  $s.TargetPath = (Join-Path $env:WINDIR 'System32\wscript.exe')
  $s.Arguments = '"' + (Join-Path $dest 'Starten.vbs') + '"'
  $s.WorkingDirectory = $dest
  $s.IconLocation = (Join-Path $dest 'highlight-desk.ico')
  $s.Description = 'Highlight Desk starten'
  $s.Save()
}

# Eintrag unter "Apps und Features"
try {
  $k = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\HighlightDesk'
  New-Item -Path $k -Force | Out-Null
  Set-ItemProperty $k DisplayName 'Highlight Desk'
  Set-ItemProperty $k DisplayVersion $ver
  Set-ItemProperty $k Publisher 'Silas Grabowski | Fotografie'
  Set-ItemProperty $k InstallLocation $dest
  Set-ItemProperty $k DisplayIcon (Join-Path $dest 'highlight-desk.ico')
  Set-ItemProperty $k UninstallString ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $dest 'uninstall.ps1') + '"')
  Set-ItemProperty $k NoModify 1 -Type DWord
  Set-ItemProperty $k NoRepair 1 -Type DWord
} catch {}

# 5. ffmpeg (optional, macht den Video Export schnell)
Write-Host '[5/6] ffmpeg (schneller Video Export) ...'
$hasFf = (Test-Path (Join-Path $dest 'ffmpeg.exe')) -or [bool](Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)
if ($hasFf) { Write-Host '      schon vorhanden.' -ForegroundColor Green }
else {
  $a = Read-Host '      ffmpeg jetzt automatisch installieren? (J/N)'
  if ($a -match '^[jJyY]') {
    $wg = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($wg) {
      try { & winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements } catch {}
      $f = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($f) { Copy-Item $f.FullName (Join-Path $dest 'ffmpeg.exe') -Force; Write-Host '      ffmpeg installiert.' -ForegroundColor Green }
      else { Write-Host '      ffmpeg wurde nicht gefunden. Der Export laeuft trotzdem, nur langsamer.' -ForegroundColor Yellow }
    } else { Write-Host '      winget fehlt, ffmpeg bitte von Hand in den Programmordner legen (siehe LIESMICH.txt).' -ForegroundColor Yellow }
  }
}

# 6. Handy im WLAN freigeben (optional)
Write-Host '[6/6] Handy-Zugriff im WLAN ...'
$port = 8765
try { $cfg = Get-Content (Join-Path $dest 'config.json') -Raw | ConvertFrom-Json; if ($cfg.port) { $port = [int]$cfg.port } } catch {}
$a = Read-Host "      Den Zugriff vom Handy im selben WLAN freigeben (Port $port, ? (J/N)"
if ($a -match '^[jJyY]') {
  try {
    & netsh advfirewall firewall delete rule name='Highlight Desk' | Out-Null
    & netsh advfirewall firewall add rule name='Highlight Desk' dir=in action=allow protocol=TCP localport=$port profile=private,domain | Out-Null
    Write-Host '      Freigabe eingerichtet.' -ForegroundColor Green
  } catch { Write-Host '      Freigabe wurde nicht eingerichtet.' -ForegroundColor Yellow }
}

Write-Host ''
Write-Host 'Fertig! Highlight Desk liegt jetzt auf dem Desktop und im Startmenue.' -ForegroundColor Green
Write-Host 'Die Daten (Spielstaende, Vereine, Replays) bleiben bei Updates erhalten.'
Write-Host ''
$a = Read-Host 'Highlight Desk jetzt starten? (J/N)'
if ($a -match '^[jJyY]') { Start-Process explorer.exe -ArgumentList ('"' + (Join-Path $dest 'Starten.vbs') + '"') }
$null = Read-Host 'Enter zum Schliessen'
