# One looks step, from the title's files to a judged picture: build, the three offline checks, one still in the player's view.
#   pwsh -File Looks-Step.ps1 -Title ehoh -Rev l9a [-Before l8d] [-Still server|cabinet|none] [-MinFree 2]     (run_in_background: 3 to 10 min)
#   1. Build-Table.ps1 -AutoTest -SkipLoadCheck (a new folder; -Built: the build is there already, only the rest runs)
#   2. check_play_same.py   play is untouched, the player's view has not moved
#      check_looks.py       the printed inserts sit where the drawing has them
#      looks_lint.py        the known looks faults (references/looks-runbook.md, "Traps")
#   3. legacy_view.py --still-ini + Play-Test.ps1 -LampShow: all lamps lit (or -Lamps '171-174'), off-screen, one test slot, about 12 s of VPX.
#      The picture goes to <work>\review\looks\<Rev>.jpg; with -Before the other revision's still is measured against it (still_diff.py)
# Prints one line per check and exits 1 when one failed. The other checks run and the still is taken even then: the picture often shows why.
# It can't judge: whether the picture looks like the machine (beside the photo: table_view.py), lamps in play (check_lamps.py), speed (Measure-Speed.ps1).
# The pictures show the photos' art: they stay in the work folder, never in git.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string]$Before = '',                            # an earlier step: its newest still with the same lamps is compared
   [ValidateSet('server', 'cabinet', 'none')][string]$Still = 'server',
   [string]$Lamps = '1-999',                        # Play-Test -LampShow: which lamp numbers are lit
   [int]$MinFree = 1,                               # wait until this many SERVER slots are free before the still (2 leaves one to the others)
   [int]$WaitMinutes = 30,
   [string]$ViewIni = '',                           # the player's VPinballX.ini, when his view is not legacy_view.py's CABINET
   [switch]$Built,
   [string]$Work = 'F:\Spike2\builder',
   [string]$BaseIni = 'F:\Spike2\builder\test\server-test.ini'
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot
$titleSpec = Join-Path $skill "titles\$Title\spec.json"
$s = Get-Content $titleSpec -Raw | ConvertFrom-Json
if (-not $s.table.looks_file) { throw "titles\$Title\spec.json names no looks_file" }
$workTitle = Join-Path $Work $s.table.work_folder
$out = Join-Path $workTitle "build\$Rev"
$sum = [Collections.Generic.List[string]]::new(); $script:bad = 0
function Add-Result([string]$name, [int]$code, [string]$line) { if ($code) { $script:bad++ }; $sum.Add(('{0,-5} {1,-16} {2}' -f $(if ($code) { 'FAIL' } else { 'ok' }), $name, $line)) }
$t0 = Get-Date
if ($Built) { if (-not (Test-Path "$out\roundtrip")) { throw "no finished build in $out" } }
else {
   pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Build-Table.ps1') -Title $Title -Rev $Rev -AutoTest -SkipLoadCheck -Work $Work 2>&1 | Tee-Object -Variable log | ForEach-Object { "$_" } | Out-Host
   if ($LASTEXITCODE) { "`nFAIL  build, because:"; $log | Where-Object { $_ -is [Management.Automation.ErrorRecord] } | ForEach-Object { "      $_" } | Select-Object -First 12; exit 1 }
   Add-Result 'build' 0 ('{0:N1} min' -f ((Get-Date) - $t0).TotalMinutes)
}
foreach ($c in @(
      @('play the same', 'check_play_same.py', $titleSpec, $workTitle, $out),
      @('inserts', 'check_looks.py', $titleSpec, $workTitle, $out),
      @('known faults', 'looks_lint.py', $out))) {
   $t = Get-Date; $rest = $c[2..($c.Count - 1)]
   $say = python -I -X utf8 (Join-Path $PSScriptRoot $c[1]) @rest 2>&1 | ForEach-Object { "$_" }; $code = $LASTEXITCODE
   "== $($c[1])"; $say
   Add-Result $c[0] $code ('{0}  ({1:N0} s)' -f ($say | Where-Object { $_.Trim() } | Select-Object -Last 1), ((Get-Date) - $t).TotalSeconds)
}
if ($Still -ne 'none') {
   $ini = Join-Path $out 'still-view.ini'
   $view = @(if ($ViewIni) { '--view-ini', $ViewIni })
   python -X utf8 (Join-Path $PSScriptRoot 'legacy_view.py') $titleSpec @view --still-ini $BaseIni $ini
   if ($LASTEXITCODE) { throw 'no still ini' }
   $tag = 'still'; for ($i = 2; Test-Path "$out\$tag"; $i++) { $tag = "still$i" }
   $end = (Get-Date).AddMinutes($WaitMinutes)
   while ($Still -eq 'server' -and 3 - @(Get-CimInstance Win32_Process -Filter "Name like 'VPinballX%'").Count -lt $MinFree) {
      if ((Get-Date) -gt $end) { Add-Result 'still' 1 "no $MinFree free slots within $WaitMinutes min: run again with -Built"; $Still = 'none'; break }
      Start-Sleep 10
   }
}
if ($Still -ne 'none') {
   pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Play-Test.ps1') -Title $Title -Rev $Rev -LampShow $Lamps -Machine $Still -Tag $tag -Ini $ini -Work $Work | Out-Host
   $code = $LASTEXITCODE
   $png = Get-ChildItem "$out\$tag" -Recurse -Filter 'lamps_*.png' -ErrorAction SilentlyContinue | Select-Object -First 1
   $err = @(Get-ChildItem "$out\$tag" -Recurse -Filter 'vpinball.log' -ErrorAction SilentlyContinue | Select-String -Pattern 'Runtime error|Script Error|Compile error').Count
   if ($code -or -not $png) { Add-Result 'still' 1 "no picture (see $out\$tag)" }
   else {
      $dir = Join-Path $workTitle 'review\looks'; New-Item -ItemType Directory -Force $dir | Out-Null
      $jpg = Join-Path $dir "$Rev$(if ($Lamps -ne '1-999') { "-lamps-$($Lamps -replace '[^\d]+', '-')" }).jpg"
      if (Test-Path -LiteralPath $jpg) { $jpg = $jpg -replace '\.jpg$', "-$tag.jpg" }   # nothing is overwritten
      python -I -c "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2], quality=92)" $png.FullName $jpg
      Add-Result 'still' ([int]($err -gt 0)) "$jpg$(if ($err) { "  ($err script errors)" })"
      if ($Before) {
         $was = Get-ChildItem (Join-Path $workTitle "build\$Before") -Recurse -Filter $png.Name | Sort-Object { $_.FullName -match '\\still\d*\\' }, LastWriteTime | Select-Object -Last 1   # a plain still before a light trial
         if ($was) { $d = python -X utf8 (Join-Path $PSScriptRoot 'still_diff.py') --base $was.FullName --also "$Rev=$($png.FullName)" --out "$out\$tag"; $d; Add-Result "against $Before" 0 ($d | Select-Object -Last 1) }
         else { Add-Result "against $Before" 1 "no $($png.Name) in its build folder" }
      }
   }
}
"`n$Title $Rev, $('{0:N1}' -f ((Get-Date) - $t0).TotalMinutes) min in all"
$sum
exit ([int]($script:bad -gt 0))
