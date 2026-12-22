# Milestone retrospectives: what was done by hand or asked of Gary, and how the skill removes it

Each milestone is a test of the skill. Add a section after every one. The "fix" column is the backlog that makes the
next table closer to one shot; mark a row **done** (with the commit) when the skill absorbs it.

## M1, Elvira (2026-12-20)

| Touchpoint / manual step | Why it was needed | Fix for next time | State |
|:--|:--|:--|:--|
| Asked Gary: title, manual, playfield (3 questions) | Plan said to | One batched question: title + EULA + SERVER test OK; manual and figures are found, not asked (`assets.md`) | done (this file, assets.md) |
| Asked Gary separately for the EULA tick | Found the card after the first question | Same batched question | done (assets.md order) |
| Review gate before the cabinet | Gary asked for it | Keep: it is the second and last planned touchpoint before play | kept |
| Read part positions by eye off gridded zooms | Page 17's numbers are vector glyphs, not text; no OCR used | Try Windows' built-in OCR (WinRT `Windows.Media.Ocr`) on the rendered figure to get label boxes automatically; or PAD's `devicexy.py` (switch X/Y from the game data, research-builder) | done 2026-12-22: `read_figures.py` reads the numbers from the pixels against the device list (`figures.md`) |
| Traced walls, slings, lane guides by hand | No geometry source but the figure | Vectorise the figure's paths (`get_drawings()`) into wall candidates, choose by hand | done 2026-12-22, another way: a ball rolled over the rubber figure (`read_figures.py`); behind the ramps still by hand |
| Ten build/runtime traps (lessons.md 1-10) | First time through | Each fixed in the generator or scripts | done |
| Cabinet collision with the table editor's run | Two sessions, one cabinet | Check `Win32_Process` AND ask the main session who holds the cabinet; wait for an explicit "done" | done (SKILL.md cabinet rules) |
| Popups on SERVER from a broken -Convert call | Wrapper bug | `Invoke-Vpx.ps1` named parameters, timeout, kill | done |

## M2, Elvira (2026-12-20)

| Touchpoint / manual step | Why it was needed | Fix for next time | State |
|:--|:--|:--|:--|
| Gary asked "what about the mechs?" | The plan's milestone list wasn't shown to him with the game's own mech list | Show the mech inventory (device CSV coils + motors) with the M1 review, mapped to milestones | open |
| Read ~110 lamp labels by eye on a raster figure | Raster, no text | Same OCR fix as M1; fit the raster on 2 features automatically (template match of the flipper outlines) | done 2026-12-22: read and lined up by `read_figures.py`; the hand-made map was up to 28 units off at the top |
| Target facing and spinner angles guessed | The figure shows them only roughly | Read them from the figure's outline direction; Gary's play confirms | open |
| Harness ran out of balls before the sweep finished | 3-ball game | Harness restarts a game | done (378ceeacb) |
| Chose which switches to leave out (ramps, locks) | A flat table would fake ramp shots / locked balls | Rule in SKILL.md: a switch goes in only when its mech or ramp exists | done (SKILL.md) |
| Asked Gary: OK to install on the cabinet | Cabinet rule | Keep: one planned touchpoint per milestone | kept |
| Gary's play verdict ("seemed fine") | Only a person judges feel | Keep; ask for it in the install message with what to look for, so the verdict names specifics | open |
| Asked Gary what the "dead head door" is | His name for a toy is not in the device list | Answered 2026-12-20: the crypt door (mech 0, VUK 86, eject above the right 3-bank). Match a player's toy name against the device CSV and the manual's assembly pages by position and behaviour before asking | answered; fix open |

## M3, Elvira (2026-12-20)

