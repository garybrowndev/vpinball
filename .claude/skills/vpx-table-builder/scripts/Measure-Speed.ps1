# Speed of an installed build on the cabinet, at Gary's real settings (4K, V-Sync, 144 Hz), without touching a file of his.
# For every looks step (titles/<set>/m7-looks-plan.md, "Speed"): GPU ms per frame, frame rate and missed frames, per scene.
#   pwsh -File Measure-Speed.ps1 -Title ehoh -Rev r156m610 -PlayRev r155m610 -Tag base1     (run_in_background: about 6 min)
#   -Rev      the installed build: attract mode. Its .vpx must have the same SHA-256 as the file in Gary's Tables folder.
#   -PlayRev  the AUTOTEST build of the same spec: all lamps lit by the script, then a game with one ball.
#   -Set      'Section|Key = Value' lines put over Gary's settings in every run (an A/B lever: 'Player|PFReflection = 2')
#   -Only     run only these of: attract, play, uncapped
#   -Plan     instead of the three runs: a .json with runs of any builds (test copies of speed_pack.py, looks steps not
#             installed yet), at most -MaxSeconds together: {"runs": [{"name": "no lcd", "build": "sp1", "seconds": 40,
#             "lamps": "", "table_ini": ["ScoreView|ScoreViewOutput = 0"], "nix": ["Style: LCD", "Style: CRT"]}]}
#             table_ini goes into the copy's own .ini (never into Gary's settings), nix = replace the first by the second
#             in the copy's .nix. "backglass": true = with the build's .directb2s, so B2S Server shows it during the run (the
#             same build with and without it: what the backglass costs). -Rev then only names the folder for the results. Report: speed_report.py --phases
#             "still": true = no measurement but one off-screen picture in Gary's own view (landscape
#             as his screen, rotation 270, then turned upright: 2160x3840) with "lamps" lit (an AUTOTEST build; as
#             Play-Test -LampShow takes it), about 25 s. VPX writes stills as .webp only (CaptureSpec.cpp), with loss;
#             still.png is made from it. Compare them with still_diff.py, which averages squares of pixels because of
#             that loss. -MaxSeconds counts the whole go,
#             with 11 s for starting and closing each run
#   -WaitMinutes  wait that long for the cabinet: asks for it as an install does (new play tests hold off, running ones finish)
# Why not spike-tables' pm-audit.ps1: it rewrites the table's live .ini and puts it back, runs with the live NVRAM and with
# DOF on, and knows attract mode only. Here everything is a copy in a new builder-tests folder, as in Play-Test.ps1: own
# table copy, own ini (Gary's live VPinballX.ini plus the few keys listed below), own NVRAM.
# Three runs, one after the other:
#   attract   the installed build at Gary's settings
#   play      the AUTOTEST build at Gary's settings: "lamp show" (3 s to 12 s after the start), then the game
#   uncapped  the same without V-Sync. A GPU with little to do lowers its clock, and then the same frame takes longer: only
#             this run shows what a frame costs at full clock (gpu.csv has the clock, once a second)
# Takes all 3 cabinet slots through Test-Slots.ps1, so no play test and no install starts meanwhile, and only when nobody
# uses or waits for the cabinet and Gary's own log is older than -QuietMinutes. Stops at once if Gary starts a table.
# Changed against Gary's ini, all in the copy: PinMAMEPath (own NVRAM), sound off, output plugins off (DOF would fire the
# contactors and the shaker), and for "uncapped" SyncMode 0 and MaxFramerate 0. Then speed_report.py. Raw data: build\<Rev>\speed-<Tag>\.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string]$PlayRev,
   [Parameter(Mandatory)][string]$Tag,
   [string[]]$Set = @(),
   [string[]]$Only = @('attract', 'play', 'uncapped'),
   [string]$Plan,
   [int]$MaxSeconds = 300,
   [int]$WaitMinutes = 0,
   [int]$QuietMinutes = 10,
   [string]$Work = 'F:\Spike2\builder',
   [string]$PinMameBase = 'F:\Spike2\builder\pinmame-test',
   [string]$Exe = 'C:\Visual Pinball\VPinballX_BGFX64_BH.exe',                                        # cabinet-local
   [string]$CabTables = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',    # cabinet-local
   [string]$CabPref = 'C:\Users\Owner\AppData\Roaming\VPinballX\10.9',                               # cabinet-local
   [string]$Root = 'C:\Visual Pinball\Spike2\builder-tests',                                         # cabinet-local
   [string]$PresentMon = 'C:\Tools\PresentMon\PresentMon.exe',                                       # cabinet-local
   [switch]$DryRun                                                                                   # checks and the ini only; launches nothing, takes no slot
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')   # Connect-Cab, Get-CabVpx, slots, NVRAM guard, cleanup
$s = Get-Content (Join-Path (Split-Path $PSScriptRoot) "titles\$Title\spec.json") -Raw | ConvertFrom-Json
$rom = $s.table.rom; $build = Join-Path $Work "$($s.table.work_folder)\build"
$out = Join-Path $build "$Rev\speed-$Tag"
if (Test-Path -LiteralPath $out) { throw "exists (a new -Tag keeps measurements apart): $out" }
$liveTables = '\\virtualpin\' + ($CabTables -replace '^([A-Za-z]):', '$1$')
$liveIni = Join-Path ($CabPref -replace '^C:', 'Z:') 'VPinballX.ini'
if ($Plan) {
   $runs = @((Get-Content -LiteralPath $Plan -Raw | ConvertFrom-Json).runs)
   $sum = ($runs | ForEach-Object { if ($_.still) { 25 } else { $_.seconds + 11 } } | Measure-Object -Sum).Sum
   if ($sum -gt $MaxSeconds) { throw "$sum s in one go, limit $MaxSeconds (the play tests need the cabinet too)" }
   if (@($runs.name | Sort-Object -Unique).Count -ne $runs.Count) { throw 'two runs with one name' }
   $name = (Get-ChildItem -LiteralPath (Join-Path $build $runs[0].build) -Filter '*.vpx' -File | Select-Object -First 1).BaseName -replace ' Claude.*'   # "<table> Claude <version>", as installed
   $live = @(Get-ChildItem -LiteralPath $liveTables -File -Filter "$name Claude *" | Where-Object Extension -in '.vpx', '.ini', '.nix' | ForEach-Object FullName)
   if (-not $live) { throw "no installed '$name Claude ...' found in $liveTables to compare before and after" }
} else {
   if (-not $PlayRev) { throw '-PlayRev or -Plan' }
   $inst = Get-ChildItem -LiteralPath (Join-Path $build $Rev) -Filter '*.vpx' -File | Where-Object Name -notlike '*AUTOTEST*' | Select-Object -First 1
   $auto = Get-ChildItem -LiteralPath (Join-Path $build $PlayRev) -Filter '*AUTOTEST.vpx' -File | Select-Object -First 1
   if (-not $inst -or -not $auto) { throw "need an installed-type build in $Rev and an AUTOTEST build in $PlayRev" }
   $a, $b = $Rev, $PlayRev | ForEach-Object { Get-Content -LiteralPath (Join-Path $build "$_\build-info.json") -Raw | ConvertFrom-Json }
   if ($a.spec_sha256 -ne $b.spec_sha256 -or $a.generator_sha256 -ne $b.generator_sha256) { throw "$Rev and $PlayRev are not the same spec and generator: they may look different" }
   $live = @('vpx', 'ini', 'nix' | ForEach-Object { Join-Path $liveTables "$($inst.BaseName).$_" })
}
# Gary's files that this could conceivably touch: hashed before and after
$guard = @($liveIni) + $live + (Join-Path $liveTables "pinmame\nvram\$rom.nv")
$hash0 = [ordered]@{}; foreach ($g in $guard) { $hash0[$g] = (Get-FileHash -LiteralPath $g).Hash }
if (-not $Plan -and $hash0[$guard[1]] -ne (Get-FileHash -LiteralPath $inst.FullName).Hash) { throw "$($inst.BaseName).vpx on the cabinet is not $Rev" }

