# Elvira's House of Horrors (Stern 2019) - Claude build

Gary's choice for the first Claude-built table (2026-12-20). VPMU's README: "`ehoh_113h` ... has no table yet".

## Sources (on SERVER, never in the repo)

| What | Where | From |
|:--|:--|:--|
| Card | `F:\Spike2\cards\elvira3-1_13_0.Release.16G.sdcard.raw.zip`, archived on the cabinet `D:\Spike2\cards` (SHA-256 match) | Stern SD-card page, "Elvira's House of Horrors LE - v1.13.0" (EULA ticked with Gary's OK, 2026-12-20) |
| ROM set | `F:\Spike2\roms-F\ehoh_113h.zip` (7,470 MB, all CRCs match); cabinet `Tables\pinmame\roms` (SHA-256 match) | VPMU 1.2.16 `Build-RomSet.ps1` (copy in `F:\Spike2\tools\vpmu-1.2.16-rom-builder`) |
| Manual | `F:\Spike2\builder\elvira\source\Elvira_LE_Pre_web.pdf` (60 pages; same file for Premium/LE/SE) | sternpinball.com/manuals |
| Figures | `F:\Spike2\builder\elvira\manual\pf_switches.png` (+ `_grid`): p17 at 1 px per VPX unit | `scripts/render_figure.py` |
| Device list | `F:\Spike2\builder\vpmu-1.2.16\devices\ehoh_113h.csv` (109 switches, 22 coils, 498 lamps, 5 motors) | `PINMAME_DEVICES` + `vpmu_view` |
| Post-setup NVRAM | `F:\Spike2\builder\elvira\ehoh_113h.after-guided-setup.nv` | Guided Setup through `vpmu_view --press` (English, USA, not free play, 1/1.00 3/2.00) |
| Builds | `F:\Spike2\builder\elvira\build\r1`..`r7` | `scripts/Build-Table.ps1` |

Numbers used by M1, all identical in the manual and the device CSV: lanes 1/2/5/6, slings 7/8, flipper buttons 9/10,
EOS 11/12, trough 20..15 + jam 21, shooter 22, top lanes 63/64, pops 65/66/67, Lockdown (launch) 100, START 103,
coins 106-109, tilt 111, slam 114, interlock 1024; coils 1 trough, 2 auto plunger, 3/4 flippers (48/46), 5/6 slings,
21-23 pops, 33 GAME ON. Cabinet numbers come from spike2.vbs's `ehoh` case.

## M1 status

r7 (`...\build\r7\Elvira's House of Horrors (Stern 2019) Claude M1.vpx`, sha256 `7D98C891...F3B`) is the cabinet
candidate. r6 is the same table with the AUTOTEST harness.

| # | Criterion (builder-plan section 5) | Receipt |
|:--|:--|:--|
| 1 | Pack -> .vpx -> pack, nothing lost | `Build-Table.ps1` step 5: "no keys dropped" |
| 2 | Audit: no load errors | step 6: 0 error/warning lines |
| 3 | Layout lines up with the playfield image | `review\overlay_m1.png`; r6 playfield window capture |
| 4 | Coin and START accepted | r5 log: `switch closures: 106x4`, `GAME ON True` 0.2 s after START 103 |
| 5 | Ball served and launched | `coil 1 trough`, `sw 22 on`, Launch 100 -> `coil 2 auto plunger`, ball leaves the lane |
| 6 | Flippers fire from the button switches | `solenoid pulses: 3x19 4x19`, EOS `11x38 12x38` |
| 7 | Sling / outlane / pop hits score on the LCD | switches 1, 6, 7, 65, 67 closed; coils 5, 21, 23 fired by the game; LCD `BALL 2  2,311,560`, `250,000 2X Bonus` (r6 shots) |
| 8 | Drain serves the next ball; game ends after ball 3 | `GAME ON False/True` at 46/48 s and 83/85 s; `GAME ON False` at 120.7 s, then flipper buttons fire nothing |
| 9 | No cabinet table modified | Nothing written to the cabinet except the new ROM set and card (new names) |

All of the above ran **on SERVER**. Still to do on the cabinet, with Gary's OK: copy the set, NVRAM, launcher; one
attract load check; Gary plays one game.

## Known gaps in M1 (deliberate)

- The playfield image is the manual's line drawing with switch numbers, not the art.
- No ramps, toys, inserts, GI, sound effects, backglass. The upper playfield is open.
- No one-way gate at the shooter-lane top: its pass direction is unverified, and a wrong one would trap every launch.
- Flipper EOS switches follow the coil, not the bat's angle.
- The shooter switch sits where the ball rests on the plunger (the machine's is a little higher).

## M2 status (2026-12-20)

r10 (`...\build\r10\Elvira's House of Horrors (Stern 2019) Claude M2.vpx`, sha256 `800F0E51...D69D`) is the cabinet
candidate; r9 is it with the switch sweep harness.

- **Switches added:** standups 25-27, 89-91 (3-banks), 45/46 (house), 68 (pop target), 74/75 (crypt); spinner 81;
  rollovers 32 (left loop), 83 (right loop); cellar VUK 48 (enter opto 44, coil 18) and crypt VUK 86 (crypt opto
  76, coil 17) as holes the game kicks out of.
- **Lights:** every playfield lamp from page 22 (`lights-p22.json`, 156 light parts): inserts, RGB arrows as three
  pure-colour lights, GI strings 171-174, pop lamps 180-182, flashers 183-192/195. `Lights(n)` arrays, driven by
  core.vbs (`UseLamps = 1`) with the game's fades.
- **Receipts:** r9 on SERVER, 260 s, three games: VPMU's switch closures include all 30 switches the spec places
  (`missing:` empty); coils 17 x4 and 18 x2 fired and kicked the balls out; no script errors. Attract mode lights
  the inserts, arrows, flashers and pops (r8 `shots\attract.png`). Placement check: page-22 lamps land on page 17's
  drawn insert outlines (`review\overlay_m2.png`).
- **Left out on purpose (M4/M5):** ramp optos 34, 35, 43, 71 and the cellar backdoor 47 (a flat table would fake
  ramp shots); locks 28/29, 39-41, 54 and the drop target 38 (a flat table would fake locked balls); motor switches
  49-60, 77-79 (VPMU closes them). Target facing and spinner angle are first guesses: Gary's play decides.

## Next

M3 flat geometry (orbits, lane guides around the 3-banks and the crypt), then M4 ramps: the left ramp first, with the
garage lock (post coil 13, optos 39-41) after it.