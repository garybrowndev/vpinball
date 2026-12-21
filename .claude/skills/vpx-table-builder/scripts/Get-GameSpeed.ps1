# Game speed of one play-test copy: game seconds (the harness's "AT n s" lines) per wall-clock second (the log's own
# timestamps), per minute of wall clock. 1.00 = full speed; below ~0.9 the copy is CPU-starved. Play-Test.ps1 prints it
# per run; also usable on its own:  pwsh -File Get-GameSpeed.ps1 -Log build\r76\cab1\run0\at.log
# The harness restarts its game clock on a new game, so a step whose game time goes back (or jumps) is skipped.
# This is VPX's own game clock. VPMU's emulated Stern CPU can lag behind it while VPX keeps up (cabinet, 4 copies,
# 2026-12-21: game speed 1.00, VPMU 0.80), so Play-Test prints both; a copy needs both at ~1.00.
# Times past 999 s are written "1,033.52" (lesson 47).
param([Parameter(Mandatory)][string]$Log, [int]$SkipSeconds = 30)   # the first 30 s are table and ROM boot
$rx = '^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) .*''AT ([\d,]+\.\d+)s '
$pts = foreach ($m in (Select-String -LiteralPath $Log -Pattern $rx)) {
   [pscustomobject]@{ W = [datetime]::ParseExact($m.Matches[0].Groups[1].Value, 'yyyy-MM-dd HH:mm:ss.fff', $null); G = [double]($m.Matches[0].Groups[2].Value -replace ',', '') }
}
if (@($pts).Count -lt 2) { return [pscustomobject]@{ Minutes = @(); Overall = [double]::NaN } }
$start = $pts[0].W.AddSeconds($SkipSeconds)
$bins = @{}; $tg = 0.0; $tw = 0.0
for ($i = 1; $i -lt $pts.Count; $i++) {
   $dw = ($pts[$i].W - $pts[$i - 1].W).TotalSeconds; $dg = $pts[$i].G - $pts[$i - 1].G
   if ($pts[$i - 1].W -lt $start -or $dw -le 0 -or $dg -lt 0 -or $dg -gt 3 * $dw + 1) { continue }
   $b = [int][Math]::Floor(($pts[$i].W - $start).TotalSeconds / 60)
   if (-not $bins[$b]) { $bins[$b] = @(0.0, 0.0) }
   $bins[$b][0] += $dg; $bins[$b][1] += $dw; $tg += $dg; $tw += $dw
}
[pscustomobject]@{
   Minutes = @($bins.Keys | Sort-Object | Where-Object { $bins[$_][1] -ge 20 } | ForEach-Object { '{0:N2}' -f ($bins[$_][0] / $bins[$_][1]) })
   Overall = if ($tw) { '{0:N2}' -f ($tg / $tw) } else { 'n/a' }
}
