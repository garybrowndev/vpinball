# SERVER play test of an AUTOTEST build, with evidence. Runs -Runs copies of the table at once (each its own log folder,
# VPMU NVRAM folder, settings file capped at -Fps, window position, and share of the sweep via AT_SHARD/AT_SHARDS),
# captures the VPX windows every -ShotEvery seconds, samples load (CPU %, GPU %), then draws the ball paths and hops and
# checks the shots (plot_tracks.py over all runs' logs). Run it with run_in_background: it takes -Seconds plus ~15 s.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r24 [-Runs 2] [-Seconds 360] [-ShotEvery 15] [-Fps 60]
# Writes into build\<Rev>\: run<k>\ (pref folder with vpinball.log, pinmame folder, ini), shots\, load.csv, tracks_*.png.
# Real-time check: each run's VPMU log says "N frames run (X s), ... Y s of wall-clock time"; the report prints the
# emulated/wall ratio per run (1.0 = keeping up). Physics is 1000 Hz whatever the frame rate (src/physics/physconst.h).
# Exit 1 if a shot FAILs.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [int]$Runs = 1,
   [int]$Seconds = 360,
   [int]$ShotEvery = 15,
   [int]$Fps = 60,
   [string]$Work = 'F:\Spike2\builder',
   [string]$Ini = 'F:\Spike2\builder\test\server-test.ini',
   [string]$PinMameBase = 'F:\Spike2\builder\pinmame-test',   # roms junction + nvram the runs copy
   [switch]$Suite   # the pre-install suite (Suite-Test.ps1): AT_SUITE=1, folders suite<k>, each copy closed at 'suite done', then suite_report.py
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$spec = Join-Path $skill "titles\$Title\spec.json"
$s = Get-Content $spec -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter '*AUTOTEST.vpx' | Select-Object -First 1
if (-not $vpx) { throw "no AUTOTEST .vpx in $out (build with -AutoTest)" }
$shots = Join-Path $out 'shots'
New-Item -ItemType Directory -Force $shots | Out-Null
$invoke = Join-Path $skill '..\vpx-table-author\shared\scripts\Invoke-Vpx.ps1'
$baseIni = Get-Content $Ini -Raw
$jobs = @()
$pre = if ($Suite) { 'suite' } else { 'run' }   # a suite run never mixes its logs with a sweep's run<k> folders
$t0 = Get-Date
for ($k = 0; $k -lt $Runs; $k++) {
   $rd = Join-Path $out "$pre$k"
   $pm = Join-Path $rd 'pinmame'
   New-Item -ItemType Directory -Force (Join-Path $rd 'pref'), (Join-Path $pm 'nvram'), (Join-Path $pm 'cfg') | Out-Null
   if (-not (Test-Path (Join-Path $pm 'roms'))) { New-Item -ItemType Junction -Path (Join-Path $pm 'roms') -Target (Get-Item (Join-Path $PinMameBase 'roms')).Target | Out-Null }
   Copy-Item (Join-Path $PinMameBase 'nvram\*') (Join-Path $pm 'nvram') -Force
   if (Test-Path (Join-Path $PinMameBase 'cfg\*')) { Copy-Item (Join-Path $PinMameBase 'cfg\*') (Join-Path $pm 'cfg') -Force }
   # this run's settings: own VPMU folder, frame cap, windows side by side
   $txt = $baseIni -replace '(?m)^PinMAMEPath = .*$', "PinMAMEPath = $pm\" `
                   -replace '(?m)^MaxFramerate = .*$', "MaxFramerate = $Fps" `
                   -replace '(?m)^PlayfieldWndX = .*$', "PlayfieldWndX = $(20 + 380 * $k)" `
                   -replace '(?m)^PlayfieldWndY = .*$', 'PlayfieldWndY = 40' `
                   -replace '(?m)^PlayfieldWidth = .*$', 'PlayfieldWidth = 360' `
                   -replace '(?m)^PlayfieldHeight = .*$', 'PlayfieldHeight = 640' `
                   -replace '(?m)^ScoreViewWndX = .*$', "ScoreViewWndX = $(20 + 380 * $k)" `
                   -replace '(?m)^ScoreViewWndY = .*$', 'ScoreViewWndY = 700' `
                   -replace '(?m)^ScoreViewWidth = .*$', 'ScoreViewWidth = 340' `
                   -replace '(?m)^ScoreViewHeight = .*$', 'ScoreViewHeight = 192'
   $runIni = Join-Path $rd 'test.ini'
   Set-Content -Path $runIni -Value $txt -Encoding utf8
   # each run opens its own copy of the table (and its .ini/.nix sidecars): two VPX opening one .vpx at once can fail
   # with "Error #1 loading" (r38, run1)
   $runVpx = Join-Path $rd $vpx.Name
   foreach ($f in @($vpx) + @(Get-ChildItem -LiteralPath $vpx.DirectoryName -File | Where-Object { $_.BaseName -eq $vpx.BaseName -and $_.Extension -in '.ini', '.nix' })) {
      Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $rd $f.Name) -Force
   }
   $jobs += Start-Job -ScriptBlock {
      param($i, $v, $n, $p, $sec, $shard, $shards, $suite)
      $env:AT_SHARD = $shard; $env:AT_SHARDS = $shards; $env:AT_SUITE = $(if ($suite) { '1' } else { '' })
      & pwsh -NoProfile -File $i -Command Play -Source $v -Ini $n -PrefPath $p -TimeoutSec $sec 2>&1
   } -ArgumentList $invoke, $runVpx, $runIni, (Join-Path $rd 'pref'), $Seconds, $k, $Runs, [bool]$Suite
   Start-Sleep -Seconds 2   # stagger the starts a little
}
# a caption window under each copy: which test item is running, in a plain sentence, and the time left (Gary, 2026-12-21).
# Jobs, so they stay tracked and are stopped below
$capJobs = @()
$cap = Join-Path $PSScriptRoot 'Show-TestCaption.ps1'
for ($k = 0; $k -lt $Runs; $k++) {
   $capJobs += Start-Job -ScriptBlock {
      param($c, $lg, $it, $k, $n, $sec, $su)
      & pwsh -NoProfile -STA -File $c -Log $lg -Items $it -Run $k -Runs $n -Seconds $sec -X (20 + 380 * $k) -Y 900 -Width 360 -Suite:$su 2>&1
   } -ArgumentList $cap, (Join-Path $out "$pre$k\pref\vpinball.log"), (Join-Path $out 'test-items.json'), $k, $Runs, $Seconds, [bool]$Suite
}
"started $Runs run(s) at $($t0.ToString('HH:mm:ss'))"
$saver = Join-Path $PSScriptRoot 'Save-ProcessWindows.ps1'
$load = Join-Path $out 'load.csv'
'elapsed_s,cpu_pct,gpu_pct,vpx_processes' | Set-Content $load
$next = $ShotEvery; $nextLoad = 5
# VPX keeps one log of at most 5 MB and drops the older part when it fills (src/utils/Logger.cpp:161); a long run's
# ball tracks pass that (r73 kept only its last 2-10 minutes). Copy each log's new lines as they come into run<k>\at.log
$logPos = @{}
function Save-NewLog {
   for ($k = 0; $k -lt $Runs; $k++) {
      $src = Join-Path $out "$pre$k\pref\vpinball.log"; $dst = Join-Path $out "$pre$k\at.log"
      if (-not (Test-Path $src)) { continue }
      try {
         $fs = [IO.File]::Open($src, 'Open', 'Read', 'ReadWrite'); $pos = [long]$logPos[$k]
         if ($fs.Length -lt $pos) { $pos = 0 }   # rolled over: read the new file from its start
         if ($fs.Length -gt $pos) { $fs.Seek($pos, 'Begin') | Out-Null; $buf = New-Object byte[] ($fs.Length - $pos); $n = $fs.Read($buf, 0, $buf.Length); $pos += $n
            $a = [IO.File]::Open($dst, 'Append', 'Write', 'Read'); $a.Write($buf, 0, $n); $a.Close() }
         $fs.Close(); $logPos[$k] = $pos
      } catch { }
   }
}
# a suite copy logs "suite done" after its last item: close it then (it would otherwise idle until -Seconds)
$stopped = @{}
function Stop-DoneSuite {
   for ($k = 0; $k -lt $Runs; $k++) {
      if ($stopped[$k]) { continue }
      $lg = Join-Path $out "$pre$k\at.log"
      if (-not (Test-Path $lg) -or -not (Select-String -Path $lg -Pattern 'AT [\d.,]+s suite done' -Quiet)) { continue }
      $rv = [regex]::Escape((Join-Path $out "$pre$k"))
      $p = @(Get-CimInstance Win32_Process -Filter "Name like 'VPinballX%'" | Where-Object { $_.CommandLine -match $rv })
      foreach ($q in $p) { Stop-Process -Id $q.ProcessId -Force; "run ${k}: suite done, closed pid $($q.ProcessId) after $([int]((Get-Date) - $t0).TotalSeconds) s" }
      $stopped[$k] = $true
   }
}
while (@($jobs | Where-Object State -eq 'Running').Count) {
   Start-Sleep -Seconds 1
   Save-NewLog
   if ($Suite) { Stop-DoneSuite }
   $el = [int]((Get-Date) - $t0).TotalSeconds
   $procs = @(Get-Process VPinballX* -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt $t0 })
   if ($el -ge $nextLoad) {
      $nextLoad += 5
      $cpu = [int](Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
      $gpu = try { [int]((& nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits) | Select-Object -First 1) } catch { -1 }
      "$el,$cpu,$gpu,$($procs.Count)" | Add-Content $load
   }
   if ($el -ge $next) {
      $next += $ShotEvery
      foreach ($p in $procs) { try { & $saver -ProcessId $p.Id -OutPrefix (Join-Path $shots ('t{0:D3}_p{1}' -f $el, $p.Id)) | Out-Null } catch { } }
   }
}
Save-NewLog   # the last lines
$jobs | ForEach-Object { Receive-Job $_ | Select-Object -Last 2 }
$jobs | Remove-Job
$capJobs | Stop-Job -PassThru | Remove-Job   # close the caption windows with the runs
Get-CimInstance Win32_Process -Filter "Name = 'pwsh.exe'" | Where-Object { $_.CommandLine -match 'Show-TestCaption' -and $_.CommandLine -match [regex]::Escape($out) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
$pngs = @(Get-ChildItem $shots -Filter *.png); $blank = @($pngs | Where-Object Length -lt 5000).Count
"screenshots: $($pngs.Count) in $shots"
if ($pngs.Count -and $blank -eq $pngs.Count) { "WARNING: all screenshots are blank: the SERVER RDP session was disconnected (Windows draws nothing then; the test results are still valid, r49/r51)" }
elseif ($blank) { "note: $blank of $($pngs.Count) screenshots blank (RDP disconnected for part of the run)" }
# load and real time
$l = Import-Csv $load
if ($l) { 'load: CPU avg {0:N0}% max {1}%, GPU avg {2:N0}% max {3}%' -f ($l | Measure-Object cpu_pct -Average).Average, ($l | Measure-Object cpu_pct -Maximum).Maximum, ($l | Measure-Object gpu_pct -Average).Average, ($l | Measure-Object gpu_pct -Maximum).Maximum }
$logs = @()
for ($k = 0; $k -lt $Runs; $k++) {
   $lg = Join-Path $out "$pre$k\at.log"   # the whole run (the 5 MB vpinball.log may have rolled over)
   $logs += $lg
   # between the first report after boot (>= 30 s emulated) and the last one: emulated seconds per wall-clock second
   $m = @(Select-String -Path $lg -Pattern 'frames run \((\d+) s\).*? (\d+) s of wall-clock' | ForEach-Object { , @([int]$_.Matches[0].Groups[1].Value, [int]$_.Matches[0].Groups[2].Value) } | Where-Object { $_[0] -ge 30 })
   if ($m.Count -ge 2) { $de = $m[-1][0] - $m[0][0]; $dw = $m[-1][1] - $m[0][1]; 'run{0}: emulated {1} s in {2} s of wall clock (ratio {3:N2}; 1.00 = real time)' -f $k, $de, $dw, ($de / [math]::Max(1, $dw)) }
   else { "run${k}: too few VPMU timing lines for a real-time ratio" }
}
$bg = Join-Path $Work "$($s.table.work_folder)\review\photo\le.png"
if (-not (Test-Path $bg)) { $bg = Join-Path $Work "$($s.table.work_folder)\$($s.table.playfield_image)" }
if ($Suite) {
   $bspec = Join-Path $out 'spec.json'   # the spec this build was made from (Build-Table copies it), else the current one
   if (-not (Test-Path $bspec)) { $bspec = $spec }
   python -X utf8 (Join-Path $PSScriptRoot 'suite_report.py') ($logs -join ';') $bg (Join-Path $out 'suite') $bspec $out
   exit $LASTEXITCODE
}
python -X utf8 (Join-Path $PSScriptRoot 'plot_tracks.py') ($logs -join ';') $bg (Join-Path $out 'tracks') $spec
exit $LASTEXITCODE
