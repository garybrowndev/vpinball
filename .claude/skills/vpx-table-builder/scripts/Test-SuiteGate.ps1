# The install's suite check (Gary, 2026-12-21): every install goes out with a pre-install suite report (Suite-Test.ps1)
# and names it; failures do NOT block the install, they are listed as known-bad. Install-Cabinet.ps1 runs it first.
# Finds the newest suite report (build\*\<tag>\suite\report.json) with the same spec and generator hashes as the build to
# install (build-info.json, written by Build-Table.ps1): the suite tested an AUTOTEST build of the same table.
# Prints one line for the setup log: the report, PASS or the known-bad list. Throws only when there is no such report.
#   pwsh -File Test-SuiteGate.ps1 -Title ehoh -Rev r84
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$spec = Get-Content (Join-Path $PSScriptRoot "..\titles\$Title\spec.json") -Raw | ConvertFrom-Json
$builds = Join-Path $Work "$($spec.table.work_folder)\build"
$infoP = Join-Path $builds "$Rev\build-info.json"
if (-not (Test-Path -LiteralPath $infoP)) { throw "suite check: no build-info.json in $Rev (built before the suite): rebuild it" }
$info = Get-Content -LiteralPath $infoP -Raw | ConvertFrom-Json
$reports = @(Get-ChildItem $builds -Filter report.json -Recurse -Depth 3 | Where-Object { $_.Directory.Name -eq 'suite' } |
   ForEach-Object { $r = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json; $r | Add-Member -NotePropertyName path -NotePropertyValue $_.FullName -PassThru } |
   Where-Object { $_.spec_sha256 -eq $info.spec_sha256 -and $_.generator_sha256 -eq $info.generator_sha256 } | Sort-Object created -Descending)
if (-not $reports) { throw "suite check: no suite report for this spec and generator. Run Suite-Test.ps1 on an AUTOTEST build of the same spec, or install with -SkipSuite -SkipSuiteReason '<why>'" }
$r = $reports[0]
$md = Join-Path (Split-Path $r.path) 'report.md'
# A table without a shot list yet (milestone 1, a first playable): there is no shot that could pass or fail, so the basic check decides
# (templates/autotest-basic.vbs): trough, plunger, every flipper, every drain, no ball lost, no script errors. A failure there blocks the
# install, unlike a missed shot: with it nobody can play the table. The drop sweep's trap spots stay a known-bad list
$built = Get-Content -LiteralPath (Join-Path $builds "$Rev\spec.json") -Raw | ConvertFrom-Json
if (-not $built.suite.shots) {
   $b = @($r.basic | Where-Object { $_ })
   $no = @($b | Where-Object { -not $_.pass } | ForEach-Object { "$($_.item) ($($_.seen))" })
   if (-not $b) { throw "suite check: $Rev has no shot list and the report has no basic check: rebuild the AUTOTEST build and run Suite-Test.ps1 again. Report: $md" }
   if ($r.script_errors) { $no += "$($r.script_errors) script errors" }
   if ($no) { throw "suite check: $Rev has no shot list, so the basic check has to pass, and it does not: $($no -join '; '). Report: $md" }
   if ($r.pass) { "suite PASS, basic check only (no shot list yet): $($b.Count) of $($b.Count). Report: $md"; return }
}
# hard shots nobody has to make: no failure, but Gary hears of them with every install (Elvira's For Sale target)
$hard = @($r.shots | Where-Object { -not $_.pass -and $_.required -eq $false } | ForEach-Object { "$($_.name) ($($_.ended)/$($_.repeats))" })
$hard = if ($hard) { "; hard, not required: $($hard -join '; ')" } else { '' }
if ($r.pass) { "suite PASS$hard. Report: $md"; return }
$bad = @($r.shots | Where-Object { -not $_.pass -and $_.required -ne $false } | ForEach-Object { "$($_.name) ($($_.made)/$($_.repeats) made$(if ($_.window) { ", window $($_.window.lo)-$($_.window.hi) %" } else { ', no window' }))" })
$traps = @($r.drops.failed | ForEach-Object { "$($_.at -join ',')" }) + @($r.stuck | Where-Object { $_ } | Group-Object kicker | ForEach-Object { "$($_.Name) (kept the ball $($_.Count)x)" })
$other = @($r.fails | Where-Object { $_ -notmatch '^(shot |drops$|\d+ balls stuck in )' })
"suite FAIL, known-bad: shots $(if ($bad) { $bad -join '; ' } else { 'none' }); trap spots $(if ($traps) { $traps -join ' ' } else { 'none' })$(if ($other) { "; also $($other -join ', ')" })$hard. Report: $md"
