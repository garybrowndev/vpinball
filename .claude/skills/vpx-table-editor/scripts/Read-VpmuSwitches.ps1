<#
.SYNOPSIS
  Sum VPMU's "switch closures:" and "solenoid pulses:" summary lines in vpinball.log, for one table run.
  This is the cheapest proof that the real game code saw a switch: VPMU logs "<switch>x<count>" every few seconds.

.EXAMPLE
  # everything since the EDIT table's script loaded, watching the switches and coils the Godzilla recipe touches
  pwsh -File Read-VpmuSwitches.ps1 -Since 'limited edition 2.6 VPMU EDIT.vbs' -Switches 37,51,58,59,62 -Coils 16

.NOTES
  A closure is at least ~34 ms, so a fast spinner is counted up to ~25 turns a second (VPMU spike2 README).
  Judge a spinner by "more than one count per pass", not by matching the number of turns.
#>
param(
   [string]$Log = 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log',
   [string]$Since = '',          # text of a log line to start after (the LAST match), e.g. the table's "Loading script" path
   [int[]]$Switches = @(),
   [int[]]$Coils = @()
)
$fs = [IO.File]::Open($Log, 'Open', 'Read', 'ReadWrite')
try { $lines = (New-Object IO.StreamReader($fs)).ReadToEnd() -split "`r?`n" } finally { $fs.Dispose() }
$start = 0
if ($Since) {
   $hit = $lines | Select-String -SimpleMatch $Since | Select-Object -Last 1
   if (-not $hit) {
      # Seen 2026-12-20: after a 4-minute game the log held only its last ~70 s (the table-load lines were gone).
      Write-Warning "'$Since' not found: the log no longer has the table's start. Summing the whole file ($($lines.Count) lines, from $($lines[0].Substring(0, 23)))."
   } else {
      $start = $hit.LineNumber
      "from line $start : $($hit.Line.Substring(0, [Math]::Min(120, $hit.Line.Length)))"
   }
}
# No -Since: start at the last table load in the file (a -PrefPath log holds one run).
if (-not $Since) {
   for ($i = $lines.Count - 1; $i -ge 0; $i--) { if ($lines[$i] -match '\] LoadGameFromFilename ') { $start = $i + 1; break } }
}
# Stop at the next table load, so a later run of another table isn't summed in.
$end = $lines.Count - 1
for ($i = $start; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '\] LoadGameFromFilename ') { $end = $i - 1; break } }
"to line $($end + 1)"
$lines = $lines[0..$end]
$sw = @{}; $co = @{}
foreach ($l in $lines[$start..($lines.Count - 1)]) {
   if ($l -match 'switch closures:(.*)$') { foreach ($m in [regex]::Matches($Matches[1], '(\d+)x(\d+)')) { $sw[[int]$m.Groups[1].Value] += [int]$m.Groups[2].Value } }
   elseif ($l -match 'solenoid pulses:(.*)$') { foreach ($m in [regex]::Matches($Matches[1], '(\d+)x(\d+)')) { $co[[int]$m.Groups[1].Value] += [int]$m.Groups[2].Value } }
}
$errs = $lines[$start..($lines.Count - 1)] | Where-Object { $_ -match ' error on line |Script error' }
"script errors: $(@($errs).Count)"; $errs | Select-Object -First 5
if ($Switches) { 'watched switches: ' + (($Switches | ForEach-Object { "$_=$([int]$sw[$_])" }) -join '  ') }
if ($Coils) { 'watched coils:    ' + (($Coils | ForEach-Object { "$_=$([int]$co[$_])" }) -join '  ') }
'all switches: ' + (($sw.Keys | Sort-Object | ForEach-Object { "$_" + 'x' + $sw[$_] }) -join ' ')
'all coils:    ' + (($co.Keys | Sort-Object | ForEach-Object { "$_" + 'x' + $co[$_] }) -join ' ')
