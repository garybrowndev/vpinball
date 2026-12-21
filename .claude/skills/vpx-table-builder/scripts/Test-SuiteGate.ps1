# The install gate (Gary, 2026-12-21: the pre-install suite is "the test you do before install"). Install-Cabinet.ps1
# runs it first; it can also be run alone. Passes when a passing Suite-Test.ps1 report (build\*\suite\report.json) has
# the same spec and generator hashes as the build to install (build-info.json, written by Build-Table.ps1): the suite
# tested an AUTOTEST build of the same table. Prints one line for the setup log; throws otherwise.
#   pwsh -File Test-SuiteGate.ps1 -Title ehoh -Rev r78
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$spec = Get-Content (Join-Path $PSScriptRoot "..\titles\$Title\spec.json") -Raw | ConvertFrom-Json
$builds = Join-Path $Work "$($spec.table.work_folder)\build"
$infoP = Join-Path $builds "$Rev\build-info.json"
if (-not (Test-Path -LiteralPath $infoP)) { throw "suite gate: no build-info.json in $Rev (built before the gate): rebuild it" }
$info = Get-Content -LiteralPath $infoP -Raw | ConvertFrom-Json
$reports = @(Get-ChildItem $builds -Directory | ForEach-Object { Join-Path $_.FullName 'suite\report.json' } | Where-Object { Test-Path -LiteralPath $_ } |
   ForEach-Object { Get-Content -LiteralPath $_ -Raw | ConvertFrom-Json } |
   Where-Object { $_.spec_sha256 -eq $info.spec_sha256 -and $_.generator_sha256 -eq $info.generator_sha256 })
$pass = @($reports | Where-Object pass)
if (-not $pass) {
   $why = if ($reports) { "the suite ran on this spec and generator and failed ($(($reports | ForEach-Object { "$($_.build): $($_.fails -join ', ')" }) -join '; '))" } else { 'no suite report for this spec and generator' }
   throw "suite gate: $why. Run Suite-Test.ps1 on an AUTOTEST build of the same spec, or install with -SkipSuite -SkipSuiteReason '<why>'"
}
"suite PASS on $($pass[0].build) ($($pass[0].created))"
