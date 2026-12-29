<#
.SYNOPSIS
  Puts ve on this PC, for you alone (no administrator), or takes it off.

.DESCRIPTION
  Run from the unpacked download: copies ve to %LOCALAPPDATA%\Programs\ve and
  adds that folder to your PATH, so ve works in every new terminal. Run it
  again from a newer download to update. Your settings
  (%APPDATA%\ve) are never touched.

  From a checkout (ve.py, no ve.exe) it installs the script, which needs
  Python 3.8 or newer.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File install.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall

.EXAMPLE
  .\install.ps1 -Here
  Nothing copied: this very folder goes on PATH (to work on ve itself).
#>
param(
    [string]$Dir = (Join-Path $env:LOCALAPPDATA 'Programs\ve'),
    [switch]$Uninstall,
    [switch]$Here,
    [switch]$NoPath
)
$ErrorActionPreference = 'Stop'

# PATH as it is written in the registry: read any other way, its %NAMES%
# would come back filled in, and be saved so.
function Edit-UserPath([string]$Folder, [bool]$Add) {
    if ($NoPath) { return }
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    try {
        $old = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
        $same = { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -eq $Folder.TrimEnd('\') }
        $parts = @($old -split ';' | Where-Object { $_ })
        if ($Add) {
            if ($parts | Where-Object $same) { return }
            $parts += $Folder
        } else {
            if (-not ($parts | Where-Object $same)) { return }
            $parts = @($parts | Where-Object { -not (& $same) })
        }
        $kind = if ($old) { $key.GetValueKind('Path') } else { 'ExpandString' }
        $key.SetValue('Path', ($parts -join ';'), $kind)
    } finally { $key.Close() }
    # Setting any variable this way tells the open programs that PATH changed.
    [Environment]::SetEnvironmentVariable('VE_INSTALL', $null, 'User')
}

function Test-Ve([string]$Folder) {
    (Test-Path -LiteralPath (Join-Path $Folder 've.exe')) -or (Test-Path -LiteralPath (Join-Path $Folder 've.py'))
}

if ($Here) {
    Edit-UserPath $PSScriptRoot (-not $Uninstall)
    if ($Uninstall) { Write-Host "Off your PATH: $PSScriptRoot" }
    else { Write-Host "On your PATH: $PSScriptRoot  -  open a new terminal and type ve" }
    exit 0
}

$Dir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dir)
if ($Dir.TrimEnd('\') -eq $PSScriptRoot.TrimEnd('\') -and -not $Uninstall) {
    Write-Host 'This is the installed copy: run install.ps1 from the new download.'
    exit 1
}
# Only a folder that is ve's, and no checkout, is ever replaced or removed.
$there = Test-Path -LiteralPath $Dir
if ($there -and (Get-ChildItem -LiteralPath $Dir -Force | Select-Object -First 1) -and
    (-not (Test-Ve $Dir) -or (Test-Path -LiteralPath (Join-Path $Dir '.git')))) {
    Write-Host "$Dir holds something else: nothing was changed."
    exit 1
}

if ($Uninstall) {
    if ($there) {
        try { Remove-Item -LiteralPath $Dir -Recurse -Force }
        catch { Write-Host "Could not remove $Dir - close every ve and try again. ($_)"; exit 1 }
    }
    Edit-UserPath $Dir $false
    Write-Host "ve is off this PC. Your settings stay in $env:APPDATA\ve"
    exit 0
}

if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 've.exe')) {
    $files = 've.exe', '_internal', 'install.ps1', 'README.md'
} else {
    $files = 've.py', 've.ps1', 've', 'install.ps1', 'README.md'
    if (-not (Get-Command python, py -CommandType Application -ErrorAction SilentlyContinue)) {
        Write-Host 'This copy of ve needs Python 3.8 or newer: https://www.python.org/downloads/'
        Write-Host 'Or take the Windows download, which needs nothing.'
        exit 1
    }
}

# All of the new one beside it first, then put in the old one's place.
$new, $old = "$Dir.new", "$Dir.old"
foreach ($left in $new, $old) { if (Test-Path -LiteralPath $left) { Remove-Item -LiteralPath $left -Recurse -Force } }
New-Item -ItemType Directory -Path $new -Force | Out-Null
foreach ($name in $files) { Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $new -Recurse }
Get-ChildItem -LiteralPath $new -Recurse -File | Unblock-File
if ($there) {
    try { Move-Item -LiteralPath $Dir -Destination $old }
    catch {
        Remove-Item -LiteralPath $new -Recurse -Force
        Write-Host "ve is in use: close every ve and run this again. The old one is as it was."
        exit 1
    }
}
Move-Item -LiteralPath $new -Destination $Dir
if ($there) { Remove-Item -LiteralPath $old -Recurse -Force -ErrorAction SilentlyContinue }
Edit-UserPath $Dir $true
Write-Host "ve is in $Dir"
Write-Host 'Open a new terminal and type:  ve --tutor'
exit 0
