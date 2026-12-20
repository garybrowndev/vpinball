param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Out)
# Standard post-conversion fixes for a vpmu-patcher script (the .conv.vbs from --script-out) -> the table's sibling .vbs.
# Byte-exact (Latin-1). NEEDS pwsh 7: Windows PowerShell 5 has no [Text.Encoding]::Latin1 and fails with
# "Value cannot be null. Parameter name: encoding". Run as: pwsh -File Apply-Spike2Fixes.ps1 -In <conv.vbs> -Out <final.vbs>
# Prints one line per fix: applied, SKIPPED (with why) or WARNING. Read every line: SKIPPED often means a hand fix is due
# (see references/script-fixes.md).
$ErrorActionPreference = 'Stop'
$enc = [System.Text.Encoding]::Latin1
$t = [IO.File]::ReadAllText($In, $enc)
$nl = if ($t.Contains("`r`n")) { "`r`n" } else { "`n" }
$stamp = Get-Date -Format 'yyyy-MM-dd'
$did = @()
# 1. VPMU's current start (no script-out-of-date notice) - only when the table has no LoadVPMALT of its own
$start = 'LoadVPMALT "", "spike2.vbs", 3.61'
if ($t -match '(?im)^\s*Sub\s+LoadVPMALT') { $did += 'start: SKIPPED (table defines its own LoadVPMALT: apply the Munsters block by hand)' }
elseif (([regex]::Matches($t, [regex]::Escape($start))).Count -eq 1) {
   $t = $t.Replace($start, "Set Controller = CreateObject(`"VPMU.Controller`") : Controller.GameName = cGameName ' ${stamp}: VPMU's current start (was LoadVPMALT `"`", `"spike2.vbs`", 3.61, which shows the script-out-of-date notice)")
   $did += 'start: VPMU.Controller'
} else { $did += 'start: SKIPPED (LoadVPMALT line not found exactly once)' }
# 2. VPMKeys.vbs is loaded by VPMU's system script already; a second load raises "Can't open VPMKeys.vbs"
$vk = [regex]::Matches($t, '(?im)^[^\r\n'']*ExecuteGlobal\s+GetTextFile\("VPMKeys\.vbs"\)[^\r\n]*')
foreach ($m in $vk) { $t = $t.Replace($m.Value, "' ${stamp}: VPMU's system script already loads VPMKeys.vbs: " + $m.Value.Trim()); $did += 'VPMKeys: commented' }
# 3. Tilt bob -> machine tilt switch (the generated KeyDown never calls vpmKeyDown)
$k = "Sub Table1_KeyDown(ByVal KeyCode)$nl"
if (([regex]::Matches($t, [regex]::Escape($k))).Count -eq 1 -and $t -notmatch 'MechanicalTilt Then vpmNudge\.DoMechTilt') {
   $t = $t.Replace($k, $k + "`tIf KeyCode = MechanicalTilt Then vpmNudge.DoMechTilt ' ${stamp}: the tilt bob pulses the machine's tilt switch (this generated handler never calls vpmKeyDown)$nl")
   $did += 'tilt: added'
} else { $did += 'tilt: SKIPPED' }
if ($t -notmatch 'vpmNudge\.TiltSwitch') { $did += 'WARNING: no vpmNudge.TiltSwitch line (add vpmNudge.TiltSwitch = swTilt after the TiltObj line, as Star Wars LE needed)' }
[IO.File]::WriteAllText($Out, $t, $enc)
# 4. Direct flip (byte-exact; writes <Out>.pre-directflip)
if ($t -match 'SolCallback\(GameOnSolenoid\) = "vpmNudge\.SolGameOn"') {
   $r = & (Join-Path $PSScriptRoot 'apply-directflip.ps1') -File $Out
   $did += "directflip: $r"
} else { $did += 'directflip: SKIPPED (no GameOn callback)' }
$did
