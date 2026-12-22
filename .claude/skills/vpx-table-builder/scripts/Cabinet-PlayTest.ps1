# Cabinet copies for Play-Test.ps1 -CabinetRuns N (dot-sourced by Play-Test.ps1; not run on its own).
# Gary's OK (2026-12-21): the cabinet is a test machine whenever he isn't playing, several copies at once.
# Safety, all enforced here and none optional:
# - Cabinet-Lock.ps1 -Acquire (its DCOM check refuses if any VPX runs) held for the whole run, -Assert before the first launch.
# - Everything goes into a NEW folder <Root>\<id>\ (C:\Visual Pinball\Spike2\builder-tests\, throws if it exists); never the live Tables folder.
#   Each copy has its own table copy, pref folder, ini and VPMU folder (PinMAMEPath), so the live NVRAM is not used.
#   The live <rom>.nv is still backed up first and hash-checked after (restored if it changed while no foreign VPX ran).
# - A VPX process whose command line is not one of ours = Gary started a table: every test copy is closed at once,
#   the lock is released, his process is never touched.
# - Every copy is possibly modal: SERVER closes it at -Seconds, and the cabinet-side launcher closes it at -Seconds+60
#   by itself (so a SERVER that dies mid-run still leaves nothing running).
# Launch: one-shot scheduled task in Gary's session (/it), as smoke-tables.ps1 and pm-audit.ps1 do. PAExec (debug-vpx) is
# not on SERVER; a process started through CIM has no desktop. Process queries: DCOM CIM only (lessons 40: WinRM fails).
# Frame rate: the cabinet's PresentMon (C:\Tools\PresentMon) records every copy; VPX logs no frame rate of its own.

$script:Cab = $null

