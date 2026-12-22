# Godzilla LE (Stern 2021): EDIT log

Gary's report (2026-12-20) on `Godzilla (Stern 2021) limited edition 2.6 VPMU` (real LE code `godzilla_117h` via VPMU):
1. the right-side shield spinner is missing (switch 37);
2. the left orbit scores as Left Ramp Made (62);
3. the captive ball / magnet never sends Godzilla Target (51), so modes can't progress.

Root cause of all three: marty02's 2.6 is Stern art over **Sega's 1998 Godzilla** toys and rules. vpmu-patcher's map then
rewired Sega switches to Stern numbers; Stern-only toys were never built or got the wrong number. Full research:
`.claude/skills/vpx-table-author/planning/research-godzilla.md`. Switch/coil list: Stumblor `GameData/Godzilla/gamedata.txt`.

## Reference table

`Godzilla Pro (Stern 2021) Nightmare Before Christmas 1.0.2 VPMU` (on the cabinet, `godzilla_117`) wires the same game:
`Spinner001_Spin` 37, `Target007_Hit` 51, `Trigger016_Hit` 62 (on its left ramp `Ramp008`, near the top),
`Trigger008` 59 at the upper left and `Trigger009` 58 at the right (`.vbs` lines 13228-13241). Its table is a different
size (2228 vs 2362 tall), so only the wiring and spinner settings transfer, not positions.

## What the LE table has (from its JSON pack, 2026-12-20)

| Part | Where | Was | Finding |
|:--|:--|:--|:--|
| `sw21` trigger | (705,1115), lane between `Wall035` (x 661) and `Wall034` (x 742) | pulses 37 once per pass | the shield lane; no spinner |
| `sw47` trigger | (163,387), left orbit lane | `Switch(62)` | Sega's LEFT ORBIT switch; orbit then hits `Tflash` (59) and `sw48` (58), as NBC does |
| `RampG` / `RampG001` | (152,693) → (707,156), 60→90 high | — | Sega's Godzilla ramp, the only left ramp. `sw26` gate near its start, `TriggerrampG` (587,169) near its end (sound only), `K6` at the end |
| `sw33` invisible wall + `sw33p` primitive | (239,801), beside `magna2` (248,832) | pulses 27 Maser | the Magna Grab target; 27 is also sent by `sw20` |
| `sw33_Timer` | — | resets `sw20p` | marty02 typo |
| `mMagnaSave2` | `magna2`, coil 16 | correct | only fires once the game sees 51 |
| `Kicker1` | (246,636), disabled | patcher removed its `CreateBall` | 200 units above the magnet: Sega's left captive ball, not the newton ball. Left removed |
| `rampmecha` | (747,1037) → (807,917), invisible | — | an invisible ramp from the shield lane's top towards `MechaMagnet`; exists already |

## What the EDIT changes (recipe `recipes/godzilla-le-2.6-vpmu.json`)

- **(a)** New `ShieldSpinner` (clone of `sw62`, the Top Spinner) at (702,1112), rotation 12, length 80: wall to wall across
  the lane (81 wide), perpendicular to its ~12° tilt. `ShieldSpinner_Spin` pulses 37; `sw21` keeps only its sound.
