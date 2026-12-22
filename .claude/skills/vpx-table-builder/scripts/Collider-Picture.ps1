# The collision picture: everything a ball can hit in a build, drawn in red by VPX itself, straight from above, laid over
# the manual's drawing. For every build that changes geometry (SKILL.md, step 4). About 20 s, one SERVER slot.
#   pwsh -File Collider-Picture.ps1 -Title ehoh -Rev r111                                 the whole table, 1 px per VPX unit
#   pwsh -File Collider-Picture.ps1 -Title ehoh -Rev r111 -Area '560,0,952,420'           a close-up, 2 px per unit (up to 3 areas)
# It opens a COPY of the build in VPX's live editor (-LiveEdit) with its own settings folder, turns on Overlays > Physic
# Overlay > All and saves the window. Nothing is saved to the table: the copy is hash-checked at the end.
# The overlay has no setting and no key, and SDL ignores posted clicks, so the script makes 3 real mouse clicks (about 2 s).
# It does that only when nobody has touched this desktop for a minute, only where its own window is on top, and puts the
# pointer and the front window back. It needs a drawn desktop: it fails while the RDP session is disconnected.
# NOT in the picture (VPX draws nothing for them): the playfield plane, the glass and the plunger. A part hidden in the
# editor is left out too. In the picture but NOT solid: triggers, optos and kickers (thin squares and circles in the lanes).
# A gate's big pale box is only its reach (gate + ball radius): the flap is the line in it, bracket plates are short bars at its ends.
param(
   [Parameter(Mandatory)][string]$Title,
   [Parameter(Mandatory)][string]$Rev,
   [string[]]$Area = @(),          # 'x0,y0,x1,y1' in VPX units
   [string]$Tag = '',              # folder name under build\<Rev>\colliders (default: table, or area-<time>)
   [string]$Drawing = '',          # 1 px per unit; default: the title's manual\pf_rubbers.png, else p38_vpx.png (Elvira's name for it): the rubber figure, drawn without ramps
   [int]$IdleSeconds = 60,
   [int]$MaxServerCopies = 3,
   [string]$Work = 'F:\Spike2\builder',
   [string]$BaseIni = 'F:\Spike2\builder\test\server-test.ini',
   [string]$Exe = 'F:\Spike2\builder\vpx-pinned\VPinballX_BGFX64_BH.exe'
)
$ErrorActionPreference = 'Stop'
$skill = Split-Path $PSScriptRoot -Parent
$py = Join-Path $PSScriptRoot 'collider_picture.py'
. (Join-Path $skill '..\vpx-table-author\shared\scripts\Test-Slots.ps1')
$given = $Area -join ' '; $Area = @([regex]::Matches($given, '-?[\d.]+(,-?[\d.]+){3}') | ForEach-Object Value)   # pwsh -File hands a list over as one string (lesson 1)
if ($given.Trim() -and -not $Area) { throw "cannot read -Area '$given': give x0,y0,x1,y1" }
if ($Area.Count -gt 3) { throw 'at most 3 areas at once' }
$s = Get-Content (Join-Path $skill "titles\$Title\spec.json") -Raw | ConvertFrom-Json
$home0 = Join-Path $Work $s.table.work_folder
$build = Join-Path $home0 "build\$Rev"
$src = Get-ChildItem -LiteralPath $build -Filter '*.vpx' | Select-Object -First 1
if (-not $src) { throw "no .vpx in $build" }
if ($build -match '^Z:|virtualpin|OneDrive') { throw "never on the cabinet's files: $build" }
if (-not $Tag) { $Tag = if ($Area) { "area-$(Get-Date -Format HHmmss)" } else { 'table' } }
$out = Join-Path $build "colliders\$Tag"
if (Test-Path -LiteralPath $out) { throw "$out exists: pick another -Tag" }
if (-not $Drawing) { $Drawing = @('manual\pf_rubbers.png', 'manual\p38_vpx.png' | ForEach-Object { Join-Path $home0 $_ } | Where-Object { Test-Path $_ })[0] }
$spec = Join-Path $build 'spec.json'; if (-not (Test-Path $spec)) { $spec = Join-Path $skill "titles\$Title\spec.json" }

Add-Type -AssemblyName System.Drawing
if (-not ('ColW' -as [type])) { Add-Type @'
using System; using System.Runtime.InteropServices;
public static class ColW {
  [StructLayout(LayoutKind.Sequential)] public struct R { public int L, T, Rt, B; }
  [StructLayout(LayoutKind.Sequential)] public struct PT { public int X, Y; }
  [StructLayout(LayoutKind.Sequential)] struct LI { public uint s; public uint t; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LI i);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out PT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref PT p);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(PT p);
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint f);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr e);
  public static uint LastInput() { var i = new LI(); i.s = 8; GetLastInputInfo(ref i); return i.t; }
}
'@ }
# seconds since a person last used mouse or keyboard here. This script's own clicks don't count: it notes their time
$mine = Join-Path $env:TEMP 'collider-picture.last-click'
function Get-Idle { $l = [ColW]::LastInput(); if ((Test-Path $mine) -and [Math]::Abs([long](Get-Content $mine -Raw) - [long]$l) -lt 400) { return 9999 }; (([Environment]::TickCount64 % 4294967296) - $l) / 1000 }
if ((Get-Idle) -lt $IdleSeconds) { throw "someone is using this desktop (last input $([int](Get-Idle)) s ago): not started, so no click gets in the way" }

