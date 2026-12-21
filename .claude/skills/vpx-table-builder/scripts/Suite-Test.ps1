# The pre-install suite: the gate before every cabinet install (Gary, 2026-12-21: "a basic test to ensure every shot is
# hittable, and feeds back to expected places ... you also drop a ball everywhere on the playfield and let it go and make
# sure it makes it to a drain or kicker or whatever. This is the test you do before install").
#   pwsh -File Suite-Test.ps1 -Title ehoh -Rev r77 [-Runs 2] [-MaxVpx 2] [-Seconds 5400]
# -Rev is an AUTOTEST build (Build-Table.ps1 -AutoTest) made with this harness (its script has BldSuite).
# It runs, in -Runs copies on SERVER (Play-Test.ps1 -Suite; each copy takes every Runs-th item):
#   1. the shot map (spec suite.shots): per shot, a ball cradled on its flipper, fired at a % down the bat; each try's
#      path says early or late, the search finds both edges of the window that makes the shot, then `repeat` shots at the
#      window's centre must each close the shot's switches in order and end where it says;
#   2. the drop sweep (spec suite.drop): a ball let go at every reachable grid point must find a way out (drain, kicker or
#      lock, shooter lane, inlanes or flippers) within limit_s.
# Writes build\<Rev>\suite\report.md, report.json, aim_<shot>.png, drops.png. Exit 1 on any failure.
# VPX copies on SERVER are shared with other sessions: waits until -Runs more copies fit under -MaxVpx (Gary: 2 for now).
# Run it with run_in_background: a full suite is ~30-60 min.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [int]$Runs = 2,
   [int]$MaxVpx = 2,
   [int]$Seconds = 5400,          # cap per copy; a copy is closed as soon as it logs "suite done"
   [int]$WaitMinutes = 120,       # how long to wait for free VPX slots
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$s = Get-Content (Join-Path $skill "titles\$Title\spec.json") -Raw | ConvertFrom-Json
$out = Join-Path $Work "$($s.table.work_folder)\build\$Rev"
$vpx = Get-ChildItem $out -Filter '*AUTOTEST.vpx' -ErrorAction Stop | Select-Object -First 1
if (-not $vpx) { throw "no AUTOTEST .vpx in ${out}: build one with Build-Table.ps1 -AutoTest" }
if (-not (Select-String -Path (Join-Path $out 'pack\script.vbs') -Pattern '^Function BldSuite' -Quiet)) { throw "$Rev was built without the suite harness (no BldSuite): rebuild it" }
if (Test-Path (Join-Path $out 'suite0')) { throw "$out already has a suite run (suite0): build a new revision to run the suite again" }
$t0 = Get-Date
while ($true) {
   $n = @(Get-Process VPinballX*).Count   # a wildcard name returns nothing, not an error, when none run
   if ($n + $Runs -le $MaxVpx) { break }
   if (((Get-Date) - $t0).TotalMinutes -gt $WaitMinutes) { throw "no room: $n VPX copies still running after $WaitMinutes min (max $MaxVpx)" }
   "$(Get-Date -Format HH:mm:ss) waiting: $n VPX copies running, need room for $Runs (max $MaxVpx)"
   Start-Sleep -Seconds 30
}
"$(Get-Date -Format HH:mm:ss) suite on $Rev, $Runs copies"
& pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Play-Test.ps1') -Title $Title -Rev $Rev -Runs $Runs -Seconds $Seconds -Work $Work -Suite
$code = $LASTEXITCODE
"report: $(Join-Path $out 'suite\report.md') (exit $code)"
exit $code
