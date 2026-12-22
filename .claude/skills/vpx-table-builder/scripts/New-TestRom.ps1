# A title's own PinMAME test folder on SERVER: the ROM set linked in, and an NVRAM with Stern's Guided Setup done, so test games
# start in attract mode and not in the setup menu. No VPX, no test slot, nothing on the cabinet.
#   pwsh -File New-TestRom.ps1 -Set munsters_128 -WorkFolder munsters
# Makes F:\Spike2\builder\<WorkFolder>\pinmame-test\ (roms junction, nvram\<set>.nv, cfg), which Play-Test.ps1 uses by itself, and
# <WorkFolder>\<set>.after-guided-setup.nv + guided-setup.png. The script can't tell whether the setup was saved: LOOK AT THE PICTURE.
#   left, the first start: GUIDED SETUP must appear and go away
#   right, a second start from the saved file: attract mode to the end, no GUIDED SETUP
# No menu on the left = the presses came before it was up, and it then shows on the right with the second it came: -Redo with -At well
# after that (it waits for an answer). The numbers on the pictures are seconds since the start. A start takes much longer on a full
# SERVER: 20 s to the menu on Elvira, about 90 s for The Munsters at 100 % CPU (2026-12-22, where -At 26 and 75 both came too early).
# The setup itself: door open, Minus (goes round to "Save & Exit"), Select. Right for most titles (VPMU src/spike2/README.md says which
# ones differ: Avengers needs Select first, the Home Editions hold START). -Press gives other presses.
param(
   [Parameter(Mandatory)][string]$Set,
   [Parameter(Mandatory)][string]$WorkFolder,              # the spec's table.work_folder
   [string]$Work = 'F:\Spike2\builder',
   [string]$Vpmu = 'F:\Spike2\builder\vpmu-1.2.16',
   [string[]]$Roms = @('F:\Spike2\roms-*'),
   [int]$At = 120,                                   # seconds after the start when the door opens; Guided Setup must be up by then
   [string[]]$Press = @(),                                 # vpmu_view --press items instead of the usual three
   [switch]$Redo,                                          # replace this script's earlier NVRAM for the set
   [int]$TimeoutSeconds = 1200
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $Vpmu 'vpmu_view.exe'
$zip = Get-Item $Roms | Where-Object PSIsContainer | ForEach-Object { Join-Path $_.FullName "$Set.zip" } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $zip) { throw "no $Set.zip in $($Roms -join ', ')" }
$title = Join-Path $Work $WorkFolder
$base = Join-Path $title 'pinmame-test'
$keep = Join-Path $title "$Set.after-guided-setup.nv"
$live = Join-Path $base "nvram\$Set.nv"
if (((Test-Path -LiteralPath $keep) -or (Test-Path -LiteralPath $live)) -and -not $Redo) { throw "$Set already has its NVRAM in ${title}: -Redo does the setup again" }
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
   # Select is held 0.8 s: 0.2 s was lost while the game ran slower than real time (2026-12-22: the menu stayed on "Save & Exit"). Minus
   # stays short, a long one could move on
   $Press = "$($At):-$($door):30000", "$($At + 5):$($select + 2):200", "$($At + 12):$($select):800"
}
"presses: $($Press -join ', ')"
$run = $At + 45
Start-Game $run "$tmp\save" $Press
$nv = Join-Path $tmp "nvram\$Set.nv"
if (-not (Test-Path -LiteralPath $nv)) { throw "the game wrote no NVRAM: $tmp\save.txt" }
Copy-Item -LiteralPath $nv -Destination "$tmp\saved.nv"
Start-Game $run "$tmp\again" @()   # as long as the first: a menu that was never answered is up again by then
python -I -X utf8 -c @'
import glob, os, sys
from PIL import Image, ImageDraw
tmp, out, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
W, H, N = 340, 192, 16
sheet = Image.new('RGB', (4 * W + 20, 24 + 8 * (H + 4)), 'white'); d = ImageDraw.Draw(sheet)
for col, (name, text) in enumerate((('save', 'first start: GUIDED SETUP must come and go'), ('again', 'second start from the saved file: attract to the end, no GUIDED SETUP'))):
    fs = sorted(glob.glob(os.path.join(tmp, name, 'lcd0_*.png')))
    x0 = col * (2 * W + 20); d.text((x0 + 4, 6), text, fill='black')
    first = len(fs) // 4   # the start is one still picture
    pick = sorted({first + round(i * (len(fs) - 1 - first) / (N - 1)) for i in range(N)}) if fs else []
    for i, k in enumerate(pick):
        at = (x0 + i % 2 * W, 24 + i // 2 * (H + 4))
        sheet.paste(Image.open(fs[k]).convert('RGB').resize((W - 4, H)), at)
        d.rectangle((at[0], at[1], at[0] + 40, at[1] + 14), fill='white'); d.text((at[0] + 3, at[1] + 1), '%d s' % (secs * k / max(1, len(fs) - 1)), fill='black')
sheet.save(out)
'@ $tmp (Join-Path $title 'guided-setup.png') $run
if ($LASTEXITCODE) { throw "no picture made: the frames are in $tmp" }
Copy-Item -LiteralPath "$tmp\saved.nv" -Destination $keep -Force
Copy-Item -LiteralPath "$tmp\saved.nv" -Destination $live -Force
Remove-Item -LiteralPath $tmp -Recurse -Force
"NVRAM: $keep (sha256 $((Get-FileHash -LiteralPath $keep).Hash.Substring(0, 12))), also $live"
"NOT CHECKED YET. Look at $(Join-Path $title 'guided-setup.png'): GUIDED SETUP on the left, none on the right"
