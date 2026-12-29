<#
.SYNOPSIS
  Puts ve on this PC, for you alone (no administrator), or takes it off.

.DESCRIPTION
  Puts ve in %LOCALAPPDATA%\Programs\ve and adds that folder to your PATH,
  so ve works in every new terminal. Run it again to update. Your settings
  (%APPDATA%\ve) are never touched.

  By itself it gets ve from GitHub. From a folder that has ve in it (the
  unpacked download, a checkout) it takes that one. The script, ve.py, needs
  Python 3.8 or newer; ve.exe needs nothing.

.EXAMPLE
  irm https://raw.githubusercontent.com/mudiadamz/ve/main/install.ps1 | iex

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

# All in a function that returns: piped into iex this runs in the person's own
# terminal, where an exit would close it and a setting would stay.
function Install-Ve {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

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

    # Python that runs, not the stand-in that only opens the Store.
    function Test-Python {
        foreach ($way in @('python'), @('py', '-3')) {
            $found = Get-Command $way[0] -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if (-not $found) { continue }
            $more = @($way | Select-Object -Skip 1) + '-c', 'import sys; print(int(sys.version_info >= (3, 8)))'
            try { if ((& $found.Source @more 2>$null) -eq '1') { return $true } } catch { }
        }
        $false
    }

    # What Windows says of scripts, this one run's own setting left out.
    function Test-ScriptsOff {
        try { $all = Get-ExecutionPolicy -List } catch { return $false }     # (it cannot say: no advice)
        $set = $all | Where-Object { $_.Scope -ne 'Process' -and $_.ExecutionPolicy -ne 'Undefined' } | Select-Object -First 1
        if ($set) { return "$($set.ExecutionPolicy)" -in 'Restricted', 'AllSigned' }
        $PSVersionTable.PSVersion.Major -lt 6
    }

    if ($Here) {
        Edit-UserPath $PSScriptRoot (-not $Uninstall)
        if ($Uninstall) { Write-Host "Off your PATH: $PSScriptRoot" }
        else { Write-Host "On your PATH: $PSScriptRoot  -  open a new terminal and type ve" }
        return 0
    }

    $Dir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dir)
    if ($PSScriptRoot -and $Dir.TrimEnd('\') -eq $PSScriptRoot.TrimEnd('\') -and -not $Uninstall) {
        Write-Host 'This is the installed copy. To update: irm https://raw.githubusercontent.com/mudiadamz/ve/main/install.ps1 | iex'
        return 1
    }
    # Only a folder that is ve's, and no checkout, is ever replaced or removed.
    $there = Test-Path -LiteralPath $Dir
    if ($there -and (Get-ChildItem -LiteralPath $Dir -Force | Select-Object -First 1) -and
        (-not (Test-Ve $Dir) -or (Test-Path -LiteralPath (Join-Path $Dir '.git')))) {
        Write-Host "$Dir holds something else: nothing was changed."
        return 1
    }

    if ($Uninstall) {
        if ($there) {
            try { Remove-Item -LiteralPath $Dir -Recurse -Force }
            catch { Write-Host "Could not remove $Dir - close every ve and try again. ($_)"; return 1 }
        }
        Edit-UserPath $Dir $false
        Write-Host "ve is off this PC. Your settings stay in $env:APPDATA\ve"
        return 0
    }

    $from, $got = $PSScriptRoot, $null
    if ($from -and (Test-Path -LiteralPath (Join-Path $from 've.exe'))) {
        $files = 've.exe', '_internal', 'install.ps1', 'README.md'
    } else {
        $files = 've.py', 've.ps1', 've', 'install.ps1', 'README.md'
        if (-not (Test-Python)) {
            Write-Host 've needs Python 3.8 or newer:  winget install Python.Python.3.13'
            Write-Host 'Then open a new terminal and run this again.'
            return 1
        }
        if (-not $from -or -not (Test-Path -LiteralPath (Join-Path $from 've.py'))) {
            $url = if ($env:VE_URL) { $env:VE_URL } else { 'https://raw.githubusercontent.com/mudiadamz/ve/main' }
            $from = $got = Join-Path ([IO.Path]::GetTempPath()) ('ve-' + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory -Path $got | Out-Null
            try {
                [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072   # TLS 1.2
                foreach ($name in $files) { Invoke-WebRequest "$url/$name" -OutFile (Join-Path $got $name) -UseBasicParsing }
            } catch {
                Remove-Item -LiteralPath $got -Recurse -Force
                Write-Host "Could not download ve: nothing was changed. ($($_.Exception.Message))"
                return 1
            }
        }
    }

    # All of the new one beside it first, then put in the old one's place.
    $new, $old = "$Dir.new", "$Dir.old"
    foreach ($left in $new, $old) { if (Test-Path -LiteralPath $left) { Remove-Item -LiteralPath $left -Recurse -Force } }
    New-Item -ItemType Directory -Path $new -Force | Out-Null
    foreach ($name in $files) { Copy-Item -LiteralPath (Join-Path $from $name) -Destination $new -Recurse }
    if ($got) { Remove-Item -LiteralPath $got -Recurse -Force }
    Get-ChildItem -LiteralPath $new -Recurse -File | Unblock-File
    if ($there) {
        try { Move-Item -LiteralPath $Dir -Destination $old }
        catch {
            Remove-Item -LiteralPath $new -Recurse -Force
            Write-Host "ve is in use: close every ve and run this again. The old one is as it was."
            return 1
        }
    }
    Move-Item -LiteralPath $new -Destination $Dir
    if ($there) { Remove-Item -LiteralPath $old -Recurse -Force -ErrorAction SilentlyContinue }
    Edit-UserPath $Dir $true
    Write-Host "ve is in $Dir"
    if ($files -contains 've.ps1' -and (Test-ScriptsOff)) {
        Write-Host 'Windows does not run scripts yet, and ve starts with one. Allow yours, once:'
        Write-Host '    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned'
    }
    Write-Host 'Open a new terminal and type:  ve --tutor'
    return 0
}

$veCode = Install-Ve
if ($PSScriptRoot) { exit $veCode }
