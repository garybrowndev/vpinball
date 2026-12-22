# Flippers and the waiting ball: what a new title starts from

Written 2026-12-22 after a night of measuring on Elvira. Every aim of a table hangs on these numbers, so set them all at once, in milestone 1
or before the first shot test, and find the aims after that. On Elvira they changed several times, and every aim with them.

## Why most of it is the same on every Stern

Three manuals of six years carry the same parts (read 2026-12-22 from the PDFs):

| Part | Elvira LE (2019) | Avengers Pro (2020) | Ghostbusters Pro (2016) |
|:--|:--|:--|:--|
| Bat and shaft / rubber | 515-5133-08-06 / 545-5277-00 | the same (one more bat -06-06) | the same |
| Base plate, coil stop, crank (they set the stroke) | 515-6617, 515-6308-01, 515-7203 | the same | the same |
| Flipper coil | 090-5032-ND | 090-5032-ND | 090-5020-30-ND |
| Shooter: assembly, housing, rod, tip, spring | 500-6146-00-07, 535-5067-02, 515-6557-00, 545-5276-00, 266-5001-07 | the same | the same |
| Drawn bat without rubber, pivot to the end circle | 116.5, 116.8 | 116.3, 116.7, upper 117.8 | 116.0, 116.1 |
| Drawn rest angle | 120.6 | 123.6 | 125.2 |
| Pivots apart | 316.7 | 315.0 | 334.9 |
| Top of the kicker's slot in the lane, above the table's front edge | 292 | 293 | 288 |

So check a new title's manual for these part numbers first. The same numbers: take the values below. Another number: measure.

## Start with these

| What | Where | Value | How sure for another title |
|:--|:--|:--|:--|
| Bat length | `length` of both flippers | **116.5** | Drawn alike in all three manuals; with rubber measured on three real Elvira bats (end 127.3 to 128.8 from the pivot, ours 128.3) |
| Radii | the generator's own (20.59, 11.77) | leave | Elvira's photos: 18.5 to 20.2 and 10.4 to 12.5 with rubber |
| Bounce while the bat swings | `table.stroke_elasticity` | **0.6** | It belongs to VPX and VPW's code, not to the game, so expected everywhere. Measured on Elvira only |
| Pivots, rest angle | `x`, `y`, `start` | **from the switch figure** (`read_figures.py`) | Differ per title. Elvira's photos show 1 degree more than her drawing (121.1 to 122.4 against 120.5) |
| Raised angle | `end` | **drawn rest angle minus 48**, then the test below | The same stroke parts, so the same stroke: a conclusion, measured on Elvira only (48 to 51 on video; 121.5 to 73 now). It would be 76 on Avengers and 77 on Ghostbusters |
| Waiting ball | `swPlunger` and the lane switch, `y` | **212 above the front edge** (table height minus 212) = 80 below the top of the kicker's slot | The same shooter and the slot within 5 units. Measured on Elvira (+-5) |
| Plunger | `y` / `BallRelease` `y` | height minus 120 / minus 267, `stroke` 80 | Follows from the ball: the tip at rest stands 0.8333 x stroke above `y`, the ball's middle 25 above the tip |
| Plunger strength | `speed_fire` | **174**, then the test below | Hangs on the lane's length and on what sits at its top |

`y` 92 above the front edge, as Elvira had it until M7.1, is wrong: the ball waited under the plunger's cover.

## Measure these per title, with these runs

One cabinet slot, one copy, game speed 0.95 or better, else throw the run away. Times are Elvira's.

| # | Question | Run | Time | Decide |
|:--|:--|:--|:--|:--|
| 1 | Raised angle | A `-RealRandom` build per angle. A ramp that can be backhanded: `flip:L:5 x7` to `flip:L:11 x7`, and `phys:inlane:L:ramp x5`, `phys:inlane:R:ramp x5`, `phys:tap:L:<ms> x3` and `R` at 70, 80, 90 and 100 ms (the length that passes from both sides goes into `suite.ready` and `proofs.json`) | 7 min an angle | The angle nearest to the real one at which the backhand still works about half the time and the held bat lets a ramp ball cross. On Elvira 72: 39 of 49, 73: 32, 74: 27 |
| 2 | Plunger strength | `plunge:d45g x4`, then 47, 49, 50, 51, 52, 54, 56, 62 | 8 min | Which pull reaches which skill shot. Release speed goes with `speed_fire` x pull: **new strength = old x the pull that did it / the pull that should**. Elvira: 180 x 49.5 / 51.4 = 173 |
| 3 | Skill shot | `skill d<pull> x5`, `flip:L:50 x4 newgame`, `lamps <n>` | 3 min | Every first ball of a game there, its lamp each time. The fifth plunge isn't a first ball and may be let go too early |
| 4 | Every aim | `aim_scan.py --plan`, twice (next part) | 11 to 17 min a round, a slot per flipper | The middle of the stretch that works |

- **Real raised angle on video:** `video_to_vpx.py` with both pivots, on a frame where the bat is held up. One reading is good to about 2 degrees,
  so it can't choose between neighbours: the backhand does.
- **Length and rest angle in a photo** (only if the part numbers differ): fit pivot, angle, length and both ends together to the edge of the bat's
  coloured top, with the photo's solved camera. The top is at height 45. A second photo from another side checks the height (lesson 108).
- **Live catch and cradle** follow in the suite's proofs (`pfon1`).

## After any change of the flippers: aims first, then one suite

Every aim moves, also with the raised angle alone. Elvira's house went from 52 (calculated for the shorter bat) to 49.5; at 52 it made 0 of 5.
A shot with a fixed `at` has no search in the suite, so a wrong number there costs a whole suite.

1. Put everything into **one** change: bounce, angle, length, waiting ball, plunger. Build once.
2. `aim_scan.py <spec> --plan` (with `--old-length` when the bat's length changed): one list per flipper. Run each in its own cabinet slot.
3. `aim_scan.py <spec> <build>\<tag> ...` shows each shot's stretch and what lies just outside. Where a shot has none, look at what the ball hit
   instead; one step can be too wide (Elvira: target 27 works from 82.75 to 83.25 only).
4. A second plan with finer steps (`--step 0.5 --only "<shot>,<shot>"`) for the shots without a clear stretch, and by hand for the rest.
5. `--json titles/<id>/aims-next.json`, then `suite_aims.py <spec> --start titles/<id>/aims-next.json --write`. Check the four kinds with a fixed aim: game start, gate
   open, lock, multiball lock. Test a lock behind other targets on its own: `flip:R:70 x5 after 25 26 27 wait 1 newgame`.
6. Commit, build, **one** suite and the proofs.

## Why 0.6

At VPW's 0.88 the bat knocks the ball about 11 times on the way up, 3 ms apart, and each knock sends it a little elsewhere. At 0.6 it stays on
the bat (about 30 touches, one a ms). Elvira, cabinet:

| | 0.88 | 0.75 | 0.6 | 0.4 |
|:--|:--|:--|:--|:--|
| Exit angle off a smooth curve, degrees (scan along the bat) | 1.44 | 0.91 | 0.68 | 0.65 |
| Five equal shots apart, middle of 19 aims | 1.5 | | 0.3 | |
| 14 shots: 0.88 at the aims in use, 0.6 at the best new ones | 57 of 75 | | 69 of 75 | |
| Left ramp backhand at 73 degrees | 17 of 47 | | 32 of 49 | |

The speed stays within 1 %. Lower than 0.6 gains nothing. Live catch, tap pass and cradle were as before at 72 degrees.
