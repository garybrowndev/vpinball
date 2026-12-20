<#
.SYNOPSIS
  A shared lock for the VPM cabinet, so two Claude sessions never launch VPX over each other.

.DESCRIPTION
  2026-12-20: the editor's fps run and the builder's load check started 13 s apart. Each had checked "no VPX running"
  and messaged the main session, but the messages crossed. A launch kills nothing by itself, but each check closes
  every VPinballX at its end, so one run cut the other short. Messages coordinate people; this file coordinates scripts.

  The lock is a small JSON file on the cabinet: Z:\Dumps\cabinet-lock.json  {owner, purpose, since, until}.
  - Acquire: fails if another owner holds an unexpired lock, or if VPX is running (Gary may be playing).
  - Assert:  call right before EVERY launch; fails unless you hold the lock and no VPX runs.
  - Release: removes the lock if you hold it.
  - Status:  prints the lock and the running VPX processes.
  A lock expires by itself (default 20 min), so a crashed session never blocks the cabinet for long.
  Gary's OK (AskUserQuestion) is still needed before cabinet use; the lock is between sessions only.

.EXAMPLE
  & Cabinet-Lock.ps1 -Acquire -Owner vpx-table-editor -Purpose 'NBC fps runs' -Minutes 15
  & Cabinet-Lock.ps1 -Assert  -Owner vpx-table-editor      # before each launch
  & Cabinet-Lock.ps1 -Release -Owner vpx-table-editor
#>
param(
   [switch]$Acquire, [switch]$Assert, [switch]$Release, [switch]$Status,
   [string]$Owner, [string]$Purpose = '', [int]$Minutes = 20,
   [string]$LockFile = 'Z:\Dumps\cabinet-lock.json',
   [string]$Cabinet = 'virtualpin'
)
$ErrorActionPreference = 'Stop'
function Get-Lock { if (Test-Path $LockFile) { Get-Content $LockFile -Raw | ConvertFrom-Json } }
function Get-Vpx {
   $c = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
   @(Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -match 'VPinball')
}
$now = Get-Date
$lock = Get-Lock
$live = $lock -and ([datetime]$lock.until) -gt $now
if ($Status) {
   if ($live) { "LOCKED by $($lock.owner) since $($lock.since) until $($lock.until): $($lock.purpose)" } else { 'no lock' }
   Get-Vpx | ForEach-Object { "VPX running: pid $($_.ProcessId) since $($_.CreationDate)" }
   return
}
if (-not $Owner) { throw '-Owner is required' }
if ($Acquire) {
   if ($live -and $lock.owner -ne $Owner) { throw "cabinet locked by $($lock.owner) until $($lock.until): $($lock.purpose)" }
   $v = Get-Vpx; if ($v.Count) { throw "VPX is running on the cabinet (pid $($v[0].ProcessId)): Gary or another session is using it" }
   [pscustomobject]@{ owner = $Owner; purpose = $Purpose; since = $now.ToString('s'); until = $now.AddMinutes($Minutes).ToString('s') } |
      ConvertTo-Json | Set-Content $LockFile -Encoding utf8
   "acquired until $($now.AddMinutes($Minutes).ToString('HH:mm'))"
}
elseif ($Assert) {
   if (-not $live -or $lock.owner -ne $Owner) { throw "you ($Owner) do not hold the cabinet lock" }
   $v = Get-Vpx; if ($v.Count) { throw "VPX is running (pid $($v[0].ProcessId)): not launching" }
   'clear to launch'
}
elseif ($Release) {
   if ($lock -and $lock.owner -eq $Owner) { Remove-Item $LockFile; 'released' } else { 'not held by you: nothing to release' }
}
else { throw 'one of -Acquire -Assert -Release -Status' }
