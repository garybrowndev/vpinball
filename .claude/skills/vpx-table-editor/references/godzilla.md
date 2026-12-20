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
| 70th B&W EDIT | offline checks only; not loaded or played on the cabinet yet |

Done-when, per fix: 37 counts more than once per pass through the spinner; an orbit shot logs 58/59 and no 62, a ramp
shot logs 62; a shot at the Magna Grab target logs `51`, then coil 16 pulses (`Read-VpmuSwitches.ps1 -Switches 37,51,58,59,62 -Coils 16`).

## Not fixed (flag to Gary)

- `sw28` sends 63 VUK Opto and `sw44` sends 64 VUK Exit Opto, but the table has no VUK and coil 18 has no callback.
- `sw46` is a spinner that sends 29 Skill Shot on every turn.
- The shield bank never rotates (`PadShield` fakes 41/42); no jump ramp to the Mechagodzilla magnet from the spinner
  (an invisible `rampmecha` exists but nothing feeds it on purpose).
- Sega's three captive balls stay removed.

## Cabinet runs

(appended per run: date, what ran, NVRAM backup name, log summary, Gary's verdict)

**2026-12-20 ~11:12-11:18, LE 2.6 EDIT.** NVRAM backed up to `pinmame\nvram\godzilla_117h.nv.pre-edit-test-20261220`,
`smoke-tables.ps1` load check (pass), NVRAM restored (hash match), then launched for Gary through the EDIT launcher; he
played ~4 min. Gary's verdict: spinner **works**, orbit and ramp **both right**, Magna Grab target **works** (registers,
magnet grabs, modes move on). His game's NVRAM was kept; the backup is still there.
Log (`Read-VpmuSwitches.ps1`): the log held only its last ~70 s when read (start of the run gone, cause unknown). In that
window: 37 ×55, 51 ×4, 62 ×1, 59 ×1, 58 ×0, 0 script errors. Coil 16 did not appear in the two `solenoid pulses` lines
(coil 17, the Mecha magnet, did ×4) although Gary saw the magnet grab: unexplained, check on the next run with the full log.
