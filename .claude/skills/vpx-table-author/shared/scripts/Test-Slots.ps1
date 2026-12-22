# The test slots of both machines and the cabinet lock, for every session on SERVER. Dot-sourced by Cabinet-Lock.ps1,
# Play-Test.ps1, Cabinet-PlayTest.ps1 and Show-Slots.ps1; defines functions only, talks to no VPX and no cabinet process.
#
# Files, all in <Dir> (F:\Spike2\builder\slots) except the lock (Z:\Dumps\cabinet-lock.json, where every skill looks):
#   slot<i>.json              a SERVER slot's claim (0..2), one per running copy
#   cab<i>.json               a cabinet slot's claim (0..2), one per running copy
#   queue\<number>.json       a ticket: a Play-Test copy waiting for a slot. First come, first served, on both machines
#   cab-request<number>.json  an exclusive user (an install) waiting for the cabinet: play tests hold off until it is served
#   cab-session.json          while play tests hold the cabinet: the live NVRAM as it was when the first of them came in
# Claims, tickets and requests name a SERVER process (PID + start ticks) and are stale when that process is gone.
#
# The cabinet lock is shared by the play tests under one owner name, $SlotSharedOwner: the first copy in takes it, later
# ones extend it, the last one out releases it. Everyone else sees an ordinary lock. All of this runs under one mutex
# (every session is on this machine), so a join, a leave and an install's acquire can't cross.

$script:SlotSharedOwner = 'vpx-table-builder:play-tests'
if (-not $script:SlotCfg) { $script:SlotCfg = @{ Dir = 'F:\Spike2\builder\slots'; LockFile = 'Z:\Dumps\cabinet-lock.json' } }
function Set-SlotConfig([string]$Dir, [string]$LockFile) {
   if ($Dir) { $script:SlotCfg.Dir = $Dir }
   if ($LockFile) { $script:SlotCfg.LockFile = $LockFile }
}

function Invoke-SlotLocked([scriptblock]$SlotBody) {
   # re-entrant on one thread. Open to every signed-in user, so an elevated session and a normal one share it.
   # (Its variables carry a prefix: the body sees them, and must not find one of its caller's names hidden)
   $slotSec = [Security.AccessControl.MutexSecurity]::new()
   $slotSid = [Security.Principal.SecurityIdentifier]::new([Security.Principal.WellKnownSidType]::AuthenticatedUserSid, $null)
   $slotSec.AddAccessRule([Security.AccessControl.MutexAccessRule]::new($slotSid, 'FullControl', 'Allow'))
   $slotNew = $false
   $slotMutex = [Threading.MutexAcl]::Create($false, 'Global\ClaudePinballTestSlots', [ref]$slotNew, $slotSec)
   $slotGot = $false
   try {
      try { $slotGot = $slotMutex.WaitOne(60000) } catch [Threading.AbandonedMutexException] { $slotGot = $true }   # its last holder died: ours now
      if (-not $slotGot) { throw 'the test-slot mutex was busy for 60 s' }
      & $SlotBody
   } finally { if ($slotGot) { $slotMutex.ReleaseMutex() }; $slotMutex.Dispose() }
}

# --- small files, written whole and then renamed over (a reader without the mutex never sees half a file)
function Write-SlotJson([string]$Path, $Object) {
   $tmp = "$Path.$PID.tmp"
   $Object | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $tmp -Encoding utf8
   for ($i = 1; ; $i++) {
      try { [IO.File]::Move($tmp, $Path, $true); return }
      catch { if ($i -ge 10) { Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue; throw }; Start-Sleep -Milliseconds 200 }   # someone has it open for reading
   }
}
function Read-SlotJson([string]$Path) {
   # $null = no such file. A file that stays unreadable throws: never "free" because a check could not run (lesson 40)
   for ($i = 1; ; $i++) {
      if (-not (Test-Path -LiteralPath $Path)) { return $null }
      try { $o = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop; if ($null -eq $o) { throw 'empty' }; return $o }
      catch { if ($i -ge 10) { throw "can't read ${Path}: $_" }; Start-Sleep -Milliseconds 200 }
   }
}
function Get-SlotSelf { if (-not $script:SlotSelf) { $script:SlotSelf = @{ pid = $PID; start = (Get-Process -Id $PID).StartTime.Ticks } }; $script:SlotSelf }
function Test-SlotProcess($c) {
   # ticks, not a date string: ConvertFrom-Json turns an ISO date into a DateTime. An elevated process hides its start time
   # from a normal session: it is there, so call it alive
   $h = Get-Process -Id $c.pid -ErrorAction SilentlyContinue
   if (-not $h) { return $false }
   $t = try { $h.StartTime.Ticks } catch { $null }
   ($null -eq $t) -or ($t -eq [long]$c.start)
}
function Format-SlotTime($t) { ([datetime]$t).ToString('s') }

