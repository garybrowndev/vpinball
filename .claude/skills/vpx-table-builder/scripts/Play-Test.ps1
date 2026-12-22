# SERVER play test of an AUTOTEST build, with evidence. Runs -Runs copies of the table at once (each its own log folder,
# VPMU NVRAM folder, settings file capped at -Fps, window position, and share of the sweep via AT_SHARD/AT_SHARDS),
# captures the VPX windows every -ShotEvery seconds, samples load (CPU %, GPU %), then draws the ball paths and hops and
# checks the shots (plot_tracks.py over all runs' logs). Run it with run_in_background: it takes -Seconds plus ~15 s.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r24 [-Runs 2] [-Seconds 360] [-ShotEvery 15] [-Fps 60]
# Writes into build\<Rev>\: run<k>\ (pref folder with vpinball.log, pinmame folder, ini), shots\, load.csv, tracks_*.png.
# Real-time check: each run's VPMU log says "N frames run (X s), ... Y s of wall-clock time"; the report prints the
# emulated/wall ratio per run (1.0 = keeping up). Physics is 1000 Hz whatever the frame rate (src/physics/physconst.h).
# Exit 1 if a shot FAILs, else 3 if the log review (Review-RunLogs.ps1, printed last) finds script errors or a modal
# dialog (dialogs.log, from the window watch). SERVER cap: at most -MaxServerCopies (3) VPX at once across all sessions; a copy waits for a slot.
# Cabinet copies (Gary's OK 2026-12-21: the cabinet is a test machine whenever he isn't playing): -CabinetRuns N runs N more
# copies on the VPM cabinet (Cabinet-PlayTest.ps1: lock, DCOM checks, NVRAM backup + hash check, stop at once if Gary starts
# a table). They are numbered after the SERVER runs and share the sweep (AT_SHARDS = Runs + CabinetRuns); their logs land in
# the same run<k>\at.log layout, so one plot_tracks call reads both machines. -Runs 0 -CabinetRuns N = cabinet only.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r76 -Runs 2 -CabinetRuns 3 -Tag both1
# -Scenario runs only the situations you name, without a rebuild (Gary, 2026-12-21: put the ball in the right place, run just
# that a few times, track the path). One string each; the report prints every path with speeds and marks the hits:
#   -Scenario 'lane corner: 61,480 2,-27 roll 1 x5 expect 32 83', 'flip:R:75 x3 expect 32'   (add 'gate' to open the control gate)
#   'trunk open: 225,860 -2,-34 roll 0.5 x3 after 25 26 27 wait 4 expect 34'   (after = switches closed first, as if hit: what the
#   game needs before the shot counts; wait = seconds for its motor, default 2)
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
   [string[]]$Scenario = @(),    # only these situations: 'name: x,y vx,vy [roll 0..1] [xN] [gate] [after 25 26 27 [wait 2]] [expect 32 83]' or '<item> [xN] [after ...] [expect ...]'
   [int]$Copies = 0,             # with -On: how many copies in all (instead of -Runs / -CabinetRuns)
   [Alias('Machine')][ValidateSet('auto', 'server', 'cabinet')][string]$On = 'auto',   # -Machine works too ($Host is reserved)
   [int]$CabinetMax = 3,         # measured 2026-12-21 (SKILL.md "Cabinet test runs"): 3 copies hold real time, 4 don't
   [string]$SlotDir = 'F:\Spike2\builder\slots',
   [string]$LampShow = '',      # not a play test: pictures of the lamps in place. One SERVER run per range of lamp numbers, e.g. '1-999,138-148': the script lights the range while the ROM boots (autotest.vbs ATLampShowStep) and VPX saves one off-screen still (-CaptureAttract: works with the RDP session disconnected), run<k>\lamps_<range>.webp and .png
   [int]$MaxServerCopies = 3,   # Gary, 2026-12-21 5:50 PM: 3, all sessions counted (4 froze his RDP; 2 for a while that day, before the restart and the below-normal priority)
   [string]$Work = 'F:\Spike2\builder',
   [string]$Ini = 'F:\Spike2\builder\test\server-test.ini',
   [string]$PinMameBase = 'F:\Spike2\builder\pinmame-test',   # roms junction + nvram the runs copy
   [switch]$Suite   # the pre-install suite (Suite-Test.ps1): AT_SUITE=1 on every copy, then suite_report.py instead of plot_tracks
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$spec = Join-Path $skill "titles\$Title\spec.json"
$s = Get-Content $spec -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter '*AUTOTEST.vpx' | Select-Object -First 1
if (-not $vpx) { throw "no AUTOTEST .vpx in $out (build with -AutoTest)" }
# --- SERVER slots: one claim file per slot 0..cap-1 under $SlotDir, shared by every session. A claim names the Play-Test
# process (PID + start time); a claim whose process is gone is stale. The slot places the copy's windows and caption, so
# copies from different sessions tile side by side (Gary, 2026-12-21: three sessions' copy 0 stacked on one spot).
$me = Get-Process -Id $PID
New-Item -ItemType Directory -Force $SlotDir | Out-Null
function Test-SlotHeld([int]$i) {
   $p = Join-Path $SlotDir "slot$i.json"
   if (-not (Test-Path $p)) { return $false }
   try { $c = Get-Content $p -Raw | ConvertFrom-Json } catch { return $true }   # being written right now
   $h = Get-Process -Id $c.pid -ErrorAction SilentlyContinue
   if ($h -and $h.StartTime.Ticks -eq [long]$c.start) { return $true }   # ticks: ConvertFrom-Json turns an ISO date string into a DateTime
   Remove-Item $p -ErrorAction SilentlyContinue; $false   # stale: its Play-Test is gone
}
function Get-FreeSlots { $vpxN = @(Get-Process VPinballX* -ErrorAction SilentlyContinue).Count; [Math]::Max(0, [Math]::Min(@(0..($MaxServerCopies - 1) | Where-Object { -not (Test-SlotHeld $_) }).Count, $MaxServerCopies - $vpxN)) }
function Request-Slot([int]$k) {
   # also count VPX not started by Play-Test (another session's probe): the cap is on VPX processes
   if (@(Get-Process VPinballX* -ErrorAction SilentlyContinue).Count -ge $MaxServerCopies) { return -1 }
   foreach ($i in 0..($MaxServerCopies - 1)) {
      if (Test-SlotHeld $i) { continue }
      try {
         $fs = [IO.File]::Open((Join-Path $SlotDir "slot$i.json"), 'CreateNew', 'Write', 'None')
         $b = [Text.Encoding]::UTF8.GetBytes((@{ pid = $PID; start = $me.StartTime.Ticks; run = "$out run$k"; since = (Get-Date).ToString('s') } | ConvertTo-Json -Compress))
         $fs.Write($b, 0, $b.Length); $fs.Close(); return $i
      } catch [IO.IOException] { continue }   # another session took it first
   }
   -1
}
function Remove-Slot([int]$i) {
   $p = Join-Path $SlotDir "slot$i.json"
   try { if ((Get-Content $p -Raw | ConvertFrom-Json).pid -eq $PID) { Remove-Item $p } } catch { }
}

