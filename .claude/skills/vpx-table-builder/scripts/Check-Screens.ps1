# What does the installed table show on the cabinet's real screens, with the real game? The last check after Install-Cabinet.ps1.
#   pwsh -File Check-Screens.ps1 -Title ehoh -Rev r217m73              (about 90 s on the cabinet; waits for it by itself)
#   pwsh -File Check-Screens.ps1 -Title ehoh -Rev r217m73 -DryRun      all checks before the start and the settings; starts nothing
#   pwsh -File Check-Screens.ps1 -Title ehoh -Judge <result folder>    judges the results of a run once more, without the cabinet
# It starts the table with its own launcher's line and looks at three moments: attract mode, just after Start, ball in play
# (twice). One more picture, of the playfield 8 s after the start while the ROM boots, is only there to look at.
# PASS (exit 0) only when all of this holds; else each miss is named and the exit code is 1 (2: Gary started a table):
#   screens   at 240 points of each screen, at every moment, the window on top is ours: the player on the playfield screen,
#             B2S Server on the backglass screen (when the build has a .directb2s), the score view on the LCD
#   moves     the LCD changes; the backglass' speaker lights change (when backglass.json has "lights": true); the playfield changes
#   game      coins, Start and the shooter go in as real key presses, and the ROM answers with coils it didn't fire before
#   log       this run's vpinball.log has no script error and no dialog (Review-RunLogs.ps1)
#   end       a normal close leaves neither VPX nor B2S Server running
#   files     the installed files are the build's, and every file of Gary's is as before (hash before and after)
# The table runs from its installed place, with its own files. Settings and VPX's folder (log) are copies in a new folder below
# builder-tests, as in Measure-Speed.ps1. In the copy of his settings: sound off, and all output plugins off (a started game
# would fire the contactors and the shaker). So sound and DOF are not checked here.
# One file of his is written meanwhile, as by every game: the ROM's NVRAM. VPMU takes the pinmame folder beside the table, before
# any PinMAMEPath (seen 2026-12-22), so a folder of its own is not possible here. It is backed up first, and put back twice over:
# by the script on the cabinet as soon as the table is closed (also when SERVER has died), and by this one, which checks the hash.
# Gary goes first: it waits while VPX runs, and closes its own table at once when another one starts.
# While the ball waits in the shooter lane the speaker lights are dark: the game does that (its recording shows the same).
# The pictures show the maker's artwork: they stay on SERVER, never in git.
param(
   [Parameter(Mandatory)][string]$Title,
   [string]$Rev,
   [string]$Out,                # default: <work>\review\<version>-screens, e.g. m73-screens. New folders only
   [string]$Judge,
   [int]$Coins = 4,             # as the test harness (4 on the first coin switch make a credit)
   [int]$Attract = 28,          # seconds after the start: the ROM has booted and shows its attract mode
   [int]$WaitMinutes = 45,
   [string]$Work = 'F:\Spike2\builder',
   [string]$CabTables = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',    # cabinet-local
   [string]$CabPref = 'C:\Users\Owner\AppData\Roaming\VPinballX\10.9',                               # cabinet-local
   [string]$Root = 'C:\Visual Pinball\Spike2\builder-tests',                                         # cabinet-local
   [string]$Spike = 'Z:\Visual Pinball\Spike2',
   [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot
$s = Get-Content (Join-Path $skill "titles\$Title\spec.json") -Raw | ConvertFrom-Json

# --- the verdict, from the files of a result folder alone
function Get-Verdict([string]$Dir) {
   $bad = [Collections.Generic.List[string]]::new(); $say = [Collections.Generic.List[string]]::new()
   $job = Get-Content -LiteralPath (Join-Path $Dir 'job.json') -Raw | ConvertFrom-Json
   $files = Get-Content -LiteralPath (Join-Path $Dir 'files.json') -Raw | ConvertFrom-Json
   $cj = Join-Path $Dir 'cab.json'
   if (-not (Test-Path -LiteralPath $cj)) { $bad.Add('the run left no results (cab.json)'); return [pscustomobject]@{ Bad = $bad; Say = $say } }
   $c = Get-Content -LiteralPath $cj -Raw | ConvertFrom-Json -DateKind String
   if ($c.error) { $bad.Add("the run stopped: $($c.error)") }
   $moments = 'attract', 'start', 'play', 'play2'
   foreach ($m in $moments) {
      $shot = @($c.shots | Where-Object name -eq $m)[0]
      if (-not $shot) { $bad.Add("no picture of '$m'"); continue }
      foreach ($q in $job.screens) {
         $t = @($shot.top | Where-Object screen -eq $q.name)[0]
         $ours = [int](@($t.windows | Where-Object { $_.window -like $q.ours }) | Measure-Object points -Sum).Sum
         $all = [int]($t.windows | Measure-Object points -Sum).Sum
         if ($all -lt 240 -or $ours -ne $all) { $bad.Add("$($q.name) screen, ${m}: ours at $ours of 240 points; also $((@($t.windows | Where-Object { $_.window -notlike $q.ours }) | ForEach-Object { "$($_.window) ($($_.points))" }) -join ', ')") }
      }
      $say.Add("${m}: $($shot.at) s after the start, $(@($job.screens).Count) screens looked at")
   }
   foreach ($m in 'attract', 'start', 'ball waits', 'play') {
      $rows = @($c.looks | Where-Object name -eq $m | ForEach-Object { $_.rows })
      $lit = @($rows.spots | Sort-Object -Unique).Count; $lcd = @($rows.lcd | Sort-Object -Unique).Count
      $say.Add("${m}: $($rows.Count) looks, $(if (@($job.spots).Count) { "$lit different pictures of the speaker lights, " })$lcd of the LCD")
      if ($m -in 'attract', 'play') {
         if ($lcd -lt 2) { $bad.Add("the LCD stood still in '$m' ($($rows.Count) looks)") }
         if (@($job.spots).Count -and $lit -lt 2) { $bad.Add("the speaker lights on the backglass did not change in '$m' ($($rows.Count) looks)") }
      }
   }
   $keys = @($c.keys)
   if ($keys.Count -ne $job.coins + 2) { $bad.Add("$($keys.Count) of $($job.coins + 2) keys pressed") }
   $keys | Where-Object error | ForEach-Object { $bad.Add("key $($_.name): $($_.error)") }
   $ch = $null
   try { $ch = python -X utf8 (Join-Path $PSScriptRoot 'check_screens.py') $Dir | ConvertFrom-Json } catch { }
   if ($LASTEXITCODE -or -not $ch) { $bad.Add('the pictures could not be read (check_screens.py)') }
   else {
      $say.Add("playfield pixels that changed: $(($ch.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value) %" }) -join ', ')")
      if (-not @($ch.PSObject.Properties | Where-Object Value -gt 0).Count) { $bad.Add('the playfield is the same picture at every moment') }
   }
   # the ROM's side: VPMU logs the coils and switches it saw after 1, 5, 15, 30 and 60 s, and then every minute
   $log = Join-Path $Dir 'vpinball.log'
   if (-not (Test-Path -LiteralPath $log)) { $bad.Add('no vpinball.log of this run') }
   else {
      $before, $after, $sw = @(), @(), @()
      foreach ($l in Get-Content -LiteralPath $log) {
         if ($l -notmatch '^(\S+ \S+) .*?(solenoid pulses|switch closures): (.*)$') { continue }
         $n = @([regex]::Matches($Matches[3], '(\d+)x\d+') | ForEach-Object { [int]$_.Groups[1].Value })
         $late = $c.start -and [string]::CompareOrdinal($Matches[1], $c.start) -gt 0
         if ($Matches[2] -like 'sol*') { if ($late) { $after += $n } else { $before += $n } } elseif ($late) { $sw += $n }
      }
      $new = @($after | Where-Object { $_ -notin $before } | Sort-Object -Unique)
      $say.Add("the ROM after Start: coils $($after -join ', '); switches $(@($sw | Sort-Object -Unique) -join ', ')")
      if (-not $new.Count) { $bad.Add('no new coil fired after Start: no game was played') }
      $review = & pwsh -NoProfile -File (Join-Path $PSScriptRoot 'Review-RunLogs.ps1') -RunDir $Dir 2>&1 | Out-String
      if ($LASTEXITCODE) { $bad.Add("the log shows a script error or a dialog:`n$($review.Trim())") } else { $say.Add('log of this run: no script error, no dialog') }
   }
   if ($null -eq $c.closed) { $bad.Add('the table was not closed the normal way') }
   elseif (@($c.left).Count) { $bad.Add("20 s after a normal close still running: $($c.left -join ', ')") }
   else { $say.Add("normal close: VPX and B2S Server gone after $($c.closed) s") }
   if (@($files.running).Count) { $bad.Add("running at the end: $($files.running -join ', ')") }
   foreach ($f in $files.guard) { if ($f.before -ne $f.after) { $bad.Add("changed by the run: $($f.path)$(if ($f.restored) { ' (put back from the backup, hash match)' })") } }
   if (-not @($files.guard | Where-Object { $_.before -ne $_.after }).Count) { $say.Add("$(@($files.guard).Count) files of the cabinet as before (SHA-256), $(@($files.build).Count) installed files are the build's; NVRAM: $($c.nv)") }
   foreach ($f in $files.build) { if ($f.build -ne $f.installed) { $bad.Add("not the file of $($job.rev): $($f.path)") } }
   foreach ($e in $files.errors) { $bad.Add($e) }
   [pscustomobject]@{ Bad = $bad; Say = $say; Gary = [bool]$c.gary }
}
function Write-Verdict([string]$Dir) {
   $v = Get-Verdict $Dir
   $l = @($v.Say) + @($v.Bad | ForEach-Object { "FAIL $_" }) + "screens: $(if ($v.Bad.Count) { 'FAIL' } else { 'PASS' })"
   $l | Set-Content -LiteralPath (Join-Path $Dir 'report.txt') -Encoding utf8
   $l; Get-ChildItem -LiteralPath $Dir -Filter 'all-*.png' | ForEach-Object FullName
   $script:code = if ($v.Gary) { 2 } elseif ($v.Bad.Count) { 1 } else { 0 }
}
if ($Judge) { Write-Verdict (Resolve-Path -LiteralPath $Judge).Path; exit $script:code }