# --- claims. $Kind 'slot' (SERVER) or 'cab' (cabinet)
function Get-SlotClaims([string]$Kind) {
   foreach ($f in @(Get-ChildItem -LiteralPath $script:SlotCfg.Dir -Filter "$Kind*.json" -File -ErrorAction SilentlyContinue | Where-Object Name -match "^$Kind\d+\.json$" | Sort-Object Name)) {
      $c = Read-SlotJson $f.FullName
      if (-not $c) { continue }   # removed between the listing and the read
      [pscustomobject]@{ Slot = [int]($f.BaseName -replace '\D', ''); Path = $f.FullName; Live = (Test-SlotProcess $c); Claim = $c }
   }
}
function New-SlotClaim([string]$Kind, [int]$Slot, [hashtable]$Data) {
   # CreateNew: also safe against a script from before the mutex. $false = someone else has it
   $o = (Get-SlotSelf) + @{ since = (Get-Date).ToString('s') } + $Data
   try {
      $fs = [IO.File]::Open((Join-Path $script:SlotCfg.Dir "$Kind$Slot.json"), 'CreateNew', 'Write', 'None')
      $b = [Text.Encoding]::UTF8.GetBytes(($o | ConvertTo-Json -Compress)); $fs.Write($b, 0, $b.Length); $fs.Close(); $true
   } catch [IO.IOException] { $false }
}
function Remove-SlotClaim([string]$Kind, [int]$Slot) {
   # only this process's own
   $p = Join-Path $script:SlotCfg.Dir "$Kind$Slot.json"
   $c = Read-SlotJson $p
   if ($c -and $c.pid -eq $PID -and [long]$c.start -eq (Get-SlotSelf).start) { Remove-Item -LiteralPath $p }
}

# --- numbers for tickets and requests: one counter, so the order is the order of asking
function New-SlotNumber {
   $p = Join-Path $script:SlotCfg.Dir 'queue\last-number.txt'
   New-Item -ItemType Directory -Force (Split-Path $p) | Out-Null
   $n = 1 + [long]$(if (Test-Path -LiteralPath $p) { (Get-Content -LiteralPath $p -Raw).Trim() } else { 0 })
   Set-Content -LiteralPath $p -Value $n
   $n
}
# A ticket is one waiting copy and the machines it accepts. A run takes one per copy, the next one only after a copy has
# started, so a 6-copy run holds a one-copy check up for one turn at most.
function Get-SlotTicketPath([long]$Number) { Join-Path $script:SlotCfg.Dir ('queue\{0:D9}.json' -f $Number) }
function New-SlotTicket([string[]]$Hosts, [string]$Run) {
   Invoke-SlotLocked {
      $n = New-SlotNumber
      Write-SlotJson (Get-SlotTicketPath $n) ((Get-SlotSelf) + @{ number = $n; hosts = @($Hosts); run = $Run; since = (Get-Date).ToString('s') })
      $n
   }
}
function Remove-SlotTicket([long]$Number) { if ($Number) { Remove-Item -LiteralPath (Get-SlotTicketPath $Number) -ErrorAction SilentlyContinue } }
function Update-SlotTicket([long]$Number) { $p = Get-SlotTicketPath $Number; if (Test-Path -LiteralPath $p) { [IO.File]::SetLastWriteTime($p, (Get-Date)) } }
function Get-SlotTickets([string]$On = '') {
   # live tickets, oldest first ($On: only those that accept that machine). A ticket whose process is gone is deleted; one
   # whose owner hasn't looked for 3 min (hung) keeps its number but doesn't hold the others up
   foreach ($f in @(Get-ChildItem -LiteralPath (Join-Path $script:SlotCfg.Dir 'queue') -Filter '*.json' -File -ErrorAction SilentlyContinue | Where-Object Name -match '^\d+\.json$' | Sort-Object Name)) {
      $t = Read-SlotJson $f.FullName
      if (-not $t) { continue }
      if (-not (Test-SlotProcess $t)) { Remove-Item -LiteralPath $f.FullName -ErrorAction SilentlyContinue; continue }
      if ($On -and $On -notin @($t.hosts)) { continue }
      [pscustomobject]@{ Number = [long]$t.number; Hosts = @($t.hosts); Run = $t.run; Since = (Format-SlotTime $t.since); Pid = $t.pid; Hung = ((Get-Date) - $f.LastWriteTime).TotalMinutes -gt 3 }
   }
}
function Get-SlotAhead([long]$Number, [string]$On) { @(Get-SlotTickets $On | Where-Object { $_.Number -lt $Number -and -not $_.Hung }).Count }