$ranges = @($LampShow -split ',' | ForEach-Object Trim | Where-Object { $_ })
if ($ranges) { $Runs = $ranges.Count; $CabinetRuns = 0; $PSBoundParameters['Runs'] = $Runs; if (-not $Tag) { $Tag = 'lampshow' } }
# --- which host runs each copy. -Runs / -CabinetRuns given: as given. Otherwise -Copies N (default 1) and -On:
# server | cabinet | auto (default): free SERVER slots first, then the cabinet if it is free (no VPX there, no lock) up
# to -CabinetMax (measured 3), and any rest waits for a SERVER slot. The cabinet is checked once, at the start.
if (-not ($PSBoundParameters.ContainsKey('Runs') -or $PSBoundParameters.ContainsKey('CabinetRuns'))) {
   if ($Copies -lt 1) { $Copies = 1 }
   . (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')
   switch ($On) {
      'server' { $Runs = $Copies; $CabinetRuns = 0 }
      'cabinet' { $Runs = 0; $CabinetRuns = [Math]::Min($Copies, $CabinetMax) }
      'auto' {
         $free = Get-FreeSlots
         $Runs = [Math]::Min($Copies, $free); $CabinetRuns = 0
         $cabFree = if ($Copies -gt $Runs) { Test-CabFree } else { $false }
         if ($cabFree) { $CabinetRuns = [Math]::Min($Copies - $Runs, $CabinetMax) }
         $Runs = $Copies - $CabinetRuns
         "host choice: $free SERVER slot(s) free, cabinet $(if ($Copies -le $free) { 'not needed' } elseif ($cabFree) { 'free' } else { 'busy or in use' })"
      }
   }
   if ($On -eq 'cabinet' -and $Copies -gt $CabinetMax) { "note: the cabinet takes at most $CabinetMax copies; running $CabinetMax" }
}
"hosts: $Runs copy(ies) on SERVER (run0..run$($Runs - 1), each waits for a slot), $CabinetRuns on the cabinet"
$total = $Runs + $CabinetRuns
if ($total -lt 1) { throw 'nothing to run' }
$items = Join-Path $out 'test-items.json'
$buildDir = $out   # build-info.json, test-items.json, spec.json
$env:AT_SCENARIO = ''
$cases = [ordered]@{}; $needLamps = ''
if ($Scenario) {
   $n = '-?\d+(?:\.\d+)?'
   $rows = foreach ($c in $Scenario) {
      $rep = if ($c -match '\sx(\d+)\b') { [int]$Matches[1] } else { 3 }
      [string[]]$exp = if ($c -match '\sexpect\s+([\d ,]+)') { $Matches[1] -split '[ ,]+' | Where-Object { $_ } } else { @() }   # typed: one switch stays a list
      $gate = if ($c -match '\sgate\b') { 1 } else { 0 }
      $first = if ($c -match '\safter\s+([\d ,]+)') { @($Matches[1] -split '[ ,]+' | Where-Object { $_ }) -join ',' } else { '' }
      $wait = if ($c -match "\swait\s+($n)") { $Matches[1] } else { '2' }
      if ($c -match "^\s*([^:;|]+):\s*($n),($n)\s+($n),($n)") {
         $m = $Matches; $name = $m[1].Trim(); $roll = if ($c -match "\sroll\s+($n)") { $Matches[1] } else { '0' }
         $cases["shot:$name"] = $exp; "$name;$($m[2]);$($m[3]);$($m[4]);$($m[5]);$roll;$rep;$gate;$first;$wait"
      } elseif ($c -match '^\s*((?:flip|shot|plunge|dwell):.+?)(?=\s+(?:x\d+|gate|expect|after|wait|roll)\b|\s*$)') {
         $name = $Matches[1]; $cases[$name] = $exp; "$name;;;;;;$rep;$gate;$first;$wait"
      } elseif ($c -match '^\s*skill\b') {   # the skill shot: each served ball is plunged and dropped through the spec's top lane first (N times)
         if (-not $s.test.skill_switch) { throw 'the spec has no test.skill_switch' }
         $cases["skill:$($s.test.skill_switch)"] = @("$($s.test.skill_switch)"); "skill;;;;;;$rep;0;;0"
      } elseif ($c -match '^\s*lamps\s+([\d ,]+)$') {   # these lamps must light; every flash of them is logged (FLASH)
         $needLamps = @($Matches[1] -split '[ ,]+' | Where-Object { $_ }) -join ','; "lamps;;;;;;0;0;$needLamps;0"
      } else { throw "cannot read the scenario '$c' (name: x,y vx,vy [roll 0..1] [xN] [gate] [expect 32 83])" }
   }
   $env:AT_SCENARIO = $rows -join '|'
   "scenario: $env:AT_SCENARIO"
   if (-not $Tag) { throw '-Scenario needs a -Tag (a new folder per try, so paths can be compared)' }
}
if ($Tag) { $out = Join-Path $out $Tag }   # the runs, shots, load and plots of this play test; the build stays one up
foreach ($k in 0..($total - 1)) { if (($k -ge $Runs -or $CabinetRuns) -and (Test-Path (Join-Path $out "run$k\at.log"))) { throw "run$k\at.log exists in $out (a new -Tag keeps tests apart)" } }
$shots = Join-Path $out 'shots'
New-Item -ItemType Directory -Force $shots | Out-Null
$checks = $spec
if ($cases.Count) {   # the report checks only these situations; the table's parts stay (ramps, for the hop filter)
   $checks = Join-Path $out 'scenario.json'
   [ordered]@{ scenario = $cases; parts = $s.parts } | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $checks -Encoding utf8
}
$invoke = Join-Path $skill '..\vpx-table-author\shared\scripts\Invoke-Vpx.ps1'
$baseIni = Get-Content $Ini -Raw
$t0 = Get-Date
$logSrc = @{}
$saver = Join-Path $PSScriptRoot 'Save-ProcessWindows.ps1'
$load = Join-Path $out 'load.csv'
'elapsed_s,cpu_pct,gpu_pct,vpx_processes,cab_cpu_pct,cab_gpu_pct' | Set-Content $load
$next = $ShotEvery; $nextLoad = 5; $nextCab = 0
# VPX keeps one log of at most 5 MB and drops the older part when it fills (src/utils/Logger.cpp:161); a long run's
# ball tracks pass that (r73 kept only its last 2-10 minutes). Copy each log's new lines as they come into run<k>\at.log
$logPos = @{}
function Save-NewLog {
   foreach ($k in @($logSrc.Keys)) {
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
$jobs = @{}; $capJobs = @(); $slotOf = @{}; $myPids = @()
$cap = Join-Path $PSScriptRoot 'Show-TestCaption.ps1'
# Modal boxes (Gary, 2026-12-21: pop-ups during play tests went unseen). A script MsgBox (core.vbs, controller.vbs, the
# VPMU system scripts, the table) is a native box that vpinball.log never mentions, and it stops VPX until it is closed.
# Every 2 s, each SERVER copy's visible dialog-class (#32770) windows are read (title, text, buttons), written once into
# run<k>\dialogs.log in vpinball.log's line format (Review-RunLogs.ps1 reads it), printed, and saved as a screenshot.
# Nothing is clicked: the box stays up, so the run ends at its timeout and the review fails it. Cabinet copies: not watched.
if (-not ('PtDlg' -as [type])) {
   Add-Type -TypeDefinition @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class PtDlg {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr p, EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  static string T(IntPtr h){ var s=new StringBuilder(4096); GetWindowText(h,s,4096); return s.ToString(); }
  static string C(IntPtr h){ var s=new StringBuilder(256); GetClassName(h,s,256); return s.ToString(); }
  // one string per visible dialog of the process: handle, title, static texts, button texts (tab separated)
  public static List<string> Of(uint pid){
    var r=new List<string>();
    EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p);
      if(p!=pid || !IsWindowVisible(h) || C(h)!="#32770") return true;
      var txt=new List<string>(); var btn=new List<string>();
      EnumChildWindows(h,(c,l2)=>{ var t=T(c); if(t.Length==0) return true; var k=C(c);
        if(k=="Button") btn.Add(t.Replace("&","")); else if(k=="Static"||k=="Edit"||k=="DirectUIHWND") txt.Add(t); return true; }, IntPtr.Zero);
      r.Add(h.ToInt64()+"\t"+T(h)+"\t"+string.Join(" / ",txt)+"\t"+string.Join(",",btn)); return true; }, IntPtr.Zero);
    return r; }
}
'@
}
$pidRun = @{}; $seenDlg = @{}; $nextDlg = 0
function Watch-Dialogs {
   foreach ($id in @($script:pidRun.Keys)) {
      if (-not (Get-Process -Id $id -ErrorAction SilentlyContinue)) { continue }
      foreach ($d in [PtDlg]::Of([uint32]$id)) {
         $f = $d -split "`t"
         if ($script:seenDlg.ContainsKey("$id/$($f[0])")) { continue }
         $script:seenDlg["$id/$($f[0])"] = 1
         $k = $script:pidRun[$id]
         $txt = ($f[2] -replace '\s+', ' ').Trim()
         $line = "{0} DIALOG [watch] [Play-Test@{1}] '{2}': {3} [{4}]" -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss.fff'), $id, $f[1], $txt, $f[3]
         Add-Content -LiteralPath (Join-Path $out "run$k\dialogs.log") -Value $line -Encoding utf8
         "!!! DIALOG in run${k} (pid $id): '$($f[1])': $txt [$($f[3])] - VPX is stopped until it closes"
         try { & $saver -ProcessId $id -OutPrefix (Join-Path $shots ('dialog_t{0:D3}_run{1}' -f [int]((Get-Date) - $t0).TotalSeconds, $k)) | Out-Null } catch { }
      }
   }
}
# one pass of the watch: logs, cabinet checks, load, screenshots, and slots of finished SERVER copies freed
function Step-Watch {
   Save-NewLog
   if (((Get-Date) - $t0).TotalSeconds -ge $script:nextDlg) { $script:nextDlg = ((Get-Date) - $t0).TotalSeconds + 2; Watch-Dialogs }
   foreach ($k in @($slotOf.Keys)) { if ($jobs[$k].State -ne 'Running') { Remove-Slot $slotOf[$k]; $slotOf.Remove($k) } }
   if ($script:cabLive -and ((Get-Date) - $t0).TotalSeconds -ge $script:nextCab) {
      $script:nextCab = ((Get-Date) - $t0).TotalSeconds + 2
      $script:cabLive = Watch-CabRuns
      if ($script:Cab.Aborted) { "cabinet: $($script:Cab.Aborted)" }
      if (-not $script:cabLive) { Stop-CabRuns }   # free the cabinet as soon as its copies are done
   }
   $el = [int]((Get-Date) - $t0).TotalSeconds
   $procs = @(Get-Process VPinballX* -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt $t0 -and $_.Id -in $script:myPids })
   if ($el -ge $script:nextLoad) {
      $script:nextLoad += 5
      $cpu = [int](Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
      $gpu = try { [int]((& nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits) | Select-Object -First 1) } catch { -1 }
      $cl = if ($script:cabLive) { try { Get-CabLoad } catch { ',' } } else { ',' }
      "$el,$cpu,$gpu,$($procs.Count),$cl" | Add-Content $load
   }
   if ($el -ge $script:next) {
      $script:next += $ShotEvery
      foreach ($p in $procs) { try { & $saver -ProcessId $p.Id -OutPrefix (Join-Path $shots ('t{0:D3}_p{1}' -f $el, $p.Id)) | Out-Null } catch { } }
   }
}
$cabOn = $false; $cabLive = $false
try {
# cabinet first: its copies start now, and the SERVER loop below keeps watching them while it waits for slots
if ($CabinetRuns) {
   . (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')
   $started = $false
   try {
      Start-CabRuns -Indices ($Runs..($total - 1)) -Shards $total -RunRoot $out -Vpx $vpx -BaseIni $baseIni -Seconds $Seconds -Fps $Fps `
         -Rom $s.table.rom -PinMameBase $PinMameBase -Items $items -Label "$($s.table.work_folder)-$Rev$(if ($Tag) { "-$Tag" })"
      $started = $true
   } catch {
      "cabinet: not started: $_"
      $script:Cab.Report | ForEach-Object { "cabinet: $_" }
      if (-not $Runs) { exit 2 }
   }
   if ($started) {
      $cabOn = $true; $cabLive = $true
      foreach ($r in $script:Cab.Runs) { New-Item -ItemType Directory -Force (Join-Path $out "run$($r.K)") | Out-Null; $logSrc[$r.K] = $r.Log }
      "cabinet: started $CabinetRuns copy(ies) in $($script:Cab.Dir)"
   }
}
for ($k = 0; $k -lt $Runs; $k++) {
   $rd = Join-Path $out "run$k"
   $pm = Join-Path $rd 'pinmame'
   New-Item -ItemType Directory -Force (Join-Path $rd 'pref'), (Join-Path $pm 'nvram'), (Join-Path $pm 'cfg') | Out-Null
   if (-not (Test-Path (Join-Path $pm 'roms'))) { New-Item -ItemType Junction -Path (Join-Path $pm 'roms') -Target (Get-Item (Join-Path $PinMameBase 'roms')).Target | Out-Null }
   Copy-Item (Join-Path $PinMameBase 'nvram\*') (Join-Path $pm 'nvram') -Force
   if (Test-Path (Join-Path $PinMameBase 'cfg\*')) { Copy-Item (Join-Path $PinMameBase 'cfg\*') (Join-Path $pm 'cfg') -Force }
   # each run opens its own copy of the table (and its .ini/.nix sidecars): two VPX opening one .vpx at once can fail
   # with "Error #1 loading" (r38, run1)
   $runVpx = Join-Path $rd $vpx.Name
   foreach ($f in @($vpx) + @(Get-ChildItem -LiteralPath $vpx.DirectoryName -File | Where-Object { $_.BaseName -eq $vpx.BaseName -and $_.Extension -in '.ini', '.nix' })) {
      Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $rd $f.Name) -Force
   }
   # SERVER cap, counted across every session: wait for a free slot rather than fail
   $slot = -1; $nextTry = Get-Date
   while ($slot -lt 0) {
      if ((Get-Date) -ge $nextTry) {
         $slot = Request-Slot $k
         if ($slot -lt 0) { "waiting for a VPX slot ($(@(Get-Process VPinballX* -ErrorAction SilentlyContinue).Count) running, cap $MaxServerCopies)"; $nextTry = (Get-Date).AddSeconds(15) }
      }
      if ($slot -lt 0) { Start-Sleep -Seconds 1; Step-Watch }
   }
   $x = 20 + 380 * $slot
   # this run's settings: own VPMU folder, frame cap, windows at its slot
   $txt = $baseIni -replace '(?m)^PinMAMEPath = .*$', "PinMAMEPath = $pm\" `
                   -replace '(?m)^MaxFramerate = .*$', "MaxFramerate = $Fps" `
                   -replace '(?m)^PlayfieldWndX = .*$', "PlayfieldWndX = $x" `
                   -replace '(?m)^PlayfieldWndY = .*$', 'PlayfieldWndY = 40' `
                   -replace '(?m)^PlayfieldWidth = .*$', 'PlayfieldWidth = 360' `
                   -replace '(?m)^PlayfieldHeight = .*$', 'PlayfieldHeight = 640' `
                   -replace '(?m)^ScoreViewWndX = .*$', "ScoreViewWndX = $x" `
                   -replace '(?m)^ScoreViewWndY = .*$', 'ScoreViewWndY = 700' `
                   -replace '(?m)^ScoreViewWidth = .*$', 'ScoreViewWidth = 340' `
                   -replace '(?m)^ScoreViewHeight = .*$', 'ScoreViewHeight = 192'
   $runIni = Join-Path $rd 'test.ini'
   Set-Content -Path $runIni -Value $txt -Encoding utf8
   $before = @(Get-Process VPinballX* -ErrorAction SilentlyContinue | ForEach-Object Id)
   if ($ranges) {   # a still of the playfield 6 s in: the script lights the lamps from 3 s to 12 s
      $capSpec = Join-Path $rd 'capture.json'
      [ordered]@{ version = 1; table = $runVpx; mode = 'still'; hide = $true; startupWaitSeconds = 5
         displays = @(@{ id = 'playfield'; width = 1080; height = 1920; file = (Join-Path $rd "lamps_$($ranges[$k]).webp") }) } | ConvertTo-Json -Depth 4 | Set-Content $capSpec -Encoding utf8
      $jobs[$k] = Start-Job -ScriptBlock {
         param($i, $spec, $n, $p, $show)
         $env:AT_LAMPSHOW = $show
         & pwsh -NoProfile -File $i -Command CaptureAttract -Source $spec -Ini $n -PrefPath $p -TimeoutSec 180 2>&1
      } -ArgumentList $invoke, $capSpec, $runIni, (Join-Path $rd 'pref'), $ranges[$k]
      $slotOf[$k] = $slot
      "run${k}: lamps $($ranges[$k]), SERVER slot $slot"
      for ($i = 0; $i -lt 5; $i++) { Start-Sleep -Seconds 1; Step-Watch }
      continue
   }
   $jobs[$k] = Start-Job -ScriptBlock {
      param($i, $v, $n, $p, $sec, $shard, $shards, $suite)
      $env:AT_SHARD = $shard; $env:AT_SHARDS = $shards; $env:AT_SUITE = $(if ($suite) { '1' } else { '' })
      & pwsh -NoProfile -File $i -Command Play -Source $v -Ini $n -PrefPath $p -TimeoutSec $sec 2>&1
   } -ArgumentList $invoke, $runVpx, $runIni, (Join-Path $rd 'pref'), $Seconds, $k, $total, ([bool]$Suite)   # brackets: without them the argument is the text '[bool]False', which is true
   $slotOf[$k] = $slot
   $logSrc[$k] = Join-Path $rd 'pref\vpinball.log'
   # a caption window under the copy: which test item is running, in a plain sentence, and the time left (Gary,
   # 2026-12-21). A job, so it stays tracked and is stopped below
   $capJobs += Start-Job -ScriptBlock {
      param($c, $lg, $it, $k, $n, $sec, $x, $su)
      & pwsh -NoProfile -STA -File $c -Log $lg -Items $it -Run $k -Runs $n -Seconds $sec -X $x -Y 900 -Width 360 -Suite:$su 2>&1
   } -ArgumentList $cap, $logSrc[$k], $items, $k, $total, $Seconds, $x, ([bool]$Suite)
   "run${k}: SERVER slot $slot (x $x) at $((Get-Date).ToString('HH:mm:ss'))"
   for ($i = 0; $i -lt 5; $i++) { Start-Sleep -Seconds 1; Step-Watch }   # stagger, and let this copy show up before the next count
   $new = @(Get-Process VPinballX* -ErrorAction SilentlyContinue | Where-Object { $_.Id -notin $before } | ForEach-Object Id)
   $script:myPids += $new
   foreach ($id in $new) { $pidRun[$id] = $k; try { (Get-Process -Id $id).PriorityClass = 'BelowNormal' } catch { } }   # Gary works on SERVER: his windows come first
}
while (@($jobs.Values | Where-Object State -eq 'Running').Count -or $cabLive) {
   Start-Sleep -Seconds 1
   Step-Watch
}
} finally {
   if ($cabOn) { Stop-CabRuns }
   foreach ($i in @($slotOf.Values)) { Remove-Slot $i }
}
Save-NewLog   # the last lines
$jobs.Values | ForEach-Object { Receive-Job $_ | Select-Object -Last 2 }
$jobs.Values | Remove-Job
if ($ranges) {
   $webp = @(Get-ChildItem $out -Recurse -Filter 'lamps_*.webp')
   foreach ($w in $webp) { python -I -c "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2])" $w.FullName ([IO.Path]::ChangeExtension($w.FullName, '.png')); "picture: $([IO.Path]::ChangeExtension($w.FullName, '.png'))" }
   if ($webp.Count -ne $ranges.Count) { "FAIL: $($webp.Count) of $($ranges.Count) pictures (see run<k>\pref\vpinball.log)"; exit 1 }
   exit 0
}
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
if ($Suite) {   # the pre-install suite's own report (shot windows, n/N made, ends, drops; script errors fail it loudly)
   $bspec = Join-Path $buildDir 'spec.json'; if (-not (Test-Path $bspec)) { $bspec = $spec }
   python -X utf8 (Join-Path $PSScriptRoot 'suite_report.py') ($logs -join ';') $bg (Join-Path $out 'suite') $bspec $buildDir
} else {
   python -X utf8 (Join-Path $PSScriptRoot 'plot_tracks.py') ($logs -join ';') $bg (Join-Path $out 'tracks') $checks
}
$plotCode = $LASTEXITCODE
# lamps: every playfield lamp lit by the ROM, at its drawn place, in its colours (check_lamps.py; the harness's lamp watch)
$lampArgs = @(($logs -join ';'), $spec, '--out', (Join-Path $out 'lamps.txt'))
$rt = Join-Path (Split-Path $vpx.FullName) 'roundtrip'   # the built .vpx converted back (Build-Table step 5): its light colours
if (Test-Path $rt) { $lampArgs += @('--pack', $rt) }
if ($Scenario) { $lampArgs += @('--need', "$needLamps") }   # a scenario lights only what its shots light: only the lamps it names must be lit
python -X utf8 (Join-Path $PSScriptRoot 'check_lamps.py') @lampArgs
$lampCode = $LASTEXITCODE
if ($lampCode -eq 2) { $lampCode = 0 }   # a build from before the lamp watch: nothing to check
# every run's log, reviewed: script errors, dialogs, missing files and sounds, plugin errors (Gary, 2026-12-21: "you
# should be looking at the logs after you run a test"). Only this test's runs, not older tags beside them
''
$runDirs = @($logSrc.Keys | Sort-Object | ForEach-Object { Join-Path $out "run$_" } | Where-Object { Test-Path $_ })
$reviewCode = 0
if ($runDirs) { & (Join-Path $PSScriptRoot 'Review-RunLogs.ps1') -RunDir $runDirs; $reviewCode = $LASTEXITCODE }
if ($reviewCode) { 'LOG REVIEW FAILED: script errors or dialogs in this test (table above); the shot results may not mean what they say' }
# exit: 1 = a shot (plot_tracks) or a lamp (check_lamps) FAILed, else 3 = the log review found script errors or a dialog, else 0
if ($plotCode) { exit $plotCode }
if ($lampCode) { exit $lampCode }
exit $(if ($reviewCode) { 3 } else { 0 })
