<#
.SYNOPSIS
  Run one VPX command-line job (-Convert, -Audit, -ExtractVBS ...) with a timeout, kill it if it hangs,
  and show the vpinball.log lines it wrote.

.DESCRIPTION
  Every VPX command-line run may be modal: a failed load calls ShowMessage through the win32 dialog sink
  (src/core/main.cpp, AppCommands.cpp), and a table script can MsgBox. So this never waits forever.
  Exit code: VPX's own exit code, or 124 when the timeout killed it.

.EXAMPLE
  pwsh -File Invoke-Vpx.ps1 -VpxArgs '-Convert','F:\Spike2\editor\godzilla-le\work\orig.vpx','F:\Spike2\editor\godzilla-le\work\packA'
#>
param(
   [Parameter(Mandatory)][string[]]$VpxArgs,
   [string]$Exe = 'F:\Spike2\editor\bin\VPinballX_BGFX64_BH.exe',
   [int]$TimeoutSec = 300,
   [string]$Log = "$env:APPDATA\VPinballX\10.9\vpinball.log"
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Exe)) { throw "VPX exe not found: $Exe" }

# Quote every argument: table names have spaces, brackets and ampersands.
$argLine = ($VpxArgs | ForEach-Object { '"' + $_ + '"' }) -join ' '
$before = if (Test-Path -LiteralPath $Log) { (Get-Item -LiteralPath $Log).Length } else { 0 }
$sw = [Diagnostics.Stopwatch]::StartNew()
$p = Start-Process -FilePath $Exe -ArgumentList $argLine -PassThru
if (-not $p.WaitForExit($TimeoutSec * 1000)) {
   Write-Warning "VPX still running after $TimeoutSec s (likely a modal dialog). Its windows:"
   & (Join-Path $PSScriptRoot 'Get-ProcessWindows.ps1') -ProcessId $p.Id
   Write-Warning "Killing PID $($p.Id)."
   Stop-Process -Id $p.Id -Force
   $code = 124
} else { $code = $p.ExitCode }
"exit=$code seconds=$([int]$sw.Elapsed.TotalSeconds)"

# VPX may truncate the log at start, so fall back to the whole file when it shrank.
if (Test-Path -LiteralPath $Log) {
   $len = (Get-Item -LiteralPath $Log).Length
   $fs = [IO.File]::Open($Log, 'Open', 'Read', 'ReadWrite')
   try {
      if ($len -ge $before) { [void]$fs.Seek($before, 'Begin') }
      $text = (New-Object IO.StreamReader($fs)).ReadToEnd()
   } finally { $fs.Dispose() }
   $bad = $text -split "`r?`n" | Where-Object { $_ -match 'Table hash mismatch|Errors while loading|Unsupported part type|\[ERROR\]|failed|Failed' }
   "log lines: $(($text -split "`n").Count)  problem lines: $($bad.Count)"
   $bad | Select-Object -First 40
}
exit $code