function Set-IniKey([string[]]$Lines, [string]$Section, [string]$Key, [string]$Value) {
   $l = [Collections.Generic.List[string]]$Lines; $sec = ''; $head = -1
   for ($i = 0; $i -lt $l.Count; $i++) {
      if ($l[$i] -match '^\s*\[(.+?)\]') { $sec = $Matches[1]; if ($sec -eq $Section -and $head -lt 0) { $head = $i } }
      elseif ($sec -eq $Section -and $l[$i] -match "^\s*$([regex]::Escape($Key))\s*=") { $l[$i] = "$Key = $Value"; return $l.ToArray() }
   }
   if ($head -ge 0) { $l.Insert($head + 1, "$Key = $Value") } else { $l.Add("[$Section]"); $l.Add("$Key = $Value") }
   $l.ToArray()
}
function New-TestIni([string]$CabRunDir, [bool]$Uncapped) {
   $l = Get-Content -LiteralPath $liveIni
   $l = Set-IniKey $l 'Plugin.VPMU' 'PinMAMEPath' "$CabRunDir\pinmame\"
   $l = Set-IniKey $l 'Player' 'SoundVolume' '0'
   $l = Set-IniKey $l 'Player' 'MusicVolume' '0'
   foreach ($p in 'DOF', 'PinUpEvents', 'PUP', 'B2S', 'B2SLegacy', 'DMDUtil', 'RemoteControl') { $l = Set-IniKey $l "Plugin.$p" 'Enable' '0' }
   if ($Uncapped) { $l = Set-IniKey $l 'Player' 'SyncMode' '0'; $l = Set-IniKey $l 'Player' 'MaxFramerate' '0' }   # 0 = no limit; -1 (Gary's) is the display's rate also without V-Sync (player.cpp:337-340; base1 ran at 144 for it)
   foreach ($x in $Set) { $sec, $kv = $x -split '\|', 2; $k, $v = $kv -split '\s*=\s*', 2; $l = Set-IniKey $l $sec $k.Trim() $v.Trim() }
   $l
}
$todo = if ($Plan) {
   foreach ($r in $runs) {
      $v = Get-ChildItem -LiteralPath (Join-Path $build $r.build) -Filter '*.vpx' -File | Select-Object -First 1
      if (-not $v) { throw "no .vpx in $($r.build)" }
      if (-not (Test-Path -LiteralPath ([IO.Path]::ChangeExtension($v.FullName, '.ini')))) { throw "$($r.build): no .ini beside $($v.Name). VPX deletes it when it saves a table there: convert first, then copy the .ini and .nix" }
      @{ Name = $r.name; Vpx = $v; Seconds = $(if ($r.still) { 40 } else { [int]$r.seconds }); Lamps = "$($r.lamps)"; Uncapped = [bool]$r.uncapped; Still = [bool]$r.still; Backglass = [bool]$r.backglass; TableIni = @($r.table_ini | Where-Object { $_ }); Nix = @($r.nix | Where-Object { $_ }) }
   }
} else { @(
   @{ Name = 'attract'; Vpx = $inst; Seconds = 80; Lamps = ''; Uncapped = $false }
   @{ Name = 'play'; Vpx = $auto; Seconds = 115; Lamps = '1-999'; Uncapped = $false }
   @{ Name = 'uncapped'; Vpx = $auto; Seconds = 75; Lamps = '1-999'; Uncapped = $true }
) | Where-Object { $_.Name -in $Only } }
$todo = @($todo)

