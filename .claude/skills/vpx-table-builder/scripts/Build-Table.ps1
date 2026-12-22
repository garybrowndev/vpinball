# Build one revision of a table from its spec, offline on SERVER, and check it. Writes a NEW folder every time.
#   pwsh -File Build-Table.ps1 -Title ehoh -Rev r6 [-AutoTest [-RealRandom]]
# Steps (each prints its receipt; the build stops at the first failure):
#   1. gen_table.py: spec -> VPZ folder pack           5. round trip: .vpx -> pack, diff against the generated pack
#   2. Test-VbsSyntax: compile check + name clashes     6. -Audit: no part-load errors
#   3. -Convert pack -> .vpx (pinned cabinet exe)       7. sidecars: <stem>.ini / .nix (/ .directb2s) beside the .vpx
#   4. (no sidecar .vbs is ever written: the pack's script.vbs is the one script source - critic D2)
#   8. -AutoTest: load check, a short run (Play-Test -Tag loadcheck); a script Runtime error in its log fails the build
#   Step 2 also fails on a script-level name that hides a VBScript built-in (atN = Atn: names ignore case)
param(
   [Parameter(Mandatory)][string]$Title,            # folder under titles/, e.g. ehoh; or the full path of a title folder anywhere (a draft outside git)
   [Parameter(Mandatory)][string]$Rev,              # r1, r2 ... never reused
   [switch]$AutoTest,                               # test build: the AUTOTEST harness, " AUTOTEST" in the file name
   [switch]$Physics,                                # with -AutoTest: only the physics test items (spec test.physics) + flipper shots
   [switch]$RealRandom,                             # with -AutoTest: keep the real table's randomness (difficulty 0.2, scatter, Randomize): the final proof before an install; without it a test build repeats
   [switch]$SkipLoadCheck,                          # test build without step 8 (the short VPX run)
   [string]$SpecOf = '',                            # an earlier build's revision: build ITS spec with today's generator and test script (the reference of Test-SamePlay.ps1)
   [int]$LoadSeconds = 45,                          # step 8's run: load errors show in the first seconds
   [string]$Work = 'F:\Spike2\builder',             # SERVER work root, outside the repo (manual art, builds)
   [string]$Template = (Join-Path (git -C $PSScriptRoot rev-parse --show-toplevel) 'src\assets\exampleTable.vpz')
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot
$titleDir = if ([IO.Path]::IsPathRooted($Title)) { $Title } else { Join-Path $skill "titles\$Title" }
$spec = Join-Path $titleDir 'spec.json'
$s = Get-Content $spec -Raw | ConvertFrom-Json
if ($SpecOf) {   # in a copy of the title's folder: the generator reads the files beside the spec (lights, sounds, looks)
   $old = Join-Path $Work "$($s.table.work_folder)\build\$SpecOf\spec.json"; if (-not (Test-Path -LiteralPath $old)) { throw "no spec.json in build $SpecOf" }
   $tmpTitle = Join-Path ([IO.Path]::GetTempPath()) "spec-of-$Rev-$PID\$(Split-Path $titleDir -Leaf)"; New-Item -ItemType Directory -Force (Split-Path $tmpTitle) | Out-Null
   Copy-Item -LiteralPath $titleDir -Destination $tmpTitle -Recurse; Copy-Item -LiteralPath $old -Destination (Join-Path $tmpTitle 'spec.json') -Force
   $spec = Join-Path $tmpTitle 'spec.json'; $s = Get-Content $spec -Raw | ConvertFrom-Json; "spec of $SpecOf"
}
$workTitle = Join-Path $Work $s.table.work_folder
$out = Join-Path $workTitle "build\$Rev"
if (Test-Path $out) { throw "$out exists: pick a new revision name" }
$stem = $s.table.file_stem + $(if ($AutoTest) { ' AUTOTEST' } else { '' })
$vpx = Join-Path $out "$stem.vpx"
# VPX runs and the script check use the toolkit shared with vpx-table-editor
$shared = Join-Path $skill '..\vpx-table-author\shared\scripts'
$invokeVpx = Join-Path $shared 'Invoke-Vpx.ps1'
$testVbs = Join-Path $shared 'Test-VbsSyntax.ps1'
New-Item -ItemType Directory -Force "$out\pref" | Out-Null   # each revision's own VPX log (shared Invoke-Vpx needs the folder)
function Step($n, $m) { "== $n. $m" }

Step 1 'generate pack'
$genArgs = @($spec, $Template, "$out\pack", $workTitle) + $(if ($AutoTest) { '--autotest' } else { @() }) + $(if ($Physics) { '--physics' } else { @() }) + $(if ($RealRandom) { '--real-random' } else { @() })
python -I -X utf8 (Join-Path $PSScriptRoot 'gen_table.py') @genArgs
if ($LASTEXITCODE) { throw 'gen_table.py failed' }

Step 2 'script check'
pwsh -NoProfile -File $testVbs -Path "$out\pack\script.vbs"
if ($LASTEXITCODE) { throw 'script check failed' }

Step 3 'convert to .vpx'
pwsh -NoProfile -File $invokeVpx -Command Convert -Source "$out\pack" -Dest $vpx -PrefPath "$out\pref"
if ($LASTEXITCODE -or -not (Test-Path $vpx)) { throw 'convert failed' }
"{0:N0} bytes  sha256 {1}" -f (Get-Item $vpx).Length, (Get-FileHash $vpx).Hash

Step 5 'round trip'
New-Item -ItemType Directory "$out\roundtrip" | Out-Null
pwsh -NoProfile -File $invokeVpx -Command Convert -Source $vpx -Dest "$out\roundtrip" -PrefPath "$out\pref" | Select-Object -First 1
# A key we wrote that VPX dropped shows as a '-' line with no '+' partner for the same key. Float re-formatting,
# legacy_layer and the save stamp are expected changes.
$lost = git diff --no-index -U0 "$out\pack" "$out\roundtrip" | Select-String '^-\s+"([a-z_]+)":' | ForEach-Object { $_.Matches[0].Groups[1].Value } | Sort-Object -Unique
$kept = git diff --no-index -U0 "$out\pack" "$out\roundtrip" | Select-String '^\+\s+"([a-z_]+)":' | ForEach-Object { $_.Matches[0].Groups[1].Value } | Sort-Object -Unique
$dropped = @($lost | Where-Object { $kept -notcontains $_ })
if ($dropped.Count) { "KEYS DROPPED BY VPX: $($dropped -join ', ')"; throw 'round trip lost keys' } else { 'no keys dropped' }

Step 6 'audit'
$a = pwsh -NoProfile -File $invokeVpx -Command Audit -Source $vpx -PrefPath "$out\pref"
$a
if ($a -match 'Errors while loading part|Unsupported part type') { throw 'audit found load errors' }
# a part VPX says stands in the ball's way fails the build, unless its spec part says why it may ("audit_ok": "<reason>").
# The ControlGate bracket warning was printed and unread for several milestones while it turned every full plunge
# behind the house (r80le; lessons.md)
$inBall = @($a | Select-String "'([^']+)'[^\r\n]*reach(es)? into the ball" | ForEach-Object {
   $n = $_.Matches[0].Groups[1].Value
   $part = $s.parts | Where-Object name -eq $n | Select-Object -First 1
   if (-not ($part -and $part.audit_ok)) { $_.Line.Trim() } })
if ($inBall) { $inBall; throw "audit: $($inBall.Count) part(s) reach into the ball path (fix them, or give the spec part ""audit_ok"": ""<reason>"")" }

Step 7 'sidecars'
$tp = Join-Path $skill 'templates'
Copy-Item (Join-Path $tp 'spike2-table.ini') (Join-Path $out "$stem.ini")
$light = if ($s.table.looks_file) { (Get-Content (Join-Path (Split-Path $spec) $s.table.looks_file) -Raw | ConvertFrom-Json).light }
if ($light) {   # the light plan's lines: "ini": {"Player": {"DynamicAO": {"value": 0}}}. A section is added to the one that is there
   $ini = [Collections.Generic.List[string]](Get-Content (Join-Path $out "$stem.ini"))
   $plan = (Get-Content (Join-Path (Split-Path $spec) $light) -Raw | ConvertFrom-Json).ini
   foreach ($sec in $plan.PSObject.Properties | Where-Object Name -notlike '_*') {
      if (-not $ini.Contains("[$($sec.Name)]")) { $ini.Add(''); $ini.Add("[$($sec.Name)]") }
      foreach ($v in $sec.Value.PSObject.Properties) { $ini.Insert($ini.IndexOf("[$($sec.Name)]") + 1, "$($v.Name) = $($v.Value.value)") }
   }
   $ini | Set-Content (Join-Path $out "$stem.ini") -Encoding utf8
}
$dw, $dh = $s.table.display ?? (1360, 768)   # the game's own display in pixels: 1360 x 768 on most, 800 x 480 on Bond 60th and the Home Editions
(Get-Content (Join-Path $tp 'spike2-lcd.nix') -Raw).Replace('%TITLE%', $s.table.table_name).Replace('%W%', $dw).Replace('%H%', $dh) | Set-Content (Join-Path $out "$stem.nix") -NoNewline -Encoding utf8
$bgHash = ''
$bg = Join-Path (Split-Path $spec) 'backglass.json'
if ($s.table.looks_file -and (Test-Path -LiteralPath $bg)) {   # B2S Server shows <stem>.directb2s on the backglass screen (backglass.py). The test tools copy only .ini and .nix: no backglass in tests
   $bf = python -I -X utf8 (Join-Path $PSScriptRoot 'backglass.py') build $bg | Select-Object -Last 1
   if ($LASTEXITCODE -or -not (Test-Path -LiteralPath "$bf")) { throw 'backglass.py failed' }
   Copy-Item -LiteralPath $bf -Destination (Join-Path $out "$stem.directb2s")
   $bgHash = (Get-FileHash -LiteralPath $bf).Hash
   "backglass: $bf"
}
Step 8 'build info'
# what this build was made from: the spec (copied beside it) and the generator. Install-Cabinet.ps1 installs a build only
# when a passing suite report (Suite-Test.ps1) has the same two hashes: an AUTOTEST build and the real build of one spec
# and one generator are the same table. The harness (templates/autotest*.vbs) is left out: it is only in test builds.
Copy-Item $spec (Join-Path $out 'spec.json')
$genFiles = @(Get-Item (Join-Path $PSScriptRoot 'gen_table.py')) + @(Get-ChildItem (Join-Path $skill 'templates') -File | Where-Object Name -notlike 'autotest*.vbs' | Sort-Object Name)
if ($s.table.sounds) {   # the sounds are part of the build too: their script, the title's list and the set it names
   $sj = Join-Path (Split-Path $spec) $s.table.sounds
   $genFiles += @(Get-Item (Join-Path $PSScriptRoot 'gen_sounds.py'), $sj, (Join-Path $skill "sound-sets\$((Get-Content $sj -Raw | ConvertFrom-Json).set).json"), (Join-Path $skill 'sound-sets\made.json')) + @(Get-ChildItem (Join-Path $skill 'sound-sets\made') -File | Sort-Object Name)
}
if ($s.table.looks_file) {   # and the looks: every script that draws, the title's looks file and the files it adds
   $lj = Join-Path (Split-Path $spec) $s.table.looks_file
   $genFiles += @('looks_build.py', 'ready.py', 'playfield_image.py', 'floor_views.py', 'continue_art.py', 'looks_camera.py', 'plastics_image.py', 'plates.py', 'photo_cam.py', 'flat_art.py', 'paint_wall.py', 'tint_art.py', 'ramp_look.py', 'wire_look.py', 'place_models.py', 'toy_mesh.py', 'toy_cam.py', 'hardware_look.py', 'pack_view.py', 'hardware_mesh.py', 'apply_light.py' | ForEach-Object { Get-Item (Join-Path $PSScriptRoot $_) }) + @(Get-Item $lj)
   $lk = Get-Content $lj -Raw | ConvertFrom-Json
   $genFiles += @(@($lk.add.file) + $lk.light + $lk.playfield.views | Where-Object { $_ } | Sort-Object -Unique | ForEach-Object { Get-Item (Join-Path (Split-Path $spec) $_) })
}
if ($s.table.looks_file -and (Test-Path -LiteralPath $bg)) { $genFiles += @(Get-Item (Join-Path $PSScriptRoot 'backglass.py'), $bg) }   # the speaker lights' part of the script
$genHash = (Get-FileHash -InputStream ([IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes((($genFiles | ForEach-Object { "$($_.Name) $((Get-FileHash $_.FullName).Hash)" }) -join "`n"))))).Hash
[ordered]@{ rev = $Rev; autotest = [bool]$AutoTest; real_random = [bool]$RealRandom; spec_sha256 = (Get-FileHash $spec).Hash; generator_sha256 = $genHash
   generator_files = @($genFiles.Name); looks_sha256 = $(if ($s.table.looks_file) { (Get-FileHash (Join-Path (Split-Path $spec) $s.table.looks_file)).Hash } else { '' }); backglass_sha256 = $bgHash; git_head = (git rev-parse HEAD); git_dirty = [bool](git status --porcelain -- $skill); built = (Get-Date -Format s) } |
   ConvertTo-Json | Set-Content (Join-Path $out 'build-info.json') -Encoding utf8
"spec sha256 $((Get-FileHash $spec).Hash)  generator sha256 $genHash"
Get-ChildItem $out -File | Select-Object Name, Length | Format-Table -AutoSize | Out-String

# 8. A test build runs once, briefly, through Play-Test (its slots: a SERVER slot or the cabinet), and fails on any script
# "Runtime error" in the log. Steps 2-6 never run the script: r81 compiled clean and stopped at load in VPX with
# "Type mismatch" (a script-level Dim atN hid VBScript's Atn), and every later name in the script was missing with it
if ($AutoTest -and -not $SkipLoadCheck) {
   Step 8 "load check ($LoadSeconds s run)"
   pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Play-Test.ps1') -Title $Title -Rev $Rev -Copies 1 -On auto -Seconds $LoadSeconds -Tag loadcheck 2>&1 | Out-String | Set-Variable pt   # all of it: cutting the pipe early stops the run
   ($pt -split "`r?`n" | Where-Object { $_ -match '^host' }) -join "`n"
   $lg = Join-Path $out 'loadcheck\run0\at.log'
   if (-not (Test-Path $lg)) { throw "load check: no log ($lg)" }
   $err = @(Select-String -LiteralPath $lg -Pattern 'Runtime error|Syntax error|Compile error' | ForEach-Object { $_.Line })
   if (-not (Select-String -LiteralPath $lg -Pattern 'Starting script' -Quiet)) { throw "load check: the script never started ($lg)" }
   if ($err.Count) { $err | Select-Object -First 10; throw "load check: $($err.Count) script error line(s) in $lg" }
   # the whole log review too: a modal box (a script MsgBox is never in the log; Play-Test's window watch writes dialogs.log)
   & (Join-Path $PSScriptRoot 'Review-RunLogs.ps1') -RunDir (Split-Path $lg -Parent)
   if ($LASTEXITCODE) { throw "load check: the log review failed (script error or dialog, table above)" }
   "load check: no script errors in $lg"
}
"built: $vpx"
exit 0   # else the last git call decides: 128 when the skill is a copy outside the repo
