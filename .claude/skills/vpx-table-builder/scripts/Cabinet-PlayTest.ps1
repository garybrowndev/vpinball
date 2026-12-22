# Cabinet copies for Play-Test.ps1 (dot-sourced by it; not run on its own).
# Gary's OK (2026-12-21): the cabinet is a test machine whenever he isn't playing, several copies at once.
# Up to 3 copies there, from any number of play tests (sessions) at once. Each copy claims a cabinet slot (Test-Slots.ps1:
# claims, tickets, the shared lock); the slot places its windows. A run closes, cleans up and checks only its own copies.
# Safety, all enforced here and none optional:
# - The cabinet lock, held by all play tests together: the first copy in takes it, the last one out releases it. Nobody joins
#   while someone else holds it, while an install has asked for it, or while Gary plays.
# - Everything goes into a NEW folder <Root>\<id>\ (C:\Visual Pinball\Spike2\builder-tests\, throws if it exists); never the live Tables folder.
#   Each copy has its own table copy, pref folder, ini and VPMU folder (PinMAMEPath), so the live NVRAM is not used.
#   The live <rom>.nv is still backed up and hash-checked: one backup for all play tests that overlap, taken when the first
#   came in. It is restored only if the file changed while nothing but test copies ran (Test-CabNvram).
# - A VPX process whose command line is not inside a builder-tests folder = Gary started a table: every run closes its own
#   copies at once and gives its slots back; his process is never touched. A copy of another play test is not Gary.
# - Every copy is possibly modal: SERVER closes it at -Seconds, and the cabinet-side launcher closes it at -Seconds+60
#   by itself (so a SERVER that dies mid-run still leaves nothing running).
# Launch: one-shot scheduled task in Gary's session (/it), as smoke-tables.ps1 and pm-audit.ps1 do. PAExec (debug-vpx) is
# not on SERVER; a process started through CIM has no desktop. Process queries: DCOM CIM only (lessons 40: WinRM fails).
# Frame rate: the cabinet's PresentMon (C:\Tools\PresentMon), one recording per copy (its own trace session and PID, so two
# recordings never stop each other); VPX logs no frame rate of its own.

. (Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'vpx-table-author\shared\scripts\Test-Slots.ps1')
$script:Cab = $null       # this run on the cabinet: made with its first copy there
$script:CabCim = $null
$script:CabRoots = 'C:\Dumps\builder-tests', 'C:\Visual Pinball\Spike2\builder-tests'
$script:CabNextHeal = Get-Date; $script:CabDownSince = $null; $script:CabNextLook = Get-Date

