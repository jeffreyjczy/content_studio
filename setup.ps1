# Content Studio setup: Python packages, the shorts renderer, the shorts skills, shortcuts.
# Run from PowerShell in this folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Output '1/4  Python packages (.venv)'
if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -r requirements.txt

Write-Output '2/4  Shorts renderer (Remotion)'
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js 20+ is needed: winget install OpenJS.NodeJS.LTS' }
Push-Location shorts\render; npm install --no-fund --no-audit; Pop-Location

Write-Output '3/4  Shorts skills (github.com/fahniazz/claude-shorts-skills: cartoon-3d-short, captions)'
$skills = Join-Path $HOME '.claude\skills'
New-Item -ItemType Directory -Force $skills | Out-Null
$tmp = Join-Path $env:TEMP ('shorts-skills-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
git clone -q --depth 1 https://github.com/fahniazz/claude-shorts-skills $tmp
foreach ($s in 'cartoon-3d-short', 'captions') {
    if (Test-Path (Join-Path $skills $s)) { Write-Output "     $s is already installed (left as it is)" }
    else { Copy-Item -Recurse (Join-Path $tmp "skills\$s") (Join-Path $skills $s); Write-Output "     installed $s" }
}
Remove-Item -Recurse -Force $tmp

Write-Output '4/4  Desktop and Start menu shortcuts'
powershell -ExecutionPolicy Bypass -File app\install_shortcut.ps1
Write-Output 'Done. Open Content Studio, then follow Settings -> Get started (docs\SHORTS_SETUP.md has the shorts steps).'