# --- what to start, with what: everything is read, nothing assumed
if (-not $Rev) { throw '-Rev or -Judge' }
. (Join-Path $PSScriptRoot 'Cabinet-PlayTest.ps1')   # Connect-Cab, Get-CabVpx, Invoke-CabCmd, junctions, the lock's functions
$lock = Join-Path (Split-Path $skill) 'vpx-table-author\shared\scripts\Cabinet-Lock.ps1'; $me = 'vpx-table-builder:screens'
$place = Join-Path $Work $s.table.work_folder
$built = Get-ChildItem -LiteralPath (Join-Path $place "build\$Rev") -Filter '*.vpx' -File | Where-Object Name -notlike '*AUTOTEST*' | Select-Object -First 1
if (-not $built) { throw "no installable .vpx in $place\build\$Rev" }
$stem = $built.BaseName
$tables = '\\virtualpin\' + ($CabTables -replace '^([A-Za-z]):', '$1$')
$same = @(foreach ($e in 'vpx', 'ini', 'nix', 'directb2s') {
   $a = Join-Path $built.DirectoryName "$stem.$e"; if (-not (Test-Path -LiteralPath $a)) { continue }
   $b = Join-Path $tables "$stem.$e"; if (-not (Test-Path -LiteralPath $b)) { throw "not installed: $b" }
   @{ path = $b; build = (Get-FileHash -LiteralPath $a).Hash; installed = (Get-FileHash -LiteralPath $b).Hash }
})
$bat = @(Get-ChildItem -LiteralPath $Spike -Filter 'Play *.bat' -File | Where-Object { [IO.File]::ReadAllText($_.FullName).Contains("\$stem.vpx`"") })
if ($bat.Count -ne 1) { throw "$($bat.Count) launchers for $stem.vpx in $Spike" }
$line = [IO.File]::ReadAllText($bat[0].FullName)
if ([regex]::Matches($line, ' -minimized -play ').Count -ne 1) { throw "the launcher looks different: $($bat[0].FullName)" }
$pref = $CabPref -replace '^C:', 'Z:'; $liveIni = Join-Path $pref 'VPinballX.ini'; $ini = Get-Content -LiteralPath $liveIni
function Get-IniValue([string]$Key) { $m = @($ini | Where-Object { $_ -match "^\s*$([regex]::Escape($Key))\s*=\s*(.*?)\s*$" }); if ($m.Count) { $null = $m[0] -match '=\s*(.*?)\s*$'; $Matches[1] } }
# a key as VPX's settings have it ("Key;34": an SDL scancode, i.e. USB's number) -> the PC keyboard's own code, which SendInput takes
$pc = @{ 40 = 0x1C; 41 = 0x01; 42 = 0x0E; 43 = 0x0F; 44 = 0x39; 45 = 0x0C; 46 = 0x0D }
foreach ($i in 0..9) { $pc[30 + $i] = 2 + $i }
$i = 0; foreach ($x in 0x1E, 0x30, 0x2E, 0x20, 0x12, 0x21, 0x22, 0x23, 0x17, 0x24, 0x25, 0x26, 0x32, 0x31, 0x18, 0x19, 0x10, 0x13, 0x1F, 0x14, 0x16, 0x2F, 0x11, 0x2D, 0x15, 0x2C) { $pc[4 + $i++] = $x }
$keys = @{}
foreach ($k in @{ coin = 'Credit1'; start = 'Start'; launch = 'LaunchBall' }.GetEnumerator()) {
   $v = Get-IniValue "Mapping.$($k.Value)"
   if ($v -notmatch 'Key;(\d+)' -or -not $pc[[int]$Matches[1]]) { throw "Mapping.$($k.Value) = '$v' in ${liveIni}: no key this script can press" }
   $keys[$k.Key] = @{ name = "$($k.Value) (Key;$($Matches[1]))"; scan = $pc[[int]$Matches[1]] }
}
# the screens, by their place on Windows' desktop: "LG 32 FHD [3840, 0]"
$screens = @(foreach ($q in @('playfield', 'PlayfieldDisplay', 'VPinball*: Visual Pinball Player*'), @('backglass', 'BackglassDisplay', 'B2SBackglassServer*: B2S Backglass Server*'), @('lcd', 'ScoreViewDisplay', 'VPinball*: Visual Pinball Score View*')) {
   if ($q[0] -eq 'backglass' -and -not (Test-Path -LiteralPath (Join-Path $built.DirectoryName "$stem.directb2s"))) { continue }
   $v = Get-IniValue $q[1]; if ($v -notmatch '\[(-?\d+), (-?\d+)\]') { throw "$($q[1]) = '$v' in $liveIni" }
   @{ name = $q[0]; x = [int]$Matches[1]; y = [int]$Matches[2]; ours = $q[2] }
})
$spots = @(); $bg = Join-Path $skill "titles\$Title\backglass.json"
$glass = @($screens | Where-Object { $_.name -eq 'backglass' })[0]
if ($glass -and (Test-Path -LiteralPath $bg)) {
   $z = python -X utf8 -c "import sys, json; sys.path.insert(0, sys.argv[1]); import backglass as B; g = B.Glass(sys.argv[2]); print(json.dumps([z['box'] for z in g.zones] if g.d.get('lights', True) else []))" $PSScriptRoot $bg
   if ($LASTEXITCODE) { throw "backglass.json can't be read: $z" }
   $spots = @($z | ConvertFrom-Json -NoEnumerate | ForEach-Object { foreach ($b in $_) { @{ x = $glass.x + $b[0] + [int]($b[2] / 2); y = $glass.y + $b[1] + [int]($b[3] / 2) } } })
}
$tag = if ($stem -match 'Claude M([\w.]+)$') { 'm' + ($Matches[1] -replace '\W') } else { $Rev }
if (-not $Out) { $Out = Join-Path $place "review\$tag-screens" }
if (-not $DryRun -and (Test-Path -LiteralPath $Out)) { throw "exists (-Out for another folder): $Out" }

# --- its own folder on the cabinet: a silent copy of the settings, VPX's plugins and scripts by junction, a backup of the NVRAM
$id = "screens-$($s.table.work_folder)-$Rev-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$there = "$Root\$id"; $dir = $there -replace '^C:', 'Z:'
function Set-IniKey([string[]]$Lines, [string]$Section, [string]$Key, [string]$Value) {   # as in Measure-Speed.ps1
   $l = [Collections.Generic.List[string]]$Lines; $sec = ''; $head = -1
   for ($i = 0; $i -lt $l.Count; $i++) {
      if ($l[$i] -match '^\s*\[(.+?)\]') { $sec = $Matches[1]; if ($sec -eq $Section -and $head -lt 0) { $head = $i } }
      elseif ($sec -eq $Section -and $l[$i] -match "^\s*$([regex]::Escape($Key))\s*=") { $l[$i] = "$Key = $Value"; return $l.ToArray() }
   }
   if ($head -ge 0) { $l.Insert($head + 1, "$Key = $Value") } else { $l.Add("[$Section]"); $l.Add("$Key = $Value") }
   $l.ToArray()
}
$quiet = Set-IniKey $ini 'Player' 'SoundVolume' '0'; $quiet = Set-IniKey $quiet 'Player' 'MusicVolume' '0'
foreach ($p in 'DOF', 'PinUpEvents', 'PUP', 'B2S', 'B2SLegacy', 'DMDUtil', 'RemoteControl') { $quiet = Set-IniKey $quiet "Plugin.$p" 'Enable' '0' }
$line = $line.Replace(' -minimized -play ', " -minimized -PrefPath `"$there\pref`" -Ini `"$there\quiet.ini`" -play ")
$rom = $s.table.rom; $nv = Join-Path $tables "pinmame\nvram\$rom.nv"
$guard = @($liveIni, $nv, $bat[0].FullName, (Join-Path $pref 'vpinball.log'), (Join-Path $tables 'B2STableSettings.xml')) + @($same | ForEach-Object { $_.path })
$job = [ordered]@{ title = $Title; rev = $Rev; stem = $stem; bat = "$there\launch.bat"; player = 'Visual Pinball Player'; attract = $Attract; coins = $Coins; keys = $keys; screens = $screens; spots = $spots; nv = "$CabTables\pinmame\nvram\$rom.nv" }
"table: $stem ($Rev)"; "launcher: $($bat[0].FullName)"; "pictures: $Out"
"screens: $(($screens | ForEach-Object { "$($_.name) at $($_.x),$($_.y)" }) -join '; '); speaker lights watched: $($spots.Count); keys: $(($keys.Values | ForEach-Object { $_.name }) -join ', ')"
$wrong = @($same | Where-Object { $_.build -ne $_.installed }); if ($wrong) { throw "the installed file is not the one of ${Rev}: $($wrong.path -join ', ')" }
if ($DryRun) {
   'settings that differ from his:'; Compare-Object $ini $quiet | ForEach-Object { "  $($_.SideIndicator) $($_.InputObject)" }
   ($line -split "`r?`n" | Where-Object { $_ -match '^start ' })
   $guard | ForEach-Object { "guarded: $_$(if (-not (Test-Path -LiteralPath $_)) { '   MISSING' })" }
   & $lock -Status; return
}

& $lock -Acquire -Owner $me -Purpose "the three screens of $stem, real game" -Minutes 8 -WaitMinutes $WaitMinutes
$files = @{ guard = @(); build = $same; running = @(); errors = @() }; $links = [ordered]@{ 'pref\plugins' = "$CabPref\plugins"; 'pref\scripts' = "$CabPref\scripts" }
$gary = $false; $script:Cab = [pscustomobject]@{ CabDir = $there }   # what Test-CabMine calls ours
try {
   New-Item -ItemType Directory $Out, (Join-Path $Out 'before'), $dir, "$dir\pref" | Out-Null
   $job | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $Out 'job.json') -Encoding utf8
   (Get-SlotSelf) + @{ server = $env:COMPUTERNAME; owner = $me } | ConvertTo-Json | Set-Content -LiteralPath "$dir\owner.json" -Encoding utf8   # Repair-CabOrphans: whose folder this is
   $files.guard = @($guard | ForEach-Object { @{ path = $_; before = (Get-FileHash -LiteralPath $_).Hash; after = ''; restored = $false } })
   foreach ($p in $liveIni, $nv) {   # the two files only the cabinet has
      Copy-Item -LiteralPath $p -Destination (Join-Path $Out 'before')
      if ((Get-FileHash -LiteralPath (Join-Path $Out "before\$(Split-Path $p -Leaf)")).Hash -ne (Get-FileHash -LiteralPath $p).Hash) { throw "the backup of $p differs" }
   }
   Copy-Item -LiteralPath $nv -Destination "$dir\nvram.before"
   $bom = [Text.UTF8Encoding]::new($true)   # Windows PowerShell 5.1 reads UTF-8 only with it
   [IO.File]::WriteAllText("$dir\cab.ps1", [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'Check-Screens-Cabinet.ps1')), $bom)
   [IO.File]::WriteAllText("$dir\job.json", ($job | ConvertTo-Json -Depth 6), $bom)
   [IO.File]::WriteAllText("$dir\launch.bat", $line); [IO.File]::WriteAllLines("$dir\quiet.ini", [string[]]$quiet)
   [IO.File]::WriteAllText("$dir\run.cmd", "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$there\cab.ps1`" -Dir `"$there`"`r`n")
   foreach ($l in $links.Keys) { $null = Invoke-CabCmd "cmd /c mklink /J `"$there\$l`" `"$($links[$l])`""; if (-not (Wait-CabPath (Join-Path $dir $l) $true)) { throw "junction $l not created in $dir" } }
   & $lock -Assert -Owner $me
   schtasks /create /s virtualpin /tn $id /tr "`"$there\run.cmd`"" /sc once /st 23:59 /ru Owner /it /f | Out-Null
   if ($LASTEXITCODE) { throw "schtasks /create failed ($LASTEXITCODE)" }
   schtasks /run /s virtualpin /tn $id | Out-Null; $rc = $LASTEXITCODE
   schtasks /delete /s virtualpin /tn $id /f | Out-Null
   if ($rc) { throw "schtasks /run failed ($rc)" }
   "$(Get-Date -Format HH:mm:ss) started"
   $t = Get-Date; $done = $false
   while (-not $done -and ((Get-Date) - $t).TotalSeconds -lt $Attract + 120) {
      Start-Sleep 2
      if (@(Get-CabVpx | Where-Object { -not (Test-CabMine $_) }).Count) { $gary = $true; break }
      $done = (Test-Path -LiteralPath "$dir\cab.txt") -and (Select-String -LiteralPath "$dir\cab.txt" -Pattern 'script done' -Quiet)
   }
   if (-not $done -and -not $gary) { $files.errors += 'the script on the cabinet did not finish in time' }
} catch { $files.errors += "$_" } finally {
   $err = { param($w, $body) try { & $body } catch { $files.errors += "${w}: $_" } }
   & $err 'closing' {   # only what belongs to this run: the table, its launcher and script, and a B2S Server that its table started
      $all = @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -ErrorAction Stop)
      $mine = @($all | Where-Object { "$($_.CommandLine)".Contains("$there\") }); $kids = @($all | Where-Object { $_.Name -like 'B2S*' -and $_.ParentProcessId -in @($mine | Where-Object Name -like 'VPinball*').ProcessId })
      $files.running = @($mine + $kids | ForEach-Object Name); $mine + $kids | ForEach-Object { Close-CabProcess $_ }
      if ($files.running.Count) { Start-Sleep 3 }
      if (-not $gary) { $files.running = @($files.running) + @(Get-CimInstance -CimSession (Connect-Cab) Win32_Process -Filter "Name LIKE 'B2S%' OR Name LIKE 'VPinball%'" | ForEach-Object Name) }
      if (@(Get-CabVpx | Where-Object { -not (Test-CabMine $_) }).Count) { $script:gary = $gary = $true }
   }
   foreach ($g in $files.guard) {
      & $err $g.path {
         $g.after = (Get-FileHash -LiteralPath $g.path).Hash
         if ($g.after -ne $g.before -and $g.path -in $liveIni, $nv -and -not $gary) {   # never over a game of his
            $b = Join-Path $Out "before\$(Split-Path $g.path -Leaf)"; Copy-Item -LiteralPath $b -Destination "$($g.path).restore"; Move-Item -LiteralPath "$($g.path).restore" -Destination $g.path -Force
            $g.restored = (Get-FileHash -LiteralPath $g.path).Hash -eq $g.before
         }
      }
   }
   & $err 'results' {
      if (Test-Path -LiteralPath $dir) {
         Get-ChildItem -LiteralPath $dir -File | Where-Object { $_.Extension -eq '.png' -or $_.Name -in 'cab.txt', 'cab.json' } | Copy-Item -Destination $Out
         if (Test-Path -LiteralPath "$dir\pref\vpinball.log") { Copy-Item -LiteralPath "$dir\pref\vpinball.log" -Destination $Out }
         $clear = $true; foreach ($l in $links.Keys) { if (-not (Remove-CabJunction (Join-Path $dir $l))) { $clear = $false; $files.errors += "junction still there: $there\$l" } }
         # the folder goes only when no link is left in it: deleting through one would delete his plugins or ROMs
         if ($clear -and -not @($links.Keys | Where-Object { Test-Path -LiteralPath (Join-Path $dir $_) }).Count) { Remove-Item -LiteralPath $dir -Recurse -Force -Confirm:$false }
      }
   }
   & $err 'lock' { & $lock -Release -Owner $me }
   if ($gary) { $files.errors += 'Gary started a table: this one was closed at once' }
   if (Test-Path -LiteralPath $Out) { $files | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $Out 'files.json') -Encoding utf8 }
}
Write-Verdict $Out
exit $(if ($gary) { 2 } else { $script:code })
