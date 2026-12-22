# Review every run log of a play test, so nothing VPX showed on screen goes unseen (Gary, 2026-12-21: "you should be
# looking at the logs after you run a test"). Groups the distinct problem lines of all runs and prints one table:
#   count | first time | class | runs | message
#   pwsh -File Review-RunLogs.ps1 -RunDir F:\Spike2\builder\elvira\build\r83\q1        # a play test (its run<k> folders)
#   pwsh -File Review-RunLogs.ps1 -RunDir F:\...\build\r83                              # a whole revision, every tag
#   pwsh -File Review-RunLogs.ps1 -RunDir F:\...\q1\run0, F:\...\q1\run1                # given runs only (Play-Test does this)
# A run is a folder with at.log (Play-Test's copy of the whole run: the 5 MB vpinball.log can roll over) or
# pref\vpinball.log, plus dialogs.log if Play-Test saw a modal box open.
# Classes (see references/lessons.md, "log review"):
#   dialog  - a modal box was open (dialogs.log, from Play-Test's window watch), "Script hang detected" (VPX interrupts a
#             script call that has not returned for 1 s), an AskUser question, or a ShowMessage error (modal while the
#             table loads). A modal box stops VPX until someone closes it. A script MsgBox is NOT in vpinball.log at all:
#             only the window watch sees it.
#   script  - VBScript runtime/compile errors (Player::OnScriptError; during play VPX shows them as a 5 s notification
#             "Runtime error: ..." and logs them), and errors a plugin passes back to the script.
#   missing - files, ROM sets, settings not found.     sound - a sound the script plays that the table does not have.
#   plugin / other - every other ERROR, WARN or FATAL line, and INFO lines that say not found / can't / unable / failed.
# The harness's own Script.Print 'AT ...' lines are not reviewed here (plot_tracks.py reads them).
# Exit 1 if any dialog or script line is left after the allowlist, else 0.
param(
   [Parameter(Mandatory)][string[]]$RunDir,
   [int]$Width = 110   # message column width
)
$ErrorActionPreference = 'Stop'

# Known-harmless lines, each with the reason. Keep it small: anything new must be looked at first.
$allow = @(
   @{ rx = 'sound device was not found \(\), using default'; why = 'the test ini names no sound device; VPX uses the default one' }
   @{ rx = 'Failed to open default SDL device|Failed to open SDL audio device|Failed to initialize miniaudio for (backglass|playfield) sounds'
      why = 'no audio device (SERVER over a disconnected RDP session): a play test needs no sound' }
   @{ rx = 'Unable to load file: (ledcontrol|GlobalPlugIn)\.vbs'
      why = 'core.vbs loads these optional scripts only if present and clears the error (core.vbs, end of file)' }
)

