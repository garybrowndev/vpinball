# Runs ON the cabinet, in Gary's desktop session, started by Check-Screens.ps1 (not by hand; Windows PowerShell 5.1).
# Starts the table, takes pictures of all screens in attract mode, after Start and with a ball in play, looks at what lies on
# top of each screen, watches the LCD and the backglass' speaker lights change, and closes the table the normal way.
# Keys go through SendInput, and only while the table's own window is in front. Any other VPX that appears is Gary's: this
# table is closed at once. Writes cab.txt (to read) and cab.json (for Check-Screens.ps1) into its own folder.
param([Parameter(Mandatory)][string]$Dir)
$log = Join-Path $Dir 'cab.txt'
$r = @{ screens = @(); shots = @(); looks = @(); keys = @(); start = ''; closed = $null; left = @(); nv = 'not looked at'; gary = $false; error = '' }
function Say($t) { Add-Content -LiteralPath $log -Value ('{0:HH:mm:ss.f} {1}' -f (Get-Date), $t) }
$vpx = 0
try {
$job = Get-Content -LiteralPath (Join-Path $Dir 'job.json') -Raw | ConvertFrom-Json
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class W {
  public struct R { public int L, T, Rt, B; }
  public struct P { public int X, Y; }
  delegate bool E(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern bool EnumWindows(E e, IntPtr p);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(P p);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int n);
  [StructLayout(LayoutKind.Sequential)] struct K { public ushort vk, sc; public uint fl, t; public IntPtr x; }
  [StructLayout(LayoutKind.Explicit, Size = 40)] struct I { [FieldOffset(0)] public uint type; [FieldOffset(8)] public K k; }
  [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, I[] i, int size);
  public static string Key(ushort sc, bool up) { var i = new I[1]; i[0].type = 1; i[0].k.sc = sc; i[0].k.fl = up ? 10u : 8u; return SendInput(1, i, 40) == 1 ? "" : "refused, Windows error " + Marshal.GetLastWin32Error() + " "; }
  public static string T(IntPtr h) { var s = new StringBuilder(300); GetWindowText(h, s, 300); return s.ToString(); }
  public static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
  public static List<object[]> All() { var l = new List<object[]>(); EnumWindows((h, _) => { int c = 0; DwmGetWindowAttribute(h, 14, out c, 4); if (IsWindowVisible(h) && c == 0) { R r; GetWindowRect(h, out r); if (r.Rt - r.L > 1 && r.B - r.T > 1) l.Add(new object[] { h, Pid(h), r.L, r.T, r.Rt - r.L, r.B - r.T, T(h) }); } return true; }, IntPtr.Zero); return l; }
  public static IntPtr At(int x, int y) { P p; p.X = x; p.Y = y; return GetAncestor(WindowFromPoint(p), 2); }
}
'@
[void][W]::SetProcessDPIAware()
$names = @{}
function PName($id) { if (-not $names["$id"]) { $names["$id"] = try { (Get-Process -Id $id -ErrorAction Stop).ProcessName } catch { "pid $id" } }; $names["$id"] }
function Guard {   # any VPX that isn't this one is Gary's: he goes first
   if (@(Get-Process -Name 'VPinball*' -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $vpx }).Count) { $r.gary = $true; throw 'another table was started: closing this one' }
}
function Until([double]$at) { while (((Get-Date) - $t0).TotalSeconds -lt $at) { Guard; Start-Sleep -Milliseconds 250 } }
function Grab($b) { $m = New-Object Drawing.Bitmap ([int]$b.w), ([int]$b.h); $g = [Drawing.Graphics]::FromImage($m); $g.CopyFromScreen([int]$b.x, [int]$b.y, 0, 0, $m.Size); $g.Dispose(); $m }

