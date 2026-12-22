# The spec: what gen_table.py needs, and the smallest one that plays

Until now the only description was Elvira's own spec. This one was written for the second title, from `scripts/gen_table.py` and a
32-part test spec that went through the generator, the script check, `-Convert` and `-Audit` with another game's numbers
(2026-12-22, `F:\Spike2\builder\munsters\dryrun`; it was not started in VPX).

Start with `scripts/new_title.py new`: it writes the numbers. This page is for the parts it leaves in `unplaced`.

## Coordinates

VPX units, x to the right, y down toward the player, (0,0) at the back left corner of the wood frame. 47.06 units = 1 inch, a ball
is 50 across. Angles in degrees, 0 = up the table, clockwise. The table is as wide as the frame of the switch figure and as high as its
aspect makes it (`manual_index.py` prints both).

## Top level

| Key | Needed | Holds |
|:--|:--|:--|
| `table` | yes | `file_stem` (the .vpx name, with the build's own name), `table_name`, `author`, `version`, `rom`, `work_folder`, `width`, `height`, `playfield_image` (below the work folder, 1 px per unit) |
| `parts` | yes | every part, one per line, each with `type`, `name`, `src`, and `approx: true` when read by eye |
| `trough` | yes | `switches` (Trough 1 first), `jam`, `balls`, `coil` |
| `coils` | yes | `auto_plunger` is read; the others are for reading and coverage: the boards fire flippers, slings and pops themselves |
| `flipper_eos` | yes | `left`, `right` |
| `unplaced` | no | devices without a position (`new_title.py`); not built, counted as MISSING |
| `shots`, `test`, `flipper_shots`, `suite`, `plunge_tests` | no | tests: SKILL.md |
| `mechs`, `locks`, `motors`, `flaps` | no | from M5 on. `mechs` kinds: `post`, `drop_reset`, `gate`. **No magnet kind yet** |

## Parts of milestone 1

A table plays a whole game with these. Names in **bold** are fixed: the generator or the test harness looks for them.

| Part | Type | Keys, and what goes wrong without them |
|:--|:--|:--|
| **LeftFlipper**, **RightFlipper** | `flipper` | `x`, `y` (pivot), `length` (pivot to the centre of the end circle: the whole bat is about 32 longer), `start`, `end`. Raised angle 72 on Elvira, measured on video |
| LeftSlingShot, RightSlingShot | `wall` | 3 `points`, `sling: [0,1]` = the two points of the rubber face, `switch` |
| pops | `bumper` | `x`, `y`, `switch`, `radius` = drawn cap radius / 2. Never leave the radius out: the default is 45 (lesson 39) |
| outer walls, top arch, lane guides, apron | `wall` | `points` (closed outline) or `guide` (a line) with `thick`; `height`, `material` ("Metal" bounces as metal) |
| outlanes, return lanes, top lanes | `trigger` | `x`, `y`, `switch`, at the drawn slot and not at the label. Call the outlanes **sw1** and **sw6** even if their numbers differ: the test sweep plays parts with these names last |
| shooter lane switch | `trigger` | where the ball rests on the plunger tip, not where the figure draws it |
| shooter lane walls | `wall` | 64 to 72 units apart. A wider lane lets the ball rest beside the plunger (lessons 6, 47) |
| Plunger | `plunger` | `x`, `y` (its lower end, the table's edge), `stroke` 80, `speed_fire`. Without it the plunger key works as the Launch button |
| swPlunger | `trigger` | `role: impulse_plunger`, same spot as the shooter lane switch; `power`, `time` |
| BallRelease | `kicker` | `role: trough_exit`, `enabled: false`, about 55 above the ball's resting spot, `kick_angle` 180, `kick_force` 1: the ball has to roll onto swPlunger (lesson 55) |
| **Drain** | `kicker` | `role: drain` in the tip of the apron, with `fit_ok: "<why>"`: it lies between the apron's walls and the geometry check stops there otherwise |
| LeftOutDrain, RightOutDrain | `kicker` | `role: drain`, under the outlanes |
| **PinMAMETimer**, **PulseTimer** | `timer` | `interval` 1, `enabled` false. Without them the game stops or gets no switch (VPMU README) |

Before the first build: every wall that hands the ball to a flipper ends where the flipper's own top edge starts (computed, not traced:
retro M3), and no pocket is narrower than a ball.

## Numbers in the code that are Elvira's

A title whose table differs here gets wrong tests, not an error. The generator and the templates have to change; until then compare first.

| Where | Assumes | Holds for a title when |
|:--|:--|:--|
| `gen_table.py`, test sweep | the shooter lane switch is 22 (left out of the sweep) | its number is 22 (Deadpool Pro: 27, and there 22 is a trough switch) |
| `gen_table.py`, test sweep | outlanes are the parts named `sw1` and `sw6` (played last) | the parts have those names |
| `gen_table.py`, test sweep | the slings lie left and right of x 434 | the flippers' middle is near 434 |
| `gen_table.py` | two flippers, LeftFlipper and RightFlipper; any other one overwrites the right one's test data | no upper or lower flippers |
| `templates/autotest*.vbs` | shooter lane = x 850 and more, y over 1900; a ball is back at y 1450; cradles below y 1650 | the frame is about 952 x 2107 with the flippers near y 1776 |
| `scripts/suite_report.py` | the same heights (the lane comes from the spec) | same |
| `templates/spike2-lcd.nix` | a 1360 x 768 display | all but Bond 60th and the Home Editions (800 x 480) |