- **(b)** `sw47` no longer sends 62; `TriggerrampG` pulses 62 (ramp made at the ramp's end).
- **(c)** `sw33` pulses 51; its timer resets `sw33p`.
- The **masonm 70th B&W 1.0.0** table has the same parts and coordinates (its JSON differs only in editor visibility and
  looks) and the same script except `B2ScGameName`; the same recipe applied cleanly to it.

## Proof so far

| Check | Result |
|:--|:--|
| Baseline round trip (LE, 70th) | only `date_saved`/`save_rev` differ |
| Recipe applied (LE, 70th) | 1 clone, 7 script edits, every match count exactly 1 |
| Rebuild + re-extract | `ShieldSpinner` keeps every key; only save fields and a trailing newline differ |
| Copies on the cabinet | 10 files, SHA-256 match; launchers `Play Godzilla VPMU EDIT.bat`, `Play Godzilla 70th B&W (masonm) VPMU EDIT.bat`; TEST-GUIDE #34/#35 |
| Load check on the cabinet (LE EDIT) | pass: Direct3D 12, startup, ROM running, 0 script errors, `Loading script: ...2.6 VPMU EDIT.vbs` |
| Gary's play test (LE EDIT) | pass on all three (2026-12-20) |
| 70th B&W EDIT | load check pass and Gary's play test pass on all three (2026-12-20 14:30) |

Done-when, per fix: 37 counts more than once per pass through the spinner; an orbit shot logs 58/59 and no 62, a ramp
shot logs 62; a shot at the Magna Grab target logs `51`, then coil 16 pulses (`Read-VpmuSwitches.ps1 -Switches 37,51,58,59,62 -Coils 16`).

## Not fixed (flag to Gary)

- `sw28` sends 63 VUK Opto and `sw44` sends 64 VUK Exit Opto, but the table has no VUK and coil 18 has no callback.
- `sw46` is a spinner that sends 29 Skill Shot on every turn.
- The shield bank never rotates (`PadShield` fakes 41/42); no jump ramp to the Mechagodzilla magnet from the spinner
  (an invisible `rampmecha` exists but nothing feeds it on purpose).
- Sega's three captive balls stay removed.

## NBC Godzilla Pro (Nightmare Before Christmas 1.0.2 VPMU): flashing arrows and 130 fps

Gary's report via the main session (2026-12-20): the arrow inserts flash far more than on the LE, and the table runs at
120-130 fps instead of 144.

**Cause:** NBC was an original-rules table (Jack Skellington modes, its own attract show). The godzilla_pro map converted it
to the real Pro ROM, but `Table1_Init_orig` still starts the old game's 13 ms `GameTimer`, which does three things:
- **`Insertupdate`** writes every one of the 82 `InsertsAll` lights from the old game's `Blink()` array, every 13 ms. The
  old game never starts, so its attract show keeps setting the 17 RGB arrows (`InsertsRGB`, li023-li038 + li051) to
  state 2, blinking `111011101110111111` every 60 ms. The converter's `PadUpdateLamps` writes the ROM's lamps only on
  change and re-asserts them every 500 ms, so the old blinker wins most of the time: the flashing.
- **`Update_RGB_inserts`** (inside it) calls `UpdateMaterial` 17 times every tick.
- **`updateXlights`** rewrites the image and brightness of every Christmas bulb that is off (230 bulbs in five collections),
  every tick: about 17,700 COM writes a second.

**Fix (recipe `recipes/godzilla-nbc-1.0.2-vpmu.json`, script-only; the EDIT `.vpx` is a byte copy):** `GameTimer` calls
`PadInsertMaterials` instead of `Insertupdate`. It was meant to recolour the arrow materials from the ROM-set light colour,
only on change; it fails instead ("Known bug" below). The bulbs' off look is written once (`PadXOff`). The live `.vbs`'s action-button fix is kept, since the recipe
was applied to the live `.vbs`.

### Known bug: the shipped NBC script fails on every tick (found 2026-12-22, not repaired)

`PadInsertMaterials` reads `InsertsRGB(i-1).ColorFull`; VBScript can't hold that type (lessons 20-21). Evidence: the
cabinet's `vpinball.log` holds 12,288 × `Runtime error on line 13495, col 2: Variable uses an Automation type not supported in
VBScript` from 13:41:59 to 13:44:39 on 2026-12-20, the end of Gary's play test (the log had been erased at 5 MB just before,
so there were more).

| | |
|:--|:--|
| Works | The ROM's lamps drive the arrows alone (`Insertupdate` is gone); `updateXlights` comes before the failing line, so the bulb fix still runs |
| Doesn't run | The arrow material colours, and all of `GameTimer_Timer` after line 705: the bones' movement, Jack's head turning, the follower, the GI colour fade (`aGILights`), `Primitive154`'s jump |
| Not known | The real fps of a correct build. All three NBC EDIT runs below had this part of the timer dead or stubbed |
| Undo | The pre-edit table is in `Spike2\retired\` (flashing arrows, 136.5 fps, no script error from this) |

Repair to try (**not tested**): don't read the colour back. `PadShow` computes it when it writes `o.ColorFull = RGB(...)`: call
`UpdateMaterial "InsertPurpleOn" & n` there for the 17 `InsertsRGB` lights, when the value changes, and drop
`PadInsertMaterials` from `GameTimer_Timer`. `PadShow` runs under `On Error Resume Next`, so an error there stays silent:
prove the material call with a trace line. `GameTimer_Timer` then runs to its end again, so look at the bones, Jack and the GI, and
compare with the old table: its GI colours come from the old game (`rl()`), and may turn out to be another writer to stop.
Then: 0 errors on SERVER (copy the `godzilla_117` set to `F:\Spike2\roms-F` first; only `godzilla_117h` was there on
2026-12-22), a load check, fps again, and Gary's eye on the arrows.

**Measured** (`spike-tables/scripts/pm-audit.ps1`, attract mode, 30 s each, 2026-12-20 13:03; the EDIT sidecar is
swapped between runs; the runner is `references/nbc-ab-runner.example.ps1`, a copy of `F:\Spike2\editor\godzilla-nbc\variants\run-ab.ps1`):

| Run | fps | frame p99 / max ms | anim err p1/p99 ms | GPU busy p50 ms |
|:--|:--|:--|:--|:--|
| Godzilla LE 2.6 (baseline) | 143.9 | 7.06 / 7.13 | -0.82 / 0.79 | 3.95 |
| NBC original | 136.5 | 13.92 / 20.84 | -8.15 / 4.98 | 2.33 |
| NBC EDIT, insert fix only | 143.8 | 7.02 / 13.89 | -1.55 / 1.49 | 2.29 |
| NBC EDIT, insert + bulb fix (shipped) | 144.0 | 7.05 / 7.14 | -0.82 / 0.94 | 2.27 |
| NBC EDIT, all script timers stubbed (diagnostic only) | 143.9 | 7.06 / 7.14 | -1.24 / 1.10 | 2.28 |

The GPU never came close to the 6.94 ms budget, so lights, flashers and reflections were not the cost. The shipped EDIT
equals the no-script ceiling, partly because its timer stops half way ("Known bug"). Gary played it: arrows like the LE, smooth,
nothing he saw was broken. No load check and no log check were done on it. TEST-GUIDE #37.

## Cabinet runs

(appended per run: date, what ran, NVRAM backup name, log summary, Gary's verdict)

**2026-12-20 ~11:12-11:18, LE 2.6 EDIT.** NVRAM backed up to `pinmame\nvram\godzilla_117h.nv.pre-edit-test-20261220`,
`smoke-tables.ps1` load check (pass), NVRAM restored (hash match), then launched for Gary through the EDIT launcher; he
played ~4 min. Gary's verdict: spinner **works**, orbit and ramp **both right**, Magna Grab target **works** (registers,
magnet grabs, modes move on). His game's NVRAM was kept; the backup is still there.
Log (`Read-VpmuSwitches.ps1`): the log held only its last ~70 s when read (VPX erases its log at 5 MB, lesson 7). In that
window: 37 ×55, 51 ×4, 62 ×1, 59 ×1, 58 ×0, 0 script errors. Coil 16 did not appear in the two `solenoid pulses` lines
(coil 17, the Mecha magnet, did ×4) although Gary saw the magnet grab: unexplained, check on the next run with the full log.

**2026-12-20 ~14:30-14:40, 70th B&W EDIT.** NVRAM backup `godzilla_117h.nv.pre-70th-check-20261220`, load check pass,
NVRAM restored, then Gary played: spinner **works**, orbit/ramp **both right**, Magna Grab target **works**. The log held the whole
run this time (read before VPX was closed): 37 ×18, 51 ×13, 58 ×12, 59 ×6, 62 ×4, coil 16 ×4, 0 script errors. Coil 16 does
pulse, which settles the LE run's open question (that log had lost its start).

## SERVER self-playing test (added after the cabinet runs, 2026-12-20 ~15:00)

The same proof without the cabinet or Gary: `recipes/godzilla-le-2.6-vpmu.tests.json` + `make_edit_autotest.py`,
pinned exe with VPMU, its own `-PrefPath`, the cabinet's `godzilla_117h.nv`, 150 s. Run 3 (trace to a file; the table
is locked, so `Debug.Print` printed nothing):
- shield lane placement: `ShieldSpinner_Spin` 9 times per pass, all 3 rounds; game 37 ×18;
- RampG placement: `TriggerrampG_Hit` in 2 of 3 rounds; game 62 ×2;
- Magna Grab placement: `sw33_Hit` 3 of 3; game 51 ×2, Godzilla magnet coil 16 ×2;
- left orbit placement (155,700) never reached `sw47`: it started in a side slot (`Diverter2`/`Wall020`). Moved to
  (115,500) where the orbit lane is 100 wide.
Run 1 was lost: its log was the builder's Elvira run (shared `%APPDATA%` log), which is why every run now has its own `-PrefPath`.

## Swapped in (2026-12-20 ~15:10, Gary: "swap them in")

The three originals and their `.pre-*` siblings (20 files) and the three EDIT launchers are in `Spike2\retired\`;
the EDIT files carry the original names, so `Play Godzilla VPMU.bat`, `Play Godzilla 70th B&W (masonm) VPMU.bat` and
`Play Godzilla Pro - Nightmare Before Christmas VPMU.bat` open the fixed builds (vpx hashes checked).
To run a recipe again, start from the retired original with its `.vbs`, or from a newly patched build: the live files already have the edits.

Run 4 (orbit start moved to (115,500), ramp shot faster): the ramp fired 62 once, then after the round-1 orbit placement
nothing else fired and coil 16 pulsed 4 times: the game's Godzilla magnet most likely held the ball and pulled each
later placement back. The orbit placement still never reached `sw47`. Open: a placement that reaches `sw47`, and a
way to keep the game's own toys (magnets, locks) from holding the ball between placements. Run 3 stands as the proof;
the orbit's "no 62" is proved by the script itself (`sw47` no longer sends 62; `grep` for every sender of 62).