# --- may we? Nobody there, nobody waiting, and Gary's own VPX log is old
$lockScript = Join-Path $PSScriptRoot '..\..\vpx-table-author\shared\scripts\Cabinet-Lock.ps1'
$me = 'vpx-table-builder:speed'; $total = ($todo | ForEach-Object Seconds | Measure-Object -Sum).Sum + 25 * $todo.Count + 30; $mine = $false
if ($WaitMinutes -and -not $DryRun) { & $lockScript -Acquire -Owner $me -Purpose "speed of $Title $Rev-$Tag, about $([Math]::Ceiling($total / 60)) min" -Minutes ([Math]::Ceiling($total / 60) + 5) -WaitMinutes $WaitMinutes; $mine = $true }
$no = @()
$claims = @(Get-SlotClaims 'cab'); if ($claims) { $no += "$($claims.Count) of 3 cabinet slots busy ($($claims.Claim.run -join '; '))" }
$wait = @(Get-SlotTickets 'cabinet'); if ($wait -and -not $mine) { $no += "$($wait.Count) play test(s) in line for the cabinet" }
$rq = @(Get-CabRequests); if ($rq -and -not $mine) { $no += "$($rq[0].Owner) asked for the cabinet ($($rq[0].Purpose))" }
$lk = Get-CabLock; if ($lk -and $lk.Live -and $lk.owner -ne $me) { $no += "locked by $($lk.owner): $($lk.purpose)" }
$v = @(Get-CabVpx); if ($v.Count) { $no += "VPX runs there (pid $($v.ProcessId -join ', '))" }
$quiet = ([datetime]::UtcNow - [datetime]::new((Get-CabGaryLog), 'Utc')).TotalMinutes
if ($quiet -lt $QuietMinutes) { $no += "Gary's own vpinball.log was written $([int]$quiet) min ago (limit $QuietMinutes)" }
"checks: $(if ($no) { $no -join '; ' } else { "cabinet free, nobody waits, Gary's own log is $([int]$quiet) min old" })"
if ($DryRun) {
   if ($Plan) { "plan: $($todo.Count) runs, about $sum s"; $todo | ForEach-Object { "  $($_.Name): $($_.Vpx.Name)$(if ($_.Still) { ', still' } else { ", $($_.Seconds) s" })$(if ($_.Lamps) { ", lamps $($_.Lamps)" })$(if ($_.TableIni) { ", $($_.TableIni -join '; ')" })" } }
   $t = New-TestIni 'C:\X\run0' $true
   "ini: changed against the live one:"; Compare-Object (Get-Content -LiteralPath $liveIni) $t | ForEach-Object { "  $($_.SideIndicator) $($_.InputObject)" }
   return
}
if ($no) { if ($mine) { & $lockScript -Release -Owner $me }; throw 'not now' }

