# Builds the installable Content Studio folder, then (if Inno Setup is installed) the installer.
#
#   powershell -ExecutionPolicy Bypass -File tools\build.ps1 [-Version 0.1.0] [-NoInstaller]
#
# Output:
#   build\ContentStudio\python\   a private Python (copied from the base interpreter of .venv)
#                                   with every dependency from requirements.txt
#   build\ContentStudio\app\      the app and pipeline (git-tracked files only)
#   build\ContentStudio\app\bin\  ffmpeg + ffprobe (copied from the ffmpeg this PC uses)
#   build\ContentStudio-<ver>-setup.exe   when Inno Setup 6 (ISCC.exe) is found
#
# The app's YouTube sign-in client (app\highlights\youtube_client.json) is never in git. Put the
# "Desktop app" OAuth client of the app's Google Cloud project there before building, or the
# installed app offers only "use your own client file". See docs\PUBLISHING.md.
param(
    [string]$Version = "0.1.0",
    [switch]$NoInstaller
)
$ErrorActionPreference = 'Stop'
$root  = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$build = Join-Path $root 'build'
$dist  = Join-Path $build 'ContentStudio'
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) { throw "Missing $venvPy (create the .venv first, see requirements.txt)" }

function Step($m) { Write-Host "`n== $m" -ForegroundColor Cyan }

Step "Clean $dist"
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
New-Item -ItemType Directory -Force $dist | Out-Null

# ---------------------------------------------------------------- Python
Step "Private Python"
$base = (& $venvPy -c "import sys; print(sys.base_prefix)").Trim()
$pyDir = Join-Path $dist 'python'
New-Item -ItemType Directory -Force $pyDir | Out-Null
foreach ($f in 'python.exe', 'pythonw.exe', 'python3.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt') {
    $src = Join-Path $base $f
    if (Test-Path $src) { Copy-Item $src $pyDir }
}
Get-ChildItem $base -Filter 'python3*.dll' | Copy-Item -Destination $pyDir
Copy-Item (Join-Path $base 'DLLs') (Join-Path $pyDir 'DLLs') -Recurse
# standard library without its tests, IDLE, tkinter and the base install's own packages
$skip = @('site-packages', 'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', '__pycache__')
New-Item -ItemType Directory -Force (Join-Path $pyDir 'Lib') | Out-Null
Get-ChildItem (Join-Path $base 'Lib') | Where-Object { $skip -notcontains $_.Name } |
    Copy-Item -Destination (Join-Path $pyDir 'Lib') -Recurse
Get-ChildItem (Join-Path $pyDir 'DLLs') -Filter '_tkinter*' | Remove-Item -Force
Get-ChildItem (Join-Path $pyDir 'DLLs') -Filter 't*86t.dll' | Remove-Item -Force -ErrorAction SilentlyContinue

Step "Dependencies (requirements.txt)"
$site = Join-Path $pyDir 'Lib\site-packages'
& $venvPy -m pip install --disable-pip-version-check --no-warn-script-location -q `
    --target $site -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE) { throw "pip install failed" }
Get-ChildItem $site -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
Remove-Item -Recurse -Force (Join-Path $site 'bin') -ErrorAction SilentlyContinue

# ---------------------------------------------------------------- app
Step "App files (git-tracked)"
$app = Join-Path $dist 'app'
Push-Location $root
try {
    $files = git ls-files
    if ($LASTEXITCODE) { throw "git ls-files failed" }
} finally { Pop-Location }
foreach ($f in $files) {
    if ($f -like 'tools/*' -or $f -like 'docs/*' -or $f -like '.gitignore') { continue }
    $dst = Join-Path $app $f
    New-Item -ItemType Directory -Force (Split-Path -Parent $dst) | Out-Null
    Copy-Item (Join-Path $root $f) $dst
}
$client = Join-Path $root 'app\highlights\youtube_client.json'
if (Test-Path $client) {
    Copy-Item $client (Join-Path $app 'app\highlights\youtube_client.json')
    $ssClient = Join-Path $root 'app\shorts\youtube_client.json'
    if (Test-Path $ssClient) { Copy-Item $ssClient (Join-Path $app 'app\shorts\youtube_client.json') }
    Write-Host "  YouTube sign-in client included"
} else {
    Write-Warning "app\highlights\youtube_client.json is missing: the installed app can't offer 'Sign in with Google' (see docs\PUBLISHING.md)"
}
Set-Content -Path (Join-Path $app 'VERSION') -Value $Version -Encoding ascii

Step "ffmpeg"
$ffdir = (& $venvPy -c "import sys; sys.path.insert(0, r'$root'); import paths; print(paths.BIN)").Trim()
if (-not (Test-Path (Join-Path $ffdir 'ffmpeg.exe'))) { throw "ffmpeg not found ($ffdir)" }
$bin = Join-Path $app 'bin'
New-Item -ItemType Directory -Force $bin | Out-Null
Copy-Item (Join-Path $ffdir 'ffmpeg.exe'), (Join-Path $ffdir 'ffprobe.exe') $bin
$ffroot = Split-Path -Parent $ffdir
foreach ($f in 'LICENSE', 'LICENSE.txt', 'README.txt') {
    if (Test-Path (Join-Path $ffroot $f)) { Copy-Item (Join-Path $ffroot $f) (Join-Path $bin "ffmpeg-$f") }
}
Set-Content -Path (Join-Path $bin 'ffmpeg-SOURCE.txt') -Encoding utf8 -Value @"
ffmpeg and ffprobe are separate programs that Content Studio runs; they are not part of its code.
They are distributed under the GNU GPL (see ffmpeg-LICENSE). Their source code is available
from https://ffmpeg.org/download.html and from the builder, https://www.gyan.dev/ffmpeg/builds/.
"@

Step "Check the bundle"
$py = Join-Path $pyDir 'python.exe'
& $py -c "import webview, cv2, numpy, PIL, keyring, anthropic, googleapiclient, faster_whisper; print('imports ok')"
if ($LASTEXITCODE) { throw "the bundled Python can't import the dependencies" }
& $py (Join-Path $app 'highlights\paths.py')
$size = (Get-ChildItem $dist -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Host ("  {0:N0} MB in {1}" -f $size, $dist)

# ---------------------------------------------------------------- installer
if ($NoInstaller) { return }
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Warning "Inno Setup 6 not found, so no installer was made. Install it (winget install JRSoftware.InnoSetup) and run this again."
    return
}
Step "Installer"
& $iscc "/DAppVersion=$Version" "/DDistDir=$dist" "/O$build" (Join-Path $root 'tools\installer.iss')
if ($LASTEXITCODE) { throw "ISCC failed" }
Get-ChildItem $build -Filter "ContentStudio-$Version-setup.exe" | ForEach-Object { Write-Host "  $($_.FullName) ($([math]::Round($_.Length / 1MB)) MB)" }
