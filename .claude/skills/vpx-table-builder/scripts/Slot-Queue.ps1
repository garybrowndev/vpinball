# Waiting lines for the test slots, shared by every session on SERVER (dot-sourced by Play-Test.ps1 and Cabinet-PlayTest.ps1).
# First come, first served (2026-12-21: every waiting run tried again on its own clock, so whoever happened to look right
# after a slot came free took it, and one crypt check waited over half an hour).
# A copy that waits takes a ticket: <QueueDir>\<line>-<time>-<pid>.json, line 'server' or 'cabinet'. Lines are read in name order,
# which is time order. A ticket names its Play-Test process (PID + start time), so one whose process is gone is dropped by
# the next reader. A Play-Test takes one ticket at a time (its next copy joins the end of the line), so a 6-copy run can't
# hold up a one-copy check for more than one turn.

function New-Ticket([string]$QueueDir, [string]$Line, [string]$Run) {
   New-Item -ItemType Directory -Force $QueueDir | Out-Null
   $p = Join-Path $QueueDir ('{0}-{1:D20}-{2}.json' -f $Line, [DateTime]::UtcNow.Ticks, $PID)
   $tmp = "$p.tmp"   # written whole, then renamed: a reader never sees half a ticket
   @{ pid = $PID; start = (Get-Process -Id $PID).StartTime.Ticks; run = $Run; since = (Get-Date).ToString('s') } | ConvertTo-Json -Compress | Set-Content -LiteralPath $tmp -Encoding utf8
   Move-Item -LiteralPath $tmp -Destination $p
   $p
}
function Get-Tickets([string]$QueueDir, [string]$Line) {
   # the live tickets of one line, oldest first
   if (-not (Test-Path -LiteralPath $QueueDir)) { return }
   foreach ($f in @(Get-ChildItem -LiteralPath $QueueDir -Filter "$Line-*.json" | Sort-Object Name)) {
      try { $t = Get-Content -LiteralPath $f.FullName -Raw -ErrorAction Stop | ConvertFrom-Json } catch { continue }   # taken back between the listing and the read
      $h = Get-Process -Id $t.pid -ErrorAction SilentlyContinue
      if ($h -and $h.StartTime.Ticks -eq [long]$t.start) { [pscustomobject]@{ Path = $f.FullName; Run = $t.run; Since = $t.since; Pid = $t.pid } }
      else { Remove-Item -LiteralPath $f.FullName -ErrorAction SilentlyContinue }
   }
}
function Get-Place([string]$Ticket, [string]$QueueDir, [string]$Line) {
   # how many are ahead of this ticket; -1 when it isn't in the line
   $i = 0
   foreach ($t in @(Get-Tickets $QueueDir $Line)) { if ($t.Path -eq $Ticket) { return $i }; $i++ }
   -1
}
function Remove-Ticket([string]$Ticket) { if ($Ticket) { Remove-Item -LiteralPath $Ticket -ErrorAction SilentlyContinue } }

# Whose lock is it: 'none', 'playtest' (another Play-Test run: worth waiting for, it ends by itself) or 'other' (an install, a
# load check, another skill: not ours to wait for). Play-Test owners are "vpx-table-builder:<run>"; an install is "vpx-table-builder".
function Get-CabHolder([string]$LockFile) {
   # another session may be writing or removing it right now: look again before calling it unreadable (then: throw, and the run
   # is refused, lesson 40)
   $l = $null
   for ($try = 1; -not $l; $try++) {
      if (-not (Test-Path -LiteralPath $LockFile)) { return [pscustomobject]@{ Kind = 'none'; Lock = $null } }
      try { $l = Get-Content -LiteralPath $LockFile -Raw -ErrorAction Stop | ConvertFrom-Json; if (-not $l.until) { throw 'empty' } }
      catch { $l = $null; if ($try -ge 5) { throw "the cabinet lock file can't be read: $_" }; Start-Sleep -Milliseconds 300 }
   }
   if ([datetime]$l.until -le (Get-Date)) { return [pscustomobject]@{ Kind = 'none'; Lock = $null } }
   [pscustomobject]@{ Kind = $(if ($l.owner -like 'vpx-table-builder:?*') { 'playtest' } else { 'other' }); Lock = $l }
}
# Wait in the cabinet line until no play test holds the lock and nobody is ahead. Returns when it is this run's turn;
# throws when the lock is someone else's. Whether Gary is playing is Cabinet-Lock.ps1 -Acquire's check, right after this.
function Wait-CabTurn([string]$Ticket, [string]$QueueDir, [string]$LockFile = 'Z:\Dumps\cabinet-lock.json', [scriptblock]$Heal, [int]$Poll = 10) {
   $said = ''; $nextHeal = Get-Date
   while ($true) {
      if ($Heal -and (Get-Date) -ge $nextHeal) { & $Heal | ForEach-Object { "cabinet: $_" } | Write-Host; $nextHeal = (Get-Date).AddSeconds(60) }   # a dead run's lock never clears by waiting
      $h = Get-CabHolder $LockFile
      if ($h.Kind -eq 'other') { throw "cabinet locked by $($h.Lock.owner) until $($h.Lock.until): $($h.Lock.purpose)" }
      $n = Get-Place $Ticket $QueueDir 'cabinet'
      if ($n -lt 0) { throw 'cabinet queue: this run has no ticket in the line' }
      if ($h.Kind -eq 'none' -and $n -eq 0) { return }
      $msg = "waiting for the cabinet: $n ahead in the line$(if ($h.Lock) { ", in use by $($h.Lock.purpose) (until $(([datetime]$h.Lock.until).ToString('HH:mm')) at the latest)" })"
      if ($msg -ne $said) { Write-Host "$(Get-Date -Format HH:mm:ss) $msg"; $said = $msg }
      Start-Sleep -Seconds $Poll
   }
}
