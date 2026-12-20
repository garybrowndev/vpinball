# Download Stern SPIKE 2 cards one at a time, build each VPMU ROM set on SERVER's local disk,
# then copy ROM set + card to the cabinet and verify both by SHA-256.
# Usage: pwsh -File spike2-pipeline.ps1 -Lane A -ListFile <file with one card path per line> -Builder <...\rom-builder\Build-RomSet.ps1>
# A card path is the part after the download base, e.g. "<game>/<file>.sdcard.raw.zip" as linked from Stern's SD-card page.
# Run at most TWO lanes at once (Gary's limit for Stern card downloads). Run it with run_in_background, never detached.
param(
   [Parameter(Mandatory)][string]$Lane,
   [Parameter(Mandatory)][string]$ListFile,
   [Parameter(Mandatory)][string]$Builder,   # VPMU release zip's rom-builder\Build-RomSet.ps1 (same version as the cabinet's VPMU)
   [string]$Base = 'https://f002.backblazeb2.com/file/gamecode/',   # where Stern's SD-card page links point (2026-12-19)
   [string]$Cards = 'F:\Spike2\cards',
   [string]$RomsRoot = 'F:\Spike2',
   [string]$CabRoms = '\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\pinmame\roms',
   [string]$CabCards = '\\virtualpin\d$\Spike2\cards',
   [switch]$LocalOnly   # build only; leave the cabinet copy for later (what the tables session's spike2-build-local.ps1 did)
)
$Paths = @(Get-Content $ListFile | ForEach-Object { $_.Trim() } | Where-Object { $_ })

$ErrorActionPreference = 'Continue'   # one bad card must not stop the rest of the lane
$romsOut = Join-Path $RomsRoot "roms-$Lane"   # one output folder per lane, so the two lanes never see each other's new set
New-Item -ItemType Directory -Force $Cards, $romsOut | Out-Null

function Say($m) { "{0:h:mm:ss tt} {1}" -f (Get-Date), $m }

foreach ($p in $Paths) {
   $name = Split-Path $p -Leaf
   $card = Join-Path $Cards $name
   Say "=== $name"
   # 1. download (resumable; retries on network errors)
   $t = [Diagnostics.Stopwatch]::StartNew()
   # Resume loop: curl's own --retry restarted cut-off downloads from zero, so re-run curl -C - ourselves.
   $want = [int64](((& curl.exe -sIL ($Base + $p)) | Select-String '^content-length:\s*(\d+)' | Select-Object -Last 1).Matches.Groups[1].Value)
   $tries = 0
   while ($true) {
      $have = if (Test-Path $card) { (Get-Item $card).Length } else { 0 }
      if ($want -gt 0 -and $have -eq $want) { break }
      if ($have -gt $want -and $want -gt 0) { Say "local file larger than server's ($have > $want) - restarting"; Remove-Item $card; $have = 0 }
      if (++$tries -gt 60) { break }
      & curl.exe -L --fail -C - -s -S -o $card ($Base + $p)
      if ($LASTEXITCODE -ne 0) { Say ("curl {0} at {1:N0} of {2:N0} MB, resuming (try {3})" -f $LASTEXITCODE, ((Get-Item $card -EA SilentlyContinue).Length/1MB), ($want/1MB), $tries); Start-Sleep 10 }
   }
   if ($want -le 0 -or (Get-Item $card).Length -ne $want) { Say "DOWNLOAD FAILED (size $((Get-Item $card -EA SilentlyContinue).Length) vs $want) - skipping"; continue }
   Say ("downloaded {0:N0} MB in {1:N0} min" -f ((Get-Item $card).Length/1MB), $t.Elapsed.TotalMinutes)
   # 2. the zip must open and hold one .sdcard.raw
   try {
      Add-Type -AssemblyName System.IO.Compression.FileSystem
      $z = [IO.Compression.ZipFile]::OpenRead($card); $entries = $z.Entries | ForEach-Object { "$($_.FullName) $($_.Length)" }; $z.Dispose()
      Say "zip ok: $($entries -join '; ')"
   } catch { Say "ZIP BROKEN: $($_.Exception.Message) - skipping"; continue }
   # 3. build the ROM set locally (building straight onto the cabinet share once hung)
   $before = @(Get-ChildItem $romsOut -Filter *.zip | ForEach-Object Name)
   $b = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Builder -Image $card -OutDir $romsOut 2>&1 | ForEach-Object { "$_" }
   $b | Where-Object { $_ -match '^(Set|Done|Error|Warning|Image)' -or $_ -match 'CRC|fail' } | ForEach-Object { Say "builder: $_" }
   $new = @(Get-ChildItem $romsOut -Filter *.zip | Where-Object { $before -notcontains $_.Name })
   if ($new.Count -ne 1) { Say "ROM BUILD: expected 1 new set, got $($new.Count) - skipping copy"; continue }
   $rom = $new[0]
   if ($LocalOnly) { Say ("ROM {0} built ({1:N0} MB) - cabinet copy left for later" -f $rom.Name, ($rom.Length/1MB)); continue }
   # 4. copy ROM set to the cabinet and verify
   & robocopy $romsOut $CabRoms $rom.Name /J /NP /NJH /NJS /NFL /NDL | Out-Null
   $ok = (Get-FileHash $rom.FullName).Hash -eq (Get-FileHash (Join-Path $CabRoms $rom.Name)).Hash
   Say ("ROM {0} ({1:N0} MB) on cabinet, sha256 match: {2}" -f $rom.Name, ($rom.Length/1MB), $ok)
   # 5. archive the card on the cabinet and verify
   & robocopy $Cards $CabCards $name /J /NP /NJH /NJS /NFL /NDL | Out-Null
   $ok2 = (Get-FileHash $card).Hash -eq (Get-FileHash (Join-Path $CabCards $name)).Hash
   Say "card archived on cabinet, sha256 match: $ok2"
}
Say "PIPELINE DONE"
