# Lessons: every trap hit building Elvira M1 (2026-12-20), with the fix

Each was found by a failing run, not by reading. The fix is in the generator or scripts unless it says otherwise.

| # | Symptom | Cause | Fix |
|:--|:--|:--|:--|
| 1 | `-Convert` exits 1 after ~25 s, no log line, no output | `pwsh -File x.ps1 -Args 'a','b'` hands the script ONE string, so VPX got a garbled argument | `Invoke-Vpx.ps1` takes `-Command/-Source/-Dest`. A plain run converts in under a second |
| 2 | Audit warnings: playfield "not a multiple of 4"; ball "spherical mapping" | 953 px figure render; the template table's ball setting | Generator crops the image to multiples of 4 and sets `ball_spherical_mapping: false` |
| 3 | Play pauses itself ("Pausing Game") the moment the first ball moves, local runs only | A fresh `-Ini` has no `StartupWizardVersion` / `SetupDone`: VPX opens its first-run wizard, and an open in-game page pauses play when a ball moves (`InGameUI.cpp`) | Test ini sets `[Player] StartupWizardVersion = 1` and `[Frontend] SetupDone = 1` (the cabinet's ini has both) |
| 4 | Those two keys came back blank | VPX rewrites the `-Ini` file on load and reads `1   ; comment` as invalid | No inline comments in a VPX ini |
| 5 | Ball sat in the shooter lane, switch 22 never closed | Wire-shaped triggers (shape 1) detect by their **drag-point outline**, not `radius` (only Star/Button use the radius, `src/parts/trigger.cpp`); the template's outline was elsewhere on its own table | Generator rebuilds each trigger's outline as a square around its centre |
| 6 | A 90-unit-wide shooter lane let the served ball rest off the plunger | Lane wider than the ball needs | `ShooterLaneRight` wall: lane 72 units wide |
| 7 | `Wrong number of arguments or invalid property assignment: 'SolAutoPlunger'` on every coil 2 | core.vbs defines a global `Sub SolAutoPlunger(p, e)`; it loads after the table through `ExecuteGlobal` and replaced the table's sub | Generated procedures are prefixed `Bld`; `Test-VbsSyntax.ps1` reports any top-level name a system script also defines |
| 8 | `cvpmImpulseP.AutoFire` can fail on its sound | `AutoFire` plays `mExitSndBall`, unset unless `InitExitSnd` is called | Generator calls `InitEntrySnd ""` and `InitExitSnd "", ""` |
| 9 | curl / Invoke-WebRequest: TLS failure on `wp.sternpinball.com` | Schannel handshake rejected (SEC_E_ILLEGAL_MESSAGE) | Python `urllib` downloads it |
| 11 | (avoided) Insert lights would glow somewhere else | Classic lights, like wire triggers, light the area inside their drag-point outline, and the template's is elsewhere | Generator gives each light a 16-point circle around its centre |
| 12 | Page 22's light figure does not line up with page 17 | It is a raster on its own frame and scale | Fit on two features both figures show (flipper pivots), check on a third (pop ring): `map` in `lights-p22.json` |
| 13 | The test game ended before the sweep reached every switch | Three balls drain faster than ~30 placements | Harness starts a new game after 15 s with no ball |
| 14 | Every launch ended stuck at the top of the shooter lane (r11) | A flat one-way gate at the lane top passes launches and blocks the way back, but a ball coming down the orbit just rests on it | Angle the gate down toward where the ball should go, and end the lane wall below it (r12) |
| 15 | A shot ball placed while another placement left it in a kicker never moved (r11) | A ball held in a kicker ignores position and velocity changes until kicked | Harness order: shots, switches, VUKs, outlanes |
| 16 | A test game never started: START at 16 s accepted, no ball served (r12) | VPMU's boot time varies: 16 s of game time was only ~7 s of emulated time | The harness starts its no-ball clock at START: 15 s without a ball means coin up and START again |
| 17 | Half the flipper shots started from somewhere else (r18) | The harness moved "ball 1", which was a ball parked in a dead spot or held in a kicker | Follow the ball in play (still for the shortest time, not in a kicker) and track it by `ID` |
| 18 | Flipper shots never cradled (r19) | The ball was dropped as the flipper started up: the rising bat hit it | Lift the flipper, drop the ball 0.3 s later |
| 19 | Dead spots only showed as "the next placement didn't happen" | Nothing reported a ball standing still | STALL detector: any ball still for 2 s away from kickers, plunger and a held flipper is logged with its position |
| 20 | How many test tables can run at once on SERVER (8 logical processors, RTX 3090) | VPMU emulates the Spike 2 CPU in software: the CPU is the limit, not the GPU | Measured 2026-12-20, 2-min runs: 1 copy CPU 45%, real time 1.00; 2 copies 54%, 1.00/1.00; 3 copies 80-96%, 0.88-0.94; 4 copies 90-100%, 0.64-0.67; 3 copies at 30 fps 0.86 (frame rate doesn't help). Use `Play-Test.ps1 -Runs 2`. A lagging game shifts flipper-coil timing, so shots stop being repeatable: keep every run at 1.00 (the report prints the ratio) |
| 21 | Repeated flipper shots went to different places (r24-r27) | Four sources: scatter and difficulty spread; the game's button-to-coil path (a frame of jitter) and its coil callbacks dropping the bat; a 20 ms timer; and a cradle start judged at one instant (a rocking ball is still at each turn) | Test builds: difficulty and scatter 0; flipper shots move the bat directly on a 1 ms timer (`ACCURATETIMERS` fires timers in the physics loop) with the game's flipper callbacks ignored; the ball must be still for 0.5 s near its pivot, then is pinned to one exact cradle point. r28: left 200 ms 32 in 4/4, 330 ms 45 in 5/5. Compare the FIRST switch a shot reaches: pops scatter whatever comes after |
| 22 | A dead spot moved each time a pocket was patched (r21-r26) | Two guides meeting at a sharp angle, or a flat top on a block, make a pocket | One smooth guide instead of two that meet; no flat tops at the playfield's edge; the STALL detector finds each one |
| 23 | A right loop stopped dead at the same spot every time (r33, r35: 9/9) | A rubber band on a guide stood 9 units proud of the 8-thick guide; a ball coming up beside it met the band's end post head-on and went back. Not found by moving the guide alone (r35) | Make the guide as thick as the band (post radius + ring, each side), so the rubber is flush, and give the ball a shallow slope (under ~20 deg) before it, never a post end |
| 24 | 15 "hops" of 150-160 units the first time a ramp was in the table (r35) | The hop detector measures height above the playfield; a ball on a ramp is high | `plot_tracks.py` drops high points that start inside a ramp's footprint (centreline + half width + 30) and counts them as ramp rides |
| 25 | The overhead photo sat ~150 units low and 15% small at the top (v1 registration) | The "wood corners" read on the photo were the cabinet edges; raised screws also move ~30 px by parallax | Register on playfield-level points only: insert centres, rollover slot ends, flipper pivots (v2: 24 points, within 5.8) |
| 26 | The left orbit had been built where the left ramp's flap goes (M3, found in M4) | Lines in the switch figure were read as a lane wall; they were the raised ramp return's mounting lines | Before placing a lane, find its arrow insert and which way it points, and check what raised part is drawn over it |
| 27 | One of two parallel test copies failed with "Error #1 loading" the table (r38) | Both VPX processes opened the same .vpx at once | `Play-Test.ps1` copies the table and its .ini/.nix into each run's folder |
| 28 | A left ramp ball passed its entry opto without closing it (r43, 6/6 at one flipper point) | The opto was a 20-radius trigger; the ramp is ~100 wide and the ball rode the edge | An opto is a beam across the ramp: trigger radius = half the ramp width there |
| 29 | A new ramp was unmakeable: 7 of 9 shots fell into a hole first (r40) | An earlier milestone's placeholder (the crypt hole, placed by label in M2) sat straight below the new ramp's entrance | When adding a shot, list every earlier `approx` part on its path and re-check it against the photo before blaming the new part |
| 30 | Ramp shots stalled at the top and fell back (r41, 5/9) | Estimated ramp height (150) too high for the shot's speed | Heights are the least certain number; when a ramp stalls at its top, lower it inside the estimate's error before changing the shot |
| 10 | `vpmu_view --devices` not in 1.2.16's help | Flag documented in the README only | `PINMAME_DEVICES=<folder>` while `vpmu_view <set> --seconds 25` runs writes `<set>.csv` |

## Facts established (were UNVERIFIED in the plans)

- **VPMU runs on SERVER**, both `vpmu_view` and inside the pinned VPX with the plugin copied to
  `F:\Spike2\builder\vpx-pinned\plugins\vpmu` (RTX 3090 through ANGLE, 44-60 fps of game code). The cabinet is
  needed only for Gary's play and final checks.
- `-Convert`, `-Audit` run headless in under a second with the pinned exe; no dialog on success.
- `vpmu_view.exe` ships with VPMU (`Z:\Visual Pinball\VPMU\vpmu_view.exe`).
- Guided Setup on a blank Elvira NVRAM: `vpmu_view ehoh_113h --press 24:-1024:12000 --press 28:1011:200 --press 31:1009:200`
  (door open, Minus, Select) saves it; the `.nv` then starts in attract.
- The manual's switch figure (Elvira p17) is vector art drawn to scale: wood frame 254.08 x 562.36 pt, aspect 2.213
  (20.25 x 44.8 in).
- A VPZ round trip of a generated pack drops no keys; changes are float formatting, `legacy_layer` 2 -> 0 and the
  save stamp.