| Touchpoint / manual step | Why it was needed | Fix for next time | State |
|:--|:--|:--|:--|
| Could not tell lanes from ramps on the switch figure | The figure stacks raised wires and ramps over the playfield lanes | Get the overhead photo first and rectify it (`rectify_photo.py`); read the ARROW lamps, which point at their shots; read the rulesheet for shot names | done (assets.md, rectify_photo.py) |
| Traced walls by eye (M1) | No geometry source | The vector figure's paths (`get_drawings`) are the geometry: pick paths by bounding box, take their points; `guide` walls turn a polyline into a wall | done for M3 parts; a path-picking script is open |
| Switch 83 was 150 units off in M2 | Placed at the label box | Switches go at the drawn ball-size circle next to the label | done (assets.md) |
| Gary: "read all the documentation, mechs, diagrams, photos, plastics" | Only the switch and lamp figures had been used | Rule in assets.md: read every page and photo, cross-check each part across sources | done (assets.md) |
| Shooter-lane gate direction unknown | VPX one-way gates pass from +normal to -normal (`collideex.cpp`), which rotation gives which is not written down | Shot test: a ball sent down the right channel must not end in the shooter lane | done (r15: shots + probes in the harness) |
| Five SERVER runs to clear M3 (r11-r15) | Each run found one problem (gate, kicker placement, boot delay, two dead spots) | The ball-position probe catches dead spots in one run: a repeated probe position = a pocket. Check every closed region the spec makes (pockets between walls) on the overlay before building | open |
| Touchpoints: none unplanned | Gary's clarification and vision came unprompted and were folded in | - | - |
| Gary asked why I couldn't test shots myself | The harness placed balls but didn't hit them with a flipper or record paths | Flipper shots + ball paths + STALL detector in the harness (r18-r20), `plot_tracks.py` | done |
| Gary found the right loop not going up top | I read the r15-r20 shot results by eye and called it working; nothing checked the shot's expected switches | `plot_tracks.py` checks every shot's `expect` (PASS/FAIL, exit 1); Play-Test runs it every time | done |
| Gary found a ball hop at the inlane-to-flipper transfer | No measurement of ball height; the guide was traced by eye and met the bat at 48 vs 35.8 deg | HOP detector in the harness; inlane-roll shots; guide end computed from the flipper's own geometry (tangent to its top edge). Rule: every rail that hands the ball to a flipper is computed from the flipper, not traced | testing |
| Gary: "treat your play of the game as the major way" | I was leaning on his play to find problems | SKILL.md: Claude's own play tests are the main evidence; screenshots every 15 s for looks | done |
| Gary: say exactly which shot to make, and where on the flipper | My flipper tests fired by time, which covered only the base third of the bat and meant nothing he could reproduce | Position-fired flipper shots (`flip:<side>:<pct>`), `flip_contact.py`; every play-test ask names flipper + point on the bat + expected result (SKILL.md) | done |
| Gary asked about posts, rubbers, rails and top-lane guides | The milestone list came from the plan, not from the manual: posts, rubbers and the right ramp had no milestone, M8 called looks optional, M7 was missing | Coverage rule in SKILL.md: map every page of the manual's parts section to a milestone before a title starts (Elvira's map in its README); milestones renumbered M1-M8, looks required | done |

## M8, preparation: The Munsters Pro (2026-12-22)

The skill read step by step for a second game, before its manual was downloaded. "Elvira only" = the step as written worked for her alone.
Gary did not choose this game (2026-12-22): he picks from the list, `next-titles.md`. The findings hold for any title.

| Step | What stood in the way | Fix | State |
|:--|:--|:--|:--|
| 1 Gather: which title | No list of candidates, and nothing said how to compare them | `next-titles.md` | done twice: the first page held some candidates and a pick, with errors; now a checked list of the games, and Gary picks |
| 1 Gather: Stern's files | Browser, one entry at a time; photos picked "by aspect ratio and look" after downloading | `stern_sources.py`: names, sizes and pixel sizes first | done, tried on 5 titles |
| 1 Device list | A command by hand in an environment variable; Elvira's folder of ROM sets | `Get-DeviceList.ps1` | done, 9 games |
| 1 Manual: figures | Elvira only: p17, p22, p38 all over the skill. Munsters: p16, p19, p34 | `manual_index.py` finds them; frame and table height too | done. On Elvira's manual: the same pages and the same frame as used. 2026-12-22 on two more (Avengers Pro, Ghostbusters Pro): all six top views found in both; every one is a picture, so the frame now comes from the picture too |
| 1 Manual: numbers | "Cross-checked" had no tool; done by reading | `manual_index.py --devices` | done. Elvira: 249 addresses agree, 0 differ |
| 1 Rubber figure on the table's scale | The picture the collision check needs (`p38_vpx.png`) was made by hand | `register_figure.py` writes it | done. Elvira: the same picture (correlation 0.99999) |
| 1 Guided Setup | A command by hand with timings for one machine load | `New-TestRom.ps1` with a picture to check | done: worked at the 4th try on Munsters. The first three "succeeded" by exit code; only the picture showed they had not |
| 1 Rules first | Written for the whole playfield: readme, rulesheet and videos before modelling | Not needed for M1; the ROM's own readme and VPMU's notes cover the devices | open for M2 |
| 2 Spec | Its format was written down nowhere but in Elvira's spec; all numbers typed | `new_title.py`, `spec-format.md` | done. Elvira's numbers come out the same as the typed ones |
| 2 Spec: positions | Read by eye off gridded crops (M1, M2 above) | `read_figures.py`, `draft_spec.py`; `figures.md` has the numbers | done on Elvira's manual: M1's 17 lines filled in, 22 of 34 switches, 70 of 71 inserts, 20 of 22 posts; the draft was played on SERVER. On two more manuals it stopped at once, now 17 of 30 and 22 of 44 switches, 64 of 73 and 64 of 74 insert boxes right, by eye (`figures.md`) |
| 4 Build | Runs with other numbers | Dry runs with The Munsters Pro's and Deadpool Pro's numbers: generator, script check, `-Convert`, `-Audit`; then one with Munsters' real ROM on the cabinet (2026-12-22, `d1`) | done: basic check 10 of 10, 56 of 56 drops, no script errors, at real speed. Still Elvira's geometry, not Munsters' |
| 4 Build: Drain | The geometry check stops a new spec at the drain and an old-style trough kicker | Said in `spec-format.md` | done |
| 5 Test: ROM folder | Elvira only: the shared test folder links `roms-F`; any other game would not have started | Play-Test takes the title's own folder and stops with a clear message if the set isn't there | done, message not seen live |
| 5 Test: generator and templates | Fixed numbers: switch 22, `sw1`/`sw6`, x 434, x 850, y 1450/1650/1900, two flippers only, the 1360 x 768 display | Taken from the spec (`table_places.py`, `table.display`); a third flipper by its coil | done. Elvira's packs before and after: the same in every file. VPW's aim correction covers the lower pair only |
| 5 Test: magnet | No magnet part in the generator | A `mechs` kind `magnet` (VPX: `cvpmMagnet` in core.vbs) | done as code; its radius, strength and grab are guesses until M5 compares them with a video |
| 6 Suite | Its shot list needs lanes and ramps; an M1 table has none, and the install gate asked for a report all the same | A basic check instead (`autotest-basic.vbs`): trough, plunger, flippers, drains, next ball, ball count. The gate demands all of it | done |
| 7 Cabinet | Nothing Elvira only. The set's NVRAM on the cabinet is shared with the three Munsters tables there | Install-Cabinet backs it up as before | no change |
| Questions to Gary | Title, licence tick, OK for SERVER runs | With a set that is here only the title is left | he answers the title himself, from the list |