# a picture of every screen, and which window is on top at 20 x 12 points of it
function Shoot([string]$what) {
   Guard
   $f = [W]::GetForegroundWindow()
   $s = @{ name = $what; at = [Math]::Round(((Get-Date) - $t0).TotalSeconds, 1); front = "$(PName ([W]::Pid($f))): $([W]::T($f))"; top = @() }
   Say "--- $what, $($s.at) s after the start; in front: $($s.front)"
   foreach ($c in $job.screens) {
      $m = Grab $c; $m.Save((Join-Path $Dir "$what-$($c.name).png"), [Drawing.Imaging.ImageFormat]::Png); $m.Dispose()
      $top = @{}
      foreach ($yy in 0..11) { foreach ($xx in 0..19) { $h = [W]::At([int]($c.x + ($xx + .5) * $c.w / 20), [int]($c.y + ($yy + .5) * $c.h / 12)); $n = "$(PName ([W]::Pid($h))): $([W]::T($h))"; $top[$n] = 1 + [int]$top[$n] } }
      $l = @($top.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { @{ window = $_.Key; points = $_.Value } })
      $s.top += @{ screen = $c.name; windows = $l }
      Say "$($c.name) screen, on top at 240 points: $(($l | ForEach-Object { "$($_.points)x $($_.window)" }) -join ' | ')"
   }
   $r.shots += $s
}
# what moves, for some seconds: the middle of each speaker light on the backglass (average of 64 points), and 240 points of the LCD
function Look([string]$what, [double]$sec) {
   $a = Get-Date; $rows = @(); $lcd = $job.screens | Where-Object { $_.name -eq 'lcd' }
   while (((Get-Date) - $a).TotalSeconds -lt $sec) {
      Guard
      $spots = foreach ($p in $job.spots) {
         $m = Grab @{ x = $p.x - 20; y = $p.y - 20; w = 40; h = 40 }; $q = 0, 0, 0
         for ($yy = 2; $yy -lt 40; $yy += 5) { for ($xx = 2; $xx -lt 40; $xx += 5) { $c = $m.GetPixel($xx, $yy); $q[0] += $c.R; $q[1] += $c.G; $q[2] += $c.B } }
         $m.Dispose(); '{0:X2}{1:X2}{2:X2}' -f [int]($q[0] / 64), [int]($q[1] / 64), [int]($q[2] / 64)
      }
      $sig = ''
      if ($lcd) {
         $m = Grab $lcd; $sb = New-Object Text.StringBuilder
         foreach ($yy in 0..11) { foreach ($xx in 0..19) { $c = $m.GetPixel([int](($xx + .5) * $lcd.w / 20), [int](($yy + .5) * $lcd.h / 12)); [void]$sb.Append(('{0:X}{1:X}{2:X}' -f ($c.R -shr 4), ($c.G -shr 4), ($c.B -shr 4))) } }
         $m.Dispose(); $sig = $sb.ToString()
      }
      $rows += @{ at = [Math]::Round(((Get-Date) - $t0).TotalSeconds, 1); spots = ($spots -join ' '); lcd = $sig }
      Start-Sleep -Milliseconds 200
   }
   $r.looks += @{ name = $what; rows = $rows }
   Say "$what, $($rows.Count) looks in $sec s: $(@($rows | ForEach-Object { $_.spots } | Sort-Object -Unique).Count) different pictures of the speaker lights, $(@($rows | ForEach-Object { $_.lcd } | Sort-Object -Unique).Count) of the LCD"
}
function Press($key, [int]$hold = 120) {
   Guard
   $f = [W]::GetForegroundWindow(); $e = ''
   if ([W]::Pid($f) -ne $vpx -or [W]::T($f) -notlike "$($job.player)*") { $e = "not pressed: in front is $(PName ([W]::Pid($f))): $([W]::T($f))" }
   else { $e = [W]::Key([uint16]$key.scan, $false); Start-Sleep -Milliseconds $hold; $e += [W]::Key([uint16]$key.scan, $true) }
   $r.keys += @{ name = $key.name; error = "$e" }; Say "key $($key.name): $(if ($e) { $e } else { 'sent' })"
}

