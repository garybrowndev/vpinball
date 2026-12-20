# Milestone retrospectives: what was done by hand or asked of Gary, and how the skill removes it

Each milestone is a test of the skill. Add a section after every one. The "fix" column is the backlog that makes the
next table closer to one shot; mark a row **done** (with the commit) when the skill absorbs it.

## M1, Elvira (2026-12-20)

| Touchpoint / manual step | Why it was needed | Fix for next time | State |
|:--|:--|:--|:--|
| Asked Gary: title, manual, playfield (3 questions) | Plan said to | One batched question: title + EULA + SERVER test OK; manual and figures are found, not asked (`assets.md`) | done (this file, assets.md) |
| Asked Gary separately for the EULA tick | Found the card after the first question | Same batched question | done (assets.md order) |
| Review gate before the cabinet | Gary asked for it | Keep: it is the second and last planned touchpoint before play | kept |
| Read part positions by eye off gridded zooms | Page 17's numbers are vector glyphs, not text; no OCR used | Try Windows' built-in OCR (WinRT `Windows.Media.Ocr`) on the rendered figure to get label boxes automatically; or PAD's `devicexy.py` (switch X/Y from the game data, research-builder) | open |
| Traced walls, slings, lane guides by hand | No geometry source but the figure | Vectorise the figure's paths (`get_drawings()`) into wall candidates, choose by hand | open |
| Ten build/runtime traps (lessons.md 1-10) | First time through | Each fixed in the generator or scripts | done |
| Cabinet collision with the table editor's run | Two sessions, one cabinet | Check `Win32_Process` AND ask the main session who holds the cabinet; wait for an explicit "done" | done (SKILL.md cabinet rules) |
| Popups on SERVER from a broken -Convert call | Wrapper bug | `Invoke-Vpx.ps1` named parameters, timeout, kill | done |

## M2, Elvira (2026-12-20)

| Touchpoint / manual step | Why it was needed | Fix for next time | State |
|:--|:--|:--|:--|
| Gary asked "what about the mechs?" | The plan's milestone list wasn't shown to him with the game's own mech list | Show the mech inventory (device CSV coils + motors) with the M1 review, mapped to milestones | open |
| Read ~110 lamp labels by eye on a raster figure | Raster, no text | Same OCR fix as M1; fit the raster on 2 features automatically (template match of the flipper outlines) | open |
| Target facing and spinner angles guessed | The figure shows them only roughly | Read them from the figure's outline direction; Gary's play confirms | open |
| Harness ran out of balls before the sweep finished | 3-ball game | Harness restarts a game | done (378ceeacb) |
| Chose which switches to leave out (ramps, locks) | A flat table would fake ramp shots / locked balls | Rule in SKILL.md: a switch goes in only when its mech or ramp exists | done (SKILL.md) |
| Asked Gary: OK to install on the cabinet | Cabinet rule | Keep: one planned touchpoint per milestone | kept |
| Gary's play verdict ("seemed fine") | Only a person judges feel | Keep; ask for it in the install message with what to look for, so the verdict names specifics | open |
| Asked Gary what the "dead head door" is (unanswered) | His name for a toy is not in the device list | Match toy names against the manual's toy/assembly pages and the device CSV before asking; ask only if no match | open |
