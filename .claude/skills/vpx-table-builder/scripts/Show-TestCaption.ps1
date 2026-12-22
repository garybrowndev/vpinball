# A small caption window under one running test copy: which test item is running (a plain sentence), the item number,
# and the time elapsed / left. Gary watches the SERVER screen during a play test and wants to see at a glance what each
# copy is doing (2026-12-21). It reads the copy's own vpinball.log (the AUTOTEST lines), so it shows what the test really
# does. Started and stopped by Play-Test.ps1 as a job (never a detached process); it also closes itself after -Seconds+60.
#   pwsh -NoProfile -STA -File Show-TestCaption.ps1 -Log <run>\pref\vpinball.log -Items <build>\test-items.json
#        -Run 0 -Runs 2 -Seconds 900 -X 20 -Y 900 -Width 360
param(
   [Parameter(Mandatory)][string]$Log,
   [Parameter(Mandatory)][string]$Items,
   [int]$Run = 0, [int]$Runs = 1, [int]$Seconds = 600,
   [int]$X = 20, [int]$Y = 900, [int]$Width = 360, [int]$Height = 150,
   [switch]$Suite   # a suite run (Play-Test -Suite): its items are the suite's, counted in suite_count
)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$desc = @{}; $total = 0
if (Test-Path $Items) {
   $j = Get-Content $Items -Raw | ConvertFrom-Json
   foreach ($l in $j.scenario_items, $j.items) { if ($l) { foreach ($p in $l.PSObject.Properties) { $desc[$p.Name] = $p.Value } } }
   $total = [math]::Ceiling($(if ($Suite -and $j.suite_count) { $j.suite_count } else { $j.count }) / [math]::Max(1, $Runs))   # each copy runs every Runs-th item (AT_SHARD)
}
$t0 = Get-Date
$state = @{ pos = 0L; item = 'starting the game (coins, START)'; n = 0; note = '' }

$f = New-Object Windows.Forms.Form
$f.FormBorderStyle = 'None'; $f.TopMost = $true; $f.ShowInTaskbar = $false; $f.StartPosition = 'Manual'
$f.Location = New-Object Drawing.Point($X, $Y); $f.Size = New-Object Drawing.Size($Width, $Height)
$f.BackColor = [Drawing.Color]::FromArgb(20, 24, 32)
$head = New-Object Windows.Forms.Label
$head.Dock = 'Top'; $head.Height = 22; $head.ForeColor = [Drawing.Color]::FromArgb(255, 200, 60)
$head.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $head.Padding = New-Object Windows.Forms.Padding(6, 3, 6, 0)
$body = New-Object Windows.Forms.Label
$body.Dock = 'Fill'; $body.ForeColor = [Drawing.Color]::White; $body.Font = New-Object Drawing.Font('Segoe UI', 9)
$body.Padding = New-Object Windows.Forms.Padding(6, 2, 6, 2)
$f.Controls.Add($body); $f.Controls.Add($head)

function Update-Caption {
   if (Test-Path $Log) {
      try {
         $fs = [IO.File]::Open($Log, 'Open', 'Read', 'ReadWrite')
         if ($fs.Length -lt $state.pos) { $state.pos = 0 }   # VPX rolled its 5 MB log over
         if ($fs.Length -gt $state.pos) {
            $fs.Seek($state.pos, 'Begin') | Out-Null
            $sr = New-Object IO.StreamReader($fs)
            $txt = $sr.ReadToEnd(); $state.pos = $fs.Length
            foreach ($m in [regex]::Matches($txt, "AT [\d.,]+s (ball placed on (.+?) at -?\d+,-?\d+|plunge: pulled (\d+) ms|fire ([LR]) with the ball (\d+)%|(TRAPPED|NOT BACK|STALL) ([^']*))")) {
               if ($m.Groups[2].Success) { $state.item = $m.Groups[2].Value; $state.n++; $state.note = '' }
               elseif ($m.Groups[3].Success) { $state.note = "plunger pulled $($m.Groups[3].Value) ms" }
               elseif ($m.Groups[4].Success) { $state.note = "fired: ball $($m.Groups[5].Value)% down the bat" }
               elseif ($m.Groups[6].Success) { $state.note = "!! $($m.Groups[6].Value) $($m.Groups[7].Value)" }
            }
         }
         $fs.Close()
      } catch { }
   }
   $el = (Get-Date) - $t0
   $left = [math]::Max(0, $Seconds - $el.TotalSeconds)
   $of = if ($total) { " of ~$total" } else { '' }
   $head.Text = 'Test copy {0} · item {1}{2} · {3:mm\:ss} run, ~{4} min left' -f ($Run + 1), $state.n, $of, $el, [math]::Ceiling($left / 60)
   $d = $desc[$state.item]; if (-not $d) { $d = $state.item }
   $body.Text = $d + $(if ($state.note) { "`n" + $state.note } else { '' })
   if ($el.TotalSeconds -gt $Seconds + 60) { $f.Close() }
}
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 1000; $timer.Add_Tick({ Update-Caption }); $timer.Start()
Update-Caption
[Windows.Forms.Application]::Run($f)
