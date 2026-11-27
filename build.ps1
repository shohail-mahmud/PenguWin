# Build a single-file Windows .exe with PyInstaller.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1
#
# Output: dist\PenguWin.exe  (one file, no console window, data/ bundled)

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

python -m pip install --quiet --require-hashes -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# Add an icon: put app.ico next to this script (optional).
$iconArgs = @()
if (Test-Path "app.ico") { $iconArgs = @("--icon", "app.ico") }

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name PenguWin `
    --add-data "data;data" `
    --add-data "assets;assets" `
    --add-data "LICENSE;." `
    --add-data "NOTICES.md;." `
    --add-data "BUILD-PROVENANCE.md;." `
    @iconArgs `
    main.py

if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host ""
Write-Host "Built: dist\PenguWin.exe" -ForegroundColor Green
Write-Host "Note: it is unsigned, so Windows SmartScreen may warn on first run."
Write-Host "For distribution, sign it:" -ForegroundColor Yellow
Write-Host '  signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /a dist\PenguWin.exe'
