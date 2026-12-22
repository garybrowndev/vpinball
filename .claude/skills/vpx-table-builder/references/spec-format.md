# The spec: what gen_table.py needs, and the smallest one that plays

Until 2026-12-22 the only description was Elvira's own spec. This one was written for whichever title comes next, from `scripts/gen_table.py` and
test specs with other games' numbers (last section).

Start with `scripts/draft_spec.py` (`figures.md`): it writes the numbers and the places it can read. Without a manual, `scripts/new_title.py new`
writes the numbers alone. This page is for the parts left in `unplaced`, and for checking the others.

## Coordinates

VPX units, x to the right, y down toward the player, (0,0) at the back left corner of the wood frame. 47.06 units = 1 inch, a ball
is 50 across. Angles in degrees, 0 = up the table, clockwise. The table is as wide as the frame of the switch figure and as high as its
aspect makes it (`manual_index.py` prints both).

## Top level

| Key | Needed | Holds |
|:--|:--|:--|
| `table` | yes | `file_stem` (the .vpx name, with the build's own name), `table_name`, `author`, `version`, `rom`, `work_folder`, `width`, `height`, `playfield_image` (below the work folder, 1 px per unit). `display`: the game's own display, `[1360, 768]` when absent; `new_title.py` writes `[800, 480]` for Bond 60th and the Home Editions |
| `parts` | yes | every part, one per line, each with `type`, `name`, `src`, and `approx: true` when read by eye |
| `trough` | yes | `switches` (Trough 1 first), `jam`, `balls`, `coil` |
| `coils` | yes | `auto_plunger` is read; the others are for reading and coverage: the boards fire flippers, slings and pops themselves |
| `flipper_eos` | yes | `left`, `right`, for the lower pair |
| `unplaced` | no | devices without a position (`new_title.py`); not built, counted as MISSING |
| `opened` | no | what `read_figures.py` and `draft_spec.py` changed on the read walls, and where: each one is a guess to look at |
| `mended` | no | what `check_floor.py --mend` opened in a draft's walls, and where: each one is a guess to look at |
| `shots`, `test`, `flipper_shots`, `suite`, `plunge_tests` | no | tests: SKILL.md. Without `suite.shots` the suite starts with the basic check |
| `mechs`, `locks`, `motors`, `flaps` | no | from M5 on. `mechs` kinds: `post`, `drop_reset`, `drop_trip`, `gate`, `magnet` (below: "Parts a coil moves") |

One coil moves one thing: the build stops when a coil number appears twice in `mechs`, `locks`, the flippers and `log_coils`.

## Parts of milestone 1

A table plays a whole game with these. Names in **bold** are fixed: the generator or the test harness looks for them.

| Part | Type | Keys, and what goes wrong without them |
|:--|:--|:--|
| **LeftFlipper**, **RightFlipper** | `flipper` | `x`, `y` (pivot), `length` (pivot to the centre of the end circle: the whole bat is about 32 longer), `start`, `end`. **Take the values from `flippers.md`**: what is the same on every Stern, what to measure and how |
| LeftSlingShot, RightSlingShot | `wall` | 3 `points`, `sling: [0,1]` = the two points of the rubber face, `switch` |
| pops | `bumper` | `x`, `y`, `switch`, `radius` = drawn cap radius / 2. Never leave the radius out: the default is 45 (lesson 39) |
| outer walls, top arch, lane guides, apron | `wall` | `points` (closed outline) or `guide` (a line) with `thick`; `height`, `material` ("Metal" bounces as metal) |
| outlanes, return lanes, top lanes | `trigger` | `x`, `y`, `switch`, at the drawn slot and not at the label. The tests play the outlanes last. They know them by the word "outlane" in the `label`, or by the side drain within 300 below; `role: outlane` settles it by hand |
| shooter lane switch | `trigger` | where the ball rests on the plunger tip, not where the figure draws it. The tests take the switch within 60 of swPlunger as the lane's (`suite.lane_switch` overrides) |
| shooter lane walls | `wall` | 64 to 72 units apart. A wider lane lets the ball rest beside the plunger (lessons 6, 47) |
| Plunger | `plunger` | `x`, `y` (its lower end: the tip at rest stands 0.8333 x `stroke` above it, and the ball's middle 25 above the tip), `stroke` 80, `speed_fire`. `flippers.md` has the place (the ball waits 212 above the table's front edge) and how to find the strength. Without it the plunger key works as the Launch button |
| swPlunger | `trigger` | `role: impulse_plunger`, same spot as the shooter lane switch; `power`, `time` |
| BallRelease | `kicker` | `role: trough_exit`, `enabled: false`, about 55 above the ball's resting spot, `kick_angle` 180, `kick_force` 1: the ball has to roll onto swPlunger (lesson 55) |
| Drain | `kicker` | `role: drain` in the tip of the apron, with `fit_ok: "<why>"`: it lies between the apron's walls and the geometry check stops there otherwise |
| LeftOutDrain, RightOutDrain | `kicker` | `role: drain`, under the outlanes |
| one-way gates | `gate` | `x`, `y` (middle), `rotation`, `length` (80), `two_way: true` for a gate that swings both ways, `bracket: false` when its posts would stand in the ball's way (lesson 57). VPX blocks on only about half of the length. Not needed for M1: a draft leaves the way open and lists the gate under `unplaced` |
| **PinMAMETimer**, **PulseTimer** | `timer` | `interval` 1, `enabled` false. Without them the game stops or gets no switch (VPMU README) |

`scripts/check_floor.py <spec.json>` tells in half a minute, without a build, which of these parts no ball gets to and where one would rest.

Before the first build: every wall that hands the ball to a flipper ends where the flipper's own top edge starts (computed, not traced:
retro M3), and no pocket is narrower than a ball.

