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
scene is worse than play can get: the lamp show runs while the game boots, and booting alone reaches 5.42 (attract run, 4 to 12 s after the start). How firm each 99 % value is (0.5 s blocks drawn again 300 times, 90 % of
the draws): attract 4.86 to 4.94, game 4.83 to 4.87, all lit 5.07 to 5.83. "All lit" lasts only 9 s, so its room is somewhere from 0.3 to
1.0 ms. Two runs gave 5.67 and 5.70.

**Where those milliseconds go: next section.** (The first version of this file took the LCD window for the slow frames. That was wrong, see "The 60 slow frames".)

**The card ran at full clock all the time** (P0, 1905 MHz, memory 9501 MHz, 47 to 48 % load, 250 W): these are full-speed milliseconds. The
load agrees with the recording: a mean of 3.42 ms in 6.94 ms is 49 %.

**The third run was meant to have no frame limit and had one:** `MaxFramerate = -1` means the display's rate, also without V-Sync
(`src/core/player.cpp:337-340`). It counts as a repeat only. The script now sets 0; that change is checked with `-DryRun`, not run on the cabinet.

## What the milliseconds are made of, measured 2026-12-22, 1:28 to 1:33 AM (M6.10, no art yet)

One run of a switching copy (`speed_pack.py`): all 138 lights lit, one ball rolling at 1 m/s, the game in attract mode. Every 2.5 s one thing goes off and
comes back. **The base came back 11 times at 3.46 to 3.48 ms**, so a change of 0.03 is real. Means over all frames.

| Taken away | Saves, ms per frame | Whose |
|:--|--:|:--|
| **Ambient occlusion** (soft contact shadows, a pass over the whole 4K picture) | **0.76** | table, or its .ini |
| **Screen-space reflections** (shine on upright faces, a pass over the whole picture) | **0.34** | table |
| **Playfield reflection** (all of it) | **0.33** | table |
| All 138 lights off | 0.20 | table |
| of that: the 64 bulbs with halo / the 74 inserts / the light from below | 0.17 / 0.05 / 0.04 | |
| Clear ramps, clear walls, pop bumpers (15 parts) | 0.11 | table |
| Bloom | 0.10 | table |
| Small moving parts (targets, triggers, flippers, gates, spinner, plunger) | 0.07 | table |
| ... the same and the clear parts left out of the reflection only | 0.08 | table |
| The ball, with its motion blur | 0.05 | - |
| Ball shadows from all 64 bulbs, switched **on** | costs 0.01 | table |
| Ambient occlusion and playfield reflection together | 1.06 | |
| Ambient occlusion, screen-space reflections and bloom together | 0.82, not the 1.20 of the single values | |
| Everything above together | 1.62 | |
| The LCD window (a run with `ScoreViewOutput = 0`) | 0.18 | the LCD itself |
| **Left with everything off:** VPMU's LCD drawing, the LCD window, the finished static picture, tone mapping, Gary's FXAA and sharpening | 1.85 | not ours |

**Savings add up, more or less.** With the art and the light plan in (round of 2:47 AM): ambient occlusion and screen-space reflections together 1.17 (single: 1.18), screen-space
and playfield reflections 0.77 (0.76), ambient occlusion and playfield reflection 1.03 (1.20), all three 1.48 (1.57). Only the one step here that also took bloom away saved clearly less
(0.82 against 1.20), and so did "everything together" (1.62 against 1.96). Why is not known.

**At 99 % a saving counts about the same:** ambient occlusion off took 0.87, 0.67 and 0.84 off the 99 % value in the three runs, 0.74 to 0.76 off the mean. But the 99 % value of a short
stretch is worth little: the base's own went from 4.35 to 5.14 over 2.5 s steps, because the 60 LCD pictures a second drift slowly against the 144 frames. All base steps
together (3646 frames): **99 % at 4.81, highest 5.28.** So means for differences, and a run of a minute or more for the verdict.

**The 60 slow frames.** 60 frames a second cost 0.8 to 1.3 ms more than the other 84, with the LCD window off just the same (60.0 and 59.6 a second). It is
**VPMU drawing the machine's LCD picture on the graphics card**, inside the VPX process: its log says "ANGLE EGL 1.5 - the LCD is drawn by the host" and counts 1681 LCD
pictures in 30 s. PresentMon books that work on whichever VPX frame it falls into. So the 99 % value is the normal frame plus one LCD picture:
about 2.95 + 1.5. Nothing in the table changes it. VPX's own LCD window adds 0.18 on average. The style of the layout file does not matter either (LCD against CRT: 3.49 and 3.48).

