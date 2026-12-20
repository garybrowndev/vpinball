# Godzilla (Stern 2021) LE 2.6 VPMU: what causes the missing spinner, the left "ramp" and the dead captive ball, and how to fix each

All three come from the same cause. marty02's 2.6 is Stern artwork laid over Sega's 1998 Godzilla rules and toys. The patcher's map says so in its header ("a Stern-layout playfield whose rules were Sega's 1998 ROM"), and it detects the table by `SEGA.VBS` and `mMagnaSave2`. The PAD map plus vpmu-patcher then rewired it to the real Stern LE code (`godzilla_117h`). Any Stern toy that Sega's game never had was either never built, or was faked or dropped during that rewiring. Everything here was read-only: nothing launched, no files written.

## Reference: the machine's own switch and coil numbers
- **Switch and coil list:** [Stumblor/firmware-updates `GameData/Godzilla/gamedata.txt`](https://github.com/Stumblor/firmware-updates/blob/HEAD/GameData/Godzilla/gamedata.txt). It is a community file, but it agrees with VPMU's own notes in `VPMUnleashed/vpmu` `src/wpc/spike2.c` (around lines 3961–3972 and 4190–4203) and with every number the patched script uses.
  - Switches that matter here: 27 Maser Target, 28 Left Spinner, 29 Skill Shot, 33 Mecha Exit Top, 34 Mecha Exit Bottom, **37 Shield Ramp Spinner**, 38/39/40 Shield Target L/C/R, 41/42 Shield Motor Open/Closed, **51 Godzilla Target**, 52 Building Hit Opto, 53 Building Exit, 58/59 Big Loop Enter/Exit, 60 Top Spinner, **62 L Ramp Made Opto**, **63 VUK Opto**, **64 VUK Exit Opto**, 65 R Ramp Made Opto.
  - Coils: 10 Right Scoop, 12 Shield Motor, 13 Bridge, **16 Godzilla Magnet**, **17 Mechagodzilla Magnet**, **18 VUK**.
- **Stern's LE feature list** ([feature matrix PDF](https://content.abt.com/documents/163115/stern-pinball-GODZILLA-features.pdf)):
  - "Mechagodzilla motorized rotating 3 bank of stand-up targets reveal a spinning target and jump ramp"
  - a magnetic Mechagodzilla sculpture that catches the ball
  - "Magna Grab" Godzilla magnetic newton ball
  - a left subway halfpipe ramp with a breakaway bridge
  - a skyway VUK up to the building roof
  - 3 spinners
- **Table object positions** were found by scanning the patched `.vpx` for each object's name and reading the position stored just before it. That is reliable for triggers, kickers, spinners and lights, but not for walls, ramps or targets.

## (a) Right-side spinner
- **Real machine:** the Shield Ramp Spinner (switch 37) sits behind the rotating 3-bank (38/39/40), which the shield motor (coil 12, optos 41/42) turns. The ball goes through the spinner and up a jump ramp to the Mechagodzilla magnet (coil 17), or drops into the Mecha side lane (33, then 34). The game uses it in the Battle vs Ebirah spin count and in Mechagodzilla Multiball ("Super Jackpot via Mechagodzilla Spinner to Mecha Side Lane", ROM README line 800).
- **Table has:**
  - Only 3 spinners: `sw63` at (138,1247) is Left Spinner 28, `sw62` at (582,449) is Top Spinner 60, and `sw46` at (167,790) is wired to 29 Skill Shot, so every spin counts as a skill-shot switch hit.
  - Switch 37 is sent once per pass by a plain trigger, `sw21` at (705,1115) (`.vbs` line 812). Its pulse came from the map's `"21": 88`.
  - The shield bank `sw29`–`sw32` (x 607–646, y 988–1125) never moves. `PadShield` only fakes switches 41/42 on a 400 ms timer.
  - `MechaMagnet` at (792,912) was added by the PAD map, but no ramp leads to it.
- **Fix:**
  1. Add a Spinner (clone `sw62`) across that lane at about `sw21`'s spot.
  2. Add `Sub <Spinner>_Spin : vpmTimer.PulseSw 37 : PlaySound "fx_spinner" : End Sub`, and take 37 out of `sw21_hit` so it isn't counted twice.
  3. Optional, for the full toy: a small jump ramp from the spinner to `MechaMagnet`, and a blocking wall that drops when `PadShieldArrive` reports the shield open.
  4. The patcher map can only clone lights, triggers and timers, so new objects mean editing a copy of the table, not the map.

## (b) Left "ramp" that goes around
- **Real machine:**
  - The left orbit really is an orbit: Left Spinner 28, then Big Loop Exit 59 and Enter 58.
  - The Left Ramp is a separate halfpipe ending at L Ramp Made 62, with the Bridge (coil 13) on it.
- **Table has:**
  - `sw47` at (163,387) was Sega's "LEFT ORBIT" switch, and now sends **62 L Ramp Made** (`.vbs` line 839).
  - `sw26` at (220,606) was Sega's "GODZILLA RAMP (LT)" (from the [Sega switch matrix](https://github.com/vpinball/pinmame-game-defs/blob/HEAD/evidence/excerpts/sega.godzilla.1998/switch-matrix-front.md)). It is dropped (pulses 0). So is `sw45` at (147,723), the inner left orbit.
  - The bridge primitive `pont` is at (190,652) and the LEFT RAMP insert `L3` at (211,966). `Tflash` at (216,260) sends Big Loop Exit 59 on the same upper-left path.
  - So an orbit shot scores "Left Ramp", which matches what you saw.
- **Fix, two options:**
  - **Small:** put 62 on whatever trigger sits at the end of the table's real bridge ramp (probably `sw26`'s ramp), and set `sw47` to 0.
  - **Big:** build a proper ramp (Ramp object plus a wire return to the left inlane) at the orbit entrance and fire 62 at its end.
  - **UNVERIFIED:** which physical path `sw26`, `sw47` and `pont` sit on. Ramp positions couldn't be read this way; it needs a look in the editor or a screenshot first.

