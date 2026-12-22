<#
.SYNOPSIS
  A shared lock for the VPM cabinet, so two Claude sessions never launch VPX over each other.

.DESCRIPTION
  2026-12-20: the editor's fps run and the builder's load check started 13 s apart. Each had checked "no VPX running"
  and messaged the main session, but the messages crossed. A launch kills nothing by itself, but each check closes
  every VPinballX at its end, so one run cut the other short. Messages coordinate people; this file coordinates scripts.

  The lock is a small JSON file on the cabinet: Z:\Dumps\cabinet-lock.json  {owner, purpose, since, until}.
  - Acquire: fails if another owner holds an unexpired lock, or if VPX is running (Gary may be playing).
    With -WaitMinutes N it waits instead: it posts a request (new play tests hold off until it has been served), tries
    every 5 s, and fails only after N minutes.
  - Assert:  call right before EVERY launch; fails unless you hold the lock and no VPX runs.
  - Release: removes the lock if you hold it.
  - Status:  prints the lock, who is waiting for it, and the running VPX processes.
  A lock expires by itself (default 20 min), so a crashed session never blocks the cabinet for long.
  Play tests share one lock under the owner "vpx-table-builder:play-tests" (Test-Slots.ps1): the first one in takes it,
  the last one out releases it. To everyone else it is an ordinary lock: wait for it.
  Gary's OK (AskUserQuestion) is still needed before cabinet use; the lock is between sessions only.

.EXAMPLE
  & Cabinet-Lock.ps1 -Acquire -Owner vpx-table-editor -Purpose 'NBC fps runs' -Minutes 15 [-WaitMinutes 45]
  & Cabinet-Lock.ps1 -Assert  -Owner vpx-table-editor      # before each launch
  & Cabinet-Lock.ps1 -Release -Owner vpx-table-editor
#>
param(
   [switch]$Acquire, [switch]$Assert, [switch]$Release, [switch]$Status,
   [string]$Owner, [string]$Purpose = '', [int]$Minutes = 20,
   [int]$WaitMinutes = 0,
   [string]$LockFile = 'Z:\Dumps\cabinet-lock.json',
   [string]$SlotDir = 'F:\Spike2\builder\slots',
   [string]$Cabinet = 'virtualpin'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Test-Slots.ps1')
Set-SlotConfig -Dir $SlotDir -LockFile $LockFile
function Get-Vpx {
   $c = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
   try { @(Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -match 'VPinball') } finally { Remove-CimSession $c }
}
# One try, under the slot mutex so a play test can't join between the checks and the write. Throws with the reason
function Lock-Cabinet([long]$Request) {
   Invoke-SlotLocked {
      $lock = Get-CabLock
      # a shared lock with no live play test behind it is a crashed run's: the VPX check below decides
      $dead = $lock -and $lock.Shared -and -not @(Get-SlotClaims 'cab' | Where-Object Live).Count
      if ($lock -and $lock.Live -and $lock.owner -ne $Owner -and -not $dead) { throw "cabinet locked by $($lock.owner) until $($lock.until): $($lock.purpose)" }
      $first = @(Get-CabRequests | Where-Object { $Request -and $_.Number -lt $Request })
      if ($first) { throw "$($first[0].Owner) asked for the cabinet first ($($first[0].Purpose))" }
      $v = @(Get-Vpx); if ($v.Count) { throw "VPX is running on the cabinet (pid $($v[0].ProcessId)): Gary or another session is using it" }
      $now = Get-Date
      Set-CabLock $Owner $Purpose $now $now.AddMinutes($Minutes)
      "acquired until $($now.AddMinutes($Minutes).ToString('HH:mm'))"
   }
}
if ($Status) {
   $lock = Get-CabLock
   if ($lock -and $lock.Live) { "LOCKED by $($lock.owner) since $($lock.since) until $($lock.until): $($lock.purpose)" } else { 'no lock' }
   Get-CabRequests | ForEach-Object { "waiting for the cabinet: $($_.Owner) since $($_.Since): $($_.Purpose)" }
   Get-Vpx | ForEach-Object { "VPX running: pid $($_.ProcessId) since $($_.CreationDate)" }
   return
}
if (-not $Owner) { throw '-Owner is required' }
if ($Acquire) {
   if ($WaitMinutes -le 0) { Lock-Cabinet 0; return }
   $end = (Get-Date).AddMinutes($WaitMinutes); $said = ''
   $rq = New-CabRequest $Owner $Purpose $WaitMinutes
   try {
      while ($true) {
         try { Lock-Cabinet $rq; return } catch { $why = "$_" }
         if ((Get-Date) -ge $end) { throw "gave up after $WaitMinutes min: $why" }
         $key = $why -replace '\(pid \d+\)' -replace 'until \S+'   # said when the reason changes, not at every try
         if ($key -ne $said) { "$(Get-Date -Format HH:mm:ss) waiting for the cabinet (up to $WaitMinutes min; new play tests hold off): $why"; $said = $key }
         Start-Sleep 5
      }
   } finally { Remove-CabRequest $rq }
}
elseif ($Assert) {
   $lock = Get-CabLock
   if (-not $lock -or -not $lock.Live -or $lock.owner -ne $Owner) { throw "you ($Owner) do not hold the cabinet lock" }
   $v = @(Get-Vpx); if ($v.Count) { throw "VPX is running (pid $($v[0].ProcessId)): not launching" }
   'clear to launch'
}
elseif ($Release) {
   Invoke-SlotLocked {
      $lock = Get-CabLock
      if ($lock -and $lock.owner -eq $Owner) { Remove-Item -LiteralPath $LockFile; 'released' } else { 'not held by you: nothing to release' }
   }
}
else { throw 'one of -Acquire -Assert -Release -Status' }
