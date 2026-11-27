# Source-code bootstrap for Windows developers.
# The first-run GUI downloads Debian and may request administrator approval
# to set up WSL. The packaged executable does not need a Python installation.
# Run: powershell -ExecutionPolicy Bypass -File setup.ps1

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

function Fail($msg) {
    Write-Host ""
    Write-Host "  $msg" -ForegroundColor Red
    Write-Host ""
    exit 1
}

Write-Host ""
Write-Host "  PenguWin - setup" -ForegroundColor Cyan
Write-Host "  ---------------------"

# --- Python ---------------------------------------------------------------
$py = $null
foreach ($cand in @('python', 'py')) {
    try {
        $v = & $cand -c "import sys;print('%d.%d'%sys.version_info[:2])" 2>$null
        if ($v) { $py = $cand; break }
    } catch { }
}

if (-not $py) {
    Write-Host ""
    Write-Host "  Python 3.10+ was not found." -ForegroundColor Yellow
    Write-Host "  Install it with one of these, then run this script again:"
    Write-Host ""
    Write-Host "    winget install -e --id Python.Python.3.12" -ForegroundColor White
    Write-Host "    https://www.python.org/downloads/windows/" -ForegroundColor White
    Write-Host ""
    Write-Host "  (Tick 'Add python.exe to PATH' in the installer.)"
    exit 1
}

$ver = & $py -c "import sys;print('%d.%d'%sys.version_info[:2])"
$major, $minor = $ver.Split('.')
if ([int]$major -lt 3 -or ([int]$major -eq 3 -and [int]$minor -lt 10)) {
    Fail "Python $ver found, but 3.10 or newer is required."
}
Write-Host "  Python $ver ... OK" -ForegroundColor Green

# On first run the GUI asks permission to download Debian, prepares WSL
# using a Windows UAC prompt if required, and resumes setup after restart.
Write-Host "  Starting PenguWin setup..." -ForegroundColor Cyan
& $py main.py
exit $LASTEXITCODE
