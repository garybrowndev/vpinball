# Elvira's House of Horrors (Stern 2019) - Claude build

Gary's choice for the first Claude-built table (2026-12-20). VPMU's README: "`ehoh_113h` ... has no table yet".

## Read this first

- **How the game should play: [`rules.md`](rules.md)** (written 2026-12-21: switch order, returns, what qualifies what,
  with sources). Where a section below disagrees with it, rules.md wins.
- The sections below are dated records, oldest first. A build that is installed has a "results" section (from M6.9 on), followed by
  what changed in it; what is on the cabinet is the newest `Claude M...` row in `Z:\Visual Pinball\Spike2\TEST-GUIDE.md`.
- These statements in the older sections were proved wrong later:

| Section | It says | Found later | Source |
|:--|:--|:--|:--|
| M3, M4.1, M4, M5.2, M6 | A left orbit goes round the top and down the right past 83 and the spinner | A normal left orbit ends in the pops: 32, then 63 or 64, then 65-67. p17 draws a one-way gate across the top of the right orbit that builds up to M6.8 do not have. Gary remembered the round trip; shown the evidence he said "you go with manual and video" (2026-12-21) | rules.md D1, V1 |
| M6 and its shot sheet, Gary's answers | A released house ball (54, coil 15) comes out the left orbit | It goes out to the right, into the pops (seen twice on video). Gary remembered the left orbit; now "go with the video i think", and look for other exits too (2026-12-21) | rules.md D2, V2, V3 |
| M4, M6 | A house ball that doesn't lock rolls back down the stairs | Only a weak shot does. A house that is not lit sends the ball left, down the left orbit. Gary agrees (2026-12-21) | rules.md D3 |
| M6 | The control gate stays open 3 s after every manual plunge | It shuts early when 32 closes (within 0.15 s in 105 logged cases), and game launches get it too | rules.md D13 and "The gate and an auto launch" |
| M5.2, M6 | The right ramp can't be made from the left flipper because target 74 blocks it | 74 and 75 stood in the wrong place. Both moved after M6.8 (see M6.9). With them and the ramp's mouth as drawn (lesson 80) it works: left flipper, 65 % down the bat, 8 of 10 (r125m69) | `4678f51db`, `7f4f02cf1` |
| M6.7 | Crypt: 10 in, 9 kicked out, 0 stuck | The test counted the coil, not the ball. The ball hit target 91 and rolled back into the hole. Fixed in M6.8 | lesson 64 |
| M6 | Plunger `speed_fire` 150, and what each pull does | 240 in M6.8, 180 since M6.9. The pulls are in the M6.9 section | `542145a95` |
| Flipper shots (r20), M3.1, M4.1, M4 | The bats are too short, 118 units against a real 147 | Two different lengths were compared: 118 is the length setting; the whole bat is 20.6 + 118 + 11.8 = 150, and VPW's 147 is that same sum. Shots in builds r8x to r9x ran at a median of 46 units per 10 ms; one real shot on video measured 49 | r89 `LeftFlipper.json`; craft.md (3-inch flipper); rules.md section 2 |

## Sources (on SERVER, never in the repo)