$all = @([Windows.Forms.Screen]::AllScreens | ForEach-Object { @{ device = $_.DeviceName; x = $_.Bounds.X; y = $_.Bounds.Y; w = $_.Bounds.Width; h = $_.Bounds.Height } })
$r.screens = $all; foreach ($s in $all) { Say "screen $($s.device) at $($s.x),$($s.y) $($s.w)x$($s.h)" }
foreach ($c in $job.screens) {   # VPinballX.ini knows a screen by its place; its size comes from Windows
   $s = $all | Where-Object { $_.x -eq $c.x -and $_.y -eq $c.y }
   if (-not $s) { throw "no screen at $($c.x),$($c.y) for the $($c.name)" }
   $c | Add-Member w $s.w -Force; $c | Add-Member h $s.h -Force
}
Guard
Say "launcher: $($job.bat)"
Start-Process -FilePath $env:ComSpec -ArgumentList "/c `"`"$($job.bat)`"`"" -WindowStyle Hidden
$t0 = Get-Date
while (-not $vpx -and ((Get-Date) - $t0).TotalSeconds -lt 20) {
   $vpx = [int](Get-CimInstance Win32_Process -Filter "Name LIKE 'VPinball%'" | Where-Object { "$($_.CommandLine)".Contains("$Dir\") } | Select-Object -First 1 -ExpandProperty ProcessId)
   if (-not $vpx) { Start-Sleep -Milliseconds 300 }
}
if (-not $vpx) { throw 'the table did not start within 20 s' }
Say "VPX is pid $vpx"
Until 8; $m = Grab ($job.screens | Where-Object { $_.name -eq 'playfield' }); $m.Save((Join-Path $Dir 'boot-playfield.png'), [Drawing.Imaging.ImageFormat]::Png); $m.Dispose(); Say '8 s after the start: a picture of the playfield while the ROM still boots (to look at, not judged)'
Until $job.attract; Shoot 'attract'; Look 'attract' 6
for ($i = 1; $i -le $job.coins; $i++) { Press $job.keys.coin; Start-Sleep -Milliseconds 600 }
Start-Sleep 1; $r.start = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss.fff'); Press $job.keys.start
Look 'start' 2; Shoot 'start'; Look 'ball waits' 4
Press $job.keys.launch 1500
Look 'play' 5; Shoot 'play'; Look 'play' 10; Shoot 'play2'
foreach ($w in [W]::All()) { Say "   window $(PName $w[1]) at $($w[2]),$($w[3]) $($w[4])x$($w[5]) $($w[6])" }
} catch { $r.error = "$($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))"; Say "ERROR $($r.error)" }
finally {
   try {
      # its backglass is a process of its own, started by the table: that one, not another table's
      $b2s = @(Get-CimInstance Win32_Process -Filter "Name LIKE 'B2S%'" | Where-Object { $vpx -and ($_.ParentProcessId -eq $vpx -or (-not $r.gary -and "$($_.CommandLine)".Contains($job.stem))) } | ForEach-Object { [int]$_.ProcessId })
      $mine = @($vpx) + $b2s | Where-Object { $_ }
      $w = if ($vpx) { [W]::All() | Where-Object { $_[1] -eq $vpx -and $_[6] -like "$($job.player)*" } | Select-Object -First 1 }
      if ($w -and -not $r.gary) {
         [void][W]::PostMessage($w[0], 0x10, [IntPtr]::Zero, [IntPtr]::Zero); $c = Get-Date
         while (((Get-Date) - $c).TotalSeconds -lt 20 -and @(Get-Process -Id $mine -ErrorAction SilentlyContinue).Count) { Start-Sleep -Milliseconds 200 }
         $r.closed = [Math]::Round(((Get-Date) - $c).TotalSeconds, 1)
      }
      $rest = @(if ($mine) { Get-Process -Id $mine -ErrorAction SilentlyContinue })
      $r.left = @($rest | ForEach-Object { $_.ProcessName }); $rest | Stop-Process -Force -ErrorAction SilentlyContinue
      Say "closed after $($r.closed) s; still there and stopped by force: $(if ($r.left) { $r.left -join ', ' } else { 'nothing' })"
      # the game wrote his NVRAM: the backup goes back in, unless he plays now (Check-Screens.ps1 looks at the hash once more)
      $h = { param($p) (Get-FileHash -LiteralPath $p).Hash }; $b = Join-Path $Dir 'nvram.before'
      if ($r.gary -or @(Get-Process -Name 'VPinball*' -ErrorAction SilentlyContinue).Count) { $r.nv = 'left alone: another table runs' }
      elseif ((& $h $job.nv) -eq (& $h $b)) { $r.nv = 'unchanged' }
      else {
         Copy-Item -LiteralPath $b -Destination "$($job.nv).restore"; Move-Item -LiteralPath "$($job.nv).restore" -Destination $job.nv -Force
         $r.nv = if ((& $h $job.nv) -eq (& $h $b)) { 'written by the game, the backup put back (hash match)' } else { 'NOT put back' }
      }
      Say "NVRAM: $($r.nv)"
   } catch { $r.error += " closing: $($_.Exception.Message)"; Say "ERROR closing: $($_.Exception.Message)" }
   [IO.File]::WriteAllText((Join-Path $Dir 'cab.json'), ($r | ConvertTo-Json -Depth 8))
   Say 'script done'
}