# a SERVER slot, first come first served, like a play test
$ticket = New-SlotTicket @('server') "$build colliders"
$slot = -1; $p = $null
try {
   while ($slot -lt 0) {
      Update-SlotTicket $ticket
      $r = Enter-ServerSlot $ticket "$out run0" $MaxServerCopies @(Get-CimInstance Win32_Process -Filter "Name like 'VPinballX%'" | ForEach-Object CommandLine)
      if ($r.Slot -ge 0) { $slot = $r.Slot } else { "waiting: $($r.Why)"; Start-Sleep 5 }
   }
   Remove-SlotTicket $ticket; $ticket = 0
   New-Item -ItemType Directory -Force "$out\pref" | Out-Null
   $copy = Join-Path $out 'copy.vpx'; Copy-Item -LiteralPath $src.FullName -Destination $copy
   $hash = (Get-FileHash -LiteralPath $copy).Hash
   $ini = Join-Path $out 'edit.ini'
   $pane = [int](python -I -X utf8 $py ini $BaseIni $ini $spec @Area); if ($LASTEXITCODE) { throw 'layout failed' }
   $p = Start-Process -FilePath $Exe -ArgumentList '-LiveEdit', "`"$copy`"", '-Ini', "`"$ini`"", '-PrefPath', "`"$out\pref`"" -PassThru
   try { $p.PriorityClass = 'BelowNormal' } catch { }
   $log = "$out\pref\vpinball.log"; $t0 = Get-Date
   while (-not ((Test-Path $log) -and (Select-String -LiteralPath $log -Pattern 'Startup done' -Quiet))) {
      if ($p.HasExited) { throw "VPX closed while loading (see $log)" }
      if (((Get-Date) - $t0).TotalSeconds -gt 60) { throw "the editor was not ready after 60 s (see $log)" }
      Start-Sleep -Milliseconds 500
   }
   Start-Sleep 2; $p.Refresh(); $h = $p.MainWindowHandle
   # Overlays button (76 px in from the pane's right edge), then All in its menu, then an empty spot of the menu bar to close it
   if ((Get-Idle) -lt $IdleSeconds) { throw 'someone started using this desktop: no clicks made' }
   $was = New-Object ColW+PT; [void][ColW]::GetCursorPos([ref]$was); $front = [ColW]::GetForegroundWindow()
   [void][ColW]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x13)
   try {
      foreach ($c in @(($pane - 76), 39), @(($pane - 55), 173), @(700, 13)) {
         $q = New-Object ColW+PT; $q.X = $c[0]; $q.Y = $c[1]; [void][ColW]::ClientToScreen($h, [ref]$q)
         if (-not [ColW]::SetCursorPos($q.X, $q.Y)) { throw 'no desktop to click on (RDP session disconnected?)' }
         Start-Sleep -Milliseconds 150
         if ([ColW]::GetAncestor([ColW]::WindowFromPoint($q), 2) -ne $h) { throw "another window is over $($c -join ','): no click made there" }
         [ColW]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [ColW]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 350
      }
   } finally {
      [void][ColW]::SetWindowPos($h, [IntPtr](-2), 0, 0, 0, 0, 0x13); [void][ColW]::SetCursorPos($was.X, $was.Y); [void][ColW]::SetForegroundWindow($front)
      [ColW]::LastInput() | Set-Content $mine
   }
   Start-Sleep -Milliseconds 500
   $rc = New-Object ColW+R; [void][ColW]::GetClientRect($h, [ref]$rc)
   $bm = New-Object Drawing.Bitmap $rc.Rt, $rc.B; $g = [Drawing.Graphics]::FromImage($bm); $dc = $g.GetHdc()
   [void][ColW]::PrintWindow($h, $dc, 3); $g.ReleaseHdc($dc); $g.Dispose(); $bm.Save("$out\window.png"); $bm.Dispose()
} finally {
   if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force; [void]$p.WaitForExit(5000) }   # closing it the normal way ends in a "Visual Pinball Error" box
   Remove-SlotTicket $ticket
   if ($slot -ge 0) { Remove-SlotClaim 'slot' $slot }
}
if ((Get-FileHash -LiteralPath $copy).Hash -ne $hash) { throw 'the copy changed: do not trust this picture' }
Remove-Item -LiteralPath $copy
python -I -X utf8 $py cut "$out\window.png" $ini $log $out $spec $(if ($Drawing) { $Drawing })
if ($LASTEXITCODE) { exit $LASTEXITCODE }
