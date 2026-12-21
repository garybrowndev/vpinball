# Install a built table on Gary's cabinet: copy, check, launcher, TEST-GUIDE row, load check, setup-log entry.
# The procedure every builder install used (#41-#45), as one script so no step is improvised (lessons 40: a hand-rolled
# "is VPX running" check that silently never worked).
#   pwsh -File Install-Cabinet.ps1 -Title ehoh -Rev r64 -Row 46 -Label 'Elvira''s House of Horrors Claude M6.2' `
#        -Rom ehoh_113h -Game 'Elvira''s House of Horrors LE 1.13.0 (ehoh_113h)' -What '<one line>' -Look '<one line>' `
#        -Tested 'r64 44/48' [-SkipLoadCheck]
# Every check fails loudly: a check that cannot run stops the install (never -ErrorAction SilentlyContinue).
# -SkipLoadCheck: Gary is at the cabinet; copy now and run the load check later (it launches VPX for -Wait seconds).
# Refuses a build without a passing pre-install suite (Suite-Test.ps1) on an AUTOTEST build of the same spec and generator
# (build-info.json hashes); -SkipSuite -SkipSuiteReason '<why>' overrides, and the reason goes into the setup log.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [Parameter(Mandatory)][int]$Row,
   [Parameter(Mandatory)][string]$Label,      # launcher / TEST-GUIDE name after "Play " (e.g. Elvira's House of Horrors Claude M6.2)
   [Parameter(Mandatory)][string]$Rom,
   [Parameter(Mandatory)][string]$Game,       # TEST-GUIDE game column
   [Parameter(Mandatory)][string]$What,       # what the build adds
   [Parameter(Mandatory)][string]$Look,       # what Gary should try and look for
   [Parameter(Mandatory)][string]$Tested,     # e.g. 'r64 44/48 (misses: the test harness)'
   [switch]$SkipLoadCheck,
   [switch]$SkipSuite,          # install without a passing pre-install suite report (Suite-Test.ps1): needs -SkipSuiteReason
   [string]$SkipSuiteReason,
   [int]$Wait = 60,
   [string]$Work = 'F:\Spike2\builder',
   [string]$Cabinet = 'virtualpin',
   [string]$CabTables = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',   # cabinet-local
   [string]$Spike = 'Z:\Visual Pinball\Spike2'
)
$ErrorActionPreference = 'Stop'
$skills = Split-Path (Split-Path $PSScriptRoot)
$lock = Join-Path $skills 'vpx-table-author\shared\scripts\Cabinet-Lock.ps1'
$smoke = Join-Path $skills 'spike-tables\scripts\smoke-tables.ps1'
$spec = Get-Content (Join-Path $PSScriptRoot "..\titles\$Title\spec.json") -Raw | ConvertFrom-Json
$titleDir = Join-Path $Work $spec.table.work_folder
$stem = $spec.table.file_stem
$src = Join-Path $titleDir "build\$Rev"
$tables = "\\$Cabinet\" + ($CabTables -replace '^([A-Za-z]):', '$1$')
$nv = Join-Path $tables "pinmame\nvram\$Rom.nv"
$stamp = Get-Date -Format 'yyyyMMdd'
foreach ($ext in 'vpx', 'ini', 'nix') { if (-not (Test-Path -LiteralPath (Join-Path $src "$stem.$ext"))) { throw "missing build file $stem.$ext in $src" } }
# The gate (Gary, 2026-12-21: the pre-install suite is "the test you do before install"): a passing Suite-Test.ps1 report
# on an AUTOTEST build of the same spec and generator (build-info.json hashes), unless -SkipSuite with a reason.
$suiteLine = ''
if ($SkipSuite) {
   if (-not $SkipSuiteReason) { throw '-SkipSuite needs -SkipSuiteReason ''<why>'' (it goes into the setup log)' }
   $suiteLine = "suite SKIPPED: $SkipSuiteReason"
   "WARNING: $suiteLine"
} else {
   $infoP = Join-Path $src 'build-info.json'
   if (-not (Test-Path -LiteralPath $infoP)) { throw "no build-info.json in $src (built before the suite gate): rebuild, or -SkipSuite -SkipSuiteReason '<why>'" }
   $info = Get-Content -LiteralPath $infoP -Raw | ConvertFrom-Json
   $reports = @(Get-ChildItem (Join-Path $titleDir 'build') -Directory | ForEach-Object { Join-Path $_.FullName 'suite\report.json' } | Where-Object { Test-Path -LiteralPath $_ } |
      ForEach-Object { $r = Get-Content -LiteralPath $_ -Raw | ConvertFrom-Json; $r | Add-Member -NotePropertyName path -NotePropertyValue $_ -PassThru } |
      Where-Object { $_.spec_sha256 -eq $info.spec_sha256 -and $_.generator_sha256 -eq $info.generator_sha256 })
   $pass = @($reports | Where-Object pass)
   if (-not $pass) {
      $why = if ($reports) { "the suite ran on this spec and generator but failed: $(($reports | ForEach-Object { "$($_.build): $($_.fails -join ', ')" }) -join '; ')" } else { 'no suite report for this spec and generator' }
      throw "suite gate: $why. Run Suite-Test.ps1 on an AUTOTEST build of the same spec, or -SkipSuite -SkipSuiteReason '<why>'"
   }
   $suiteLine = "suite PASS ($($pass[0].build): $($pass[0].path))"
   $suiteLine
}

