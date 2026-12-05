# Drive an unattended Black Pyramid game on the cabinet so cupped-insert physics can be exercised without a player.
# Runs ON THE CABINET in the interactive session (PAExec -i 1). Coins up, starts, plunges, then flips at random
# for -PlaySeconds, re-plunging periodically so each new ball gets served. Screenshots land in C:\Dumps.
# Key bindings assume the cupped-test.ini overrides: flippers on LShift/RShift, launch on Enter, coin 5, start 1.
param(
   [int]$BootSeconds = 45,
   [int]$PlaySeconds = 180,
   [string]$Log = 'C:\Dumps\cupped-drive.log'
)

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Keys2 {
   [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
   [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
   [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
   [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
   [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
   [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
   public static void Down(byte vk) { keybd_event(vk, (byte)MapVirtualKey(vk, 0), 0, UIntPtr.Zero); }
   public static void Up(byte vk)   { keybd_event(vk, (byte)MapVirtualKey(vk, 0), 2, UIntPtr.Zero); }
   public static uint ForegroundPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid); return pid; }
}
"@

$VK_LSHIFT = 0xA0; $VK_RSHIFT = 0xA1; $VK_RETURN = 0x0D; $VK_5 = 0x35; $VK_1 = 0x31

function Say($m) { "$(Get-Date -Format 'HH:mm:ss') $m" | Add-Content $Log }
function Tap($vk, $ms = 120) { [Keys2]::Down($vk); Start-Sleep -Milliseconds $ms; [Keys2]::Up($vk) }
# Windows only lets a process take the foreground right after it produced input, hence the Alt tap before
# SetForegroundWindow. Returns whether VPX owns the foreground afterwards (keys go to the foreground window).
function Focus {
   $p = Get-Process VPinballX_BGFX64 -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1
   if (-not $p) { return $false }
   if ([Keys2]::ForegroundPid() -ne $p.Id) {
      Tap 0x12 30 # VK_MENU
      [void][Keys2]::ShowWindow($p.MainWindowHandle, 5) # SW_SHOW
      [void][Keys2]::SetForegroundWindow($p.MainWindowHandle)
      Start-Sleep -Milliseconds 200
   }
   return ([Keys2]::ForegroundPid() -eq $p.Id)
}
function WhoHasFocus {
   $fp = Get-Process -Id ([Keys2]::ForegroundPid()) -ErrorAction SilentlyContinue
   if ($fp) { "$($fp.ProcessName) (pid $($fp.Id))" } else { 'none' }
}
function Shot($name) {
   # Playfield TV only: the cabinet desktop is 7680x2160 with the playfield as the left 3840x2160
   try {
      $bmp = New-Object System.Drawing.Bitmap 3840, 2160
      $g = [System.Drawing.Graphics]::FromImage($bmp)
      $g.CopyFromScreen(0, 0, 0, 0, $bmp.Size)
      $small = New-Object System.Drawing.Bitmap $bmp, 1280, 720
      $small.Save("C:\Dumps\$name.png", [System.Drawing.Imaging.ImageFormat]::Png)
      $g.Dispose(); $bmp.Dispose(); $small.Dispose()
      Say "screenshot $name.png"
   } catch { Say "screenshot $name failed: $_" }
}

Set-Content $Log "$(Get-Date -Format 'HH:mm:ss') drive start, boot wait $BootSeconds s"
Start-Sleep -Seconds $BootSeconds
if (-not (Get-Process VPinballX_BGFX64 -ErrorAction SilentlyContinue)) { Say 'VPinballX_BGFX64 not running - aborting'; exit 1 }
Say "focus before: $(WhoHasFocus)"
$focused = Focus
Say "focus after: $(WhoHasFocus) (VPX foreground: $focused)"
Shot 'cupped-01-booted'

Say 'coin x2, start'
Tap $VK_5; Start-Sleep -Milliseconds 700; Tap $VK_5; Start-Sleep -Seconds 2
Tap $VK_1; Start-Sleep -Seconds 5

$rng = New-Object System.Random 1234 # fixed seed: the same input sequence every run
$end = (Get-Date).AddSeconds($PlaySeconds)
$nextPlunge = Get-Date
$nextShot = (Get-Date).AddSeconds(20)
$shotN = 2
while ((Get-Date) -lt $end) {
   if (-not (Get-Process VPinballX_BGFX64 -ErrorAction SilentlyContinue)) { Say 'VPX exited during play'; break }
   if ((Get-Date) -ge $nextPlunge) {
      $f = Focus
      [Keys2]::Down($VK_RETURN); Start-Sleep -Milliseconds 1200; [Keys2]::Up($VK_RETURN)
      Say "plunge (VPX foreground: $f)"
      $nextPlunge = (Get-Date).AddSeconds(12)
   }
   if ((Get-Date) -ge $nextShot) { Shot ('cupped-{0:D2}-play' -f $shotN); $shotN++; $nextShot = (Get-Date).AddSeconds(30) }
   switch ($rng.Next(3)) {
      0 { Tap $VK_LSHIFT ($rng.Next(80, 250)) }
      1 { Tap $VK_RSHIFT ($rng.Next(80, 250)) }
      2 { [Keys2]::Down($VK_LSHIFT); [Keys2]::Down($VK_RSHIFT); Start-Sleep -Milliseconds ($rng.Next(80, 250)); [Keys2]::Up($VK_LSHIFT); [Keys2]::Up($VK_RSHIFT) }
   }
   Start-Sleep -Milliseconds ($rng.Next(400, 1400))
}
Shot 'cupped-99-end'
Say 'drive done'
