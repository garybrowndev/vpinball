param([Parameter(Mandatory)][string]$Csv)
# Per-window summary of a PresentMon CSV (one row per swap chain: playfield, LCD/score window, ...).
# Read: AnimErr p1/p99 = how unevenly ball positions are sampled (the jitter you see); DisplayP99 = frame pacing on screen.
$r = Import-Csv $Csv
$r | Group-Object SwapChainAddress | ForEach-Object {
   $g = $_.Group
   $num = { param($col) $g | Where-Object { $_.$col -ne 'NA' } | ForEach-Object { [double]$_.$col } | Sort-Object }
   $disp = & $num 'MsBetweenDisplayChange'; $app = & $num 'MsBetweenAppStart'; $ae = & $num 'MsAnimationError'; $inp = & $num 'MsInPresentAPI'
   $pct = { param($s, $p) if ($s.Count) { $s[[Math]::Min($s.Count - 1, [int]($s.Count * $p))] } else { [double]::NaN } }
   $big = ($ae | Where-Object { [Math]::Abs($_) -gt 2 }).Count
   [pscustomobject]@{
      Swapchain = $_.Name; Frames = $g.Count; Mode = $g[0].PresentMode; Sync = $g[0].SyncInterval
      DisplayP50 = '{0:N2}' -f (& $pct $disp 0.5); DisplayP99 = '{0:N2}' -f (& $pct $disp 0.99)
      AppStartP1 = '{0:N2}' -f (& $pct $app 0.01); AppStartP99 = '{0:N2}' -f (& $pct $app 0.99)
      AnimErrP1 = '{0:N2}' -f (& $pct $ae 0.01); AnimErrP99 = '{0:N2}' -f (& $pct $ae 0.99)
      AnimErrOver2ms = if ($ae.Count) { '{0:P1}' -f ($big / $ae.Count) } else { 'NA' }
      PresentP90 = '{0:N2}' -f (& $pct $inp 0.9)
      Dropped = ($g | Where-Object MsUntilDisplayed -eq 'NA').Count
   }
} | Format-Table -AutoSize
