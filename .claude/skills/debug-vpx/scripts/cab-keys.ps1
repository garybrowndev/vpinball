# Send a key sequence to the running VPX on the cabinet and take playfield screenshots in between.
# Runs ON THE CABINET in the interactive session:  paexec \\virtualpin -i 1 powershell -File C:\Dumps\cab-keys.ps1 -Steps "..."
# Steps (comma separated): a key name (F12, Enter, Esc, Up, Down, Left, Right, LCtrl, RCtrl, LShift, RShift, digits),
# "wait:<ms>", "shot:<name>" (saves C:\Dumps\<name>.png at 1280x720) or "full:<name>" (native 3840x2160). Log: C:\Dumps\cab-keys.log
param([Parameter(Mandatory)][string]$Steps, [string]$Log = 'C:\Dumps\cab-keys.log')

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Keys3 {
   [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
   [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
   [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
   [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
   [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
   public static void Tap(byte vk, uint ext) { byte sc = (byte)MapVirtualKey(vk, 0); keybd_event(vk, sc, ext, UIntPtr.Zero); System.Threading.Thread.Sleep(90); keybd_event(vk, sc, ext | 2, UIntPtr.Zero); }
   public static uint ForegroundPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid); return pid; }

   // VPX runs one window per display (playfield, backglass, DMD...) in the same process. The in-game UI listens on
   // the playfield window, which on this cabinet is the one whose left/top edge sits at the desktop origin.
   public struct RECT { public int Left, Top, Right, Bottom; }
   delegate bool EnumProc(IntPtr h, IntPtr l);
   [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
   [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
   [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
   public static IntPtr FindPlayfield(uint pid) {
      IntPtr found = IntPtr.Zero;
      EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); RECT r;
         if (p == pid && IsWindowVisible(h) && GetWindowRect(h, out r) && r.Left <= 0 && r.Top <= 0 && r.Right >= 3800) { found = h; return false; }
         return true; }, IntPtr.Zero);
      return found;
   }
   public static string Describe(IntPtr h) { RECT r; GetWindowRect(h, out r); return string.Format("0x{0:X} {1},{2}-{3},{4}", h.ToInt64(), r.Left, r.Top, r.Right, r.Bottom); }
}
"@
# VK code and whether it is an extended key (arrows, right ctrl need KEYEVENTF_EXTENDEDKEY = 1)
$map = @{ F12 = @(0x7B, 0); Enter = @(0x0D, 0); Esc = @(0x1B, 0); Up = @(0x26, 1); Down = @(0x28, 1); Left = @(0x25, 1); Right = @(0x27, 1)
          LCtrl = @(0xA2, 0); RCtrl = @(0xA3, 1); LShift = @(0xA0, 0); RShift = @(0xA1, 0) }
0..9 | ForEach-Object { $map["$_"] = @((0x30 + $_), 0) }

function Say($m) { "$(Get-Date -Format 'HH:mm:ss') $m" | Add-Content $Log }
Set-Content $Log "$(Get-Date -Format 'HH:mm:ss') steps: $Steps"

$p = Get-Process VPinballX_BGFX64* -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1
if (-not $p) { Say 'VPX not running'; exit 1 }
$pf = [Keys3]::FindPlayfield([uint32]$p.Id)
if ($pf -eq [IntPtr]::Zero) { $pf = $p.MainWindowHandle; Say 'playfield window not found, using main window' }
Say "foreground before: $([Keys3]::Describe([Keys3]::GetForegroundWindow())), playfield: $([Keys3]::Describe($pf))"
if ([Keys3]::GetForegroundWindow() -ne $pf) { [Keys3]::Tap(0x12, 0); [void][Keys3]::SetForegroundWindow($pf); Start-Sleep -Milliseconds 300 }
Say "playfield foreground: $([Keys3]::GetForegroundWindow() -eq $pf)"

foreach ($s in $Steps.Split(',')) {
   $s = $s.Trim()
   if ($s -like 'wait:*') { Start-Sleep -Milliseconds ([int]$s.Substring(5)); continue }
   if ($s -like 'shot:*' -or $s -like 'full:*') {
      # shot: 1280x720 overview; full: the playfield screen at native 3840x2160, for cropping details
      $name = $s.Substring(5)
      $bmp = New-Object System.Drawing.Bitmap 3840, 2160
      $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen(0, 0, 0, 0, $bmp.Size)
      if ($s -like 'full:*') { $bmp.Save("C:\Dumps\$name.png", [System.Drawing.Imaging.ImageFormat]::Png) }
      else { $small = New-Object System.Drawing.Bitmap $bmp, 1280, 720; $small.Save("C:\Dumps\$name.png", [System.Drawing.Imaging.ImageFormat]::Png); $small.Dispose() }
      $g.Dispose(); $bmp.Dispose(); Say "shot $name"; continue
   }
   if (-not $map.ContainsKey($s)) { Say "unknown key $s"; continue }
   [Keys3]::Tap([byte]$map[$s][0], [uint32]$map[$s][1]); Start-Sleep -Milliseconds 250; Say "key $s"
}
Say 'done'
