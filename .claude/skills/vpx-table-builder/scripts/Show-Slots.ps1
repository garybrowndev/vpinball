# What every test slot is doing right now: the 2 SERVER slots and the 3 cabinet slots (Gary 2026-12-21: "there needs to
# be a way to easily figure out what slots are running"). Read-only.
#   pwsh -File Show-Slots.ps1            one table
#   pwsh -File Show-Slots.ps1 -Watch 30  refresh every 30 s
# Per copy: machine, slot, the run (build\<rev>\<tag>\run<k>), the item list it got (shard k of n, N items), the item it
# is on (from its log), how long it has run, and an estimate of the time left from the run's item rate.
param([int]$Watch = 0, [string]$SlotDir = 'F:\Spike2\builder\slots', [int]$ServerCap = 2, [int]$CabinetCap = 3)
$ErrorActionPreference = 'Stop'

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
    # cabinet: VPX copies started by the play test (their folder is under builder-tests); logs come back to SERVER's build folder
    try {
        $cs = New-CimSession -ComputerName virtualpin -SessionOption (New-CimSessionOption -Protocol Dcom) -ErrorAction Stop
        $k = 0
        foreach ($p in Get-CimInstance -CimSession $cs Win32_Process -Filter "Name like 'VPinballX%'") {
            $test = $p.CommandLine -match 'builder-tests'
            $folder = [regex]::Match($p.CommandLine, 'builder-tests\\([^\\]+)\\(run\d+)').Groups
            $log = $null
            if ($test) {   # elvira-r83-q1-<stamp>\run2 -> F:\...\build\r83\q1\run2\at.log
                # <work>-<rev>-<tag>-<date>-<time>: the rev or the tag may hold a hyphen, so match the pair against the folders on disk
                $pair = $folder[1].Value -replace '^[^-]+-', '' -replace '-\d{8}-\d{6}$', ''
                $log = Get-Item ('F:\Spike2\builder\*\build\*\*\' + $folder[2].Value + '\at.log') -ErrorAction SilentlyContinue |
                    Where-Object { $tag = $_.Directory.Parent; "$($tag.Parent.Name)-$($tag.Name)" -eq $pair } | Select-Object -First 1 -ExpandProperty FullName
            }
            $rows += [pscustomobject]@{ Machine = 'CABINET'; Slot = $(if ($test) { "$k"; $k++ } else { 'GARY' }); Pid = $p.ProcessId; Start = $p.CreationDate; Run = $(if ($test) { "$($folder[1].Value)\$($folder[2].Value)" } else { 'Gary is playing: no tests' }); Log = $log }
        }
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
    $srv = @($rows | Where-Object Machine -eq 'SERVER').Count; $cab = @($rows | Where-Object { $_.Machine -eq 'CABINET' -and $_.Slot -ne 'GARY' -and $_.Slot -ne '?' }).Count
    $gary = @($rows | Where-Object Slot -eq 'GARY').Count
    "{0:T}  SERVER {1}/{2} busy, cabinet {3}/{4} busy{5}  ->  free: {6}" -f $now, $srv, $ServerCap, $cab, $CabinetCap, $(if ($gary) { ' (Gary is playing: cabinet closed)' } else { '' }), ([Math]::Max(0, $ServerCap - $srv) + $(if ($gary) { 0 } else { [Math]::Max(0, $CabinetCap - $cab) }))
    $out | Format-Table -AutoSize | Out-String -Width 220
}

do { Show-Once; if ($Watch -gt 0) { Start-Sleep $Watch } } while ($Watch -gt 0)
