# A title's own PinMAME test folder on SERVER: the ROM set linked in, and an NVRAM with Stern's Guided Setup done, so test games
# start in attract mode and not in the setup menu. No VPX, no test slot, nothing on the cabinet.
#   pwsh -File New-TestRom.ps1 -Set munsters_128 -WorkFolder munsters
# Makes F:\Spike2\builder\<WorkFolder>\pinmame-test\ (roms junction, nvram\<set>.nv, cfg), which Play-Test.ps1 uses by itself, and
# <WorkFolder>\<set>.after-guided-setup.nv + guided-setup.png: LOOK AT THE PICTURE. Left: the setup being saved. Right: a second start
# from the saved file, which must show the game's attract mode, not GUIDED SETUP.
# The setup itself: door open, Minus (goes round to "Save & Exit"), Select. Right for most titles (VPMU src/spike2/README.md says which
# ones differ: Avengers needs Select first, the Home Editions hold START). -Press gives other presses, -At moves them all.
param(
   [Parameter(Mandatory)][string]$Set,
   [Parameter(Mandatory)][string]$WorkFolder,              # the spec's table.work_folder
   [string]$Work = 'F:\Spike2\builder',
   [string]$Vpmu = 'F:\Spike2\builder\vpmu-1.2.16',
   [string[]]$Roms = @('F:\Spike2\roms-*'),
   [int]$At = 26,                                          # seconds after the start when the door opens (Guided Setup must be up: 11 to 24 s)
   [string[]]$Press = @(),                                 # vpmu_view --press items instead of the usual three
   [int]$TimeoutSeconds = 1200
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $Vpmu 'vpmu_view.exe'
$zip = Get-Item $Roms | Where-Object PSIsContainer | ForEach-Object { Join-Path $_.FullName "$Set.zip" } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $zip) { throw "no $Set.zip in $($Roms -join ', ')" }
$title = Join-Path $Work $WorkFolder
$base = Join-Path $title 'pinmame-test'
$keep = Join-Path $title "$Set.after-guided-setup.nv"
if ((Test-Path -LiteralPath $keep) -or (Test-Path -LiteralPath (Join-Path $base "nvram\$Set.nv"))) { throw "$Set already has its NVRAM in ${title}: delete it by hand to do the setup again" }
New-Item -ItemType Directory -Force (Join-Path $base 'nvram'), (Join-Path $base 'cfg') | Out-Null
$link = Join-Path $base 'roms'
if (-not (Test-Path -LiteralPath $link)) { New-Item -ItemType Junction -Path $link -Target (Split-Path $zip) | Out-Null }
$tmp = Join-Path $title "_guided-setup-$(Get-Date -Format HHmmss)"
New-Item -ItemType Directory "$tmp\nvram", "$tmp\save", "$tmp\again" | Out-Null

function Start-Game([int]$Seconds, [string]$Frames, [string[]]$Presses) {
   $a = @($Set, '--library', "`"$Vpmu\plugins\vpmu\vpmu64.dll`"", '--vpm', "`"$tmp`"", '--roms', "`"$(Split-Path $zip)`"", '--nvram', "`"$tmp\nvram`"",
      '--seconds', $Seconds, '--frames', "`"$Frames`"", '--mute', '--background', '--coins', 0, '--start-at', 9999)
   foreach ($p in $Presses) { $a += '--press', $p }
   $p = Start-Process $exe -PassThru -NoNewWindow -WorkingDirectory $tmp -RedirectStandardOutput "$Frames.txt" -RedirectStandardError "$Frames.err.txt" -ArgumentList $a
   try {
      $null = $p.Handle
      try { $p.PriorityClass = 'BelowNormal' } catch { }
      if (-not $p.WaitForExit($TimeoutSeconds * 1000)) { throw "not done after $TimeoutSeconds s: $Frames.txt" }
   } finally { if (-not $p.HasExited) { $p.Kill(); $p.WaitForExit() } }
}

if (-not $Press) {   # the door and Select numbers, from the viewer's own line about this game
   Start-Game 1 "$tmp\ask" @()
   if ((Get-Content "$tmp\ask.txt" -Raw) -notmatch 'door (\d+), Select (\d+)') { throw "no door and Select numbers in $tmp\ask.txt: give -Press" }
   $door = [int]$Matches[1]; $select = [int]$Matches[2]
   $Press = "$($At):-$($door):12000", "$($At + 4):$($select + 2):200", "$($At + 7):$($select):200"
}
"presses: $($Press -join ', ')"
Start-Game ($At + 25) "$tmp\save" $Press
$nv = Join-Path $tmp "nvram\$Set.nv"
if (-not (Test-Path -LiteralPath $nv)) { throw "the game wrote no NVRAM: $tmp\save.txt" }
Copy-Item -LiteralPath $nv -Destination "$tmp\saved.nv"
Start-Game 25 "$tmp\again" @()
python -I -X utf8 -c @'
import glob, os, sys
from PIL import Image, ImageDraw
tmp, out = sys.argv[1:3]
W, H, N = 340, 192, 12
sheet = Image.new('RGB', (4 * W + 20, 24 + 6 * (H + 4)), 'white'); d = ImageDraw.Draw(sheet)
for col, (name, text) in enumerate((('save', 'the setup, saved at the end'), ('again', 'a second start from the saved file: must be attract'))):
    fs = sorted(glob.glob(os.path.join(tmp, name, 'lcd0_*.png')))
    x0 = col * (2 * W + 20); d.text((x0 + 4, 6), text, fill='black')
    pick = [fs[round(i * (len(fs) - 1) / (N - 1))] for i in range(N)] if len(fs) >= N else fs
    for i, f in enumerate(pick):
        sheet.paste(Image.open(f).convert('RGB').resize((W - 4, H)), (x0 + i % 2 * W, 24 + i // 2 * (H + 4)))
sheet.save(out)
'@ $tmp (Join-Path $title 'guided-setup.png')
if ($LASTEXITCODE) { throw "no picture made: the frames are in $tmp" }
Copy-Item -LiteralPath "$tmp\saved.nv" -Destination $keep
Copy-Item -LiteralPath "$tmp\saved.nv" -Destination (Join-Path $base "nvram\$Set.nv")
Remove-Item -LiteralPath $tmp -Recurse -Force
"NVRAM: $keep (sha256 $((Get-FileHash -LiteralPath $keep).Hash.Substring(0, 12))), also in $base\nvram"
"LOOK: $(Join-Path $title 'guided-setup.png')"
