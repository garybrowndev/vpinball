# A new title: from its manual to a first milestone that plays

One command, on SERVER, nothing on the cabinet and nothing in git. It was tried by pretending Elvira was new (2026-12-22): only her manual and
her ROM set, no number from `titles/ehoh/`. What came out is at the end, with a second manual that got as far as the build.

## What must be there

| What | Where from |
|:--|:--|
| The ROM set, `<set>.zip` in one of `F:\Spike2\roms-*` | `spike-tables`, Gary ticks Stern's licence once per card (`assets.md`) |
| The operations manual as PDF, in `F:\Spike2\builder\<work_folder>\source\` | `scripts/stern_sources.py "<title>"` gives its address (`assets.md`) |
| The name: `<Game> (Stern <year>)`, with the model when there are several | `next-titles.md` |
| One free test slot, and later a second one | `scripts/Show-Slots.ps1` |

## The command

```powershell
pwsh -File scripts/Start-Title.ps1 -Set munsters_128 -Manual F:\Spike2\builder\munsters\source\Munsters_Pro_web.pdf -WorkFolder munsters -Name 'The Munsters Pro (Stern 2019)'
```

Run it with `run_in_background`. It prints one line per step and writes `<work_folder>\start\report-d1.md`, one per build. A step whose output is there is kept;
`-From <step>` does that step and the later ones again.

| Step | Script | Gives |
|:--|:--|:--|
| devices | `Get-DeviceList.ps1` | every switch, coil, motor and lamp the game has, with its number |
| rom | `New-TestRom.ps1`, beside all the others | the test ROM folder with Guided Setup done, `guided-setup.png` |
| manual | `manual_index.py` | the pages of the figures, the switch figure's frame; the manual's numbers against the game's |
| figure | `render_figure.py` | `manual\pf_switches.png`, 1 px = 1 VPX unit |
| read | `read_figures.py` | `manual-read\places.json`, `walls.png`: places with a confidence. Walls that are only a drawn line are opened (`figure_floor.py`) |
| draft | `draft_spec.py` | the first spec, `look.html` |
| mend | `check_floor.py --mend` | the same question on the finished draft: can a ball get to every switch, does it lie anywhere? Clears what is left. **`title\spec.json`**, `start\floor.png` |
| overlay | `overlay_spec.py` | `start\overlay.png` |
| build | `Build-Table.ps1 -AutoTest` | `build\d1` (d2, d3 ...) |
| basic | `Suite-Test.ps1 -Server 1` | a ball is served, plunged, flipped and drained; then one is let go everywhere |
| play | `Play-Test.ps1` | flipper shots, every switch, every lamp |

`title\` is the title's folder until it is worth keeping. `Build-Table.ps1`, `Play-Test.ps1` and `Suite-Test.ps1` take its full path as `-Title`.

## What each check proves, and what it can't see

| Check | It proves | It can't see |
|:--|:--|:--|
| manual: numbers | the switch, coil and lamp tables of the manual have the game's numbers. Exit 1 lists the ones that differ: the game is right | whether the number on the figure points at the right thing |
| read: confidence | how clearly an outline was found near the number. Under 0.75 it is on `look.html`; under 0.5 it isn't built | anything with a height: ramps, toys. Which way a gate opens and a hole kicks are guesses (`figures.md`), and how hard it kicks |
| mend: the floor | every switch of milestones 1 and 2 can be reached by a ball (exit 1 only for milestone 1), it touches every target, comes into the outlanes and return lanes from above, and rests nowhere. It named the places where balls lay in VPX to within 2 units | heights: a ramp is a wall to it, and a way under a toy is closed. Speed: a ball can get there, not that a shot does |
| build | script syntax, no lost keys, no part VPX can't load, none that stands in the ball | whether anything is in the right place |
| basic, 10 items | the game serves, both flippers answer their buttons, every drain drains, the next ball comes, none is lost | shots |
| drop sweep | a ball let go anywhere comes back by itself | places the ball only reaches fast, or with other balls in play |
| play: flips | what each point of the bats hits, three times each | whether that is the shot the real table has there |
| play: lamps | which lamps the ROM lit, and that they are where the spec has them | lamps the game keeps for later: never lit in the test is not broken |

`TRAPPED` and `NOT BACK` in the play test are read like the drops: the ball was put somewhere and did not come back. `RESCUE` is the harness catching a
ball before the drain: no fault.

## After the first build

1. **Look at four pictures** (the report lists them). `guided-setup.png`: the menu comes and goes; no script can tell. `floor.png`: every blue box
   is a place where a wall was opened, with its reason in the report. `overlay.png`: parts on their drawn places. `look.html`: what was read less surely.
2. **Settle every opened place from the manual's assembly pages** (the spec's `opened` = while reading, `mended` = afterwards):
   - `cap`: always right. The ball rolls under a pop's cap.
   - `joined`: only a line of the drawing closed the way. Is it a flap, a ramp's front edge, a plastic's rim? Then the way is open at the wood.
   - `plate`: most likely a one-way gate drawn from above. Where its frame was found the draft has a `gate` part, one-way when its flap shows which way.
     Test it with a ball from each side. Without a frame the way is open both ways, and `unplaced` has a note.
   - Every part with "a guess" in its `src`: a gate's direction, a hole's kick, what a post's coil does. The rules or a video settle them.
   - `pocket`: often a number box hides the way out. The rubber figure and the overhead photo show it.
   - `hole`: the open side of a hole that kicks, where the wall round it is thinnest. The assembly page or a photo shows the real one.
   - `filled`: a shallow pocket was filled up to its lip. Between a pop and a wall this keeps the ball moving, where the real pop would kick it out.
   - `face`: the target's face was read off a line, the wall before it off a coarser picture. The wall goes back to the target's line.
   - `lane`: an outlane or return lane has to be open from above; its number box or an insert beside it often looks like a wall.
   - `drain`: moved a unit or two, out of a wall. `sloped`: a level edge that would hold a ball.
3. **Lanes with one end** (`one way` in the report): on a flat table many end at a toy. Write down which toy, for its milestone.
4. **Change `title\spec.json`** by hand, then `Start-Title.ps1 ... -From build`: it builds the next `dN` and plays it. From then on the script never
   writes over your spec; `-From draft` puts a newly made one in `start\spec-new.json`.
   For one place only, use `Play-Test.ps1 -Scenario` (SKILL.md, step 5).
5. **Keep it:** copy `title\` to `titles/<set>/`, write its `README.md` (sources, the coverage map, what was settled how) and commit. Nothing cut
   from a manual goes with it. From here on `-Title <set>`.
6. **Then SKILL.md, step 1 "Rules first":** `rules.md`, the review gate with Gary, the shot list. With the first entry in `suite.shots` the suite no longer runs
   the basic check, so have that one pass first.

## What is left for the next milestones

The draft puts in what a flat table can have. All other devices are in `unplaced`, each with a guessed part, a milestone and, where its number stands,
`near`. `scripts/new_title.py left title\spec.json` lists them.

| What | Why the draft leaves it out | Where to get it |
|:--|:--|:--|
| Spinners, holes, drop targets, gates that the reader didn't find | under a plastic or a toy, or on the back panel (since 2026-12-22 the others are in the draft) | the assembly page, the overhead photo |
| Holes a ball enters elsewhere (a subway, a crypt) | the draft's hole only takes a ball that rolls into it | `locks` in the spec, with the entry as its own part |
| Ramps with their switches | no heights on a figure from above, and the path runs under plastics. `unplaced` has each entry: place, width, direction (`up`), the plate's corners | photos for the path, the ramp's assembly drawing for the heights, to scale (lessons 88, 89) |
| Locks, motors, toys | which switch belongs to which position | the device list's motor rows, the ROM's own readme |
| Guides that hand the ball to a flipper | traced walls miss the bat's edge by a few degrees: the ball hops | computed from the bat (retro M3) |

## When a step stops

| What it says | What to do |
|:--|:--|
| `no <set>.zip` | the ROM set isn't in any `F:\Spike2\roms-*`: `spike-tables` |
| `no list` in `devices.txt` | SERVER is full: run `Get-DeviceList.ps1` with more `-Seconds` |
| `no switch figure found` | the manual names it in other words: look in `manual\text.txt`, then add the words to `TOP_VIEWS` in `manual_index.py`, or give the page: `manual_index.py ... --page switches=7 lights=9` |
| the switch figure is a picture | give its wood frame by hand to `read_figures.py --frame <page> <x0> <y0> <x1> <y1>` and `render_figure.py`. Much less is read then (`figures.md`, "With less to go on") |
| `no room for a ball above the flippers` | a wall outline covers the middle of the table: look at `walls.png`; the frame or the fit of the rubber page is wrong |
| mend, exit 1 | the report names what is still closed or where a ball still rests. It is built and played all the same |
| `New-TestRom.ps1 failed`, or the picture still shows the menu | `-Redo -At <seconds>`, well after the second at which the menu came up (its header explains) |
| basic: `trough` or `plunger` fails | the shooter lane: `spec-format.md`, "Parts of milestone 1" (width, `BallRelease`, `swPlunger`) |
| basic: `flipper` fails | its button number in `devices\<set>.cabinet.txt`, and the coil's row in the device list |
| a drop fails | `build\dN\basic\suite\report.md` gives a ready `-Scenario` line for it. `check_floor.py title\spec.json` should show the same place |

## How it went on Elvira

Before = the documented steps at commit 508e45a8b, typed one by one. After = `Start-Title.ps1` from an empty folder, with the tools of the same day's end; the
last fix came after its first test run, so the numbers from the mend on are from a second one (`-From mend`). Both on SERVER, 2026-12-22, with other
sessions' tests running beside them. No number from `titles/ehoh/` went in, and no hand touched the spec.

| | Before | After |
|:--|:--|:--|
| Commands, and values typed from one step into the next | 11, 6 values | 1, 0 values |
| Hand fixes before a ball could be played | 0 | 0 |
| From the start to a build that can be played (with its ROM folder) | 9 min | 10 min |
| All tests done as well | 24 min, two copies at once | 23 min, one copy |
| Basic check | 10 of 10 | 10 of 10 |
| A ball let go everywhere | 121 of 122 came back | 134 of 134 |
| Switches walled off, or behind a wall's edge (of 25) | 15 | 0 |
| Switches closed in the plain play test (of 25) | 18 | 25 |
| Balls trapped or not back in it | 10 lines | none |
| Switches flipper shots closed, every 10 % of the bats, three each (without slings and lanes) | 25, 26, 27, 74, 91 | 25, 32, 45, 46, 65, 66, 67, 74, 75, 90, 91 |

Lamps: 108 and 109 of 112 lit in these two runs, all 112 in others the same day. Which ones stay dark depends on how the games went.

Seconds per step (after): devices 146, manual 10, figure 1, **read 361**, draft 11, mend 42, overlay 1, build 21; **rom 520** beside them; basic check and drops
251, play test 531, without waiting for a slot. The gain is not time (the first run had its slow step in the background too) but what comes out.

**A second manual: Avengers Pro** (`aiq_112`, all its figures are pictures; its ROM set isn't on SERVER, so nothing was played). The same steps one by one: 42 parts
placed, of milestone 1 only the left slingshot missing, 6 of milestone 2 missing. The first try stopped at the build: the right drain stood a unit inside a wall, and both
lanes on the right were closed from above. `check_floor.py` has a rule for each since then, and the table builds without an error. 4 targets and
lanes are still walled in (33, 40, 50, 52). So expect some work by hand where the switch figure is a picture.

**Next to Elvira's own first two milestones,** which were made by hand from the same manual on 2026-12-20:

| | M1 (r7) | M2 (r10) | The draft |
|:--|:--|:--|:--|
| Switches with a place | 10 | 26 | 23: M2's without the cellar VUK 48, the spinner 81 and the crypt hole 86 |
| How far these are from today's places, median (today's partly come from the same drawing) | 7 units (M1's 10) | 14 (the 23 both have) | 3 and 2 |
| Pieces of wall, posts, bands | 12, 0, 0 | 12, 0, 0 | 10 large ones, 20, 4 |
| Lamps | none | 156 light parts | 151 light parts, 112 lamps |
| Holes that kick the ball out | none | 2 | none |

**Since the afternoon of the same day spinners, holes, drop targets, gates and up-posts come in too** (`figures.md` has the count for all three manuals). For Elvira that is the
spinner, the crypt hole and the top right gate, again from the manual alone. Played on SERVER (`F:\Spike2\builder\draft-devices\ehoh\build\d1`): basic check 10 of 10, 126 of 126
drops came back, log clean. A ball rolled into the hole three times: the game saw 86, fired coil 17 about 1.5 s later, and the ball crossed to the left bank each time. The spinner
closed 81 three of three. The gate let three balls through to the top lanes and stopped three from behind.
The longer play test (`build\d2`): all 27 switches in the draft closed, no ball trapped, only the skill shot's lamp 183 never lit. Of its flipper shots, every 10 % of the bats three times, one reached
the spinner and none the hole. The other two drafts build, but can't be played here: their ROM sets aren't on SERVER.

The table above is the draft before that: M2 without holes and spinner, on walls that were first drawn in M3. What it can't do: the left loop 32 is a dead end at the house, and the right
loop 83 leads into the top lanes both ways, where a gate was drawn (one-way since then). No ramps, locks, drop target, motors; ground under a
ramp or a big plastic counts as wall, so the way out of the pops is narrower than on the real table.
