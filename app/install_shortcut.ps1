# Creates "Content Studio" shortcuts on the Desktop and in the Start menu.
$ErrorActionPreference = 'Stop'
$app     = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo    = Split-Path -Parent $app
$pythonw = Join-Path $repo '.venv\Scripts\pythonw.exe'
$main    = Join-Path $app 'main.py'
$icon    = Join-Path $app 'content_studio.ico'
if (-not (Test-Path $pythonw)) { throw "Missing $pythonw" }

$desktop = [Environment]::GetFolderPath('Desktop')
$start   = Join-Path ([Environment]::GetFolderPath('Programs')) 'Content Studio.lnk'
$shell = New-Object -ComObject WScript.Shell
foreach ($path in @((Join-Path $desktop 'Content Studio.lnk'), $start)) {
    $lnk = $shell.CreateShortcut($path)
    $lnk.TargetPath       = $pythonw
    $lnk.Arguments        = "`"$main`""
    $lnk.WorkingDirectory = $repo
    $lnk.IconLocation     = "$icon,0"
    $lnk.Description      = 'Gameplay highlights and AI-made Shorts for every channel'
    $lnk.Save()
    Write-Output "Created $path"
}
