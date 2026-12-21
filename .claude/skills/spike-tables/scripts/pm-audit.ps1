param(
   [Parameter(Mandatory)][string]$Table,     # table base name (no .vpx)
   [Parameter(Mandatory)][string]$Label,     # output name: <Dumps>\pm\a-<Label>.csv
   [string]$Extra = '',                      # temporary ini lines: "Section|Key = Value;Section|Key = Value"
   [int]$Seconds = 30,
   [string]$Cabinet = 'virtualpin',
   [string]$TablesDir = '\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',
   [string]$CabTablesDir = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',
   [string]$Exe = 'VPinballX_BGFX64_BH.exe',
   [string]$Dumps = 'Z:\Dumps',
   [string]$PresentMon = 'C:\Tools\PresentMon\PresentMon.exe'   # cabinet-local path (Intel PresentMon, signed)
)
# One measured run (the jitter A/B tool). The table's own .ini gets $Extra on top of its saved original, the table runs in
# attract mode, PresentMon records $Seconds, VPX is closed and the .ini is put back exactly (or removed if there was none).
# Prints the playfield line (frame pacing, animation error, GPU busy) and, when a second window exists (LCD/DMD score
# window), how long that window's Present call blocks. Attract mode is enough: it reproduces in-play jitter.
# Kills VPX on the cabinet: never while Gary plays or another session uses the cabinet.
$ErrorActionPreference = 'Stop'
$ini = "$TablesDir\$Table.ini"; $bak = "$ini.pre-audit"; $absent = "$ini.pre-audit-absent"
if (-not (Test-Path -LiteralPath $bak) -and -not (Test-Path -LiteralPath $absent)) {
   if (Test-Path -LiteralPath $ini) { Copy-Item -LiteralPath $ini $bak } else { Set-Content -LiteralPath $absent '' }
}
$lines = [System.Collections.Generic.List[string]]@()
if (Test-Path -LiteralPath $bak) { $lines.AddRange([string[]](Get-Content -LiteralPath $bak)) }
foreach ($kv in ($Extra -split ';' | Where-Object { $_ })) {
   $sec, $line = $kv -split '\|', 2
   $i = $lines.IndexOf("[$sec]")
   if ($i -lt 0) { $lines.Add(''); $lines.Add("[$sec]"); $lines.Add($line) } else { $lines.Insert($i + 1, $line) }
}
if ($lines.Count) { Set-Content -LiteralPath $ini -Value $lines -Encoding ascii } elseif (Test-Path -LiteralPath $ini) { Remove-Item -LiteralPath $ini }
$cabDumps = 'C:\' + ($Dumps -replace '^[A-Za-z]:\\', '')
New-Item -ItemType Directory -Force (Join-Path $Dumps 'pm') | Out-Null
Set-Content (Join-Path $Dumps 'pm-launch.cmd') "@echo off`r`ncd /d `"C:\Visual Pinball`"`r`nstart `"`" $Exe -minimized -play `"$CabTablesDir\$Table.vpx`"" -Encoding ascii
$c = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
schtasks /create /s $Cabinet /tn ClaudePmRun /tr "$cabDumps\pm-launch.cmd" /sc once /st 23:59 /ru Owner /it /f | Out-Null
schtasks /run /s $Cabinet /tn ClaudePmRun | Out-Null
Start-Sleep 35
schtasks /delete /s $Cabinet /tn ClaudePmRun /f | Out-Null
$p = Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -eq $Exe
if (-not $p) { "$Label : VPX not running" } else {
   Invoke-CimMethod -CimSession $c -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "$PresentMon --process_name $Exe --timed $Seconds --terminate_after_timed --no_console_stats --stop_existing_session --output_file $cabDumps\pm\a-$Label.csv" } | Out-Null
   Start-Sleep ($Seconds + 8)
   $p | ForEach-Object { Invoke-CimMethod -CimSession $c -InputObject $_ -MethodName Terminate | Out-Null }
   Start-Sleep 3
}
# Restore the table ini
if (Test-Path -LiteralPath $bak) { Copy-Item -LiteralPath $bak $ini -Force } elseif (Test-Path -LiteralPath $ini) { Remove-Item -LiteralPath $ini }
if (-not $p) { return }
$r = Import-Csv (Join-Path $Dumps "pm\a-$Label.csv")
$pct = { param($s, $q) if ($s.Count) { $s[[Math]::Min($s.Count - 1, [int]($s.Count * $q))] } else { [double]::NaN } }
$num = { param($g, $col) $g | Where-Object { $_.$col -ne 'NA' } | ForEach-Object { [double]$_.$col } | Sort-Object }
$groups = $r | Group-Object SwapChainAddress | Sort-Object Count -Descending
$pf = $groups[0].Group
$ae = & $num $pf 'MsAnimationError'; $dc = & $num $pf 'MsBetweenDisplayChange'; $gpu = & $num $pf 'MsGPUBusy'
$drop = ($pf | Where-Object MsUntilDisplayed -eq 'NA').Count
$out = "{0,-26} fps {1,5:N1} | display p99 {2,5:N2} max {3,5:N2} | dropped {4,3} | anim err p1/p99 {5,6:N2}/{6,5:N2} | GPU p50/p99 {7,5:N2}/{8,5:N2} | {9}" -f $Label, ($pf.Count / $Seconds), (& $pct $dc 0.99), $dc[-1], $drop, (& $pct $ae 0.01), (& $pct $ae 0.99), (& $pct $gpu 0.5), (& $pct $gpu 0.99), $pf[0].PresentMode
if ($groups.Count -gt 1) { $lcd = $groups[1].Group; $lp = & $num $lcd 'MsInPresentAPI'; $out += " | 2nd window {0} fps, present p90 {1:N2} ({2})" -f [int]($lcd.Count / $Seconds), (& $pct $lp 0.9), $lcd[0].PresentMode }
$out
