# Looks runbook: from a table that plays to a table that looks like the machine

Written 2026-12-22 by the session that put the first title's looks together. Follow it from top to bottom. It says what to do, in which order,
and how to know that a step is good. How a script works stands in its own header. The first title's numbers: `titles/ehoh/m7-looks-plan.md`.

Words: **looks file** = `titles/<set>/looks-<title>.json`, named in the spec as `table.looks_file`. **Work folder** = the title's folder on SERVER, outside
the repo. **Unit** = VPX unit (47.06 = 1 inch, a ball is 50 across). **h** = height over the playfield.

**Four rules that hold for every step**

1. Looks never touch play. Everything goes in through `looks_build.py`, nothing collides, the spec stays as it is.
2. No picture in git: no photo, no crop, no texture, no screenshot. JSON and scripts only. Check `git diff --cached --stat` before each commit.
3. A photo needs the owner's yes, per title. The first title's yes was for that title and for his own cabinet only.
4. A finished file never changes: other numbers, other name. What our scripts make goes through `ready.py` into a folder `<name>-<hash>`; the hash stands for all
   that went in (the numbers in the JSON, the files they name, the script's own code). A build looks for the folder of its own numbers and makes it when it isn't
   there, so nobody runs "build" by hand first and no branch can pull a file from under another one. What comes from outside (a figure out of Blender, a picture worked on by hand)
   is named with its content: `ready.py keep <work> <file>`, then the new name into the JSON. A new script that makes files for a build asks `ready.get()`, too. Old folders stay
   until a person clears them; `ready.py list <work>` shows which builds used which. Why: four times in one night a build broke or took a half-changed toy, because a worker's next
   version had been written over the files it was reading.

## 1. What must be there before you start

| Needed | Why | Test |
|:--|:--|:--|
| A spec that plays, with ramps and moving parts (M5) and heights measured, not guessed | Plates, toys and hardware stand on its walls and posts. A height that changes later moves the prints on it | the suite's report |
| The lights file with every insert's outline | The photo's camera is worked out from the inserts | `check_lamps.py` |
| One photo from straight above, whole playfield, 1.2 px per unit or better | It becomes the playfield and most plates | size of the picture / table size |
| Three or more photos at a slant: from the left, from the right, from the front | Fronts and sides of toys; heights need two directions that differ | contact sheet of all photos |
| A photo of the bare playfield, as a reference only | Half the print lies under parts, and no photo of the finished machine shows it | - |
| The manual's pages for plastics, ramps, back panel, toys | True outlines and heights | `manual_index.py` |
| The player's ini values | Everything is judged in his view | section 2, point 1 |

The smallest looks file to begin with. `points` = a file with some 20 places on the playfield, read by hand; they only start the search. `raised` = six screws on two
parts of known height, from the manual's scale drawing (format: head of `looks_camera.py`). Inserts that lie under something are set aside by the script itself.

```json
{"photos": {"top": {"file": "source/<photo>.webp", "points": "photo-top-points.json", "hidden": {}, "check": [],
            "levels": {"left flap": [12, 4], "left plate": [113, 2, "left flap"]},
            "raised": [["flap rivet, left", [767.3, 1228.3], [144.6, 580.5], "left flap"], ...]}},
 "playfield": {"photo": "top", "px_per_unit": 2, "masks": {"parts": true}, "covers": []},
 "insert_print": {}, "add": [], "hide": [], "no_top": []}
```

Tried on the first title's data, 2026-12-22: this file alone gives the camera (within 1 % of the final one, 40 s) and a playfield image (10 minutes on a full SERVER). The open
playfield is right at once. The 45 % of the area that lay under parts is a smear: that is what "ground" (section 2, point 9) and "covers" are for.

## 2. Measure first, so that nothing is done twice

One person, before anybody draws. The first title skipped most of this, and points 1, 2, 6, 7 and 9 were each done again later.

1. **The player's real view.** `legacy_view.py <spec> --view-ini <his VPinballX.ini> --still-ini <base ini> <out ini>` says where his values differ from the ones in
   the script and writes the ini for all stills. From now on every picture is judged in this view, not in the photo's.
2. **One camera per photo, for everybody.** `looks_camera.py <spec> <work> --write` for the photo from above (limit: inserts within 6 units; reached: 1.3 at
   worst), `photo_cam.py <json> --write` for the slanted ones, all together. Both write the same nine numbers: copy them, don't solve them again.
   Keep a few points of known height out of the fit ("check"): the camera must find their height again.
3. **Heights of tops.** For every plate, bracket and flap: the manual's scale drawing first, then two photos. List them once; all groups read that list.
4. **Which wall carries the view.** VPX's camera backs off until the tallest wall fits. `legacy_view.py` prints that height. Looks taller than it must be meshes.
5. **What the player can see at all.** `legacy_view.py <spec> x,y,h ...` for each face of each toy. A face off the screen or turned away gets a plain colour.
6. **One list of materials.** Steel, black rubber, printed plastic, clear plastic: one of each, tried in one VPX still beside the photo, then used by all groups.
   On the first title three groups made a steel of their own, and each came out black.
7. **Beams or wires.** List the switches the manual calls opto: no wire is drawn for them. The same for every helper trigger of our own script.
8. **Speed before any art.** `Measure-Speed.ps1` on the cabinet: the room that is left under the limit (99 % of frames at 6.1 ms or less at 4K and 144 Hz).
9. **What is printed under the parts.** Lay the bare-playfield photo on the inserts and write its roads, lanes and wood down as outlines ("ground").

## 3. The steps

| # | Step | Needs | Script, and what comes out | Good when | The check can't see |
|:--|:--|:--|:--|:--|:--|
| 1 | Playfield image | 2.1, 2.2, 2.9 | `playfield_image.py`: one flat image, raised parts cut out and filled | `check_looks.py`: every insert within 6 units. `playfield-sources.png` looked at: large plain areas are drawn, not smeared | whether a filled place looks right |
| 1b | The real print between, beside and under the parts | a build with ramps and toys (3, 4), the slanted photos | "pack": a finished build, in the views file; `floor_views.py --register`; the outlines "free", "through", "not", "only"; the next build draws the playfield with them | squares agree within 0.5 units; `--share` goes up; each photo's outlines looked at, enlarged | steel that mirrors the print, a ramp's edge that bends it, printed plastic that looks like print: they pass every mask. Name them in "not" |
| 2 | Printed plates, apron | 2.2, 2.3 | outlines by `trace_outline.py` or `unfold_part.py`; `plastics_image.py --check --compare`: sheets and walls | corners within 8 units; no lamp hidden that the photo shows | glare in the photo |
| 3 | Ramps | 2.2, 2.3 | `ramp_look.py`: clear walls, strips, flaps, domes, screws. `ramp_view.py`: picture beside the photo | `ramp_look.py --check`: 8 units, exit 1 above it; a ball on the ramp stays visible | how milky the clear parts are in VPX |
| 3b | Wire ramps | 2.3, the spec's `ramp_type` | `wire_look.py`: rails, cross wires, uprights, end ring, all wire ramps in one still mesh. `--side <png>`: picture from the side and from above, with balls | `--check`: a ball at most 2 units deep in a wire, every upright on something solid | the machine's own wire: distances, side rail height and steel start as general values. Measure them in the photo, read the feet off the top view |
| 4 | Toys with flat printed faces: buildings, boxes, signs | 2.2, 2.5 | corners by `find_corners.py` (below); `plates.py render`, `corners`, `clear`; missing prints by `flat_art.py`, `tint_art.py`, `paint_wall.py` ("made:<name>"). The build makes the files by itself | corners within 8 units; `clear` names no face in a ball's way | a blank face: `looks_lint.py` |
| 5 | Back panel, cabinet sides | 2.2, 2.4, 2.5 | `flat_art.py`, then `plates.py` | its lamps sit in their holes; `check_play_same.py`: view within 5 px | colours where no photo looks |
| 6 | Figures | 2.2 | `toy_cam.py`, `toy_mesh.py`, `toy_render.py`, `place_models.py` (`toys-3d.md`) | outline within 2 units in two photos, one of them from above | the face: look at it close up, also from the player's height |
| 7 | Hardware: posts, rubbers, bats, bumpers, targets, guides, screws, gate plates | 2, 3, 2.6 | `hardware_look.py build`, `compare` | nothing white is left (`looks_lint.py`: template look) | parts nobody listed: hold the photo beside it |
| 8 | Light | 1 to 7 in one build | `light_model.py` on paper, `apply_light.py` on a copy, then the plan in `looks-light.json` | `check_light.py` on stills: limits in the plan; `check_lamps.py` in play | taste |
| 9 | Sounds | the spec | `gen_sounds.py` (`sound-sources.md`) | every part in the list is heard at its place; no missing-sound line in the log | the ear |
| 10 | Backglass | a picture of it | `backglass.py build`, `check`, `b2s_check.py` | upright, lights follow the ROM recording | - |
| 11 | Review beside the machine | any build | `table_view.py looks-review.json`: player's view, photo, brightness per part, what hides the ball | the list "what a player notices" has no open point in the upper half | VPX's own light: take a still too |

**Corners of a toy without reading each one** (step 4). It needs the photos' cameras (2.2) and two photos from clearly different sides. A third one makes the heights better.

1. `find_corners.py find <looks file> <toy> --photos a,b,c --box=s0,t0,h0,s1,t1,h1 --frame x,y,h,turn --turn`. The box may be 5 to 10 units too large. The pictures land in
   the work folder. `--turn` says which way the toy's edges run: use it to set the frame's turn before anything else, when it is "2 times clearer" or more.
2. Look at `-overview.jpg` and `-points.jpg` once. `take ... "1=signTL 4=signTR"` writes the right ones into the looks file, as "corners" and as "see" of each photo.
3. For each corner that is missing: read a rough place off `-photos.jpg` (it has the photo's own pixels along its edges) and ask
   `near ... <name>@<photo>:x,y <name>@<other photo>:x,y`. Up to 6 units off is good enough. It answers with three places, close up in every photo. `take` the right one.
4. What neither finds is read by hand, as before: ends hidden in one photo, rounded ends, edges shorter than 5 units.

Tried on the first title, 2026-12-22, against the corners people had read by hand in two photos or more. Found = within 3 units of them
(the hand readings of one corner differ by 0.1 to 1.7 units among themselves). On the blind parts the found ones were 0.8 to 2.7 units off, 1.5 in the middle.

| Toy, photos | Corners | In find's list | Within near's reach | Right one among near's three, after one rough reading up to 6 units off | List: points on no part of the table |
|:--|--:|--:|--:|--:|--:|
| Sign, 2 | 3 | 3 | 3 | 100 % | 10 of 40 |
| Sign with a steel box, 3 | 8 | 7 | 7 | 87 % | 14 of 40 |
| Hood over a kicker, 2 | 6 | 5 | 5 | 83 % | 11 of 40 |
| Crypt, 4 | 11 | 3 | 9 | 78 % | 8 of 60 |
| Trunk's box, 2 | 2 | 0 | 0 | 0 % | 13 of 40 |
| Trunk's lid, 2, `--part` | 3 | 3 | 3 | 95 % | not comparable |
| House, porch, 4 (blind) | 7 | 3 | 6 | 59 % | 7 of 40 |
| House, tower, 4 (blind) | 7 | 7 | 7 | 95 % | 8 of 40 |
| House, gable, 4 (blind) | 5 | 3 | 5 | 91 % | 12 of 40 |

Blind = the house was never used to set anything in the script. The rough readings were made by the computer: the hand reading, moved by 2 to 6 units in a random direction.

- Signs and plain towers: the list alone does it. Buildings with printed bricks and shingles: 49 of the crypt's 60 points lie on the
  crypt, but most are corners of its print, not the ones a model needs. There `near` is the way.
- The trunk's box: one end hides behind a plate, the other is rounded. Its lid stands open in one photo: `--part` takes the photo's "pose" of it back, so the pose must be
  known first, and an error in it goes into the heights.
- A big building goes part by part: a tower takes 1 to 2 minutes on a full SERVER; the whole house in one box was stopped after 20.

**Every step goes into the build the same way.** Add the group to "add", its covered blocks to "hide" or "no_top", moving parts to "follow", then:

```
pwsh -File scripts/Looks-Step.ps1 -Title <title> -Rev <new name> -Before <last one> -MinFree 2      (run_in_background)
```

It builds, runs `check_play_same.py`, `check_looks.py` and `looks_lint.py`, takes one still with all lamps in the player's view and measures the change (tried 2026-12-22:
8 minutes on a busy SERVER, waiting for a slot included). Look at the picture (made small first) before the next step. One group per build: when something breaks, you know what it was.

**Before it is installed:** `check_play_same.py --against <the build that passed the suite>`; one play run with `check_lamps.py`; every motor and coil that moves a
looks part seen moving, and `check_moves.py <build>\pack` at exit 0 (no moving part cuts through another one; a cut that stays, because no player sees it, goes
with its place and reason into `titles/<set>/moves-known.json`); `Measure-Speed.ps1` in play and with all lamps; `Test-SamePlay.ps1` (about 12 minutes) in place of the full suite.

## 4. What can run at the same time

| Wave | At the same time | Waits for |
|:--|:--|:--|
| A | Section 2, by one person. Beside it: sounds, backglass, speed before any art | - |
| B | Playfield image, plates, ramps, each toy, back panel, figures, light on paper: one worker each | A |
| C | Hardware | heights of the plates |
| D | Joining, one group per build, in the order of the table. Finished groups don't wait for others | each group's "done" |
| E | Light on the real art, review beside the machine | playfield, plates and ramps in one build |
| F | Repairs from the review, each by the worker who made the part; one last build for all | E |

| Who | May edit |
|:--|:--|
| The one who joins | the looks file, `looks_build.py`, `playfield_image.py`, `check_*.py`, `SKILL.md`, `lessons.md` |
| Each group's worker | its own `looks-<group>.json`, its own script, its own folder under `<work>/models/` |
| Physics | `spec.json`, `gen_table.py`, `templates/`. Looks workers report a wrong height, they don't change it |

- Each worker has a worktree and a branch of its own. The one who joins merges them; he merges the main branch into his own before he builds.
- The folders under `models/` are shared by all branches, and rule 4 keeps them apart: change your JSON, build, and your files lie beside the others'. No folder names by
  hand any more (`hardware2b`, `house-c`).
- "Done" from a worker names the commit and says that nothing of his is still running.

## 5. Traps, one line each

| What you see | Why | Do |
|:--|:--|:--|
| Steel is black | Material type 1 is a mirror, and it mirrors VPX's dark surroundings | Type 0 with a brushed picture at the photo's brightness. A tall rail shows the playfield before it: `hardware_look.py` "mirror" |
| Steel is one flat grey, however good the material | Polished steel looks like the room round it, and VPX has none | `ramp_look.py` "seen": the part shows what the photo's camera saw there. Only with a photo from nearly the player's own direction (within some 3 degrees here). A face that looks up needs 1.5 times the light of an upright one |
| A formed clear part is there, but hardly anybody sees it | Its light sits in its walls and bends, and it comes from lamps VPX has not | `ramp_look.py` "seen" with "clear" and "cut": the sheet stays clear, its walls and gleams come from the photo |
| A moving toy stands in a wrong place until the game has started | `GetMech` gives exactly 0 for the first 20 seconds or so, and 0 may be a real position of the toy | See in the log which positions the motor really reaches; when 0 is none of them, give 0 the look of the toy at rest ("at": [[0, rest], [1, next], ...]) |
| A bright line runs along a dark wall or arc | It may not be the wall: a printed plate that ends there has a cut edge, light by default | Compare the plate's own outline with the photo; a darker "side_material" for that plate |
| The whole table is smaller on the screen | A looks wall is taller than the table's tallest | Build it as a mesh (`looks_build.py` does); check: the view in `check_play_same.py` |
| A print is gone, plain steel lies there | A collision block's flat top is as high as the plate or higher | `looks_lint.py` names the pairs; then "hide", "no_top" or thin steel by `hardware_look.py` |
| The still shows another part of the table than the player sees | VPX's lens angle spans the screen's height: a still taken upright needs another angle and swapped scales | `legacy_view.py --still-ini` |
| Black dots in lamp light | Normals of length 0 in a mesh | `looks_build.py` mends them; `looks_lint.py` finds them |
| Posts, clear walls and the cut edges of plates look grey or white, whatever their colour | The material's "edge" is 1.0, VPX's default: an upright face seen from above mirrors the sky, like a wet road (material.sh, FresnelSchlick) | "edge" 0.1 to 0.3. It made Elvira's posts go from 1.9 to 0.8 of the photo's brightness; half the shine alone did nothing |
| Lamps under a clear part don't glow | The clear mesh writes depth, so what lies under it is not drawn | `use_depth_mask` off for every clear part |
| Letters on a lit insert are grey | VPX draws insert lights before GI, and GI makes the lit ground about 3 times brighter: far above white it wins over the black in every pixel that has a bit of both | `"insert_print": {}` in the looks file (`insert_print.py`: the lights come after GI, the print gets more ink). Check: `insert_print.py ... --still`, ground against print beside the photo. Weaker lamps only cost colour |
| An insert light on a wall ("surface"), and VPX's Cupped Inserts miss it | They look only at lights that stand on no wall | A stand-in of the same outline that never shines (`insert_print.py` makes it, `check_play_same.py` asks for it) |
| A grey veil over all art | Tone mapper, lamps that add light, the playfield's sheen, reflection, bloom: each a little (measured one by one) | The light plan: neutral tone mapper, `modulate_vs_add` 1, little sheen, reflection and bloom |
| Milky ramps | Clear plastic adds white only to what lies under it; the white discs of the bulbs in front of it add more | Grey `clearcoat_color`, `edge` 0.4, bulbs under the plate |
| Blank signs, or a part of an older version, no error | A build copied a toy while its worker was building it again | Can't happen any more: rule 4. The log names each toy's folder, `ready.txt` beside the pack all of them; `looks_lint.py`: blank print |
| "a file below models/ can change under a build" | A looks file names a picture or a figure without its content in the name | `ready.py keep`, the new name into the JSON; or "made:<name>" when our own script draws it |
| A build takes 5 minutes longer after a merge | The merge changed a number or a script, so files are made anew, once | Nothing: the next build finds them |
| White smears or a second copy of a figure in the playfield | Art continued into a large gap | Continue only narrow gaps; draw large ones from "ground"; name figures in "not_from" |
| A camera that looks wrong | Points read by hand are up to 8 units off | Measure the inserts; hand points only start the search |
| A toy stands or leans wrong | Its height came from two photos with nearly the same direction | A third photo from another side, or the manual's scale drawing |
| A hidden part comes back in play | The table script sets its `.Visible` | `looks_build.py` takes those lines out and stops when one is left |
| Wires standing on prints | Triggers for light beams are drawn as rollover wires | Section 2, point 7; `looks_lint.py`: beam as a wire |
| A ball runs through a rail of a wire ramp | The ramp is wider than a ball needs; VPX sets a wire ramp's width by itself | 52 to 56 wide; `spec-format.md`, "A wire ramp" |
| "Lamps are missing" | A play run lights only what the ROM needed in it | Compare the packs, not two runs |
| Colours differ between two groups | Each took its colour from another photo in other light | One photo is the reference; the others get a "gain" measured on a print both show |

## 6. How long it took (first title, 2026-12-22, from the commits)

About 8 sessions at the same time, 3 h 46 min from the first branch to the first full build. This includes writing nearly all the scripts named here.

| Step | First usable version | In the build | Last repair that night |
|:--|--:|--:|--:|
| Playfield image | 1 h 16 | 1 h 16 | 3 h 37 |
| Plates, apron | 1 h 12 | 1 h 40 | 3 h 12 |
| Ramps | start not known | 0 h 48 after its first version | 2 h 06 after it |
| Toy building with stairs and turret | 0 h 36, finished 2 h 10 | 2 h 32 | none |
| Smaller toys and signs | 1 h 05 | 2 h 23 | 2 h 57 |
| Back panel, sides | 1 h 35 | 2 h 47 | 2 h 58 |
| Figures (two models, five places) | 2 h 04 | 2 h 59 | 3 h 22 |
| Light | 0 h 41 on paper | 2 h 44 | 3 h 07 |
| Sounds | 0 h 36 | 0 h 57 | - |
| Hardware | start not known; 1 h 06 from its first commit to the build | | 1 h 41 after it |

- **Every step but two was repaired after it was in the build.** Most often: steel, the playfield under the parts, heights of plates and brackets, blocks and wires over
  prints. Section 2 is there to avoid these.
- One build took 1.5 to 4 minutes, up to 7.5 when the playfield image had to be drawn again. The first title took 16 looks builds.
- Plan for the next one (estimated): 1 h for section 2, 2 h for the slowest toy or figure, 1 h for joining, light and review. New shapes no script draws yet come on top.

## 7. Hand work that is left, worst first

| # | By hand today | A script could | State |
|:--|:--|:--|:--|
| 1 | Build, checks, still, picture, comparison: typed one by one for every step | do it in one | **Built:** `Looks-Step.ps1`, with the still's ini out of `legacy_view.py` |
| 2 | Looking for faults we know in every picture | find them in the pack, in less than a minute | **Built:** `looks_lint.py`. Tried on seven old builds: it finds the blocks over prints, wires, blank signs and black dots that people had found by eye, and none where they were mended |
| 3 | Reading each toy corner in each photo (some 300 readings on the first title) | find the corners in all photos at once, ask for a yes or no | **Built:** `find_corners.py` (section 3, below the table). One rough reading in one photo in place of an exact one in each. Open: the shape itself, which corners form a face |
| 4 | Outlines on the photo of everything that hides the playfield ("covers") | draw the finished toys from the photo's camera and use that as the mask | **Built:** `floor_views.py`, for every photo. It needs the finished parts, so the playfield is made twice. Hand work that stays: some ten outlines a photo where our part is wider than the real one, or where steel mirrors the print |
| 5 | Brightness of each material, by trying | compare a VPX still with the photo, part by part, and propose the factor | open; `table_view.py` does it without VPX's light |
| 6 | The layout under the parts ("ground"), traced from the bare playfield | trace areas of one colour | open |
| 7 | Which part follows which motor, and its curve ("follow") | read the motor's range from a test log | open |
| 8 | Wire ramps: VPX draws bare pipes, half black | draw them from the spec | **Built:** `wire_look.py`. Tried on made-up ramps of every kind, with real balls; not yet held against a photo of a real one (there is none on disk) |

## 8. Is a title ready? The check for the next one

Go through section 1 and mark what is missing in the title's README, under "Looks: what is missing". An example, for a title that was prepared and not chosen: `titles/munsters/README.md`.
