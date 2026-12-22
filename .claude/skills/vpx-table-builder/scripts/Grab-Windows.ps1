# Pictures of one test copy's windows on the cabinet (playfield 360 x 640 and score view under it, where Cabinet-PlayTest.ps1 puts them), one JPEG
# every -Every ms, named by the clock (HHmmss_fff), so a picture and a line of vpinball.log can be put side by side. Started by the copy's launcher
# when AT_GRAB is set (ms); closed with the copy. Windows PowerShell 5.1.
param([string]$Out, [int]$X = 20, [int]$Every = 250, [int]$Seconds = 600, [int]$Wait = 45)
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public static class GwDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
$null = [GwDpi]::SetProcessDPIAware()
New-Item -ItemType Directory -Force $Out | Out-Null
$codec = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
$q = New-Object Drawing.Imaging.EncoderParameters 1; $q.Param[0] = New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality), 85L
$b = New-Object Drawing.Bitmap 360, 852; $g = [Drawing.Graphics]::FromImage($b)
Start-Sleep $Wait
$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) {
   $t = Get-Date
   $g.CopyFromScreen($X, 40, 0, 0, $b.Size)
   $b.Save("$Out\$($t.ToString('HHmmss_fff')).jpg", $codec, $q)
   $ms = $Every - ((Get-Date) - $t).TotalMilliseconds; if ($ms -gt 0) { Start-Sleep -Milliseconds $ms }
}