$label = "speed-$($s.table.work_folder)-$Rev-$Tag"
$script:got = @()
try {
   # all three slots, under one id, so nothing else starts there. With -WaitMinutes the exclusive lock turns into them in one
   # step under the mutex; the play tests that wait in line were asked to hold off, so they don't count as ahead here
   Invoke-SlotLocked {
      if ($mine) { $null = & $lockScript -Release -Owner $me }
      foreach ($i in 0..2) {
         $t = New-SlotTicket @('cabinet') "$out run$i"
         try { $r = Request-CabSlot $t "$out run$i" $i $label (3 + $(if ($mine) { Get-SlotAhead $t 'cabinet' } else { 0 })) $total } finally { Remove-SlotTicket $t }
         if ($r.Slot -lt 0) { throw "slot $($i + 1) of 3: $($r.Why)" }
         $script:got += $r.Slot
      }
   }
   "all 3 cabinet slots taken at $(Get-Date -Format HH:mm:ss)"
   New-Item -ItemType Directory $out | Out-Null
   $script:Cab = [pscustomobject]@{
      Cabinet = 'virtualpin'; Id = $script:CabId; Dir = (Join-Path ($Root -replace '^C:', 'Z:') $script:CabId); CabDir = "$Root\$($script:CabId)"
      LiveNv = $guard[-1]; Runs = @(); Seconds = $total; PresentMon = $PresentMon; PmReady = $false; NvSaid = $false
      Ready = $true; Aborted = $null; Report = [Collections.Generic.List[string]]::new()
   }
   $c = $script:Cab
   if (Test-Path -LiteralPath $c.Dir) { throw "exists (new folders only): $($c.Dir)" }
   New-Item -ItemType Directory $c.Dir | Out-Null
   (Get-SlotSelf) + @{ server = $env:COMPUTERNAME; owner = $script:SlotSharedOwner } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $c.Dir 'owner.json') -Encoding utf8
   # one entry per slot from the start: whatever happens, the cleanup at the end gives all three back
   # (more runs than slots: the first ones have none of their own, -1, so that the slots go back last)
   $nr = [Math]::Max(3, $todo.Count)
   foreach ($i in 0..($nr - 1)) { $c.Runs += [pscustomobject]@{ K = $i; Slot = $(if ($i -ge $nr - 3) { $got[$i - ($nr - 3)] } else { -1 }); Dir = (Join-Path $c.Dir "run$i"); CabDir = "$($c.CabDir)\run$i"; Pid = $null; Start = $null; Killed = $false; Closed = $false; PmName = "ClaudeSpeed-$($c.Id)-run$i"; PmPid = $null; PmStart = $null } }
   Save-CabNvram
   Clear-CabPresentMon
   $q = { param($x) "'" + ($x -replace "'", "''") + "'" }
   for ($i = 0; $i -lt $todo.Count; $i++) {
      $p = $todo[$i]; $r = $c.Runs[$i]; $rd = $r.Dir; $crd = $r.CabDir
      New-Item -ItemType Directory (Join-Path $rd 'pref'), (Join-Path $rd 'pinmame\nvram'), (Join-Path $rd 'pinmame\cfg') | Out-Null
      foreach ($f in @($p.Vpx) + @(Get-ChildItem -LiteralPath $p.Vpx.DirectoryName -File | Where-Object { $_.BaseName -eq $p.Vpx.BaseName -and $_.Extension -in (@('.ini', '.nix') + @(if ($p.Backglass) { '.directb2s' })) })) {
         Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $rd $f.Name)
         if ((Get-FileHash -LiteralPath (Join-Path $rd $f.Name)).Hash -ne (Get-FileHash -LiteralPath $f.FullName).Hash) { throw "hash mismatch after copy: $($f.Name)" }
      }
      $own = Join-Path $rd "$($p.Vpx.BaseName).ini"; if (-not (Test-Path -LiteralPath $own)) { throw "no $($p.Vpx.BaseName).ini beside the table" }
      foreach ($x in $p.TableIni) { $sec, $kv = $x -split '\|', 2; $k, $v = $kv -split '\s*=\s*', 2; Set-IniKey (Get-Content -LiteralPath $own) $sec $k.Trim() $v.Trim() | Set-Content -LiteralPath "$own.new" -Encoding utf8; Move-Item -LiteralPath "$own.new" $own -Force }
      if ($p.Nix) { $nf = Join-Path $rd "$($p.Vpx.BaseName).nix"; $nt = Get-Content -LiteralPath $nf -Raw; if (-not $nt.Contains($p.Nix[0])) { throw "not in the .nix: $($p.Nix[0])" }; $nt.Replace($p.Nix[0], $p.Nix[1]) | Set-Content -LiteralPath $nf -NoNewline -Encoding utf8 }
      Copy-Item (Join-Path $PinMameBase 'nvram\*') (Join-Path $rd 'pinmame\nvram')
      if (Test-Path (Join-Path $PinMameBase 'cfg\*')) { Copy-Item (Join-Path $PinMameBase 'cfg\*') (Join-Path $rd 'pinmame\cfg') }
      $links = [ordered]@{ 'pinmame\roms' = "$CabTables\pinmame\roms"; 'pref\plugins' = "$CabPref\plugins"; 'pref\scripts' = "$CabPref\scripts" }
      foreach ($l in $links.Keys) {
         $null = Invoke-CabCmd "cmd /c mklink /J `"$crd\$l`" `"$($links[$l])`""
         if (-not (Wait-CabPath (Join-Path $rd $l) $true)) { throw "junction $l not created in $rd" }
      }
      New-TestIni $crd $p.Uncapped | Set-Content -LiteralPath (Join-Path $rd 'test.ini') -Encoding utf8
      # cabinet-side launcher in Gary's session: VPX, the GPU's clock once a second, and an end by itself (SERVER may die)
      $vpxArgs = "-PrefPath `"$crd\pref`" -Ini `"$crd\test.ini`" -Minimized -Play `"$crd\$($p.Vpx.Name)`""
      if ($p.Still) {
         [ordered]@{ version = 1; table = "$crd\$($p.Vpx.Name)"; mode = 'still'; hide = $true; startupWaitSeconds = 5
            displays = @(@{ id = 'playfield'; width = 3840; height = 2160; file = "$crd\still.webp" }) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $rd 'capture.json') -Encoding utf8
         $vpxArgs = "-PrefPath `"$crd\pref`" -Ini `"$crd\test.ini`" -CaptureAttract `"$crd\capture.json`""
      }
      $smiArgs = "--query-gpu=timestamp,pstate,clocks.gr,clocks.mem,utilization.gpu,power.draw,temperature.gpu --format=csv,nounits -l 1 -f `"$crd\gpu.csv`""
      @(
         "`$env:AT_SHARD = '0'; `$env:AT_SHARDS = '1'; `$env:AT_VPW = ''; `$env:AT_SUITE = ''; `$env:AT_SCENARIO = ''; `$env:AT_LAMPSHOW = '$($p.Lamps)'"
         "Set-Location (Split-Path $(& $q $Exe))"
         "`$p = Start-Process -FilePath $(& $q $Exe) -ArgumentList $(& $q $vpxArgs) -PassThru"
         "`"started pid `$(`$p.Id) `$(Get-Date -Format o)`" | Set-Content $(& $q "$crd\launcher.log")"
         "`$g = Start-Process -FilePath nvidia-smi.exe -ArgumentList $(& $q $smiArgs) -WindowStyle Hidden -PassThru"
         "if (-not `$p.WaitForExit($(($p.Seconds + 60) * 1000))) { Stop-Process -Id `$p.Id -Force; 'watchdog closed it' | Add-Content $(& $q "$crd\launcher.log") }"
         "Stop-Process -Id `$g.Id -Force -ErrorAction SilentlyContinue"
         "'launcher done' | Add-Content $(& $q "$crd\launcher.log")"
      ) | Set-Content -LiteralPath (Join-Path $rd 'launch.ps1') -Encoding utf8
      "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$crd\launch.ps1`"`r`n" | Set-Content -LiteralPath (Join-Path $rd 'launch.cmd') -Encoding ascii -NoNewline

      if (Stop-CabForGary (Get-CabVpx)) { throw 'Gary is playing' }
      $lock = Get-CabLock; if (-not $lock -or -not $lock.Live -or -not $lock.Shared) { throw 'the cabinet lock is gone: not launching' }
      schtasks /create /s $c.Cabinet /tn $r.PmName /tr "`"$crd\launch.cmd`"" /sc once /st 23:59 /ru Owner /it /f | Out-Null
      if ($LASTEXITCODE) { throw "schtasks /create failed ($LASTEXITCODE)" }
      schtasks /run /s $c.Cabinet /tn $r.PmName | Out-Null; $rc = $LASTEXITCODE
      schtasks /delete /s $c.Cabinet /tn $r.PmName /f | Out-Null
      if ($rc) { throw "schtasks /run failed ($rc)" }
      for ($n = 0; $n -lt 60 -and -not $r.Pid; $n++) {
         Start-Sleep -Milliseconds 500
         $all = @(Get-CabVpx); if (Stop-CabForGary $all) { throw 'Gary is playing' }
         $m = @($all | Where-Object { $_.CommandLine.Contains("$crd\") }); if ($m.Count) { $r.Pid = $m[0].ProcessId; $r.Start = Get-Date }
      }
      if (-not $r.Pid) { throw "$($p.Name) did not start within 30 s (see $rd\launcher.log)" }
      # from the first second: the lamp show starts 3 s into the table. The report cuts the scenes out by the log's clock
      if (-not $p.Still) { $r.PmPid = Invoke-CabCmd "$PresentMon --session_name `"$($r.PmName)`" --process_id $($r.Pid) --timed $($p.Seconds - 6) --terminate_after_timed --no_console_stats --date_time --output_file `"$crd\presentmon.csv`"" }
      "$(Get-Date -Format HH:mm:ss) $($p.Name): pid $($r.Pid), $(if ($p.Still) { 'still' } else { "$($p.Seconds) s" })"
      while (((Get-Date) - $r.Start).TotalSeconds -lt $p.Seconds) {
         Start-Sleep $(if ($p.Still) { 1 } else { 2 })
         $all = @(Get-CabVpx); if (Stop-CabForGary $all) { throw 'Gary is playing' }
         if (-not @($all | Where-Object ProcessId -eq $r.Pid).Count) { if (-not $p.Still) { "  $($p.Name) ended by itself after $([int]((Get-Date) - $r.Start).TotalSeconds) s" }; break }
      }
      Get-CabVpx | Where-Object { $_.ProcessId -eq $r.Pid -and (Test-CabMine $_) } | ForEach-Object { Close-CabProcess $_ }
      for ($n = 0; $n -lt 20 -and "$(Get-Content -LiteralPath (Join-Path $rd 'launcher.log') -Raw -ErrorAction SilentlyContinue)" -notmatch 'launcher done'; $n++) { Start-Sleep -Milliseconds 500 }
      $dst = New-Item -ItemType Directory (Join-Path $out $p.Name)
      foreach ($f in @(if ($p.Still) { 'still.webp' } else { 'presentmon.csv' }) + 'gpu.csv', 'test.ini', 'pref\vpinball.log', 'launcher.log', "$($p.Vpx.BaseName).ini", "$($p.Vpx.BaseName).nix") { if (Test-Path -LiteralPath (Join-Path $rd $f)) { Copy-Item -LiteralPath (Join-Path $rd $f) $dst } else { "  missing: $f" } }
      if ($p.Still -and (Test-Path "$dst\still.webp")) { python -I -c "import sys; from PIL import Image; im = Image.open(sys.argv[1]).convert('RGB'); im.rotate(-90, expand=True).save(sys.argv[2])" "$dst\still.webp" "$dst\still.png" }   # his screen lies on its side: turned upright
   }
} finally {
   if ($script:Cab -and $script:Cab.Runs.Count) {
      Stop-CabRuns   # every slot, VPX, launcher, PresentMon and junction of this id; then the NVRAM check
      $rest = @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -Filter "Name = 'nvidia-smi.exe'" | Where-Object { "$($_.CommandLine)".Contains("$($script:Cab.CabDir)\") })
      $rest | ForEach-Object { Close-CabProcess $_ }
      $script:Cab.Report | ForEach-Object { "cabinet: $_" }
   } else { foreach ($g in $got) { $null = Exit-CabSlot $g } }
   "slots still mine: $(@(Get-SlotClaims 'cab' | Where-Object { $_.Claim.pid -eq $PID }).Count)"
   foreach ($g in $guard) { "{0} {1}  {2}" -f $(if ((Get-FileHash -LiteralPath $g).Hash -eq $hash0[$g]) { 'unchanged' } else { 'CHANGED  ' }), $hash0[$g].Substring(0, 12), $g }
}
python -X utf8 (Join-Path $PSScriptRoot 'speed_report.py') $out $(if ($Plan) { '--phases' })