## The start of a title, tried with Elvira as if she were new (2026-12-22)

Only her manual and ROM set, the documented steps at 508e45a8b, a title folder outside git. No hand fix was needed before a ball could be played. What
stood in the way, in the order it came up:

| # | Unclear or wrong | Fix | State |
|--:|:--|:--|:--|
| 1 | No place for a title that isn't meant for git: three scripts only took `titles/<set>` | `-Title` takes a folder's full path; the draft lives in `<work_folder>\title\` | done |
| 2 | `render_figure.py` wants page, frame and width typed, though `index.json` has them | `Start-Title.ps1` reads them there | done |
| 3 | `register_figure.py` with a scale range by hand, though `read_figures.py` lines up the same page by itself | `read_figures.py` writes `pf_rubbers.png` itself now | done (dc4da19a8) |
| 4 | `draft_spec.py` prints "0 parts placed, 17 without a place" first, then the real list | it prints the last list only | done (dc4da19a8) |
| 5 | `look.html` lists 80 things and not which ones keep a ball from being played (none) | it goes by milestone and says on top what milestone 1 lacks | done (dc4da19a8) |
| 6 | The order put rules, overlay and review before the first build | SKILL.md: one command first, up to a played build; rules before the shot list | done |
| 7 | `Build-Table.ps1` ended with 128 (git's) from a copy of the skill outside the repo | it says 0 | done |
| 8 | The basic check could not run on SERVER alone | `Suite-Test.ps1 -Server 1` for a spec without a shot list | done |
| 9 | With the first shot in `suite.shots` the basic check is no longer run | said in the runbook | as meant |
| 10 | The `gate` part was not in `spec-format.md` | added | done |
| 11 | The ROM folder takes the longest of all steps and needs nothing from the manual; nothing said to start it first | `Start-Title.ps1` makes it beside the others | done |
| 12 | The draft played, but 5 of its 12 milestone 1 switches and 2 of 13 of milestone 2 were walled off, 8 targets stood behind a wall's edge, and one drop never came back. The basic check passed all the same | `check_floor.py`, `--mend`; lessons 111 to 114. It took four rounds: 127 of 130 drops, 130 of 132, 130 of 133, then 133 of 133. Every round showed something the check had not known | done, at the source too: `figure_floor.py` opens the ways, `draft_spec.py` has `check_floor.py` mend the rest |
| 13 | The switch sweep let its ball go straight below each pop and straight above each rollover, on this table three times inside a wall | `gen_table.py` takes the nearest side with floor | done |
| 14 | On a second manual (Avengers Pro, figures as pictures) the build stopped: the right drain a unit inside a wall, both right lanes closed from above | two more rules in `check_floor.py --mend`: `lane`, `drain`; it builds | done, not played: its ROM set isn't on SERVER |