## Parts a coil moves, and spinners

`draft_spec.py` puts these in by itself where the figures show them (`figures.md`). By hand they need:

| Part | Type | Keys |
|:--|:--|:--|
| A hole that holds the ball | `kicker` | `role: "vuk"`, `switch` (closed while a ball lies in it), `coil`, `kick_angle` (VPX: 0 up the table, clockwise), `kick_force` (the speed it leaves with; 22 crosses the table). A ball has to fit in it: 25.5 round its middle, or the build stops |
| Spinner | `spinner` | `x`, `y` (middle), `rotation` (its axle, 0 = level, clockwise), `length`, `switch` |
| Drop target | `droptarget` | as a `target`, plus a mech that raises it: `{"coil": 24, "kind": "drop_reset", "targets": ["sw65"]}`. Its switch is on while it is down. A second coil that drops it: `"kind": "drop_trip"` |
| Post | `wall` with `mech: true` | `{"coil": 12, "kind": "post", "part": "UpPostLeft", "down_when_on": false}`: up while the coil is on, down at the start. Without `down_when_on` it goes down while the coil is on |

## A third flipper

A `flipper` part with any other name, `coil` (its number in the device list) and `eos`. The coil moves it; its button is the second leaf of
the lower one's, which the flipper keys close by themselves (spike2.vbs). In the tests it is `U`, the next ones `V`, `W` ... in the spec's
order (or its own `key`): `flip:U:50`, `suite.shots` `"flipper": "U"`. Left or right comes from its `start` angle (`side` overrides).
It needs a guide that ends at its pivot, as the lower ones have: without one the ball rolls off behind the raised bat and its test shots are
skipped ("cradle U failed").

Not there yet: with `"physics": "vpw"` it gets VPW's strength, elasticity and mass, but not VPW's aim correction and flipper tricks.
VPW's code names the lower pair, and its correction starts at their height; copy `LeftFlipper1` from their example table when a title needs it.
The computed ball state of plain `flip:` items (`flipper_shots.roll`) is the lower pair's too: other flippers keep the natural roll.

## A magnet

Two entries: a `trigger` with `role: "magnet"`, whose `radius` is how far it pulls, and a mech
`{"coil": 16, "kind": "magnet", "part": "HermanMagnet", "strength": 20, "grab": true}`. The switch that sees the held ball is a
trigger of its own at the same spot. It is core.vbs's `cvpmMagnet`, on while the game holds the coil.

What the numbers do, calculated from its formula (10 ms steps; not measured in VPX):
- `grab` true (the default): a ball within 20 units of the middle stops dead, **whatever the strength**, up to about 38 units per 10 ms.
  That is nearly every ball that rolls over it. `grab` false only bends its path.