# --- SERVER: a slot for this ticket, or why not. The cap is on VPX processes: a copy started outside Play-Test counts too.
# $VpxLines = the command lines of every VPX there; left out, they are read here, and only when a slot can be free at all
# (a WMI query costs 70 ms of CPU here and more in WMI's own process; counting claims and processes costs 15)
function Enter-ServerSlot([long]$Ticket, [string]$Run, [int]$Cap, [string[]]$VpxLines) {
   if (-not $PSBoundParameters.ContainsKey('VpxLines')) {
      $n = [Math]::Max(@(Get-Process VPinballX* -ErrorAction SilentlyContinue).Count, @(Get-SlotClaims 'slot' | Where-Object { $_.Live -and $_.Slot -lt $Cap }).Count)
      if ($n -ge $Cap) { return [pscustomobject]@{ Slot = -1; Why = "SERVER: $n of $Cap busy" } }
      $VpxLines = @(Get-CimInstance Win32_Process -Filter "Name LIKE 'VPinballX%'" | ForEach-Object { "$($_.CommandLine)" })
   }
   Invoke-SlotLocked {
      $claims = @(Get-SlotClaims 'slot' | Where-Object Slot -lt $Cap)   # a claim beyond the cap (a slot closed by hand) is not ours to read or remove; a copy running there counts below, as a VPX
      foreach ($c in @($claims | Where-Object { -not $_.Live })) { Remove-Item -LiteralPath $c.Path -ErrorAction SilentlyContinue }   # its Play-Test is gone
      $claims = @($claims | Where-Object Live)
      $dirs = @($claims | ForEach-Object { ($_.Claim.run -replace ' run(\d+)$', '\run$1') + '\' })
      $other = @($VpxLines | Where-Object { $l = "$_"; -not @($dirs | Where-Object { $l.Contains($_) }).Count }).Count   # VPX with no claim
      $busy = $claims.Count + $other
      $ahead = Get-SlotAhead $Ticket 'server'
      if ($Cap - $busy -le $ahead) { return [pscustomobject]@{ Slot = -1; Why = "SERVER: $busy of $Cap busy$(if ($ahead) { ", $ahead ahead in the line" })" } }
      foreach ($i in 0..($Cap - 1)) { if ($i -notin $claims.Slot -and (New-SlotClaim 'slot' $i @{ run = $Run })) { return [pscustomobject]@{ Slot = $i; Why = '' } } }
      [pscustomobject]@{ Slot = -1; Why = 'SERVER: no slot free' }
   }
}

# --- the cabinet lock file
function Get-CabLock {
   # the lock with Live and Shared (held by the play tests), or $null
   $l = Read-SlotJson $script:SlotCfg.LockFile
   if (-not $l) { return $null }
   [pscustomobject]@{ owner = $l.owner; purpose = $l.purpose; since = (Format-SlotTime $l.since); until = (Format-SlotTime $l.until)
      Live = ([datetime]$l.until) -gt (Get-Date); Shared = $l.owner -eq $script:SlotSharedOwner }
}
function Set-CabLock([string]$Owner, [string]$Purpose, [datetime]$Since, [datetime]$Until) {
   Write-SlotJson $script:SlotCfg.LockFile ([pscustomobject]@{ owner = $Owner; purpose = $Purpose; since = $Since.ToString('s'); until = $Until.ToString('s') })
}
function Get-CabPurpose { 'play tests: ' + (@(Get-SlotClaims 'cab' | Where-Object Live | Group-Object { $_.Claim.id } | ForEach-Object { "$($_.Name) x$($_.Count)" }) -join ', ') }

# --- an exclusive user's request (Cabinet-Lock.ps1 -Acquire -WaitMinutes posts it)
function Get-CabRequestPath([long]$Number) { Join-Path $script:SlotCfg.Dir ('cab-request{0:D9}.json' -f $Number) }
function New-CabRequest([string]$Owner, [string]$Purpose, [int]$Minutes) {
   Invoke-SlotLocked {
      $n = New-SlotNumber
      Write-SlotJson (Get-CabRequestPath $n) ((Get-SlotSelf) + @{ number = $n; owner = $Owner; purpose = $Purpose; since = (Get-Date).ToString('s'); until = (Get-Date).AddMinutes($Minutes).ToString('s') })
      $n
   }
}
function Remove-CabRequest([long]$Number) { if ($Number) { Remove-Item -LiteralPath (Get-CabRequestPath $Number) -ErrorAction SilentlyContinue } }
function Get-CabRequests {
   # oldest first
   foreach ($f in @(Get-ChildItem -LiteralPath $script:SlotCfg.Dir -Filter 'cab-request*.json' -File -ErrorAction SilentlyContinue | Sort-Object Name)) {
      $r = Read-SlotJson $f.FullName
      if (-not $r) { continue }
      if (-not (Test-SlotProcess $r) -or [datetime]$r.until -le (Get-Date)) { Remove-Item -LiteralPath $f.FullName -ErrorAction SilentlyContinue; continue }
      [pscustomobject]@{ Number = [long]$r.number; Owner = $r.owner; Purpose = $r.purpose; Since = (Format-SlotTime $r.since) }
   }
}

# --- a play-test copy joins and leaves the cabinet
# Enter-CabSlot: a slot for this ticket, or why not. $Other = test copies running there without a claim (left over, or from a
# script older than the slots). -Peek only answers (Why = '' means "nothing here stops you: go and look at the cabinet").
# A stale claim counts as busy until Repair-CabOrphans has closed what its run left on the cabinet and removed it.
function Enter-CabSlot([long]$Ticket, [hashtable]$Data, [int]$Cap, [int]$Minutes, [int]$Other = 0, [switch]$Peek) {
   Invoke-SlotLocked {
      $no = { param($w) [pscustomobject]@{ Slot = -1; Why = "cabinet: $w" } }
      $lock = Get-CabLock
      if ($lock -and $lock.Live -and -not $lock.Shared) { return & $no "locked by $($lock.owner) until $(([datetime]$lock.until).ToString('HH:mm')) at the latest ($($lock.purpose))" }
      $rq = @(Get-CabRequests)
      if ($rq) { return & $no "held for $($rq[0].Owner) ($($rq[0].Purpose)), waiting since $(([datetime]$rq[0].Since).ToString('HH:mm'))" }
      $claims = @(Get-SlotClaims 'cab')
      $busy = $claims.Count + $Other
      $ahead = Get-SlotAhead $Ticket 'cabinet'
      if ($Cap - $busy -le $ahead) { return & $no "$busy of $Cap busy$(if ($ahead) { ", $ahead ahead in the line" })" }
      if ($Peek) { return [pscustomobject]@{ Slot = -1; Why = '' } }
      foreach ($i in 0..($Cap - 1)) {
         if ($i -in $claims.Slot -or -not (New-SlotClaim 'cab' $i $Data)) { continue }
         $since = Get-Date; $until = $since.AddMinutes($Minutes)
         if (@($claims | Where-Object Live).Count -and $lock -and $lock.Shared) {   # join: extend, never shorten
            $since = [datetime]$lock.since; if ([datetime]$lock.until -gt $until) { $until = [datetime]$lock.until }
         } else { Remove-Item -LiteralPath (Join-Path $script:SlotCfg.Dir 'cab-session.json') -ErrorAction SilentlyContinue }   # first one in: a new session, a new NVRAM baseline
         try { Set-CabLock $script:SlotSharedOwner (Get-CabPurpose) $since $until } catch { Remove-SlotClaim 'cab' $i; throw }
         return [pscustomobject]@{ Slot = $i; Why = '' }
      }
      & $no 'no slot free'
   }
}
# Leave: give the slot back. Clear-CabLock: no live claim left = the shared lock goes (never anyone else's); else its text is
# brought up to date. Both say which
function Exit-CabSlot([int]$Slot) { Invoke-SlotLocked { Remove-SlotClaim 'cab' $Slot; Clear-CabLock } }
function Clear-CabLock {
   Invoke-SlotLocked {
      $lock = Get-CabLock
      if (-not $lock -or -not $lock.Shared) { return 'not ours' }
      if (@(Get-SlotClaims 'cab' | Where-Object Live).Count) { Set-CabLock $lock.owner (Get-CabPurpose) ([datetime]$lock.since) ([datetime]$lock.until); return 'kept' }
      Remove-Item -LiteralPath $script:SlotCfg.LockFile
      Remove-Item -LiteralPath (Join-Path $script:SlotCfg.Dir 'cab-session.json') -ErrorAction SilentlyContinue
      'released'
   }
}
