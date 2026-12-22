# Reading part places from the manual's figures

Until 2026-12-22 every position was read by eye off gridded crops. `scripts/read_figures.py` reads them, `scripts/draft_spec.py` makes the
first draft of the spec and a page with a small picture of everything that still needs a look. `scripts/Start-Title.ps1` runs these steps and the
ones round them, up to a build that has been played (`new-title-runbook.md`); this page is what they can read, and how well.

```
python -I -X utf8 scripts/manual_index.py <pdf> <work>\manual --devices <set>.csv            (no ROM set yet: --write-devices <file>.csv)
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
| Stand-up target | The face, a thin double line; its direction gives `rot`. On a picture: a straight dark edge with bare wood before it, drop targets too | 0.9; on a picture 0.7 at most |
| Pop bumper | The round cap, also when half hidden; on a drawing of the bare playfield the bumper's holes and screws | 0.95; 0.6 when less than half of it shows |
| Insert | Round, triangle, arrow or square outline on the switch figure, seen again in the wood on the rubber figure | 0.95; 0.8 when only one figure shows it |
| Flipper | The bat's outline: pivot, length, rest angle | 0.9 when the lower two are a pair, 0.3 otherwise |
| Post, band | The far end of each leader line of the rubber figure, then the circle there; bands: two circles as far apart as that ring allows, with the band between them. On a line drawing the posts are the only filled round things | 0.9 circle on the drawing, 0.8 on the picture; a band on a line drawing 0.7 at most |
| Wall | A ball is rolled over the rubber figure (no ramps, no plastics on it), under a pop's cap up to its body. What it can't cover is solid. The outline then moves onto the switch figure's lines | 0.45 to 0.85: how much of it lies on a drawn line |
| Spinner | Its blade, a bar 56 to 80 long and 15 wide, at the end of the line that the "Playfield Assemblies, Top" page draws to it. Not drawn: the narrowest way across the lane by its number | 0.85; 0.6 by its number only; 0.5 when it isn't drawn |
| Hole that kicks the ball out | A ring or a box a little larger than a ball between the numbers of a switch and a coil of the same name. It has to be on the rubber figure too: a dome over the playfield isn't | 0.75; 0.55 for half a ring |
| Drop target | Its slot in the wood, 49 x 23 | 0.85; 0.7 when only half the slot shows |
| Gate | The frame, 40 to 91 long, by the same page's line or box. Without either: where a plate closed a lane | 0.85 by a line, 0.65 by a box, 0.75 across a closed lane |
| Up-post | A bold empty ring 24 across by the coil's number | 0.75 |
| Entry of a ramp | A steel plate with two rivets level with each other near its upper edge | 0.8; listed in `unplaced`, not built |
| Light beam, lock, magnet, motor | Only where the number stands | 0.35; 0.2 when one box holds several numbers |

One nearly as good second choice takes off 0.1 or 0.2, a hard to read number 0.15. Below 0.75 a part is on the page to look at; below 0.5 it isn't
built and stays in `unplaced` with `near`.

An insert is doubted for three more reasons (2026-12-22, from five on two manuals that were wrong and rated sure):

- **its number stands more than 14 units outside the outline** (0.25 less): so did four of the five; of 199 right ones 195 stood nearer. A lane's insert
  that is the mirror image of the other side's keeps its rating;
- `FLASH` is printed under the number (0.6 at most): the hole below a flasher can be anything;
- one lamp's colours, each with a number box of its own (`-R`, `-G`), were read at different places (0.4 at most).

**What is only a drawn line is opened** (2026-12-22), in two steps. `figure_floor.py` lays a ball on the finished walls together with the posts, bands,
slings, targets and pops, and opens the ways that can't be meant to be shut: a line between two floors; the upper end of an outlane or a return lane
(a wire ramp's lower end is often drawn just there, and its ring reads as a wall); a plate across the end of a rollover lane (usually a one-way
gate: with its frame found it is a `gate` in the draft, else it is open both ways, and `unplaced` has it with its place). Then `draft_spec.py` has `check_floor.py` mend the draft: pockets, level
floors, walls just before a target. So there is one set of rules for where a ball lies still, for a draft and for a finished spec. The spec's `opened`
lists all of it, and every wall's `src` says what was done to it. **A part no ball gets to after that is on the page to look at, however sure its place
looked:** of the five on two manuals two are at the wrong place; the other three look closed in by walls read off ramps and plates.

## Spinners, holes, drop targets, gates, posts, ramp entries (since 2026-12-22, `figure_devices.py`)

What the figures say and what is a guess. The guesses are marked `approx`, with the reason in `src`:

- **Place, size and angle** are read off the drawing.
- **Which way a gate opens** comes from its wire flap. It can only swing away from the frame, so a ball leaves on the side it is drawn on. On Elvira's
  gate, the only one with a known direction, that is right. Seen on both sides or on none: the gate swings both ways in the draft. So it does when a ball behind it would have no way back.
- **Which way a hole kicks** is the longest free roll from it that doesn't go straight between the flippers. On Elvira 272 degrees, her spec has 268. How hard (22) is a guess.
- **The open side of a hole** is where the wall round it is thinnest, never toward the shooter lane.
- **What a coil does to a post** comes from its name: UP POST comes up while the coil is on, any other goes down.
- The list's part numbers lead to the assembly's page. A gate that belongs to a ramp or to the back panel isn't on the playfield and stays in `unplaced`.

| On the playfield | Elvira | Avengers Pro | Ghostbusters Pro |
|:--|:--|:--|:--|
| Spinners placed | 1 of 1: 10.8 units off, 2 degrees | 2 of 2 | 1 of 1, not drawn: about 20 from the line between its brackets |
| Holes with a switch and a coil | 1 of 2: 7.0 off (after mending 5.4). The cellar's is under the house | none in this game | 2 of 2, one by half a ring |
| Drop targets, with their coils | 0 of 1: under a plastic | 3 of 3 | 2 of 2 |
| Gates | 1 of 2: 6.0 off, 4 degrees, right way. The control gate isn't drawn | 1 of 3 | 2 of 6. Three of the others are on the ramp or the back panel, one has no floor round it in the draft |
| Up-posts | 0 of 1 | 1 of 1 | 1 of 2 |
| Ramp entries, place only | 3 of 3: 7.5, 14.3 and 0.9 off, width within 1.4, direction within 3 degrees | 2 of 2 | 2 of 2 |

Elvira's distances are against her finished spec (`check_figures.py`, "DEVICES"; the ramps by hand). The other two were judged by eye on the figures: what is counted as placed lies on
its drawn part, except two on Ghostbusters. Its spinner isn't drawn, and the half ring of its subway hole may be only the lip a ball rolls out over. The directions of the
gates and kicks there are unproven. All sizes in the tool were measured on these three manuals, so the next one is the real test.

The numbers are read from the pixels against the device list: a number the game doesn't have can't be read. Pages that are pictures are lined
up with the switch figure by themselves (Elvira: median miss 0.4 to 0.5 units on all of them, where the map made by hand was up to 28 off).

## Measured on Elvira (2026-12-22, `check_figures.py` against `titles/ehoh/spec.json`)

47 units are an inch, a ball is 50 across.

| | Found by the outline | Off (median, worst) | Not found |
|:--|:--|:--|:--|
| Flippers | 2 of 2 | pivot 1.0 and 1.5, length 1.4, angle 0.9 degrees | |
| Switches with a place in the spec (34) | 22, one of them (left loop) marked to look at; and the shooter lane's slot | 1.6, 34 | 11, now 9: the ramp, lock and crypt light beams and the drop target. Their number is 10 to 82 units from the part, median 34 |
| Inserts (71) | 70 within 5 units; 65 of them sure enough not to look | 0.1, 2.2 for the sure ones | the FOR SALE sign, which isn't an insert |
| Posts (22) | 20, 18 of them within 5.1 | 1.7, 30 | 2 that the rubber figure doesn't number (they came from photos) |
| Walls: outline a ball touches (14,554 units) | 49 % within 4 units, 65 % within 8, 77 % within 15; lower two thirds of the table 53, 76 and 90 % | | the walls in the house and the garage, and what lies under the bottom pop's cap: the figure shows ramps, brackets and plates there |

- **The spec is not the truth everywhere.** The two worst switches are the outlanes: the rubber figure shows both slots whole, at y 1457 to 1535,
  so their middle is 1496. The spec has 1530, read by eye from the half that shows. The return lanes are 13 lower than drawn.
- The walls' numbers were 51, 67 and 78 % before the floors were opened, but 2,804 units of the outlines then were cuts through whole walls that
  happened to lie on real ones. Without those cuts: 49, 64 and 76 %.
- **A ball gets to every switch of milestones 1 and 2 that has a place, and lies nowhere for ever**: `check_floor.py` on the fresh draft, 2026-12-22. The
  first draft had no way to both top lanes, all three pops, the pop target and the right loop.
- On a later state of the spec (commit 3e7d9a7a1, 14,790 units of outline) the walls are 53, 66 and 78 %, before and after the last repairs.
- The one post that is 30 off (`Post_TopLaneR_Bot`): the leader line ends at one screw, the spec has the next one. Not settled.
- **The tool was made on this manual.** The inserts' places in the spec came from the same drawing, so 0.1 means "the same circle", not
  a second measurement. Run `check_figures.py` on the next title too, once its spec is done.
- The draft itself: all 17 lines of milestone 1 filled in and 13 of the 19 devices of milestone 2; script check and `-Convert` pass without a
  change by hand. Played on SERVER the same day (`new-title-runbook.md`, last section).

## What to expect of a manual the tool has not seen (2026-12-22)

| Manual, first run | Flippers | Switches right | Inserts right | Draft |
|:--|:--|:--|:--|:--|
| Avengers Infinity Quest Pro (Spike 2, 2020), tool made on Elvira alone | 0 of 3 | 2 of 30 | 18 of 73 | made, nothing to play on |
| Ghostbusters Pro (Spike 1, 2016), after the repairs on Avengers | 2 of 2 | 16 of 44 | 55 of 74 | made |
| Batman, The Dark Knight (S.A.M. system, 2008), after the repairs on both | 0 of 2 | 0 of 50 | 2 of 79 | none: it stops |

Avengers' and Batman's rows are with pages, frame and device list given by hand: untouched, the chain stopped at its first step. The two Spike manuals are
laid out alike: what was learned on one helped on the next. All three titles' drafts with places (Elvira, Avengers, Ghostbusters) now pass `check_floor.py`
and `gen_table.py`'s geometry check and give a table pack; none of the two new ones was loaded in VPX or played. **Batman's is an older layout and the tool can't read it.** Its headings
and numbers are no text, so `manual_index.py` finds nothing by itself. The numbers
are white on black in another typeface and the figures 75 dpi; the driver figure shows the playfield from below; its device tables are grids. Since
then a page can be given with `--page`, and a figure that no other one lies over is no longer taken for the reference. The number boxes are not read yet.

**Its ratings held there:** of the few inserts it reads on Batman two were rated sure on the first run and one of them was wrong; with the rules above
again two, both right, and all wrong ones are marked. What it then took for two flippers were none: now a flipper is only sure when the lower
two are each other's mirror image (all seven real ones are), and the draft leaves the others out.

## The two Spike manuals

Neither has a ROM set or a spec here, so right and wrong were **judged by eye** on the figures. Kept in `F:\Spike2\builder\manual-test`.

**In both of them every playfield figure is a 150 dpi picture.** Elvira's switch figure, a drawing with every line in it, is the exception. The
reader as it was made on Elvira stopped at once on both. Since then a picture is the normal case: the switch, light and driver figures are laid
over each other without their number boxes, and the areas between the lines are followed (`figure_trace.py`).

| | Avengers: before | after | Ghostbusters: before | first try | after |
|:--|:--|:--|:--|:--|:--|
| Flippers | 0 of 3 | 3 | 0 of 2 | 2 | 2 |
| Switches with a place of their own (30 and 44): right | 2 | 17 | 0 | 16 | 22 |
| wrong, all of them marked to look at | 0 | 1 | 0 | 4 | 5 |
| only the number's place, or not read | 28 | 12 | 44 | 24 | 17 |
| Inserts, by number box (73 and 74): right | 18 | 64 | 0 | 55 | 64 |
| wrong (of these rated sure) | 6 (5) | 1 (0) | 0 | 7 (6) | 7 (0) |
| rated sure in all | 20 | 47 | 0 | - | 53 |
| half an outline, only the number's place, or not read | 49 | 8 | 74 | 12 | 3 |
| Slings | 1 | 2 | 0 | 2 | 2 |
| Posts read (not judged one by one) | 10 | 10 | 0 | 36 | 37 |

"Before" had the frame and the device list given by hand. "First try" is the repaired reader's first look at Ghostbusters; Avengers and Elvira's
pages as pictures were what it was repaired on. Afterwards Ghostbusters' own faults were repaired too. One of the 16 switches counted right in the
first try is probably wrong as well: the right pop, noticed later (below).

**Ghostbusters against a table somebody else made** (2026-12-22): another author's LE table names its parts by switch and lamp number. It was used
only to count, never as a source: its places are that author's estimates, and where the two disagree the drawing decides. The two tables were first
laid over each other (scale 0.993, 4.8 units aside, by 53 inserts).

| | Compared | Within 10 units | 10 to 25 | Farther | Median, worst |
|:--|--:|--:|--:|--:|:--|
| Inserts rated sure: before the repairs, now | 54, 53 | 53, 53 | 0, 0 | 1, 0 | 1.6, 59; now 1.5, 9.0 |
| Inserts to look at: before, now | 8, 9 | 8, 8 | 0, 0 | 0, 1 | now 1.4, 59 |
| Switches rated sure: before, now | 9, 12 | 9, 12 | 0, 0 | 0, 0 | 2.6, 5.7; now 2.8, 7.0 |
| Switches to look at: before, now | 14, 11 | 7, 5 | 4, 4 | 3, 2 | 9.0, 77; now 10.4, 77 |
| Only the number's place: switches | 14 | 0 | 0 | 14 | 66, 150 |
| Flippers | 2 | 2 | 0 | 0 | 1.9, 2.2 |
| Posts, to that table's nearest peg: before, now | 36, 37 | 23, 27 | 2, 2 | 11, 8 | 7.4, 116; now 6.2, 83 |

- It found one mistake the eye had missed: the right pop was 64 off. The drawing shows it too, by the bumper's holes, and that is how it is read now.
- Posts are the weakest part on a line drawing: of 16 rated sure 12 lie within 10 units of a peg there (before: 8 of 14).
- Left out, because one side doesn't have them under that number: inserts 54, 91, 92, 107, 122, 128, 131, 133, 134, 137 (flashers and house lamps there) and
  103 to 105, 138, 139; switches 7, 8 (the LE has magnets for slingshots), 11, 12, 15 to 21, 41, 42, 65, 66, 68 to 70 and 59.

What the manuals do differently, and what the reader does now:

- **The rubber figure comes in three kinds.** Elvira: shaded greys, no ramps. Ghostbusters: thin lines on white, the bare playfield, smaller than the
  other figures, no apron (its edge now comes from the switch figure). Avengers: a coloured view on wood grain **with** wire ramps and see-through
  plastics. There an insert that isn't seen proves nothing, and the walls behind the ramps are guesses.
- Number boxes: ranges in two lines (`66-` over `64`), two numbers in one box without a dash, `FLASH` under a number.
- Names: `LEFT SLING`, `LEFT RETURN OUTER`, `LEFT 3 BANK-TOP`, `(P)KE`; colours as `-RED`, `-GRN`, `-BLU` or cut off by a narrow column.
- Lanes may lie side by side, 32 apart. A third flipper gets its coil and its end-of-stroke switch when only one of each is left over.

**What a person still has to do there:** light beams, locks, ramp switches and star rollovers (only their number's place is known);
targets half under a plate; lamps in toys and flashers; one box for several lamps; three posts in one band (only two are read), and the bands on
a line drawing (five of Ghostbusters' ten join the wrong posts, all marked); and everything the page to look at lists.

## With less to go on

| Missing | What is left (Elvira, same day) |
|:--|:--|
| No rubber figure | 17 switches and 61 inserts within 5 units, both flippers; no posts, no walls, no slings |
| The switch figure is a picture too (tried with page 17 as a 150 dpi picture) | 8 of 8 rollovers on their slots, pops 3 of 3, both flippers (pivots 1.5 and 2.2 off); 8 of 11 targets within 6 units, the other three 15, 23 and 42 off and marked to look at; 66 of 71 inserts within 5 units, all within 10.2; 20 of 22 posts, as from the drawing; walls 32, 61 and 73 % |

## Known gaps

- **Heights, the ramps behind their entries, toys** are not on these figures. Assembly pages and photos: `assets.md`.
- A ramp's flap or a toy drawn across a way closes it. The page lists every floor a ball could lie on and doesn't get to. What else was drawn over a
  floor (a pop's cap, a line, a plate, the wall before a target) is opened while reading and drafting. Each opening is a guess with its reason in `src`.
- Under a pop's cap the figure shows nothing: a wall that runs on under it is missing in the draft.
- The slings' corners sit at screws near the plastic's corners, which are not always the rubber's posts: on Elvira 9 to 23 units from the spec's.
  Most of that was the spec: its slings ran through the posts' middles (lesson 110).
- Walls are named `Solid_01` and up, one outline for everything that hangs together, 50 high. The guides that hand the ball to a flipper still have to be
  computed from the bat (retro M3), not taken from here.
- The shooter lane's switch goes to the ball's resting place, not to its drawn slot.
