# What every test slot is doing right now: the 3 SERVER slots and the 3 cabinet slots (Gary 2026-12-21: "there needs to
# be a way to easily figure out what slots are running"). Read-only.
#   pwsh -File Show-Slots.ps1            one table
#   pwsh -File Show-Slots.ps1 -Watch 30  refresh every 30 s
# Per copy: machine, slot, the run (build\<rev>\<tag>\run<k>), the item list it got (shard k of n, N items), the item it
# is on (from its log), how long it has run, and an estimate of the time left from the run's item rate. Below it: who waits
# in line, and who has asked for the cabinet alone.
param([int]$Watch = 0, [string]$SlotDir = 'F:\Spike2\builder\slots', [int]$ServerCap = 3, [int]$CabinetCap = 3)
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'vpx-table-author\shared\scripts\Test-Slots.ps1')
Set-SlotConfig -Dir $SlotDir

function Get-RunInfo([string]$log) {
    # shard line, items placed so far, last item, game seconds: from the copy's own log (at.log, or VPX's log on SERVER)
    $r = [ordered]@{ Items = '?'; Done = 0; Last = ''; Game = 0 }
    if (-not $log -or -not (Test-Path -LiteralPath $log)) { return $r }
    $fs = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite'); $sr = New-Object IO.StreamReader($fs)
    $txt = $sr.ReadToEnd(); $sr.Close()
    $m = [regex]::Match($txt, "start \(shard (\d+) of (\d+), (\d+) items\)"); if ($m.Success) { $r.Items = "$($m.Groups[3].Value) (part $([int]$m.Groups[1].Value + 1) of $($m.Groups[2].Value))" ; $r.Total = [int]$m.Groups[3].Value }
    $placed = [regex]::Matches($txt, "AT ([\d,\.]+)s ball placed on (.+?) at -?\d+,-?\d+")
    $r.Done = $placed.Count
    if ($placed.Count) { $r.Last = $placed[$placed.Count - 1].Groups[2].Value }
    $g = [regex]::Matches($txt, "AT ([\d,]+\.\d+)s"); if ($g.Count) { $r.Game = [double]($g[$g.Count - 1].Groups[1].Value -replace ',', '') }
    $r
}

