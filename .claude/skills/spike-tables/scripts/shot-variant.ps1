param(
   [Parameter(Mandatory)][string]$Table,     # table base name (no .vpx)
   [Parameter(Mandatory)][string]$Label,     # screenshot name: <Dumps>\shots\<Label>.png
   [string]$Extra = '',                      # temporary ini lines: "Section|Key = Value;Section|Key = Value"
   [string]$Cabinet = 'virtualpin',
   [string]$TablesDir = '\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',
   [string]$CabTablesDir = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',
   [string]$Exe = 'VPinballX_BGFX64_BH.exe',
   [string]$Dumps = 'Z:\Dumps'
)
# Image-quality A/B: apply $Extra to the table's .ini, launch in attract mode, screenshot the playfield after 45 s,
# close VPX, restore the .ini. Compare crops of several runs at 1:1 (lamp differences in attract mode are not the setting).
# Kills VPX on the cabinet: never while Gary plays or another session uses the cabinet.
$ErrorActionPreference = 'Stop'
$ini = "$TablesDir\$Table.ini"; $had = Test-Path -LiteralPath $ini
if ($had) { Copy-Item -LiteralPath $ini "$ini.pre-shot" -Force }
if ($Extra) { $lines = [System.Collections.Generic.List[string]]@(); if ($had) { $lines.AddRange([string[]](Get-Content -LiteralPath $ini)) }
   foreach ($kv in ($Extra -split ';')) { $sec, $line = $kv -split '\|', 2; $i = $lines.IndexOf("[$sec]"); if ($i -lt 0) { $lines.Add("[$sec]"); $lines.Add($line) } else { $lines.Insert($i + 1, $line) } }
   Set-Content -LiteralPath $ini $lines -Encoding ascii }
$cabDumps = 'C:\' + ($Dumps -replace '^[A-Za-z]:\\', '')
Copy-Item (Join-Path $PSScriptRoot 'shot.ps1') (Join-Path $Dumps 'shot.ps1') -Force
Set-Content (Join-Path $Dumps 'pm-launch.cmd') "@echo off`r`ncd /d `"C:\Visual Pinball`"`r`nstart `"`" $Exe -minimized -play `"$CabTablesDir\$Table.vpx`"" -Encoding ascii
Set-Content (Join-Path $Dumps 'shot-run.cmd') "powershell -NoProfile -ExecutionPolicy Bypass -File $cabDumps\shot.ps1 $Label" -Encoding ascii
$c = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
schtasks /create /s $Cabinet /tn ClaudePmRun /tr "$cabDumps\pm-launch.cmd" /sc once /st 23:59 /ru Owner /it /f | Out-Null; schtasks /run /s $Cabinet /tn ClaudePmRun | Out-Null
Start-Sleep 45
schtasks /create /s $Cabinet /tn ClaudeShot /tr "$cabDumps\shot-run.cmd" /sc once /st 23:59 /ru Owner /it /f | Out-Null; schtasks /run /s $Cabinet /tn ClaudeShot | Out-Null
Start-Sleep 10
schtasks /delete /s $Cabinet /tn ClaudePmRun /f | Out-Null; schtasks /delete /s $Cabinet /tn ClaudeShot /f | Out-Null
Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -eq $Exe | ForEach-Object { Invoke-CimMethod -CimSession $c -InputObject $_ -MethodName Terminate | Out-Null }
Start-Sleep 3
if ($had) { Copy-Item -LiteralPath "$ini.pre-shot" $ini -Force; Remove-Item -LiteralPath "$ini.pre-shot" } elseif (Test-Path -LiteralPath $ini) { Remove-Item -LiteralPath $ini }
"$Label : " + (Test-Path (Join-Path $Dumps "shots\$Label.png"))