# --- the runs
$runs = [ordered]@{}
foreach ($d in $RunDir) {
   $d = (Resolve-Path -LiteralPath $d).Path.TrimEnd('\')
   $found = @(Get-ChildItem -LiteralPath $d -Recurse -File -Include at.log, vpinball.log, dialogs.log -ErrorAction SilentlyContinue)
   foreach ($f in $found) {
      $rd = $f.DirectoryName -replace '\\pref$', ''
      if (-not $runs.Contains($rd)) { $runs[$rd] = @{ log = $null; dialogs = $null } }
      switch ($f.Name) {
         'at.log' { $runs[$rd].log = $f.FullName }
         'vpinball.log' { if (-not $runs[$rd].log) { $runs[$rd].log = $f.FullName } }
         'dialogs.log' { $runs[$rd].dialogs = $f.FullName }
      }
   }
}
if (-not $runs.Count) { "log review: no run logs under $($RunDir -join ', ')"; exit 0 }
# run labels: relative to the deepest folder all runs share
$keys = @($runs.Keys)
$base = $keys[0]
while ($base -and @($keys | Where-Object { $_ -ne $base -and -not $_.StartsWith($base + '\', 'OrdinalIgnoreCase') }).Count) { $base = Split-Path $base -Parent }
if ($keys.Count -eq 1) { $base = Split-Path $base -Parent }
function Get-Label([string]$rd) {
   if (-not $base) { $rd } elseif ($rd -eq $base) { "$(Split-Path $rd -Leaf) (build)" } else { $rd.Substring($base.Length + 1) }
}

# --- read and group
$lineRx = '^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d)\.\d+ (\w+)\s+\[[^\]]*\] \[([^\]]*)\] (.*)$'
$pre = ' (ERROR|WARN |FATAL) | DIALOG |not found|can.t |cannot |unable|fail'
$groups = @{}; $allowed = @{}
function Get-Class([string]$sev, [string]$fn, [string]$msg) {
   if ($sev -eq 'DIALOG' -or $msg -match 'Script hang detected|Hanging script detected' -or $fn -match '^AskUser@' -or ($fn -match '^ShowMessage@' -and $sev -ne 'INFO')) { return 'dialog' }
   if ($fn -match 'OnScriptError@' -or $msg -match '^Script error reported by plugin') { return 'script' }
   if ($msg -match 'sound was not found') { return 'sound' }
   if ($msg -match "not found|Unable to load file|could not be opened|Unknown (game )?setting|Failed to start emulation|path is not defined|can.t find") { return 'missing' }
   if ($fn -match ':' -or $msg -match '(?i)plugin') { return 'plugin' }
   'other'
}
foreach ($rd in $runs.Keys) {
   $label = Get-Label $rd
   foreach ($file in @($runs[$rd].log, $runs[$rd].dialogs)) {
      if (-not $file) { continue }
      foreach ($m in Select-String -LiteralPath $file -Pattern $pre -Encoding utf8) {
         if ($m.Line -notmatch $lineRx) { continue }
         $time = $Matches[2]; $sev = $Matches[3]; $fn = $Matches[4]; $msg = $Matches[5]
         if ($fn -match 'DebuggerModule::Print') { continue }   # Script.Print: the harness's own lines
         if ($sev -eq 'INFO' -and $msg -notmatch "(?i)not found|can.t |cannot |unable|fail") { continue }
         $a = $allow | Where-Object { $msg -match $_.rx } | Select-Object -First 1
         if ($a) { $allowed[$a.why] = 1 + [int]$allowed[$a.why]; continue }
         $cls = Get-Class $sev $fn $msg
         # script errors keep their line and column (they name the place); other lines group with numbers masked
         $key = if ($cls -eq 'script' -or $cls -eq 'dialog') { $msg } else { $msg -replace '\d+', '#' }
         $key = "$cls|$key"
         $g = $groups[$key]
         if (-not $g) { $g = $groups[$key] = @{ cls = $cls; msg = $msg; n = 0; first = "$($Matches[1]) $time"; runs = [ordered]@{} } }
         $g.n++
         if ("$($Matches[1]) $time" -lt $g.first) { $g.first = "$($Matches[1]) $time" }
         $g.runs[$label] = 1 + [int]$g.runs[$label]
      }
   }
}

# --- report
$order = @{ dialog = 0; script = 1; missing = 2; plugin = 3; sound = 4; other = 5 }
$rows = @($groups.Values | Sort-Object @{ e = { $order[$_.cls] } }, @{ e = { -$_.n } })
$bad = @($rows | Where-Object { $_.cls -in 'dialog', 'script' })
"log review: $($runs.Count) run(s) under $(if ($base) { $base } else { '(several drives)' }); $($rows.Count) distinct problem(s), $($bad.Count) of them script errors or dialogs"
if ($rows.Count) {
   '{0,3} | {1,7} | {2,-8} | {3,-7} | {4,-4} | {5}' -f '#', 'count', 'first', 'class', 'runs', 'message'
   $i = 0
   foreach ($r in $rows) {
      $i++; $r.i = $i
      $msg = $r.msg -replace '\s+', ' '
      if ($msg.Length -gt $Width) { $msg = $msg.Substring(0, $Width - 3) + '...' }
      $rn = if ($r.runs.Count -eq $runs.Count -and $runs.Count -gt 1) { 'all' } else { "$($r.runs.Count)" }
      '{0,3} | {1,7} | {2,-8} | {3,-7} | {4,-4} | {5}' -f $i, $r.n, $r.first.Substring(11), $r.cls, $rn, $msg
   }
   # which runs, for the lines not in every run
   $part = @($rows | Where-Object { $_.runs.Count -lt $runs.Count -or $runs.Count -eq 1 })
   if ($part -and $runs.Count -gt 1) {
      'runs per line, (count) in each run:'
      foreach ($r in $part) {
         $names = @($r.runs.Keys | ForEach-Object { "$_($($r.runs[$_]))" })
         $more = if ($names.Count -gt 8) { " +$($names.Count - 8) more" } else { '' }
         '{0,5}: {1}{2}' -f "#$($r.i)", (($names | Select-Object -First 8) -join ' '), $more
      }
   }
}
if ($allowed.Count) { 'allowlisted (harmless): ' + (($allowed.GetEnumerator() | ForEach-Object { "$($_.Value) x $($_.Key)" }) -join '; ') }
$dlg = @($rows | Where-Object cls -eq 'dialog')
if ($dlg) {
   ''
   '!!! DIALOG: a modal box or a hung script call was seen. VPX stops until the box is closed, so the run behind it is'
   '!!! not a valid test from that time on. Read the box text above (and the dialog_* screenshots in shots\).'
}
if ($bad) { exit 1 }
exit 0
