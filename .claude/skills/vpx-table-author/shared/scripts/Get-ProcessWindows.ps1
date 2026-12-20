<#
.SYNOPSIS
  List the top-level windows of a process and the text of their child controls.
  Used to read a modal dialog that a command-line VPX run is stuck on, without a screenshot.
#>
param([Parameter(Mandatory)][int]$ProcessId)
Add-Type -TypeDefinition @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class WinList {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr p, EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  static string T(IntPtr h){ var s=new StringBuilder(2048); GetWindowText(h,s,2048); return s.ToString(); }
  static string C(IntPtr h){ var s=new StringBuilder(256); GetClassName(h,s,256); return s.ToString(); }
  public static List<string> Dump(uint pid){
    var r=new List<string>();
    EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p); if(p!=pid) return true;
      r.Add(string.Format("WINDOW {0} visible={1} class={2} title='{3}'", h, IsWindowVisible(h), C(h), T(h)));
      EnumChildWindows(h,(c,l2)=>{ var t=T(c); if(t.Length>0) r.Add(string.Format("   {0}: '{1}'", C(c), t)); return true; }, IntPtr.Zero);
      return true; }, IntPtr.Zero);
    return r; }
}
'@
[WinList]::Dump([uint32]$ProcessId)
