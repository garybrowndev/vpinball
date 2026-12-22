# Reading part places from the manual's figures

Until 2026-12-22 every position was read by eye off gridded crops. `scripts/read_figures.py` reads them, `scripts/draft_spec.py` makes the
first draft of the spec and a page with a small picture of everything that still needs a look. `scripts/Start-Title.ps1` runs these steps and the
ones round them, up to a build that has been played (`new-title-runbook.md`); this page is what they can read, and how well.

```
python -I -X utf8 scripts/manual_index.py <pdf> <work>\manual --devices <set>.csv
python -I -X utf8 scripts/read_figures.py --pdf <pdf> --index <work>\manual\index.json --devices <set>.csv --out <work>\manual-read
python -I -X utf8 scripts/draft_spec.py --places <work>\manual-read\places.json --pdf <pdf> --index <work>\manual\index.json ^
       --devices <set>.csv --work <work_folder> --title "<Game> (Stern <year>)" --out <work>\manual-read\spec-draft.json
python -I -X utf8 scripts/check_floor.py <work>\manual-read\spec-draft.json --mend <work>\title\spec.json ^
       --picture <work>\manual\pf_switches.png --out <work>\start\floor.png
```

Then open `floor.png`, `<work>\manual-read\look.html` and `walls.png` and correct `<work>\title\spec.json` (its `-lights.json` lies beside it).
Everything in `manual-read` shows Stern's drawings: it stays in the work folder.

## What it reads, and how sure it is

| Part | How | Confidence |
|:--|:--|:--|
| Rollover | The slot in the wood, 8.8 x 78.8 units on every Stern game. With one end under a plastic: placed from the other end, then checked on the rubber figure | 0.95 whole or checked, 0.7 on the rubber figure only, 0.6 one end only |
| Stand-up target | The face, a thin double line; its direction gives `rot` | 0.9 |
| Pop bumper | The round cap, also when half hidden | 0.95 |
| Insert | Round, triangle, arrow or square outline on the switch figure, seen again in the wood on the rubber figure | 0.95; 0.8 when only one figure shows it |
| Flipper | The bat's outline: pivot, length, rest angle | 0.9 |
| Post, band | The far end of each leader line of the rubber figure, then the circle there; bands: two circles as far apart as that ring allows, with the band between them | 0.9 circle on the drawing, 0.8 on the picture |
| Wall | A ball is rolled over the rubber figure (no ramps, no plastics on it), under a pop's cap up to its body. What it can't cover is solid. The outline then moves onto the switch figure's lines | 0.45 to 0.85: how much of it lies on a drawn line |
| Light beam, hole, spinner, drop target, lock, coil | Only where the number stands | 0.35; 0.2 when one box holds several numbers |

One nearly as good second choice takes off 0.1 or 0.2, a hard to read number 0.15. Below 0.75 a part is on the page to look at; below 0.5 it isn't
built and stays in `unplaced` with `near`.

**What is only a drawn line is opened** (`figure_floor.py`, 2026-12-22). A ball is laid on the finished walls together with the posts, bands, slings,
targets and pops, and what can't be meant goes: a line between two floors; a plate across the end of a rollover lane (usually a one-way gate:
it is open both ways in the draft, and `unplaced` has it with its place); a wall just before a target's face; a pocket or a level floor where a ball
would lie for ever. The spec's `opened` lists all of it, and every wall's `src` says what was done to it. `check_floor.py` looks at a finished
spec by the same rules.

The numbers are read from the pixels against the device list: a number the game doesn't have can't be read. Pages that are pictures are lined
up with the switch figure by themselves (Elvira: median miss 0.4 to 0.5 units on all of them, where the map made by hand was up to 28 off).

## Measured on Elvira (2026-12-22, `check_figures.py` against `titles/ehoh/spec.json`)

47 units are an inch, a ball is 50 across.

