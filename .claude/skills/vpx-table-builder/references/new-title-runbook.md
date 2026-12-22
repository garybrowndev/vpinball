# A new title: from its manual to a first milestone that plays

One command, on SERVER, nothing on the cabinet and nothing in git. It was tried by pretending Elvira was new (2026-12-22): only her manual and
her ROM set, no number from `titles/ehoh/`. The two runs are at the end. **It is one manual, and the tools were made on it.** Expect more to do on
the next one.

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
| read | `read_figures.py` | `manual-read\places.json`, `walls.png`: places with a confidence |
| draft | `draft_spec.py` | the first spec, `look.html` |
| mend | `check_floor.py --mend` | **`title\spec.json`**, `start\floor.png` |
| overlay | `overlay_spec.py` | `start\overlay.png` |
| build | `Build-Table.ps1 -AutoTest` | `build\d1` (d2, d3 ...) |
| basic | `Suite-Test.ps1 -Server 1` | a ball is served, plunged, flipped and drained; then one is let go everywhere |
| play | `Play-Test.ps1` | flipper shots, every switch, every lamp |

`title\` is the title's folder until it is worth keeping. `Build-Table.ps1`, `Play-Test.ps1` and `Suite-Test.ps1` take its full path as `-Title`.

## What each check proves, and what it can't see

| Check | It proves | It can't see |
|:--|:--|:--|
| manual: numbers | the switch, coil and lamp tables of the manual have the game's numbers. Exit 1 lists the ones that differ: the game is right | whether the number on the figure points at the right thing |
| read: confidence | how clearly an outline was found near the number. Under 0.75 it is on `look.html`; under 0.5 it isn't built | anything with a height: ramps, toys, holes, one-way gates, which way a hole kicks |
| mend: the floor | every switch of milestones 1 and 2 can be reached by a ball (exit 1 only for milestone 1), it touches every target, and it rests nowhere. It named the places where balls lay in VPX to within 2 units | heights: a ramp is a wall to it, and a way under a toy is closed. Speed: a ball can get there, not that a shot does |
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
2. **Settle every mended place from the manual's assembly pages:**
   - `cap`: always right. The ball rolls under a pop's cap.
   - `joined`: only a line of the drawing closed the way. Is it a flap, a ramp's front edge, a plastic's rim? Then the way is open at the wood.
   - `plate`: most likely a one-way gate drawn from above. Find the gate on the assembly page, put in a `gate` part (`spec-format.md`) and test
     it with a ball from each side. Until then the way is open both ways, and `unplaced` has a note.
   - `pocket`: often a number box hides the way out. The rubber figure and the overhead photo show it.
   - `filled`: a shallow pocket was filled up to its lip. Between a pop and a wall this keeps the ball moving, where the real pop would kick it out.
   - `face`: the target's face was read off a line, the wall before it off a coarser picture. The wall goes back to the target's line.
   - `sloped`: a level edge longer than 25 units. Real ones never are.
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
| Spinners, holes, VUKs, drop targets | the figure shows a number, not the part | the assembly page, the overhead photo |
| Ramps with their switches | no heights on a figure from above | the ramp's assembly drawing, to scale (lessons 88, 89) |
| Locks, motors, toys | which switch belongs to which position | the device list's motor rows, the ROM's own readme |
| One-way gates | drawn as a plate | the assembly pages; direction by a ball from each side |
| Guides that hand the ball to a flipper | traced walls miss the bat's edge by a few degrees: the ball hops | computed from the bat (retro M3) |

## When a step stops

| What it says | What to do |
|:--|:--|
| `no <set>.zip` | the ROM set isn't in any `F:\Spike2\roms-*`: `spike-tables` |
| `no list` in `devices.txt` | SERVER is full: run `Get-DeviceList.ps1` with more `-Seconds` |
| `no switch figure found` | the manual names it in other words: look in `manual\text.txt`, then add the words to `TOP_VIEWS` in `manual_index.py` |
| the switch figure is a picture | give its wood frame by hand to `read_figures.py --frame <page> <x0> <y0> <x1> <y1>` and `render_figure.py`. Much less is read then (`figures.md`, "With less to go on") |
| `no room for a ball above the flippers` | a wall outline covers the middle of the table: look at `walls.png`; the frame or the fit of the rubber page is wrong |
| mend, exit 1 | the report names what is still closed or where a ball still rests. It is built and played all the same |
| `New-TestRom.ps1 failed`, or the picture still shows the menu | `-Redo -At <seconds>`, well after the second at which the menu came up (its header explains) |
| basic: `trough` or `plunger` fails | the shooter lane: `spec-format.md`, "Parts of milestone 1" (width, `BallRelease`, `swPlunger`) |
| basic: `flipper` fails | its button number in `devices\<set>.cabinet.txt`, and the coil's row in the device list |
| a drop fails | `build\dN\basic\suite\report.md` gives a ready `-Scenario` line for it. `check_floor.py title\spec.json` should show the same place |

## How it went on Elvira

@@RESULTS@@
