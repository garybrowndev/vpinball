# VPMU's device list of a game (every switch, coil, motor and lamp with its number), made offline on SERVER: no VPX, no
# test slot, nothing on the cabinet, a scratch NVRAM of its own.
#   pwsh -File Get-DeviceList.ps1 -Set munsters_128 -Out F:\Spike2\builder\<work_folder>\devices
#   pwsh -File Get-DeviceList.ps1 -Set munsters_128,swars_131 -Out F:\Spike2\builder\survey      several games, one after another
# Writes <Out>\<set>.csv (kind,pinmame,number,address,name,details) and <Out>\<set>.cabinet.txt: the cabinet's switch numbers
# as VPMU has them (coin, START, flippers, action button, tilt, slam, coin door, service buttons).
# Needs the ROM set (<set>.zip in one of -Roms; the Spike 2 sets are spread over several folders on SERVER).
# It runs below normal priority, so running play tests keep their CPU. The game writes its list once, about 3 s of CPU time into
# the boot (munsters_128, 2026-12-22: the same file at that moment and at the end). "no list" on a full SERVER: give it more -Seconds.
# Exit 1 if any set gave no list.
param(
   [Parameter(Mandatory)][string[]]$Set,
   [Parameter(Mandatory)][string]$Out,
   [string]$Vpmu = 'F:\Spike2\builder\vpmu-1.2.16',        # vpmu_view.exe and its plugins\vpmu folder
   [string[]]$Roms = @('F:\Spike2\roms-*'),                # folders that hold <set>.zip (wildcards allowed)
   [int]$Seconds = 25,                                     # how long the game runs
   [int]$TimeoutSeconds = 600                              # per game, then it is killed
)
$ErrorActionPreference = 'Stop'
$Set = @($Set | ForEach-Object { $_ -split ',' } | Where-Object { $_ })   # -File hands 'a,b' over as one string
$exe = Join-Path $Vpmu 'vpmu_view.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "no vpmu_view.exe in $Vpmu" }
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$folders = @(Get-Item $Roms | Where-Object PSIsContainer)
$failed = 0
foreach ($s in $Set) {
   $zip = $folders | ForEach-Object { Join-Path $_.FullName "$s.zip" } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
   if (-not $zip) { "FAIL ${s}: no $s.zip in $($folders.FullName -join ', ')"; $failed++; continue }
   $csv = Join-Path $Out "$s.csv"
   if (Test-Path -LiteralPath $csv) { "have ${s}: $csv (kept, never overwritten)"; continue }
   $scratch = Join-Path $Out "_scratch-$s-$(Get-Date -Format HHmmss)"
   New-Item -ItemType Directory "$scratch\nvram" | Out-Null
   $env:PINMAME_DEVICES = $Out
   $t0 = Get-Date
   $p = $null
   try {
      $p = Start-Process $exe -PassThru -NoNewWindow -WorkingDirectory $scratch -RedirectStandardOutput "$scratch\out.txt" -RedirectStandardError "$scratch\err.txt" -ArgumentList @(
         $s, '--library', "`"$Vpmu\plugins\vpmu\vpmu64.dll`"", '--vpm', "`"$scratch`"", '--roms', "`"$(Split-Path $zip)`"", '--nvram', "`"$scratch\nvram`"",
         '--seconds', $Seconds, '--mute', '--background', '--coins', 0, '--start-at', 9999)
      $null = $p.Handle   # keeps ExitCode readable
      try { $p.PriorityClass = 'BelowNormal' } catch { }   # not Idle: that starved on a full SERVER, 4 s of CPU in 4.5 min (2026-12-22)
      if (-not $p.WaitForExit($TimeoutSeconds * 1000)) { "${s}: not done after $TimeoutSeconds s" }
   } finally {
      if ($p -and -not $p.HasExited) { $p.Kill(); $p.WaitForExit() }   # also when this script is stopped: never leave the game running
      Remove-Item Env:PINMAME_DEVICES
   }
   $log = if (Test-Path "$scratch\out.txt") { Get-Content "$scratch\out.txt" } else { @() }
   $cab = @($log | Where-Object { $_ -match '^\[view\].*cabinet as its VPX script' }) | Select-Object -First 1
   if (Test-Path -LiteralPath $csv) {
      if ($cab) { Set-Content -LiteralPath (Join-Path $Out "$s.cabinet.txt") $cab }
      $n = Import-Csv -LiteralPath $csv | Group-Object kind | ForEach-Object { "$($_.Count) $($_.Name)" }
      "ok   ${s}: $($n -join ', ')  ($([int]((Get-Date) - $t0).TotalSeconds) s)  $csv"
      if ($cab) { "     $($cab -replace '^\[view\] ')" }
      Remove-Item -LiteralPath $scratch -Recurse -Force
   } else {
      $failed++
      "FAIL ${s}: no list written, see $scratch\out.txt and err.txt"
      $log | Select-Object -Last 5
   }
}
exit [int]($failed -gt 0)