| What | Where | From |
|:--|:--|:--|
| Card | `F:\Spike2\cards\elvira3-1_13_0.Release.16G.sdcard.raw.zip`, archived on the cabinet `D:\Spike2\cards` (SHA-256 match) | Stern SD-card page, "Elvira's House of Horrors LE - v1.13.0" (EULA ticked with Gary's OK, 2026-12-20) |
| ROM set | `F:\Spike2\roms-F\ehoh_113h.zip` (7,470 MB, all CRCs match); cabinet `Tables\pinmame\roms` (SHA-256 match) | VPMU 1.2.16 `Build-RomSet.ps1` (copy in `F:\Spike2\tools\vpmu-1.2.16-rom-builder`) |
| Manual | `F:\Spike2\builder\elvira\source\Elvira_LE_Pre_web.pdf` (60 pages; same file for Premium/LE/SE) | sternpinball.com/manuals |
| Figures | `F:\Spike2\builder\elvira\manual\pf_switches.png` (+ `_grid`): p17 at 1 px per VPX unit | `scripts/render_figure.py` |
| Device list | `F:\Spike2\builder\vpmu-1.2.16\devices\ehoh_113h.csv` (109 switches, 22 coils, 498 lamps, 5 motors) | `PINMAME_DEVICES` + `vpmu_view` |
| Post-setup NVRAM | `F:\Spike2\builder\elvira\ehoh_113h.after-guided-setup.nv` | Guided Setup through `vpmu_view --press` (English, USA, not free play, 1/1.00 3/2.00) |
| Builds | `F:\Spike2\builder\elvira\build\<rev>`, one new folder per revision | `scripts/Build-Table.ps1` |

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
- **Lights** (replaced 2026-12-21, see "Lamps and LEDs"): every playfield lamp from page 22 (`lights-p22.json`, 156 light parts): inserts, RGB arrows as three
  pure-colour lights, GI strings 171-174, pop lamps 180-182, flashers 183-192/195. `Lights(n)` arrays, driven by
  core.vbs (`UseLamps = 1`) with the game's fades.
- **Receipts:** r9 on SERVER, 260 s, three games: VPMU's switch closures include all 30 switches the spec places
  (`missing:` empty); coils 17 x4 and 18 x2 fired and kicked the balls out; no script errors. Attract mode lights
  the inserts, arrows, flashers and pops (r8 `shots\attract.png`). Placement check: page-22 lamps land on page 17's
  drawn insert outlines (`review\overlay_m2.png`).
- **Left out on purpose (M4/M5):** ramp optos 34, 35, 43, 71 and the cellar backdoor 47 (a flat table would fake
  ramp shots); locks 28/29, 39-41, 54 and the drop target 38 (a flat table would fake locked balls); motor switches
  49-60, 77-79 (VPMU closes them). Target facing and spinner angle are first guesses: Gary's play decides.

## M3 status (2026-12-20)

r16 (`...\build\r16\Elvira's House of Horrors (Stern 2019) Claude M3.vpx`, sha256 `AD795FDF...6F29`) is the cabinet
candidate; r15 is it with the test harness.

- **Sources combined:** the switch figure's vector paths (geometry), Stern's overhead LE photo rectified onto the
  figure (`photo-le-points.json`, `scripts/rectify_photo.py`; which lane is which), the ARROW lamps (they point at
  their shots), the left ramp assembly drawing (p48), the driver figure (p13) and the rulesheet ("3 shots on the left").
- **Layout learned:** the left orbit runs up x 120-190 left of the left ramp chute, under the clear return ramp
  (which runs down the far left to the trunk); the garage lock (post 13, optos 39-41) is in that lane. The right loop
  lane is x 790-850 between the crypt box and the shooter lane, spinner 81 in it; at the top it joins the right orbit
  channel (x 864-937, rollover 83 at 888,346, which M2 had 150 units off).
- **Parts added:** LeftOrbitBlock (ramp-return/trunk area), LeftOrbitRight (left ramp chute's side), RightOrbitInner,
  CryptBox, RightBankBlock (3-bank housing), one-way ShooterGate angled toward the right loop lane.
- **Receipts (SERVER):** r15 300 s: all 30 spec switches closed, 0 script errors; shots: left orbit reaches the top
  right (784,150) past 32; right loop through the spinner (14 spins in r13) out onto the playfield (655,1172); a ball
  sent down the right channel rolls off the gate into the right loop lane and out (556,1392), never into the
  shooter lane; launches pass the gate and go round past 83 and 32. No ball position repeats (no dead spots).
  r11-r14 found and fixed: flat gate holding the ball, kicker-held placements, VPMU boot delay, two dead spots by the 3-bank.
- **Still approximate:** the crypt box's front edge, spinner angle, the top of the left orbit (no house or ramp walls
  yet, M4/M5).

## Flipper shots and ball paths (r20, 2026-12-20)

From a real cradle (left 279,1728; right 589,1728), refire after the drop, two runs each, repeatable:
left 260 ms: left 3-bank (25) then crypt targets (75); left 330 ms: left orbit (32); left 420 ms: house target / crypt
VUK; right 260 ms: right 3-bank (90); right 330 ms: crypt (75, VUK 86); right 420 ms: house target (45). Refires of
40-200 ms are weak (the ball rises only ~100-200 units): evidence for M6 (118-unit bats, default strength). No
STALLs. Pictures: `F:\Spike2\builder\elvira\review\tracks-r20_*.png`; r18/r19 fixed dead spots at 820,200 (orbit
guide tail), 130,1019 (wedge over target 27) and the harness (lessons 17-19).

## M3.1 shot sheet and verdict (2026-12-20)

r32 fired each flipper with the ball 10-90 % down the bat (`flip_contact.py`). Right flipper: 30-40 % house target 45
(12/12); 50 % up the left orbit past 32 (6/6); 60 % the full left orbit, round the top and down past 83 and spinner 81 (5/5);
90 % left 3-bank. Left flipper: 20-40 % house target 46; 50 % crypt target 74; 60 % crypt hole 86; 80 % reaches the spinner
and dies (the right loop is not made from the left flipper: weak bats, M6); 90 % right 3-bank 91. Gary played M3.1 (#40)
with that sheet: "all looked good".

## Names Gary uses

- **Dead head door** = the crypt door (mech 0). Hit it, the door comes down; hit it again, the ball drops to the crypt VUK (86) and is ejected on the right just above the 3-bank (89-91). M5.

## Physics (milestone M6), from the shared craft.md

- Done in build M6.8: VPW materials on every wall and the VPW flipper set (Mass 1.14, strength 3250), see its section.
- The bat was never too short: 20.6 + 118 + 11.8 = 150 units from end to end, against 147 for VPW's 3-inch bat
  (craft.md: base radius + length + end radius). This note used to compare the 118 alone with the 147.

## M4 layout, from Gary (2026-12-20)

Across the top, left to right: **left orbit, left ramp, garage lock, house (centre shot)**. The garage entrance is right of
the left ramp, between it and the house (drop target 38, the 1-bank, blocks it). A ball shot into the garage passes under the
left ramp to the lock (popup post 13, optos 39-41 beside the left orbit lane) and, when released, comes out down the left
orbit. The left ramp: chute up to the steel U-turn at the top left, then the clear return down the far left past the trunk
to the **left inlane** (when the trunk isn't taking the ball). Gary's words: "when you hit the garage lock, it locks, and
then it comes out of the left orbit. So I think it goes under the ramp, the left ramp, and then out the left orbit."

## Coverage: every manual parts page mapped to a milestone (2026-12-20)

| Manual section (page) | Milestone |
|:--|:--|
| 5.1 rubber parts, locations and sizes (38) | M3.2 |
| 5.3 / 5.4 playfield assemblies top / bottom (39, 40) | M3.2 (rails, guides, posts); the rest by item below |
| 5.8 shooter, 5.9 auto launch, 5.10 trough (43-44) | M1 (done) |
| 5.11 slingshot, 5.12 / 5.13 flippers, 5.14 pop bumpers (44-46) | M1 geometry (done); M6 physics |
| 5.15 VUK (47) | M5 (crypt and cellar VUKs; flat holes since M2) |
| 5.16 up-down post (47) | M5 (garage lock post, coil 13) |
| 5.17 right ramp (48) | M4 |
| 5.18 left ramp, 5.19 left plastic ramp, 5.21 left plastic ramp end (48-49) | M4 |
| 5.22 ball guide 24, 5.23 ramp lift (50) | M4 / M5 (house ramp lift is a motor mech) |
| 5.24-5.28 house, roofs, house motor (51-53) | M5 (motor toys: diverter, ramp, turret); M7 (house model) |
| 5.29 For Sale sign (54) | M7 |
| 5.30 house ramp (54) | M4 |
| 5.31-5.34 crypt, crypt mech, scoop, motor (55-56) | M5 |
| 5.35 skull (56) | M7 |
| 5.20, 5.27 (not in the section headings found) | to check: probably on the pages above |
| 5.5-5.7 backbox, speaker panel, cabinet; 5.36 back panel | not part of the table (the cabinet's own) |
| Trunk (no assembly heading found) | M5 (lid coil 10, eject 11, lock switches 28/29) |

## M3.2 progress (2026-12-20)

- Posts: `scripts/find_circles.py` on p17 -> `manual\circles-p17.json` (113 circle groups; posts are the ~9 VPU circles, 24
  candidates; inserts 14-25 VPU).
- Rubber locations: p38 (a 491 px raster) registered onto p17 by `scripts/register_figure.py` (3.925 VPU per point,
  offset -170,-578; correlation 0.103 vs 0.076 runner-up; overlay checked: flippers and slings coincide). Its leader lines
  are vectors: 14 targets so far in `manual\rubbers-p38.json` (ids 1, 2, 3, 4, 6). Still to do: axis-aligned leaders
  (dropped by the box-edge filter), snapping each target to its p17 post, sizes from the p38 table (1 = 3/16" x9,
  2 = 3/4" x2, 3 = 1", 4 = 1-1/4", 5 = 2-1/2" x2, 6 = 7/16" OD sleeve x7, 12 flipper rubbers, 11 plunger tip).


M3.2 result (r33, 2026-12-20): 20 posts, 4 bands, 3 top-lane guides in the spec (`manual\m32-rubbers.json`,
`manual\m32-guides.json`; sling bands are the sling walls; 21 bare screws/standoffs left out). The right orbit band
stopped every right loop (lessons.md 23); fixed in M4.1. Not installed on its own: it ships inside M4.1.

## M4.1 status (2026-12-20): left ramp, installed as #41

- Left ramp from `manual\m4-left-ramp.json` (p17 plan, heights estimated +-25): flap, chute (8 -> 150), steel U-turn,
  clear return (146 -> 135), end piece dropping into the left inlane. Optos 34 (chute) and 35 (return) sit on the ramp.
- **The left orbit moved** (lessons.md 26): it runs up x 18-130, under the clear return, where its arrow insert points.
  M3's `LeftOrbitBlock` was the return's flange lines; it is now `TrunkBlock` (trunk only). Switch 32 at 68,320 is a guess.
- Photo re-registered (v2, 24 playfield-level points, within 5.8 VPU): `review\photo\le.png`.
- r36 (2 copies, 510 s each, real time): **63/63 shot checks pass**, 0 hops (14 ramp rides filtered), no stalls in shots.
  Left ramp 9/9 (34, 35, then inlane 2). Left orbit 9/9 and comes round the top and down past 83 and the spinner.
  Right loop 9/9 all the way round (81, 83, down past 32).

### Shot sheet for Gary (M4.1, #41)

Measured in r36. "% down the bat" = how far from the pivot (0%) to the tip (100%) the ball is when you flip.

| Shot | Flipper | Where on the bat | Expected | r36 |
|:--|:--|:--|:--|:--|
| Left ramp | Right | 60% (just past the middle) | Up the film strip, round the top, down the clear rail into the left inlane | 5/6 |
| Crypt (dead head door) | Left | 60% | Into the crypt | 5/6 |
| Left orbit | none yet | - | The right flipper no longer reaches it now the lane moved left; M6 (real bat size) | - |
| Right loop | Left | 80% | Spinner (3 of 4 got there; the full loop needs M6's stronger bats) | 3/4 |
| Pops | Right | 80% | Up into the pop bumpers (switches 65-67) | 3/5 |
| Trunk targets | Right | 90% | The left target bank (switch 25) | 4/5 |

Things to watch: does the ramp feel too steep or too slow (heights are estimates)? Does the ball drop cleanly into the
left inlane off the ramp end? Anywhere the ball stops?

### Questions for Gary (M4.1)

1. Left orbit: does it start just left of the ramp entrance and run up the far left, under the clear ramp return?
2. Where is the left orbit switch (32): near the top under the ramp's U-turn, or lower?
3. Heights above the wood, if you can measure: the ramp's top U-turn, the clear return beside the trunk, the end cup.
4. Off the ramp end, does the ball always land in the left inlane, or can it bounce into the outlane?
5. Top right: is there a one-way gate between the top lanes and the right loop?
6. Is there a metal guide left of top lane 63, or is that the house's base?
7. Right flipper about 50% down the bat: in r36 that ball goes up under the left ramp (where the garage lane will be) and
   comes back with no switch. On the real game, does that shot go into the garage?
## M4 status (2026-12-20): all three ramps, installed as #42 (Gary: play this one, not #41)

- Right ramp from `manual\m4-right-ramp.json`: steel plate left of the crypt, chute, U-turn over the pops, clear return
  above the shooter lane, end cup into the right inlane; exit opto 71. U-turn lowered 150 -> 125 (r41: half the shots
  stalled at its top; the height was an estimate). Rollover 83 moved to its slot at 896,274 (888,346 is a flasher dome).
- House stairs from `manual\m4-house-ramp.json`: lip down (normal position), opto 43 at the top, then an invisible back
  stop so the ball rolls back (diverter, lock and stair lift are M5). House base walls either side.
- Crypt: the hole moved from 610,795 (straight below the right ramp entrance; 7 of 9 right ramp shots fell in) to the crypt
  face, 740,718; the crypt box was cut back to the crypt so the alley in front is open.
- Ramp entrance plates got invisible side walls (a side-on ball jumped 36 off the bare edge); optos span their ramp's width.
- r44 (2 copies, 690 s each, real time): 79/81 checks pass. Left ramp 9/9, right ramp 9/9, house 9/9, left orbit 8/9,
  right loop 8/9 (both misses are the harness: one run never started, one spinner count missed). 0 hops.

### Shot sheet for Gary (M4, #42)

"% down the bat" = from the pivot (0%) to the tip (100%) when you flip. Measured in r44.

| Shot | Flipper | Where on the bat | Expected | r44 |
|:--|:--|:--|:--|:--|
| Left ramp | Right | 60-65% | Up the film strip, round, down the clear rail into the left inlane | 12/12 |
| Left orbit | Right | 75% | Up the far left, round the top, down the right past 83 and the spinner | 6/6 |
| Crypt | Left | 75% | Into the crypt | 4/6 |
| Spinner / right loop | Left | 80% | Through the spinner (the full loop needs M6's real bat strength) | 2/6 |
| House stairs | none yet | - | Up between the gargoyles and back down; only straight-up test shots make it | - |
| Right ramp | none yet | - | The left flipper's line to it is blocked by target 74 (see question 9); straight-up test shots make it 9/9 | - |

### Questions for Gary (M4; replaces the M4.1 list)

1. Left orbit: does it start just left of the ramp entrance and run up the far left, under the clear ramp return?
2. Where is the left orbit switch (32)? I put it low in the lane (68,320).
3. Ramp heights above the wood, if you can measure: left ramp top U-turn, its clear return by the trunk, the right ramp's U
   over the pops, its return by the 3-bank.
4. Off each ramp end, does the ball always land in the inlane?
5. Top right: is there a one-way gate between the top lanes and the right loop?
6. Is there a metal guide left of top lane 63, or is that the house's base?
7. Right flipper about 50%: the ball goes up under the left ramp where the garage lane will be. On the real game is that
   the garage shot?
8. House: is the stair lip normally down? Where is the cellar hole: under the front of the stairs, or behind the house?
   With the lip down, what happens to a ball at the top of the stairs?
9. Crypt targets 74 and 75: where are they exactly? My guesses (545,800 and 680,840) sit across the paths to the right
   ramp and into the crypt alley, so the left flipper can't make the right ramp. Are they on the gargoyles, or at the
   crypt face?
10. Does the right ramp's U pass right over the bottom pop bumper?
## M5.2 status (2026-12-21): crypt and garage, installed as #43

- Crypt (`manual\m5-crypt.json`): gargoyle brackets; targets 74/75 moved onto their fronts (M2 placed them by the p17
  labels, which sit below the parts); opto 76 across the crypt mouth. The right bracket is clipped at x 790 (its p17
  outline stopped every right loop, r46). Not built yet: the crypt scoop/skull mech (motor, optos 77-79).
- Garage (`manual\m5-garage-trunk.json`): drop target 38 in the passage right of the left ramp entrance (reset coil 14),
  lock lane under the left ramp (optos 39-41, three balls), up-down post (coil 13) at the lock's exit into the left orbit.
  The ROM pulses coil 13 for ~50 ms; the post stays down 400 ms so a resting ball can roll out (r47-r48).
- Generator: `droptarget` parts, and spec `mechs` (a post a coil drops, a drop-target reset).
- r51 (2 copies, 810 s each, real time): 86/90 checks pass. All five main shots 9/9 (left orbit, right loop, left ramp,
  house, right ramp); crypt 9/9 into the hole (one opto 76 miss); garage: the first shot drops 38, then balls lock (39-41)
  and later shots find the lock full. The 3 left-inlane misses were the harness (a ball taken off a ramp kept its height;
  fixed in r53).

### Shot sheet for Gary (M5.2, #43)

| Shot | Flipper | Where on the bat | Expected | r51 |
|:--|:--|:--|:--|:--|
| Left ramp | Right | 60-65% | Up, round, down the clear rail into the left inlane | 11/11 |
| Left orbit | Right | 75% | Up the far left, round the top, down the right | 6/6 |
| Crypt | Left | 70% | Into the crypt mouth (opto 76, then the crypt) | 3/8 |
| Crypt target 74 | Left | 55-65% | The left gargoyle's target | 18/21 |
| Crypt target 75 | Left | 75% | The right gargoyle's target | 6/6 |
| Garage | none yet | - | Just right of the left ramp entrance: drop target 38 falls, the ball goes into the lock | test shot 2/9 (see above) |

### Questions for Gary (M5.2; adds to the M4 list)

11. Garage: is the drop target just right of the left ramp entrance? When the post drops, do locked balls come out into
    the left orbit, one at a time or all together?
12. Crypt: after a ball goes in, where does it come out? (The manual puts the crypt VUK, coil 17 / switch 86, in a hole
    by the right 3-bank at about 828,1061, fed from the crypt.) What does the skull do when the crypt is closed?
13. Right ramp from the left flipper: in my tests the left flipper's line to it is blocked by target 74. On the real game,
    which flipper makes the right ramp?
14. The trunk (left side): when its lid opens, does a ramp ball drop into it, and where does an ejected ball go?

### Gary's answers (2026-12-21)

Numbers are the M4 and M5.2 question lists above. No answer is recorded for 1, 2, 3, 6 and 10. 9 (where 74 and 75 are) was
settled from p38 and the LE photo after M6.8.

- **Crypt exit (12):** the ball comes out of a turret that sits above the right standup bank and shoots it out. Nothing
  feeds it above the playfield, so it is fed from under the playfield. Read the path from the manual's drawings.
- **Trunk (14):** a left ramp shot sometimes opens the trunk and it swallows the ball as a lock. Where it comes out
  depends on the game (virtual locks, where other balls are). Read the exit from the manual; let the ROM drive it.
- **House (8):** the stairs' ramp is down at game start. Shooting it, the ball either falls back out of the house or is
  kicked out the left orbit (like a garage lock). In some modes the ramp goes up and the ball goes under it into the
  house; it comes out the middle (drops down) or out the left side. A ball can also drop into the house from behind
  (a skill shot).
- **Garage lock (11):** leave the post timing to the ROM's coils and the physics; there must be room for the balls.
  At multiball the balls come out the left orbit.
- **Right ramp (13):** usually the left flipper; the right flipper makes it about 1 time in 10.
- **Ramp exits (4):** always the inlane.
- **Garage shot (7):** usually the right flipper; the left flipper is a tighter shot.
- **Top right (5):** a one-way gate should be there (check the parts list). A full plunge stays in the top lanes: it
  does not go behind the house and out the left orbit. Something stops right-to-left travel at the top, and maybe
  something makes the ball go through the top lanes. Read it from the manual.
- **Plunge strength (5):** soft drops back through the spinner, medium into the top lanes, harder drops behind the
  house (a skill shot), full goes all the way round and out the left orbit. There is a gate for left-to-right travel.
- **Turret:** a gun above the right 3-bank, swung back and forth by its motor (follow the ROM's motor, mech 3). It
  shoots the crypt ball across at the left 3-bank (25-27); its swing covers those three targets and a little either
  side, never off the playfield.
- **Crypt door closed:** the ball bounces off the door, and the hit counts (the ROM opens the door after 1, then 2, ...
  hits). The door follows the ROM's crypt motor (mech 0).
- **House stairs lifted:** the lip rises about one ball high, so a ball goes under.
- **Trunk lid:** the top end (toward the back of the table) lifts.
## M6 status (2026-12-21): the mechs the ROM drives, installed as #44

How each one works came from the running ROM (`F:\Spike2\builder\elvira\manual\m6-rom-probe.md`: headless VPMU with a
small ball model) and the manual's drawings (`m6-mechs-notes.md`), not from guesses.
- **Held coils:** Spike 2 fires a coil at full power, then holds it at 16/255. The table now treats any level above 0 as
  on (`SolOnAboveZero`), so the trunk lid, garage post (1.567 s) and house lock read as the ROM holds them. The 400 ms post
  workaround is gone.
- **Crypt:** the door follows the crypt motor (mech 0): closed at 500 and 1000, open at 0. A ball past the open door
  goes under the playfield to the crypt kicker under the hood by the right 3-bank (828,1064), and coil 17 fires it west
  at the left 3-bank. The manual lists no motor that turns that kicker.
- **Trunk:** coil 10 held = lid open; a left-ramp ball then drops in (28, then 29); coil 11 ejects onto the return.
- **House:** the diverter (mech 1) rests UP: a ball at the top of the stairs locks (54); coil 15 lets it out to the left
  orbit. The stairs lift (mech 2) when the ROM wants the cellar; a ball under them drops in (44, 48) and coil 18 kicks it
  back out under the stairs.
- **Manual plunger** (VPX plunger, speed_fire 150): 250 ms pull goes up the right loop and back through the spinner,
  450-600 ms goes over the top lanes and round to the left orbit. The control gate (coil 19, fired by the ROM for 3 s
  after every manual plunge) is not built: the top-lane and behind-the-house skill shots need it.
- r59 (2 copies, 900 s, real time): 46/49 checks pass. Trunk end to end 30/30 (targets 18/18, ramp into the trunk).
  The misses: crypt opto once, left inlane roll twice (blamed on the harness then; it was a real invisible wall at the
  top of the inlane, lesson 35, removed in M6.5).

### Shot sheet for Gary (M6, #44)

| Shot | How | Expected |
|:--|:--|:--|
| Plunge | Pull the real plunger: soft, then full | Soft drops back through the spinner; full goes all the way round to the left orbit |
| Crypt | Left flipper ~70% | The door blocks the first hits (each counts), then opens; a ball inside is fired from the right 3-bank hood at the left targets |
| Trunk | Hit 25, 26, 27, then the left ramp (right flipper 60-65%) | The ball drops into the trunk; after 2, multiball |
| House | Up the stairs (right flipper ~20%) | The ball locks in the house, then comes out the left orbit |

### Open after M6
- Control gate (coil 19) and back door (opto 47) behind the house: built in M6.1.
- The one-way gate at the right orbit top (p17 pivot 867,55): still not in M6.8. rules.md D1 gives its direction: a ball
  coming from the left is stopped there and drops into the top lanes.
- Parts coverage (`parts-coverage.md`): rubbers and sleeves still missing, back-panel parts (5.36).

## M6.1 and M6.2 (2026-12-21): control gate, back door, pop sizes; #45 and #46

- **M6.1 (#45):** control gate (coil 19) above the house, one-way, angled like the p17 flap; the ROM opens it right after a launch. Closed: plunges drop into the top lanes; open: the ball goes round to the left orbit or drops behind the house through the cellar back door (opto 47, slow balls only). r62 42/48. #45 was copied while Gary played and never load-checked; #46 replaces it.
- **M6.2 (#46):** Gary on #44: balls in the pops never came down. Every bumper had VPX's default radius 45 (cap 90); the manual's caps are r ~57 and VPX draws the cap at 2 x radius, so radius 28.5, at the drawn centres. The left/right-to-bottom gaps went from 32-36 to one ball width. r64 44/50 (misses: the hand-placed back-door test ball, one inlane roll); balls leave the pops downward twice as often as in r62. Load check pass.
- Found on the way: JoyToKey (all Gary's button mappings) had been stopped by Windows since 2026-12-18 (a 72 h task limit); fixed (lessons 41).

## M6.5 (2026-12-21): the pockets fixed, installed as #47

- Gary on #46: balls still never left the pops, and a plunge got stuck behind the house. Both were in my own test data (lessons 42, 43).
- The bottom pop was 106 units too high since M2 (I had taken the centre of an arc that was not the pop); it now sits at its real place, from p38 and the photo. Pops use the VPW standard strength.
- Upper-left and upper-right zones were re-derived as one set each from the manual: no basin behind the garage, no crypt-top V, a one-way pocket gate. The back door is at the low corner behind the house and catches balls at rest.
- Test harness: it now waits for every ball to come back (NOT BACK), a TRAPPED check, a dwell grid (a ball left alone 20 s), a caption window over running tests, a blank-screenshot warning.
- r71 installed; tested as r70: 3 of 292 test balls did not come back (r68: 24). r73 still found traps in front of the house; M6.8 rebuilt that zone. Load check pass.

## M6.7 (2026-12-21): geometry check, installed as #48

- **Gary's findings on #47:** the crypt ball never comes out; a full plunge or the action button ends in the house; the garage stops at an invisible wall at the drop target. It feels "generally ok but a little stiff".
- Crypt: the kicker sat inside a wall, in a hood narrower than a ball. It is out of the 3-bank block now, under a ball-sized hood.
- The open control gate no longer deflects a full plunge (a coil-held gate does not collide while it is open). House targets 45/46 moved off the stairs. The space under the left ramp entrance is closed. The crypt top is one outline.
- New: `check_geometry` runs on every build and stops it if a ball does not fit at a kicker, or a target reaches into a low ramp (lesson 44). Lock exits are followed (EXIT BLOCKED), game launches are followed (skill-shot gate path), plunge tests state what they expect, and whole-run test logs survive VPX's 5 MB log rollover.
- r75 installed; tested as r73: crypt 10 in, coil 17 fired for 9 (this was counted as "kicked out"; the ball in fact rolled back in, lesson 64); the build passes the geometry check. Load check pass.
- Still wrong in #48 (Gary's findings above): the garage wall, the plunge feel, the stiffness. M6.8 answers them.

## M6.8 (2026-12-21): VPW physics, smooth orbit walls, the crypt ball comes out; installed as #49

r89 is the installed build (2026-12-21 5:17 PM, sha256 `677EDF07...1657`); r88 is the same table with the test harness. Load
check pass: ROM running, 0 script errors. Neither build has a pre-install suite report: both were built before
`build-info.json` existed.

**Result (r88 `full1`, 3 cabinet copies, VPW physics on): 55 checks pass, 6 fail, all 6 on the two orbits.**

| Shot | r88 | What the ball did |
|:--|:--|:--|
| Left orbit (placed ball) | 0/3 | Expected 32, 83, 81. It lost its speed at the top (591,90, 368,130 and 603,78). Two balls ended in the pops, one in the back door. By rules.md D1 the pops are where a normal left orbit belongs, so the expectation is wrong as well as the walls |
| Right orbit round, gate held open | 0/3 | Expected 81, 83, 32. Every ball did 81, 83, then fell into the back door (48) |
| Right loop (81, 83), both ramps, house (43), crypt opto (76), garage | 3/3 each | Garage: into the lock (39-41) every time |
| Trunk targets 25, 26, 27, trunk ramp (34), back door | 3/3 each | |
| Inlanes, rolling and fast, both sides | 3/3 each | |
| Plunges, gate open | 7/7 | 375 ms: back door 3/3. 450 and 600 ms: left orbit 32, 2/2 each |
| Launches by the game | 3/3 | 22, 83, 32 |

A rerun of `plot_tracks.py` on those logs prints 9 FAIL lines. The other 3 are NOT BACK at 25 s, before the first test ball
was placed at 29 s: a false alarm in that harness, fixed in `31a210108`.

What changed since M6.7:
- **The crypt ball comes out.** 4 of 4 kicks in r88cr, 0 before; in r88 `full1` 8 balls went in and 8 came out. The kick had
  always worked: the ball hit target 91 in the kicker's mouth. The right-bank targets and a missing sleeve post are at
  their drawn places, and the kicker sits 60 high to clear them. The entry trigger is wider (radius 22) and also catches a
  ball at rest there. Lesson 64.
- **VPW physics, on by default** (`"physics": "vpw"`). F12 has a **VPW physics** switch, Off / On, to compare.
- **Stiffness:** every wall except the slings had no physics material, so VPX used its default: no elasticity, no
  friction, no scatter. Every wall hit was a dead stop. Walls now have VPW values (`zCol_Metal` for metal, `zCol_Plastics`
  otherwise). Lesson 45.
- **Orbit walls:** the top-right arc, top-left arc, shooter-lane wall, shooter gate and trunk top are gradual curves (13
  degrees or less a segment). Shots with `smooth: true` fail if a step loses 40% of the speed ("hard bounce"). Lesson 46.
- **Plunges:** the control gate's bracket no longer stands in the lane (lesson 57), the house corner behind it is lower,
  and `speed_fire` went from 150 to 240. Before, every full plunge fell into the back door.
- **Garage:** the invisible wall at the drop target follows the drawn plate edge, so shots reach the lock. Lesson 53.
- Test harness: a shooter-lane shim so a relaunched ball rests over the plunger tip, log times past 999 s (lesson 47), and
  script errors in a run's log now fail the test (lessons 54, 58).

Known bad in #49: both orbits, as above. Also open from rules.md section 4: no pull reaches the top lanes with the gate open
(D4), the crypt is tested only from the left flipper (D8), the trunk takes no ball from the playfield (D10).

### What to try (#49)

| Shot | How | Expected |
|:--|:--|:--|
| Crypt | Left flipper | The ball kicks out by the right 3-bank |
| Full plunge | Pull all the way | Round behind the house and out the left orbit |
| Medium plunge | A softer pull | Behind the house into the back door |
| Feel | F12, VPW physics On, then Off | Less stiff with On |

## M6.9 (2026-12-21): both orbits, the garage lane and the plunges; installed as #50

- **Where the walls come from now:** the manual's rubber figure (p38), which is drawn without the ramps. Many lines of the switch figure (p17) that M6.5 to M6.8 built as walls are ramp flanges or the raised stair landing (lesson 68).
- **Right orbit:** the lane, spinner 81, the crypt side and the top right arc are redrawn, so a ball goes round without a hit. The shooter lane opens into it through a one-way flap (`flaps` in the spec): a launched ball pushes past, an orbit ball rolls along it.
- **Left orbit:** the outer wall runs down behind the house as one curve, the divider has a round end, and the false corner behind the house is gone. Rollover 32 sits in its drawn slot at the top of the bend.
- **One-way gate at the top right** (`TopRightGate`, p38 and p17): balls moving left pass, a ball from the left orbit is stopped. So a left orbit goes 32, then a top lane (63 or 64), then the pops, as in the manual and on video (rules.md D1; Gary: "you go with manual and video").
- **Garage:** the steel loop round its top (`GarageLoop`) and the wedge beside the lock (`GarageLockRight`) turn a garage shot left and down into the lock.
  - Drop target 38 moved to its slot in the LE photo (279,336), at the back of the mouth. The mouth's right side (`HouseLeftWing`) and the lane's right side follow p38's straight lines. The old corner at 270,389 was the edge of a clear plastic, and it threw real shots back out.
  - Lock floor, post and optos 39-41 moved so that each resting ball closes its own opto.
  - The game drops the post once per ball. It raises the post 10-70 ms after the topmost closed opto opens, so each drop lets one ball out. The first drop comes about 8 s after the third lock, the next ones 2.6 s apart.
  - Proof, real right-flipper shots at 61 % down the bat: target down, three locked, three out by the left lane within 5.8-6.1 s, in each of three games (r112gv, r113gy, r114gz). The best aim is 60.5-61 %; the drawn mouth of M6.10 has its best aim at 59.5-60 % (see "M6.10: left ramp entrance").
- **Top lanes:** the five lane rubbers have their drawn size, and the dividers stop at them, so a ball meets rubber there.
- **Plunges:** plunger `speed_fire` 180 (was 240). By how far the ball goes back with the plunger (full is about 67): up to 50 it falls back through the spinner, 50.5-52 a top lane, 53-55 the back door, 57 and more round to the left orbit (r90te on the cabinet). At 240 no pull reached the top lanes. The setting also scales the cabinet's real plunger, whose feel only Gary can judge.
- **Test harness:** real flipper shots are checked for getting in, going round and hits on the way (`flipper_shots.checks`); placed balls carry spin; plunges pull to a depth (lessons 69, 70).

### House and trunk (M6.9, from rules.md D2, D3, D7, D10, D11)

- **Stairs:** their line comes from the drawn rails (p17, p38) and leans left at the top. The old line was the house roof's.
- **Landing and diverter:** the stairs end on a raised steel landing (p38), 75 high (95 since M6.10, see "house stairs at their measured height"); orbit balls pass under it. Diverter DOWN: a curved blade turns the ball left, it drops off the landing's left edge into the left orbit, over 32, and comes down to the left flipper. Diverter UP: the ball runs on through the back panel into the lock (54).
- **Released ball (coil 15):** the lock ramp (5.36 item 26) runs right behind the back panel and ends at x ~590. The ball comes out there, rolls off the closed control gate into top lane 63 and the pops. Videos: 16 of 16 held balls on four machines go right, over 63 and into the pops, as a slow roll (about 0.6 s to 63). A ball the house does not hold goes left (3 of 3), which is the diverter DOWN path. Gary said to go with the video. Direction and speed are the lock's `kick_angle` and `kick_force` in the spec.
- **Trunk mouth:** at floor level the trunk's back end is open to the playfield, between the end of the left orbit's wall and the sleeve post by target 27 (p38; Stern photos da023d5c, 89847500, b03fc639). A lucky ball that rolls in and stays locks there with the lid shut.
- **Trunk eject (coil 11):** out of that mouth, up and right along the drawn slot, toward the pops. The designers say the same on the reveal stream (R4, 22:13), and 5 of 5 balls on video do it: 47-48 degrees right of straight up, 30-40 units per 10 ms. Far end on video: into the pops, off the part right of the stairs' front, or back down the middle.
- **Estimates:** landing 75 high, roof 140. Both were too low; M6.10 has them measured (95 and 152).
- **Bottom of the left orbit:** the wall now ends on the drawn edge of the guide (p38), and the trunk's sleeve post is a round rubber post. Every ball that comes down the lane reaches the left flipper (x 307-324 at y 1690 in the r108hs games).
- **Trunk eject spread:** 43 degrees plus or minus 3, speed 40 plus or minus 3 (spec `kick_angle_spread`, `kick_force_spread`), because the two balls on video ran 20-25 units apart. Set both to 0 for the same path every time.
- **How long the house holds the ball:** until the haunt's intro ends, 11.6 to 28.7 s (r111hs, r125m69). Pressing both flippers skips the intro, and coil 15 fires 0.10-0.17 s later (r110hs, 3 of 3).
- **Proof on the final build r125m69 (real flipper strokes, cabinet, VPW physics on, no script errors):**
  - Lit house, R 50 %: 43, 54, held 11.6-24.9 s, coil 15, 63, pops in 6 of 6 games (house-final2, house-final3). A seventh shot also locked, but the test closed the table before the house let it go.
  - Trunk lock, R 69 % with 25-27 closed first: 34, 35, then 28 or 29 in 10 of 10. Both balls kicked out in 5 of 5 games, all up and right; 3 of the 10 went on into the pops, 7 came back off the post at 577,515 (trunk-final2).
  - The suite's own shots: every ball that reached the stairs went the right way, 11 lit and 40 not lit. In 5 of 6 copies the ROM lit the house a second time in the same game, and that ball was held and let go right too.
- **Proof with the video-matched kicks:**
  - Lit house by real flipper shots (R 50 % down the bat, one game each): 43, 54, held, coil 15, 63, pops: 5 of 5 (r111hs lit2).
  - Trunk, two balls a game, placed at the mouth with the lid shut: 28, 29, then coil 11 twice, 1.15 s apart. All 6 balls in three games went up and right: 1 into the pops, 1 left along the house front, 4 back off the post at 577,515 (r111hs tk3).
  - Trunk by real flipper shots (targets 25-27 closed first, then the left ramp at 69 and 69.5 % down the right bat): two balls locked and both kicked out in 4 of 4 games (r112hs tkf1). One of the 8 lock shots was too weak; the spare shot locked that ball. The lid stays open about 8-9 s after the targets.
  - Left orbit by real flipper shots with the trunk guide in: 75 % 3 of 3 and 76 % 3 of 3 go 32, 64 (r110hs fl1).
- **Proof of the walls (r108hs, three separate games):**
  - Lit house: 43, 54, coil 15, then 63 and the pops: 3 of 3.
  - Unlit house: 43, 32: 6 of 6 placed at flipper speed, and 4 of 4 real flipper shots that reached the stairs (50 % down the bat, either flipper). One more left-flipper shot hit gargoyle target 46; one right-flipper try was skipped by the harness.
  - Weak shot: back down the stairs 3 of 3.
  - Lucky trunk balls with the lid shut: 28, then 29: 3 of 3. Coil 11 then fired once per ball; the first ball went straight into the pops 3 of 3.
  - Next to it, on r107hs: left ramp 2 of 2, back door 2 of 2, garage 2 of 2, lit trunk by the left ramp 1 of 1.
  - Left orbit past the new wall end: 7 of 7 real right-flipper shots (74-78 %) go 32, 64 and into the pops.
  - Stairs lifted by the ROM (48 closed first): 4 of 4 balls roll under them into the cellar hole and come back out on coil 18.

## Lamps and LEDs (2026-12-21), in M6.9 (#50)

Every playfield lamp is placed, coloured and lit by the ROM: 120 lamp numbers. `lights-p22.json` holds the data.

- **Places:** inserts sit on their outlines as p17 draws them, at the drawn size. The seven arrows, DIRECTOR'S CUT and the lower 99 have their real shape. The p22 labels used before are up to 24 units off. Only the first 99 is still on its label (no outline drawn).
- **Colours:** read by eye from the LE photo, ring and centre apart (SHOOT AGAIN: red ring, orange face). An unlit insert shows its plastic.
- **Lamps that change colour:** nine RGB LEDs (seven arrows, two floods) have three lamp numbers each. Each is one light, and the script mixes its colour from the three levels the ROM sends. Red + green gives yellow (picture `62-63`); all three give white.
- **House windows 138-148:** each lamp stands in the middle of its window on the house model since M7 L4, and the window itself glows with it (they stood 35 to 126 too low before). 141 / 142 are the LOCKED 1 / 2 panels (the manual calls them Lock 1 / Lock 2). Boards by side come from the manual's part numbers. **Approx:** which window within a board is which number has no source; 146 (round window) and 147 are guesses.
- **What fires 183 and 187** (both are LED channels; this ROM has no flasher coils). The events measured one at a time in the headless probe:

  | Lamp | ROM event | In the test |
  |:--|:--|:--|
  | 183 pop bumper flash | a **skill shot**: a top lane (63 or 64) as the first lane after a plunge; about 16 strobes of 67 ms. 90 pop hits in the probe never lit it. A real plunge does it too: 5 of 5 (r125sk to r125sk3, `skill d51`), 83, lane 64, the flash 0.07-0.12 s later | the last copy plunges its first served ball and drops it through 63; `-Scenario 'skill d51 x4','flip:L:50 x3 newgame','lamps 183'` leaves the ball to the plunger |
  | 187 trunk flash | the **trunk lid opens** (targets 25-27 complete, coil 10), and again on a trunk lock; strobes of 33 ms | targets 25-27 and the ramp stay on one copy, in order |

  Both also flash in the lock light shows: about 1 s after a ball reaches the cellar, and as a garage ball locks (r91lp, r92lp logs).
  The probe is `F:\Spike2\builder\elvira\manual\m6-rom-probe\harness\lamp_probe.py` (`lp1.log`, `lp2.log`).
- **Not placed:** 175 (backpanel GI), 193 (Moon), 194 (Skill Shot): on the back panel, which is not built. 220-288: speaker lights in the backbox. 1-5 drive motors.
- **Receipts:** r92lp on SERVER, 2026-12-21, two full 420 s copies (a third was closed from inside VPX 10 s in, not by the test): 156 of 156 light parts lit by the ROM (120 of 120 lamp numbers), 0 out of place or wrong colour, no script errors. The same on the cabinet with r91lp (2 copies, 300 s). Pictures: `F:\Spike2\builder\elvira\review\lamps\r92lp_lamps_review.png` and `r92lp_all_lamps_on.png` beside it.
- **The short lamp test** (one copy, 68 s, merged harness, r97lp): `Play-Test.ps1 -Title ehoh -Rev r97lp -Copies 1 -Tag l1 -Scenario 'shot:trunk ramp x3 after 25 26 27 wait 4','skill x3','lamps 183 187'`. Exit 0: 183 flashed 0.37 s and 0.25 s after switch 63 on both skill shots, 187 within 0.02 s of all three trunk openings (coil 10), 156 of 156 parts lit, no script errors.
- **Shots that failed in that run,** none of them lamp work (light parts have no colliders in play): left orbit (hard bounce at 591,90) and right orbit round (ends at 418,388) fail the same way in r88's full test. The first left ramp shot stops at the ramp's crest (130,80) and rolls back. Crypt exit blocked at 824,1067, also seen in r90oa and r90ob.

## VPW physics measured (2026-12-21): on against off, full report in `physics-report.md`

Test build r97pp, 3 cabinet copies a side, F12 "VPW physics" forced on, then off (one tap item rerun in r106pp). Every check
passes, no script errors in any run.

- **Rubbers follow VPW's curve.** Posts at speed 4 / 16 / 30: 0.996 / 0.886 / 0.796 on, 0.930 / 0.837 / 0.778 off. Every post and
  sleeve hit called the dampener (60 of 60 on, 0 of 60 off).
- **Standups were dead** (0.3 with falloff 0.5, the template's values). They now have VPW's 0.625 / 0 and measure 0.622-0.625.
  The drop target has 0.625 / 0.05 (set, not measured). Metal 0.40, plastic 0.42. These don't depend on the switch.
- **Shots leave 2 to 7 degrees straighter** from the middle of the bat (30-55 %) with VPW on; the tip (80-90 %) is the same. The bat
  takes 27 ms to its end angle on both sides.
- **Live catch:** 10 of 10 balls landing in the first 8 ms were stopped on, 2 of 10 off.
- **Cradle:** VPW on bounces a slow ball more (3.7-4.0 against 1.0-2.0 bounces), because its flipper curve gives slow bounces
  back at 0.99. The plan expected the opposite.
- **Tap pass** (ball reaches the other bat): 18 of 54 on, 26 of 56 off. On, 70 ms works 6 of 6 and 60 ms never; off, 60 ms works
  6 of 6 (r117in, 5 a side: on 70 ms 10 of 10, off 60 ms 8 of 10). A feel question for Gary; `table.coil_rampup` 1 or 2 is the slower coil to compare (not played yet).
- **Key to coil through the ROM:** 4 to 7 ms on average, 43 ms at worst.
- **Inlane ball onto a held bat:** it goes over the tip to the other bat, on the real game too. Speeds are units per 10 ms.
  - Real machines (two, overhead video, sources 188 and 189): 6 of 6 balls that came down the inlane onto a held bat went over it, 3 off
    a ramp, 2 slow, 1 fast. They took 0.38-0.47 s from the switch to the bat and arrived at 0.25-0.34 m/s; ours take 0.48 s and arrive
    at 0.34 m/s.
  - Ours (r120in, other bat down): a slow ball crosses 6 of 6 and a right-ramp ball 3 of 3, but a **left-ramp ball falls between the
    bats**, 3 of 3. "Into the drain, 12 of 12" (r97pp) was the test stopping 35 units below the pivots; it didn't see where the ball went.
  - **The raised bat is too steep.** Ours is 20 degrees above the pivot line (end angle 70). The video gives 14.2-17.2, and a stroke of
    48-51 degrees, error about 2. An end angle of 73 fits both. At 71, 72, 73, 74 and 76 the left-ramp ball crosses every time (11 of 11).
    Decided for M7, not M6.9: it moves every flipper shot. The step is below.
  - A ball stays on the held bat only if it arrives at 3.3 or less (8 of 8); at 3.7 or more it goes over (6 of 6). A slow ball from the
    top of the inlane arrives at 6.3, off a ramp 5.4 (left) and 7.0-7.5 (right). Less bat bounce (down to 0.10) doesn't hold it.
  - The 10.8 physics profile does the same, and so does 10.9 with frictionless lane guides (slow ball, VPW on):

    | Copy | Speed at the bat | Speed up the bat | Stayed |
    |:--|:--|:--|:--|
    | 10.9 as built (r117in) | 6.3 | 4.3 | 0 of 5 a side |
    | 10.8: `physic_profile` 0, flipper mass 1.0 (r119p8) | 6.7-6.8 | 3.9 | 0 of 5 a side |
    | 10.9, lane guides with friction 0 (r119gf) | 7.3 | 3.4 | 0 of 3 a side |

  - Flipper friction 0.60, 0.30, 0.09 or 0 instead of 0.90 doesn't hold it either (r119in, left side, 2 each). It stays 0.9:
    `docs/PhysicValues.txt` gives that for both profiles.
  - VPW's inlane speed limit (its table's `leftInlaneSpeedLimit`) didn't help: 0 of 5 a side off the ramp with it and without it, and
    the right ramp's ball got faster (8.9-9.7). Left out.
- **The same shot scatters more with VPW's flipper values** (measured by the builder-tests session, rs9v-mix2, 50 crypt shots at 73 %
  of the left bat, spread where they cross y 1050): 0.8 with the old values, 7.5 with coil ramp-up 2.5 alone, 11.4 with strength 3250
  and torque damping 0.375 alone, 3.4 with all of them and VPW's script. That equals 1-3 ms of timing. VPW's values stay.
  That was one spot: scanned along the bat, the old values have spots like it too, 7 of 36 against 8 of 36 as built (lesson 83).
- **Known in M6.9:** a left-ramp ball onto a held left flipper falls between the flippers.
- **Open:** 6 of the 8 dampened post rings sit where no ball can touch them (lesson 76).
- **Not done from m7-physics-plan.md:** ramp elasticity (zCol_Ramp), sling material, SlingshotCorrection. Inlane speed limits: tried, see above.

### M7, first physics step: lower the raised flippers to the real angle

**Change:** `end` of `LeftFlipper` 70 -> 74 and of `RightFlipper` -70 -> -74 in `spec.json`. Nothing else in the same build.

**Why 74:** the video puts the raised bat 14.2-17.2 degrees above the pivot line, which is an end angle of 72.8-75.8 (error about 2). Our
stroke becomes 47.5 degrees; the video's is 48-51. If the swing or the shots come out wrong at 74, try 73: 17 degrees up, stroke 48.5,
inside both ranges.

**What it should fix** (r120in, bat angle changed for the test item only, other bat down; `other_pct` = where the ball lands on the other
bat, 100 = its tip):

| End angle | Left ramp | Right ramp | Slow ball, left / right |
|:--|:--|:--|:--|
| 70 (now) | between the bats, 3 of 3 | crosses 3 of 3, at 91-93 % | cross 3 of 3 / 3 of 3, at 69-70 % |
| 71 | crosses 2 of 2, at 95 % | - | - |
| 72 | 2 of 2, 88 % | 2 of 2, 80-81 % | 2 of 2, 61 % / - |
| 73 | 2 of 2, 80-81 % | - | - |
| 74 | 3 of 3, 74 % | 3 of 3, 69-73 % | 3 of 3 / 3 of 3, 55 % |
| 76 | 2 of 2, 64 % | 2 of 2, 62-66 % | 2 of 2, 50-51 % / - |

The best-tracked real ball (ramp return, right bat held) lands on the left bat at 365,1771. Ours touches it at about 368,1786 with 74 and
388,1799 with 70.

**Prove, in this order:**
1. `phys:inlane:L:ramp`, `R:ramp`, `L:slow`, `R:slow`, x5 each: all cross to the other bat.
2. `phys:swing`, `phys:cradle`, then live catch (`phys:catch:L:6`, `R:6`) and tap pass (`phys:tap:L:70`, `R:70`). The tap length that works
   may move: run 40-120 ms again if 70 fails. With `-Vpw off`, live catch again.
3. Every flipper shot's exit angle against `physics-report.md`, then the shot map: every aim found again (`Suite-Test.ps1`). The fixed
   ones are in `suite.shots` (`at`) and `flipper_shots` (`at_pct`) in `spec.json`.
4. Gary plays it: the raised flippers will look a little flatter.

**Result of 1 and 2 (2026-12-21): 74 holds, 73 not needed.** Builds r132e70 and r132e74 differ only in the end angle (base `21b792ee1`,
Claude M6.10). Cabinet, one copy each, game speed 1.00, no script errors. VPW on unless it says off.

| Item | At 70 | At 74 |
|:--|:--|:--|
| Left-ramp ball onto the held left bat | between the bats, 5 of 5 | crosses 5 of 5, at 74 % |
| Right-ramp ball onto the held right bat | crosses 5 of 5, at 91-92 % | crosses 5 of 5, at 69-72 % |
| Slow ball, left / right | cross 5 / 5 of 5, at 69-70 % | cross 5 / 5 of 5, at 55 % |
| Swing to the end angle | 27 ms | 29 ms |
| Slow drop onto the held bat (speed 2), left / right | still after 1.3 / 1.3 s, 3.0 / 3.7 bounces | still after 3.2 / 3.2 s, 5.0 / 4.7 bounces |
| Faster drop (speed 8), left / right | still after 4.3 / 4.2 s | still after 5.2 / 5.3 s |
| Live catch | 10 of 10 stopped | 10 of 10 stopped |
| Tap pass, 70 ms | 10 of 10 | 10 of 10 |
| Live catch, VPW off (must bounce) | 0 of 6 stopped | 0 of 10 stopped |

A dropped ball takes longer to settle on the flatter bat, but it always does (12 of 12).

**Proof 3, exit angles (2026-12-21, cabinet, VPW on).** Median angle as the ball leaves the bat (0 = straight up, away from the flipper's own
side is positive) and speed in units per 10 ms. At 70: 2,148 strokes in 83 runs of builds with these flippers. At 74: 568 in 16 runs. Both
flippers together, the right one mirrored.

| % down the bat | Angle at 70 | Speed | Angle at 74 | Speed |
|--:|--:|--:|--:|--:|
| 40 | 0.3 | 59 | 2.4 | 56 |
| 44 | 0.6 | 61 | 3.9 | 56 |
| 50 | 2.8 | 60 | 4.2 | 58 |
| 54 | 4.1 | 59 | 4.9 | 59 |
| 58 | 5.8 | 59 | 7.0 | 57 |
| 62 | 9.2 | 56 | 9.4 | 55 |
| 66 | 11.0 | 54 | 12.4 | 53 |
| 70 | 13.9 | 51 | 14.5 | 50 |
| 74 | 16.9 | 48 | 16.5 | 49 |
| 78 | 19.0 | 47 | 19.1 | 46 |
| 82 | 23.1 | 44 | 23.2 | 43 |
| 86 | 25.9 | 42 | 25.7 | 42 |
| 90 | 29.9 | 40 | 30.2 | 38 |

- The ball leaves 1 to 3 degrees wider from 40 to 68 %, and the same from 72 % on. One point scatters by about 1 degree either way; 4 % of
  the strokes at 74 go more than 4 degrees astray, 2 % at 70. Strokes in one run repeat too closely, so compare several runs.
- **Backhands are weaker** (35-40 instead of 41-48). The left ramp backhand goes up and rolls back, 0 of 8 made (at 70 the suite made 6 of 10).
- **Proposed start aims at 74** (tried on r132e74, without the new left ramp entrance and garage mouth): right ramp L 63 (5 of 6), crypt L 73
  (9 of 11 into 76 first), right orbit L 82, right loop L 84, right 3-bank L 88.5, For Sale L 57 (1 of 23 at 57-60: still very hard), left ramp
  R 67 (5 of 6), trunk lock R 68 (not tried), garage R 60.5 (4 of 6 into 41), house R 42 (13 of 19 into 43 at 40-44; at 50 only 1 of 5),
  left orbit R 76.5 (6 of 6 into 32), trunk targets 25 / 26 / 27 R 85.5 / 82.5 / 81, crypt backhand R -2 (5 of 5 into 76).

Proof 3's shot map (the suite) and proof 4 are open.

**All of this was measured with a faulty flipper trigger (lesson 90) and the old left ramp. The next section replaces 74 and its aims.**

### M7, first physics step, result: 72, with the trigger fixed and the left ramp measured (2026-12-21, M6.10, in #51)

**Changed:** `LeftFlipper` / `RightFlipper` end 70 -> 72, the left ramp at its measured height, its end cup, and `TriggerLF` / `TriggerRF` (`271f10d05`).

**What held the left ramp backhand back:** our flipper trigger, not the angle, the ramp or the strength. A ball on the first quarter of the bat never got
VPW's aim correction. "Over the top" = switch 34, then 35. Strength 3250 throughout.

| End angle | Old trigger, measured ramp, 1-11 % | Fixed, 1-11 % | Fixed, real randomness, 5-11 % |
|--:|--:|--:|--:|
| 70 | - | - | 30 of 49 |
| 71 | 5 of 33 | - | 29 of 49 |
| 72 | 2 of 33 | 11 of 33 | **28 of 49** |
| 73 | 0 of 33 | 6 of 33 | 17 of 47 |
| 74 | 0 of 33 | 4 of 33 | 16 of 49 |

**Why 72:** the video says 72.8-75.8, error about 2. The rule was: nearest to the video with the backhand at about half. 73 got one more run at its best
stretch (6-8 %) with the line set beforehand at half: 19 of 40. So it is close, and 73 stays a fair second choice. The final build at 72 made 13 of 24 at 7-10 %.
Going lower gains nothing: 70, 71 and 72 make the same share.

**The cup alone cures the drain at 70.** With the final cup a left ramp ball crosses the held bat at 70, 71 and 72 (12 of 12 each; r149rre70, r149rre71,
r150rre72); with the old slide it came twice as fast and drained 5 of 5 at 70. So the video is the reason for the raised angle, not the drain.

**Counting trap:** in builds before `62f4da43a` the test took a ramp ball away before switch 2, so "34, 35, 2" reads 0 even for balls that went over. Count 34, 35.

**What still limits it:** the speed near the pivot. The ball needs about 38 off the bat. It stays on the bat for about 28 ms, to the very end of the stroke; one
more push in the last ms adds 3-5 speed and turns it about 3 degrees left. A shorter stroke misses that push more often.

**Left ramp:** floor 8 at y 561, 48 at 445, 84 at 335, 114 at 235, 125 at the top (was 150); return 118 to 114 (was 146 to 135), end piece down to 102, side walls
30. The ball drops through a ring with a hole (`LeftRampCup`, as on the right) and is on switch 2 after 0.32-0.94 s, middle 0.48 (22 balls, r150rre72); three real machines take 0.44-0.75 s, middle 0.52.

**Proof** (cabinet, game speed 1.00, no script errors; r147rre72 = this spec with real randomness, r14xe72 = the same bats, test build):

| Item | Result at 72 |
|:--|:--|
| Left ramp ball onto the held left bat | crosses 27 of 27 (r147rre72, r150rre72) |
| Right ramp ball onto the held right bat | crosses 10 of 10 |
| Slow ball, left / right | cross 3 of 3 / 3 of 3 |
| Live catch, 6 ms | 10 of 10 |
| Tap pass | 20 of 20 at 80 and 90 ms |
| Garage lock, three-ball release | 3 of 3 balls out in 6.0 s (r141rre72) |

**The tap pass needs a longer tap now:** 80-100 ms. At 70 ms, right with the old trigger, the ball falls between the bats (10 of 10).

**Aims at 72** (% down the bat):

| Shot | Aim | Made |
|:--|:--|:--|
| Left ramp | R 68 | 18 of 18, the last 10 followed to switch 2 (at 67: 12 of 14) |
| Trunk lock, lid open | R 68 | 10 of 10 |
| Garage lock | R 60.5 | 7 of 8 (r140e72), 6 of 12 with real randomness |
| House | R 50 | 8 of 9 into 43 |
| Left orbit | R 76.5 | 10 of 10 into 32 |
| Trunk targets 25 / 26 / 27 | R 85.5 / 82.5 / 81 | 6 of 8 / 6 of 8 / 7 of 8 |
| Crypt backhand | R 0 | 3 of 3 into 76 (at -2 it hits 75, at 2 it hits 74 first) |
| Right ramp (new, measured) | L 66 | 20 of 20 at 65.5-66.5 |
| Crypt | L 73 | 16 of 19 into 76 at 72-74 |
| Right orbit | L 82 | 4 of 4 round to 32 |
| Right 3-bank | L 88.5 | 4 of 4 into 90 |
| For Sale | L 59 | 3 of 4 into 68 (57: 2 of 4; 58, 58.5 and 60: 1 of 16; 61: 1 of 4; at 74 with the old trigger 1 of 23) |
| Left ramp backhand | L 8 | 5 of 6 (at 7-10: 13 of 24) |

The suite with these aims: see "M6.10 results". Open: Gary's play.

The generator follows the end angle by itself for the VPW flipper triggers and the test's bat positions. With
both bats held up, ours drains 12 of 12 with this side's bat at 70 and at 74 (the other at 70). What the real game does then isn't known.


## M6.9 results: installed as #50 (2026-12-21, 8:31 PM)

- **Installed:** r126m69, commit `56e92fba7`, sha256 `9DC08A1A...FD49` (the cabinet's file has the same hash). Load check pass: ROM running,
  0 script errors.
- **Tested:** r125m69, the same table with the test harness (spec and generator hashes equal). VPW physics on, no script errors.
- **Suite** (`build\r125m69\suite1\suite\report.md`): 15 of 19 shots pass, 3 fail, 1 is not required and was not made. All 24 plunges ended
  where they should, and all 162 dropped balls found a way out. The later runs are on the same build.

| Shot (real strokes) | Aim, down the bat | Suite | Later runs |
|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops | Right, 77 % | 4 of 5 | |
| Right orbit, gate open: 81, 83, 32 | Left, 82 % | 5 of 10 | 8 of 10 (`loop82`), 5 of 5 (`loopshut`) |
| Right orbit, gate shut: into the top lanes | Left, 81.9 % | **3 of 10** at 83.5 % | 5 of 5 (`loopshut`) |
| Left ramp | Right, 69 % | 3 of 5 | |
| Right ramp | Left, 65 % | 8 of 10 | |
| House, not lit: down the left orbit | Right, 50 % | 35 of 48 | |
| House, lit: held, then 63 and the pops | Right, 50 % | 10 of 12 | 6 of 6 (`house-final2`, `house-final3`) |
| Garage target 38 | Right, 61 % | 8 of 10 | 3 of 3 (`garageA`, `B`, `C`) |
| Garage lock, target down | Right, 61 % | 7 of 10 | Three balls locked and let go in 3 of 3 games (same runs) |
| Crypt | Left, 73 % | 6 of 10 | |
| Crypt backhand | Right, at the pivot | 6 of 10 | |
| Trunk targets 25, 26, 27 | Right, 85.5, 82.5, 81 % | 4 of 5, 5 of 10, 7 of 10 | |
| Trunk lock, lid open | Right, 69 % | **2 of 10** at 70 % | 10 of 10, both balls out in 5 of 5 games (`trunk-final2`) |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | |
| For Sale target 68 | Left, 59.5 % | **2 of 10** | |
| Right ramp backhand (not required) | Right, 12.5 % | 1 of 10 | |

- **Feel items:** tap pass 10 of 10 and live catch 10 of 10 with VPW on (`physon`); live catch 0 of 10 with it off (`physoff`).
- **Lights** (`lamps1`): 156 of 156 parts lit, none out of place. The trunk flash (187) came at both lid openings.

**Known bad or open in #50:**
- A left ramp ball onto a held left flipper falls between the flippers (3 of 3 on r120in). M7 lowers the raised bat, see above.
- **Right as they are, not bugs:**
  - The For Sale target (68) is very hard, because its opening is. A ball (50 wide) has to pass right of target 46 and left of the blue pad on
    the right ramp's guide. On our table that leaves about 12 units, half a degree: 10 of 10 strokes whose line crossed y 448 between x 534 and 546
    hit 68; further left they hit 46, further right the pad (62 strokes at 55-63 % of the left bat, flippers at 72). The LE overhead photo leaves
    about 9, +-4: 46's plate ends at x 513.4 (ours 510.2), the pad's corner is at 549.9 (ours 550.5); the camera stood over x 517, so height hardly
    moves these. Best aim at 72: left 59 %, 3 of 5.
  - A ball in the left ramp's cup now and then takes about 1 s to switch 2 (1 of 61: 1.05 s; middle 0.47). It fell through the hole at once, then
    drifted against the tip of the lane guide. Some bounce back up the ramp first; the real R19 machine does that too. 61 of 61 reached switch 2.
  - The right ramp backhand goes in now and then: 1 of 10 here, 3 of 15 on M6.10's ramp. Gary says about 1 in 10 on the real one. Making it easier would be wrong.
  - A garage shot made while the last locked ball comes out can roll straight through. The game itself holds the post down for about 1.56 s then
    (coil 13 on 91.60 to 93.16 s in `garageB`, 92.00 to 93.56 s in `garageC`) and the ball crossed 41, 40 and 39 inside that time. A real machine
    runs the same code on the same post. Before that, each drop lasts about 0.4 s and a ball stays locked.
- The skill shot flash (183) is not proven with a plunger: three real plunges closed lane 64 and it stayed dark (`skillplunge`). It flashed 2 of 2
  when the test dropped the ball into lane 63.
- Bank targets 25-27 and 89-91 are 43 wide; the manual draws 47. The fix is `c5f932168`, not in #50 (lesson 85).
- The plunger is weaker than in M6.8 (`speed_fire` 240 to 180). Whether that feels right is for Gary.
- The house windows float until the house is built, and there is no art.
- No play by Gary was on record when this was written (2026-12-21, evening).

Tested on its own before that:
- Gargoyle targets 74 and 75 at their drawn fronts (p38, LE photo). r95gt: head on 4 of 4, down the crypt alley 7 of 7, real
  left-flipper shots 71-72% down the bat reach the crypt 3 of 3 (`7f4f02cf1`), but 2 of those 3 hit target 74 first.
- No more "sound was not found" at the first trough kick: core.vbs gives every ball stack placeholder sound names, and the
  generator now clears them (the table has no sounds yet). r98snd `snd1`, 90 s on SERVER: 2 trough kicks, 0 such lines; r95gt
  `g1`: 2 kicks, 1 line.
- **Garage, how it was fixed,** real right-flipper shots. r111's mouth was 59.8 units wide for a ball of 50, and the right wall covered
  about half of the floor plate that p38 draws open: 0 of 16 shots at 60.5-63% locked (r112gl `find1`, same mouth), though a placed
  ball got in. The fix opens it to 80.9 units, with target 38 further in. On r125m69: target 8 of 10, lock 7 of 10.
  Pictures: `build\r111\colliders\garage` and `build\r112gr\colliders\garage`.

## M7.3 results: installed as #55 (2026-12-22, 1:53 PM)

The slingshots are as thick as the real ones, and lit inserts stand out again. 18 of the suite's 19 shots pass.

- **Installed:** r217m73, commit `cc5fd8645`, sha256 `24BD345F...F0EC`; all four files on the cabinet have the build's hashes. Load check: no script errors. The three-screen check was still running when this was written.
- **Tested:** r216m73, the same table with the test harness (spec, generator, looks and backglass hashes equal), with real randomness. VPW physics on, no script errors.
- **Suite** (`build\r216m73\suite1\suite\report.md`, 12:29 to 1:37 PM, half of it on three cabinet slots): 18 of 19 shots pass, 15 of the 16 required ones and all three that are not. **Failed: target 90 of the right bank,
  5 of 10** (half must be made and end right; 4 did). All 24 plunges and all 155 dropped balls went where they should.
- **The right bank again on the cabinet** (`bank2`): 13 of 20; 8 of 10 at 90 %, 5 of 10 at 89.5 %. In M7.2 it was 5 of 10 too. The misses hit its neighbour 91 first. So the shot is there, with a window of half a per cent.

**What is new against #54**

| Part | What | Measured so far |
|:--|:--|:--|
| Slingshots | They follow the outside of the rubber round their three posts; the lane beside each is 61 wide, as drawn | "After M7.2: the slingshots" below: the same 750 and 391 real balls on both tables |
| Outlanes | Their post stands in the lowest of its three holes | 62 of the 391 balls end in an outlane, 57 on M7.2 (85 with the post where it was). He had called M7.2's "fine" |
| Lit inserts | Lamps five times as strong and nearly white, more ink in the letters | `check_light.py` on this build's own stills in his view (SERVER, `light2`): 20 of 20 inside their limits. A lit insert is 3.7 times as bright as an unlit one (#54: 2.3; limit 3.0), and none is under 2.1. Letters 20 to 1 against their plate (the photo 35) |
| Turret | Its picture is geared to the motor | Right picture in front at every stop, House Party too (`tur5`, "After M7.2: the turret" below) |
| Moving parts | The right gargoyle's wing, the turret's cap and the trunk lid no longer cut into their neighbours | `check_moves.py`: only the three known cuts nobody sees (`moves-known.json`) |
| Look | Hoods, top arcs, stairs and the left ramp's end in the photo's light; bright rings round the sling posts; pops, screws, shooter lane; crypt shut until the game runs | Brightness against the LE photo (1 = the photo): hoods 0.68 to 1.07, arcs 0.44 to 0.93, stairs 0.54 to 0.99, ramp's end 0.37 to 0.88 |
| Speed at 4K on the cabinet | - | 99 % of the frames within **4.27 ms** in a game (12,531 frames, highest 4.72) and 4.89 in the lamp show while booting; limit 6.1, none late. One of 831 frames between the two took 6.58. #54: 4.10 and 4.97 |
| Lamps | 164 light parts on 123 lamps, as in #54 | 164 of 164 lit, none out of place or in a wrong colour (`check_lamps.py` since `7141ca97b`; the older one expected the colours before the lamps were made nearly white) |

| Shot (real strokes) | Aim, down the bat | Suite | Later runs | #54 |
|:--|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops, back at a flipper | Right, 77.5 % (76 to 80.5) | 5 of 5 | 78.5 %: 11 of 11 (`aims1`); together 16 of 17 the whole way | 17 of 17 |
| Right orbit, gate open: 81, 83, 32 | Left, 84 % | 5 of 5 | | 5 of 5 |
| Right orbit, gate left to the game | Left, 84 % (83 to 85) | 5 of 5 | Gate shut, into the top lanes: 6 of 6 (83.9 %, `aims1`) | 5 of 5; shut 8 of 8 |
| Left ramp | Right, 69 % (67 to 73) | 5 of 5 | | 5 of 5 |
| Right ramp | Left, 65 % (63.5 to 66.5) | 5 of 5 | | 5 of 5 |
| House, not lit: down the left orbit | Right, 49 to 50 % | 24 of 24 | | 16 of 16 |
| House, lit: held, then 63 and the pops | Right, 49.5 % | 10 of 11, with `house1` | | 7 of 8 |
| House, the suite's own search | Right, 49 % (48 to 50.5) | 5 of 5 | | 5 of 5 |
| Garage target 38 | Right, 61 % (58.5 to 63) | 8 of 10 | | 5 of 10, then 5 of 5 |
| Garage lock, target down | Right, 62.5 % | 5 of 5 | | 5 of 5 |
| Crypt | Left, 75 % (74 to 76) | 9 of 10 | | 5 of 5 |
| Crypt backhand | Right, 1 % (0 to 2) | 5 of 5 on the door, 3 went on right | 15 of 15 on the door, 5 of them into the hole (`crypt2`) | 5 of 5; later 15 of 15 and 5 (`crypt72b`) |
| Trunk targets 25, 27 | Right, 87, 82.5 % | 9 of 10, 7 of 10 | | 8 of 10, 7 of 10 |
| Trunk target 26, the middle one | Right, 86 % | 5 of 5 | 9 of 10 (`aims1`) | 5 of 5, 8 of 10 |
| Right bank, target 90 | Left, 90 % | **5 of 10** | 13 of 20 (`bank2`) | 5 of 10 |
| Trunk lock, lid open | Right, 70 % | 5 of 5 | 8 of 8 (`trunk1`, `trunk2`) | 5 of 5, 12 of 12 |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | | 6 of 6 each |
| For Sale target 68 (not required) | Left, 58 % (57.5 to 58) | 6 of 10 | | 9 of 10 |
| Left ramp backhand (not required) | Left, 7 % (3 to 15.5) | 5 of 5 | 9 of 10 up the ramp at 9 % (`aims1`) | 5 of 5, 8 of 10 |
| Right ramp backhand (not required) | Right, 22.5 % | 7 of 10; 2 of 10 at 21.5 % | | 6 of 10 at 22 % |

- **Out of the pops down the right lane:** 41 of 41 to the right flipper, over all runs.
- **Locks with a second ball in play** (`locks2`): all 8 balls set down behind the crypt door were kicked out again. No dropped ball got stuck.
- **Feel items** (`pfon1`, `pfoff1`): live catch 10 of 10 with VPW on; with it off no catch, as it should be, 10 of 10; inlane ball over a held bat 10 of 10; trapped ball at rest 12 of 12. **Tap pass 6 of 10, see below.**
- **Cups, to the inlane switch:** left 0.28 to 0.64 s (32 balls, middle 0.37), right 0.31 to 0.50 s (32 balls, middle 0.44; #54: 0.37, the real one 0.37 to 0.65).
- **Flashes on the cabinet:** skill shot (183) 8 of 8, trunk lid (187) 8 of 8.

**The tap pass needs a shorter tap now.** The proof, a tap of 90 ms, gave 10 of 10 on M7.2 and 6 of 10 on M7.3. Looked at in the logs, M7.2's were mostly no tap passes: 7 of the 10 balls went up into the far inlane, closed its switch
and rolled down to the other flipper, and the test counted that as a pass (lesson 119). Every tap of the same day, by length (`tapmsL`, `tapmsR`, 4 each; at 90 ms all runs):

| Tap | M7.2, left | M7.2, right | M7.3, left | M7.3, right |
|:--|:--|:--|:--|:--|
| 40 to 60 ms | none | none | none | none |
| 70 ms | none | none | none | 2 of 4 |
| **80 ms** | 4 of 4 | 4 of 4 | **4 of 4** | **4 of 4** |
| 90 ms | 2 of 19 straight, 17 by the far inlane | 2 of 19 straight, 17 by the far inlane | **29 of 29** | **1 of 29** |
| 100 ms | 4 of 4 | 4 of 4 | 1 of 4, late | none |
| 110 ms | 4 of 4 | 4 of 4 | none | 2 of 4, only off both slingshots |
| 120 ms | none | none | none | 1 of 4, only off a slingshot |

- **The thicker slingshots did it.** 90 ms from the right: with the old ones 25 of 25 got across, one way or the other (r206m72, r208sa3), with the new ones 1 of 47 (r208sb3, r212b, r214m73, r216m73).
- **Seen in the ball's path** (`tapw73`): at 90 ms from the right the ball turns back at 298,1627, on the lower corner of the left slingshot's rubber, and rolls off the bat it came from. On M7.2 the same ball flew on to 124,1595, into the inlane.
- **The test is corrected** (`templates/autotest-physics.vbs`): it logs the lane and slingshot switches on the way (`way=`) and the time from the bat up to the ball on the other one (`fly=`), and calls the long way "lane", which is no pass.
  Two test builds of the same day, SERVER, one slot each, 1.00 of real time:

| Tap | M7.3's spec (`tapw73`) | M7.2's spec (`tapw72`) |
|:--|:--|:--|
| 80 ms | **10 of 10 pass**, 5 from each side, 0.46 to 0.49 s | 8 of 8 pass, 0.50 s |
| 90 ms, left | 3 of 3 pass | **1 of 5 pass, 4 "lane"** by switch 5, 1.65 s |
| 90 ms, right | none, all lost | **0 of 5 pass, 5 "lane"** by switch 2, 1.64 to 1.65 s |
| 70 ms, right | 2 of 3 pass, over the tip of the other bat, 1.07 and 1.09 s | - |
| 110 ms, right | none; one "lane" off both slingshots, 1.63 s | - |

- The limit for a straight pass is 1.2 s (`test.physics.tap_fly_ms`). The proof run asks 80 ms from both sides; 70 and 90 are only measured.
- So a short tap works from both sides, and there is less room for a longer one than on M7.2. **How wide the window is on the real machine is not known.**

**Changed without being meant: the ball out of the crypt.** Coil 17 throws it at trunk target 26 as before, and it comes back across to the right. On M7.2 it then passed over the right slingshot into the right inlane, 19 of 21. Now it touches
the rubber round that slingshot's upper post (at 683,1394) and goes up to the right bank: 89 or 90 in 16 of 22, the inlane in none. It then comes down between x 490 and 590, over the right flipper, not by the lane. The post and its rubber
are where the manual draws them, but the kick is always the same here and is not on a real machine (rules.md, section 3). Which way the real ball goes next no source says.

**Known bad or open in #55**
- The right bank's middle target (90) and For Sale: half a per cent of the bat each.
- Tap pass: only a short tap, as above.
- Right ramp backhand: 7 of 10 at 22.5 %, 2 of 10 one per cent lower. Gary says about 1 in 10 on the real machine.
- From #54, unchanged: the motors' sounds are calculated and nobody has listened to them; flipper down, plunger pull and rolling are quiet; the top of the house is cut off in his view (his choice); with the general lighting off the
  playfield gets darker than the toys.
## M7.2 results: installed as #54 (2026-12-22, 8:44 AM)

New flippers, closed outlanes, and the first version whose suite passes completely.

- **Installed:** r207m72, commit `5d74c2f14`, sha256 `0C3D7164...F8F8`; all four files on the cabinet have the build's hashes. Load check: no script errors, NVRAM restored.
- **Three screens** (the installed table with the real game, 8:46 to 8:52 AM, sound and DOF off): backglass, LCD and playfield each on top at 240 of 240 points. The light strips beside the backglass move in attract
  mode and in play, and stay dark while the ball waits in the shooter lane, as in the ROM's own recording. VPX and B2S are gone 1 s after closing. Pictures: `review\m72-screens` and `m72-screens-play`.
- **Tested:** r206m72, the same table with the test harness (spec, generator, looks and backglass hashes equal), with real randomness. VPW physics on, no script errors, game speed 1.00.
- **Suite** (`build\r206m72\suite1\suite\report.md`, 7:52 to 8:12 AM): **all 19 shots pass**, the 16 required ones and the three that are not (For Sale, both ramp backhands). All 24 plunges
  ended where they should, and all 161 dropped balls found a way out. The later runs are on the same build. Every question in its "Ready for Gary" table says yes.

**What is new against #53**

| Part | What | Measured so far |
|:--|:--|:--|
| Flippers | Bounce while the bat swings 0.6 (0.88), raised angle 73 (72), length 116.5 (118). Held, trapped and catching bats keep VPW's 0.88 | Five equal shots leave 0.3 degrees apart (1.5). The left ramp backhand made 32 of 49 at 5 to 11 % (28 of 49). All aims are new, see below |
| Waiting ball and plunger | The ball waits at y 1895 (2015), in front of the plunger's cover as in the photos; plunger strength 174 (180) | The four pulls end where they did: 6 of 6 each. Skill shot: 9 of 9 back at a flipper |
| Outlanes | Dividers up to the inlane posts: the 64 wide gap beside each is closed. Posts, outer walls and four lane switches at their measured places | Section below. 391 real balls replayed: 54 into an outlane, 77 before. In this build's runs: see "Outlanes" under the shot table |
| Rings at both ramps' ends | At their drawn places, the end pieces straight into them | Section below. Right ring: 0 of 57 replayed backhands came back out (23 of 57). In the suite 51 balls in the rings, none hung, none missed the switch |
| Trunk | Back guide as measured in four photos; the mouth takes a ball that is nearly at rest (`catch_speed` 1.5) | 8 of 8 slow balls lock (`locks2`); three balls crossed the mouth at speed 12 to 22 in the suite, none was caught |
| Moving parts | Turret shows the picture the game means and spins in Attic Attack; the lifted stairs stand at 75 and 82 (55 and 83); a skull in the stairs lights up with the CELLAR FLASH; the shooter flap gives way to the ball | Turret in a real Attic Attack (hw9): two spins, and the right picture where the motor stopped. In House Party, played later, the picture came late: "After M7.2: the turret" below, fixed for the next version. Stairs: 8 of 8 balls under them into the cellar |
| Sounds | Crypt door, stairs, house diverter and turret hum as long as they move; the trunk lid clunks. Calculated sounds, no recordings (10 new files, the other 51 unchanged) | `replay_sounds.py --check` on this build: all cases pass. On the cabinet's level meter (motsnd1q, the same files): motors 23 dB and more under a flipper, the lid 10 and 17 |
| Look | Lit inserts keep their letters; the playfield's real print from every photo; ramp steel with the photo's light and rivets; chrome screws; lit domes with a star; no beige strip at the right bank. 520 parts (442 in #53), 84 of them 3D meshes; the file is 32 MB (29) | Third review (`looks-review.md`, build ip5): side by side the two pictures read as the same table. Letters 21 to 1 against their plate (8; the photo 36), stills at 3840 x 2160 |
| Light | Insert lights are drawn after the general lighting; the rest as in #53 | `check_light.py` on this build, on the cabinet (`light1`): 18 of 19 inside their limits. The art has 0.95 of its own colour. **Outside: lit inserts, see below** |
| Backglass | The 12 speaker lights move | 0.035 ms more at the 99 % mark, measured in turns with the still picture on the cabinet (limit 0.1) |
| Speed at 4K on the cabinet | - | r206m72: 99 % of the frames within **4.10 ms** in a game (12,392 frames, highest 5.34) and 4.97 in the lamp show while booting; limit 6.1, none late. Between the two one frame of 830 was late (7.63). #53: 3.98 and 4.91 |
| Lamps | 164 light parts on 123 lamps, as in #53 | 164 of 164 lit, none out of place (`suite1\lamps.txt`) |

| Shot (real strokes) | Aim, down the bat | Suite | Later runs | #53 |
|:--|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops, back at a flipper | Right, 78.5 % (76.5 to 80.5) | 5 of 5 | 12 of 12 (`aims1`); together **17 of 17** | 16 of 17 |
| Right orbit, gate open: 81, 83, 32 | Left, 84 % | 5 of 5 | | 9 of 10 |
| Right orbit, gate left to the game | Left, 84 % (83 to 85) | 5 of 5 | Gate shut, into the top lanes: 8 of 8 (83.9 %, suite and `aims1`) | 9 of 10; shut 5 of 6 |
| Left ramp | Right, 69 % (66.5 to 71) | 5 of 5 | | 5 of 5 |
| Right ramp | Left, 65 % (64.5 to 66) | 5 of 5 | | 5 of 5 |
| House, not lit: down the left orbit | Right, 49 to 50 % | 16 of 16 | | 19 of 28 |
| House, lit: held, then 63 and the pops | Right, 49.5 % | 4 of 4 | 3 of 4 (`house1`); together 7 of 8 | 4 of 7 |
| House, the suite's own search | Right, 49.5 % (48 to 51) | 5 of 5 | | 5 of 10 |
| Garage target 38 | Right, 61, then 60.5 % | 5 of 10, then 5 of 5 | 62.5 %: 5 of 5 (r198fp) | 9 of 10 |
| Garage lock, target down | Right, 62.5 % | 5 of 5 | | 9 of 10 |
| Crypt | Left, 75.5 % (75 to 76) | 5 of 5 | | 6 of 10 |
| Crypt backhand | Right, 1 % (0 to 2.5) | 5 of 5 | | 7 of 10 |
| Trunk targets 25, 27 | Right, 87, 83 % | 8 of 10, 7 of 10 | | 5 of 5, 9 of 10 |
| Trunk target 26, the middle one | Right, 85.5 % | 5 of 5 | 8 of 10 at 86 % (`aims1`) | 5 of 10 |
| Right bank, target 90 | Left, 90 % | 5 of 10; hit first 6 of 10 | | 7 of 10 |
| Trunk lock, lid open | Right, 70 % | 5 of 5 | 12 of 12, each in a game of its own (`trunk1`, `trunk2`, `trunk2c`) | 13 of 13 |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | | 6 of 6 each |
| For Sale target 68 (not required) | Left, 57.5 % (57 to 58) | **9 of 10** | 10 of 10 at 57.5 and 58 % (r198fp) | 2 of 10 |
| Left ramp backhand (not required) | Left, 9 % | 5 of 5 | 8 of 10 (`aims1`) | 1 of 10 at 4 %, 8 of 12 at 9 % |
| Right ramp backhand (not required) | Right, 22 % | 6 of 10 | | 5 of 10 at 22.5 % |

- **For Sale became a real shot, though nothing near it moved.** The gap is still as small as the manual draws it; the ball now goes where it is aimed (lesson 115).
- **Outlanes:** of the balls in play that came back down, 5 of 437 went into an outlane first (1.1 %); with M7.1 it was 20 of 556 (3.6 %). These are test shots with few misses, not games.
- **Out of the pops down the right lane:** 46 of 46 to the right flipper, over all runs (#53: 44 of 44).
- **Locks with a second ball in play:** crypt 8 in and 8 out, trunk 8 in and 8 out, back door 5 in and 5 out (`locks2`). Over all runs the crypt took 16 balls and let 16 out; no ball got stuck.
- **Feel items** (`pfon1`, `pfoff1`), the first ones at 73 degrees with the softer swing: tap pass 10 of 10; live catch 10 of 10 with VPW on; with it off no catch, as it should be, 10 of 10; inlane ball over a
  held bat 10 of 10; trapped ball at rest 12 of 12.
- **Cups, to the inlane switch:** left 0.30 to 0.60 s (32 balls, middle 0.36; real 0.44 to 0.75), right 0.30 to 0.48 s (19 balls, middle 0.37; real 0.37 to 0.65). In #53 the middles were 0.43 and 0.46. The
  switches also moved 13 up the lane, so part of it is a shorter way; how much was not measured.
- **Flashes:** skill shot (183) 9 of 9, trunk lid (187) 8 of 8 on the cabinet. SERVER with a full processor showed the lid's flash 1 of 4 times (`trunk2`); the report counts the cabinet only (lesson 116).
- **One odd ball:** in `house1` the lit house let a ball go after 0.7 s, not 13 to 25, while the diverter turned. It rolled left into the back door. The game had fired every coil at once, as in a ball search. 21 of 21
  normal releases went to the pops.

**Known bad or open in #54**
- **Both slingshots are too thin, by a third of an inch**, since M1: the ball sinks 14 to 20 into the drawn rubber, and the lanes beside them are 12 to 17 too wide. A measured shape is ready (`openings-check.md`,
  shared notes folder); the fix for the next version is in work on `claude/elvira-launch-7aa195`.
- **Lit inserts stand out too little.** With the general lighting on, a lit insert is 2.3 times as bright as an unlit one in Gary's view (middle of 68). On frames of real machines it is at least 3.6 times, and r187m71 had 4.7.
  The limit is 3.0 now, and 62 of 68 miss it. Cause: since this version the insert is drawn after the general lighting, which keeps its letters black but no longer brightens it. `looks-light.md`, section 9, has the reason
  for the limit. **Changed for the next version** (stronger, whiter insert lamps, more ink in the letters): the test build ins1 has 3.5 times on the cabinet, with letters as clear as in the LE photo.
- Garage target: a narrow spot. 5 of 10 at 61 %, 5 of 5 at 60.5 and at 62.5 %.
- Right ramp backhand: 6 of 10 at the right spot. Gary says about 1 in 10 on the real machine; if he finds it too easy, start there.
- Ramp balls reach the inlanes a little sooner than on the real machine (above).
- The motors' sounds are calculated, and nobody has listened to them yet. Three sound files are still too quiet: flipper down, plunger pull, rolling.
- The top of the house is cut off in Gary's view, as in #53: his choice (`looks-review.md`, "Gary's choice").
- Left from the third look review, worst first: the gargoyles' brackets are flat grey, the outer arcs wide grey bands, cream cones under the pop caps, the stairs too dark (0.54 of the photo). More real print
  came after this build (`d83362336`, 86 to 92 % of the visible playfield).
- Not looked at again: when the general lighting goes off, the playfield gets much darker and the toys don't (#53, calculated).
- Guessed, because no source shows it: print on the trunk's player end and inside, back of the BEAST BOOSTER plate.

**Gary played it (2026-12-22, 10:00 to 10:22 AM).** His words. The numbers are those of `m72-questions.md` in the shared notes folder.

| Question | He said | What follows |
|:--|:--|:--|
| 39 Flippers | "Flippers feel good, but I should be able to tweak with editor skill" | The bounce stays at 0.6. The editor skill has a page for it now: `../../../vpx-table-editor/references/tune-builder-table.md` |
| 25 Aiming: do shots go where you aim them? | "Yes" | - |
| 40 Outlanes | "Outlanes feel fine" | From M7.3 on the post stands in its bottom hole: with the true slingshots that keeps the outlanes as they were on M7.2 (62 of 391 balls against 57) |
| 41 Right ramp backhand | "I didn't try it" | Ask again |
| 28 Loudness | "About right" | Volumes stay |
| 29 Rolling ball | "I didn't notice, askl me next time to test that" | Ask first next time, with what to listen for |
| 42 Motors | "I didn't notice, ask me next time" | The same |
| 30 Wrong or missing sounds | "I didn't notice anything else, i was just playing around mostly" | Nothing stood out |
| 31 First look | "I didnt look closely" | Ask again |

Then he stopped the questions for now. Not answered: 32 to 38 and the shots (1, 43, 21, 11, 20). He has notes of his own, still to come. The next list is `m73-questions.md`.

## M7.1 results: installed as #53 (2026-12-22, 5:55 AM)

The first build with artwork.

- **Installed:** r195m71, commit `9da585b45`, sha256 `6DE634D4...2EBE`; all four files on the cabinet have the build's hashes. Load check: no script errors, NVRAM restored.
- **Tested:** r194m71, the same table with the test harness (spec, generator, looks and backglass hashes equal), with real randomness. VPW physics on, no script errors.
- **Suite** (`build\r194m71\suite1\suite\report.md`): 16 of the 17 required shots pass; only the For Sale target fails (known). Of the two that are not required, the right ramp
  backhand was made and the left ramp backhand was not. All 24 plunges ended where they should, and all 161 dropped balls found a way out. The later runs are on the same build.

**What is new against #52**

| Part | What | Measured so far |
|:--|:--|:--|
| Artwork | Playfield, inserts with their text, plastics, apron, film strips and clear ramps, house, crypt with skull, trunk, signs, back panel, cabinet sides, gargoyles, pop bumpers, slingshots, flipper bats, steel guides, posts, rubbers, shooter lane. 442 parts (318 in #52), 81 of them 3D meshes; the file is 29 MB (4) | Reviewed twice against Stern's LE photo (`looks-review.md`). The second round found 14 points on r189m71; what was only a number is in this build. What is left stands there under "After M7.1" |
| Toys that move | Crypt door with the skull, house stairs, turret and trunk lid follow the game; the BEAST BOOSTER plate turns with the spinner; the house windows glow with their lamps; bumper rings, sling rubbers and bats move in play | Stills of every position (`build\hw3-pose`; skull, stairs, windows and turret light again in `hw4-pose` and `hw5-pose`, after they changed). Two faults found later, see below |
| Light | One plan for the whole table (`looks-light.md`): five large fills, weaker reflection and bloom, no colour table. Inserts at 0.5 | `check_light.py`: 19 of 19 inside their limits, on SERVER and on the cabinet (r187m71, inserts still at 1.0). Not run again on this build |
| Speed at 4K on the cabinet | Screen-space reflections off, ambient occlusion for still parts only | r194m71: 99 % of the frames within **3.98 ms** in a game (12,283 frames, highest 5.06) and 4.91 in the lamp show while booting; limit 6.1, none late. Between the two, with the lamps off and no game yet, one frame of 830 was late (7.89). #51 without art 4.85 |
| Lamps | 164 light parts on 123 lamps (156 on 120): back panel 175, 193, 194 are new | 164 of 164 lit (`suite1`), none out of place against this build's own `lights-p22.json`. `suite1\lamps.txt` says 5 are: the test ran with an older lights file, from before `0da9ba1ec` moved 144 to 148 |
| Backglass | The LE's translite, a still picture, `<table>.directb2s`. The 12 speaker lights are off: they cost 0.26 ms a frame, the limit was 0.1 (`backglass.json`) | Shown in a copy of the cabinet's own B2S program on SERVER (`b2s_check.py`). On the cabinet with this table: all three screens seen (2026-12-22) |
| Right ramp's return | Rises from 96 to 105.5 (fell from 91 to 82) | Section below: the timings match the real ones, at most 0.01 s outside |
| Left ramp's return | 120 to 124, then 104 at the cup (118 to 102) | Section below |
| Left ramp's chute | As p17 draws its walls: 126 wide at the flap, 86 at y 402, 64 at y 283 (was 110 to 79) | Section below: 65 of 65 rolling balls clean |
| Lane under the spinner | The plate's edge point by point from p17 | M6.11 section below (r162pl) |
| Sounds | Both F12 sliders work twice as strongly: half = 6 dB less, 0.1 = 20 (3 and 10 before); "Ball rolling sound" at 2 = 6 dB more | `replay_sounds.py --check`. Heard on the cabinet by a level meter with M6.11's sounds: `sounds-heard.md`, shared notes folder |

| Shot (real strokes) | Aim, down the bat | Suite | Later runs | #52 |
|:--|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops, back at a flipper | Right, 76.5 % | 5 of 5 | 11 of 12 (`proofA`); together **16 of 17** | 16 of 17 |
| Right orbit, gate open: 81, 83, 32 | Left, 82 % | 9 of 10 | | 8 of 10 |
| Right orbit, gate left to the game | Left, 82 % | 9 of 10 | Gate shut, into the top lanes: 5 of 6 (81.9 %, suite and `proofA`) | 4 of 5; shut 6 of 7 |
| Left ramp | Right, 68 % | 5 of 5 | | 8 of 10 |
| Right ramp | Left, 65 % | 5 of 5 | | 8 of 10 |
| House, not lit: down the left orbit | Right, 47 to 50.5 % | 19 of 28 | | 23 of 34 |
| House, lit: held, then 63 and the pops | Right, 47 to 50.5 % | 4 of 7 | | 6 of 6 |
| House, the suite's own search | Right, 52, then 49.5 % | 4 of 10, then 5 of 10 | | - |
| Garage target 38 | Right, 60 % | 9 of 10 | | 5 of 10 |
| Garage lock, target down | Right, 60.5 % | 9 of 10 | Three balls let go in 3 of 3 releases (`suite1`) | 5 of 5 |
| Crypt | Left, 73 % | 6 of 10 | | 7 of 10 |
| Crypt backhand | Right, 0.5 % | 7 of 10 | | 6 of 10 |
| Trunk targets 25, 27 | Right, 86.5, 81.5 % | 5 of 5, 9 of 10 | | 4 of 5, 7 of 10 |
| Trunk target 26, the middle one | Right, 83.5, then 83 % | 4 of 10, then 5 of 10. The misses hit 25 or 27 | Hit first 11 of 20 (suite and `proofA`) | 10 of 22 by hand |
| Right bank, target 90 | Left, 89 % | 7 of 10 | | 8 of 10 |
| Trunk lock, lid open | Right, 68 % | 5 of 5 | 8 of 8 (`proofB`); two balls let go 5 of 5 | 13 of 13 |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | Balls from the pops: see below | 6 of 6 each |
| For Sale target 68 | Left, 58, then 57.5 % | **1 of 10, then 2 of 10** | All 38 strokes of the suite, its search too: hit first 7 times | 0 of 10 |
| Left ramp backhand (not required) | Left, 5, then 4 % | **2 of 5, then 1 of 10** | **Aim higher:** 8 of 12 at 9 %, 5 of 8 at 12 % (`lrbh`); 7 of 10 at 9 % on r189m71 | 6 of 10 |
| Right ramp backhand (not required) | Right, 22.5, then 21 % | 5 of 10, then 0 of 10 | Of 21 soft ones, 3 bounced off the end ring (the builder's count) | 0 of 10, 3 of 10 at 20 % |

- **Out of the pops down the right lane:** 44 of 44 to the right flipper, over all runs. The suite now counts the bat a ball touches first, not the one it turns on; #52's 31 of 32 is by the old way of counting.
- **Locks with a second ball in play:** crypt 8 in and 8 out, trunk 9 out, back door 5 in and 5 out (`locks2`).
- **Feel items** (`pfon1`, `pfoff1`): tap pass 10 of 10; live catch 10 of 10 with VPW on; with it off no catch, as it should be, 10 of 10; inlane ball over a held bat 10 of 10; trapped ball at rest 12 of 12.
- **Cups, to the inlane switch:** left 0.33 to 0.65 s (20 balls, middle 0.43; real 0.44 to 0.75), right 0.32 to 0.53 s (21 balls, middle 0.46; real 0.37 to 0.65). None hung or wobbled;
  one ball on the right missed the switch.
- **Lights:** 164 of 164 parts lit. Flashes: skill shot (183) 9 of 9, trunk lid (187) 8 of 8.

**Known bad or open in #53**
- For Sale target: 2 of 10 at best (the test guide says 6 of 32). The gap is as small as the manual draws it.
- Left ramp backhand: it needs 9 % or more down the bat. Nearer the pivot the ball is too slow for the narrow entry and falls back (section below: the bat decides, not the chute).
- **The turret shows its eye where the game means the bats, and the other way round.** Fixed for the next version (`99c0d019d`).
- **The lower end of the stairs lifts 20 less than in Stern's film.** To be fixed in the next version.
- Lit inserts still lose their letters under the general lighting: plate to letters 4.5 to 1, the photo has 36 to 1.
- The backglass stands still: no moving speaker lights.
- The top of the house is cut off in Gary's view (85 % of it shows, 75 % of the turret). Two other views are ready: `looks-review.md`, "Gary's choice".
- When the general lighting goes off, the playfield falls to 0.45 of its brightness and the toys stay at 0.95 (calculated): a VPX light reaches the playfield only.
- Guessed, because no source shows it: print on the trunk's player end and inside, back of the BEAST BOOSTER plate.
- Three sound files are too quiet: flipper down, plunger pull, rolling. No sound for the motors.
- No play by Gary was on record here when this was written.

## M6.11 results: installed as #52 (2026-12-22)

- **Installed:** r171m611, commit `c8ca407d6`, sha256 `4AB211EA...5411` (the cabinet's file has the same hash).
- **Tested:** r170m611, the same table with the test harness (spec and generator hashes equal), with real randomness. VPW physics on, no script errors.
  Load check: ROM running, 155 of 156 light parts lit. The missing one, the trunk flash, needs the lid to open; the suite lit it.
- **Suite** (`build\r170m611\suite1\suite\report.md`): 15 of the 17 required shots pass. The two that fail are the For Sale target (known) and trunk target 26,
  whose aim the suite's search missed. Of the two that are not required, the left ramp backhand was made and the right ramp backhand was not. All 24
  plunges ended where they should, and all 161 dropped balls found a way out. The later runs are on the same build.

| Shot (real strokes) | Aim, down the bat | Suite | Later runs |
|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops, back at a flipper | Right, 77 % | 5 of 5 | 11 of 12 at 76.5 % (`proofA`); together **16 of 17** (9 of 17 in #51) |
| Right orbit, gate open: 81, 83, 32 | Left, 82 % | 8 of 10 | |
| Right orbit, gate left to the game | Left, 82 % | 4 of 5; the game opened it for 4 | Gate shut, into the top lanes: 6 of 7 (suite and `proofA`, 81.9 %) |
| Left ramp | Right, 68.5 % | 8 of 10 (1 of 3 at 69 %) | |
| Right ramp | Left, 66 % | 8 of 10 (1 of 3 at 66.5 %) | |
| House, not lit: down the left orbit | Right, 48 to 50.5 % | 23 of 34 | |
| House, lit: held, then 63 and the pops | Right, 48 to 50.5 % | 6 of 6 | |
| Garage target 38 | Right, 60.5 % | 5 of 10: 4 of 4 at 60.5 %, 0 of 3 at 60 %, 1 of 3 at 61 % | |
| Garage lock, target down | Right, 60.5 % | 5 of 5 | Three balls let go in 3 of 3 releases |
| Crypt | Left, 73 % | 7 of 10 | |
| Crypt backhand | Right, at the pivot | 6 of 10 | |
| Trunk targets 25, 27 | Right, 86, 81 % | 4 of 5, 7 of 10 (hit first 5 of 5, 8 of 10) | |
| Trunk target 26, the middle one | Right, 83 and 83.5 % | **Not judged**, no aim found | Hit first 10 of 22 (`target26`, `proofA`). The other 12 hit 25 or 27 |
| Right bank, target 90 | Left, 88.5 % | 8 of 10 | |
| Trunk lock, lid open | Right, 68 % | 5 of 5 | 8 of 8 (`proofB`) |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | Top-lane skill shots back at a flipper 9 of 9 (`proofA`; 2 of 4 in #51) |
| For Sale target 68 | Left, 58 % | **0 of 10** | |
| Left ramp backhand (not required) | Left, 6.5 % | 6 of 10 | |
| Right ramp backhand (not required) | Right, 21 % | 0 of 10 (3 of 10 at 20 %) | |

- **Out of the pops down the right lane:** 31 of 32 balls reach the right flipper, as on the real machine. In #51 it was 1 of 38.
- **Locks with a second ball in play** (`locks2`): crypt 8, trunk 7, back door 5 balls in, each counted once and thrown out once. #51 could count a resting ball many times.
- **Feel items** (`pfon1`, `pfoff1`): tap pass 10 of 10 (90 ms) and live catch 10 of 10 with VPW on, live catch 0 of 10 with it off. A ball let go on the ramp
  crosses the held bat to the other flipper 5 of 5 on each side. A trapped ball comes to rest 12 of 12: a slow one after 0.6 to 1.3 s, a faster one after 3.9
  to 4.8 s.
- **Cups:** from the cup to the inlane switch 0.33 to 0.95 s on the left (27 balls, middle 0.51), 0.31 to 1.00 s on the right (22, middle 0.44). None hung.
- **Lights** (`suite1`): 156 of 156 parts lit, none out of place. The skill shot flash (183) came 9 of 9 times, the trunk flash (187) 8 of 8.
- **Sounds, new:** every part has a sound or a stated reason for none (`gen_sounds.py --coverage`), and all cases of `replay_sounds.py --check` pass on this build. F12 has
  "Mechanical sounds" and "Ball rolling sound". Drop targets, rollovers, small coils, plastic, wood, the apron and the ramps play stand-ins. All 11 logs of this
  build show the sounds on, without an error. **Nobody has listened to them on the cabinet yet**: the volumes are calculated.

**Known bad or open in #52:**
- For Sale target: 0 of 10. The gap is as small as the manual draws it.
- The house shot still has its hole: from 43.5 to 46.5 % down the bat the ball hits target 46 (6 of 7 strokes). At 48 and 48.5 % it went in 12 of 13 times, at 49.5
  to 50.5 % 19 of 31, where 11 of the 12 misses hit target 45. (#51: 12 of 17 at 47.5 to 48.5 %, 51 of 65 at 49.5 to 51.5 %.)
- **The right ramp's return is too low at its lower end** (up to 23 at the cup), the left one by about 9. Measured after this build: `right-return-height.md` and
  `left-return-height.md` in the shared notes folder.
- No sound for the motors (crypt door, house diverter, stairs, turret), the shaker, nudging and the tilt bob: the set has no recording.
- The house windows float until the house is built. No art yet.
- No play by Gary was on record here when this was written.

## M6.10 results: installed as #51 (2026-12-22, 12:35 AM)

- **Installed:** r156m610, commit `b74f0ef4c`, sha256 `73049746...72D5` (the cabinet's file has the same hash). Load check pass: ROM running,
  0 script errors.
- **Tested:** r155m610, the same table with the test harness (spec and generator hashes equal), with real randomness. VPW physics on, no script errors.
- **Suite** (`build\r155m610\suite1\suite\report.md`): 14 of the 17 required shots pass, 3 fail. Of the two that are not required, the left ramp
  backhand was made and the right ramp backhand was not. All 24 plunges ended where they should, and all 161 dropped balls found a way out.
  The later runs are on the same build.

| Shot (real strokes) | Aim, down the bat | Suite | Later runs |
|:--|:--|:--|:--|
| Left orbit: 32, top lane, pops, back at a flipper | Right, 76 % | **1 of 5** (5 of 5 into the pops) | 8 of 12 (11 of 12 into the pops, `proofA`); together 9 of 17 |
| Right orbit, gate open: 81, 83, 32 | Left, 82 % | 8 of 10 | |
| Right orbit, gate left to the game | Left, 81.5 % | 8 of 10; the game opened it for 7 | Gate shut, into the top lanes: 5 of 8 (suite and `proofA`) |
| Left ramp | Right, 68 % | 7 of 10 (2 of 10 at 69 %) | |
| Right ramp | Left, 66 % | 6 of 10 | |
| House, not lit: down the left orbit | Right, 50 % | 35 of 46 | |
| House, lit: held, then 63 and the pops | Right, 50 % | 8 of 9 | |
| Garage target 38 | Right, 60 % | 8 of 10 | |
| Garage lock, target down | Right, 60.5 % | 5 of 5 | Three balls let go in 5 of 6 releases (suite, `garageA`, `garageB`) |
| Crypt | Left, 71 % | 6 of 10 | |
| Crypt backhand | Right, at the pivot | 6 of 10 | |
| Trunk targets 25, 26, 27 | Right, 86, 83.5, 81 % | 4 of 5, 6 of 10, 6 of 10 | |
| Right bank, target 90 | Left, 88 % | 6 of 10 | |
| Trunk lock, lid open | Right, 68 % | **Not judged**, see below | 7 of 9 games (`proofB`) |
| Plunges: soft, top lanes, back door, full | Pull to 47, 51, 54, 62 | 6 of 6 each | |
| For Sale target 68 | Left, 57.5 % | **0 of 10** | |
| Left ramp backhand (not required) | Left, 9 % | 7 of 10 | |
| Right ramp backhand (not required) | Right, 20.5 and 21 % | 0 of 20 | |

- **Feel items** (`pfon1`, `pfoff1`): tap pass 10 of 10 (90 ms) and live catch 10 of 10 with VPW on, live catch 0 of 10 with it off. A ball let go
  on the ramp crosses the held bat to the other flipper 5 of 5 on each side. A trapped ball comes to rest 12 of 12: a slow one after 0.6 to 1.4 s,
  a faster one after 4.5 to 4.8 s.
- **Cups:** from the cup to the inlane switch 0.36 to 1.05 s on the left (33 balls, middle 0.47), 0.33 to 1.01 s on the right (14 balls, middle 0.37).
  Three real machines: 0.44 to 0.75 s and 0.37 to 0.65 s.
- **Lights** (`suite1`): 156 of 156 parts lit, none out of place. The skill shot flash (183) came after 4 of 4 real plunges into a top lane, the
  trunk flash (187) at 9 of 9 lid openings (`proofA`, `proofB`).

**Known bad or open in #51:**
- **A left orbit often drains after the pops:** 7 of the 16 that got there rolled between the bats, and so did 2 of the 4 skill shots. The corner of
  `RightBankBlockTop` stood 2.2 into the right orbit's lane and turned every slow ball toward the middle. Ours crossed y 1600 at x 471 to 487;
  on video 9 of 9 reach the right flipper (video R18 in `rules.md`, 1120 to 2748 s). They cross it at 562 to 594 (8 balls), on a second machine at 578 to
  596 (R17, 4 balls). Read from the ball's outline; a first reading of 536 to 593 had followed the bright streak on the ball. Fixed for M6.11
  (`72660556c`), not in #51.
- For Sale target: very hard, 0 of 10. The gap is as small as the manual draws it.
- The house shot has a hole at 44.5 to 47 % down the bat: the ball hits target 46 (0 of 3 here, 0 of 15 in rs40-aims). From 47.5 to 51.5 % it went in
  62 of 86 times. rs40-aims had put the hole up to 48 %; this build made 12 of 17 at 47.5 to 48.5 %. Of the 65 counted shots 51 went in, 10 hit 45 first
  and 4 hit 46.
- The house windows float until the house is built. There is no art and no mechanical sound.
- No play by Gary was on record when this was written (2026-12-22, night).

**Two failures were the test's, not the table's:**
- **Trunk lock in the suite:** five tries in a row met a shut lid. The game was in a multiball, and then it never opens the lid. `proofB` starts a new game
  for each try. Of its nine shots one was weak and never reached the ramp; one locked its ball, but another ball in the pops closed switches in
  between, so the report doesn't count it.
- **The sixth garage release:** the test had moved a held ball out by hand, so the game missed one.

**Better than in #50:** a left ramp ball crosses a held left flipper (it drained), the bank targets are as wide as drawn, and the skill shot flash is
proven with a real plunger.

## M6.10: left ramp entrance and garage mouth as drawn (2026-12-21, in #51; test builds r130lh with the raised flippers at 70, r134le with them at 74)

The left ramp's entrance and the garage mouth are the same spot. Up to M6.9 three walls there were ours, not the machine's. Now both sides follow p38, p17 and the LE photo, which agree.

| Part | Up to M6.9 | Now, as drawn |
|:--|:--|:--|
| Right side (`LeftRampGuide`, new) | Open, plus an invisible wall on the entry plate down to 263,651 | Steel guide from 249,425 to 266,550, foam pad ending at 257.8,596.2 / 269.5,594.0 |
| Left side (`LeftOrbitLowerGuide`) | Ended at y 605; a second wall (`LeftOrbitRampWall`) ran on to 150,690 | Steel guide to 126,635, foam pad ending at 130.0,647.7 / 141.0,644.8. `LeftOrbitRampWall` is gone |
| Entry plate (`LeftRampFlap`) | Invisible 30-high walls on both sides (M4, r42: a ball climbed the bare edge and jumped 36) | Bare plate (5.18 on p48) |

The "blue target near 120,630" of older notes is the left foam pad.

**How sure:** the pads come from p17 vector lines (16671/16672 and 16674), good to about 2 units; the guides' edges from the p38 raster, about 2 units. The height (60) is an estimate. The bounce is the steel guide's (0.4); foam is not measured and probably softer.

**Garage, real right-flipper shots, raised flippers at 70 as in M6.9.** Counted: shots that reached the mouth with the drop target down. Left out: the shot that dropped the target, and shots knocked off line in mid-table.

| Down the bat | M6.9 (r125m69: `garageA`-`C`, `suite1`) | M6.10 (r130lh: `garage1`-`3`) |
|:--|:--|:--|
| 59.5 % | not shot | 5 of 6 |
| 60 % | 0 of 1 | **16 of 18** |
| 60.5 % | 3 of 3 | 2 of 6 |
| 61 % | **20 of 24** | 2 of 6 |

- At its best aim the drawn mouth locks as often as M6.9's. The best aim moved from 61 to 60 %.
- The opening is still narrower: 96 units across the path for a ball of 50, 1.9 degrees of aim, against 111 and 2.9 (computed on straight paths). Shots at 60.5 and 61 % that cross y 800 at x 317-325 hit the right pad; M6.9 let those in.
- The first try of the drawn right side (r122gm, target 45 still 43 wide) locked 5 of 8 at 60 %. Target 45 at its drawn width lets in the shots that cross at x 363-368.
- Three-ball release: 3 of 3 games, all three balls out in 5.0, 6.5 and 6.6 s.

**The same with the raised flippers at 74** (`62a672587`). r132e74 has M6.9's mouth and the 74 bats, r134le the drawn mouth and the 74 bats. The first two rows are the same shot lists on both builds, run at the same time on SERVER.

| Shots that reached the mouth, target down | M6.9 mouth (r132e74) | Drawn mouth (r134le) |
|:--|:--|:--|
| Shot list 58-61 % (`mouthctl1`, `mouthnew1`) | 11 of 16 | 15 of 20 |
| 60.5 % x18 (`mouthctl2`, `mouthnew2`) | 10 of 13 | 6 of 11 |
| Both lists | 21 of 29 | 21 of 31 |
| 59 %, all runs | 3 of 4 | 8 of 9 |
| 60.5 %, all runs | 10 of 13 | 6 of 11 |
| 61 %, all runs | 4 of 6 | 15 of 21 |

- Both mouths lock less often at 74 than at 70: M6.9's 21 of 29 (was 20 of 24 at its best aim), the drawn one 21 of 31 (was 16 of 18). So the bats lower both. At 74 the two are too close to tell apart on these counts.
- The drawn mouth is the tighter one on the left, as drawn: M6.9's still locks balls that cross y 800 at x 321-332; on the drawn one most of those hit the right pad.
- Three-ball release at 74: 5 of 5 games on r134le, all balls out in 3.6-6.5 s.
- Left ramp at 74: 66-68 % (21 of 24 shots that closed 34 went over the top, all positions). Left orbit: 75-78 %. Trunk at 67 %: 5 of 7 games; in the other two the ball left the bat 2.5 degrees further right and hit the right pad, with the lid open.
- The suite's aims are not changed: the raised angle is still being chosen (72-74), and every aim moves with it.

**The other shots past this spot (r130lh):**

- Left orbit, 77 %: 5 of 6 go 32, 64; the sixth hit target 26 on its way up.
- Left ramp and trunk, 69 %: 14 of 16 normal flips went over the top (34, 35), against 26 of 37 in M6.9. Three weak flips (speed off the bat 43-45 instead of 50-56) hit the left pad. Trunk: with 25-27 closed first, one real shot locked a ball (28) in 8 of 8 games (`trunk2`), and in `trunk1` two balls locked (28, 29) and both came out.
- Pads: 13 placed balls (10 at the left pad and the plate, 3 down the orbit lane) and, on r122gm, 19 at the right pad. None stuck. The highest hop off a pad or the plate's edge was 25, by a weak flip (`trunk1`).

**Still open:** measure again after the bat's scatter and flipper angle work (M7): one setting spreads shots over about 40 units at the mouth, as wide as the opening. A softer pad would change where a missed ball goes, not the width.

**Question for Gary:** the garage opening is tight on purpose: about 1.9 degrees of aim as the manual draws it (2.9 in M6.9). Does that match the real machine?

## M6.10: right ramp at its measured height and place (2026-12-21, in #51, test builds r140rr-r145rr)

Our right ramp was about 35 too high, and its U stood too far up the table. Both are measured now: the scale drawing p48, and the photos cf9b4a57 and 0109e8ae solved together (the records session's cameras, `left-ramp-height.md` in the shared notes folder).

| Part | Up to M6.9 | Now | Source |
|:--|:--|:--|:--|
| Floor at y 567, y 457 | 27, about 69 | 34, 83 | Film-strip holes on the floor in both photos: 34 at y 581, 61 at y 520, 84 at y 457 |
| Top of the U | 125, at y 319 | 91, at y 391 | p48 floor line 88 to 92; photos 93 at y 420 |
| Return | 123 to 115 | 91 at y 568, 88 at 866, 85 at 1209 | p48 |
| End piece | Dives from 115 to 70, then an invisible slide | Level at 85 to 82, then a cup with a hole | p48; cup from p17 arc 7327 |
| Width before the U | Narrows to 64 | About 103, then narrows to 56 round the bend | Both rims in the photos, 158 high; the outer one is one arc (centre 755.5,526, radius 178.6) and meets p17's wall line within 1.5 |
| Walls on the return | 62 | 62 beside the U, 30 from y 640 down | p48 |
| Cover plate over the U (`RightRampCover`) | None | Underside at 156 | Its screws read 160 to 161 |
| Lower pop | 90 high | 75 | It stands under the U, whose floor is 83 to 86 there |

**Corrected 2026-12-22:** the return row is wrong below the U. p48 gives heights only near its anchor points. The floor rises from 96 at y 568 to 105.5 at the cup
(`right-return-height.md`, shared notes folder). #51 and #52 still have the low return.

**Estimates:** the inner rim right of x 772 (hidden by the crypt roof, drawn smoothly), the cover's underside, the cup's bounce (0.1), and the last piece narrowed to 51 to centre the ball. The real channel has a rounded floor that does that; ours is flat.

**Tests (SERVER, raised flippers at 74, no script errors):**

| Check | Result | Build |
|:--|:--|:--|
| Left flips, 63 % | 8 of 10, 6 of 6, 5 of 6. Every ball that got onto the ramp went over; the misses passed left of it or were hit in mid-table | r142rr, r144rr, r145rr |
| Right flipper backhand, 10 % | 3 of 15 (Gary: about 1 in 10 on the real one). At 0 and 15 % none of 6 | r144rr, r145rr; r142rr |
| Drop through the cup | 5 of 5 placed balls fall straight through and close 5 | r145rr |
| Ramp ball onto the held right flipper | 6 of 6 cross to the left flipper | r145rp |
| Right orbit under the return, 82 %, gate opened by the test | 10 of 10: 81, 83, 32 | r145rr |
| Left orbit into the pops, 76.5 % | 5 of 5; the lower pop fires under the ramp | r145rr |
| Balls started under the U, the chute and the return | 8 of 8 roll out | r145rr |

- **Backhand:** the four tries on r142rr all went over, the next fifteen only three times. At the same 10 % the ball leaves the bat at 43.5 (over) or 39.6 (passes left), so the bat decides, not the ramp.
- **Switch 5 comes about a second later than before**, because the ball stops in the cup. A test that lifts the ball off soon after 71 misses it.
- **Collision picture** (`colliders/final`): no open wedge between the ramp pieces, and nothing pokes through where a ball can touch. The crypt box stands 7 above the floor at 685,535, 5 inside the ramp's edge; a ball there keeps 20 away and would need 18.
- `shot:by the crypt` (660,520) fails by design: no ball fits into that pocket.

## M6.10: house stairs at their measured height (2026-12-21, in #51, test build r152hs)

The house stairs were 20 too low and 8 too narrow. The heights come from the scale drawing 5.30 (p54; `estimated-heights.md` in the shared notes folder, plus or minus 3), the width from the drawn rails (p17 16568).

| Part | Up to M6.9 | Now | Source |
|:--|:--|:--|:--|
| Foot | Starts at y 415 | A bare steel flap from y 447 (`HouseRampLip`), side walls from y 431 | 5.30 side view; p17 |
| Floor | 0 to 75 | 9 at y 415, 83 at y 145, 95 from about y 100 | 5.30 side view |
| Width, foot and top | 88, 68 | 96, 70 | p17: 370.2 to 454.9 at y 302-312, 377.5 to 473.9 at y 423-433 |
| Side walls | 50 | 56 | 5.30 |
| Landing (`HouseTopPlate`) | One plate, 75 high | Flat part 95 high, x 372 to 437 | 5.30 end view |
| Landing's left side (`HouseTopWing`) | Part of that plate | Bent down from 95 to 71, y 29 to 80 | 5.30 end view |
| Plate left of it (`HouseLowPlate`) | Taken for the landing | Its own plate, 66 high | p38 draws it, but it is not in 5.30. Height estimated |
| Ceiling (`HouseRoof`) | 140 | 152 | 5.30: 56 above the landing |
| Diverter blade | On 75 | On 95 | Stands on the landing |
| Stairs lifted | Tip 55 | Tip 55, turned about the shaft at y 147; the flap goes with them | The real lift is not measurable; one ball fits under |

The left bracket and the left wing reached 2 to 3 into the wider stairs; their edges are on the drawn rail line again.

**Tests (SERVER, raised flippers at 74, no script errors). "Over" = the ball got past the top of the stairs.**

| Check | New stairs (r152hs) | Old stairs (r145rr) |
|:--|:--|:--|
| Right flips through the middle, 42.6 to 44 % | 18 of 18 over | 10 of 10 |
| Right flips along a rail, 42 and 44.8 % | 10 of 11 over | 12 of 12 |
| Right flips at 41.4 % | 2 of 3 over; one hit target 46 first | Not tried |
| Left flips, 38 to 42 % | 12 of 15 over; the three misses hit target 45 before the stairs | 14 of 15; same miss |
| Lit house, real flips | 12 of 12 locked (54), let go by coil 15, over 63 into the pops | 13 of 13 |
| House not lit, real flips | 30 of 30 left over 32 and down the left orbit | 19 of 23; four fast ones never closed 32 |
| Weak shot, placed | 2 of 2 roll back down | |
| Slow balls that just reach the landing, placed | 11 of 11 cross it, none stays | |
| Back door, placed | 3 of 3 into the cellar and out | |
| Stairs lifted by the ROM (48 closed first), placed, 7 of them at flipper speed | 15 of 15 under them into the cellar and out | |
| Right orbit under the landing, left flips 82 %, gate opened by the test | 6 of 6: 81, 83, 32 | 10 of 10 |
| Left orbit under the landing, right flips 76.5 % | 5 of 6 on to 64; a weak one (speed 10) rolled into the back door | 5 of 5 |

- **Aim at 72 degrees, with the corrected flipper trigger (lesson 90): 50 %** (49 to 51 % went in 15 of 15, `rs40-aims`). The rest of this section was measured at 74 with the
  old trigger: 43 % down the right bat was the middle of the stairs. At 42 % the ball rubs the right rail, at 45.6 % it hits target 45.
- **Speed is not the limit.** A centred flip is still at 32 to 35 half way up and about 16 on the landing. A placed ball needs about 30 at y 800 to get over; the flips pass there at 47 to 48.
- **Why the width mattered:** r151hs had the new height with the old width. A 42 % flip hit the end of the right rail there and lost half its speed: 8 of 10 over.
- **One 42 % flip came back from the top:** it ran up along the right rail and met the end of the diverter blade (415,72) head on. The blade is where it was in M6.9.
- **Early coil 15 in a test:** when the test holds the ball in the cradle too long, the ROM starts its ball search and fires all the lock coils, the house's too. It is not the stairs.

## M6.10: For Sale target, measured (2026-12-22, nothing changed)

This backs the entry under "Right as they are, not bugs" (M6.9 results) with the manual. **The manual draws the gap as small as ours.** A ball (50 wide) from the left flipper has to pass right of target 46 and left of the foam pad at the
right ramp's mouth (`RightRampPad`). "Room" is how far its centre may be off, measured where it crosses y 660. Computed the same way for each source:

| Source | 46 ends at | Pad's corner | 68's front edge | Room | Aim |
|:--|:--|:--|:--|:--|:--|
| Our table | 510.2 | 550.5, 628.1 | 2.0 before the spec's line | 12 | 0.66 degrees |
| Manual p17 (vector) | 510.3 | 550.5, 628.1 | 2.7 | 12 | 0.66 |
| Manual p38 (raster, 1 pixel = 2.3 units) | 511 | 550, 629 | 3.8 | 11 | 0.60 |
| LE overhead photo (physics session) | 513.4 | 549.9 | not read | 9, give or take 4 | 0.48 |
| Photos `cf9b4a57` and `0109e8ae` solved together | 513.2 | 549 to 551, 625 to 628 | 5.3 | 9 | 0.5 |

- **All parts agree within about 3 units, and every source gives the same room or less.** So nothing was moved. 68's face a little further forward would gain
  0.4 at most, because 46's corner stands in front of it.
- **The For Sale sign is not in the way** (5.29, p54): it stands on the plastic behind the target (-32), and p17 and p38 draw it at y 350, behind
  the target's face (y 391 to 435).
- **Where real shots go.** 1,854 logged left-flipper strokes in 52 builds with today's pad and targets, by the ball's centre at y 660:
  - up to 507: target 46 (80 of 80 from 468 on);
  - 510 to 519: target 68, 29 of 29;
  - from 522: the pad. In the 3 units at each edge it goes either way.
- **Why even a perfect aim misses often:** shots from one spot on the bat spread by about 19 units there (sd, 103 strokes at 56 to 61 %, flippers at 72), and
  1 % down the bat is 10 units. A gap this size then takes at most about 1 in 4. The right ramp has about 48 units, 2.7 degrees.
- **Hits, flippers at 72:** 59 %: 5 of 19, and 3 of 5 in the physics session's run. All strokes from 56 to 62 %: 17 of 104. The suites: 2 of 10 (M6.9,
  flippers at 70) and 0 of 10 (r155m610, which aimed at 57 to 58.5 %).
- **Most hits on 68 are not aimed.** In the r155m610 runs it closed 48 times, 39 of them right after a pop bumper: balls on their way out of the pops.
- **Not measured:** the foam. Real foam gives a little, ours doesn't, and each unit it gives adds one unit of room.

## M6.11: the lane under the spinner (2026-12-22, in #52 with r157ln's edge; r162pl, with the plate's edge exactly from p17, came after it)

A ball that left the pops on the right, past switch 81, ran between the bats every time: 16 of 16 on M6.9 and M6.10. A step in our own wall did that.

- **Cause:** the top corner of `RightBankBlockTop` (862,879) stood 2.2 into the lane, past the face of `ShooterFlap`. A slow ball rolls along the flap; when its
  middle was 25.0 from that corner, its path jumped from 14 to 45 degrees left.
- **Drawn:** one smooth line from the flap into the plate and on down to the sleeve post (p38; p17 16836: 803.8,1007.1 -> 785.6,1045.6; the LE photo
  shows the same slant). Ours also ended 20 short, at 797,1027.
- **Now:** corner flush with the flap (864.6,877.6). r157ln had one straight edge to 783,1049; r162pl takes p17's points (831.5,951.2 / 803.8,1007.1 / 785.6,1045.6), so the
  last piece, where the ball leaves, leans 0.473 instead of 0.495.

| Ball down the lane at its real speed (9 per 10 ms at y 800) | x at y 1400 | x at y 1700 | x at y 1750 |
|:--|:--|:--|:--|
| Old wall (r152hs), 10 placed balls | 539 | 425 to 439 | 413 to 431: between the bats |
| New wall (r157ln), 10 placed balls | 603 to 606 | 509 to 510 | 488 to 489: at the tip of the right bat |
| New wall, real left orbits, right flipper 76.4 and 76.5 % | 602 to 610 (14 of 16 took this lane) | not logged | not logged |

All on the cabinet at full game speed (`ln157c`, `ln152c`), no script errors. Right orbits up the same lane, left flipper 82 %: 5 of 5 (81, 83, 32).

- **It reaches the right bat, as on the real machine.** Counted by the suite report (where a ball first meets the bats after 81): 17 of 17 to the right flipper on r157ln,
  1 of 38 on r155m610. On video 9 of 9 (R18, `launch-and-right-orbit.md` in the shared notes folder). If nobody flips, ours rolls off the bat's tip and drains.
- **How many balls come this way:** 36 of 104 on r125m69 and 41 of 95 on r155m610 (35 and 43 %), the others right of the house. On video 6 of the 11 followed
  house balls went down the right side (rules.md V5). So the pops are not the problem.
- **Against the real ball** (outline on single frames, two machines, `launch-and-right-orbit.md`; speeds in units per s):

| | R18 (5 balls) | R17 (5; 4 at y 1600) | r157ln (24) | r162pl (16) |
|:--|:--|:--|:--|:--|
| x at y 1000 | 778 to 782 | 781 to 786 | 780 | 779 |
| x at y 1200 | 694 to 698 | 696 to 704 | 687 | 692 |
| x at y 1400 | 624 to 626 | 631 to 646 | 611 | 619 |
| x at y 1600 | 562 to 564 | 578 to 596 | 543 | 554 |
| Sideways, y 1000 to 1200 | 446 to 513, both machines | | 516 | 499 |
| Down, y 1000 to 1200 | 1,050 to 1,195, both machines | | 1,117 | 1,142 |

- **r162pl** (SERVER, `pl162a`, no script errors): 8 of 10 real left orbits took this lane, all on the new line; right orbits 5 of 5. Neither machine leans. An earlier reading (762 at
  y 1000, 17 % slower) was wrong and is withdrawn.
- **The left lane stays as it is:** real balls leave it at 0.32 (R18) and 0.27 (R17, one ball) sideways per unit down, ours at 0.24.
- **Higher up** the real ball comes off the start of `ShooterFlap` (near y 650) and runs about 20 left of ours at y 700 to 800, then level by y 950. Ours lies against the flap. An
  edge of 1.4, 2.1 or 3.2 units at the flap's hinge (y 675, where p38 draws a crosspiece; r161f2, r161f3, r161f45) was tried and dropped: it turned only the balls that
  rolled right against the wall, and with 1.4 and 2.1 some no longer reached the right bat.
- **Other steps of this kind:** `check_wall_steps.py` finds 7 more on the table. In the logs of r125m69 and r155m610 real balls turn at three of them. The garage lane (249,425; 1.3
  units) turned 17 of 44, but the six fast balls that came with target 38 down on r155m610 all locked, so it stays. The other two (292,167 and 85,840) turned 3 balls between them.

## M6.11: the crypt kick-out as measured (2026-12-22, in #52, test build ck1)

The crypt kicker's hood was a guess in height. It is now as two photos show it (`estimated-heights.md` row 4 in the shared notes folder, `hood.py`; both heights within 5).

| Part | Up to M6.10 | Now |
|:--|:--|:--|
| Sill the ball leaves over (`CryptKickerFloor`) | 60 high, at x 798 | 76 high, at x 807; its near corner is cut back to 827,1091 |
| Side panels (`CryptKickerHoodN`, `HoodS`) | 115 high | 137, up to the top plate; the south one starts at the end of the sill |
| Top plate (`CryptKickerHoodTop`) | None | Underside at 135, so 9 over the ball |

**Test:** a ball set down behind the crypt door, so that the game sees 86 and fires its own coil 17. VPW physics on, real randomness, no script errors.

| | Before (ck0, SERVER) | After (ck1, cabinet) |
|:--|:--|:--|
| Balls in, kicked out, left at the hood | 12, 12, 0 | 12, 12, 0 |
| Leaves at, speed | 60, 34.9 | 76, 34.9 |
| First touches the playfield | 513,1083 | 462,1087 |
| Bounces up to | 4 | 5 |
| First target | 26, 12 of 12 | 26, 12 of 12 |

- So the ball lands about 50 further out and rolls the last 330 to the trunk targets, as rules.md says (coil 17, then one of 25, 26, 27).
- **Every kick is the same**, because the lock has no spread. The real kicker is not exact (rules.md, section 3), but no source says by how much.
- Not measured: the kick's speed (35, chosen in M6.8) and the direction inside the hood. No collision picture was taken of this build.

## M6.11: the trunk's lucky bounce (2026-12-22, in #52, test builds ck2 to ck4)

**The opening was already right (M6.9).** Checked against three sources; the build follows all three:
- p38 (drawn without ramps) shows it: the steel guide from 104,913 back to 54,1012, the lip with its peak at 100,1010, the sleeve post at 118,1029.
- p17 has the same lip and post as vector lines.
- Stern's photo 89847500 (lid shut): the build's outline, drawn into it with the camera worked out from the inserts, falls on the plate's foot, the eject slot and the post.
- It is 97 wide, from the guide's end to the lip, at the trunk's back end. A ball stays only if it lies left of the lip's peak; right of it the lip slopes back to the playfield.

**What was wrong: the lock also took balls that were on their way out.** It locked anything slower than 6 in the pocket. Now only a ball that comes to rest there locks
(`max_speed` 1, `catch_still`), as on the real table, where the ball has to lie on micro switch 28.

| | Before | After |
|:--|:--|:--|
| Balls at a launch's speed (11.1 to 11.9) in the mouth | 20 of 58 locked, each at 4.6 to 4.8 after its bounce (303 logs, M6.9 and M6.10) | 0 of 14 locked (ck2 to ck4) |
| Lucky balls that roll in (three starts) | Counted up to 125 times each (lesson 93) | 24 of 24 locked, each counted once (ck3, ck4) |
| Trunk balls kicked out by coil 11 | 60 of 60 (twelve builds) | 44 of 44, 35 of them lucky or set down in the mouth (ck3, ck4) |
| Real strokes at the trunk targets (R 85.5, 82.5, 81 %) | 0 of 80 in the mouth (the shots at 25 and 27) | 0 of 15 (ck4) |
| Real strokes at the left ramp and trunk lock (R 68 %) | 0 of 73 in the mouth | 0 of 13; 9 balls went through the open lid, all 9 kicked out (ck4) |
| Balls left lying in or at the mouth | One (ck1) | None |

- **How rare it is:** of 2,249 real strokes in twelve M6.9 and M6.10 builds, 2 ended in the mouth. Of 185 launches that came round, 7 did, 6 of them by way of the right slingshot.
  On video, 0 of 22 real full launches did (`launch-and-right-orbit.md`, shared notes); there the player had the left bat up.
- A slow ball (3.7) that comes down right of the lip's peak rolls out again (5 of 5 on ck3 and ck4). That follows from the drawn lip; no source shows such a ball.
- Not tested: a launch round the orbit onto a raised left bat, and the pre-install suite.
- The list, to run again: `'lucky a: 190,960 -8,1 roll 1 x4','lucky b: 190,940 -7,1.5 roll 1 x4','lucky c: 170,930 -4,2 roll 1 x4'` must lock (28, then 29);
  `'mouth a: 342,1197 -9.1,-10.6 roll 1 x4','mouth c: 338,1197 -9.1,-10.6 roll 1 x4'` must not.

## M7.1: the right return at its measured height (2026-12-22, test build r182rr; control r182c0 = the same table with the old return)

The return was too low in its lower half: the real one rises from 96 at the opto to 105.5 at the cup, ours fell from 91 to 82. Three sources agree within 3 to 4
(`right-return-height.md` in the shared notes folder).

| Place | Old floor | Now |
|:--|:--|:--|
| End of the climb to the U's top (y 457 to 391) | 83 to 91 | 83 to 93 |
| Over the U (y 391 to 507) | 91 | 93 to 95 |
| y 507 to 640, opto 71 at y 567 | 91 to 90.3 | 95 to 98 |
| y 640 to 1209 | 90.3 to 85 | 98 to 103.5 |
| y 1209 to the cup | 85 to 82 | 103.5 to 105.5 |
| Cup's top edge | 112 | 135.5 |

- **Wings -36 and -37 are drawn from `looks-ramps.json`,** with their prints, domes, lamps and screws. `looks-plastics.json` skips them and only gives their heights to other files. Both
  files are changed: 132 and 135. Wing -36 now stands where p17 draws it; its place had been read from the photo at the old height, 10 too far up the table.
- **Tests on the cabinet, no script errors:**

| Check | New | Old |
|:--|:--|:--|
| Left flips at 66 %, 12 each: balls that got onto the ramp and went over | 6 of 6 | 8 of 8 |
| The other shots | 6, all hit target 74 before the ramp | 4, the same |
| Cup to switch 5, ramp shots (real 0.37 to 0.65 s, middle 0.47) | 0.43 to 0.50 s | 0.33 to 0.44 s |
| Slow balls set down at y 510, 800 and 1210 | 12 of 12 roll into the cup | |
| Balls set down over the cup, and 5 off its middle | 8 of 8 fall through | |
| At real speeds (820 to 970 a second at opto 71), opto to cup (real 0.69 to 0.79 s) | 0.70 to 0.76 s | 0.66 to 0.72 s |
| The same, opto 71 to switch 5 (real 1.16 to 1.28 s, middle 1.23) | 1.15 to 1.27 s | 1.08 to 1.15 s |
| Fast balls (30 and 42 per 10 ms at y 700) | 7 of 7 stay in the ring; at 42 they go back up the end once and then drop | |
| Onto the held right bat | 37 of 37 cross to the left bat | |

- **Switch 5 "missing" in a test** (2 balls in each build) is the test's: it had lifted the ball before off that switch, so VPX took the next one for the ball leaving. In play no ball is lifted.

## M7.1: the left ramp's chute as drawn (2026-12-22, test builds r184ch, r185fp; r188pc for the rolling balls)

The chute was drawn from its two ends, narrowing evenly from 110 to 83. p17 draws the two steel walls, and they narrow fast at the bottom and hardly at the top. Laid over the LE
photo and photo 0109e8ae, the drawn right wall lies along the real one. The old edge ran up to 25 right of it.

| y | Old width | Now | Left wall, right wall |
|:--|:--|:--|:--|
| 561 (flap's top edge) | 110 | 126 | 124, 250 |
| 450 (opto 34) | 100 | 98 | 121, 219 |
| 402 | 96 | 86 | 120, 207 |
| 324 | 89 | 69 | 121, 190 |
| 255 | 83 | 63 | 121, 184 |
| 110 (into the U) | 70 | 66 | 120, 186 |

- **Five pieces:** LeftRampChute, ChuteMid, ChuteUp, ChuteBend, ChuteTop. VPX narrows a ramp evenly along its length, so a curve in the width needs several. At every joint both pieces
  have the same place, height, width and direction. Heights are unchanged.
- **Rolling balls (r188pc on SERVER, path logged every 20 ms): 65 of 65 clean.** None stood still for 0.3 s, none left the ramp, none hopped more than 7.

| Ball, five each | Result |
|:--|:--|
| Left and right return, crawling from rest (0.5 per 10 ms) | 10 of 10 into the cup and over the held bat |
| The same at the fastest speed a real shot has there (12 and 12.5) | 10 of 10 |
| The same at twice that | 10 of 10 |
| Up the chute at a real shot's 37 | 5 of 5 round the U, down the return, into the cup |
| Down the chute, crawling from its top | 5 of 5 over all joints and off the flap |
| Up over one joint, slowly, to a stop 20 beyond it and back: y 561, 402, 324, 255, 205 | 25 of 25 |

- **Backhand (left flipper, 6.5, 8 and 9 %): the bat decides, not the chute.** Balls that leave the bat at 40 or more per 10 ms went over 17 of 17 times on the old chute and 19 of 19 on
  the new one. Slower balls that got into the chute: 4 of 8 and 3 of 10. The rest, 5 and 11, were slow too and missed the ramp. The plain totals (21 of 30 old, 22 of 40 new) only count
  how many strong flips a run happened to have.
- **Real shots on the M7.1 table (r189m71, both returns and the chute in it) on the cabinet, no script errors:**

| Shot | Result |
|:--|:--|
| Left ramp, right flipper 68 % | 10 of 10 to switch 2 |
| Left ramp backhand, left flipper 9 % | 7 of 10; the other 3 passed right of the ramp |
| Trunk lock, lid open, right flipper 68.1 % | 5 of 5 |
| Right ramp, left flipper 66 % | 5 got onto the ramp and all 5 reached switch 5; the other 7 hit target 74 first |
| Left orbit under the return, 76.5 % | 5 of 5 |
| Garage, 60.5 % | 4 of 5 went in, and all 3 locked balls came out |
| Cup to switch 2, forehand (real 0.44 to 0.75 s) and backhand | 0.41 to 0.47 s, 0.36 to 0.40 s: quick |
| Cup to switch 5 (real 0.37 to 0.65 s) | 0.34 to 0.49 s |

- **The test's garage lock box has no height:** a backhand that stopped on the ramp at 147,272 (107 high) was logged as "LOCK garage in". It was never in the lock.

## M7.1: the left return at its measured height (2026-12-22, test build r183lr)

About 9 too low by the trunk; the cup's floor was right. Three side photos of three machines and both overhead photos agree within 3 to 4 (`left-return-height.md` in the
shared notes folder). Both ramp ends stay where p17 draws them.

| Place | Old floor | Now |
|:--|:--|:--|
| Under the U's exit (y 110) to y 1000 | 118 to 115 | 120 to 124 |
| By the trunk, y 1000 to 1280 | 115 to 114 | 124 to 123 |
| y 1280 to the cup | 114 to 102 | 123 to 104, its rim level, so the end piece is 50 deep |
| Cup's top edge | 132 | 155 |

- Wings -34 and -35 stand at 154 and 155, with their prints, domes, lamps, screws and posts. `looks-hardware2.json` has the same posts once more, thinner; its tops follow by hand.
- **Tests on the cabinet, no script errors:**

| Check | Result |
|:--|:--|
| Right flips at 68 %: up the ramp, over the return, switch 2 | 12 of 12 |
| Trunk lock, lid open, right flips at 68.1 % | 6 of 6 |
| Left orbit under the return, right flips at 76.5 % | 6 of 6 pass under it without a touch |
| Slow balls set down at y 130, 600, 1010 and 1290 | 16 of 16 roll into the cup |
| Balls set down over the cup, and 5 off its middle | 8 of 8 fall through |
| Faster balls: 9 per 10 ms at y 150, 30 and 42 at y 700 | 12 of 12 stay in the ring |
| Ramp ball onto the held left bat | 10 of 10 cross to the right bat (all 46 placed balls do) |
| Cup to switch 2, ramp shots (real 0.44 to 0.75 s, middle about 0.5) | 0.43 to 0.49 s: at the quick end |

## M7.2: the moving parts can be heard (2026-12-22, in #54; test builds motsnd1, motsnd1q)

The motors and the trunk lid had no sound of their own. No free recording of a gear motor on its own was found (`references/sound-sources.md`), so `make_motor_sounds.py` calculates them:
a 24 V gear motor, a 5 V mini gear motor (each: start, run, stop) and a lid's clunk. **Nobody has listened yet.** The numbers in that script are estimates of typical small motors.

| Part | Driven by | Sound | Which motor, and from where |
|:--|:--|:--|:--|
| CryptScoop (crypt door and skull) | Motor 0 | `motor` | 24 V, 12 turns a minute, clutched (manual p56, 5.34) |
| HouseStairs | Motor 2 | `motor` | The same kind (p53, 5.28) |
| HouseDiverter | Motor 1 | `motor` | Not named in the manual: taken as the 24 V one |
| HouseTurret | Motor 3 | `motor_small` | 5 V mini gear motor (p53, 5.27) |
| TrunkLid | Coil 10 | `clunk` | Replaces the small-coil stand-in |

- **They follow the part, not the coil.** A motor hums as long as its place changes. The turret goes by the drawn turret, because the library passes its places in another order. The lid
  knocks when it gets to its end, 0.1 s after the coil. The hum starts within 0.03 s of the first step the table sees, and runs down 0.13 s after the last one (turret 0.08).
- **`replay_sounds.py --check`** has cases for all five: twice there and back, place, loudness against the flipper, standing still, pause, the F12 slider, `DOFGear` = 1 (silent, for a cabinet with
  a real gear motor), and an error in the middle: it stops the hum and is logged once. All pass on motsnd1.
- **On the cabinet** (motsnd1q = motsnd1 with every sound logged and 60 dB down, 150 s at speed 1.00, no script errors, live NVRAM unchanged). Levels as they are in the real table;
  a flipper's up stroke measured -3.7 dB there:

| Sound | Played | On Windows' level meter | Calculated |
|:--|:--|:--|:--|
| Trunk lid opens | 7 times | -14 dB, the 3 times nothing louder played; the other 4 fell into the trunk's kick | -14 |
| Trunk lid falls back | 7 | -20.4 dB, stands out 7 of 7 | -20.4 |
| Crypt motor running | 14 | -26.8 dB (middle), 8 readings alone | -27.5 |
| Turret running | 6 | -34.9 dB (middle), 48 readings alone, none silent | -32.8 |
| Stairs, diverter running | 8, 10 | Never alone: the crypt's motor ran with them. Same file and strength | -30.6 |

- **So they are quiet:** motors 23 dB and more under a flipper, the lid 10 and 17. The game's own loud moments (-27 dB in `sounds-heard.md`) cover the motors.
- Not measured: the frame time with them. In cscript a tick of 10 ms costs about 0.08 ms with one ball and all motors turning, 0.056 before.
- Evidence: `build\motsnd1q\mech1\run0\at.log` (`SNDT` lines), `build\motsnd1q\proof`. To listen without the table: `build\motsnd1\motors-demo.wav`, the motors 20 dB louder than on the table, the lid 10. Never install motsnd1q.

## M7.2: softer flippers at 73, a shorter bat, the waiting ball in its place (2026-12-22, in #54; test builds r175se88, r175se6, r190fp, r198fp)

| | M7.1 | Now | Why |
|:--|:--|:--|:--|
| Bounce while the bat swings (`table.stroke_elasticity`) | 0.88 | 0.6 | Five equal shots leave 0.3 degrees apart instead of 1.5 (middle of 19 aims) |
| Raised angle | 72 | 73 | Nearer to the video (72.8 to 75.8, error about 2); possible only with the softer swing |
| Bat length | 118 | 116.5 | Three real bats end 127.3, 127.6 and 128.8 from the pivot; ours 128.3, the manual's drawing 129.6 |
| Waiting ball, y | 2015 | 1895 (+-5) | The plunger's tip ends at y 1920 (photos and manual p43); the ball had been waiting under the cover |
| Plunger `speed_fire` | 180 | 174 | 120 units less way up; at 180 the top-lane pull went to the back door |

**The angle.** Left ramp backhand, left flipper at 5 to 11 % of the bat, over the top, real randomness, on the cabinet:

| Raised angle | 0.88 | 0.6 | 0.6, by aim: 5, 6, 7, 8, 9, 10, 11 % (of 7) |
|--:|--:|--:|:--|
| 72 | 28 of 49 | 39 of 49 | 7 7 7 7 7 0 4 |
| **73** | 17 of 47 | **32 of 49** | 6 7 6 7 5 1 0 |
| 74 | 16 of 49 | 27 of 49 | 2 7 6 7 5 0 0 |

- By the old rule (nearest to the video with the backhand at about half) 74 would just pass. The video can't tell 73 from 74, so 73 was taken (agreed with the coordinator).
- 5 % is an edge: on the combined table (r198fp, 73) it made 0 of 5, 5.5 to 7 % 17 of 19, 9 and 10 % 16 of 17. So "73 keeps the 5 % aim" did not hold there.
- At all three angles a ramp ball crosses the held bat (10 of 10) and the tap passes work (72: 9 of 9, 73 and 74: 6 of 6). Live catch and cradle with 0.6 were tested at 72 only; the proof run `pfon1` does them at 73.

**The aims** are in `aims-next.json`, each with the stretch that works and its counts. Every aim was measured again on r198fp:
what 118 / 116.5 predicted was up to 2.5 % off, because the angle moved them too (house 49.5, not 52). For Sale now has a good aim: 10 of 10 at 57.5 and 58 % (M7.1's suite: 2 of 10).
Narrow ones: garage 62.5 % (5 of 5; 62 and 63 5 of 8), target 27 at 83 %.

**Right ramp backhand: 22.5 %** (22 to 23 % made 8 of 10 in r206m72's suite with real randomness; 21.5 and 23.5 none). The spec's start of 5 % was wrong for every build since M6.9.
- **It hangs on the direction alone.** The ball goes up when it leaves the right bat between about 2.6 and 3.6 degrees to the right: 21 of 29 tries there, 0 of 72 outside (M6.11, M7.1, M7.2, aims
  of 10 to 40 %, speed 44 and more). To the left of that it passes the ramp, to the right it hits target 74.
- The window is about 8 ms long, as long as the right loop's and the normal right ramp's (8 and 7). So by timing it is no harder than those. Gary says about 1 in 10 on the real one, and on video
  9 of 9 made right ramps came from the left bat (rules.md V12). It stays "not required"; if he makes it too often, that is the thing to look at.

**Plunges** (r198fp, 4 each): 47 back through the spinner, 49 and 50 the same, 51 and 52 top lanes, 54 and 56 back door, 62 all the way round. Speeds at y 900: 12.9, 15.9, 17.7 and
22.4 for 47, 51, 54 and 62 (M7.1: 12.8, 15.9, 18.0, 23.0). Skill shot: 4 of 4 first balls into a top lane, lamp 183 each time.

**The gap between the bats** grows from 91.2 to 93.8 (1.4 mm). One degree of rest angle moves it by 2.2, and the two bats of one real machine differ by 1 degree.

The drawn bats (`looks-hardware.json`, kit `bat`) must have the length of the solid ones; the generator stops if not. Their meshes are in `models/hardware1b-bat1165`.
Evidence: `F:\Spike2\builder\elvira\build\` r175se88 and r175se6 (`cmain`, `ctrunk`), r161se6rr\cfeel, r162se6e73\cbk, r162se6e74\cbk74, r190fp\plunge, r198fp (all tags); every run at game speed 1.00, no script errors.

## M7.2: the outlanes as measured (2026-12-22, in #54; test builds r195a, g, t, m, b and r196ol)

**The fault:** the dividers between inlane and outlane started at y 1485, 64 below the inlane posts. A ball is 50 wide. In 535 test logs 231 different balls went down an outlane, and
86 of them (37 %) had slipped through that gap. The rubber figure (p38) draws the dividers up to the posts, y 1430.

| Part | Was | Now | Source |
|:--|:--|:--|:--|
| Top of both dividers | y 1485 | 1430 | p38, photos |
| Their faces | 83, 100 and 768, 785 | 84, 98.6 and 771.4, 786 | p17 |
| Outer walls beside the outlanes | x 18 and 850 | 23.4 and 845.5 | p17, p38 |
| Outlane posts | y 1327 | 1318, the top one of three holes (1318, 1330.5, 1342) | p38; so it stands in all four overhead photos (LE twice, Premium, Blood Red Kiss) |
| Inlane posts | 88, 1411 and 778, 1411 | 89.5, 1414.3 and 777, 1414.3 | p38, photos |
| Switches 1, 6 / 2, 5 | y 1530 / 1545 | 1497 / 1532, the middle of the drawn slots | p17, p38, photos |

- **The post's hole is the owner's difficulty setting.** Entrance between the rubbers: top hole 89, middle 78 (the manual's drawing), bottom 68; it was 78.
- **Replay on SERVER:** 391 real balls from the logs, each put down at a lane entrance with its own place and speed. The share is of all balls that come to a lane entrance.

| Table | Into an outlane | Share |
|:--|:--|:--|
| Before | 77 of 391 | 12.1 % |
| Only the gap closed | 51 | 8.0 % |
| **As built, top hole** | **54** | **8.7 %** |
| Middle hole | 52 | 7.8 % |
| Bottom hole | 42 | 7.1 % |

- All four moved switches close: 24 of 24 balls, six per lane. How it was measured: `outlane-check.md` in the shared notes folder.
- **It also cures the lost ball of r194m71:** a ball that rolled off sideways under the right ring went through this gap into the outlane. Replayed with the divider closed, 5 of 5 reach switch 5.

## M7.2: the trunk's back guide and the lifted stairs (2026-12-22, in #54)

- **`TrunkBackGuide`** stood 5 to 9 too far right between y 942 and 978. It now follows the plate as measured in four photos: 101, 924.5 to 78.6, 951 to 62, 974. Below that the trunk hides it, so
  the end point 54, 1012 stays. A ball in the trunk's mouth now rests at 85, 987 (was 96, 985), so `TrunkMouth` moved to 85, 986. The drawn slot's middle is 84.5, 982.5.
- **The mouth holds a slow ball now.** In the wider pocket the `lucky a` ball turned back right over the eject slot and rolled out again at about 1 per 10 ms (r202: 0 of 5 locked). The slot is 9 to 10
  wide in the wood (p38: 75, 992 to 96, 970), so on the machine a ball that slow stays in it. Our floor is flat, so the lock takes a ball under 1.5 there (`catch_speed`). Tested on r203: lucky a, b
  and c lock 12 of 12 and are kicked out 12 of 12; mouth a and c (balls on their way out) 0 of 8 locked. On r202, targets 27 and 25: 4 of 4 and 3 of 4; trunk lock with the lid open: 4 of 4.
- **`HouseRampStairsUp`**: 75 at the foot and 82 at the top (was 55 and 83, an estimate). Measured in Stern's film: `stairs-up-height.md`, notes folder of server-vpxbh-main. Balls under the lifted stairs into the cellar: 8 of 8, four at
  flipper speed and four slow (r202).

## M7.2: the rings at both ramps' ends at their drawn places (2026-12-22, in #54; test builds r200a and r200c, r201a and r201c)

On r194m71 a soft right ramp backhand came back out of the ring in 3 of 24 tries, up to 80 units up the ramp, and dropped about a second later. The height was right (the rim stands 30 above the
floor, as measured) and so was the bounce. The **place** was wrong: our end piece bent by 3 degrees just before the ring, and the ring stood 4 further down the channel than drawn. A fast ball met the
round wall off its middle, ran round it and left through the open side at up to 12 per 10 ms.

| | Was | Now (p17: four concentric arcs each) |
|:--|:--|:--|
| Right ring's middle | 737, 1452 | 739.7, 1449.3 |
| Right end piece | bends just before the ring | straight along the middle of the drawn channel |
| Left ring's middle | 137, 1445 | 132.8, 1445.8, turned 10 degrees to face the channel |
| Left end piece | up to 4 too far left, meets the ring at 10 degrees | the middle line of the drawn channel |

- **Right ring, replayed on SERVER:** the nine real backhands of r194m71 that got up the ramp, each with small changes, 63 balls. 57 reached the ring.

| | Back out by more than 10 | By more than 40 | Opto 71 to switch 5 |
|:--|:--|:--|:--|
| Before | 23 of 57 | 7 | 1.08 to 1.69 s, middle 1.18 |
| Now | **0 of 57** | 0 | 1.07 to 1.28 s, middle 1.13 |

- Real balls do bounce back now and then, but only for about 0.2 s (once in 9 right and once in 6 left ramp shots on video).
- **Placed balls don't show this fault.** 78 balls started right before the ring, with every mix of speed along and across, all fell through. The likely reason is the side spin a ball picks up in the U-turn, so
  a test of the ring has to start in front of the ramp.

## The test's garage lock ignores balls on the ramp above it (2026-12-22)

A ball that stopped on the left ramp over the lock's box was logged as "LOCK garage in". The box has a height limit now (`lock_watch.max_height`, default 30). Twelve balls that stop there: the old
script logged 11 of them, the new one none. All 7 real garage locks of the same test were still seen and let go (r195k, r198old, r198new).

## After M7.2: the openings between the parts (2026-12-22, on paper; nothing changed yet)

**Left orbit entrance: it is right.** The missed shots touch the foam pad on the end of `LeftOrbitLowerGuide`, at 130, 648. The pad lies where p17, p38 and both overhead photos have it, and so does the
outer wall opposite (p38 and photos; p17 doesn't show it). The opening is 80 wide, on the machine too.

- **What decides is how far the ball passes from the pad.** 162 logged shots at 76.5 %, flippers up to M7.1: all 150 that cleared the pad or overlapped it by less than 10 went round, all 11 that
  overlapped it by more missed (one more went far wide). They passed 15 from the pad and 47 from the trunk's corner on average, so the aim was right of the middle.
- **The four misses of r202, r203 and the control r203k are one and the same shot**, 11 to 15 into the pad. 15 of 18 against 11 of 12 is chance (Fisher's test: p = 0.63).
- **With the new flippers the aim is in the middle:** at 77.5 to 79.5 % 15 of 15 went round (r198fp), 38 from the pad and 29 from the corner on average.

**The whole table, `check_gaps.py`** (79 openings up to 110 wide that a ball gets to):

- **No way through that the machine doesn't have is left.** Control: on M7.1's spec the script lists both outlane gaps, 64 and 63 wide. What it still lists as "not drawn" are five places where the figure
  is covered or misread: three in the garage loop (p38's own lines agree with the spec there) and two under the bottom pop's cap.
- **No opening is narrower than drawn where it matters.** Under the bats the apron's edge is straight and the drawn one is curved, 8 lower at most; a ball there is lost anyway.
- **The slingshots are too thin.** `LeftSlingShot` and `RightSlingShot` run through the middles of their posts. The rubber stands 14.7 outside them (p17, both photos at height 25, `looks-hardware.json`).

| | Today | With the measured rubber |
|:--|:--|:--|
| Inlane mouth, inlane post to sling, left and right | 76.5 and 75.1 | 63.2 and 60.2 |
| Inlane beside the sling | 70.6 and 72.6 | 58.9 and 59.4 |
| Sling's lower end to the lane guide | 84.5 | 68.4 and 67.6 |

- In 21 test logs 1,711 balls came within the rubber's reach on the kicking sides. **314 of them (18 %) went through the place where the rubber is** without turning, 43 of those on their way up.
- **Corrected after M7.2:** next section.
- **Not settled:** a small bracket behind the crypt at 735 to 790, 435 to 465 (p38). It is drawn over the pop's cap, so it is probably above the ball; the crypt's roof hides it in both photos.

## After M7.2: the slingshots round their rubber (2026-12-22, test builds r208sa3 and r208sb3, r209sa and r209sb, r211sa and r211sb, r212m and r212b)

`LeftSlingShot` and `RightSlingShot` now follow the outside of the band round their three posts, 14.7 out, with round corners. The third post went from 171.5, 1583 to 173.9, 1581 (right 695.7, 1581), in the wall and in
the drawn rubber: that is where p17's lane face (159.2 and 710.4) and lower face meet. The lane beside each sling is 61 wide, as drawn.

**The same real balls on both tables**, SERVER, no script errors. Every ball starts in the state a suite log gave it (r192m71, r194m71, r206m72).

| 750 balls that came near a sling | M7.2 | Now |
|:--|:--|:--|
| Speed out of the face, median, two sets | 21.9 and 21.6 | 22.5 and 22.0 |
| Direction, degrees from straight up toward the middle | 71 and 73 | 73 and 75 |
| Kicked, of the 388 the logs had kicked | 380 | 349 |
| Kicked, of 362 that only passed near | 11 | 41 |
| In an outlane, of the 388 | 32 | 35 |
| In an outlane, of the 362 | 5 | 15 |

- **The strength stays** (force 40 = 4 in the editor, threshold 3; VPW uses 3 to 5 and 2 to 3). The same ball leaves 0.1 to 0.2 faster and 1.7 degrees flatter, 16 to 18 ms earlier.
- **Kicks in all: about 8 % more**, weighted back to how often each kind of ball came. 33 kicks are gone: about half met the round rubber at the upper post, which doesn't kick, and the others came in at 2.4 to 3.0, just under
  the threshold.

**What Gary would feel:** the inlane mouths are now as narrow as the real machine's, so more balls go down the outlanes than on Claude M7.2.
If that is too hard for him, the outlane post's bottom hole brings it back to about M7.2, as an owner of the real machine would do it.
**Decided for M7.3: the bottom hole** (y 1342). Gary played M7.2 on 2026-12-22 and said "Outlanes feel fine"; the bottom hole keeps that (62 of 391 against 57). The text below was written before.

**The outlanes take more balls.** The 391 lane balls of the outlane check:

| | In an outlane | Share of all balls that come to a lane entrance |
|:--|:--|:--|
| M7.2 | 57 | 10.4 % |
| **Now, post in the top hole** | **85** | **17.5 %** |
| Now, middle hole | 83 | 17.1 % |
| Now, bottom hole | 62 | 13.1 % |

- 34 balls are new there and 6 are not there any more, which is not chance. The inlane's mouth is 63 and 60 wide now (76 and 75 before), a ball is 50. 30 of the 34 touched the rubber round the sling's upper post on their way.
- That is the machine's own mouth: p17 and p38 give the inlane post, both photos the rubber.
- **Which hole:** the post stays in the top one, as in every overhead photo that shows it. The middle one gives the same (20 balls only in the one, 18 only in the other). **The bottom one takes a quarter fewer balls** (35 only in
  the top hole's outlanes, 12 only in the bottom one's; p = 0.001). It is one number for each side: `Post_LOutlaneAdj` and `Post_ROutlaneAdj`, y 1342 instead of 1318.2.
- **Ramps:** 141 of 141 balls that came over a ramp fell through the cup and rolled down the inlane (111 real ones replayed, 30 placed at 3 to 24 per 10 ms). None touched a sling.
- **Backhands**, 10 each: crypt 10 of 10 on both tables, 10 clear of the rubber; left ramp 9 and right ramp 9, M7.2 10 and 10. Both misses left the bat elsewhere and passed the rubber 32 and 53 clear.
- **Still** r210lk: the rubbers run round their posts.
- **Lane guides and apron:** the guides' undersides (up to 40 off) and the apron's edge (up to 8 off under the bats) as p17 draws them; the outlane drains moved 3 up, to y 1687, clear of the apron. No ball gets to the undersides: the
  drains take it first.

## After M7.2: the turret has its picture in front when the game stops it (2026-12-22, test builds tur2 to tur5)

Asked: a real game in which the turret stops at the spider and the bats, and House Party, which no test had played. The answer was a fault.

**What the game does** (its program, and the motor written down every 50 ms in real games)

| | House Party | Attic Attack |
|:--|:--|:--|
| How it starts | The house, once three haunts were played | Third garage multiball |
| When the turret turns | A super jackpot is lit | A super jackpot is lit |
| How | To the next side, 1.2 s there, on to the next (0xd8070 to 0xd80a8, 72 ticks) | One side after another, 0.05 s at each: a spin |
| Where it stops | At all four, in the order eye, spider, bats, Elvira | After a collected super jackpot at home (Elvira), sometimes at the eye. Never at spider or bats |
| Where the next run begins | At the side the last one ended with, or the one after it. So after a rest any side can be the first | the same |

- VPMU's library takes 3 s from one side to the next (three quarters of a turn at 4 s a turn), because it has the optos in the other order.
- The number the game counts is the side the motor is on its way to, or stands at. It is also the award's number.

**The fault (M7.1's motion, corrected order, in #54):** the drawn turret took each of House Party's runs for a spin, turned at 140 degrees a second and looked for the picture only
after the stop. The same motor readings fed to that code: the bats were never in front at any stop, eye and spider came 0.6 to 0.7 s late.

**The new motion** (`looks_build.py`, "stops" with "turn_s"): the drawn turret is geared to the motor.

- In a spin 450 degrees on the 270 from one stop to the next: 150 degrees a second, a picture every 0.6 s (Stern's film 0.65).
- On the first way from home 3 times the motor's angle, 270 degrees a second for 3 s at most. That ratio is right at every opto, whichever comes first.
- After a stand only the quarter to the next picture, then it waits. So in House Party the eye is in front as long as the game counts the eye (a super jackpot then adds a ball).

**What came out** (motor readings of real games; stills in `F:\Spike2\builder\elvira\review\turret`)

| Game | Side | Stops | Right picture there | Same readings, old motion |
|:--|:--|:--|:--|:--|
| House Party, `tur5`, cabinet | eye (57) | 10 | at once, all | 0.6 to 0.7 s late |
| | spider (58) | 17 | at once 16, 0.1 s once | late or not at all |
| | bats (59) | 11 | at once 10, 0.1 s once | not at any stop |
| | Elvira (60), one side on from the bats | 11 | at once, all | at once |
| Attic Attack, `tur5`, cabinet: four spins, four super jackpots | eye (57) | 1, 2.4 s | at once | late |
| | spider and bats | none, the game passes them | within 6 degrees as the motor passes the switch | |
| Every game's start | bats (59), 1.2 s | 1 | 0.3 s | not at all |

- The spin in Attic Attack: 270 degrees a second up to the first possible stop, then steadily 150.
- Three Attic Attacks on the cabinet (two of `tur4`, one of `tur5`), twelve spins: never a stop at spider or bats. The program gives an award only for a side not yet collected (0x3c944), and after
  the fourth no spin came, so all four sides were counted. The screen doesn't say which one.
- `tur4` is the build before the last two small changes (overshoot, called again right after being sent home). Its House Party had two late stops, 0.65 and 0.95 s, both right after a short stand at home.
- **Left as it is:** sent home after a super jackpot, Elvira comes 0.6 to 1.25 s after the motor stops, once not within a stand of 1.25 s. The game counts no side then.
- Not proven here: how the real machine moves in House Party. We have only Stern's film of a spin.

**How to play it again** (`pose_stills.py`, "bot"): `prepare ehoh <rev>`, then Play-Test.ps1 on `<rev>-pose` with `AT_POSE` "trace=HouseTurret;bot=party" or
"trace=HouseTurret;drain=2;bot=attic", and `AT_GRAB` 200 for pictures of the cabinet copy's windows (`Grab-Windows.ps1`). The bot puts real balls in front of the shots. The test
presses only the buttons (coin, START, launch, flippers); balls close every other switch, and the game moves the turret. Play-Test ends with exit 1: its shot check misses the ramp balls the bot takes away.