- `strength` (default 20, a guess) decides how far out a slow ball is still pulled in: at radius 45 and speed 10, 26 units to the side with
  20, 44 with 50. At speed 20 it hardly matters: 18 to 20 units.

So set `radius` and `grab` from what the real magnet does on video, and the strength last. To try one without the game:
`Play-Test.ps1 -Scenario 'hold: x,y 0,-8.6 x3 coil 16'` with the magnet's own x and y. The coil comes on 1 s after the ball starts, for 1.6 s;
thrown up the table at 8.6, the ball is back after 1.3 s.

## A wire ramp

A `ramp` with a `ramp_type`: 1 = four wires, 2 = two, 3 = three with the side rail on the left in driving order, 4 = three with it on the right,
5 = one wire (a ball guide). `points`, `height_bottom` and `height_top` as on every ramp. What VPX does differently (read in `ramp.cpp`):

- **One width.** VPX doesn't read `width_bottom` and `width_top` of a wire ramp: it collides as wide as its wires are apart plus 20. `gen_table.py` sets
  that from `width_bottom`, so the spec's width holds, and stops when `width_top` differs. Take 52 to 56. Measured with real balls on a ramp 55
  wide, 2026-12-22: the ball's middle runs at most 2.6 off the ramp's, 25.0 to 25.2 over its floor. Before that fix the same ramp was 58 wide.
- **Its own side walls.** `wall` is not read: 62 high with four wires, 31 with two; with three 62 on the side rail's side and 18.5 on the other.
- A single wire is a wall 31 high and `width_bottom` thick (6 to 8).

Ramps that join (6 units or less apart) are drawn as one piece. The look is `scripts/wire_look.py`: `{"by": "wire_look"}` in the looks file's "add" draws
every wire ramp of the spec; a looks file without "playfield" is allowed, so this works before there is a photo. Run `wire_look.py <spec> --check` when a
wire ramp is new or moved. It says when a ball would stand in a wire and which width is right, and lists the uprights with what each stands on.

Not there: turns that lean, rails that spread or end early (a hole in the floor at the end, a stop loop), upright loops.

## What the tests work out from the spec

`scripts/table_places.py`: the shooter lane and the resting ball from swPlunger; the height at which a ball is back, the cradles and the lanes
from the flipper pivots; the slings' sides from the middle between the flippers. `templates/autotest*.vbs` have names for them (`%LANE_X%`),
`gen_table.py` fills them in, and `suite_report.py`, `plot_tracks.py` and `flip_contact.py` use the same ones. On Elvira each formula gives the
number that was fixed there before.

Checked 2026-12-22:
- **Elvira unchanged:** her pack made before and after, 463 files for a real build and 468 for each kind of test build (AUTOTEST, real
  randomness, physics): 0 differ. Her suite and path reports from five old runs: the same text.
- **Other numbers,** through generator, script check, `-Convert` and `-Audit`, on Elvira's M1 geometry: The Munsters Pro; Deadpool Pro (trough 20 to
  25, lane 27, lanes without "outlane" in their names); a third flipper with a magnet, plain and VPW; the whole table moved by 24 and 60 units.
- **In VPX,** The Munsters Pro's real ROM on that borrowed geometry, one cabinet slot (`F:\Spike2\builder\munsters\dryrun\build`): basic check 10
  of 10 and 56 of 56 drops (`d1`); the game's own magnet coil held the ball (`d3`, `d5`); three shots from the third flipper at 50 % left the bat
  at the same speed and angle within 0.1 and 0.2 degrees (`d5`). A third flipper's **button** is not proven: this game has none.

## Still Elvira's, or per title

| Where | What |
|:--|:--|
| comments in `templates/autotest*.vbs` | they still say "y 1450" and name her runs; only the code has the title's numbers |
| `flipper_shots.roll`, `test.physics` | measured on her: leave them out until measured on the title |
| `scripts/check_wall_steps.py`, `light_model.py` | fixed boxes of her playfield |
| the harness's coins | it needs `swCoin1` and a START button: the Home Editions have no coin switches (set them to free play) |
