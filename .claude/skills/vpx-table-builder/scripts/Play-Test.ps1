# SERVER play test of an AUTOTEST build, with evidence. Runs -Runs copies of the table at once (each its own log folder,
# VPMU NVRAM folder, settings file capped at -Fps, window position, and share of the sweep via AT_SHARD/AT_SHARDS),
# captures the VPX windows every -ShotEvery seconds, samples load (CPU %, GPU %), then draws the ball paths and hops and
# checks the shots (plot_tracks.py over all runs' logs). Run it with run_in_background: it takes -Seconds plus ~15 s.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r24 [-Runs 2] [-Seconds 360] [-ShotEvery 15] [-Fps 60]
# Writes into build\<Rev>\: run<k>\ (pref folder with vpinball.log, pinmame folder, ini), shots\, load.csv, tracks_*.png.
# Real-time check: each run's VPMU log says "N frames run (X s), ... Y s of wall-clock time"; the report prints the
# emulated/wall ratio per run (1.0 = keeping up). Physics is 1000 Hz whatever the frame rate (src/physics/physconst.h).
# Exit 1 if a shot FAILs, else 3 if the log review (Review-RunLogs.ps1, printed last) finds script errors or a modal
# dialog (dialogs.log, from the window watch). At most 3 VPX at once on SERVER (-MaxServerCopies) and 3 on the cabinet
# (-CabinetMax), all sessions counted. Every copy takes one slot, on whichever machine it may use; with none free it waits
# in line, first come, first served (Test-Slots.ps1), looks again every 5 s, and the run's other copies play meanwhile.
# Cabinet copies (Gary's OK 2026-12-21: the cabinet is a test machine whenever he isn't playing): Cabinet-PlayTest.ps1 (the
# lock all play tests share, DCOM checks, NVRAM backup + hash check, stop at once if Gary starts a table). -CabinetRuns N runs
# N more copies there, numbered after the SERVER runs; all share the sweep (AT_SHARDS = all copies), and their logs land in
# the same run<k>\at.log layout, so one plot_tracks call reads both machines. -Runs 0 -CabinetRuns N = cabinet only.
#   pwsh -File Play-Test.ps1 -Title ehoh -Rev r76 -Runs 2 -CabinetRuns 3 -Tag both1
# -Scenario runs only the situations you name, without a rebuild (Gary, 2026-12-21: put the ball in the right place, run just
# that a few times, track the path). One string each; the report prints every path with speeds and marks the hits:
#   -Scenario 'lane corner: 61,480 2,-27 roll 1 x5 expect 32 83', 'flip:R:75 x3 expect 32'   (add 'gate' to open the control gate)
#   'trunk open: 225,860 -2,-34 roll 0.5 x3 after 25 26 27 wait 4 expect 34'   (after = switches closed first, as if hit: what the
#   game needs before the shot counts; wait = seconds for its motor, default 2)
#   'flip:R:50 x5 newgame expect 43 54'   (newgame = every try in a game of its own: a slam tilt, coins, START. For what a game
#   offers once, like the lit house. About 25 s more per try)
#   'skill d51 x4', 'flip:L:50 x3 newgame', 'lamps 183'   (a real skill shot: the game's own first ball, plunged from 51 deep and left
#   alone; the newgame item gives each further one its game. Read the FLASH lines. 'skill x3' without a depth puts the ball at the lane)
# -Tag puts this play test's runs in build\<Rev>\<Tag>\ (a new folder), so repeated tests of one build never mix logs.
param(
   [Parameter(Mandatory)][string]$Title,   # folder under titles/, or the full path of a title folder anywhere
   [Parameter(Mandatory)][string]$Rev,
   [int]$Runs = 1,
   [int]$Seconds = 360,
   [int]$ShotEvery = 15,
   [int]$Fps = 60,
   [int]$CabinetRuns = 0,
   [string]$Tag = '',
   [ValidateSet('', 'on', 'off')][string]$Vpw = '',   # force the F12 "VPW physics" option in every copy (AT_VPW); '' = the option as set
   [string[]]$Scenario = @(),    # only these situations: 'name: x,y vx,vy [roll 0..1] [xN] [gate] [newgame] [coil 13] [after 25 26 27 [wait 2]] [expect 32 83]' or '<item> [xN] [after ...] [expect ...]'
   [int]$Copies = 0,             # with -On: how many copies in all (instead of -Runs / -CabinetRuns)
   [Alias('Machine')][ValidateSet('auto', 'server', 'cabinet')][string]$On = 'auto',   # -Machine works too ($Host is reserved)
   [int]$CabinetMax = 3,         # cabinet slots, all sessions counted. Measured 2026-12-21 (SKILL.md "Cabinet test runs"): 3 copies hold real time, 4 don't
   [string]$SlotDir = 'F:\Spike2\builder\slots',
   [string]$LampShow = '',      # not a play test: pictures of the lamps in place. One run per range of lamp numbers, on SERVER or with -Machine cabinet there, e.g. '1-999,138-148': the script lights the range while the ROM boots (autotest.vbs ATLampShowStep) and VPX saves one off-screen still (-CaptureAttract: works with the RDP session disconnected), run<k>\lamps_<range>.webp and .png
   [switch]$GaryView,           # with -LampShow on SERVER: the stills as Gary sees them, without taking the cabinet: his view and picture settings (read from his live ini), 3840 x 2160, turned upright
   [int]$MaxServerCopies = 3,   # Gary, 2026-12-21 5:50 PM: 3, all sessions counted (4 froze his RDP; 2 for a while that day, before the restart and the below-normal priority)
   [string]$Work = 'F:\Spike2\builder',
   [string]$Ini = 'F:\Spike2\builder\test\server-test.ini',
   [string]$PinMameBase = '',   # roms junction + nvram the runs copy; default: <work_folder>\pinmame-test (New-TestRom.ps1), else the shared F:\Spike2\builder\pinmame-test (Elvira's)
   [switch]$Real,   # a load check of the table itself, the one without the test harness (a finished or an edited build): it sits in attract mode; script errors, dialogs and a machine that doesn't start fail it
   [switch]$Suite   # the pre-install suite (Suite-Test.ps1): AT_SUITE=1 on every copy, then suite_report.py instead of plot_tracks
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$spec = Join-Path $([IO.Path]::IsPathRooted($Title) ? $Title : (Join-Path $skill "titles\$Title")) 'spec.json'
$s = Get-Content $spec -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter ($Real ? '*.vpx' : '*AUTOTEST.vpx') | Select-Object -First 1
if (-not $vpx) { throw "no $($Real ? '' : 'AUTOTEST ').vpx in $out (build with -AutoTest, or -Real for a load check of the table itself)" }
if ($Real -and ($Suite -or $Scenario -or $LampShow)) { throw '-Real only loads the table: no -Suite, -Scenario or -LampShow' }
if ($Real -and -not $Tag) { $Tag = 'load' }
# Gary works on SERVER, and every waiting or watching run costs CPU there: this process and its helpers (captions, job hosts)
# run at below-normal priority; only the test tables themselves run at normal (below)
$me = Get-Process -Id $PID; try { $me.PriorityClass = 'BelowNormal' } catch { }
# --- slots: one claim file per running copy under $SlotDir, shared by every session, for both machines (Test-Slots.ps1,
# loaded by Cabinet-PlayTest.ps1). A claim names the Play-Test process (PID + start time); a claim whose process is gone is
# stale. The slot places the copy's windows and caption, so copies from different sessions tile side by side (Gary,
# 2026-12-21: three sessions' copy 0 stacked on one spot).
. (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')
New-Item -ItemType Directory -Force $SlotDir | Out-Null
Set-SlotConfig -Dir $SlotDir
function Remove-Slot([int]$i) {
   $p = Join-Path $SlotDir "slot$i.json"
   try { if ((Get-Content $p -Raw | ConvertFrom-Json).pid -eq $PID) { Remove-Item $p } } catch { }
}

$ranges = @($LampShow -split ',' | ForEach-Object Trim | Where-Object { $_ })
if ($ranges) {   # -Machine cabinet: there, off-screen too, at the cabinet's own 2160x3840; else SERVER
   $Runs = 0; $CabinetRuns = 0
   if ($On -eq 'cabinet') { $CabinetRuns = $ranges.Count } else { $Runs = $ranges.Count }
   $PSBoundParameters['Runs'] = $Runs; $PSBoundParameters['CabinetRuns'] = $CabinetRuns
   if (-not $Tag) { $Tag = 'lampshow' }
}
# --- which host runs each copy. -Runs / -CabinetRuns given: as given. Otherwise -Copies N (default 1) and -On:
# server | cabinet | auto (default): each copy takes the first slot that comes free on either machine; with both free the
# cabinet's, because Gary works on SERVER.
$auto = 0
if (-not ($PSBoundParameters.ContainsKey('Runs') -or $PSBoundParameters.ContainsKey('CabinetRuns'))) {
   if ($Copies -lt 1) { $Copies = 1 }
   $Runs = 0; $CabinetRuns = 0
   switch ($On) { 'server' { $Runs = $Copies }  'cabinet' { $CabinetRuns = $Copies }  'auto' { $auto = $Copies } }
}
$total = $Runs + $CabinetRuns + $auto
if ($total -lt 1) { throw 'nothing to run' }
# the sets lie in several folders on SERVER, so each title links its own: with another title's folder the game would not start
if (-not $PinMameBase) { $PinMameBase = @((Join-Path $Work "$($s.table.work_folder)\pinmame-test"), (Join-Path $Work 'pinmame-test')) | Where-Object { Test-Path $_ } | Select-Object -First 1 }
if (($Runs -or $auto) -and -not (Test-Path -LiteralPath (Join-Path $PinMameBase "roms\$($s.table.rom).zip"))) { throw "no $($s.table.rom).zip in $PinMameBase\roms: run New-TestRom.ps1 -Set $($s.table.rom) -WorkFolder $($s.table.work_folder)" }
"hosts: $(@($(if ($Runs) { "$Runs copy(ies) on SERVER" }), $(if ($CabinetRuns) { "$CabinetRuns on the cabinet" }), $(if ($auto) { "$auto copy(ies), each on the first free slot of either machine" })) -ne $null -join ', ')"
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
      $coil = if ($c -match '\scoil\s+(\d+)') { $Matches[1] } else { '' }   # pulsed 1 s after the ball is placed
      $new = if ($c -match '\snewgame\b') { 1 } else { 0 }
      if ($c -match "^\s*([^:;|]+):\s*($n),($n)\s+($n),($n)") {
         $m = $Matches; $name = $m[1].Trim(); $roll = if ($c -match "\sroll\s+($n)") { $Matches[1] } else { '0' }
         $cases["shot:$name"] = $exp; "$name;$($m[2]);$($m[3]);$($m[4]);$($m[5]);$roll;$rep;$gate;$first;$wait;$coil;$new"
      } elseif ($c -match '^\s*((?:flip|shot|plunge|dwell|phys):.+?)(?=\s+(?:x\d+|gate|newgame|coil|expect|after|wait|roll\s+[\d.]+)\b|\s*$)') {
         $name = $Matches[1]; if ($name -notlike 'phys:*') { $cases[$name] = $exp }   # physics items: physics_report.py judges them
         "$name;;;;;;$rep;$gate;$first;$wait;$coil;$new"
      } elseif ($c -match "^\s*fine\s+($n),($n)\s+($n),($n)\s*$") {   # log every ball inside this box every 1 ms (FINE lines): what does it hit there
         "fine;$($Matches[1]);$($Matches[2]);$($Matches[3]);$($Matches[4]);0;0;0;;0"
      } elseif ($c -match '^\s*skill\b') {   # the skill shot: each served ball is plunged and dropped through the spec's top lane first (N times)
         if (-not $s.test.skill_switch) { throw 'the spec has no test.skill_switch' }
         if ($c -match '\sd(\d+(?:\.\d+)?)\b') {   # 'skill d51 x4': the game's own ball, plunged from that depth and left alone (a real skill shot; read the FLASH lines)
            $cases["skill:d$($Matches[1])"] = @(); "skill;$($Matches[1]);;;;;$rep;0;;0"
         } else { $cases["skill:$($s.test.skill_switch)"] = @("$($s.test.skill_switch)"); "skill;;;;;;$rep;0;;0" }
      } elseif ($c -match '^\s*lamps\s+([\d ,]+)$') {   # these lamps must light; every flash of them is logged (FLASH)
         $needLamps = @($Matches[1] -split '[ ,]+' | Where-Object { $_ }) -join ','; "lamps;;;;;;0;0;$needLamps;0"
      } else { throw "cannot read the scenario '$c' (name: x,y vx,vy [roll 0..1] [xN] [gate] [expect 32 83])" }
   }
   $env:AT_SCENARIO = $rows -join '|'
   "scenario: $env:AT_SCENARIO"
   if (-not $Tag) { throw '-Scenario needs a -Tag (a new folder per try, so paths can be compared)' }
}
if ($Tag) { $out = Join-Path $out $Tag }   # the runs, shots, load and plots of this play test; the build stays one up
$autoHosts = 'cabinet', 'server'   # in this order
$old = @(0..($total - 1) | Where-Object { Test-Path (Join-Path $out "run$_\at.log") })
if ($old -and $CabinetRuns) { throw "run$($old[0])\at.log exists in $out (a new -Tag keeps tests apart)" }
elseif ($old -and $auto) { $autoHosts = @('server'); "note: run$($old[0])\at.log exists in $out, so SERVER only (a new -Tag lets the cabinet help)" }
$shots = Join-Path $out 'shots'
New-Item -ItemType Directory -Force $shots | Out-Null
$checks = $spec
if ($Scenario) {   # the report checks only these situations (none when they are all physics items: physics_report.py judges those, repeat_report.py the phys:repeat ones); the table's parts stay (ramps, for the hop filter)
   $checks = Join-Path $out 'scenario.json'
   [ordered]@{ scenario = $cases; parts = $s.parts; test = @{ lock_watch = $s.test.lock_watch } } | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $checks -Encoding utf8
}
$invoke = Join-Path $skill '..\vpx-table-author\shared\scripts\Invoke-Vpx.ps1'
$baseIni = Get-Content $Ini -Raw
if ($GaryView) {   # a window can't be larger than SERVER's screen, so half his size, drawn twice as fine (AAFactor 2)
   if (-not $ranges -or $CabinetRuns) { throw '-GaryView goes with -LampShow on SERVER; on the cabinet Measure-Speed.ps1 -Plan ("still": true) takes them' }
   foreach ($l in Get-Content -LiteralPath 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\VPinballX.ini') {
      if ($l -match '^(ViewCab\w+|BGSet|CabinetAutofitMode|MSAASamples|FXAA|Sharpen|SSRefl)\s*=\s*(\S+)\s*$') { $gk, $gv = $Matches[1], $Matches[2]; if ($baseIni -notmatch "(?m)^$gk\s*=") { throw "$gk is not in $Ini" }; $baseIni = $baseIni -replace "(?m)^$gk\s*=.*$", "$gk = $gv" }
   }
   $baseIni = $baseIni -replace '(?m)^AAFactor\s*=.*$', 'AAFactor = 2.0'
}
$t0 = Get-Date
$logSrc = @{}
$saver = Join-Path $PSScriptRoot 'Save-ProcessWindows.ps1'
$load = Join-Path $out 'load.csv'
'elapsed_s,cpu_pct,gpu_pct,vpx_processes,cab_cpu_pct,cab_gpu_pct' | Set-Content $load
$next = $ShotEvery; $nextLoad = 5; $nextCab = 0
# VPX keeps one log of at most 5 MB: when it fills, VPX deletes it and starts a new one (src/utils/Logger.cpp:161, plog's rollLogFiles). A long
# run's ball tracks pass that (r73 kept only its last 2-10 minutes). So each log's new lines go into run<k>\at.log as they come, and a second name
# (a hard link beside the log) keeps the deleted file readable until its last lines are copied too: without it, what VPX wrote since the last look
# (every 5 s) was gone, 2.2 s of r155m610's run0. Every join is marked in at.log; suite_report.py names one that may have lost lines.
$logPos = @{}; $logRolls = @{}
function Read-LogFrom([string]$file, [long]$pos, [string]$dst) {   # appends what $file holds after $pos to $dst; returns the new position
   $fs = [IO.File]::Open($file, 'Open', 'Read', 'ReadWrite')
   try {
      if ($fs.Length -gt $pos) { $fs.Seek($pos, 'Begin') | Out-Null; $buf = New-Object byte[] ($fs.Length - $pos); $n = $fs.Read($buf, 0, $buf.Length); $pos += $n
         $a = [IO.File]::Open($dst, 'Append', 'Write', 'Read'); $a.Write($buf, 0, $n); $a.Close() }
   } finally { $fs.Close() }
   $pos
}
function Save-NewLog([switch]$Last) {
   foreach ($k in @($logSrc.Keys)) {
      $src = $logSrc[$k]; $dst = Join-Path $out "run$k\at.log"; $keep = "$src.keep"
      if (-not (Test-Path -LiteralPath $src)) { continue }
      try {
         if ((Get-Item -LiteralPath $src).Length -lt [long]$logPos[$k]) {   # rolled over: the rest of the old file, then the new one from its start
            $lost = $true
            if (Test-Path -LiteralPath $keep) { $null = Read-LogFrom $keep $logPos[$k] $dst; Remove-Item -LiteralPath $keep -Force; $lost = $false }
            [IO.File]::AppendAllText($dst, "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') INFO  [Play-Test] log rolled over: $(if ($lost) { 'lines may be lost' } else { 'nothing lost' })`r`n")
            $logPos[$k] = 0; $logRolls[$k] = @($logRolls[$k] | Where-Object { $_ }) + $(if ($lost) { 'lost' } else { 'whole' })
         }
         if (-not (Test-Path -LiteralPath $keep)) { try { $null = New-Item -ItemType HardLink -Path $keep -Target $src -ErrorAction Stop } catch { } }
         $logPos[$k] = Read-LogFrom $src ([long]$logPos[$k]) $dst
         if ($Last) { Remove-Item -LiteralPath $keep -Force -ErrorAction SilentlyContinue }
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
# SERVER's CPU and GPU load, read in this process. (Until 2026-12-21 every run, waiting ones too, started nvidia-smi and
# asked WMI for it every 5 s: 60 + 300 ms of CPU each time, plus WMI's own process)
if (-not ('PtLoad' -as [type])) {
   Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class PtLoad {
  [DllImport("kernel32.dll")] static extern bool GetSystemTimes(out long idle, out long kernel, out long user);
  [StructLayout(LayoutKind.Sequential)] struct Util { public uint gpu, mem; }
  [DllImport("nvml.dll")] static extern int nvmlInit_v2();
  [DllImport("nvml.dll")] static extern int nvmlDeviceGetHandleByIndex_v2(uint i, out IntPtr d);
  [DllImport("nvml.dll")] static extern int nvmlDeviceGetUtilizationRates(IntPtr d, out Util u);
  static long i0, a0; static IntPtr dev; static int state;
  public static int Cpu() { long i,k,u; GetSystemTimes(out i, out k, out u); long all=k+u; int r = all==a0 ? 0 : (int)Math.Round(100.0*(1-(double)(i-i0)/(all-a0))); i0=i; a0=all; return r; }   // average since the last call
  public static int Gpu() { try { if (state==0) state = nvmlInit_v2()==0 && nvmlDeviceGetHandleByIndex_v2(0, out dev)==0 ? 1 : -1; Util u; return state==1 && nvmlDeviceGetUtilizationRates(dev, out u)==0 ? (int)u.gpu : -1; } catch { state=-1; return -1; } }
}
'@
}
$null = [PtLoad]::Cpu()
# one pass of the watch: logs, cabinet checks, load, screenshots, and slots of finished SERVER copies freed. A run that only
# waits has nothing to watch
$nextLog = 0; $nextCabLoad = 0; $cabLoad = ','
function Step-Watch {
   if (-not $logSrc.Count -and -not $jobs.Count) { return }
   if (((Get-Date) - $t0).TotalSeconds -ge $script:nextLog) { $script:nextLog = ((Get-Date) - $t0).TotalSeconds + 5; Save-NewLog }
   if (((Get-Date) - $t0).TotalSeconds -ge $script:nextDlg) { $script:nextDlg = ((Get-Date) - $t0).TotalSeconds + 2; Watch-Dialogs }
   foreach ($k in @($slotOf.Keys)) { if ($jobs[$k].State -ne 'Running') { Remove-Slot $slotOf[$k]; $slotOf.Remove($k) } }
   if ($script:cabLive -and ((Get-Date) - $t0).TotalSeconds -ge $script:nextCab) {
      $script:nextCab = ((Get-Date) - $t0).TotalSeconds + 2
      $script:cabLive = Watch-CabRuns
      if ($script:Cab.Aborted) { "cabinet: $($script:Cab.Aborted)"; $script:Cab.Aborted = $null }   # (each copy frees its slot as soon as it is done)
   }
   $el = [int]((Get-Date) - $t0).TotalSeconds
   $procs = if ($script:myPids.Count -and ($el -ge $script:nextLoad -or $el -ge $script:next)) { @(Get-Process -Id $script:myPids -ErrorAction SilentlyContinue | Where-Object { $_.Name -like 'VPinballX*' -and $_.StartTime -gt $t0 }) } else { @() }
   if ($el -ge $script:nextLoad) {
      $script:nextLoad = $el + 5
      $cpu = [PtLoad]::Cpu(); $gpu = [PtLoad]::Gpu()
      $cl = ','
      if ($script:cabLive -and $el -ge $script:nextCabLoad) { $script:nextCabLoad = $el + 15; try { $cl = Get-CabLoad } catch { } }
      "$el,$cpu,$gpu,$($procs.Count),$cl" | Add-Content $load
   }
   if ($el -ge $script:next) {
      $script:next = $el + $ShotEvery
      foreach ($p in $procs) { try { & $saver -ProcessId $p.Id -OutPrefix (Join-Path $shots ('t{0:D3}_p{1}' -f $el, $p.Id)) | Out-Null } catch { } }
   }
}
$cabOn = $false; $cabLive = $false
# --- the copies still to start, one line per set of machines they may use. Each line holds one ticket, for its next copy
$lines = @(
   # in the suite the cabinet's copies come first in number: copy 0 has the plunges
   if ($CabinetRuns) { $c0 = $Suite ? 0 : $Runs; @{ Hosts = @('cabinet'); Ks = [Collections.Generic.List[int]]@($c0..($c0 + $CabinetRuns - 1)); Ticket = 0; Said = ''; Next = [datetime]::MinValue } }
   if ($Runs) { $c0 = $Suite ? $CabinetRuns : 0; @{ Hosts = @('server'); Ks = [Collections.Generic.List[int]]@($c0..($c0 + $Runs - 1)); Ticket = 0; Said = ''; Next = [datetime]::MinValue } }
   # the suite's copy 0 has the plunges: cabinet only (SERVER with three copies runs the game's CPU at 0.86-0.92 of real time)
   $pin = $Suite -and $auto -and 'cabinet' -in $autoHosts
   if ($pin) { @{ Hosts = @('cabinet'); Ks = [Collections.Generic.List[int]]@(0); Ticket = 0; Said = ''; Next = [datetime]::MinValue } }
   if ($auto -gt [int]$pin) { @{ Hosts = @($autoHosts); Ks = [Collections.Generic.List[int]]@([int]$pin..($auto - 1)); Ticket = 0; Said = ''; Next = [datetime]::MinValue } }
)
$label = "$($s.table.work_folder)-$Rev$(if ($Tag) { "-$Tag" })"
function Get-NextCopy {
   # one try: the first copy that gets a slot now (K, On, Slot, Line), or nothing. Says why it waits when the reason changes.
   # Only the first in line for a machine looks at that machine, every 5 s; the others read the ticket files, every 10 s
   foreach ($q in $lines) {
      if (-not $q.Ks.Count -or (Get-Date) -lt $q.Next) { continue }
      $k = $q.Ks[0]; $run = "$out run$k"
      if (-not $q.Ticket) { $q.Ticket = New-SlotTicket $q.Hosts $run }
      Update-SlotTicket $q.Ticket
      $why = @(); $q.Next = (Get-Date).AddSeconds(10)
      $line = @(Get-SlotTickets | Where-Object { $_.Number -lt $q.Ticket -and -not $_.Hung })
      foreach ($h in $q.Hosts) {
         $ahead = @($line | Where-Object { $h -in $_.Hosts }).Count
         if ($ahead) { $why += "$($h -eq 'server' ? 'SERVER' : $h): $ahead ahead in the line"; continue }
         $q.Next = (Get-Date).AddSeconds(5)
         $r = if ($h -eq 'server') { Enter-ServerSlot $q.Ticket $run $MaxServerCopies }
              else { Request-CabSlot $q.Ticket $run $k $label $CabinetMax $Seconds }
         if ($r.Slot -ge 0) {
            Remove-SlotTicket $q.Ticket; $q.Ticket = 0; $q.Said = ''; $q.Ks.RemoveAt(0)
            return [pscustomobject]@{ K = $k; On = $h; Slot = $r.Slot; Line = $q }
         }
         if ($r.Down -and $q.Hosts.Count -eq 1) { Write-Host "cabinet: no answer for 5 min, $($q.Ks.Count) copy(ies) not run: $($r.Why)"; $q.Ks.Clear(); Remove-SlotTicket $q.Ticket; $q.Ticket = 0 }
         $why += $r.Why
      }
      $why = $why -join '; '
      if ($q.Ks.Count -and $why -ne $q.Said) { Write-Host "$(Get-Date -Format HH:mm:ss) run$k waits for a slot (ticket $($q.Ticket)): $why"; $q.Said = $why }
   }
}
try {
while ($true) {
   # the next copy that gets a slot; until then the running ones are watched
   $turn = $null
   while (-not $turn -and @($lines | Where-Object { $_.Ks.Count }).Count) {
      $turn = Get-NextCopy
      if (-not $turn) { Start-Sleep -Seconds $(if ($logSrc.Count -or $jobs.Count) { 2 } else { 5 }); Step-Watch }
   }
   if (-not $turn) { break }
   $k = $turn.K; $slot = $turn.Slot; $turn.Line.Next = [datetime]::MinValue   # one more may fit right away
   if ($turn.On -eq 'cabinet') {
      try {
         Start-CabRuns -Indices $k -Slots $slot -Shards $total -RunRoot $out -Vpx $vpx -BaseIni $baseIni -Seconds $Seconds -Fps $Fps `
            -Rom $s.table.rom -PinMameBase $PinMameBase -Items $items -Label $label -Vpw $(@{ on = '1'; off = '0' }[$Vpw] ?? '') -LampShow $(if ($ranges) { $ranges[$k] } else { '' })
         $cabOn = $true; $cabLive = $true
         New-Item -ItemType Directory -Force (Join-Path $out "run$k") | Out-Null
         $logSrc[$k] = @($script:Cab.Runs | Where-Object K -eq $k)[-1].Log
         "run${k}: cabinet slot $slot (x $(20 + 380 * $slot)) at $((Get-Date).ToString('HH:mm:ss')), in $($script:Cab.Dir)"
      } catch {
         "cabinet: run$k not started: $_"
         if ("$_" -eq 'Gary is playing') { $turn.Line.Ks.Insert(0, $k) }   # back in line: it never ran
         elseif ('server' -in $turn.Line.Hosts) { $turn.Line.Hosts = @('server'); $turn.Line.Ks.Insert(0, $k); "run${k}: waits for a SERVER slot instead" }
      }
      continue
   }
   $slotOf[$k] = $slot   # from here on it is given back, whatever happens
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
   if ($ranges) { $txt = $txt -replace '(?m)^PlayfieldWidth = .*$', "PlayfieldWidth = $($GaryView ? 1920 : 1080)" -replace '(?m)^PlayfieldHeight = .*$', "PlayfieldHeight = $($GaryView ? 1080 : 1920)" }   # a still is drawn at the window's size and then enlarged
   $runIni = Join-Path $rd 'test.ini'
   Set-Content -Path $runIni -Value $txt -Encoding utf8
   $before = @(Get-Process VPinballX* -ErrorAction SilentlyContinue | ForEach-Object Id)
   if ($ranges) {   # a still of the playfield 6 s in: the script lights the lamps from 3 s to 12 s
      $capSpec = Join-Path $rd 'capture.json'
      [ordered]@{ version = 1; table = $runVpx; mode = 'still'; hide = $true; startupWaitSeconds = 5
         displays = @(@{ id = 'playfield'; width = $($GaryView ? 3840 : 1080); height = $($GaryView ? 2160 : 1920); file = (Join-Path $rd "lamps_$($ranges[$k]).webp") }) } | ConvertTo-Json -Depth 4 | Set-Content $capSpec -Encoding utf8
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
      param($i, $v, $n, $p, $sec, $shard, $shards, $suite, $vpw)
      $env:AT_SHARD = $shard; $env:AT_SHARDS = $shards; $env:AT_SUITE = $(if ($suite) { '1' } else { '' }); $env:AT_VPW = $vpw
      & pwsh -NoProfile -File $i -Command Play -Source $v -Ini $n -PrefPath $p -TimeoutSec $sec 2>&1
   } -ArgumentList $invoke, $runVpx, $runIni, (Join-Path $rd 'pref'), $Seconds, $k, $total, ([bool]$Suite), $(@{ on = '1'; off = '0' }[$Vpw] ?? '')   # brackets: without them the argument is the text '[bool]False', which is true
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
   # the table itself at normal priority (it inherits this process's below-normal). Below normal it starves whenever SERVER is
   # full: other sessions' tool calls alone take a third of the CPU. Measured 2026-12-21, 3 copies, CPU at 100%: Stern CPU
   # 0.44-0.60 of real time below normal, 0.86-0.92 at normal; a normal program waited 1 ms (99%: 31 ms) for the CPU
   foreach ($id in $new) { $pidRun[$id] = $k; try { (Get-Process -Id $id).PriorityClass = 'Normal' } catch { } }
}
while (@($jobs.Values | Where-Object State -eq 'Running').Count -or $cabLive) {
   Start-Sleep -Seconds 2
   Step-Watch
}
} finally {
   Stop-CabRuns
   foreach ($q in $lines) { Remove-SlotTicket $q.Ticket }
   foreach ($i in @($slotOf.Values)) { Remove-Slot $i }
}
if (-not $logSrc.Count -and -not ($ranges -and $jobs.Count)) { 'no copy ran'; if ($script:Cab) { $script:Cab.Report | ForEach-Object { "cabinet: $_" } }; exit 2 }
$Runs = $jobs.Count   # how many really ran on SERVER
Save-NewLog -Last   # the last lines
foreach ($k in ($logRolls.Keys | Sort-Object)) { "log: run$k's 5 MB log rolled over $($logRolls[$k].Count) time(s), $(if ($logRolls[$k] -contains 'lost') { 'LINES MAY BE LOST at a join (see [Play-Test] in at.log)' } else { 'nothing lost' })" }
$jobs.Values | ForEach-Object { Receive-Job $_ | Select-Object -Last 2 }
$jobs.Values | Remove-Job
if ($ranges) {
   if ($script:Cab) {   # the cabinet's pictures come back beside their log
      foreach ($r in $script:Cab.Runs) { Get-ChildItem -LiteralPath $r.Dir -Filter 'lamps_*.webp' | Copy-Item -Destination (Join-Path $out "run$($r.K)") }
      $script:Cab.Report | ForEach-Object { "cabinet: $_" }
   }
   $webp = @(Get-ChildItem $out -Recurse -Filter 'lamps_*.webp')
   foreach ($w in $webp) { python -I -c "import sys; from PIL import Image; im = Image.open(sys.argv[1]).convert('RGB'); (im.rotate(-90, expand=True) if sys.argv[3] == '1' else im).save(sys.argv[2])" $w.FullName ([IO.Path]::ChangeExtension($w.FullName, '.png')) $($GaryView ? 1 : 0); "picture: $([IO.Path]::ChangeExtension($w.FullName, '.png'))" }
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
$plotCode = 0; $lampCode = 0
if ($Real) {   # no harness, so nothing to plot: did the script and the machine start
   foreach ($lg in $logs) {
      $ran = [bool](Select-String -LiteralPath $lg -Pattern 'Starting script' -Quiet); $rom = [bool](Select-String -LiteralPath $lg -Pattern 'frames run \(\d+ s\)' -Quiet)
      "load check of $($vpx.Name): script started: $ran, machine running: $rom"
      if (-not ($ran -and $rom)) { $plotCode = 1 }
   }
   if (-not $logs) { $plotCode = 1 }
} else {
$bg = Join-Path $Work "$($s.table.work_folder)\review\photo\playfield.png"   # the rectified overhead photo
if (-not (Test-Path $bg)) { $bg = Join-Path $Work "$($s.table.work_folder)\review\photo\le.png" }   # Elvira's name for it
if (-not (Test-Path $bg)) { $bg = Join-Path $Work "$($s.table.work_folder)\$($s.table.playfield_image)" }
if ($Suite) {   # the pre-install suite's own report (shot windows, n/N made, ends, drops; script errors fail it loudly)
   $bspec = Join-Path $buildDir 'spec.json'; if (-not (Test-Path $bspec)) { $bspec = $spec }
   python -X utf8 (Join-Path $PSScriptRoot 'suite_report.py') ($logs -join ';') $bg (Join-Path $out 'suite') $bspec $buildDir
} else {
   python -X utf8 (Join-Path $PSScriptRoot 'plot_tracks.py') ($logs -join ';') $bg (Join-Path $out 'tracks') $checks
}
$plotCode = $LASTEXITCODE
if ($Scenario -match '^\s*phys:') {   # physics items named by the scenario: n of N good per item (physics_report.py VERDICTS)
   ''
   python -X utf8 (Join-Path $PSScriptRoot 'physics_report.py') --items $out
   if ($LASTEXITCODE -and -not $plotCode) { $plotCode = $LASTEXITCODE }
}
# lamps: every playfield lamp lit by the ROM, at its drawn place, in its colours (check_lamps.py; the harness's lamp watch)
$lampArgs = @(($logs -join ';'), $spec, '--out', (Join-Path $out 'lamps.txt'))
$rt = Join-Path (Split-Path $vpx.FullName) 'roundtrip'   # the built .vpx converted back (Build-Table step 5): its light colours
if (Test-Path $rt) { $lampArgs += @('--pack', $rt) }
$ti = if (Test-Path $items) { Get-Content $items -Raw | ConvertFrom-Json }
if ($Scenario -or $ti.physics -or ($Suite -and @($ti.items.PSObject.Properties.Name) -like 'basic:*')) { $lampArgs += @('--need', "$needLamps") }   # a scenario lights only what its shots light, a basic check and drops hardly play at all: only the lamps it names must be lit
python -X utf8 (Join-Path $PSScriptRoot 'check_lamps.py') @lampArgs
$lampCode = $LASTEXITCODE
if ($lampCode -eq 2) { $lampCode = 0 }   # a build from before the lamp watch: nothing to check
}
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