**Play is not heavier than attract mode:** mean 3.40 to 3.52 in the game, 3.42 to 3.43 in attract (8 s windows of the baseline).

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

## Which parts cost what: how to measure it again

```powershell
python -X utf8 scripts/speed_pack.py --pack <build>/<rev>/pack --out <build>/<copy>/pack     # convert it, and only then copy the .ini and .nix beside it: saving deletes an .ini that lies there
pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <copy> -Tag <name> -Plan <runs>.json -WaitMinutes 25     # run_in_background, at most 5 min of runs
```

Raw data of 1:28 AM: `F:\Spike2\builder\elvira\build\sp2\speed-go1\` (plans beside it in `sp2\plans\`). His ini and the live NVRAM have the same hash before and
after. The installed table files were left out of that check by mistake; compared by hand afterwards, all three equal their build (r156m610).

## With the first art, measured 2026-12-22, 2:41 to 2:53 AM (l1b: M6.11 with the playfield art)

"Light" = the light plan (`looks-light.json` as it was then) put into l1b with `apply_light.py`. Milliseconds per frame, all lamps lit and one ball rolling, unless it says game.

| What | Mean | 99 % | Frames | Against the base |
|:--|--:|--:|--:|:--|
| Base, M6.11 without art | 3.49 | (4.49) | 1123 | |
| With the playfield art (picture 1904 x 4212, inserts show it) | 3.66 | (4.61) | 1023 | **+0.17** |
| ... as a game, 88 s | 3.61 | **4.83** | 12544 | +0.14; 99 % as before (4.85) |
| Art and light | 3.88 | **5.23** | 3659 | **+0.39**: the five fills are 0.22 of it |
| Art and light, steps 1 and 2 (no screen-space reflections, ambient occlusion for still parts only) | 2.91 | (3.98) | 1053 | -0.58: **the two steps save 0.97** |
| ... and step 4 (reflection mode 3) | 2.64 | (4.25) | 1052 | -0.85: **step 4 saves 0.27** |

99 % values in brackets rest on 8 s and can be 0.4 off. No late frame in any of these runs.

**One part at a time, with art and light** (the base came back 11 times at 3.86 to 3.90): ambient occlusion 0.81, playfield reflection 0.39, screen-space reflections 0.37, bloom 0.13, clear parts
0.12, inserts 0.05, all bulbs with the fills 0.41, the fills alone 0.22, light from below 0.03, moving parts 0.01, ball 0.05, ball shadows 0.

Raw data: `F:\Spike2\builder\elvira\build\sp4li\speed-go3\` and `speed-go4\`. All guarded files (his ini, the live NVRAM, every installed Elvira file) have the same hash before and after.

## Later steps (add one row per measured step)

| Step | Build | Attract 99 % | Game 99 % | All lit 99 % | Late frames | Room | Date |
|:--|:--|--:|--:|--:|--:|--:|:--|
| L0, no art | r156m610 | 4.92 | 4.85 | 5.67 | 0 | 0.4 | 2026-12-22 |
| L1, playfield art | l1b | - | 4.83 | 5.70 | 0 | 0.4 | 2026-12-22 |
| L1 to L6 (playfield, plastics, ramps, crypt, back panel), today's light | l6a (M7.1) | - | **5.29** | **6.27** | 0 | 0.8 in play, none in the lamp show | 2026-12-22 |

| L1 to L8: all the art, the light plan, steps 1 and 2 | r187m71 (M7.1) | - | **4.10** | **5.02** | 0 | **2.0 in play, 1.1 in the lamp show** | 2026-12-22 |
| M7.1 as installed (AUTOTEST file of the same build) | r194m71 | - | **3.98** | **4.91** | 1 while booting | **2.1 in play, 1.2 in the lamp show** | 2026-12-22 |
| M7.2: insert lights after GI, ramp steel, motor sounds, solid ramp edges (AUTOTEST file of the same build) | r206m72 | - | **4.10** | **4.97** | 1 while booting | **2.0 in play, 1.1 in the lamp show** | 2026-12-22 |

**r187m71, 3:59 AM: it passes, no further saving is needed.** Measured at 3840 x 2160, milliseconds per frame:

| Run | Scene | Mean | 99 % | Highest | Over 6.1 | Frames |
|:--|:--|--:|--:|--:|--:|--:|
| As built | in play, 88 s | 2.88 | **4.10** | 5.36 | 0 | 12501 |
| As built | lamp show | 2.90 | **5.02** | 5.49 | 0 | 1202 |
| As built, again | lamp show | 2.96 | 4.95 | 5.42 | 0 | 1203 |
| No playfield reflection (step 4) | lamp show | 2.63 | 4.58 | 5.08 | 0 | 1202 |
| Reflection of still parts and balls only (step 5) | lamp show | 2.74 | 5.05 | 6.61 | 1 | 1202 |

No late frame in any run. Against l6a (same art, old light) the mean in play fell by 1.28 and the 99 % value by 1.19. In the 6 s between the lamp show and the game 2 of 831 frames were over 6.1
(highest 6.63): the ROM is still booting then. If a saving is ever needed, take the playfield reflection off altogether: 0.27 to 0.33 on the mean, and it shows less than step 5 (looks-light.md, section 4).
Raw data: `F:\Spike2\builder\elvira\build\sp187\speed-go11\`.

**r206m72, 8:31 AM, the final check before M7.2's install:** in play mean 2.88, 99 % 4.10, highest 5.34 (12392 frames); lamp show mean 2.95, 99 % 4.97, highest 5.18 (1202 frames); none over 6.1 in either. While
the game boots 2 of 830 frames were over, highest 7.63, one late. Not in the AUTOTEST file: the backglass's speaker lights, 0.04 ms (figure of the builder session). Raw data:
`F:\Spike2\builder\elvira\build\msr206m72\speed-final\`.

**r194m71, 5:52 AM, the final check before M7.1's install:** in play mean 2.88, 99 % 3.98, highest 5.06 (12283 frames); lamp show mean 2.92, 99 % 4.91, highest 5.23 (1201 frames); none over 6.1 in either. Between
the two, while the game still boots, one frame of 830 took 7.89 and came late. Raw data: `F:\Spike2\builder\elvira\build\msr194m71\speed-final\`.

**What the spare time could buy** (r194m71 = M7.1, 6:22 to 6:35 AM, only the table's own `.ini` changed; the limit is 6.1 at 99 %):

| Setting | In play: mean | 99 % | Late | Lamp show: mean | 99 % | Late | Fits |
|:--|--:|--:|--:|--:|--:|--:|:--|
| Today | 2.89 | 4.26 | 0 | 2.94 | 5.08 | 0 | yes |
| Smoother edges (`MSAASamples = 1`, 4x) | 4.03 | 5.01 | 0 | 4.13 | **6.29** | 1 | no: 29 of 1200 frames over in the lamp show |
| Contact shadows (`DynamicAO = 1`) | 3.71 | 4.72 | 1 | 3.74 | 5.85 | 0 | yes |
| Both | 4.92 | **6.35** | 2 | 5.02 | **7.22** | 19 | no |
| MSAA 8x (`MSAASamples = 3`; only 4 s of play) | 5.42 | **6.56** | 3 | 5.47 | **8.42** | 55 | no |

In play about 7700 frames each, in the lamp show about 1200. Today's lamp show again in the second round: 2.94 and 4.97. Not measured: 4x without the playfield reflection, about 5.9 in the lamp show (estimated:
6.29 less the 0.4 that step saved at 99 % with r187m71). What each one does to the picture: looks-light.md, section 8. Raw data: `F:\Spike2\builder\elvira\build\msr194m71\speed-edges1\` and `speed-edges2\`.

**What r187m71 still pays for,** one part at a time (4:13 AM, all lamps lit, one ball; the base came back 11 times at 2.88 to 2.94, 99 % 4.29 over 3651 frames): playfield reflection 0.27, small parts 0.19,
fill lights 0.18, all bulbs with the fills 0.15, bloom 0.11, light from below 0.05, inserts 0.04, ball 0.03, clear parts 0.02, lamp faces and ball shadows nothing measurable. With all of that off 2.47 is left.
Steps of 2 s: good to about 0.03. Raw data: `speed-go12\`.

**l6a, 3:02 AM:** in play a mean of 4.16 (l1b 3.61, no art 3.47), so L2 to L6 cost 0.55 on average and 0.46 at 99 %. 2 of 12501 frames were over 6.1, highest 6.23, no late frame. In the lamp show, which
runs while the game boots, 29 of 1203 frames were over 6.1 (highest 6.71), also without a late frame. That scene does not happen in play, but it fails the limit. Raw data:
`F:\Spike2\builder\elvira\build\sp6li\speed-go5\`.
