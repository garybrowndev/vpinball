param([Parameter(Mandatory)][string]$Label)
# Runs ON THE CABINET (copied to C:\Dumps\shot.ps1 by shot-variant.ps1) in Gary's desktop session:
# captures the playfield screen (left 3840x2160) to C:\Dumps\shots\<Label>.png.
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force C:\Dumps\shots | Out-Null
$bmp = New-Object System.Drawing.Bitmap 3840, 2160
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen(0, 0, 0, 0, $bmp.Size)
$bmp.Save("C:\Dumps\shots\$Label.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
