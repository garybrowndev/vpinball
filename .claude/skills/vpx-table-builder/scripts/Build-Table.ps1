# Build one revision of a table from its spec, offline on SERVER, and check it. Writes a NEW folder every time.
#   pwsh -File Build-Table.ps1 -Title ehoh -Rev r6 [-AutoTest]
# Steps (each prints its receipt; the build stops at the first failure):
#   1. gen_table.py: spec -> VPZ folder pack           5. round trip: .vpx -> pack, diff against the generated pack
#   2. Test-VbsSyntax: compile check + name clashes     6. -Audit: no part-load errors
#   3. -Convert pack -> .vpx (pinned cabinet exe)       7. sidecars: <stem>.ini / <stem>.nix beside the .vpx
#   4. (no sidecar .vbs is ever written: the pack's script.vbs is the one script source - critic D2)
param(
   [Parameter(Mandatory)][string]$Title,            # folder under titles/, e.g. ehoh
   [Parameter(Mandatory)][string]$Rev,              # r1, r2 ... never reused
   [switch]$AutoTest,                               # test build: the AUTOTEST harness, " AUTOTEST" in the file name
   [string]$Work = 'F:\Spike2\builder',             # SERVER work root, outside the repo (manual art, builds)
   [string]$Template = (Join-Path (git rev-parse --show-toplevel) 'src\assets\exampleTable.vpz')
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot
$spec = Join-Path $skill "titles\$Title\spec.json"
$s = Get-Content $spec -Raw | ConvertFrom-Json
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
$genArgs = @($spec, $Template, "$out\pack", $workTitle) + $(if ($AutoTest) { '--autotest' } else { @() })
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
(Get-Content (Join-Path $tp 'spike2-lcd.nix') -Raw).Replace('%TITLE%', $s.table.table_name) | Set-Content (Join-Path $out "$stem.nix") -NoNewline -Encoding utf8
Get-ChildItem $out -File | Select-Object Name, Length | Format-Table -AutoSize | Out-String
"built: $vpx"
