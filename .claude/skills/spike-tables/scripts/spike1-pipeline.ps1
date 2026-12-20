# Download Stern SPIKE 1 cards (.iso.zip) one at a time and build each PinMAME ROM set on SERVER's local disk.
# Usage: pwsh -File spike1-pipeline.ps1 -ListFile <file with one full card URL per line>
# The builder is vpinball/pinmame's scripts/spike1/Build-Spike1RomSet.ps1 (local copy in F:\Spike1\builder).
# Stern card downloads count toward Gary's limit of TWO at once. Copy the built set to the cabinet afterwards and SHA-256 it.
param(
   [Parameter(Mandatory)][string]$ListFile,
   [string]$Cards = 'F:\Spike1\cards',
   [string]$Roms = 'F:\Spike1\roms',
   [string]$Builder = 'F:\Spike1\builder\Build-Spike1RomSet.ps1'
)
$ErrorActionPreference = 'Continue'
$urls = @(Get-Content $ListFile | ForEach-Object { $_.Trim() } | Where-Object { $_ })
New-Item -ItemType Directory -Force $Cards, $Roms | Out-Null
function Say($m) { "{0:h:mm:ss tt} {1}" -f (Get-Date), $m }
foreach ($u in $urls) {
   $name = Split-Path $u -Leaf; $card = Join-Path $Cards $name
   Say "=== $name"
   $t = [Diagnostics.Stopwatch]::StartNew()
   $want = [int64](((& curl.exe -sIL $u) | Select-String '^content-length:\s*(\d+)' | Select-Object -Last 1).Matches.Groups[1].Value)
   Say ("size {0:N0} MB" -f ($want/1MB))
   $tries = 0
   while ($true) {
      $have = if (Test-Path $card) { (Get-Item $card).Length } else { 0 }
      if ($want -gt 0 -and $have -eq $want) { break }
      if ($have -gt $want -and $want -gt 0) { Remove-Item $card; $have = 0 }
      if (++$tries -gt 60) { break }
      & curl.exe -L --fail -C - -s -S -o $card $u
      if ($LASTEXITCODE -ne 0) { Say "curl $LASTEXITCODE, resuming (try $tries)"; Start-Sleep 10 }
   }
   if ($want -le 0 -or (Get-Item $card).Length -ne $want) { Say "DOWNLOAD FAILED - skipping"; continue }
   Say ("downloaded in {0:N0} min" -f $t.Elapsed.TotalMinutes)
   $b = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Builder -Image $card -OutDir $Roms 2>&1 | ForEach-Object { "$_" }
   $b | Select-Object -Last 15 | ForEach-Object { Say "builder: $_" }
}
Get-ChildItem $Roms | ForEach-Object { Say ("set {0} {1:N0} MB" -f $_.Name, ($_.Length/1MB)) }
Say "SPIKE1 PIPELINE DONE"
