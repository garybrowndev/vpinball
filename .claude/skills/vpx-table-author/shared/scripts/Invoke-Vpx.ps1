# SHARED by vpx-table-builder and vpx-table-editor (from the builder's version + the editor's dialog dump, 2026-12-20).
# Run one VPX command-line job (-Convert, -Audit, -ExtractVBS ...) on SERVER with a timeout.
# Every VPX command line can open a modal dialog (a failed load reports through the Win32 dialog sink,
# a table script can MsgBox), so the job is killed when it runs past -TimeoutSec and reported as TIMEOUT.
# Usage:
#   pwsh -File Invoke-Vpx.ps1 -Command Convert -Source <pack folder|.vpx> -Dest <.vpx|existing empty folder>
#   pwsh -File Invoke-Vpx.ps1 -Command Audit -Source <table.vpx> -TimeoutSec 120
#   pwsh -File Invoke-Vpx.ps1 -Command Play -Source <table.vpx> -Ini <test.ini> -TimeoutSec 150   (stopped at the timeout: that is the normal end)
#   pwsh -File Invoke-Vpx.ps1 -Command CaptureAttract -Source <capture spec.json> -Ini <test.ini>   (src/core/CaptureSpec.cpp: a still or video, off-screen)
# Never point it at the cabinet's live Tables folder: a sidecar .vbs beside a source table is rewritten on save.
param(
   [Parameter(Mandatory)][ValidateSet('Convert', 'Audit', 'ExtractVBS', 'Play', 'CaptureAttract')][string]$Command,
   [Parameter(Mandatory)][string]$Source,
   [string]$Dest,
   [string]$Ini,   # a settings file of its own (-Ini), e.g. F:\Spike2\builder\test\server-test.ini: never the shared ini
   # A preferences folder of its own (-PrefPath): VPX then writes vpinball.log (and reads VPinballX.ini) THERE.
   # Use it for every test run: all sessions on SERVER otherwise share %APPDATA%\VPinballX\10.9\vpinball.log, and two
   # runs at once overwrite each other's log (2026-12-20: the editor's test log held the builder's Elvira run).
   # Put the test ini in it as VPinballX.ini; -Log then defaults to <PrefPath>\vpinball.log.
   [string]$PrefPath,
   [string]$Exe = 'F:\Spike2\builder\vpx-pinned\VPinballX_BGFX64_BH.exe',   # a copy of the cabinet's deployed exe, so the saved format is the one the cabinet loads
   [int]$TimeoutSec = 90,
   [string]$Log = (Join-Path $env:APPDATA 'VPinballX\10.9\vpinball.log')
)
$ErrorActionPreference = 'Stop'
foreach ($a in @($Source, $Dest)) {
   if ($a -match 'OneDrive\\machine backups\\virtualpin' -or $a -match '^\\\\virtualpin\\' -or $a -match '^Z:\\') { throw "refusing to run VPX on a cabinet path: $a" }
}
if ($Command -eq 'Convert' -and -not $Dest) { throw '-Convert needs -Dest' }
if ($Command -eq 'Convert' -and $Dest -notmatch '\.(vpx|vpz)$' -and -not (Test-Path $Dest -PathType Container)) { throw "-Dest must be a .vpx/.vpz path or an existing folder: $Dest" }
$argList = @()
if ($PrefPath) {
   if (-not (Test-Path $PrefPath -PathType Container)) { New-Item -ItemType Directory -Force $PrefPath | Out-Null }   # a new folder = VPX defaults; put a test ini in it as VPinballX.ini first
   $argList += '-PrefPath', "`"$PrefPath`""
   if (-not $PSBoundParameters.ContainsKey('Log')) { $Log = Join-Path $PrefPath 'vpinball.log' }
}
if ($Ini) { $argList += '-Ini', "`"$Ini`"" }
$argList += "-$Command", "`"$Source`""
if ($Dest) { $argList += "`"$Dest`"" }
$logBefore = if (Test-Path $Log) { (Get-Item $Log).Length } else { 0 }
$t = [Diagnostics.Stopwatch]::StartNew()
# No -WindowStyle Hidden / -WorkingDirectory: a run with them exited 1 and wrote no log line (2026-12-20, though that
# run also had a broken argument list); a plain start converts the example pack in under a second.
$p = Start-Process -FilePath $Exe -ArgumentList $argList -PassThru
if (-not $p.WaitForExit($TimeoutSec * 1000)) {
   if ($Command -ne 'Play') {
      # Show what it is stuck on before killing it: a modal dialog's title and text (2026-12-20: "Command Line Error",
      # "Table file '...' was not found" when the argument list was garbled).
      "windows of pid $($p.Id) at the timeout:"
      & (Join-Path $PSScriptRoot 'Get-ProcessWindows.ps1') -ProcessId $p.Id | Where-Object { $_ -notmatch 'MSCTFIME|Default IME' }
   }
   Stop-Process -Id $p.Id -Force
   if ($Command -eq 'Play') { "stopped after $TimeoutSec s (pid $($p.Id))"; $code = 0 }
   else { "TIMEOUT after $TimeoutSec s (killed pid $($p.Id)); a modal dialog is the likely cause"; $code = -1 }
} else {
   $code = $p.ExitCode
   "exit $code in {0:N1} s" -f $t.Elapsed.TotalSeconds
}
if (Test-Path $Log) {
   $all = Get-Content $Log -Raw -Encoding utf8
   # VPX may truncate the log at start: show the new part, or the whole file when it shrank
   $new = if ($logBefore -gt 0 -and $all.Length -ge $logBefore) { $all.Substring($logBefore) } else { $all }
   $hits = @($new -split "`n" | Where-Object { $_ -match 'ERROR|WARN|Unsupported|mismatch|fail|Exception|Errors while' })
   "log: $Log ($($hits.Count) error/warning lines)"
   $hits | Select-Object -First 40
}
exit $code