## (c) Captive ball / magnet
- **Real machine:** the Magna Grab newton ball sits on the Godzilla Magnet (coil 16), and hitting it closes **Godzilla Target 51**. The rules use it for "Captive Ball" shots (London Combo #3, Bridge Attack, Titanosaurus, Godzilla Powerup).
- **Table has:**
  - `magna2` and `TR12` at (248,832), with the Magna Grab insert at (259,908).
  - `mMagnaSave2` follows coil 16 (`.vbs` lines 752–755). That part is correct.
- **What breaks it, in three places:**
  1. **Switch 51 is never sent by anything.** `sw33` has a "magnet" sound, and its primitive `sw33p` is at (239,801), right at the Magna Grab. But it pulses **27 Maser Target** (line 825), because marty02 wrote `PulseSw 20` for it and the map turns 20 into 48 (Maser). The map's `"33": 76` was meant for this target (76 is Godzilla Target), but no object uses Sega number 33. This is a map bug.
  2. **The captive balls were removed on purpose.** `patch_godzilla.py` skips `Kicker1/2/3.CreateBall/Kick` with the comment "Sega's three captive balls". `Kicker1` at (246,636) sits between `sw42` (231,537) and `sw41` (268,700), Sega's left captive-ball top and bottom switches. Now `sw41` is dropped and `sw42` sends 53 Building Exit.
  3. **marty02's own scripted grab is gone.** His `tr12_hit` timer that switched the magnet on was removed. The magnet now fires only when the Stern code pulses coil 16, and the code never sees 51.
- **Fix:**
  1. Line 825 becomes `Sub sw33_Hit:vpmTimer.PulseSw 51 ...`, or in the map, `switch_by_object: "sw33_Hit": 76`.
  2. Fix marty02's typo in `sw33_Timer`: it resets `sw20p` instead of `sw33p`.
  3. If `Kicker1` turns out to be the newton ball, add `Kicker1.CreateBall : Kicker1.Kick 0,1` back to `Table1_Init`. If `sw42` then touches that captive ball, move it off 53. With one captive ball the table holds 7 balls, which fits `tnob = 7` and the 7-entry `BallShadow` array. Restoring all three makes 9, so `BallShadowUpdate_timer` would go out of range unless those are raised.
  4. **UNVERIFIED:** whether `Kicker1`'s ball is the visible newton ball, and whether the magnet grabs on the real shot paths. Both need a test in play.

## Other wiring that looks wrong
- `sw28` at (470,512) sends **63 VUK Opto**, and `sw44` at (434,462) holds **64 VUK Exit Opto**. The table has no VUK, and coil 18 has no callback, so the game may think balls are entering and leaving a VUK that doesn't exist. The intent behind these is UNVERIFIED.
- The four Sega magnets (Top, Middle, Bottom, Orbit) are left undriven on purpose (the map's `unmapped` list).
- Switches 23, 24, 26, 41 and 45 are dropped (they send 0).

## Left out on purpose
- **By marty02 (Sega rules, so Stern-only toys were never built):** the rotating shield with spinner and jump ramp, the Mechagodzilla catch, the VUK/skyway, and the motorized building (`K5` destroys the ball and recreates it at `K6`).
- **By PAD's map:** the captive balls removed, the shield faked on a timer, `MechaMagnet` added with nothing leading to it, the VUK coil left with no callback, and the dropped switches above.

## Files
- Script: `\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\Godzilla (Stern 2021) limited edition 2.6 VPMU.vbs` (a copy is at `F:\Spike2\tables\scripts\`).
- Map: `F:\Spike2\tools\vpmu-patcher\maps\godzilla_le.vpxmap.json`.
- Unpatched original (where `Kicker1-3` and the `tr12` timer still are): `...\Tables\Godzilla (Stern 2021) limited edition.vpx`.
- Patcher code: [stenou/vpmu-patcher](https://github.com/stenou/vpmu-patcher), files `vpmu_patcher/godzilla.py` and `vpmu_patcher/upstream/patch_godzilla.py`.
- PAD shot paths: [pinball-asset-decryptor `tools/spike2_emu/routes/godzilla_le.json`](https://github.com/davidvanderburgh/pinball-asset-decryptor/blob/HEAD/tools/spike2_emu/routes/godzilla_le.json). It names the switches but gives no numbers.
- Release notes: `data/godzilla_LE_X.XX-README.TXT` inside `godzilla_117h.zip`, which confirms the three spinners, the Mecha Side Lane and the captive ball in the rules.
- **Re-running the patcher regenerates the script and drops these fixes.** Make the edits on a copy of the table.

Sources:
- [Stern Godzilla feature matrix (abt.com)](https://content.abt.com/documents/163115/stern-pinball-GODZILLA-features.pdf)
- [Stern Godzilla Premium/LE service manual (over 10 MB; could not be read)](https://cdn.shopify.com/s/files/1/0918/5506/1288/files/Stern-Godzilla-Pinball-Machine-Premium-Edition-Service-and-Operation-Manual.pdf)
- [Godzilla 70th manual (over 10 MB; could not be read)](https://sternpinball.com/wp-content/uploads/2024/07/Godzilla_70th_web.pdf)
- [Tilt Forums Godzilla rulesheet](https://tiltforums.com/t/stern-godzilla-rulesheet/7210?page=24)
- [Pinside Godzilla LE](https://pinside.com/pinball/machine/godzilla-limited-edition/details)
- [Stumblor gamedata.txt](https://github.com/Stumblor/firmware-updates/blob/HEAD/GameData/Godzilla/gamedata.txt)
- [VPMUnleashed/vpmu](https://github.com/VPMUnleashed/vpmu)
- [stenou/vpmu-patcher](https://github.com/stenou/vpmu-patcher)
- [pinball-asset-decryptor](https://github.com/davidvanderburgh/pinball-asset-decryptor)
- [pinmame-game-defs Sega Godzilla switch matrix](https://github.com/vpinball/pinmame-game-defs/blob/HEAD/evidence/excerpts/sega.godzilla.1998/switch-matrix-front.md)