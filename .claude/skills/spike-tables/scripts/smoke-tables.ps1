param(
   [Parameter(Mandatory)][string[]]$Tables,   # table base names (no .vpx), as they sit in the cabinet's Tables folder
   [int]$Wait = 40,                          # seconds in attract mode before reading the log (50 for big tables like Rush)
   [string]$Cabinet = 'virtualpin',
   [string]$CabTablesDir = 'D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables',   # cabinet-local path
   [string]$Exe = 'VPinballX_BGFX64_BH.exe',
   [string]$Log = 'Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log',
   [string]$Dumps = 'Z:\Dumps'               # cabinet C:\Dumps seen from SERVER; the launcher .cmd is written here
)
# Attract-mode load check. For each table: launch it on the cabinet's desktop (session 1, via a one-shot scheduled task),
# wait, read only the NEW part of vpinball.log, report backend / startup / ROM running / still alive / script errors, close it.
# Never run this while Gary is playing or while another session uses the cabinet: it kills VPX.
$c = New-CimSession -ComputerName $Cabinet -SessionOption (New-CimSessionOption -Protocol Dcom)
$cabDumps = 'C:\' + ($Dumps -replace '^[A-Za-z]:\\', '')
foreach ($t in $Tables) {
   $before = (Get-Item $Log).Length
   Set-Content (Join-Path $Dumps 'pm-launch.cmd') "@echo off`r`ncd /d `"C:\Visual Pinball`"`r`nstart `"`" $Exe -minimized -play `"$CabTablesDir\$t.vpx`"" -Encoding ascii
   schtasks /create /s $Cabinet /tn ClaudeSmoke /tr "$cabDumps\pm-launch.cmd" /sc once /st 23:59 /ru Owner /it /f | Out-Null
   schtasks /run /s $Cabinet /tn ClaudeSmoke | Out-Null
   Start-Sleep $Wait
   schtasks /delete /s $Cabinet /tn ClaudeSmoke /f | Out-Null
   # The log can be truncated when VPX starts; if it shrank, read from the top.
   $len = (Get-Item $Log).Length; if ($len -lt $before) { $before = 0 }
   $fs = [IO.File]::Open($Log, 'Open', 'Read', 'ReadWrite'); $fs.Seek($before, 'Begin') | Out-Null
   $new = (New-Object IO.StreamReader($fs)).ReadToEnd() -split "`n"; $fs.Close()
   $m = $new | Select-String 'BGFX initialized using (\S+ \S+)' | Select-Object -First 1
   $backend = if ($m) { $m.Matches[0].Groups[1].Value } else { '' }
   $started = [bool]($new | Select-String 'Startup done')
   $errs = $new | Select-String ' error on line |Script error' | ForEach-Object { $_.Line.Substring([Math]::Min(24, $_.Line.Length)).Trim() }
   # 'the machine runs' / 'Game found' = VPMU; PinMAME (Spike 1, classic) tables log neither, so rom=False is normal for them.
   $runs = [bool]($new | Select-String 'the machine runs|Game found')
   $alive = [bool](Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -eq $Exe)
   '{0,-62} backend={1,-12} startup={2,-5} rom={3,-5} alive={4,-5} scriptErrors={5}' -f $t.Substring(0, [Math]::Min(62, $t.Length)), $backend, $started, $runs, $alive, (@($errs).Count)
   $errs | Select-Object -First 3 | ForEach-Object { "    $_" }
   Get-CimInstance -CimSession $c Win32_Process | Where-Object Name -eq $Exe | ForEach-Object { Invoke-CimMethod -CimSession $c -InputObject $_ -MethodName Terminate | Out-Null }
   Start-Sleep 4
}