function Invoke-CabCmd([string]$Line) {
   # session 0, no desktop: fine for mklink, rmdir, PresentMon
   $r = Invoke-CimMethod -CimSession $script:Cab.Cim -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $Line }
   if ($r.ReturnValue -ne 0) { throw "cabinet process create failed ($($r.ReturnValue)): $Line" }
   $r.ProcessId
}
# Self-healing (2026-12-21: a Play-Test stopped mid-run left 3 cabinet copies running and the lock held). Every run writes
# owner.json (SERVER name, Play-Test PID + start time) into its folder. A test process on the cabinet (VPX, launcher or
# caption, found by its command line pointing into a builder-tests folder) is an orphan when its run's Play-Test is gone;
# for a run from before owner.json, when no live lock covers it. Orphans are closed, their junctions removed, and a lock
# held by a dead run is released. Gary's VPX never matches (its command line is outside these folders).
function Repair-CabOrphans([string]$Cabinet = 'virtualpin', [string]$LockFile = 'Z:\Dumps\cabinet-lock.json',
                           [string[]]$Roots = @('C:\Dumps\builder-tests', 'C:\Visual Pinball\Spike2\builder-tests'), [switch]$DryRun) {
   $s = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
   $alive = @{}
   $testAlive = {
      param($id)
      if ($alive.ContainsKey($id)) { return $alive[$id] }
      $own = $null
      foreach ($root in $Roots) { $p = Join-Path ($root -replace '^C:', 'Z:') "$id\owner.json"; if (Test-Path -LiteralPath $p) { $own = Get-Content -LiteralPath $p -Raw | ConvertFrom-Json } }
      $v = if (-not $own) { $null }   # a run from before owner.json: unknown
           elseif ($own.server -ne $env:COMPUTERNAME) { $true }   # another machine's run: can't tell, leave it
           else { $h = Get-Process -Id $own.pid -ErrorAction SilentlyContinue; [bool]($h -and $h.StartTime.Ticks -eq [long]$own.start) }
      $alive[$id] = $v; $v
   }
   $lock = if (Test-Path $LockFile) { Get-Content $LockFile -Raw | ConvertFrom-Json }
   $lockLive = $lock -and ([datetime]$lock.until) -gt (Get-Date)
   $lockRun = if ($lockLive -and $lock.owner -match '^vpx-table-builder:(.+)$') { $Matches[1] }
   $lockDead = $lockRun -and ((& $testAlive $lockRun) -eq $false)
   $rx = '(?i)(' + (($Roots | ForEach-Object { [regex]::Escape($_) }) -join '|') + ')\\([^\\"]+)\\'
   $orphans = @(Get-CimInstance -CimSession $s Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -match $rx } | ForEach-Object {
      $id = [regex]::Match($_.CommandLine, $rx).Groups[2].Value
      $a = & $testAlive $id
      if ($a -eq $false -or ($null -eq $a -and (-not $lockLive -or $lockDead))) { [pscustomobject]@{ P = $_; Id = $id } }
   })
   $msgs = @()
   if ($DryRun) { Remove-CimSession $s; return @($orphans | ForEach-Object { "would close $($_.P.Name) pid $($_.P.ProcessId) of run $($_.Id)" }) + $(if ($lockDead) { "would release the lock of dead run $lockRun" } else { "lock: $(if ($lockLive) { "live, $($lock.owner)" } else { 'none or expired' })" }) }
   foreach ($o in $orphans) { Invoke-CimMethod -CimSession $s -InputObject $o.P -MethodName Terminate | Out-Null; $msgs += "closed orphan $($o.P.Name) pid $($o.P.ProcessId) of run $($o.Id)" }
   foreach ($id in @($orphans.Id | Select-Object -Unique)) {
      foreach ($root in $Roots) {
         foreach ($j in @(Get-ChildItem -LiteralPath (Join-Path ($root -replace '^C:', 'Z:') $id) -Recurse -Depth 2 -Directory -Attributes ReparsePoint -ErrorAction SilentlyContinue)) {
            $cab = $j.FullName -replace '^Z:', 'C:'
            Invoke-CimMethod -CimSession $s -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "cmd /c rmdir `"$cab`"" } | Out-Null
            $msgs += "removed orphan junction $cab"
         }
      }
   }
   if ($lockDead) {
      Start-Sleep 2
      $now = Get-Content $LockFile -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json
      if ($now -and $now.owner -eq $lock.owner) { Remove-Item $LockFile; $msgs += "released the lock of dead run $lockRun" }
   }
   Remove-CimSession $s
   $msgs
}
# For Play-Test -On auto: is the cabinet free right now (no unexpired lock, no VPX running)? Heals orphans first. Never throws.
function Test-CabFree([string]$Cabinet = 'virtualpin', [string]$LockFile = 'Z:\Dumps\cabinet-lock.json') {
   try {
      Repair-CabOrphans -Cabinet $Cabinet -LockFile $LockFile | ForEach-Object { "cabinet: $_" } | Write-Host
      if (Test-Path $LockFile) { if ([datetime](Get-Content $LockFile -Raw | ConvertFrom-Json).until -gt (Get-Date)) { return $false } }
      $s = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
      $n = @(Get-CimInstance -CimSession $s Win32_Process -Filter "Name LIKE 'VPinball%'").Count
      Remove-CimSession $s
      $n -eq 0
   } catch { $false }
}
function Get-CabVpx { @(Get-CimInstance -CimSession $script:Cab.Cim Win32_Process -Filter "Name LIKE 'VPinball%'") }
function Test-CabMine($p) { $p.CommandLine -and $p.CommandLine.Contains($script:Cab.CabDir) }
function Wait-CabPath([string]$Path, [bool]$Exists, [int]$Sec = 15) {
   for ($i = 0; $i -lt $Sec * 2; $i++) { if ((Test-Path -LiteralPath $Path) -eq $Exists) { return $true }; Start-Sleep -Milliseconds 500 }
   $false
}

function Start-CabRuns {
   param(
      [int[]]$Indices, [int]$Shards, [string]$RunRoot, [IO.FileInfo]$Vpx, [string]$BaseIni, [int]$Seconds, [int]$Fps,
      [string]$Rom, [string]$PinMameBase, [string]$Label, [string]$Items, [string]$Vpw = '',
      [string]$Cabinet = 'virtualpin',
      [string]$Exe = 'C:\Visual Pinball\VPinballX_BGFX64_BH.exe',                                        # cabinet-local
      [string]$CabTables = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',    # cabinet-local
      [string]$PresentMon = 'C:\Tools\PresentMon\PresentMon.exe',                                       # cabinet-local
      [string]$CabPref = 'C:\Users\Owner\AppData\Roaming\VPinballX\10.9',                               # cabinet-local: Gary's pref folder
      [string]$Root = 'C:\Visual Pinball\Spike2\builder-tests',   # cabinet-local; Gary, 2026-12-21: inside the launchers' folder (not OneDrive-synced: the only sync root is D:\OneDrive)
      [string]$LiveIni = 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\VPinballX.ini'                  # read only: its input device list
   )
   $skills = Split-Path (Split-Path $PSScriptRoot)
   $id = ($Label -replace '[^\w.-]+', '-') + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
   $script:Cab = [pscustomobject]@{
      Cim = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
      Lock = Join-Path $skills 'vpx-table-author\shared\scripts\Cabinet-Lock.ps1'
      Cabinet = $Cabinet; Id = $id; Owner = "vpx-table-builder:$id"   # unique per run: two builder sessions never release each other's lock
      Dir = (Join-Path ($Root -replace '^C:', 'Z:') $id); CabDir = "$Root\$id"
      LiveNv = "\\$Cabinet\" + ($CabTables -replace '^([A-Za-z]):', '$1$') + "\pinmame\nvram\$Rom.nv"
      NvHash = $null; NvBackup = $null
      Runs = @(); Seconds = $Seconds; PresentMon = $PresentMon; PmPid = $null; PmStart = $null; PmSeconds = [Math]::Max(30, $Seconds - 60)
      Locked = $false; Stopped = $false; Aborted = $null; Report = [Collections.Generic.List[string]]::new(); LastLaunch = $null
   }
   $c = $script:Cab
   Repair-CabOrphans -Cabinet $Cabinet | ForEach-Object { $c.Report.Add($_) }
   & $c.Lock -Acquire -Owner $c.Owner -Purpose "play test $Label x$($Indices.Count)" -Minutes ([Math]::Ceiling(($Seconds + 120 + 5 * $Indices.Count) / 60) + 5)
   $c.Locked = $true
   try {
      if (Test-Path -LiteralPath $c.Dir) { throw "exists (new folders only): $($c.Dir)" }
      New-Item -ItemType Directory $c.Dir | Out-Null
      @{ server = $env:COMPUTERNAME; pid = $PID; start = (Get-Process -Id $PID).StartTime.Ticks; owner = $c.Owner } | ConvertTo-Json |
         Set-Content -LiteralPath (Join-Path $c.Dir 'owner.json') -Encoding utf8
      # the caption window, for the cabinet's Windows PowerShell 5.1: UTF-8 with BOM (its text has a "·")
      [IO.File]::WriteAllText((Join-Path $c.Dir 'Show-TestCaption.ps1'), (Get-Content (Join-Path $PSScriptRoot 'Show-TestCaption.ps1') -Raw), [Text.UTF8Encoding]::new($true))
      if ($Items -and (Test-Path -LiteralPath $Items)) { Copy-Item -LiteralPath $Items -Destination (Join-Path $c.Dir 'test-items.json') }
      # live NVRAM: back up and hash before anything starts
      if (Test-Path -LiteralPath $c.LiveNv) {
         $c.NvBackup = Join-Path $c.Dir "live-nvram-backup-$Rom.nv"
         Copy-Item -LiteralPath $c.LiveNv -Destination $c.NvBackup
         $c.NvHash = (Get-FileHash -LiteralPath $c.LiveNv).Hash
         if ((Get-FileHash -LiteralPath $c.NvBackup).Hash -ne $c.NvHash) { throw 'NVRAM backup hash mismatch' }
         $c.Report.Add("live NVRAM $Rom.nv backed up (sha256 $($c.NvHash.Substring(0, 12)))")
      } else { $c.Report.Add("live NVRAM $Rom.nv not present on the cabinet: nothing to back up") }
      $liveDevices = @(Select-String -LiteralPath $LiveIni -Pattern '^Device\.([^.]+)\.Type\s*=' | ForEach-Object { $_.Matches[0].Groups[1].Value })
      $c.Report.Add("input devices marked known: $($liveDevices -join ', ')")
      $sidecars = @(Get-ChildItem -LiteralPath $Vpx.DirectoryName -File | Where-Object { $_.BaseName -eq $Vpx.BaseName -and $_.Extension -in '.ini', '.nix' })
      $j = 0
      foreach ($k in $Indices) {
         $rd = Join-Path $c.Dir "run$k"; $crd = "$($c.CabDir)\run$k"
         New-Item -ItemType Directory (Join-Path $rd 'pref'), (Join-Path $rd 'pinmame\nvram'), (Join-Path $rd 'pinmame\cfg') | Out-Null
         foreach ($f in @($Vpx) + $sidecars) {
            $d = Join-Path $rd $f.Name
            Copy-Item -LiteralPath $f.FullName -Destination $d
            if ((Get-FileHash -LiteralPath $d).Hash -ne (Get-FileHash -LiteralPath $f.FullName).Hash) { throw "hash mismatch after copy: $d" }
         }
         Copy-Item (Join-Path $PinMameBase 'nvram\*') (Join-Path $rd 'pinmame\nvram')
         if (Test-Path (Join-Path $PinMameBase 'cfg\*')) { Copy-Item (Join-Path $PinMameBase 'cfg\*') (Join-Path $rd 'pinmame\cfg') }
         # junctions, made on the cabinet and removed at the end: the ROM set (~8 GB), and the plugins + scripts of Gary's
         # own pref folder (VPMU is installed there, not beside the exe: a run with its own -PrefPath can't load it otherwise)
         $links = [ordered]@{ 'pinmame\roms' = "$CabTables\pinmame\roms"; 'pref\plugins' = "$CabPref\plugins"; 'pref\scripts' = "$CabPref\scripts" }
         foreach ($l in $links.Keys) {
            $null = Invoke-CabCmd "cmd /c mklink /J `"$crd\$l`" `"$($links[$l])`""
            if (-not (Wait-CabPath (Join-Path $rd $l) $true)) { throw "junction $l not created in $rd" }
         }
         # settings: the SERVER test ini plus: own VPMU folder, frame cap, small windows side by side, sound off (Gary's
         # room), V-Sync off (with it on, a cap below the 144 Hz display is ignored: player.cpp:351 never divides 144 for 60),
         # and every output plugin off (DOF would fire the cabinet's real contactors and shaker; PinUP events
         # would reach Popper)
         $txt = $BaseIni -replace '(?m)^PinMAMEPath = .*$', "PinMAMEPath = $crd\pinmame\" `
                         -replace '(?m)^MaxFramerate = .*$', "MaxFramerate = $Fps" `
                         -replace '(?m)^PlayfieldWndX = .*$', "PlayfieldWndX = $(20 + 380 * $j)" `
                         -replace '(?m)^PlayfieldWndY = .*$', 'PlayfieldWndY = 40' `
                         -replace '(?m)^PlayfieldWidth = .*$', 'PlayfieldWidth = 360' `
                         -replace '(?m)^PlayfieldHeight = .*$', 'PlayfieldHeight = 640' `
                         -replace '(?m)^ScoreViewWndX = .*$', "ScoreViewWndX = $(20 + 380 * $j)" `
                         -replace '(?m)^ScoreViewWndY = .*$', 'ScoreViewWndY = 700' `
                         -replace '(?m)^ScoreViewWidth = .*$', 'ScoreViewWidth = 340' `
                         -replace '(?m)^ScoreViewHeight = .*$', 'ScoreViewHeight = 192' `
                         -replace '(?m)^SoundVolume = .*$', 'SoundVolume = 0' `
                         -replace '(?m)^MusicVolume = .*$', 'MusicVolume = 0' `
                         -replace '(?m)^SyncMode = .*$', 'SyncMode = 0'
         $off = 'DOF', 'PinUpEvents', 'PUP', 'B2S', 'B2SLegacy', 'DMDUtil', 'RemoteControl', 'AltSound', 'Serum', 'VNI', 'FlexDMD', 'WMP', 'PinMAME'
         $sec = ''; $seen = @{}
         $lines = foreach ($l in ($txt -split "`r?`n")) {
            if ($l -match '^\[Plugin\.(\w+)\]') { $sec = $Matches[1]; $seen[$sec] = 1 } elseif ($l -match '^\[') { $sec = '' }
            if ($sec -in $off -and $l -match '^Enable\s*=') { 'Enable = 0' } else { $l }
         }
         foreach ($p in $off) { if (-not $seen[$p]) { $lines += "[Plugin.$p]", 'Enable = 0', '' } }
         # input devices: VPX offers "Apply Device Layout" for every device it doesn't know, and that page pauses play the
         # moment a ball moves (shakedown 2026-12-21: paused at 16.7 s, the Pinscape and DragonRise encoders). Mark every
         # device of Gary's ini as known; a test copy needs no mapping for them
         $ids = @($liveDevices) + 'Key', 'Mouse' | Select-Object -Unique
         $lines = @($lines | Where-Object { $_ -notmatch '^Device\.[^.]+\.NoAutoLayout\s*=' })
         $at = [array]::IndexOf($lines, '[Input]')
         $add = @($ids | ForEach-Object { "Device.$_.NoAutoLayout = 1" })
         if ($at -lt 0) { $lines += '[Input]'; $lines += $add } else { $lines = $lines[0..$at] + $add + $lines[($at + 1)..($lines.Count - 1)] }
         Set-Content -LiteralPath (Join-Path $rd 'test.ini') -Value $lines -Encoding utf8
         # cabinet-side launcher: starts VPX in Gary's session and closes it by itself at -Seconds+60
         $q = { param($s) "'" + ($s -replace "'", "''") + "'" }
         $vpxArgs = "-PrefPath `"$crd\pref`" -Ini `"$crd\test.ini`" -Play `"$crd\$($Vpx.Name)`""
         $capArgs = "-NoProfile -STA -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$($c.CabDir)\Show-TestCaption.ps1`" -Log `"$crd\pref\vpinball.log`" -Items `"$($c.CabDir)\test-items.json`" -Run $k -Runs $Shards -Seconds $Seconds -X $(20 + 380 * $j) -Y 900 -Width 360"
         @(
            "`$env:AT_SHARD = '$k'; `$env:AT_SHARDS = '$Shards'; `$env:AT_VPW = '$Vpw'; `$env:AT_SUITE = '$(if ($Suite) { '1' })'"
            "Set-Location (Split-Path $(& $q $Exe))"
            "`$env:AT_SCENARIO = $(& $q "$env:AT_SCENARIO")"
            "`$p = Start-Process -FilePath $(& $q $Exe) -ArgumentList $(& $q $vpxArgs) -PassThru"
            "`"started pid `$(`$p.Id) `$(Get-Date -Format s)`" | Set-Content $(& $q "$crd\launcher.log")"
            # the caption window beside this copy (Gary: he couldn't tell what the cabinet copies were doing), same session
            "`$cp = Start-Process -FilePath powershell.exe -ArgumentList $(& $q $capArgs) -PassThru"
            "`"caption pid `$(`$cp.Id)`" | Add-Content $(& $q "$crd\launcher.log")"
            "if (-not `$p.WaitForExit($(($Seconds + 60) * 1000))) { Stop-Process -Id `$p.Id -Force; `"watchdog closed it `$(Get-Date -Format s)`" | Add-Content $(& $q "$crd\launcher.log") }"
            "Stop-Process -Id `$cp.Id -Force -ErrorAction SilentlyContinue"
         ) | Set-Content -LiteralPath (Join-Path $rd 'launch.ps1') -Encoding utf8
         "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$crd\launch.ps1`"`r`n" |
            Set-Content -LiteralPath (Join-Path $rd 'launch.cmd') -Encoding ascii -NoNewline
         $c.Runs += [pscustomobject]@{ K = $k; Dir = $rd; CabDir = $crd; Log = Join-Path $rd 'pref\vpinball.log'; Pid = $null; Start = $null; Closed = $false }
         $j++
      }
      & $c.Lock -Assert -Owner $c.Owner | Out-Null   # no VPX running, lock is ours
      foreach ($r in $c.Runs) {
         $foreign = @(Get-CabVpx | Where-Object { -not (Test-CabMine $_) })
         if ($foreign.Count) { throw "a VPX not started by this test is running (pid $($foreign[0].ProcessId)): Gary is playing" }
         $task = "ClaudePlayTest$($r.K)"
         schtasks /create /s $c.Cabinet /tn $task /tr "`"$($r.CabDir)\launch.cmd`"" /sc once /st 23:59 /ru Owner /it /f | Out-Null
         if ($LASTEXITCODE) { throw "schtasks /create $task failed ($LASTEXITCODE)" }
         schtasks /run /s $c.Cabinet /tn $task | Out-Null
         $rc = $LASTEXITCODE
         schtasks /delete /s $c.Cabinet /tn $task /f | Out-Null
         if ($rc) { throw "schtasks /run $task failed ($rc)" }
         for ($i = 0; $i -lt 30 -and -not $r.Pid; $i++) {
            Start-Sleep 1
            $m = @(Get-CabVpx | Where-Object { $_.CommandLine -and $_.CommandLine.Contains("$($r.CabDir)\") })
            if ($m.Count) { $r.Pid = $m[0].ProcessId; $r.Start = Get-Date }
         }
         if (-not $r.Pid) { throw "run$($r.K) did not start on the cabinet within 30 s (see $($r.Dir)\launcher.log)" }
         $c.Report.Add("run$($r.K): cabinet pid $($r.Pid)")
         $c.LastLaunch = Get-Date
         Start-Sleep 3
      }
   } catch { Stop-CabRuns; throw }
}

# One check, called about every 2 s by Play-Test's loop. Returns $true while any test copy still runs.
function Watch-CabRuns {
   $c = $script:Cab
   if (-not $c -or $c.Stopped) { return $false }
   $all = Get-CabVpx
   $foreign = @($all | Where-Object { -not (Test-CabMine $_) })
   if ($foreign.Count) {
      $c.Aborted = "a VPX not started by this test appeared on the cabinet ($($foreign[0].Name), pid $($foreign[0].ProcessId)): Gary started a table. Test copies closed, lock released."
      Stop-CabRuns
      return $false
   }
   $now = Get-Date
   foreach ($r in $c.Runs) {
      if (-not $r.Closed -and ($now - $r.Start).TotalSeconds -ge $c.Seconds) {
         Get-CimInstance -CimSession $c.Cim Win32_Process -Filter "ProcessId = $($r.Pid)" | Where-Object { Test-CabMine $_ } |
            ForEach-Object { Invoke-CimMethod -CimSession $c.Cim -InputObject $_ -MethodName Terminate | Out-Null }
         $r.Closed = $true
      }
   }
   # PresentMon: after the last copy has loaded (VPMU boots in ~30 s), for the rest of the run
   if (-not $c.PmPid -and $c.LastLaunch -and ($now - $c.LastLaunch).TotalSeconds -ge 40) {
      $c.PmSeconds = [Math]::Max(20, [int]($c.Seconds - 40 - 3 * $c.Runs.Count - 10))
      $first = $all | Where-Object { Test-CabMine $_ } | Select-Object -First 1
      if ($first) {
         $c.PmPid = Invoke-CabCmd "$($c.PresentMon) --process_name $($first.Name) --timed $($c.PmSeconds) --terminate_after_timed --no_console_stats --stop_existing_session --output_file `"$($c.CabDir)\presentmon.csv`""
         $c.PmStart = $now
      }
   }
   [bool]@($all | Where-Object { Test-CabMine $_ }).Count
}