| | Found by the outline | Off (median, worst) | Not found |
|:--|:--|:--|:--|
| Flippers | 2 of 2 | pivot 1.0 and 1.5, length 1.4, angle 0.9 degrees | |
| Switches with a place in the spec (34) | 22, one of them (left loop) marked to look at; and the shooter lane's slot | 1.6, 34 | 11: the ramp, lock and crypt light beams, spinner, drop target, crypt hole. Their number is 10 to 82 units from the part, median 34 |
| Inserts (71) | 70 within 5 units; 65 of them sure enough not to look | 0.1, 2.2 for the sure ones | the FOR SALE sign, which isn't an insert |
| Posts (22) | 20, 18 of them within 5.1 | 1.7, 30 | 2 that the rubber figure doesn't number (they came from photos) |
| Walls: outline a ball touches (14,554 units) | 49 % within 4 units, 65 % within 8, 77 % within 15; lower two thirds of the table 53, 76 and 90 % | | the walls in the house and the garage, and what lies under the bottom pop's cap: the figure shows ramps, brackets and plates there |

- **The spec is not the truth everywhere.** The two worst switches are the outlanes: the rubber figure shows both slots whole, at y 1457 to 1535,
  so their middle is 1496. The spec has 1530, read by eye from the half that shows. The return lanes are 13 lower than drawn.
- The walls' numbers were 51, 67 and 78 % before the floors were opened, but 2,804 units of the outlines then were cuts through whole walls that
  happened to lie on real ones. Without those cuts: 49, 64 and 76 %.
- **A ball gets to every switch of milestone 1 and lies nowhere for ever**: `check_floor.py` on the fresh draft, 2026-12-22, nothing to mend. The draft
  before had no way to both top lanes, all three pops, the pop target and the right loop.
- The one post that is 30 off (`Post_TopLaneR_Bot`): the leader line ends at one screw, the spec has the next one. Not settled.
- **It is one manual, and the tool was made on it.** The inserts' places in the spec came from the same drawing, so 0.1 means "the same circle", not
  a second measurement. Expect worse on the next manual, and run `check_figures.py` again once its spec is done.
- The draft itself: all 17 lines of milestone 1 filled in and 13 of the 19 devices of milestone 2; script check and `-Convert` pass without a
  change by hand. Played on SERVER the same day (`new-title-runbook.md`, last section).

## With less to go on

| Missing | What is left (Elvira, same day) |
|:--|:--|
| No rubber figure | 17 switches and 61 inserts within 5 units, both flippers; no posts, no walls, no slings |
| The switch figure is a picture too (tried with page 17 as a 150 dpi picture, frame given by hand: `--frame`) | 5 of 9 rollovers right, one wrong, three not found; pops 3 of 3; 69 inserts within 5 units, 53 of them sure; 20 posts, 9 of them 5 to 14 off and one 30; walls 41, 51 and 63 %. No targets, no flippers |

## Known gaps

- **Heights, ramps, toys, gates, holes** are not on these figures. Assembly pages and photos: `assets.md`.
- A ramp's flap or a toy drawn across a way closes it. The page lists every floor a ball could lie on and doesn't get to. What else was drawn over a
  floor (a pop's cap, a line, a plate, the wall before a target) `figure_floor.py` opens while reading; `check_floor.py` looks once more at the finished
  draft, with the ball's real size, and `--mend` clears what is left. Each opening is a guess with its reason in `src`.
- Under a pop's cap the figure shows nothing: a wall that runs on under it is missing in the draft.
- The slings' corners sit at screws near the plastic's corners, which are not always the rubber's posts: on Elvira 9 to 23 units from the spec's.
  Most of that was the spec: its slings ran through the posts' middles (lesson 110).
- Walls are named `Solid_01` and up, one outline for everything that hangs together, 50 high. The guides that hand the ball to a flipper still have to be
  computed from the bat (retro M3), not taken from here.
- The shooter lane's switch goes to the ball's resting place, not to its drawn slot.
