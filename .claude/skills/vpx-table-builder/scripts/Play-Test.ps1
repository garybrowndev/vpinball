# SERVER play test of an AUTOTEST build, with evidence. Runs -Runs copies of the table at once (each its own log folder,
# VPMU NVRAM folder, settings file capped at -Fps, window position, and share of the sweep via AT_SHARD/AT_SHARDS),
# captures the VPX windows every -ShotEvery seconds, samples load (CPU %, GPU %), then draws the ball paths and hops and
# checks the shots (plot_tracks.py over all runs' logs). Run it with run_in_background: it takes -Seconds plus ~15 s.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r24 [-Runs 2] [-Seconds 360] [-ShotEvery 15] [-Fps 60]
# Writes into build\<Rev>\: run<k>\ (pref folder with vpinball.log, pinmame folder, ini), shots\, load.csv, tracks_*.png.
# Real-time check: each run's VPMU log says "N frames run (X s), ... Y s of wall-clock time"; the report prints the
# emulated/wall ratio per run (1.0 = keeping up). Physics is 1000 Hz whatever the frame rate (src/physics/physconst.h).
# Exit 1 if a shot FAILs. SERVER cap: at most -MaxServerCopies (3) VPX at once across all sessions; a copy waits for a slot.
# Cabinet copies (Gary's OK 2026-12-21: the cabinet is a test machine whenever he isn't playing): -CabinetRuns N runs N more
# copies on the VPM cabinet (Cabinet-PlayTest.ps1: lock, DCOM checks, NVRAM backup + hash check, stop at once if Gary starts
# a table). They are numbered after the SERVER runs and share the sweep (AT_SHARDS = Runs + CabinetRuns); their logs land in
# the same run<k>\at.log layout, so one plot_tracks call reads both machines. -Runs 0 -CabinetRuns N = cabinet only.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r76 -Runs 2 -CabinetRuns 3 -Tag both1
# -Tag puts this play test's runs in build\<Rev>\<Tag>\ (a new folder), so repeated tests of one build never mix logs.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [int]$Runs = 1,
   [int]$Seconds = 360,
   [int]$ShotEvery = 15,
   [int]$Fps = 60,
   [int]$CabinetRuns = 0,
   [string]$Tag = '',
   [int]$MaxServerCopies = 3,   # Gary, 2026-12-21: at most 3 VPX on SERVER at once, all sessions counted (4 froze his RDP)
   [string]$Work = 'F:\Spike2\builder',
   [string]$Ini = 'F:\Spike2\builder\test\server-test.ini',
   [string]$PinMameBase = 'F:\Spike2\builder\pinmame-test'   # roms junction + nvram the runs copy
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$spec = Join-Path $skill "titles\$Title\spec.json"
$s = Get-Content $spec -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter '*AUTOTEST.vpx' | Select-Object -First 1
if (-not $vpx) { throw "no AUTOTEST .vpx in $out (build with -AutoTest)" }
$total = $Runs + $CabinetRuns
if ($total -lt 1) { throw 'nothing to run: -Runs and -CabinetRuns are both 0' }
$items = Join-Path $out 'test-items.json'
if ($Tag) { $out = Join-Path $out $Tag }   # the runs, shots, load and plots of this play test; the build stays one up
if ($CabinetRuns) { foreach ($k in $Runs..($total - 1)) { if (Test-Path (Join-Path $out "run$k\at.log")) { throw "run$k\at.log exists in $out (a new -Tag keeps tests apart)" } } }
$shots = Join-Path $out 'shots'
New-Item -ItemType Directory -Force $shots | Out-Null
$invoke = Join-Path $skill '..\vpx-table-author\shared\scripts\Invoke-Vpx.ps1'
$baseIni = Get-Content $Ini -Raw
$jobs = @()
if ($Runs -gt $MaxServerCopies) { throw "-Runs $Runs is over the SERVER cap of $MaxServerCopies VPX at once (-MaxServerCopies)" }
$t0 = Get-Date
for ($k = 0; $k -lt $Runs; $k++) {
   $rd = Join-Path $out "run$k"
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
   # SERVER cap, counted across every session: wait for a free slot rather than fail
   while (($n = @(Get-Process VPinballX* -ErrorAction SilentlyContinue).Count) -ge $MaxServerCopies) {
      "waiting for a VPX slot ($n running, cap $MaxServerCopies)"; Start-Sleep -Seconds 15
   }
   $jobs += Start-Job -ScriptBlock {
      param($i, $v, $n, $p, $sec, $shard, $shards)
      $env:AT_SHARD = $shard; $env:AT_SHARDS = $shards
      & pwsh -NoProfile -File $i -Command Play -Source $v -Ini $n -PrefPath $p -TimeoutSec $sec 2>&1
   } -ArgumentList $invoke, $runVpx, $runIni, (Join-Path $rd 'pref'), $Seconds, $k, $total
   Start-Sleep -Seconds 5   # stagger the starts, and let this copy show up before the next slot count
}
# a caption window under each copy: which test item is running, in a plain sentence, and the time left (Gary, 2026-12-21).
# Jobs, so they stay tracked and are stopped below
$capJobs = @()
$cap = Join-Path $PSScriptRoot 'Show-TestCaption.ps1'
for ($k = 0; $k -lt $Runs; $k++) {
   $capJobs += Start-Job -ScriptBlock {
      param($c, $lg, $it, $k, $n, $sec)
      & pwsh -NoProfile -STA -File $c -Log $lg -Items $it -Run $k -Runs $n -Seconds $sec -X (20 + 380 * $k) -Y 900 -Width 360 2>&1
   } -ArgumentList $cap, (Join-Path $out "run$k\pref\vpinball.log"), $items, $k, $total, $Seconds
}
"started $Runs SERVER run(s) at $($t0.ToString('HH:mm:ss'))"
$logSrc = @{}
for ($k = 0; $k -lt $Runs; $k++) { $logSrc[$k] = Join-Path $out "run$k\pref\vpinball.log" }
$cabOn = $false
if ($CabinetRuns) {
   . (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')
   $started = $false
   try {
      Start-CabRuns -Indices ($Runs..($total - 1)) -Shards $total -RunRoot $out -Vpx $vpx -BaseIni $baseIni -Seconds $Seconds -Fps $Fps `
         -Rom $s.table.rom -PinMameBase $PinMameBase -Label "$($s.table.work_folder)-$Rev$(if ($Tag) { "-$Tag" })"
      $started = $true
   } catch {
      "cabinet: not started: $_"
      $script:Cab.Report | ForEach-Object { "cabinet: $_" }
      if (-not $Runs) { exit 2 }
   }
   if ($started) {
      $cabOn = $true
      foreach ($r in $script:Cab.Runs) { New-Item -ItemType Directory -Force (Join-Path $out "run$($r.K)") | Out-Null; $logSrc[$r.K] = $r.Log }
      "started $CabinetRuns cabinet run(s) in $($script:Cab.Dir)"
   }
}
$saver = Join-Path $PSScriptRoot 'Save-ProcessWindows.ps1'
$load = Join-Path $out 'load.csv'
'elapsed_s,cpu_pct,gpu_pct,vpx_processes,cab_cpu_pct,cab_gpu_pct' | Set-Content $load
$next = $ShotEvery; $nextLoad = 5
# VPX keeps one log of at most 5 MB and drops the older part when it fills (src/utils/Logger.cpp:161); a long run's
# ball tracks pass that (r73 kept only its last 2-10 minutes). Copy each log's new lines as they come into run<k>\at.log
$logPos = @{}
function Save-NewLog {
   foreach ($k in $logSrc.Keys) {
      $src = $logSrc[$k]; $dst = Join-Path $out "run$k\at.log"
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
$nextCab = 0; $cabLive = $cabOn
try {
while (@($jobs | Where-Object State -eq 'Running').Count -or $cabLive) {
   Start-Sleep -Seconds 1
   Save-NewLog
   if ($cabLive -and ((Get-Date) - $t0).TotalSeconds -ge $nextCab) {
      $nextCab = ((Get-Date) - $t0).TotalSeconds + 2
      $cabLive = Watch-CabRuns
      if ($script:Cab.Aborted) { "cabinet: $($script:Cab.Aborted)" }
   }
   $el = [int]((Get-Date) - $t0).TotalSeconds
   $procs = if ($Runs) { @(Get-Process VPinballX* -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt $t0 }) } else { @() }   # -Runs 0: other sessions' SERVER copies are not ours
   if ($el -ge $nextLoad) {
      $nextLoad += 5
      $cpu = [int](Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
      $gpu = try { [int]((& nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits) | Select-Object -First 1) } catch { -1 }
      $cl = if ($cabLive) { try { Get-CabLoad } catch { ',' } } else { ',' }
      "$el,$cpu,$gpu,$($procs.Count),$cl" | Add-Content $load
   }
   if ($el -ge $next) {
      $next += $ShotEvery
      foreach ($p in $procs) { try { & $saver -ProcessId $p.Id -OutPrefix (Join-Path $shots ('t{0:D3}_p{1}' -f $el, $p.Id)) | Out-Null } catch { } }
   }
}
} finally { if ($cabOn) { Stop-CabRuns } }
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
if ($l -and $Runs) { 'load: CPU avg {0:N0}% max {1}%, GPU avg {2:N0}% max {3}%' -f ($l | Measure-Object cpu_pct -Average).Average, ($l | Measure-Object cpu_pct -Maximum).Maximum, ($l | Measure-Object gpu_pct -Average).Average, ($l | Measure-Object gpu_pct -Maximum).Maximum }
$cl = @($l | Where-Object cab_cpu_pct -ne '')
if ($cl) { 'cabinet load: CPU avg {0:N0}% max {1}%, GPU avg {2:N0}% max {3}%' -f ($cl | Measure-Object cab_cpu_pct -Average).Average, ($cl | Measure-Object cab_cpu_pct -Maximum).Maximum, ($cl | Measure-Object cab_gpu_pct -Average).Average, ($cl | Measure-Object cab_gpu_pct -Maximum).Maximum }
if ($cabOn) { Get-CabFps; $script:Cab.Report | ForEach-Object { "cabinet: $_" } }
$logs = @()
foreach ($k in ($logSrc.Keys | Sort-Object)) {
   $lg = Join-Path $out "run$k\at.log"   # the whole run (the 5 MB vpinball.log may have rolled over)
   # between the first report after boot (>= 30 s emulated) and the last one: emulated seconds per wall-clock second
   if (-not (Test-Path -LiteralPath $lg)) { "run${k}: no log (the copy never started)"; continue }
   $logs += $lg
   $m = @(Select-String -LiteralPath $lg -Pattern 'frames run \((\d+) s\).*? (\d+) s of wall-clock' | ForEach-Object { , @([int]$_.Matches[0].Groups[1].Value, [int]$_.Matches[0].Groups[2].Value) } | Where-Object { $_[0] -ge 30 })
   if ($m.Count -ge 2) { $de = $m[-1][0] - $m[0][0]; $dw = $m[-1][1] - $m[0][1]; 'run{0}: emulated {1} s in {2} s of wall clock (ratio {3:N2}; 1.00 = real time)' -f $k, $de, $dw, ($de / [math]::Max(1, $dw)) }
   else { "run${k}: too few VPMU timing lines for a real-time ratio" }
   $gs = & (Join-Path $PSScriptRoot 'Get-GameSpeed.ps1') -Log $lg
   'run{0}: game speed {1} (per minute: {2}; game seconds per wall-clock second, from the AT lines)' -f $k, $gs.Overall, ($gs.Minutes -join ' ')
}
$bg = Join-Path $Work "$($s.table.work_folder)\review\photo\le.png"
if (-not (Test-Path $bg)) { $bg = Join-Path $Work "$($s.table.work_folder)\$($s.table.playfield_image)" }
python -X utf8 (Join-Path $PSScriptRoot 'plot_tracks.py') ($logs -join ';') $bg (Join-Path $out 'tracks') $spec
exit $LASTEXITCODE