function Get-CabLoad {
   $c = $script:Cab
   $cpu = [int](Get-CimInstance -CimSession $c.Cim Win32_Processor | Measure-Object LoadPercentage -Average).Average
   $g = (Get-CimInstance -CimSession $c.Cim Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object Name -match 'engtype_3D' | Measure-Object UtilizationPercentage -Sum).Sum
   '{0},{1}' -f $cpu, [Math]::Min(100, [int]$g)
}

# Close every test copy, stop PresentMon, remove the roms junctions, check the live NVRAM, release the lock. Safe to call twice.
function Stop-CabRuns {
   $c = $script:Cab
   if (-not $c -or $c.Stopped) { return }
   $c.Stopped = $true
   $errs = @()
   try {
      for ($i = 0; $i -lt 3; $i++) {
         $mine = @(Get-CabVpx | Where-Object { Test-CabMine $_ })
         if (-not $mine.Count) { break }
         $mine | ForEach-Object { Invoke-CimMethod -CimSession $c.Cim -InputObject $_ -MethodName Terminate | Out-Null }
         Start-Sleep 2
      }
      # captions and launchers of this run (powershell.exe with this run's folder on its command line), by PID
      Get-CimInstance -CimSession $c.Cim Win32_Process -Filter "Name = 'powershell.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($c.CabDir) } |
         ForEach-Object { Invoke-CimMethod -CimSession $c.Cim -InputObject $_ -MethodName Terminate | Out-Null }
      $left = @(Get-CabVpx | Where-Object { Test-CabMine $_ })
      if ($left.Count) { $errs += "test copies still running after 3 tries: pids $($left.ProcessId -join ', ')" } else { $c.Report.Add('all test copies closed') }
   } catch { $errs += "closing copies: $_" }
   try {
      if ($c.PmPid) {
         Get-CimInstance -CimSession $c.Cim Win32_Process -Filter "ProcessId = $($c.PmPid)" | Where-Object Name -match 'PresentMon' |
            ForEach-Object { Invoke-CimMethod -CimSession $c.Cim -InputObject $_ -MethodName Terminate | Out-Null }
      }
   } catch { $errs += "PresentMon: $_" }
   foreach ($r in $c.Runs) {
      foreach ($l in 'pinmame\roms', 'pref\plugins', 'pref\scripts') {
         try {
            $j = Join-Path $r.Dir $l
            if (Test-Path -LiteralPath $j) {
               $null = Invoke-CabCmd "cmd /c rmdir `"$($r.CabDir)\$l`""   # rmdir on a junction removes only the link
               if (-not (Wait-CabPath $j $false)) { $null = Invoke-CabCmd "cmd /c rmdir `"$($r.CabDir)\$l`""; if (-not (Wait-CabPath $j $false 30)) { $errs += "junction still there: $j" } }   # a closing VPX can hold it a few seconds (abort test 2026-12-21)
            }
         } catch { $errs += "junction run$($r.K) ${l}: $_" }
      }
   }
   try {
      if ($c.NvHash) {
         $h = (Get-FileHash -LiteralPath $c.LiveNv).Hash
         if ($h -eq $c.NvHash) { $c.Report.Add('live NVRAM unchanged (hash match)') }
         elseif (@(Get-CabVpx | Where-Object { -not (Test-CabMine $_) }).Count) { $c.Report.Add("live NVRAM changed while Gary's VPX runs: left alone (backup $($c.NvBackup))") }
         else {
            # atomic: copy beside the live file, then one rename over it (an interrupted restore leaves the live file whole)
            $tmp = "$($c.LiveNv).restore-$($c.Id)"
            Copy-Item -LiteralPath $c.NvBackup -Destination $tmp
            Move-Item -LiteralPath $tmp -Destination $c.LiveNv -Force
            if ((Get-FileHash -LiteralPath $c.LiveNv).Hash -ne $c.NvHash) { $errs += 'NVRAM restore hash mismatch' } else { $c.Report.Add('live NVRAM had changed: restored from backup (hash match)') }
         }
      }
   } catch { $errs += "NVRAM check: $_" }
   try { if ($c.Locked) { & $c.Lock -Release -Owner $c.Owner | Out-Null; $c.Locked = $false; $c.Report.Add('cabinet lock released') } } catch { $errs += "lock release: $_" }
   foreach ($e in $errs) { $c.Report.Add("ERROR: $e") }
}