& $lock -Acquire -Owner vpx-table-builder -Purpose "install $stem" -Minutes 15   # DCOM check: throws if VPX is running
try {
   foreach ($ext in 'vpx', 'ini', 'nix') {
      $s = Join-Path $src "$stem.$ext"; $d = Join-Path $tables "$stem.$ext"
      if (Test-Path -LiteralPath $d) { throw "exists (new file names only, never overwrite): $d" }
      Copy-Item -LiteralPath $s -Destination $d
      $a = (Get-FileHash -LiteralPath $s).Hash; $b = (Get-FileHash -LiteralPath $d).Hash
      if ($a -ne $b) { throw "hash mismatch after copy: $ext" }
      "copied $ext sha256 $a"
   }
   $bat = Join-Path $Spike "Play $Label VPMU.bat"
   if (Test-Path -LiteralPath $bat) { throw "exists: $bat" }
   $cabVpx = Join-Path $CabTables "$stem.vpx"
   [IO.File]::WriteAllText($bat, "@echo off`r`nrem Spike 2 / VPMU: $Game, built by Claude (vpx-table-builder, $Rev; tested $Tested): $What Same exe and arguments Popper uses.`r`ncd /d ""C:\Visual Pinball""`r`nstart """" VPinballX_BGFX64_BH.exe ""C:\Visual Pinball"" -minimized -play ""$cabVpx""`r`n")
   "launcher: $bat"
   $tg = Join-Path $Spike 'TEST-GUIDE.md'
   Copy-Item -LiteralPath $tg -Destination "$tg.pre-$($Label -replace '\W+','-')-$stamp"
   Add-Content -LiteralPath $tg -Value "| $Row | Play $Label VPMU | $Game | $What | $Look |"
   "TEST-GUIDE row $Row"
   $check = 'load check skipped (-SkipLoadCheck): run it later'
   if (-not $SkipLoadCheck) {
      $nvBak = "$nv.pre-$($Label -replace '\W+','-')-loadcheck-$stamp"
      Copy-Item -LiteralPath $nv -Destination $nvBak
      $h0 = (Get-FileHash -LiteralPath $nv).Hash
      & $lock -Assert -Owner vpx-table-builder
      $out = & pwsh -NoProfile -File $smoke -Tables $stem -Wait $Wait 2>&1 | Out-String
      $out.Trim()
      Copy-Item -LiteralPath $nvBak -Destination $nv -Force
      if ((Get-FileHash -LiteralPath $nv).Hash -ne $h0) { throw 'NVRAM restore hash mismatch' }
      "NVRAM restored (hash $h0)"
      if ($out -notmatch 'rom=True' -or $out -notmatch 'scriptErrors=0') { throw "load check failed: $out" }
      $check = "load check pass (ROM, 0 script errors); NVRAM backed up to $(Split-Path $nvBak -Leaf) and restored (hash match)"
   }
   & $lock -Status
   Add-Content -LiteralPath (Join-Path $Spike 'setup-log.md') -Value ("`n## $(Get-Date -Format 'yyyy-MM-dd h:mm tt') - vpx-table-builder session (Claude): $Label (standing OK: ""Yes install, dont ask me"")`n" +
      "- Added ``$stem.vpx/.ini/.nix`` ($Rev, tested $Tested): $What SHA-256 verified.`n" +
      "- Launcher ``Play $Label VPMU.bat``; TEST-GUIDE row #$Row.`n- $suiteLine.`n- $check; lock released.`n" +
      "- Undo: delete the three table files and the launcher; restore TEST-GUIDE from its .pre- backup.")
   'setup-log entry added'
} finally {
   & $lock -Release -Owner vpx-table-builder
}
