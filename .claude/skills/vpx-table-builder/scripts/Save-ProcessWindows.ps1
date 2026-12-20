# Save a PNG of every visible top-level window of one process (VPX's playfield, its score view ...), by handle,
# so windows covering them on the desktop don't matter. SERVER-local tests only: the cabinet uses spike-tables' shot.ps1.
#   pwsh -File Save-ProcessWindows.ps1 -ProcessId <pid> -OutPrefix F:\...\shots\t040
param([Parameter(Mandatory)][int]$ProcessId, [Parameter(Mandatory)][string]$OutPrefix)
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices; using System.Collections.Generic;
public static class Wnd {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  public static List<IntPtr> Of(uint pid) { var l = new List<IntPtr>(); EnumWindows((h, x) => { uint p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) l.Add(h); return true; }, IntPtr.Zero); return l; }
}
'@
$i = 0
foreach ($h in [Wnd]::Of([uint32]$ProcessId)) {
   $sb = New-Object Text.StringBuilder 256; [void][Wnd]::GetWindowText($h, $sb, 256)
   $r = New-Object Wnd+RECT; [void][Wnd]::GetWindowRect($h, [ref]$r)
   $w = $r.R - $r.L; $hh = $r.B - $r.T
   if ($w -lt 50 -or $hh -lt 50) { continue }
   $bm = New-Object Drawing.Bitmap $w, $hh
   $g = [Drawing.Graphics]::FromImage($bm); $hdc = $g.GetHdc()
   [void][Wnd]::PrintWindow($h, $hdc, 2)   # PW_RENDERFULLCONTENT: also GPU-drawn content
   $g.ReleaseHdc($hdc); $g.Dispose()
   $name = ($sb.ToString() -replace '[^\w\- ]', '_')
   $p = "$OutPrefix-$i-$name.png"; $bm.Save($p); $bm.Dispose()
   "{0} {1}x{2} '{3}'" -f $p, $w, $hh, $sb
   $i++
}
