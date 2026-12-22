# The Munsters Pro (Stern 2019): prepared, not chosen

> **Not chosen, Gary 2026-12-22:** "I don't want the second table to be monsters". He picks the next title himself, from the list:
> [`../../references/next-titles.md`](../../references/next-titles.md). **Don't download or build anything from this page.** It stays as an example of how a
> title is prepared, and because the skill's examples and the dry run use its numbers.

It was prepared for milestone M8: a new game reaches M1 (a flat table that plays a whole game) from a new spec.

**State when it stopped (2026-12-22):** everything that needs no download is done. No part has a place: positions come from the manual's figures.

## To download

Nothing here has been downloaded. All are on Stern's own pages, sizes read from the server on 2026-12-22. They go to
`F:\Spike2\builder\munsters\source\`, never into the repo.

| For | File | Bytes | Address |
|:--|:--|--:|:--|
| **M1** | `Munsters_Pro_web.pdf` (52 pages) | 7,643,528 | https://wp.sternpinball.com/wp-content/uploads/2020/02/Munsters_Pro_web.pdf |
| M1 check, M3 | `Pro Playfield.webp`, straight down, 1476 x 2500 | 4,922,532 | https://site-assets.plasmic.app/fd30f76b991a8774c9b6d1db9324b45f.webp |
| M4, M7 | `progamefeatured_photo_1.webp`, 2356 x 1612 | 5,385,260 | https://site-assets.plasmic.app/bf52d9591f9a8fe1c98eb30e9b3c3ee2.webp |
| M4, M7 | `progamefeatured_photo_2.webp`, 2352 x 1612 | 5,448,474 | https://site-assets.plasmic.app/f5a4f18c53cd8c359d7f776e20375361.webp |
| M4, M7 | `progamefeatured_photo_3.webp`, 2352 x 1612 | 5,126,830 | https://site-assets.plasmic.app/3cdd49e1a79375825769fb05ea7898af.webp |
| Rules (M2) | `Munsters-Rule-Sheet.pdf` | 1,889,050 | https://sternpinball.com/wp-content/uploads/2019/02/Munsters-Rule-Sheet.pdf |

M1 needs only the first. **No code card and no licence tick:** the ROM set is here. More photos of the page:
`stern_sources.py "munsters pro" --game the-munsters --photos all`. What the three feature photos show has not been looked at.

## What is here (SERVER, never in the repo)

| What | Where |
|:--|:--|
| ROM set, Pro 1.28.0 | `F:\Spike2\roms-A\munsters_128.zip` (2,645,374,100 bytes); the same size on the cabinet |
| Device list | `F:\Spike2\builder\munsters\devices\munsters_128.csv`, and the cabinet's numbers in `munsters_128.cabinet.txt` |
| Test ROM folder | `F:\Spike2\builder\munsters\pinmame-test`: see "Guided Setup" below |
| Dry run | `F:\Spike2\builder\munsters\dryrun`: Elvira's M1 geometry with this game's numbers. **Not this playfield, not for playing.** `build\d1` ran with the real ROM on the cabinet (2026-12-22): a ball served, plunged, flipped, drained and served again, basic check 10 of 10, 56 of 56 drops, no script errors |

## The game's numbers (device list)

55 numbered switches apart from the CPU board's, 41 of them on the two playfield boards; 18 coils and the GAME ON signal; 1 motor (the
shaker, in the cabinet); 6 balls. No motor, servo or position switch on the playfield, so no `motors` section.

Checked against the manual before downloading it: a public copy of its Driver and Switch Reference
([ManualsLib](https://www.manualslib.com/manual/1525888/Stern-Pinball-The-Monsters.html), p12 and p14, read as text) has the same
number and board address for all 18 drivers and the 30 switches on p14. `manual_index.py --devices` repeats that for every page.

| | |
|:--|:--|
| Trough 1 to 6, jam | 20, 19, 18, 17, 16, 15; 21 |
| Shooter lane, upper shooter lane | 22, 32 |
| Outlanes, return lanes | 1 and 6; **two on the left** (2, 3), one on the right (5) |
| Slings, pops, top lanes | 7, 8; 50, 51, 52; 53, 54 |
| Flipper buttons, EOS | 9, 10; 11, 12 |
| START, action button, coins, tilt, slam, coin door | 93, 90, 96 to 99, 101, 104, 1024 |
| Coils | 1 trough, 2 auto plunger, 3 and 4 flippers, 5 and 6 slings, 11, 12, 19 pops, 13 up post, 14 Grandpa eject, 15 trap door (Spot), 16 magnet, 17 Dragula kicker |

What the game wants of the table, from VPMU's notes (`src/spike2/README.md` in its repository) and Stern's readme in the ROM zip:

| Device | What it does |
|:--|:--|
| Trap door, coil 15 (held) | Spot pops up and opens the way to the Spot opto (68). Up at game start for a few seconds and when a ball is plunged |
| Up post, coil 13 | Held about 3 s as a ball leaves the shooter lane |
| Magnet, coil 16, with the Herman opto (45) | The game switches the magnet on after shots at Herman. A ball held there (45 stays closed) starts Herman Multiball; without one it lets go after about 8 s. Measured 2026-12-22 with the real code on borrowed geometry (`dryrun\build\d3\m3`): the coil comes on 0.03 to 0.05 s after 45 closes. With the ball held it stayed on 3.1 s, and 5 s later the game began to serve two more balls; when the ball had rolled on, three pulses of 0.05 s, 0.3 s apart |
| Dragula kicker, switch 29, coil 17 | A ball in the cup closes 29 and is kicked out later (about 20 s in their test) |
| Grandpa eject, switch 59, coil 14 | A plain scoop |
| Dragula target (28), Lily target (31) | Two targets on one switch each |

## Coverage: every page of the manual's parts section

From the contents list (same public copy). The manual numbers its headings 5.1, 5.2 and so on; confirm them with `manual_index.py`.

| Section (page) | Milestone |
|:--|:--|
| Playfield rubber parts, size chart (34) | M1 walls and guides, M3.2 posts and rubbers |
| Playfield assemblies, top (35): arch, spinner, Dragula car, Herman figure; bottom (36): boards, rails | M3.2; the figures M7 |
| Backbox, speaker panel, cabinet (37, 38) | not part of the table |
| Ball shooter, auto launch (39), ball trough (40) | M1 |
| Slingshot (40), flippers (41), pop bumper (42) | M1 geometry, M6 physics |
| Kicker (43): probably the Dragula kicker | M2 |
| Spot door, Spot coil, Spot plunger (43) | M5: the trap door under the left ramp |
| Herman, Herman mech, magnet (44) | M5; the figure M7 |
| Herman spotlight (44) | M2 lamp 166, M7 |
| Eject VUK (45), up-kicker (48) | M2: which of the two is the Grandpa eject is open |
| Dual target right, dual target left (45) | M2: Dragula and Lily, two targets each |
| Plastics 05, 09, 18, 19 (46), 22, 23, 30, 33 (47) | M7; for M4 check whether one carries a ball |
| Right wireform, left wireform, right ramp (48), left ramp (49) | M4 |
| Back panel (49) | M7: the S-P-O-T lamps 89 to 92 are on it |
| No heading found for: the up post (13), the spinner, gates | read them off the figures |

Top-view figures by page: drivers p13, **switches p16**, **lights p19**, rubbers p34, assemblies p35 and p36. Elvira's are p17, p22 and p38.

## Milestones, with the devices that have no place yet

`python -I -X utf8 scripts/new_title.py left titles/munsters/spec.json` prints the list: M1 13 devices and 5 kinds of geometry, M2 15, M4 2, M5 5.

| # | Here |
|:--|:--|
| M1 | Flippers, slings, 3 pops, 2 top lanes, 5 lanes, trough, shooter, auto plunger |
| M2 | Targets 28, 31, 37 to 41, spinner 34, orbits 64 and 65, upper shooter lane 32, Dragula kicker, Grandpa eject, all lamps (numbers to 171) |
| M3 | Orbits, lane guides, posts and rubbers |
| M4 | Left and right ramp with their wire rails, 69 and 70 |
| M5 | Trap door with Spot, magnet with the Herman opto (a trigger with role `magnet` and a mech of kind `magnet`: `references/spec-format.md`), up post |
| M6, M7 | Physics, looks |

## Looks: what is missing

Checked 2026-12-22 against `../../references/looks-runbook.md`, section 1. **Looks can't start yet.**

| Needed | Here |
|:--|:--|
| A spec that plays, with ramps, mechs and measured heights | No part has a place, the table has no `height` yet (`legacy_view.py` stops there). Comes with M5 |
| Lights file with every insert's outline | Missing. `draft_spec.py` writes a first one from p19, once the manual is here |
| Photo from straight above | Known, not downloaded. 1476 px wide, so at most 1.55 px per unit; a 4K screen shows about 1.8. `stern_sources.py ... --photos all` first: is there a larger one? |
| Three photos at a slant | Known, not downloaded, nobody has looked at what they show |
| Photo of the bare playfield, as a reference | None known |
| Manual pages: plastics p46 and p47, ramps p48 and p49, back panel p49, Herman p44 | Not downloaded |
| Yes to Stern's photos as art | Gary's yes (2026-12-22) was for Elvira on his own cabinet. Ask once for this title |
| The player's view | The same cabinet: the values in `legacy_view.py`; read his ini again before the first still |

- **As soon as the manual, the photos and the inserts' places are here:** cameras, outlines of the plates, sizes of the toys, the list of sounds. **Only after M5:** ramps, hardware, joining.
- **New against the first title:** two wire ramps (`scripts/wire_look.py` draws them; their wire, distances and feet have to be measured on p48 and in the photos), and figures: Herman, the Dragula car, and Spot, who moves with the trap door. Lamps 89 to 92
  sit in the back panel.

## Guided Setup

Done on SERVER, 2026-12-22: English, U.S.A., not free play, 1/1.00 3/2.00, volume 18. `munsters_128.after-guided-setup.nv` (sha256
B97A15147E44...) and the same file in `pinmame-test\nvram`. Proof: `guided-setup.png` in the work folder: the menu is answered at 101 s, and a second
start from the saved file runs 135 s of attract mode without it. Three tries before it failed (presses too early, then too short); the
timings in `New-TestRom.ps1` come from that.

The attract mode also shows Stern's own **tutorials: pictures of the Pro playfield with arrows on the shots** (Herman, Raven, Kitty). For the
rules and for which shot is where, read them before looking for videos (`vpmu_view ... --frames <folder>` saves the display).

## What the next steps would have been

1. Get the manual (list above). Then `manual_index.py source\Munsters_Pro_web.pdf manual --devices devices\munsters_128.csv`.
2. `read_figures.py`, then `draft_spec.py` with `--work munsters` (`references/figures.md`). Go through `look.html` and `walls.png`. The draft takes the
   place of `spec.json` here: it is made from the same device list. Expect pictures only, no drawing, as in the other two manuals it was
   tried on (`references/figures.md`, "Two more manuals"): look at every target. Two things Elvira doesn't have: two targets on one switch
   (28, 31), two left return lanes (Ghostbusters has two on each side: read right).
3. Render the switch figure (`render_figure.py`), register the rubber figure. What is left of M1 in `unplaced`: `references/spec-format.md`. Overlay,
   then the review gate.
4. `Build-Table.ps1 -Title munsters -Rev r1 -AutoTest`.
