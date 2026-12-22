# Speed of Elvira on the cabinet at 4K: the baseline for every looks step (M7, L0)

**Limit** (`m7-looks-plan.md`): 99 % of the frames need the graphics card for 6.1 ms or less. A 144 Hz frame lasts 6.94 ms.

## Baseline, measured 2026-12-22, 12:41 to 12:46 AM: Claude M6.10 (r156m610), before any art

| Scene | GPU ms per frame: median | 99 % | highest | fps | Late frames | Room under 6.1 | Frames |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Attract mode (the installed file) | 2.91 | 4.92 | 5.49 | 144.0 | 0 | 1.2 ms | 5040 |
| Game, one ball | 3.49 | 4.85 | 5.86 | 144.0 | 0 | 1.25 ms | 12724 |
| All 138 light parts lit | 3.00 | **5.67** | 5.93 | 144.0 | 0 | **0.4 ms** | 1051 |
| Repeat without V-Sync: game | 3.63 | 4.82 | 5.67 | 143.9 | - | 1.3 ms | 7123 |
| Repeat without V-Sync: all lit | 3.12 | 5.70 | 6.16 | 143.9 | - | 0.4 ms | 1050 |

**Room for the art: 1.2 ms in play as it was measured, about 0.9 ms in play with every lamp lit (estimated), 0.4 ms in the worst scene.** The worst
scene is worse than play can get: the lamp show runs while the game boots, and booting alone reaches 5.42 (below). How firm each 99 % value is (0.5 s blocks drawn again 300 times, 90 % of
the draws): attract 4.86 to 4.94, game 4.83 to 4.87, all lit 5.07 to 5.83. "All lit" lasts only 9 s, so its room is somewhere from 0.3 to
1.0 ms. Two runs gave 5.67 and 5.70.

**What the time goes to** (same recordings):

| Part | Cost | From |
|:--|:--|:--|
| The table with no lamp lit and the LCD dark | 2.7 ms median | 1 s before the lamp show, 158 frames |
| The LCD window (1920x1080, 60 a second, so 42 % of the frames) | +1.3 ms in attract and all lit, +0.7 ms in the game (medians) | frames with an LCD present against frames without |
| All 138 lights at once, with their transmission pass | +0.1 ms or less median (frames without the LCD: 2.85 lit, 2.83 and 2.74 dark), **+0.3 ms at 99 %** (5.67 and 5.70 against 5.42) | the show against the same seconds of the attract run, where the lamps are dark, and against the 4 s after the show |
| The game booting (4 to 12 s after the start) | +0.5 to 0.6 ms at 99 % | attract run: 5.42 then, 4.78 to 4.92 from 20 s on |

So the LCD decides which frames are slow, and lights cost little. 4.92 in play plus 0.3 for all lamps gives the 5.2 behind the 0.9 ms above.

**The LCD costs when its picture changes, not when it is drawn.** In attract mode 85 to 91 % of the LCD frames cost 0.7 to 1.5 ms more than the others, the rest nothing. In the game
they switch back and forth, as a 30 fps film on a 60 Hz screen would. In the first 3 s, with little on the LCD yet, 69 % cost nothing extra. Likely cause (read, not proven): each new
picture is uploaded and all its smaller copies are made anew, on Direct3D 12 with passes of VPX's own (`src/renderer/Sampler.cpp:379-397`). That is engine code, so not ours to change.

**The card ran at full clock all the time** (P0, 1905 MHz, memory 9501 MHz, 47 to 48 % load, 250 W): these are full-speed milliseconds. The
load agrees with the recording: a mean of 3.42 ms in 6.94 ms is 49 %.

**The third run was meant to have no frame limit and had one:** `MaxFramerate = -1` means the display's rate, also without V-Sync
(`src/core/player.cpp:337-340`). It counts as a repeat only. The script now sets 0; that change is checked with `-DryRun`, not run on the cabinet.

## Settings (Gary's own, read from a copy of his `VPinballX.ini`)

- 3840x2160 at 143.99 Hz (`XG43UQ`), V-Sync (`SyncMode` 1), `MaxPrerenderedFrames` 1, borderless; PresentMon: independent flip.
- Direct3D 12 and the LCD on its own window (`L156`, 1920x1080 at 60 Hz), both from the table's own ini.
- `AAFactor` 1.0, MSAA off, FXAA 7 (FAAA), Sharpen 2, SSRefl 1. Dynamic ambient occlusion, reflections, bloom, motion blur: VPX's defaults (all on).
- His Legacy view: `CabinetAutofitMode` 0, `ViewCabMode` 0, rotation 270.
- VPX `VPinballX_BGFX64_BH.exe`, sha256 `C095A56BBBE900F0...`; RTX 3080.

## Method: `scripts/Measure-Speed.ps1` and `scripts/speed_report.py`

```powershell
pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev r156m610 -PlayRev r155m610 -Tag base1     # run_in_background, about 6 min
pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag ao0 -Only play -Set 'Player|DynamicAO = 0'   # one setting changed
```

- **Not `pm-audit.ps1`,** for two reasons:
  1. It rewrites the table's live `.ini` and copies it back, and starts the live table with the live NVRAM and DOF. It also knows only attract mode.
  2. It leaves out the LCD. On a frame where the LCD is drawn too, Windows books all the graphics work under the LCD's present, and the playfield
     row says 0.07 ms. So `pm-audit.ps1` counts 42 % of the frames as nearly free, and those are the expensive ones. Godzilla Pro NBC read 2.27 ms median that way; with the
     LCD added to its frame it is 2.95.
- Copies only: the table (same SHA-256 as the installed file), his ini with the keys the script's head lists, the test NVRAM, in a new
  `builder-tests` folder. All three cabinet slots and the shared lock are held meanwhile. It stops at once if Gary starts a table.
- **Lamps and ball:** the AUTOTEST build of the same spec and generator (r155m610). Its lamp show lights every light part from 3 s to 12 s, then
  it plays a game with one ball.
- **Receipts, base1:** his ini, the three table files and the live NVRAM have the same hash before and after; slots 0 of 3, lock gone, no process
  and no junction left. Raw data: `F:\Spike2\builder\elvira\build\r156m610\speed-base1\`.

**Does 6.1 ms still hold as the limit when the LCD counts?** Yes, from the older recordings read again with the LCD added:

| Table | 99 % | Late frames in 30 s |
|:--|--:|--:|
| Black Pyramid, D3D12 (60 s) | 6.10 | 0 |
| Twilight Zone, D3D12 | 6.15 | 0 |
| Godzilla with LCD, D3D12, MSAA 4x | 6.60 | 4 |
| Black Pyramid, MSAA 4x | 6.68 | 2 |
| Black Pyramid, AA 1.25 | 7.52 | 49 |

## Later steps (add one row per measured step)

| Step | Build | Attract 99 % | Game 99 % | All lit 99 % | Late frames | Room | Date |
|:--|:--|--:|--:|--:|--:|--:|:--|
| L0, no art | r156m610 | 4.92 | 4.85 | 5.67 | 0 | 0.4 | 2026-12-22 |
