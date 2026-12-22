# From a manual to the first build that plays, in one go: a new title's milestone 1 on SERVER, nothing on the cabinet, nothing in git.
#   pwsh -File Start-Title.ps1 -Set munsters_128 -Manual F:\Spike2\builder\munsters\source\Munsters_Pro_web.pdf -WorkFolder munsters -Name 'The Munsters Pro (Stern 2019)'
# Run it with run_in_background. What each step does, what to check after it, and what a figure can't tell: references/new-title-runbook.md.
#   devices  Get-DeviceList.ps1        the game's own list of switches, coils, motors and lamps
#   rom      New-TestRom.ps1           the test ROM folder with Guided Setup done; the slowest step, so it runs beside all the others
#   manual   manual_index.py           which page holds which figure; its numbers against the game's
#   figure   render_figure.py          the switch figure at 1 px = 1 unit
#   read     read_figures.py           places of the parts, walls
#   draft    draft_spec.py             the first spec, and look.html
#   mend     check_floor.py --mend     every way a ball needs is open, nowhere does it rest -> <work>\title\spec.json
#   overlay  overlay_spec.py           the spec drawn on the figure
#   build    Build-Table.ps1 -AutoTest build\d1, d2 ...
#   basic    Suite-Test.ps1 -Server 1  a ball is served, plunged, flipped, drained; then a ball let go everywhere
#   play     Play-Test.ps1             flipper shots, every switch, every lamp
# A step whose output is there is kept; after a step that ran, all later ones run. -From <step> does that step and the later ones again.
# title\spec.json is never written over once you have changed it: then only build and the tests run (-From draft writes <work>\start\spec-new.json).
# Writes <work>\start\: one text file per step, and report-<build>.md: how long each took, what the tests found, which pictures to look at.
# Exit 0: a ball could be played (basic check complete) and it came back from everywhere. 1: a step failed, or the tests found something: read the report.
param(
   [Parameter(Mandatory)][string]$Set,               # the ROM set, e.g. ehoh_113h
   [Parameter(Mandatory)][string]$Manual,            # the operations manual (PDF)
   [Parameter(Mandatory)][string]$WorkFolder,        # folder name under -Work
   [Parameter(Mandatory)][string]$Name,              # "<Game> (Stern <year>)"
   [ValidateSet('', 'devices', 'rom', 'manual', 'figure', 'read', 'draft', 'mend', 'overlay', 'build', 'basic', 'play')][string]$From = '',
   [switch]$NoTest,                                  # stop after the build
   [int]$Width = 952,                                # playfield width in units: 20.25 in, every standard Stern playfield
   [string]$Work = 'F:\Spike2\builder'
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$here = $PSScriptRoot
$w = Join-Path $Work $WorkFolder
$log = Join-Path $w 'start'
$title = Join-Path $w 'title'
$csv = Join-Path $w "devices\$Set.csv"
$index = Join-Path $w 'manual\index.json'
$places = Join-Path $w 'manual-read\places.json'
$draft = Join-Path $w 'manual-read\spec-draft.json'
$spec = Join-Path $title 'spec.json'
$made = Join-Path $log 'spec-made.sha256'            # what this script last wrote as spec.json: anything else there is yours
if (-not (Test-Path -LiteralPath $Manual)) { throw "no manual at $Manual (references/assets.md says where it comes from)" }
if ($w.StartsWith((git -C $here rev-parse --show-toplevel 2>$null | ForEach-Object { $_ -replace '/', '\' }) + '\')) { throw "$w is inside the repo: Stern's drawings never go there" }
New-Item -ItemType Directory -Force $log, $title | Out-Null

$order = 'devices', 'manual', 'figure', 'read', 'draft', 'mend', 'overlay', 'build', 'basic', 'play'
$rows = [Collections.Generic.List[object]]::new()
$script:ran = $false
$began = Get-Date
function Step([string]$stepName, [string]$stepOut, [scriptblock]$stepDo, [int[]]$stepOk = @(0)) {
   # Returns the step's exit code. A step whose output is there is kept, unless an earlier one ran.
   # The names here start with "step" on purpose: the block sees them before the script's own ($name would hide $Name)
   $stepForced = $From -and $From -ne 'rom' -and $order.IndexOf($stepName) -ge $order.IndexOf($From)
   if ($stepOut -and (Test-Path -LiteralPath $stepOut) -and -not $script:ran -and -not $stepForced) {
      "{0,-8} kept    {1}" -f $stepName, $stepOut | Out-Host
      $rows.Add([pscustomobject]@{ Step = $stepName; Seconds = 0; Exit = 0; Note = 'kept' }); return 0
   }
   $script:ran = $true
   $stepClock = [Diagnostics.Stopwatch]::StartNew()
   $stepFile = Join-Path $log "$stepName.txt"
   $global:LASTEXITCODE = 0
   & $stepDo *>&1 | ForEach-Object { "$_" } | Set-Content $stepFile -Encoding utf8
   $stepCode = $LASTEXITCODE
   $stepSec = [int]$stepClock.Elapsed.TotalSeconds
   $rows.Add([pscustomobject]@{ Step = $stepName; Seconds = $stepSec; Exit = $stepCode; Note = '' })
   "{0,-8} {1,4} s  exit {2}  {3}" -f $stepName, $stepSec, $stepCode, $stepFile | Out-Host
   if ($stepCode -notin $stepOk) { Get-Content $stepFile -Tail 15 | Out-Host; Stop-Rom; throw "step $stepName failed (exit $stepCode): $stepFile" }
   return $stepCode
}
# --- the ROM folder, beside everything else
$rom = $null; $romNote = 'kept'
$nv = Join-Path $w "$Set.after-guided-setup.nv"
if ($From -eq 'rom' -or -not (Test-Path -LiteralPath $nv)) {
   $romNote = ''
   $rom = Start-Job -ScriptBlock {
      param($s, $set, $wf, $work, $redo)
      $more = @(if ($redo) { '-Redo' }); & pwsh -NoProfile -File $s -Set $set -WorkFolder $wf -Work $work @more 2>&1 | ForEach-Object { "$_" }; "exit $LASTEXITCODE"
   } -ArgumentList (Join-Path $here 'New-TestRom.ps1'), $Set, $WorkFolder, $Work, ($From -eq 'rom')
}
function Stop-Rom { if ($rom -and $rom.State -eq 'Running') { "the ROM folder is still being made: waiting for it" | Out-Host; Receive-Rom } }
function Receive-Rom {
   $t = Receive-Job $rom -Wait; $t | Set-Content (Join-Path $log 'rom.txt') -Encoding utf8
   $code = if (($t | Select-Object -Last 1) -match '^exit (\d+)') { [int]$Matches[1] } else { 1 }
   $s = [int]($rom.PSEndTime - $rom.PSBeginTime).TotalSeconds
   $rows.Add([pscustomobject]@{ Step = 'rom'; Seconds = $s; Exit = $code; Note = 'beside the others' })
   "{0,-8} {1,4} s  exit {2}  {3}" -f 'rom', $s, $code, (Join-Path $log 'rom.txt') | Out-Host
   Remove-Job $rom; $script:rom = $null
   if ($code) { Get-Content (Join-Path $log 'rom.txt') -Tail 15 | Out-Host; throw 'New-TestRom.ps1 failed' }
}

# --- from the manual to a spec
$null = Step devices $csv { & pwsh -NoProfile -File (Join-Path $here 'Get-DeviceList.ps1') -Set $Set -Out (Split-Path $csv) }
$manualExit = Step manual $index { python -I (Join-Path $here 'manual_index.py') $Manual (Split-Path $index) --devices $csv } @(0, 1)   # 1 = some number differs from the game's: a finding, not a stop
$sw = (Get-Content $index -Raw | ConvertFrom-Json).top_views.switches
if (-not $sw) { throw "no switch figure found in the manual: read $(Join-Path $log 'manual.txt')" }
if (-not $sw.frame_pt) { throw "the switch figure (page $($sw.page)) is a picture without a frame: run read_figures.py by hand with --frame (references/new-title-runbook.md, 'When a step stops')" }
$null = Step figure (Join-Path $w 'manual\pf_switches.png') { python -I (Join-Path $here 'render_figure.py') render $Manual $sw.page @($sw.frame_pt) $Width (Join-Path $w 'manual\pf_switches') }
$null = Step read $places { python -I (Join-Path $here 'read_figures.py') --pdf $Manual --index $index --devices $csv --out (Split-Path $places) }
$null = Step draft $draft {
   foreach ($old in Get-Item $draft, ($draft -replace '\.json$', '-lights.json') -ErrorAction SilentlyContinue) {   # draft_spec.py never writes over a draft: the old one keeps its time in its name
      Move-Item -LiteralPath $old.FullName ($old.FullName -replace '\.json$', "-$($old.LastWriteTime.ToString('MMdd-HHmmss')).json") -Force
   }
   python -I (Join-Path $here 'draft_spec.py') --places $places --pdf $Manual --index $index --devices $csv --work $WorkFolder --title $Name --out $draft
}
$mine = (Test-Path -LiteralPath $spec) -and ((Get-FileHash -LiteralPath $spec).Hash -ne (Get-Content $made -ErrorAction SilentlyContinue))
$mended = $mine ? (Join-Path $log 'spec-new.json') : $spec
if ($mine) { "title\spec.json has your changes: it stays; a newly made one goes to $mended" }
$floor = Step mend $spec {
   python -I (Join-Path $here 'check_floor.py') $draft --mend $mended --picture (Join-Path $w 'manual\pf_switches.png') --out (Join-Path $log 'floor.png')
   if (-not $mine) {
      Copy-Item -LiteralPath ($draft -replace '\.json$', '-lights.json') $title -Force
      (Get-FileHash -LiteralPath $spec).Hash | Set-Content $made
   }
} @(0, 1)
$null = Step overlay (Join-Path $log 'overlay.png') { python -I (Join-Path $here 'overlay_spec.py') $spec $w (Join-Path $log 'overlay.png') }

# --- build and play
$k = 1 + (@(Get-ChildItem (Join-Path $w 'build') -Directory -ErrorAction SilentlyContinue | Where-Object Name -match '^d(\d+)$' | ForEach-Object { [int]($_.Name.Substring(1)) }) | Measure-Object -Maximum).Maximum
$rev = "d$k"
$script:ran = $true
$null = Step build '' { & pwsh -NoProfile -File (Join-Path $here 'Build-Table.ps1') -Title $title -Rev $rev -AutoTest -SkipLoadCheck -Work $Work }   # the load check is part of the runs below
if ($rom) { Receive-Rom } else { $rows.Add([pscustomobject]@{ Step = 'rom'; Seconds = 0; Exit = 0; Note = $romNote }) }
$b = Join-Path $w "build\$rev"
$basicExit = $playExit = $null
if (-not $NoTest) {
   $ready = Get-Date
   $basicExit = Step basic '' { & pwsh -NoProfile -File (Join-Path $here 'Suite-Test.ps1') -Title $title -Rev $rev -Server 1 -Tag basic -Seconds 1500 -Work $Work } @(0, 1, 2, 3)
   $playExit = Step play '' { & pwsh -NoProfile -File (Join-Path $here 'Play-Test.ps1') -Title $title -Rev $rev -Copies 1 -On server -Tag play -Seconds 900 -Work $Work } @(0, 1, 2, 3)
}

# --- the report
$s = Get-Content -LiteralPath $spec -Raw | ConvertFrom-Json
$md = [Collections.Generic.List[string]]::new()
$md.Add("# $Name, $Set`: from the manual to build $rev"); $md.Add('')
$md.Add("Started $($began.ToString('yyyy-MM-dd HH:mm')), $([int]((Get-Date) - $began).TotalMinutes) min in all$(if ($ready) { ", $([int]($ready - $began).TotalMinutes) min to the build" })."); $md.Add('')
$md.Add('| Step | Seconds | Exit | |'); $md.Add('|:--|--:|--:|:--|')
foreach ($r in $rows) { $md.Add("| $($r.Step) | $($r.Seconds) | $($r.Exit) | $($r.Note) |") }
$md.Add(''); $md.Add("## The draft: $(@($s.parts).Count) parts, $(@($s.unplaced).Count) devices without a place"); $md.Add('')
if ($manualExit) { $md.Add("- **The manual and the game differ in some numbers:** ``start\manual.txt``") }
foreach ($m in @($s.opened) + @($s.mended) | Where-Object { $_ }) { $md.Add("- opened ($($m.kind))$(if ($m.kind -ne 'sloped') { " at $($m.x), $($m.y)" }): $($m.what)") }
Get-Content (Join-Path $log 'mend.txt') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^(no way|one way|rests)' } | ForEach-Object { $md.Add("- $_") }
if (-not $NoTest) {
   $md.Add(''); $md.Add('## Played'); $md.Add('')
   $rep = Join-Path $b 'basic\suite\report.md'
   if (Test-Path -LiteralPath $rep) {
      Get-Content -LiteralPath $rep | Where-Object { $_ -match '^## (Basic check|Drop sweep)|\| (FAIL|NOT RUN) \||^\| \d+,\d+ \| .* after \d+ s' } | ForEach-Object { $md.Add('- ' + ($_ -replace '^## ', '' -replace '^\| (\d+,\d+) \| (.*?) \|$', 'a ball let go at $1 lay at $2')) }
   } else { $md.Add('- **no suite report:** `start\basic.txt`') }
   Get-Content (Join-Path $log 'play.txt') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^(FAIL|lamps:|  NEVER LIT|log review)' } | ForEach-Object { $md.Add('- ' + $_.Trim()) }
}
$md.Add(''); $md.Add('## Look at these'); $md.Add('')
$md.Add("- ``$Set``'s Guided Setup must come and go: ``guided-setup.png``")
$md.Add('- `start\floor.png`: green = where a ball gets to; blue boxes = what was opened, each one a guess with a reason; red = no way, orange = a closed floor')
$md.Add('- `start\overlay.png`: the spec on the figure')
$md.Add('- `manual-read\look.html`: every part that was read less surely')
if (-not $NoTest) { $md.Add("- ``build\$rev\basic\suite\drops.png``: a ball let go everywhere") }
$md | Set-Content (Join-Path $log "report-$rev.md") -Encoding utf8
$md
''
"report: $(Join-Path $log "report-$rev.md")"
"next: references/new-title-runbook.md, 'After the first build'"
if ($basicExit -or $floor) { exit 1 }
exit 0
