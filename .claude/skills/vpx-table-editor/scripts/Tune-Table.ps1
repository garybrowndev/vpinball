# Change values of a table that vpx-table-builder made, without a new build: one recipe in, an edited copy with a name of its own out.
# The values, their ranges and what else they change: ../references/tune-builder-table.md. Offline, about a minute; it starts no game.
#   pwsh -File Tune-Table.ps1 -Build F:\Spike2\builder\elvira\build\r207m72 -Recipe <recipe.json> -Suffix 'swing 0.75' -Tag se75
# -Build   the folder of the build that is installed (the setup log and the title's README name it)
# -Suffix  ends the new file name: "<table> swing 0.75.vpx". The installed table is only read, never written
# -Tag     ends the new folders beside the build: r207m72-se75 (the copy for Gary) and r207m72-se75t (its test twin)
# The twin is the build's test version (same spec and generator, "AUTOTEST" in its name) with the same recipe, plus the recipe's
# "test_script" lines: Play-Test.ps1 shoots real flipper shots on it. -NoTwin leaves it out.
# Each step prints its receipt; the first failure stops it. The read-back unpacks the finished .vpx again and compares it with the
# untouched table: every value as it was, as written and as read back, and that nothing else changed.
param(
   [Parameter(Mandatory)][string]$Build,
   [Parameter(Mandatory)][string]$Recipe,
   [Parameter(Mandatory)][ValidatePattern('^[^\\/:*?"<>|]+$')][string]$Suffix,
   [Parameter(Mandatory)][ValidatePattern('^[\w.]+$')][string]$Tag,
   [switch]$NoTwin,
   [switch]$NoCabinet,   # don't compare the build with the installed table (the cabinet is off): the page's step 1 is then yours
   [string]$CabTables = '\\virtualpin\D$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables'
)
$ErrorActionPreference = 'Stop'
$shared = Join-Path $PSScriptRoot '..\..\vpx-table-author\shared\scripts'
$invoke = Join-Path $shared 'Invoke-Vpx.ps1'
$apply = Join-Path $PSScriptRoot 'apply_recipe.py'
$Build = (Resolve-Path -LiteralPath $Build).Path.TrimEnd('\')
$Recipe = (Resolve-Path -LiteralPath $Recipe).Path
$table = @(Get-ChildItem -LiteralPath $Build -Filter '*.vpx' | Where-Object Name -notlike '*AUTOTEST.vpx')
if ($table.Count -ne 1) { throw "$($table.Count) tables without AUTOTEST in ${Build}: give the installed build's folder" }
$table = $table[0]
if (Test-Path -LiteralPath ([IO.Path]::ChangeExtension($table.FullName, '.vbs'))) { throw 'a .vbs lies beside the table: VPX runs that one, not the script inside. Use the SKILL.md workflow' }

function Invoke-Step([string]$What, [scriptblock]$Do) {
   "-- $What"
   $o = & $Do 2>&1 | ForEach-Object { "$_" }
   $code = $LASTEXITCODE
   $o | Where-Object { $_ } | ForEach-Object { "   $_" }
   if ($code) { throw "$What failed (exit $code)" }
}
function Edit-Table([IO.FileInfo]$Source, [string]$Dest, [string]$Stem, [switch]$Test) {
   if (Test-Path -LiteralPath $Dest) { throw "$Dest exists: choose another -Tag" }
   $new = Join-Path $Dest "$Stem.vpx"
   New-Item -ItemType Directory "$Dest\pref", "$Dest\before", "$Dest\roundtrip" | Out-Null
   "== $new"
   Invoke-Step 'unpack' { pwsh -NoProfile -File $invoke -Command Convert -Source $Source.FullName -Dest "$Dest\before" -PrefPath "$Dest\pref" | Select-Object -First 1 }
   Copy-Item -LiteralPath "$Dest\before" -Destination "$Dest\pack" -Recurse
   $t = @(if ($Test) { '--test' })
   Invoke-Step 'recipe' { python -I -X utf8 $apply $Recipe --pack "$Dest\pack" @t }
   Invoke-Step 'script check' { pwsh -NoProfile -File (Join-Path $shared 'Test-VbsSyntax.ps1') -Path "$Dest\pack\script.vbs" }
   Invoke-Step 'pack' { pwsh -NoProfile -File $invoke -Command Convert -Source "$Dest\pack" -Dest $new -PrefPath "$Dest\pref" | Select-Object -First 1 }
   Invoke-Step 'unpack the new table' { pwsh -NoProfile -File $invoke -Command Convert -Source $new -Dest "$Dest\roundtrip" -PrefPath "$Dest\pref" | Select-Object -First 1 }
   Invoke-Step 'read-back' { python -I -X utf8 $apply $Recipe --pack "$Dest\pack" --orig "$Dest\before" --back "$Dest\roundtrip" }
   $a = pwsh -NoProfile -File $invoke -Command Audit -Source $new -PrefPath "$Dest\pref"
   if ($a -match 'Errors while loading part|Unsupported part type') { $a; throw 'audit found load errors' }
   '-- audit: no load errors'
   foreach ($e in '.ini', '.nix', '.directb2s') {
      $s = [IO.Path]::ChangeExtension($Source.FullName, $e)
      if (Test-Path -LiteralPath $s) { Copy-Item -LiteralPath $s -Destination (Join-Path $Dest "$Stem$e") }
   }
   foreach ($n in 'spec.json', 'test-items.json', 'physics-items.json') {   # Play-Test and its reports read them. No build-info.json: the install gate must not take this for the unedited build
      $s = Join-Path $Source.DirectoryName $n
      if (Test-Path -LiteralPath $s) { Copy-Item -LiteralPath $s -Destination $Dest }
   }
   # the title's folder as it was when this was built, for -Title: the reports read the files beside the spec (lamps, looks)
   New-Item -ItemType Directory "$Dest\title" | Out-Null
   if ($titleFrom -like 'git:*') {
      $zip = Join-Path $Dest 'title.zip'
      git -C $repo archive --format=zip -o $zip $titleFrom.Substring(4); if ($LASTEXITCODE) { throw 'git archive failed' }   # from the top: in a subfolder it packs nothing
      Expand-Archive -LiteralPath $zip -DestinationPath "$Dest\title"; Remove-Item -LiteralPath $zip
   } elseif ($titleFrom) { Copy-Item -Path "$titleFrom\*" -Destination "$Dest\title" -Recurse }
   Copy-Item -LiteralPath (Join-Path $Source.DirectoryName 'spec.json') -Destination "$Dest\title\spec.json" -Force
   Copy-Item -LiteralPath $Recipe -Destination (Join-Path $Dest 'recipe.json')
}

# the title's folder: titles\<set up to the first _> in the builder, at the commit the build was made from; a draft outside git lies in <work folder>\title
$s = Get-Content -LiteralPath (Join-Path $Build 'spec.json') -Raw | ConvertFrom-Json
$info = Get-Content -LiteralPath (Join-Path $Build 'build-info.json') -Raw | ConvertFrom-Json
$inGit = "$($info.git_head):.claude/skills/vpx-table-builder/titles/$(($s.table.rom -split '_')[0])"
$draft = Join-Path (Split-Path (Split-Path $Build)) 'title'
$repo = git -C $PSScriptRoot rev-parse --show-toplevel
$titleFrom = if (git -C $PSScriptRoot rev-parse --verify --quiet $inGit) { "git:$inGit" } elseif (Test-Path -LiteralPath $draft) { $draft } else { '' }
if (-not $titleFrom) { 'note: the title folder was not found: the lamp check of Play-Test will fail on the twin' }

# 1. is this build the installed table, and what did Gary set in F12
$cabIni = ''
if (-not $NoCabinet) {
   $cab = Join-Path $CabTables $table.Name
   if (-not (Test-Path -LiteralPath $cab)) { throw "not on the cabinet: $($table.Name) (-NoCabinet skips this check)" }
   if ((Get-FileHash -LiteralPath $cab).Hash -ne (Get-FileHash -LiteralPath $table.FullName).Hash) { throw "the installed $($table.Name) is not the one in $Build" }
   if (Test-Path -LiteralPath ([IO.Path]::ChangeExtension($cab, '.vbs'))) { throw 'the installed table has a .vbs beside it: VPX runs that one. Use the SKILL.md workflow' }
   $cabIni = [IO.Path]::ChangeExtension($cab, '.ini')
   "installed table = this build (SHA-256 equal)"
}
# 2. the test twin: the newest AUTOTEST build of the same spec and generator, with real randomness if there is one
$twin = $null
if (-not $NoTwin) {
   $twin = Get-ChildItem -LiteralPath (Split-Path $Build) -Directory | ForEach-Object {
      $p = Join-Path $_.FullName 'build-info.json'
      if (Test-Path -LiteralPath $p) {
         $b = Get-Content -LiteralPath $p -Raw | ConvertFrom-Json
         if ($b.autotest -and $b.spec_sha256 -eq $info.spec_sha256 -and $b.generator_sha256 -eq $info.generator_sha256) { [pscustomobject]@{ Dir = $_.FullName; Rev = $_.Name; Real = [bool]$b.real_random; Built = [datetime]$b.built } }
      } } | Sort-Object Real, Built -Descending | Select-Object -First 1
   if (-not $twin) { throw "no test build of the same spec and generator beside ${Build}: -NoTwin makes only the copy, and nothing can be shot on it" }
   "test twin: $($twin.Rev)$(if ($twin.Real) { ' (real randomness)' })"
}
$dest = "$Build-$Tag"
Edit-Table $table $dest "$($table.BaseName) $Suffix"
if ($cabIni -and (Test-Path -LiteralPath $cabIni)) { Copy-Item -LiteralPath $cabIni -Destination (Join-Path $dest "$($table.BaseName) $Suffix.ini") -Force; "-- settings: the installed table's .ini, with whatever Gary saved in F12" }
if ($twin) {
   $src = Get-ChildItem -LiteralPath $twin.Dir -Filter '*AUTOTEST.vpx' | Select-Object -First 1
   Edit-Table $src "${dest}t" $src.BaseName -Test
}
$pt = Join-Path $PSScriptRoot '..\..\vpx-table-builder\scripts\Play-Test.ps1' | Resolve-Path
''
"done: $dest\$($table.BaseName) $Suffix.vpx"
'next (each takes one SERVER slot; run them with run_in_background):'
"  pwsh -File `"$pt`" -Title `"$dest\title`" -Rev $(Split-Path $dest -Leaf) -Copies 1 -On server -Seconds 90 -Real"
if ($twin) { "  pwsh -File `"$pt`" -Title `"${dest}t\title`" -Rev $(Split-Path $dest -Leaf)t -Copies 1 -On server -Seconds 180 -Vpw on -Tag shots1 -Scenario 'flip:R:69 x5 expect 34 35'" }
exit 0