function Show-Once {
    $rows = @()
    # SERVER: every VPX copy, matched to its slot claim by run folder
    $claims = @{}
    foreach ($f in Get-ChildItem $SlotDir -Filter 'slot*.json' -ErrorAction SilentlyContinue) {
        try { $c = Get-Content $f.FullName -Raw | ConvertFrom-Json; if (Get-Process -Id $c.pid -ErrorAction SilentlyContinue) { $claims[$f.BaseName -replace 'slot', ''] = $c } } catch {}
    }
    foreach ($p in Get-CimInstance Win32_Process -Filter "Name like 'VPinballX%'") {
        $run = [regex]::Match($p.CommandLine, '-PrefPath "([^"]+)\\pref"').Groups[1].Value
        $slot = ($claims.GetEnumerator() | Where-Object { $_.Value.run -replace ' run', '\run' -eq $run } | Select-Object -First 1).Key
        $log = @("$run\at.log", "$run\pref\vpinball.log") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        $rows += [pscustomobject]@{ Machine = 'SERVER'; Slot = $(if ($slot) { $slot } else { 'old run' }); Pid = $p.ProcessId; Start = $p.CreationDate; Run = ($run -replace '^.*\\build\\', ''); Log = $log }
    }
    # cabinet: each play-test copy (its folder is under builder-tests) by its slot claim; the claim names the run, whose log
    # comes back to SERVER's build folder. Any other VPX: the holder of an exclusive lock (an install's load check), else Gary
    $lock = Get-CabLock; $excl = $lock -and $lock.Live -and -not $lock.Shared -and $lock.owner -notmatch '^vpx-table-builder:.'   # (an owner with a run name: a play test of a script from before the shared lock)
    $cabClaims = @(Get-SlotClaims 'cab' | Where-Object Live)
    try {
        $cs = New-CimSession -ComputerName virtualpin -SessionOption (New-CimSessionOption -Protocol Dcom) -ErrorAction Stop
        $k = 0; $seen = @()
        foreach ($p in Get-CimInstance -CimSession $cs Win32_Process -Filter "Name like 'VPinballX%'") {
            $test = $p.CommandLine -match 'builder-tests'
            $folder = [regex]::Match($p.CommandLine, 'builder-tests\\([^\\]+)\\(run\d+)').Groups
            $log = $null
            $cl = $cabClaims | Where-Object { $_.Claim.id -eq $folder[1].Value -and $folder[2].Value -eq "run$($_.Claim.k)" } | Select-Object -First 1
            if ($cl) { $seen += $cl.Slot; $run = $cl.Claim.run -replace ' run(\d+)$', '\run$1'; $log = "$run\at.log" }
            elseif ($test) {   # elvira-r83-q1-<stamp>\run2 -> F:\...\build\r83\q1\run2\at.log
                # <work>-<rev>-<tag>-<date>-<time>: the rev or the tag may hold a hyphen, so match the pair against the folders on disk
                $pair = $folder[1].Value -replace '^[^-]+-', '' -replace '-\d{8}-\d{6}$', ''
                $log = Get-Item ('F:\Spike2\builder\*\build\*\*\' + $folder[2].Value + '\at.log') -ErrorAction SilentlyContinue |
                    Where-Object { $tag = $_.Directory.Parent; "$($tag.Parent.Name)-$($tag.Name)" -eq $pair } | Select-Object -First 1 -ExpandProperty FullName
            }
            $rows += [pscustomobject]@{ Machine = 'CABINET'; Slot = $(if ($cl) { "$($cl.Slot)" } elseif ($test) { "old $k"; $k++ } elseif ($excl) { 'LOCK' } else { 'GARY' }); Pid = $p.ProcessId; Start = $p.CreationDate; Run = $(if ($cl) { $run -replace '^.*\\build\\', '' } elseif ($test) { "$($folder[1].Value)\$($folder[2].Value)" } elseif ($excl) { "$($lock.owner): $($lock.purpose)" } else { 'Gary is playing: no tests' }); Log = $log }
        }
        foreach ($cl in $cabClaims | Where-Object Slot -notin $seen) { $rows += [pscustomobject]@{ Machine = 'CABINET'; Slot = "$($cl.Slot)"; Pid = ''; Start = $null; Run = "$($cl.Claim.run -replace '^.*\\build\\', '') (starting or closing)"; Log = $null } }
        Remove-CimSession $cs
    } catch { $rows += [pscustomobject]@{ Machine = 'CABINET'; Slot = '?'; Pid = ''; Start = $null; Run = "not reachable: $($_.Exception.Message)"; Log = $null } }

    $now = Get-Date
    $out = foreach ($r in $rows) {
        $i = Get-RunInfo $r.Log
        $mins = if ($r.Start) { ($now - $r.Start).TotalMinutes } else { 0 }
        $left = '?'
        if ($i.Total -and $i.Done -ge $i.Total) { $left = 'list done, repeating it' }
        elseif ($i.Total -and $i.Done -gt 2 -and $mins -gt 0) { $left = '{0:N0} min' -f (($i.Total - $i.Done) * $mins / $i.Done) }   # item rate so far; a copy that finishes its list early repeats it until its time is up
        [pscustomobject]@{ Machine = $r.Machine; Slot = $r.Slot; Run = $r.Run; Items = $i.Items; Done = $i.Done; 'Now on' = $i.Last; Running = '{0:N0} min' -f $mins; 'Left (est.)' = $left }
    }
    $srv = @($rows | Where-Object Machine -eq 'SERVER').Count; $cab = @($rows | Where-Object { $_.Machine -eq 'CABINET' -and $_.Slot -notin 'GARY', 'LOCK', '?' }).Count
    $gary = @($rows | Where-Object Slot -eq 'GARY').Count
    $asked = @(Get-CabRequests)
    $shut = if ($gary) { 'Gary is playing: cabinet closed' } elseif ($excl) { "cabinet locked: $($lock.owner), $($lock.purpose), until $(([datetime]$lock.until).ToString('HH:mm')) at the latest" } elseif ($asked) { "cabinet held for $($asked[0].Owner): $($asked[0].Purpose)" }
    "{0:T}  SERVER {1}/{2} busy, cabinet {3}/{4} busy{5}  ->  free: {6}" -f $now, $srv, $ServerCap, $cab, $CabinetCap, $(if ($shut) { " ($shut)" } else { '' }), ([Math]::Max(0, $ServerCap - $srv) + $(if ($shut) { 0 } else { [Math]::Max(0, $CabinetCap - $cab) }))
    ($out | Format-Table -AutoSize | Out-String -Width 220).TrimEnd()
    $place = 0
    Get-SlotTickets | ForEach-Object { $place++; "waiting {0}: {1}  (since {2:HH:mm}, takes {3}{4})" -f $place, ($_.Run -replace '^.*\\build\\', '' -replace ' run(\d+)$', '\run$1'), [datetime]$_.Since, ($_.Hosts -join ' or '), $(if ($_.Hung) { '; not looking any more' } else { '' }) }
    $asked | ForEach-Object { "asked for the cabinet alone: {0} ({1}), since {2:HH:mm}; new play tests hold off" -f $_.Owner, $_.Purpose, [datetime]$_.Since }
}

do { Show-Once; if ($Watch -gt 0) { Start-Sleep $Watch } } while ($Watch -gt 0)
