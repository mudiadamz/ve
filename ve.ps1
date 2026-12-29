<#
.SYNOPSIS
  A text editor for the terminal, with Vim's keys and easier to read.

.DESCRIPTION
  Launcher only: ve lives in ve.py next to this file. Called by bare name
  without this, PowerShell opens ve.py through the .py file association,
  in a console window of its own that closes when it ends, and none of its
  output comes back. This finds Python and hands every argument straight
  through; the exit code comes back too.

  Started with &, so ve gets this terminal: it draws here.

  Every key: ? in ve. Usage: ve -h

.EXAMPLE
  ve notes.md

.EXAMPLE
  ve script.py:120
  At line 120.
#>

$script = Join-Path $PSScriptRoot 've.py'

# python first, as the rest of these tools use; the py launcher if that is
# all there is.
$python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue |
          Select-Object -First 1
if ($python) {
    & $python.Source $script @args
}
elseif (Get-Command py -CommandType Application -ErrorAction SilentlyContinue) {
    & py -3 $script @args
}
else {
    Write-Host 've needs Python 3 on PATH (python or py).'
    exit 1
}
exit $LASTEXITCODE
