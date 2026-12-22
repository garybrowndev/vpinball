# Does a build that should only look different still play the same? The short proof for looks builds, about 12 minutes, in place of the full suite.
#   pwsh -File Test-SamePlay.ps1 -Title ehoh -Tested r170m611 -Ref r181ref -New r182art          (run_in_background)
#   -Tested   the build that passed the full suite. Its real shots, plunges and drops are what gets replayed
#   -Ref      the same spec, built with today's test script and fixed randomness:   Build-Table.ps1 -Rev r181ref -SpecOf r170m611 -AutoTest
#   -New      the new build, also with fixed randomness:                            Build-Table.ps1 -Rev r182art -AutoTest
# 1. Offline (check_play_same.py): the new build has the same colliders and script as its own spec without looks, and (--against) as -Tested.
#    A difference stops here, unless -Force: then the full suite is due, not this.
# 2. Live (same_play.py): the same placed balls on -Ref twice and on -New once, side by side on the cabinet, so all three meet the same load.
#    Who leaves the common path first? With nothing changed, each of the three equally often.
#    A big change shows here. A small one touches one or two of 98 balls and drowns in the total, so:
# 3. Where -New left first, those balls run again in three more runs of each build, and each ball is judged by itself (same_play.py again).
# It can't see: what only a flipper in motion does (the offline check covers the flippers), and anything the looks do to the ROM.
# Exit 0 = same, 1 = different, 2 = could not be judged. Result: build\<New>\<Tag>\same-play.md
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Tested,
   [Parameter(Mandatory)][string]$Ref,
   [Parameter(Mandatory)][string]$New,
   [string]$Tag = 'same1',
   [ValidateSet('cabinet', 'server')][string]$Machine = 'cabinet',
   [int]$Seconds = 1200,
   [int]$Shots = 3, [int]$Drops = 40,
   [switch]$Force,
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$spec = Join-Path $skill "titles\$Title\spec.json"
$homeDir = Join-Path $Work (Get-Content $spec -Raw | ConvertFrom-Json).table.work_folder
$b = @{}; foreach ($r in $Tested, $Ref, $New) { $b[$r] = Join-Path $homeDir "build\$r"; if (-not (Test-Path $b[$r])) { throw "no build $r" } }
foreach ($r in $Ref, $New) {
   $i = Get-Content (Join-Path $b[$r] 'build-info.json') -Raw | ConvertFrom-Json
   if (-not $i.autotest -or $i.real_random) { throw "$r must be an -AutoTest build without -RealRandom: only then does a placed ball run the same path twice" }
}
$out = Join-Path $b[$New] $Tag
if (Test-Path $out) { throw "$out exists: pick another -Tag" }
New-Item -ItemType Directory $out | Out-Null
'== 1. offline'
python -X utf8 (Join-Path $PSScriptRoot 'check_play_same.py') $spec $homeDir $b[$New] --against $b[$Tested]
if ($LASTEXITCODE -and -not $Force) { 'the colliders or the script differ: run the full suite'; exit 1 }
$list = Join-Path $out 'list.txt'
python -X utf8 (Join-Path $PSScriptRoot 'same_play.py') make $b[$Tested] $list --shots $Shots --drops $Drops
if ($LASTEXITCODE) { exit 2 }
function Invoke-Lists([string]$file, [object[]]$runs) {   # each run: build, tag. All at once, one copy each; returns when all are done
   $jobs = foreach ($r in $runs) {
      Start-Job -ArgumentList (Join-Path $PSScriptRoot 'Play-Test.ps1'), $Title, $r[0], $r[1], $Machine, $Seconds, $file, $PWD.Path -ScriptBlock {
         param($play, $title, $rev, $tag, $machine, $seconds, $file, $dir) Set-Location $dir
         & $play -Title $title -Rev $rev -Copies 1 -Machine $machine -Tag $tag -Seconds $seconds -Scenario @(Get-Content $file) 2>&1 | ForEach-Object { "$_" }
      }
   }
   $jobs | Wait-Job | Out-Null
   $n = 0; foreach ($j in $jobs) { $r = $runs[$n++]; $text = @(Receive-Job $j); $text | Set-Content (Join-Path $out "play-$($r[0])-$($r[1] -replace '\W', '-').txt")
      $text | Where-Object { $_ -match 'fps over|game speed|distinct problem|rolled over|stopped|Gary' } | ForEach-Object { "$($r[0]) $($r[1]): $($_.Substring(0, [Math]::Min(170, $_.Length)))" } }
   $jobs | Remove-Job
   foreach ($r in $runs) { if (-not (Select-String -Path (Join-Path $homeDir "build\$($r[0])\$($r[1])\run*\at.log") -Pattern 'list done: all' -Quiet)) { "$($r[0]) $($r[1]) did not finish its list"; exit 2 } }
}
"== 2. live: $(@(Get-Content $list).Count) balls, $Ref twice and $New once"
Invoke-Lists $list @(@($Ref, "$New-$Tag-a"), @($Ref, "$New-$Tag-b"), @($New, "$Tag-new"))
$dir = { param($rev, $t) Join-Path $homeDir "build\$rev\$t" }
python -X utf8 (Join-Path $PSScriptRoot 'same_play.py') compare $spec $out --ref (& $dir $Ref "$New-$Tag-a") (& $dir $Ref "$New-$Tag-b") --new (& $dir $New "$Tag-new") --list $list
$code = $LASTEXITCODE
$again = Join-Path $out 'again.txt'
if ((Test-Path $again) -and @(Get-Content $again | Where-Object { $_ }).Count) {
   "== 3. again: the $(@(Get-Content $again).Count) balls where $New left first, in three more runs of each build"
   Invoke-Lists $again @(foreach ($i in 2..4) { , @($Ref, "$New-$Tag-r$i"); , @($New, "$Tag-r$i") })
   python -X utf8 (Join-Path $PSScriptRoot 'same_play.py') again $spec $out --ref (& $dir $Ref "$New-$Tag-a") (& $dir $Ref "$New-$Tag-b") @(2..4 | ForEach-Object { & $dir $Ref "$New-$Tag-r$_" }) --new (& $dir $New "$Tag-new") @(2..4 | ForEach-Object { & $dir $New "$Tag-r$_" })
   if ($LASTEXITCODE) { $code = 1 }
}
"result: $(Join-Path $out 'same-play.md')  $(if ($code) { 'DIFFERENT' } else { 'SAME' })"
exit $code
