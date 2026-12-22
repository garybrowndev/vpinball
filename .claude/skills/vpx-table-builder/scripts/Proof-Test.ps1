# The runs after the pre-install suite, side by side in one go: what a suite can't ask (titles\<id>\proofs.json, each entry a -Scenario list of
# Play-Test.ps1). A file of its own: a change there leaves the spec's hash alone, and with it the match of the tested build and the installed one.
#   pwsh -File Proof-Test.ps1 -Title ehoh -Rev r200m71 -SuiteTag suite1            (run_in_background; about 12 minutes: r206m72, 3 cabinet slots and 2 on a busy SERVER; a new game per skill shot)
# One entry: "tag", "scenario" (list), "seconds" (cap), "vpw" ("on" | "off", else as the table has it), "machine" ("cabinet" | "server" | "auto",
# else -Machine), "why". {left ramp} in a scenario = the aim of that shot in the build's own shot list (best, else at, else guess), {right loop-0.1} =
# 0.1 below it: a build with new aims needs no change here.
# Afterwards suite_report.py writes the suite's report again: its "Ready for" table counts the shots of these runs too.
# The build must be the one the suite ran on (-AutoTest -RealRandom). Exit 0 = every run finished its list; how the shots went is in the report.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string]$SuiteTag = 'suite1',
   [string[]]$Only = @(),         # tags; default all
   [string]$Suffix = '',          # a second round: other folders (tag + suffix)
   [ValidateSet('cabinet', 'server', 'auto')][string]$Machine = 'cabinet',
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$given = $PSBoundParameters.ContainsKey('Machine')
$spec = Get-Content (Join-Path (Split-Path $PSScriptRoot -Parent) "titles\$Title\spec.json") -Raw | ConvertFrom-Json
$build = Join-Path $Work "$($spec.table.work_folder)\build\$Rev"
$suite = Join-Path $build $SuiteTag
if (-not (Test-Path (Join-Path $build 'spec.json'))) { throw "no build $Rev" }
$file = Join-Path (Split-Path $PSScriptRoot -Parent) "titles\$Title\proofs.json"
$proofs = @(if (Test-Path $file) { Get-Content $file -Raw | ConvertFrom-Json | Where-Object { $_ -and (-not $Only -or $_.tag -in $Only) } })
if (-not $proofs) { "nothing to run in $file"; exit 0 }
foreach ($p in $proofs) { if (Test-Path (Join-Path $build "$($p.tag)$Suffix")) { throw "$Rev\$($p.tag)$Suffix exists: give a -Suffix" } }
$shots = @{}; foreach ($q in (Get-Content (Join-Path $build 'spec.json') -Raw | ConvertFrom-Json).suite.shots) { $shots[$q.name] = $q.best ?? $q.at ?? $q.guess }
foreach ($p in $proofs) {
   $p.scenario = @($p.scenario | ForEach-Object { [regex]::Replace($_, '\{([^}]+?)([+-][\d.]+)?\}', {
      param($m) $name = $m.Groups[1].Value; if ($null -eq $shots[$name]) { throw "$($p.tag): no shot '$name' in the build's list" }
      ([double]$shots[$name] + [double]($m.Groups[2].Success ? $m.Groups[2].Value : 0)).ToString([cultureinfo]::InvariantCulture) }) })
}
$jobs = foreach ($p in $proofs) {
   $on = if (-not $p.machine -or ($p.machine -eq 'auto' -and $given)) { $Machine } else { $p.machine }   # -Machine server moves the "auto" ones; "cabinet" stays
   "$(Get-Date -Format HH:mm:ss) $($p.tag)${Suffix} ($on): $($p.scenario -join ' | ')" | Out-Host
   Start-Job -ArgumentList (Join-Path $PSScriptRoot 'Play-Test.ps1'), $Title, $Rev, "$($p.tag)$Suffix", $on, ([int]($p.seconds ?? 600)), "$($p.vpw)", $PWD.Path, @($p.scenario) -ScriptBlock {
      param($play, $title, $rev, $tag, $machine, $seconds, $vpw, $dir, $list) Set-Location $dir
      $more = @{}; if ($vpw) { $more.Vpw = $vpw }
      & $play -Title $title -Rev $rev -Copies 1 -Machine $machine -Tag $tag -Seconds $seconds -Scenario $list @more 2>&1 | ForEach-Object { "$_" }
   }
}
$jobs | Wait-Job | Out-Null
$bad = 0; $n = 0
foreach ($j in $jobs) {
   $tag = "$($proofs[$n++].tag)$Suffix"; $text = @(Receive-Job $j); $text | Set-Content (Join-Path $build "$tag.txt")
   $done = Select-String -Path (Join-Path $build "$tag\run*\at.log") -Pattern 'list done: all' -Quiet -ErrorAction SilentlyContinue
   if (-not $done) { $bad++ }
   "$(Get-Date -Format HH:mm:ss) ${tag}: $($done ? 'finished its list' : 'DID NOT FINISH its list')"
   $text | Where-Object { $_ -match 'game speed|script error|distinct problem|Gary|not started' } | ForEach-Object { "   $($_.Substring(0, [Math]::Min(190, $_.Length)))" }
}
$jobs | Remove-Job
if (Test-Path (Join-Path $suite 'suite\report.md')) {
   Copy-Item (Join-Path $suite 'suite\report.md') (Join-Path $suite 'suite\report-suite-only.md') -Force
   $logs = @(Get-ChildItem $suite -Recurse -Filter at.log | Sort-Object FullName | ForEach-Object FullName)
   $dir = Join-Path $Work $spec.table.work_folder   # the same background picture as Play-Test.ps1
   $bg = @("$dir\review\photo\playfield.png", "$dir\review\photo\le.png", "$dir\$($spec.table.playfield_image)") | Where-Object { Test-Path $_ } | Select-Object -First 1
   python -X utf8 (Join-Path $PSScriptRoot 'suite_report.py') ($logs -join ';') $bg (Join-Path $suite 'suite') (Join-Path $build 'spec.json') $build | Out-Null
   $md = Get-Content (Join-Path $suite 'suite\report.md')
   $at = ($md | Select-String '^## Ready for' | Select-Object -First 1).LineNumber
   if ($at) { $md | Select-Object -Skip ($at - 1) -First 45 }
}
exit [int]($bad -gt 0)