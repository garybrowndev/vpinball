# Tune a table our builder made

For any table made by `vpx-table-builder` (its script says "Built by the vpx-table-builder skill"). Gary says how it should feel, you change one or two
values in the finished table. No new build, and you need to know nothing about the builder. The numbers here are Elvira's, Claude M7.2 (build `r207m72`),
read off that build on 2026-12-22. On another table or version read them again: `before\` in the new folder has the untouched parts.

**Three rules**
- **Never over the installed table.** Every edited copy gets a file name and a launcher of its own.
- **A change he likes also goes into the builder's `titles/<set>/spec.json`**, or the next build loses it. Last column of table 2 says where. Tell the builder
  session, with his words and the date. That is part of the job, not a follow-up.
- **He gets nothing untested.** The copy loads without a script error, and the shots he is asked about were made on its test twin.

## The steps

1. **Can he do it himself in F12?** See the end of this page. If so, tell him that first.
2. **Find the build.** The title's `README.md` in the builder skill names it ("Installed: r207m72"), and so does the launcher's `.bat` on the cabinet. Its
   folder is `F:\Spike2\builder\<title>\build\<rev>`.
3. **Pick the row**, change **one thing at a time**, and write a recipe. Copy `recipes/ehoh-m72-swing.json`; the forms are below. "Softer flippers" can mean two things.
   Ask him which: does the ball jump off somewhere else each time (the swing), or do the shots come too fast (the strength)?
4. **Make the copy** (offline, about a minute):
   `pwsh -File scripts/Tune-Table.ps1 -Build <folder> -Recipe <recipe> -Suffix 'swing 0.75' -Tag se75`. It checks that the build is the installed table (`-NoCabinet` skips that when the cabinet is off), makes
   `<table> swing 0.75.vpx` in `<rev>-se75`, and a test twin in `<rev>-se75t`. It reads every value back from the finished file and shows that nothing else changed.
5. **Load the copy, then shoot on the twin.** The script prints both commands. Each takes one SERVER slot and waits its turn. The load check must say
   `script started: True, machine running: True` and end with exit 0. For several shots at once call `Play-Test.ps1` with `&`: `pwsh -File` makes one string of the list.
6. **Prove it** (table 2), then ship it with step 8 of `SKILL.md`: copy, launcher, TEST-GUIDE row, load check on the cabinet.
7. **He plays.** Ask about the one thing you changed. If he likes it: rule 2. If not: the next step in the range, as a new copy.

## Table 1: what he says, and the value

| He says | Value | Where | Now | Range, step |
|:--|:--|:--|:--|:--|
| "The bats feel dead" (go up), "the ball jumps off the bat", "the same shot goes elsewhere each time" (go down) | Bounce of the bat while it swings | Script: `Dim BldStrokeEl : BldStrokeEl = 0.6` | 0.6 | 0.6 to 0.88. **0.75 is the middle try**, 0.88 VPW's own. Below 0.6 gains nothing |
| "Flippers stronger / weaker", "shots too fast", "it doesn't get up the ramp" | `strength` | Parts `LeftFlipper`, `RightFlipper` | 3250 | 2950 to 3550, step 100. VPW: 3200 to 3300 |
| "Raised bats higher / lower" | `end_angle`; a **smaller** number stands higher | Same two parts; right side negative | 73, -73 | 71 to 75, step 1. Real bats on video: 72.8 to 75.8 |
| "Outlanes easier / harder" | The post's hole, `y` | `Post_LOutlaneAdj`, `Post_ROutlaneAdj` and their `_ring` parts, and what is drawn there | 1318.2, the top hole, the hardest | 1318.2, 1330.5, 1342. From M7.3 on it stands in the bottom one, the easiest |
| "Slings weaker / stronger" | `slingshot_force` | `LeftSlingShot`, `RightSlingShot` | 40 (VPX's editor shows 4) | 30 to 50, step 5 |
| "Slings fire too easily" | `slingshot_threshold`: how fast a ball must come | Same two parts | 3 | 2 to 4, step 0.5 |
| "Pops stronger / weaker" | `force` | `LeftPop`, `RightPop`, `BottomPop` | 13 | 11 to 16, step 1. VPW: 12 to 15 |
| "Table faster / slower" | Slope: `angle_tilt_min` **and** `angle_tilt_max` | `table.json` | 6.5, 6.5 | 6.0 to 7.0, step 0.1. Each 0.1 pulls 1.5 % harder |
| "Plunger stronger / weaker" | `speed_fire` | Part `Plunger` | 174 | 170 to 178, step 2 |
| "Sounds quieter", "ball louder" | The start value of the F12 slider, 5th number | Script: `Table1.Option("Mechanical sounds", 0, 1, 0.05, 1, 1)`, `("Ball rolling sound", 0, 2, 0.1, 1, 1)` | 1 and 1 | 0 to 1 and 0 to 2. Half = 6 dB less, 2 = 6 dB more |
| "Only the bumpers quieter" (motors, targets ...) | That sound's volume, 5th argument | Script: `Set BldSnd_bumper = BldSndNew(` | 0.8 | 0 to 1. Here a **quarter** is 6 dB less |
| "Brighter / darker" | `global_emission_scale`: the room, not the lamps | `table.json` | 0.4 | 0.3 to 0.6, step 0.05 |

**Not here, but in a new build:** bat length and the gap between the bats (the drawn bats, the flipper triggers and the live catch hang on them), single lamps
and inserts (over 100 lights, planned together), any wall or ramp.

## Table 2: what else it changes, the proof, and the builder's place

"Shots" = the flipper shots on the twin, first the ones he named. "Suite" = the builder's
`Suite-Test.ps1 -Title <full path of <rev>-<tag>t\title> -Rev <rev>-<tag>t`, about 20 minutes, with its search for every aim.

| Value | It also changes | Proof on the twin | In the builder |
|:--|:--|:--|:--|
| Swing bounce | **Every aim** moves, 1 to 2 % of the bat. The scatter: five equal shots lie 0.3 degrees apart at 0.6, 1.5 at 0.88. Hardly the shot's speed, and not a resting or held bat: that keeps 0.88 | Shots, suite, then `pfon1` in the title's `proofs.json` (tap pass, live catch) | `table.stroke_elasticity` |
| Flipper strength | Every aim, and the speed of every shot: left bat at 73 %, swing 0.75: 37.6 units per 10 ms at 2950, 41.5 at 3250, 45.3 at 3550 (6 shots each, SERVER) | The same | **No key yet**: `VPW_FLIPPER` in `gen_table.py` |
| Raised angle | Every aim. The left ramp backhand gets easier the higher they stand (of 49 made: 39 at 72, 32 at 73, 27 at 74). The drawn bats follow. `TriggerLF`/`RF` still hold a resting ball from 69 to 78 | The same, and `flip:L:5 x7` to `flip:L:11 x7`. **The twin must know the angle:** see the recipe forms | `end` of both flippers |
| Outlane post | Only the outlanes. Of 391 real balls the top hole took 54, the middle 52, the bottom 42 | Suite: how many tries end in `outlane`, against the installed build's report; every dropped ball gets out | `y` of the two posts |
| Slings | Where kicked balls go, so also the outlanes. The kick adds up to 0.45 of the value to the ball's speed (18 at 40), in the middle of the rubber, and nothing at its ends | `'sling L: 330,1530 -12,0 x3 expect 7'`, then suite | **No key yet**: the wall template's 40 and 3 |
| Pops | `force` is added to the ball's speed as it is. Stronger: longer in the pops, faster down the right lane | `'pop L: 616,380 0,-12 x3 expect 65'`, then suite (left orbit, plunges) | `force` of each bumper |
| Slope | **Everything that rolls**: aims of long shots, ramps, the plunges and the skill shot | Suite, all of it | `table.slope` |
| Plunger | Only the plunges. At 180 the pull for the top lanes went to the back door | `plunge:d47g x4`, `d51g`, `d54g`, `d62g`; then `'skill d51 x5'` on the cabinet | `speed_fire` of `Plunger` |
| Sounds | Nothing in play. What he set in F12 wins over the start value | `replay_sounds.py --check <rev>-<tag>\pack`: a changed start value makes its slider cases say BAD (they expect 1), all others must be ok. Then he listens | The two calls: `gen_sounds.py`. One sound: the set's file in `sound-sets/`, shared by all titles |
| Brightness | A lit insert stands out less in a brighter room | `Play-Test -LampShow '0-0,171-174,1-137,1-999' -GaryView`, then `check_light.py` | `looks-light.json`, `table` |

Where it says "no key yet", ask the builder session for one: a value typed into the generator would change every title.

## Recipe forms

```json
{ "script":     [{"find": "Dim BldStrokeEl : BldStrokeEl = 0.6\r\n", "replace": "Dim BldStrokeEl : BldStrokeEl = 0.75   ' EDIT <date>: was 0.6\r\n"}],
  "parts":      [{"op": "set", "name": "LeftFlipper", "set": {"strength": 3350.0}}, {"op": "set", "name": "RightFlipper", "set": {"strength": 3350.0}}],
  "table_set":  {"angle_tilt_min": 6.6, "angle_tilt_max": 6.6} }
```

- **Both sides, always:** flippers, slings and outlane posts come in pairs, pops in threes.
- **Outlane posts** to the bottom hole: `{"op": "move", "name": "Post_LOutlaneAdj", "by": [0, 23.8]}`, the same for its `_ring` and for the right side, and
  `"drawn": [{"at": [39, 1318.2], "radius": 14, "by": [0, 23.8], "meshes": ["Hw2Metal", "Hw2Rubber"]}, {"at": [829.3, 1318.2], ...}]`. The posts he sees are
  part of two big shared meshes; without `drawn` the ball would bounce off nothing.
- **Raised angle:** the twin places its balls by its own copy of the angle. Add `"test_script"` steps that change `Array("L", 121.5, 73,` and
  `Array("R", -121.5, -73,`.
- **Order of the proof:** the read-back proves the file, the `TUNE` line the running game, the shots the feel.
- **Read a value while the table plays:** a `test_script` step with `ATLog "TUNE ..."` after the line that sets it (as in `ehoh-m72-swing.json`), then look
  for `TUNE` in the twin's `at.log`.

## What he can do himself in F12

Save with the Start button; if VPX asks, "Save as Table Override". It goes into the table's own `.ini`, and `Tune-Table.ps1` takes that file along.

| He wants | F12 page | Item |
|:--|:--|:--|
| Table sounds quieter, ball louder | Table Options | "Mechanical sounds" (0 to 100 %), "Ball rolling sound" (0 to 200 %) |
| Game's music and speech against the table | Sound Settings | "Backglass Volume", "Playfield Volume" |
| Brighter or darker | Generic Options | "Camera Exposure": the whole picture. Or "Scene Lighting" = "Custom fixed value", then "Day/Night": the room only (the table's own value is 40 %) |
| Compare with plain VPX flippers | Table Options | "VPW physics" off. Not a tuning: it switches off every flipper correction |

Not in F12: flipper strength, bounce and angle, slings, pops, posts, slope. "Difficulty" under Generic Options doesn't change these on our tables: both slopes are
equal and the bats have one length. It only sets how much a bounce varies by chance, from the next start on.

## Proven once (2026-12-22)

Claude M7.2 with the swing at 0.75, by this page alone: `r207m72-se75` and its twin `r207m72-se75t`, SERVER, one slot. Made again with the finished script (`r207m72-se75d`, `-se75dt`):
both printed commands end with exit 0. The folders of these trials were removed afterwards.
- The finished file reads back 0.75, and nothing else changed in 877 files. The load check: script started, machine running, no script error.
- In the running game the bat has 0.75 as it starts to swing (100 of 100 swings; 0.6 and 0.88 only in the shots that set them on purpose).
- 20 of 20 real flipper shots at M7.2's aims reached their switch: left ramp, house, crypt, right ramp, 5 each. But one house shot brushed target 45 first, and two crypt shots target 75: **the aims
  have moved**, as table 2 says. So these four are not enough before Gary plays; the suite is.
- All rows of table 1 together went through the offline part too, copy and twin: 84 changes read back, no fault. **Only the swing was played**, and no suite has run on a twin yet.