# Frame rate per copy from the cabinet's PresentMon CSV: the busiest swap chain of each process is its playfield.
function Get-CabFps {
   $c = $script:Cab
   $csv = Join-Path $c.Dir 'presentmon.csv'
   if (-not (Test-Path -LiteralPath $csv)) { return 'cabinet fps: no PresentMon data (run too short, or it did not start)' }
   $rows = Import-Csv -LiteralPath $csv
   $col = if ($rows -and $rows[0].PSObject.Properties['MsBetweenAppStart']) { 'MsBetweenAppStart' } else { 'MsBetweenPresents' }
   foreach ($g in ($rows | Group-Object ProcessID)) {
      $run = $c.Runs | Where-Object Pid -eq ([int]$g.Name)
      $pf = ($g.Group | Group-Object SwapChainAddress | Sort-Object Count -Descending)[0].Group
      $ft = @($pf | Where-Object { $_.$col -ne 'NA' } | ForEach-Object { [double]$_.$col } | Sort-Object)

      $p99 = if ($ft.Count) { $ft[[Math]::Min($ft.Count - 1, [int]($ft.Count * 0.99))] } else { [double]::NaN }
      # (PresentMon's MsGPUBusy read ~1% where the GPU counter read 21% on the D3D12 copies: not used)
      '{0}: {1:N1} fps over {2} s (1% of frames slower than {3:N1} fps)' -f $(if ($run) { "run$($run.K)" } else { "pid $($g.Name)" }), ($pf.Count / $c.PmSeconds), $c.PmSeconds, (1000 / $p99)
   }
}
