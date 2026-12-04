# Lädt von allen Programmen die neueste Version aus dem GitHub Release "aktuell" in den Ordner dist\.
# Ältere Dateien in dist\ werden dabei ersetzt. Start: Rechtsklick > Mit PowerShell ausführen.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # sonst ist Invoke-WebRequest bei großen Dateien sehr langsam
$ziel = Join-Path $PSScriptRoot 'dist'
$rel = Invoke-RestMethod 'https://api.github.com/repos/silasgrbwskfotografie/Higlight-Desk/releases/tags/aktuell'
if (-not $rel.assets) { throw 'Im Release "aktuell" liegen noch keine Dateien.' }
New-Item -ItemType Directory -Force $ziel | Out-Null
# Nur alte Versionen aus dem Release entfernen, eigene Dateien in dist\ bleiben liegen
Get-ChildItem $ziel -File | Where-Object { $_.Name -match '^Highlight-Desk-(Hauptprogramm|Viewer|Cam|Training)-' -and $rel.assets.name -notcontains $_.Name } | Remove-Item
foreach ($a in $rel.assets) {
    $datei = Join-Path $ziel $a.name
    if ((Test-Path $datei) -and (Get-Item $datei).Length -eq $a.size) { Write-Host "aktuell:  $($a.name)"; continue }
    Write-Host "lade:     $($a.name) ($([math]::Round($a.size / 1MB)) MB)"
    Invoke-WebRequest $a.browser_download_url -OutFile "$datei.part"
    Move-Item -Force "$datei.part" $datei
}
Write-Host "Fertig. Alle Dateien liegen in $ziel"