function Connect-Cab([string]$Cabinet = 'virtualpin') {
   if (-not $script:CabCim) { $script:CabCim = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom) -ErrorAction Stop }
   $script:CabCim
}
function Invoke-CabCmd([string]$Line) {
   # session 0, no desktop: fine for mklink, rmdir, PresentMon
   $r = Invoke-CimMethod -CimSession (Connect-Cab) -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $Line }
   if ($r.ReturnValue -ne 0) { throw "cabinet process create failed ($($r.ReturnValue)): $Line" }
   $r.ProcessId
}
function Get-CabVpx {
   # throws when the cabinet can't be asked: "no VPX" is only ever an answer, never a failed check (lesson 40)
   # A VPX that is closing has no command line any more, and "no command line" is not "Gary's": 2026-12-21, three times a test copy
   # that was just closing was read as Gary's table and another run closed its own copies for it. So: look again for up to
   # 5 s; one still blank after that is left out, unless Gary's own log was written in the last 2 minutes (then it may be his)
   for ($try = 1; ; $try++) {
      try {
         for ($look = 1; ; $look++) {
            $p = @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -Filter "Name LIKE 'VPinball%'" -Property Handle, Name, ProcessId, CommandLine -ErrorAction Stop)
            if (-not @($p | Where-Object { -not $_.CommandLine }).Count) { return $p }
            if ($look -ge 6) { break }
            Start-Sleep 1
         }
         if (([datetime]::UtcNow.Ticks - (Get-CabGaryLog)) -lt 2 * [TimeSpan]::TicksPerMinute) { return $p }
         return @($p | Where-Object { $_.CommandLine })
      }
      catch { if ($try -ge 3) { throw }; $script:CabCim = $null; Start-Sleep 1 }   # a dropped connection: connect again
   }
}
function Test-CabTest($p) { foreach ($r in $script:CabRoots) { if ("$($p.CommandLine)".IndexOf("$r\", [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $true } }; $false }   # a play test's copy, whoever's
function Test-CabMine($p) { [bool]($script:Cab -and $p.CommandLine -and $p.CommandLine.Contains("$($script:Cab.CabDir)\")) }
function Close-CabProcess($p) { try { Invoke-CimMethod -CimSession (Connect-Cab) -InputObject $p -MethodName Terminate -ErrorAction Stop | Out-Null } catch { } }   # already gone; the caller looks again
function Wait-CabPath([string]$Path, [bool]$Exists, [int]$Sec = 15) {
   for ($i = 0; $i -lt $Sec * 2; $i++) { if ((Test-Path -LiteralPath $Path) -eq $Exists) { return $true }; Start-Sleep -Milliseconds 500 }
   $false
}
function Remove-CabJunction([string]$Path) {
   # rmdir on a junction removes only the link. A closing VPX can hold it a few seconds (abort test 2026-12-21)
   foreach ($sec in 15, 30) {
      if (-not (Test-Path -LiteralPath $Path)) { return $true }
      $null = Invoke-CabCmd "cmd /c rmdir `"$($Path -replace '^Z:', 'C:')`""
      if (Wait-CabPath $Path $false $sec) { return $true }
   }
   $false
}
function Stop-CabPresentMon([string]$Session, [string]$Exe = 'C:\Tools\PresentMon\PresentMon.exe') {
   # by its trace session: a killed PresentMon would leave the session recording until the next reboot
   $null = Invoke-CabCmd "$Exe --session_name `"$Session`" --terminate_existing_session"
}
function Clear-CabPresentMon {
   # A PresentMon killed by a script from before the named sessions leaves its default session ("PresentMon") recording with
   # nobody reading it, and every other session then loses its events and writes no file (2026-12-21: cs5, cs6). Stop it,
   # unless a PresentMon is really using it
   $p = @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -Filter "Name = 'PresentMon.exe'" -ErrorAction Stop | Where-Object { $_.CommandLine -notmatch '--session_name' })
   if (-not $p.Count) { Stop-CabPresentMon 'PresentMon'; Start-Sleep 1 }
}

# Self-healing (2026-12-21: a Play-Test stopped mid-run left 3 cabinet copies running and the lock held). Every run writes
# owner.json (SERVER name, Play-Test PID + start time) into its folder. A test process on the cabinet (VPX, launcher,
# caption or PresentMon, found by its command line pointing into a builder-tests folder) is an orphan when its run's
# Play-Test is gone; for a run from before owner.json, when no live lock covers it. Orphans are closed, their junctions
# removed, then the dead run's slot claims; the shared lock goes only when no live run holds a claim. Gary's VPX never
# matches (its command line is outside these folders).
function Repair-CabOrphans([string]$Cabinet = 'virtualpin', [string[]]$Roots = $script:CabRoots, [switch]$DryRun) {
   $s = Connect-Cab $Cabinet
   $alive = @{}
   $testAlive = {
      param($id)
      if ($alive.ContainsKey($id)) { return $alive[$id] }
      $own = $null
      foreach ($root in $Roots) { $p = Join-Path ($root -replace '^C:', 'Z:') "$id\owner.json"; if (Test-Path -LiteralPath $p) { $own = Get-Content -LiteralPath $p -Raw | ConvertFrom-Json } }
      $v = if (-not $own) { $null }   # a run from before owner.json: unknown
           elseif ($own.server -ne $env:COMPUTERNAME) { $true }   # another machine's run: can't tell, leave it
           else { Test-SlotProcess $own }
      $alive[$id] = $v; $v
   }
   $lock = Get-CabLock
   $lockLive = $lock -and $lock.Live
   $lockRun = if ($lockLive -and -not $lock.Shared -and $lock.owner -match '^vpx-table-builder:(.+)$') { $Matches[1] }   # a run of a script from before the shared lock
   $lockDead = $lockRun -and ((& $testAlive $lockRun) -eq $false)
   $stale = @(Get-SlotClaims 'cab' | Where-Object { -not $_.Live })
   $rx = '(?i)(' + (($Roots | ForEach-Object { [regex]::Escape($_) }) -join '|') + ')\\([^\\"]+)\\'
   $find = {
      @(Get-CimInstance -CimSession $s Win32_Process -ErrorAction Stop | Where-Object { $_.CommandLine -and $_.CommandLine -match $rx } | ForEach-Object {
         $id = [regex]::Match($_.CommandLine, $rx).Groups[2].Value
         $a = & $testAlive $id
         if ($a -eq $false -or ($null -eq $a -and (-not $lockLive -or $lockDead))) { [pscustomobject]@{ P = $_; Id = $id } }
      })
   }
   $orphans = & $find
   if ($DryRun) {
      $orphans | ForEach-Object { "would close $($_.P.Name) pid $($_.P.ProcessId) of run $($_.Id)" }
      $stale | ForEach-Object { "would free cabinet slot $($_.Slot) of dead run $($_.Claim.id)" }
      if ($lockDead) { "would release the lock of dead run $lockRun" } else { "lock: $(if ($lockLive) { "live, $($lock.owner)" } else { 'none or expired' })" }
      return
   }
   foreach ($o in $orphans) {
      if ($o.P.Name -match '^PresentMon' -and $o.P.CommandLine -match '--session_name "?([^" ]+)') { Stop-CabPresentMon $Matches[1] } else { Close-CabProcess $o.P }
      "closed orphan $($o.P.Name) pid $($o.P.ProcessId) of run $($o.Id)"
   }
   $left = @()
   foreach ($id in @(@($orphans.Id) + @($stale | ForEach-Object { $_.Claim.id }) | Where-Object { $_ } | Select-Object -Unique)) {
      foreach ($root in $Roots) {
         foreach ($j in @(Get-ChildItem -LiteralPath (Join-Path ($root -replace '^C:', 'Z:') $id) -Recurse -Depth 2 -Directory -Attributes ReparsePoint -ErrorAction SilentlyContinue)) {
            if (Remove-CabJunction $j.FullName) { "removed orphan junction $($j.FullName -replace '^Z:', 'C:')" } else { "ERROR: junction still there: $($j.FullName)"; $left += $id }
         }
      }
   }
   if ($stale) {
      $left += @((& $find) | ForEach-Object Id)   # closed for good? if not, the slot stays busy until the next try
      Invoke-SlotLocked {
         foreach ($c in @(Get-SlotClaims 'cab' | Where-Object { -not $_.Live -and $_.Claim.id -notin $left })) { Remove-Item -LiteralPath $c.Path; "freed cabinet slot $($c.Slot) of dead run $($c.Claim.id)" }
      }
   }
   if ($lock -and $lock.Shared -and (Clear-CabLock) -eq 'released') { 'released the play tests'' lock: no live run holds a slot' }
   if ($lockDead) {
      Start-Sleep 2
      Invoke-SlotLocked { $now = Get-CabLock; if ($now -and $now.owner -eq $lock.owner) { Remove-Item -LiteralPath $script:SlotCfg.LockFile; "released the lock of dead run $lockRun" } }
   }
}

# One try for a cabinet slot (Play-Test calls it every 5 s while it is first in line for the cabinet): Slot >= 0, or Why not. Cheapest checks first: lock, request
# and line from the files, then who runs VPX there, then the claim under the mutex. Never throws; Down = no answer for 5 min.
function Request-CabSlot([long]$Ticket, [string]$Run, [int]$K, [string]$Label, [int]$Cap, [int]$Seconds) {
   $no = { param($w) [pscustomobject]@{ Slot = -1; Why = "cabinet: $w"; Down = [bool]($script:CabDownSince -and ((Get-Date) - $script:CabDownSince).TotalMinutes -ge 5) } }
   if ((Get-Date) -lt $script:CabNextLook) { return & $no 'can''t be reached' }
   try {
      if ((Get-Date) -ge $script:CabNextHeal -or @(Get-SlotClaims 'cab' | Where-Object { -not $_.Live }).Count) {   # a dead run's copies, slots and lock never clear by waiting
         $script:CabNextHeal = (Get-Date).AddMinutes(3)
         Repair-CabOrphans | ForEach-Object { Write-Host "cabinet: $_" }
      }
      if (-not $script:CabId) { $script:CabId = ($Label -replace '[^\w.-]+', '-') + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss') }
      $try = @{ Ticket = $Ticket; Data = @{ run = $Run; id = $script:CabId; k = $K }; Cap = $Cap; Minutes = [Math]::Ceiling(($Seconds + 180) / 60) + 5 }
      $r = Enter-CabSlot @try -Peek
      if ($r.Why) { $script:CabDownSince = $null; return $r }
      $vpx = @(Get-CabVpx)
      $script:CabDownSince = $null
      if (@($vpx | Where-Object { -not (Test-CabTest $_) }).Count) { return & $no 'Gary is playing' }
      $claimed = @(Get-SlotClaims 'cab' | ForEach-Object { '\\' + [regex]::Escape($_.Claim.id) + "\\run$($_.Claim.k)(-\d+)?\\" })
      $other = @($vpx | Where-Object { $l = $_.CommandLine; -not @($claimed | Where-Object { $l -match $_ }).Count }).Count
      Enter-CabSlot @try -Other $other
   } catch {
      if (-not $script:CabDownSince) { $script:CabDownSince = Get-Date }
      $script:CabCim = $null; $script:CabNextLook = (Get-Date).AddSeconds(30)   # a machine that is off costs a long timeout per try
      & $no "can't be reached: $_"
   }
}

# --- the live NVRAM. Test copies never use it (own PinMAMEPath), so this only guards against a mistake. All play tests that
# overlap share one baseline, taken when the first came in (cab-session.json, gone with the shared lock): with one per run, a
# run that started after a change would "restore" the changed file over the good one.
function Get-CabGaryLog { [long](Get-Item -LiteralPath 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log' -ErrorAction SilentlyContinue).LastWriteTimeUtc.Ticks }   # every VPX that isn't a test copy writes this one
function Get-CabSessionPath { Join-Path $script:SlotCfg.Dir 'cab-session.json' }
function Save-CabNvram {
   $c = $script:Cab
   Invoke-SlotLocked {
      $s = Read-SlotJson (Get-CabSessionPath)
      if (-not $s) { $s = [pscustomobject]@{ since = (Get-Date).ToString('s'); gary = ''; garyLog = (Get-CabGaryLog); nv = @() } }
      $n = @($s.nv | Where-Object { $_.live -eq $c.LiveNv })[0]
      $name = Split-Path $c.LiveNv -Leaf
      if ($n) { if (-not $c.NvSaid) { $c.Report.Add("live NVRAM ${name}: backup of the play test that came in first (sha256 $($n.hash.Substring(0, 12)))") } }
      elseif (-not (Test-Path -LiteralPath $c.LiveNv)) { if (-not $c.NvSaid) { $c.Report.Add("live NVRAM $name not present on the cabinet: nothing to back up") } }
      else {
         $b = Join-Path $c.Dir "live-nvram-backup-$(Get-Date -Format HHmmss)-$name"
         Copy-Item -LiteralPath $c.LiveNv -Destination $b
         $h = (Get-FileHash -LiteralPath $c.LiveNv).Hash
         if ((Get-FileHash -LiteralPath $b).Hash -ne $h) { throw 'NVRAM backup hash mismatch' }
         $s.nv = @($s.nv) + [pscustomobject]@{ live = $c.LiveNv; hash = $h; backup = $b }
         $c.Report.Add("live NVRAM $name backed up (sha256 $($h.Substring(0, 12)))")
      }
      $c.NvSaid = $true
      Write-SlotJson (Get-CabSessionPath) $s
   }
}
# Restore only what a test copy can have changed: not when Gary played since the baseline (his VPX runs now, a run saw it, or
# his own vpinball.log was written), and not when the lock is no longer the play tests'
function Test-CabNvram {
   $c = $script:Cab
   Invoke-SlotLocked {
      $s = Read-SlotJson (Get-CabSessionPath)
      $n = @($s.nv | Where-Object { $_.live -eq $c.LiveNv })[0]
      if (-not $n) { return }
      if ((Get-FileHash -LiteralPath $c.LiveNv).Hash -eq $n.hash) { $c.Report.Add('live NVRAM unchanged (hash match)'); return }
      $lock = Get-CabLock
      $why = if ($s.gary) { "Gary started a table ($($s.gary))" }
             elseif ([long]$s.garyLog -ne (Get-CabGaryLog)) { 'VPX ran with Gary''s own settings' }
             elseif (@(Get-CabVpx | Where-Object { -not (Test-CabTest $_) }).Count) { 'Gary''s VPX is running' }
             elseif (-not $lock -or -not $lock.Shared) { 'the play tests no longer hold the lock' }
      if ($why) { $c.Report.Add("live NVRAM changed, and ${why}: left alone (backup $($n.backup))"); return }
      # atomic: copy beside the live file, then one rename over it (an interrupted restore leaves the live file whole)
      $tmp = "$($c.LiveNv).restore-$($c.Id)"
      Copy-Item -LiteralPath $n.backup -Destination $tmp
      Move-Item -LiteralPath $tmp -Destination $c.LiveNv -Force
      if ((Get-FileHash -LiteralPath $c.LiveNv).Hash -ne $n.hash) { throw 'NVRAM restore hash mismatch' }
      $c.Report.Add('live NVRAM had changed while only test copies ran: restored from backup (hash match)')
   }
}

# Gary started a table? Then every copy of this run goes at once. $true = he did
function Stop-CabForGary($Procs) {
   $Procs = @($Procs | Where-Object { $_ })   # no VPX at all arrives as $null, and a piped $null counts as one process (live test 2026-12-21: read as Gary)
   $f = @($Procs | Where-Object { -not (Test-CabTest $_) })
   if (-not $f.Count) { return $false }
   $Procs | Where-Object { Test-CabMine $_ } | ForEach-Object { Close-CabProcess $_ }   # first of all
   $c = $script:Cab
   $c.Aborted = "Gary started a table ($($f[0].Name), pid $($f[0].ProcessId)): this run's cabinet copies closed, slots given back"
   $c.Report.Add($c.Aborted)
   try { Invoke-SlotLocked { $s = Read-SlotJson (Get-CabSessionPath); if ($s) { $s.gary = "seen $((Get-Date).ToString('s'))"; Write-SlotJson (Get-CabSessionPath) $s } } } catch { $c.Report.Add("ERROR: marking the NVRAM baseline: $_") }
   Stop-CabRuns
   $true
}

function Start-CabRuns {
   param(
      [int[]]$Indices, [int]$Shards, [string]$RunRoot, [IO.FileInfo]$Vpx, [string]$BaseIni, [int]$Seconds, [int]$Fps,
      [string]$Rom, [string]$PinMameBase, [string]$Label, [string]$Items, [string]$Vpw = '',
      [string]$LampShow = '',                                                                          # not a game: light these lamps and save one off-screen still (Play-Test -LampShow)
      [string]$Cabinet = 'virtualpin',
      [string]$Exe = 'C:\Visual Pinball\VPinballX_BGFX64_BH.exe',                                        # cabinet-local
      [string]$CabTables = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',    # cabinet-local
      [string]$PresentMon = 'C:\Tools\PresentMon\PresentMon.exe',                                       # cabinet-local
      [string]$CabPref = 'C:\Users\Owner\AppData\Roaming\VPinballX\10.9',                               # cabinet-local: Gary's pref folder
      [string]$Root = 'C:\Visual Pinball\Spike2\builder-tests',   # cabinet-local; Gary, 2026-12-21: inside the launchers' folder (not OneDrive-synced: the only sync root is D:\OneDrive)
      [string]$LiveIni = 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\VPinballX.ini',                  # read only: its input device list
      [int[]]$Slots = @(0, 1, 2)                                                                       # the cabinet slot each of -Indices has claimed (Request-CabSlot): places its windows
   )
   if (-not $script:Cab) {   # this run's first copy on the cabinet
      $script:Cab = [pscustomobject]@{
         Cabinet = $Cabinet; Id = $script:CabId
         Dir = (Join-Path ($Root -replace '^C:', 'Z:') $script:CabId); CabDir = "$Root\$($script:CabId)"
         LiveNv = "\\$Cabinet\" + ($CabTables -replace '^([A-Za-z]):', '$1$') + "\pinmame\nvram\$Rom.nv"
         Runs = @(); Seconds = $Seconds; PresentMon = $PresentMon; PmReady = $false; NvSaid = $false
         Ready = $false; Aborted = $null; Report = [Collections.Generic.List[string]]::new()
      }
   }
   $c = $script:Cab
   $mineNow = @()
   try {
      if (-not $c.Ready) {
         if (Test-Path -LiteralPath $c.Dir) { throw "exists (new folders only): $($c.Dir)" }
         New-Item -ItemType Directory $c.Dir | Out-Null
         @{ server = $env:COMPUTERNAME; pid = $PID; start = (Get-Process -Id $PID).StartTime.Ticks; owner = $script:SlotSharedOwner } | ConvertTo-Json |
            Set-Content -LiteralPath (Join-Path $c.Dir 'owner.json') -Encoding utf8
         # the caption window, for the cabinet's Windows PowerShell 5.1: UTF-8 with BOM (its text has a "·")
         [IO.File]::WriteAllText((Join-Path $c.Dir 'Show-TestCaption.ps1'), (Get-Content (Join-Path $PSScriptRoot 'Show-TestCaption.ps1') -Raw), [Text.UTF8Encoding]::new($true))
         if ($env:AT_GRAB) { Copy-Item (Join-Path $PSScriptRoot 'Grab-Windows.ps1') $c.Dir }   # pictures of the copy's windows, every AT_GRAB ms
         if ($Items -and (Test-Path -LiteralPath $Items)) { Copy-Item -LiteralPath $Items -Destination (Join-Path $c.Dir 'test-items.json') }
         $c.Ready = $true
      }
      Save-CabNvram   # before anything starts
      $liveDevices = @(Select-String -LiteralPath $LiveIni -Pattern '^Device\.([^.]+)\.Type\s*=' | ForEach-Object { $_.Matches[0].Groups[1].Value })
      if (-not $c.Runs.Count) { $c.Report.Add("input devices marked known: $($liveDevices -join ', ')") }
      $sidecars = @(Get-ChildItem -LiteralPath $Vpx.DirectoryName -File | Where-Object { $_.BaseName -eq $Vpx.BaseName -and $_.Extension -in '.ini', '.nix' })
      foreach ($k in $Indices) {
         $j = $Slots[[array]::IndexOf($Indices, $k)]   # the slot places this copy's windows: x = 20 + 380 x slot
         $dn = "run$k"; for ($i = 2; Test-Path -LiteralPath (Join-Path $c.Dir $dn); $i++) { $dn = "run$k-$i" }   # a second try gets a new folder
         $rd = Join-Path $c.Dir $dn; $crd = "$($c.CabDir)\$dn"
         $r = [pscustomobject]@{ K = $k; Slot = $j; Dir = $rd; CabDir = $crd; Log = Join-Path $rd 'pref\vpinball.log'; Pid = $null; Start = $null; Killed = $false; Closed = $false
            PmName = "ClaudePlayTest-$($c.Id)-$dn"; PmPid = $null; PmStart = $null }
         $c.Runs += $r; $mineNow += $r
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
         $land = $txt -match '(?m)^ViewCabRotation = (90|270)(\.0*)?\s*$'   # an ini with the cabinet's own rotation wants the cabinet's landscape picture
         if ($LampShow) { $txt = $txt -replace '(?m)^PlayfieldWidth = .*$', "PlayfieldWidth = $($land ? 1920 : 1080)" -replace '(?m)^PlayfieldHeight = .*$', "PlayfieldHeight = $($land ? 1080 : 1920)" }   # the still is drawn at the window's size and then enlarged: 360x640 made its lettering unreadable (l1b pic1)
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
         if ($LampShow) {
            [ordered]@{ version = 1; table = "$crd\$($Vpx.Name)"; mode = 'still'; hide = $true; startupWaitSeconds = 5
               displays = @(@{ id = 'playfield'; width = $($land ? 3840 : 2160); height = $($land ? 2160 : 3840); file = "$crd\lamps_$LampShow.webp" }) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $rd 'capture.json') -Encoding utf8
            $vpxArgs = "-PrefPath `"$crd\pref`" -Ini `"$crd\test.ini`" -CaptureAttract `"$crd\capture.json`""
         }
         $grabArgs = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$($c.CabDir)\Grab-Windows.ps1`" -Out `"$crd\grab`" -X $(20 + 380 * $j) -Every $env:AT_GRAB -Seconds $Seconds"
         $capArgs = "-NoProfile -STA -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$($c.CabDir)\Show-TestCaption.ps1`" -Log `"$crd\pref\vpinball.log`" -Items `"$($c.CabDir)\test-items.json`" -Run $k -Runs $Shards -Seconds $Seconds -X $(20 + 380 * $j) -Y 900 -Width 360"
         @(
            "`$env:AT_SHARD = '$k'; `$env:AT_SHARDS = '$Shards'; `$env:AT_VPW = '$Vpw'; `$env:AT_SUITE = '$(if ($Suite) { '1' })'; `$env:AT_LAMPSHOW = '$LampShow'"
            "Set-Location (Split-Path $(& $q $Exe))"
            "`$env:AT_SCENARIO = $(& $q "$env:AT_SCENARIO")"
            "`$env:AT_POSE = $(& $q "$env:AT_POSE")"
            "`$p = Start-Process -FilePath $(& $q $Exe) -ArgumentList $(& $q $vpxArgs) -PassThru"
            "`"started pid `$(`$p.Id) `$(Get-Date -Format s)`" | Set-Content $(& $q "$crd\launcher.log")"
            # the caption window beside this copy (Gary: he couldn't tell what the cabinet copies were doing), same session
            "`$cp = Start-Process -FilePath powershell.exe -ArgumentList $(& $q $capArgs) -PassThru"
            "`"caption pid `$(`$cp.Id)`" | Add-Content $(& $q "$crd\launcher.log")"
            $(if ($env:AT_GRAB) { "`$null = Start-Process -FilePath powershell.exe -ArgumentList $(& $q $grabArgs)" })
            "if (-not `$p.WaitForExit($(($Seconds + 60) * 1000))) { Stop-Process -Id `$p.Id -Force; `"watchdog closed it `$(Get-Date -Format s)`" | Add-Content $(& $q "$crd\launcher.log") }"
            "Stop-Process -Id `$cp.Id -Force -ErrorAction SilentlyContinue"
         ) | Set-Content -LiteralPath (Join-Path $rd 'launch.ps1') -Encoding utf8
         "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$crd\launch.ps1`"`r`n" |
            Set-Content -LiteralPath (Join-Path $rd 'launch.cmd') -Encoding ascii -NoNewline
         if (Stop-CabForGary (Get-CabVpx)) { throw 'Gary is playing' }
      }
      foreach ($r in $mineNow) {
         if (Stop-CabForGary (Get-CabVpx)) { throw 'Gary is playing' }
         $lock = Get-CabLock
         if (-not $lock -or -not $lock.Live -or -not $lock.Shared) { throw 'the play tests no longer hold the cabinet lock: not launching' }
         $task = $r.PmName   # unique per run and copy
         schtasks /create /s $c.Cabinet /tn $task /tr "`"$($r.CabDir)\launch.cmd`"" /sc once /st 23:59 /ru Owner /it /f | Out-Null
         if ($LASTEXITCODE) { throw "schtasks /create $task failed ($LASTEXITCODE)" }
         schtasks /run /s $c.Cabinet /tn $task | Out-Null
         $rc = $LASTEXITCODE
         schtasks /delete /s $c.Cabinet /tn $task /f | Out-Null
         if ($rc) { throw "schtasks /run $task failed ($rc)" }
         for ($i = 0; $i -lt 30 -and -not $r.Pid; $i++) {
            Start-Sleep 1
            $all = @(Get-CabVpx)
            if (Stop-CabForGary $all) { throw 'Gary is playing' }
            $m = @($all | Where-Object { $_.CommandLine -and $_.CommandLine.Contains("$($r.CabDir)\") })
            if ($m.Count) { $r.Pid = $m[0].ProcessId; $r.Start = Get-Date }
         }
         if (-not $r.Pid) { throw "run$($r.K) did not start on the cabinet within 30 s (see $($r.Dir)\launcher.log)" }
         $c.Report.Add("run$($r.K): cabinet slot $($r.Slot), pid $($r.Pid)")
      }
   } catch {
      # only what this call started; the run's other copies play on. A slot with no copy yet is given back too
      $err = $_
      foreach ($k in $Indices) {
         $r = $mineNow | Where-Object K -eq $k | Select-Object -First 1
         if ($r) { Close-CabCopy $r } else { try { $null = Exit-CabSlot $Slots[[array]::IndexOf($Indices, $k)] } catch { $c.Report.Add("ERROR: slot of run${k}: $_") } }
      }
      throw $err
   }
}

# One check, called about every 2 s by Play-Test's loop. Returns $true while any copy of this run is on the cabinet.
function Watch-CabRuns {
   $c = $script:Cab
   if (-not $c) { return $false }
   $all = @(Get-CabVpx)
   if (Stop-CabForGary $all) { return $false }
   $now = Get-Date
   $open = @($c.Runs | Where-Object { -not $_.Closed })
   foreach ($r in $open) {
      if (-not $r.Killed -and $r.Pid -and ($now - $r.Start).TotalSeconds -ge $c.Seconds) {
         $all | Where-Object { $_.ProcessId -eq $r.Pid -and (Test-CabMine $_) } | ForEach-Object { Close-CabProcess $_ }
         $r.Killed = $true
      }
      # PresentMon: after the copy has loaded (VPMU boots in ~30 s), for the rest of its time
      elseif (-not $r.PmStart -and ($now - $r.Start).TotalSeconds -ge 40) {
         $r.PmStart = $now; $sec = [int]($c.Seconds - 55)
         if ($sec -ge 20 -and -not $c.PmReady) { $c.PmReady = $true; Clear-CabPresentMon }
         if ($sec -ge 20) { $r.PmPid = Invoke-CabCmd "$($c.PresentMon) --session_name `"$($r.PmName)`" --process_id $($r.Pid) --timed $sec --terminate_after_timed --no_console_stats --output_file `"$($r.CabDir)\presentmon.csv`"" }
      }
   }
   # a copy that is gone (closed above, or its item list was done) is cleaned up and gives its slot back; one per pass, so
   # Gary's start is still seen within seconds
   $gone = $open | Where-Object { $_.Pid -and $_.Pid -notin $all.ProcessId } | Select-Object -First 1
   if ($gone) { Close-CabCopy $gone }
   [bool]@($c.Runs | Where-Object { -not $_.Closed }).Count
}

function Get-CabLoad {
   $cpu = [int](Get-CimInstance -CimSession (Connect-Cab) Win32_Processor | Measure-Object LoadPercentage -Average).Average
   $g = (Get-CimInstance -CimSession (Connect-Cab) Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object Name -match 'engtype_3D' | Measure-Object UtilizationPercentage -Sum).Sum
   '{0},{1}' -f $cpu, [Math]::Min(100, [int]$g)
}

# Close one copy of this run and leave nothing of it: VPX, PresentMon, caption and launcher, junctions; with this run's last
# copy there, the live NVRAM check; then its slot. Safe to call twice.
function Close-CabCopy($r) {
   $c = $script:Cab
   if ($r.Closed) { return }
   $r.Closed = $true
   $name = "run$($r.K)"; $errs = @()
   $here = { param($p) $p.CommandLine -and $p.CommandLine.Contains("$($r.CabDir)\") }
   try {
      for ($i = 0; $i -lt 3; $i++) {
         $mine = @(Get-CabVpx | Where-Object { & $here $_ })
         if (-not $mine.Count) { break }
         $mine | ForEach-Object { Close-CabProcess $_ }
         Start-Sleep 2
      }
      if (@(Get-CabVpx | Where-Object { & $here $_ }).Count) { $errs += "$name still running after 3 tries: pid $($r.Pid)" }
   } catch { $errs += "closing ${name}: $_" }
   try {
      $rest = @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -Filter "Name = 'powershell.exe' OR Name = 'PresentMon.exe'" -ErrorAction Stop | Where-Object { & $here $_ })
      if ($rest | Where-Object Name -eq 'PresentMon.exe') { Stop-CabPresentMon $r.PmName $c.PresentMon }
      $rest | Where-Object Name -eq 'powershell.exe' | ForEach-Object { Close-CabProcess $_ }   # its caption and launcher
   } catch { $errs += "caption, launcher or PresentMon of ${name}: $_" }
   foreach ($l in 'pinmame\roms', 'pref\plugins', 'pref\scripts') {
      try { if (-not (Remove-CabJunction (Join-Path $r.Dir $l))) { $errs += "junction still there: $(Join-Path $r.Dir $l)" } } catch { $errs += "junction $name ${l}: $_" }
   }
   if (-not @($c.Runs | Where-Object { -not $_.Closed }).Count) { try { Test-CabNvram } catch { $errs += "NVRAM check: $_" } }
   try {
      $lock = Exit-CabSlot $r.Slot
      $c.Report.Add("$name closed$(if ($errs) { ' with errors' }), slot $($r.Slot) free at $(Get-Date -Format HH:mm:ss), cabinet lock $(if ($lock -eq 'kept') { 'kept for the other play-test copies' } else { $lock })")
   } catch { $errs += "slot $($r.Slot): $_" }
   foreach ($e in $errs) { $c.Report.Add("ERROR: $e") }
}
# Every copy of this run that is still there (the end of Play-Test, or Gary). Closes them all first, then cleans up
function Stop-CabRuns {
   if (-not $script:Cab) { return }
   $open = @($script:Cab.Runs | Where-Object { -not $_.Closed })
   if (-not $open.Count) { return }
   try { Get-CabVpx | Where-Object { Test-CabMine $_ } | ForEach-Object { Close-CabProcess $_ } } catch { }   # Close-CabCopy looks again and reports
   foreach ($r in $open) { Close-CabCopy $r }
}

# Frame rate per copy from its PresentMon CSV: the busiest swap chain is its playfield.
function Get-CabFps {
   foreach ($r in $script:Cab.Runs) {
      $csv = Join-Path $r.Dir 'presentmon.csv'
      $rows = @(if (Test-Path -LiteralPath $csv) { Import-Csv -LiteralPath $csv })
      if ($rows.Count -lt 2) { "run$($r.K): no frame rate (too short, or PresentMon did not start)"; continue }
      $col = if ($rows[0].PSObject.Properties['MsBetweenAppStart']) { 'MsBetweenAppStart' } else { 'MsBetweenPresents' }
      $pf = @(($rows | Group-Object SwapChainAddress | Sort-Object Count -Descending)[0].Group)
      $ft = @($pf | Where-Object { $_.$col -ne 'NA' } | ForEach-Object { [double]$_.$col } | Sort-Object)
      $p99 = if ($ft.Count) { $ft[[Math]::Min($ft.Count - 1, [int]($ft.Count * 0.99))] } else { [double]::NaN }
      # (PresentMon's MsGPUBusy read ~1% where the GPU counter read 21% on the D3D12 copies: not used)
      $sec = ([double]$pf[-1].TimeInMs - [double]$pf[0].TimeInMs) / 1000
      'run{0}: {1:N1} fps over {2:N0} s (1% of frames slower than {3:N1} fps)' -f $r.K, (($pf.Count - 1) / [Math]::Max(0.001, $sec)), $sec, (1000 / $p99)
   }
}
