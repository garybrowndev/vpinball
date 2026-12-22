---
name: vpx-table-builder
description: Build a new Visual Pinball X table from scratch for one of Gary's modern Stern SPIKE 2 games, running the machine's real code through VPMU - from the factory manual, its playfield drawings and the game's own device list, written as a spec, generated as a VPZ folder pack, packed with VPX's -Convert, and tested on SERVER with an automatic game before it goes near the cabinet. Use it when Gary asks Claude to "build a table", "make a VPX table for <game>", "author a table", "be a table author", "next milestone" of a Claude-built table (switches, ramps, mechs, physics, looks), or to change, rebuild or test the Elvira's House of Horrors build, or asks which game to build next, or asks for the slides / story or the fly-through of a build. Started alone, it shows a menu. Not for fixing or editing an existing community table (that is the vpx-table-editor work), not for adding a downloaded table to the cabinet (spike-tables), not for building VPX itself (sync-vpx / deploy-vpx).
---

# vpx-table-builder: Claude as a table author

Builds a table from a spec, one milestone at a time, against the real game code (VPMU) so the rules, scoring and
display are Stern's own. Claude writes the geometry and the script; Gary judges feel and looks.

## Start here: the menu when no task is named

Gary, 2026-12-22: "i want to be able to run the skill and it gives me options and one is to generate or regenerate the flythrough or generate the story
presentation or anything else like build, edit, etc". So: started without a task (`/vpx-table-builder` alone), show the menu with the question tool. Started
with a task, skip it and do the task.

1. **Read first, a few seconds:** the titles in `titles/` (each README's newest "results" section), their newest build in
   `F:\Spike2\builder\<work_folder>\build`, what is on the cabinet (last row per game in `Z:\Visual Pinball\Spike2\TEST-GUIDE.md`), whether a
   fly-through or a presentation exists for it and is older than that build.
2. **Question 1, "What do you want to do?"** (the tool takes four choices, "Other" comes by itself). Under each, one line with what is true now, for example "Elvira's
   fly-through is older than the installed version".
3. **Question 2** offers what belongs to the choice; with more than one title, ask which one in the same call. Then do it, without further questions the files can answer.

| Question 1 | Question 2 | What to do |
|:--|:--|:--|
| **Build a table** | A new game | He picks it from the list (`references/next-titles.md`), then `references/new-title-runbook.md` |
| | The next version of a started one | Its README's open points and his newest answers, then the workflow below from the step it stands at |
| **Change a table** | The feel of a table we built (flippers, outlanes, slings, sounds, brightness) | Hand over to the skill `vpx-table-editor`: `../vpx-table-editor/references/tune-builder-table.md` |
| | Parts or script of any other table | Hand over to `vpx-table-editor`; updates and code cards of SPIKE tables go to `spike-tables` |
| **Show a table** | Fly-through: make it, or make it again | `references/fly-through.md`. If that file isn't there, the feature isn't finished: say so |
| | Story presentation: make it, or bring it up to date | `references/story-deck.md` |
| **Test or install** | Full test, or one shot | "Pre-install suite: before every install" and "Repeatable flipper shots" below |
| | Install on the cabinet, or where things stand | "Pre-install suite: before every install" below; for the status: milestones, open points, what waits for him |

A new job of the skill gets its row here in the same change that adds it.

## The goal and who does what

**The goal (Gary, 2026-12-20):** a skill that builds a whole table from scratch, as close to one shot as possible.
Elvira is the first dry run. One shot is the ideal, not the expectation (Gary, 2026-12-20): planned checkpoints where
he confirms a key design point are fine; questions a file, a figure or a test run could answer are not. So:
- Gary's touchpoints are planned and batched, each one there because it adds real confidence:
  1. Up front, one question: title, EULA tick, OK for SERVER test runs.
  2. Review gate: the spec overlaid on the rectified photo, plus the mech list mapped to milestones.
  3. Per milestone: his play verdict, asked with what to look for, only on things that already passed (step 8). Installs
     need no ask (Gary's standing OK, 2026-12-21: "Yes install, dont ask me"): install, then tell him, with the known-bad list.
  4. Design calls only he can judge: feel (physics), looks, a toy that behaves unlike its documents.
  **Claude's own play is the main evidence** (Gary, 2026-12-20): what works and how it looks is decided by the SERVER
  play tests (`scripts/Play-Test.ps1`: ball paths, flipper shots, STALL and HOP detectors, checked shot expectations,
  screenshots), not by asking. Every shot carries `expect` switches that the run checks: never read a result by eye
  (M3: the right loop was reported working while its paths showed it turning into the pops).
  **Every play-test ask to Gary names the exact shot that was tested:** which flipper, where the ball is on the bat when
  it's hit ("about two thirds down the right flipper", from ``scripts/flip_contact.py``), and what should happen. He is
  checking that the test matches reality, so he must make the same shot (Gary, 2026-12-20).
  **Claude is the table's author; Gary advises and reviews.** He is a very skilled player and engineer/scientist: ask him
  for feel, shot geometry, physics judgement and engineering review, at the right moment, batched and specific, with
  evidence and a recommendation. Know enough to take his advice, and to push back with evidence when it is wrong
  (`../vpx-table-author/shared/references/gary-touchpoints.md`).
  Everything else is worked out from the sources and tested on SERVER. Each milestone's retro (`references/retro.md`)
  says which touchpoints were planned and which were not; an unplanned one is a gap to fix.
- Gathering assets (manuals, figures, device lists, scans, photos) is a defined step: `references/assets.md`.
- Every milestone is a test of the skill: afterwards, add its section to `references/retro.md` (what was done by
  hand or asked of Gary, and how the skill removes it), and fold fixes into scripts, steps and lessons as you go.
  Keep this file in sync with each change, not at the end.
- Lessons that also apply to editing existing tables (pack/convert, testing, cabinet use) are shared with the
  `vpx-table-editor` skill rather than duplicated; the original plan is `../vpx-table-author/planning/` (this skill
  supersedes builder-plan's pipeline and milestone list where they differ; the critic's corrections are all applied).

**Where it stands:** the milestone table at the end of this file, and `titles/ehoh/README.md`, whose newest "results"
section is the build on the cabinet. As of 2026-12-22, **Elvira's House of Horrors** (`ehoh_113h`, no table existed anywhere) plays whole games with
three ramps, VPW physics, and the crypt, house, trunk and garage driven by the ROM, with artwork, toys and a backglass.
Which version is on the cabinet: its last row in `TEST-GUIDE.md`. Its known faults are in the README's newest "results" section.

## Honest verdict (updated 2026-12-21 with what builds M1 to M6.8 proved)

| Goal | Verdict | Evidence |
|:--|:--|:--|
| M1: a table that starts, flips, scores and drains | **Done on SERVER in one session** | r5/r6 runs: GAME ON, 3 balls, 2,311,560 on the LCD |
| Every switch at its place, flat geometry traced | **Done in a day, then corrected for every build since** | The manual's switch figure is vector art, to scale (M2, M3: 2026-12-20). But labels sit beside their parts, and some lines are ramps, not walls: lessons 26, 34, 43, 53 |
| Ramps, the crypt, house, trunk, garage, VUKs | **Built in two days**; faults show up in play | Ramps r44 79/81 (2026-12-20), mechs r59 46/49 (2026-12-21). The ROM drives the toys. Ramp heights were estimates until M6.10; the manual's assembly drawings are to scale and give them (lessons 88, 89) |
| A community-quality look | **Closer than expected:** one night's work by several sessions (2026-12-22), Gary's verdict open | M7.1: art from Stern's LE photo, modelled toys, plastics and steel, checked against photos (`titles/ehoh/looks-review.md`). No baked lighting. The photos may only be used on Gary's own cabinet |

## Workflow

**A new title: one command first.** With the manual's PDF and the ROM set there, `scripts/Start-Title.ps1 -Set <set> -Manual <pdf>
-WorkFolder <work_folder> -Name "<Game> (Stern <year>)"` runs the device list, the ROM folder, the reading of the figures, the draft, the check of
the floor, a build and its first play on SERVER (`run_in_background`), and writes a report. `references/new-title-runbook.md` has what it needs,
what each step checks, its limits, and what to do after it. The steps below are the same things one by one, and everything that comes later.

1. **Gather** - follow `references/assets.md` (what, where from, where it goes, the one batched question).
   - The ROM set: `spike-tables` card pipeline (`scripts/spike2-pipeline.ps1`), Gary ticks Stern's EULA per card.
   - Which game: Gary picks from the list (`references/next-titles.md`: where it is, how to read each fact again, what our tools add to it).
   - What Stern has for it, with sizes, before any download: `scripts/stern_sources.py "<title>" --game <slug>` (manual, card,
     photos). curl and PowerShell fail on Stern's TLS; Python's `urllib` works.
   - The game's own numbers: `scripts/Get-DeviceList.ps1 -Set <set> -Out F:\Spike2\builder\<work_folder>\devices` (needs the ROM set,
     not the manual).
   - The manual: `scripts/manual_index.py <pdf> <work_folder>\manual --devices <set>.csv` finds the switch, light, driver, rubber and
     assembly figures with their pages and the switch figure's frame, lists the parts pages, and checks every number in the
     reference tables against the game. Without a ROM set, `--write-devices` makes the device list from those tables. **Page numbers differ per manual** (switch figure: Elvira p17, Munsters Pro p16): where
     this file says p17, p22 or p38 it means Elvira's switch, light and rubber figure.
   - Geometry: `scripts/render_figure.py` renders the switch figure at **1 px = 1 VPX unit** (`manual\pf_switches.png`; the frame goes in
     the spec); `scripts/register_figure.py` lines the rubber figure up with it (`manual\pf_rubbers.png`; drawn without ramps, so
     walls come from this one: lesson 68). `read_figures.py` writes the same file by itself.
   - Places: `scripts/read_figures.py` reads switches, inserts, posts, flippers, walls, spinners, holes, drop targets and gates from those figures by itself, each with a
     confidence, and `scripts/draft_spec.py` makes the first draft of the spec and `look.html`, a small picture of everything that still
     needs a look. Only those are read off zoomed, gridded crops. What it finds and what not: `references/figures.md`.
   - The floor: `scripts/check_floor.py` rolls a ball over the spec, without a build: which parts it can't get to, where it would rest. For a
     draft `--mend` opens what only a line of the drawing closes.
   - The test ROM folder with Guided Setup done: `scripts/New-TestRom.ps1 -Set <set> -WorkFolder <work_folder>`; look at its picture.
   **Rules first, before modelling** (Gary, 2026-12-21; the draft of `Start-Title.ps1` comes before it, it only has to serve, flip and drain): write `titles/<set>/rules.md` like `titles/ehoh/rules.md`: every shot
   with its flipper, its switches in order, what must be hit first and where the ball returns; the same for each plunge
   strength; what qualifies each device; every gate, post and small rail on the manual's figures. Start with Stern's own
   readme inside the ROM zip (`data/*README*`), then a rulesheet and two videos. How: `references/how-pinball-plays.md`
   section 9. The spec, the shot `expect` lists and the suite's `made`/`end` come from this file, never from memory.
2. **Spec** - `titles/<set>/spec.json` (a draft: `<work_folder>\title\spec.json`, outside git; Build-Table, Play-Test and Suite-Test take that
   folder's full path as `-Title`. It moves to `titles/<set>/` when it is worth keeping): parts in VPX units, `src` for where each value came from, `approx` for
   hand-read ones. `scripts/draft_spec.py` writes it: every number from the device list (`new_title.py`), every place it could read
   from the figures; each device without a position stays under `unplaced`, with a guessed part type and milestone;
   `new_title.py left <spec>` shows what is left. What each part needs, and
   the smallest set that plays: `references/spec-format.md`. The tests take their places (shooter lane, flipper heights, outlanes) from the
   spec (`scripts/table_places.py`); that page's last section says what is still Elvira's. `<set>` in a path is the set's name up to the first `_` (`ehoh`, `munsters`).
   Switch/coil numbers only from the manual + device CSV, never from vpmu-patcher maps. Lamps come
   from a figure file (`lights_file`: readings + the fit to VPX units).
   **A switch goes in only when the thing that reaches it exists:** ramp optos with their ramp, lock switches with
   their lock. On a flat table they would fake ramp shots or locked balls, and the game then searches for balls.
   Switches on motor toys VPMU moves (the device CSV's `motor` rows) never go in: VPMU closes them.
   Show Gary the game's mech list (CSV coils + motors) mapped to milestones with the first review.
3. **Review gate (Gary asked for it)** - `scripts/overlay_spec.py` draws the spec on the figure. Show Gary the
   overlay, the sources and the plan before the cabinet. Local SERVER builds and test runs may happen before the
   gate (they touch nothing of his); the cabinet never does.
4. **Build** - `pwsh -File scripts/Build-Table.ps1 -Title <set> -Rev rN [-AutoTest]`: generate pack, script syntax +
   name-clash check (also: no script-level name may hide a VBScript built-in, e.g. `atN` = `Atn`), `-Convert` with the
   pinned cabinet exe, round trip (no keys dropped), `-Audit`, sidecars (`.ini`, `.nix`), and for `-AutoTest` a 45 s
   load check (one Play-Test copy, `-Tag loadcheck`) that fails on any script error in the log (`-SkipLoadCheck` skips
   it). New folder per revision, never reused. The build fails when the audit says a part reaches into the ball,
   unless that spec part has `audit_ok: "<reason>"`; a gate whose bracket stands in a lane takes `bracket: false`
   (lesson 57).
   **The collision picture, for every build that changes geometry:** look at what a ball can really hit before you test it.
   `pwsh -File scripts/Collider-Picture.ps1 -Title <set> -Rev rN` makes VPX draw every collider in red, straight from above, over
   the manual's rubber figure (`build\rN\colliders\table\table-on-drawing.png`, 1 px per unit). `-Area 'x0,y0,x1,y1'` gives a
   close-up at 2 px per unit, up to 3 at once. About 20 s and one SERVER slot. Look for:
   - **red where the drawing has nothing:** a wall that runs past its drawn edge, or a gate's bracket plates (lessons 53, 57);
   - **gaps under 50 units** where a ball should pass: 50 px in the table picture, 100 px in a close-up;
   - **two walls that meet with a step or a corner,** also a small one: a step of 0.4 units already turned a ball aside;
   - **a wall in the drawing with no red on it.**
   A gate's big pale box is only its reach: the flap is the line inside, and bracket plates are short bars at its ends.
   **Height is not in the picture.** The red is flat, with no depth: a wall under a ramp shows through as a darker red, and a ball can
   pass over or under anything. Check heights in the spec (an invisible wall under a ramp's end: lesson 35).
   **The overlay leaves out** (read from every collider's `DrawUI` and the loop in `ViewportPane.cpp`, 2026-12-21):
   - the playfield and the glass (endless planes) and the plunger;
   - a part that is hidden in the editor, and a collider that is switched off in the table file;
   - everything the script does: it doesn't run in the editor. Doors, posts and gates are shown as the table file has them.
   **Drawn but not solid:** triggers and optos (squares) and kickers (circles).
   The script needs the SERVER desktop: it clicks three times by itself, only if nobody has touched the machine for a minute.
   **By hand,** to zoom or turn the view yourself. It counts as a SERVER copy, so look at `scripts/Show-Slots.ps1` first:
   1. Copy the build to a folder of its own. Never open the build itself.
   2. `& 'F:\Spike2\builder\vpx-pinned\VPinballX_BGFX64_BH.exe' -LiveEdit <copy.vpx> -Ini <copy of an edit.ini> -PrefPath <that folder>`.
      Every picture leaves its `edit.ini` in `colliders\<tag>\`; the one in `table\` opens both halves of the table from above.
   3. Click the note icon ("Overlays"), 76 px left of the pane's right edge, in the header: at 873,39 with that `table` ini.
   4. Under "Physic Overlay" click **All** (894,173). "Selected" shows only the parts you pick.
   5. Click an empty spot of the menu bar (700,13) to close the menu.
   6. Wheel = zoom at the pointer, Shift + middle drag = move, middle drag = turn, keypad 7 = from above again, Home = whole table.
   7. Never save (Ctrl+S). End the process by its id: closing the window ends in a "Visual Pinball Error" box. Delete the copy.
5. **Test on SERVER** (VPMU runs here: see `references/lessons.md`) - an `-AutoTest` build with
   `F:\Spike2\builder\test\server-test.ini` (`-Ini`, never the shared ini) and a PinMAME folder of its own
   (`<work_folder>\pinmame-test`, made by `New-TestRom.ps1`: `roms` junction, `nvram` restored from the post-Guided-Setup copy before
   every run. Elvira still uses the shared `F:\Spike2\builder\pinmame-test`, which links her folder of sets only). The harness coins up, starts, flips, launches and moves the ball onto targets, logging
   `Script.Print 'AT ...'`; VPMU's `switch closures` / `solenoid pulses` lines are the game's side.
   `scripts/Save-ProcessWindows.ps1` saves the playfield and LCD windows by handle.
   More copies at once: `-Copies N` takes free SERVER slots first, then the cabinet (see "Cabinet test runs"). Slots are
   shared by all sessions: `scripts/Show-Slots.ps1` shows what each one is running.
   **Fixing one thing: test that exact situation, not the list** (Gary, 2026-12-21; lesson 65). About 5 minutes, 1 copy:
   First look the symptom up in `references/how-pinball-plays.md` (section 1): likely causes in order, and the test that tells
   them apart. Check the expected path in the title's `rules.md`: some failures were wrong expectations. Then test that exact
   scenario with `Play-Test.ps1 -Scenario`, at a speed and roll from its section 2.2:
   1. From the logged path of the failure, take the spot just before it goes wrong: position, speed, how much the ball rolls.
   2. Run only that, 3-5 times, no rebuild needed to change it:
      `Play-Test.ps1 -Title ehoh -Rev rN -Copies 1 -Seconds 300 -Tag s1 -Scenario 'lane corner: 61,480 2,-27 roll 1 x5 expect 32 83'`
      (`roll` 0 slides, 1 rolls; `gate` opens the control gate; `coil 13` pulses that coil 1 s after the ball is placed; an existing item works by name: `'flip:R:75 x3 expect 32'`).
      Plunges: `plunge:d42g` pulls slowly until the ball is 42 back, then lets go (`g` opens the control gate). Use the depth, not
      a time: a timed pull (`plunge:450g`, ms) ends a frame early or late, and near the back-door strength one frame is 3 speed units.
   3. If the game must qualify the shot first, add what qualifies it: `after 25 26 27 wait 4` closes the three trunk
      standups as if hit, waits for the motor, then places the ball. `'skill x3'` plunges each served ball and drops it
      through the skill-shot lane; `newgame` gives every try a game of its own (slam tilt, coins, START; about 25 s
      more each), for what a game offers once, like the lit house: `'flip:R:50 x5 newgame expect 43 54'`; `'lamps 183 187'` logs every flash of those lamps and fails if one stays dark.
      `'fine 230,280 350,420'` logs every ball in that box every 1 ms (FINE lines), to see what it hits.
      `flip:` takes half percents (`flip:R:61.5`).
   4. Read the printed path (`x,y:speed`, `!` = it hit something), reason out what it touched, change that part, rebuild, rerun.
   5. When it passes, prove it with real flipper shots. The full suite runs only before an install.
   Each session does this on its own branch and commits every step that passes; the builder session merges the branches in
   the shared local git repo.
   **Spec keys for lanes and flaps** (M6.9; `titles/ehoh/spec.json` has one of each):
   - `flaps`: a spring flap a ball pushes past one way. `wall` = the flap, `trigger` (role `flap_in`) = just before it on
     the push side, `zone` = the outline a ball must leave before the flap is solid again (its face minus a ball radius).
     For an orbit ball the flap is the lane's wall; a gate part across the lane mouth is not.
   - `flipper_shots.checks`: rules for real flipper shots. A shot that closes one of `enters` counts as in the lane, and
     must then close all of `expect` (or one of `expect_any`) without losing more than `max_step_loss.pct` of its speed in
     one step between the `y` limits. `gate_open: <coil>` opens that gate for the shot (the ROM opens it only sometimes).
     `gate_by_rom` leaves the gate to the game and picks the expected path by whether it was open when the ball got there.
   - `test.lock_watch`: a lock behind a post (its coil, optos, ball count, `max_height`: how high a ball in it can be, default 30, so that a ball stopping on a ramp above it is not "locked"; the box it fills and the box its balls leave
     through). The test logs `LOCK <name> in/out`, leaves locked balls alone and reports each release as PASS or FAIL.
   - `locks` entries: a trigger the ball rolls over. `enable` = only while a coil or motor says so; `max_speed` = a slower ball goes in at once, a faster one
     passes; `catch_still` = a ball that comes to rest in it goes in 0.1 s later (`catch_speed`, default 0.5: how slow counts as at rest; higher where a slot in the wood holds the ball). For a pocket whose walls stop the ball use `max_speed` 1, or balls that are
     bouncing back out get locked too (Elvira's trunk mouth). Test each lock with a second ball in play (lesson 93).
   - `multi_ball: true` on an opto trigger that a second ball can enter before the first has left: it opens when the last one leaves.
   - `roll` on a shot: 0 slides, 1 rolls. A real flipper ball slides just off the bat, half rolls at mid table and rolls
     fully in the lanes; a placed ball without spin loses about three times as much speed there. Default 0.55 for fast
     upward shots.
   **Read the log review after every test** (Gary, 2026-12-21: "you should be looking at the logs after you run a
   test"; lesson 58). Play-Test ends with `scripts/Review-RunLogs.ps1` over its runs: one row per distinct problem line
   (dialog, script error, missing file/ROM/setting, plugin, missing sound, other ERROR/WARN), with count, first time and
   which runs. Exit 3 = the shots passed but the review found script errors or a dialog: not a clean test. A script
   `MsgBox` is never in vpinball.log; Play-Test reads each SERVER copy's dialog windows every 2 s into
   `run<k>\dialogs.log` and `shots\dialog_*.png` (cabinet copies are not watched). Report every row to Gary, or fix it.
   Run it by hand on any folder: `pwsh -File scripts/Review-RunLogs.ps1 -RunDir <build\rN[\tag]>`. A new harmless line
   goes in its allowlist only with the reason.
   **Pictures of the lamps in place:** `Play-Test.ps1 -Title <set> -Rev rN -LampShow '1-999,138-148'` lights each range of
   lamp numbers from the script while the ROM boots and saves one 1080x1920 still per range (`lamps_<range>.png`). VPX
   renders it off-screen, so it works while the RDP session is disconnected (window screenshots are blank then).
   With `-Machine cabinet` the still is 2160x3840 and takes about a minute. **For Gary's own view** add `-GaryView`: 2160x3840 on
   SERVER, with the view and picture settings of his live ini. Good for comparing builds, but a little softer than his screen (letters on
   lit inserts 22 to 1 there, 44 on the cabinet): take the final numbers from cabinet stills (`Measure-Speed.ps1 -Plan`).
   Between two runs, `scripts/player_picture.py <build> <out.jpg>` draws the same view offline in a minute, without a slot.
   Shots that only work in a row on one copy take the same `"group"` in the spec (lesson 62).
6. **Pre-install suite** (below) on an AUTOTEST build of the same spec. Every install names its report;
   failures don't block it, they go out as known-bad.
7. **Cabinet** (standing OK, no ask; tell Gary after) - `scripts/Install-Cabinet.ps1` does it all: `<stem>.vpx`, `.ini`, `.nix` (and `.directb2s` when the build has one)
   (no `.vbs`: the pack's script is the only script source), launcher `Play <label> VPMU.bat`, TEST-GUIDE row, load
   check, setup-log entry. By hand after it: the spike-tables inventory row and the title README's section. First boot of a set with no NVRAM opens Stern's Guided Setup: copy
   the SERVER post-setup `.nv` instead (with Gary's OK) or let Gary do it once.
   Then `scripts/Check-Screens.ps1 -Title <t> -Rev <r>`: the installed table on the three real screens with the real game, about 90 s. Look at its pictures, too.
8. **Hand-off to Gary: only what has passed.** Gary (2026-12-21): "there should really never be a time when you tell me to test
   something and it doesn't work because you should have already tested it." Lesson 82.
   - Write the list first: what to play, and the questions in groups of 4, only for what a player can judge.
   - **Each question has a proof line:** the run, the shot, how it was made, and the count ("suite final, left flipper 82%, 5 of 5").
     The run is on the exact build he gets (an AUTOTEST build with the same spec and generator hashes in `build-info.json`), with
     VPW physics on. The shot is made by a real flipper or the plunger; a placed ball alone is no proof.
   - **No passing proof, no question,** and it leaves the "play this" lines and the `-Look` text too. Fix the item first, or tell him it
     doesn't work yet and leave it out.
   - A flagged failure allows an install. It never allows asking him to test that item.
   - Say it is ready to test, wait for his "ready", then ask one group at a time with the question tool.

## Pre-install suite: before every install

Gary (2026-12-21): "a basic test to ensure every shot is hittable, and feeds back to expected places, like a list of
tracks ... You put the ball on the flipper and hit each shot, find the shot every time using binary search ... you also
drop a ball everywhere on the playfield and let it go and make sure it makes it to a drain or kicker or whatever. This is
the test you do before install." While working, use `Play-Test.ps1 -Scenario` instead (step 5): one situation, 5 minutes.

```powershell
pwsh -File scripts/Build-Table.ps1 -Title ehoh -Rev r77 -AutoTest    # the AUTOTEST build of the spec to install
pwsh -File scripts/Suite-Test.ps1 -Title ehoh -Rev r77                # run_in_background: Gary's budget is 30 min
pwsh -File scripts/Proof-Test.ps1 -Title ehoh -Rev r77 -SuiteTag <tag>   # then the proofs a suite can't give (titles/<id>/proofs.json), about 12 min
```

- **The shot map** is spec `suite.shots`, one per shot: `flipper` (L/R), `made` (the switches that prove it, in order;
  the first is what a try must close first), `end` (switch numbers, or `"flippers"` = back down where a flipper can
  reach it: not between the bats, not an outlane, not the shooter lane), `aim` (the shot's entrance: misses are judged against it), `guess` (first try, % down
  the bat, from `flip_contact.py`), optional `range` (default 5-95; below 0 = a backhand). `repeat` (default 5)
  shots round the window's centre, twice as many if one misses. `min_rate` (default 0.5) of them must be made.
- **Shots that need the game or change it** (same `suite.shots`): `at` = no search, only repeats round this % (a lock or an open
  lid: a search would use it up); `first` + `wait` = switches closed as if hit before every try, then seconds; `gate` = the test
  opens the control gate at the stroke (only then); `targets_down` / `targets_up` = drop targets set before the stroke;
  a lock behind a post is proven by `"<name> in"` in `made` (test.lock_watch: the ball rests in it), not by a switch the next
  served ball can close too;
  `every_copy` = every copy runs it, first in the list (the house is lit once per game: 6 copies, 6 lit tries).
- **Plunges**: `suite.plunges`, the real plunger pulled to a depth and let go: `item` (`plunge:d51g`), `label`, `made`, `avoid`.
- **Ready for Gary** (Gary, 2026-12-21: "there should really never be a time when you tell me to test something and it doesn't
  work because you should have already tested it"): `suite.ready` lists every item he will be asked to try (`ask` = the question),
  each with its proof: a `shot` (and which `way`), a `play` (a plunge), an `event` (a coil the game fires once the balls in `after`
  are locked), `phys` (physics items: tap pass, live catch, inlane, cradle), `lamps` (a lamp the ROM lights for what the ball did,
  from runs with the scenario item `lamps 183 187`: `{"lamp": 183, "start": "skill:d51", "after": [63, 64], "within": 2}`, or
  `"start": "first 25,26,27", "after": ["coil 10"]`; every lamp must light every time, `tries` times, on the cabinet: a busy SERVER misses short flashes, so its tries are named but not counted), or `missing` = no test yet. The report ends with that table. It counts real flipper strokes and plunges on this build
  folder with VPW physics on, also from other runs there (`Play-Test.ps1 -Scenario 'flip:R:48 x5'` within 1 % of the suite's own
  aim), and never a placed ball. A scenario's path stops at y 1450; the report carries it on to the bats (right in 855 of 868 balls,
  r125m69 and r155m610), so a ball that rolls between them doesn't count as back at the flippers. Too few tries, under `min_rate`, or not run = no. **Ask him only what says yes.**
  When the suite aimed a shot badly, shoot it again on the same build at the better aim, at least `repeat` tries at one %
  (`'flip:L:81.9 x10'`; with `after 25 26 27` when the shot has `first`): the newest such series that makes `min_rate`
  then counts, and the row still names the suite's own result. A lock the game keeps shut in a multiball (Elvira's trunk) needs
  `newgame`: `'flip:R:68 x10 newgame after 25 26 27 wait 1 expect 34 35 28'`, about 60 s a try. Shots with `gate` or `targets_up` can't be proven that way. **A plain `flip:` at one of the
  `at_pct` of a check with `gate_open` opens the control gate** (Elvira: `flip:L:80`, `82`, `84`): for the gate-shut route take
  81.9, not 82 (r125m69: 82 % gave ten shots at an open gate).
- **Where balls come back** (`suite.feeds`: `name`, `from` = switches, `by` = the lane's switch, `end` = `right flipper` / `left flipper`,
  `min` share, `tries`): counts every followed ball of the build folder that closed a `from` switch and then `by`, whatever shot it came
  from, by where it first reaches the bats. Under `min` = a failure. Elvira: balls that leave the pops by the right lane reached the right
  flipper 1 of 38 times on r155m610 (between the bats 36), 17 of 17 with the lane's corner fixed (r157ln); on video 9 of 9.
- **The search** (`templates/autotest.vbs`, `aim:` items): the ball is cradled on the flipper, the bat drops and fires
  when the ball has rolled p % down it. A try is a HIT if the first switch it closes is `made[0]`. A miss is EARLY or
  LATE from its path: which side of `aim` the ball passes, on its real path (sampled every 1 ms) where it reaches the
  aim's depth, or on its heading just before its first bounce if it hits something first; a later hit sends the ball
  further across (left flipper: further right; measured r73/r74). A straight line from the start of the flight was
  wrong: gravity curves long shots (r76-suite-b). It halves the range until a hit, bisects to each edge of the window
  (0.5 % apart: whole % missed narrow windows), tries the untried points inside it (the house hit at 19-20 and 25-26 %
  but not 23: holes are reported), then repeats round the middle of the longest run of hits: the centre and 0.5 % either
  side in turn. If early and late meet without a hit it tries up to 9 more round that point ("near"): the same % does
  not land in the same place each time, so one try at each % can step over a shot. Window in % and in ms after the
  bat dropped. A try is judged once its ball has been back for 1.5 s (a ramp ball on its return rail is not back until
  its inlane switch). Tries off the early/late pattern are counted: many mean the aim point is wrong.
- **The better aim** (lesson 84): a first round under half moves the aim (twice at most) and counts anew. When half of the repeats
  or fewer then close the whole path, the harness shoots a second series at the best other aim (it may move once more) before
  anything is called a fail. The aim: where the shots that made the path passed `aim`, against where the shots pass it now, over
  how far the pass moves per % (fitted to this shot's tries), and 10 units further when every miss is on one side. So it still
  works when the spec's `aim` point is off. Either series can pass the shot; the report judges by one and names the other
  ("first series at 70 %: 2/10"). No second series: when the best aim is the one just used ("no better aim"), when no window was
  found, and for `every_copy` shots. A bad aim is saved this way, a bad shot is not: against simulated shots a fixed aim 1.5 %
  late passes 100 % of the time (85 % with the r125m69 suite), a shot that is not there 0 %.
- **A shot the game must be ready for**: `first` switches are closed before each try, and with `ready_coil` the ball is only placed
  once that coil is on (closed again up to 8 times; a try whose coil was off at the stroke is shot again). Elvira's trunk lid
  (coil 10) opens for 8 to 13 s, and not after every set of targets: with a fixed 4 s wait, 13 of 31 good ramp shots rolled past
  a shut lid and counted as misses of the trunk (rs26-second, rs27-second). Keep `wait` short (1). Still off after 8 sets = the game
  won't open it now (a multiball): the suite starts a new game and asks again, twice at most per shot (r155m610: 5 of 5 tries wasted).
- **No window found**: the shot is judged at the aim the spec knows, `best`, else `guess`, with the usual repeats. One miss judged to the wrong
  side can send the search away from a narrow shot for good (r170m611: target 26, 1.5 % wide). So keep `guess` at the last measured aim.
- **A known best aim**: `best` on a searched shot. The search still measures the window; the repeats go to `best`. For a shot whose
  path jumps between two lanes at the same % (Elvira's right orbit from 82.5 % up: 20 to 30 units apart, one goes in), one try per
  % can't find the solid spot.
- **A ball off a ramp** counts as back only after 1 s on the playfield, in the suite and in every scenario: it drops through the cup at the
  ramp's end and still has to roll to its inlane switch (r146nx: 0.25 s after it was last above height 20). A ball that stays within
  40 units above height 20 for 5 s hangs there: `STUCK height_<h> x,y after <item>`, a failure in both reports; the test then frees it.
- **Cups at the ramps' ends** (`test.ramp_cups`: `name`, `at`, `r`, the `switch` behind it): every ball's stay is timed and printed in both
  reports, from getting into the cup to falling below height 20 and to its switch (`CUP right ramp cup: 0.10 s in the cup, 0.33 s to
  switch 5`). Longer than `test.cup_max_s` to the switch is logged as `HANGS in the right ramp cup, 2.3 s`. The suite report calls it a
  wobble when the ball came out by itself within twice that limit (r155m610: 2 of 47, 1.01 and 1.05 s, moving all the time). Later than
  that, or still there after 5 s, is a hang: the table's fault, by name, and the shot fails for that, not for a missed switch. The limit
  comes from the real ball on video (Elvira: 0.44-0.75 s on three machines, limit 1.0).
- **A full lock lets its balls go one by one** (the garage: 8 to 15 s after it is full, then 2.6 s apart). The next item waits until they are
  out (`ATReleasing`), and a ball still counted as locked is never parked (r146nx s2: two of three were lifted as they came free).
- **Never move a ball by hand off a switch it rests on.** VPX keeps it on that trigger's list, so when the same ball comes back, no `_Hit`
  fires and the game misses a ball (r155m610 run4: the garage's switch 39 stayed open for 220 s and the trunk never opened). A ball the
  garage post has held for 10 s with nothing else in play is let out through the post (`ATLetOut`, 0.38 s, logged as `test: coil 13`, which
  no report counts as the game's).
- **Other balls** are held in the air over the shooter lane while a shot is aimed and followed (`ATKeepClear`), in every test build; a ball
  sitting in the shooter lane is launched first. Measured on 930 tries of 2026-12-21 against one-ball tries of the same shot and %:
  a loose second ball took the hits from 50 to 24 % (n 33), one in the shooter lane from 46 to 29 % (n 17); one locked in the
  garage did no harm (n 55) and stays. After the shot the held balls go down the drain, where extra balls end anyway; with the
  shot's own ball locked, one goes back into play. The try's log line ends with where the others were (`others held lock`).
- **Bumped tries**, the safety net: a ball knocked on the bat is fired too early or too late. The stroke's time gives it away (more than
  25 ms off the middle of this flipper's tries within 4 %), whatever the shot did. Such a try is logged as `bumped`, not judged,
  and shot again; the report counts them.
- **The drop sweep** (`drop:` items): a grid (`suite.drop`: `box`, `step` 70, `limit_s` 20) over every point a ball can
  reach (flood fill from `seed` through the walls, posts and bumpers, so pockets outside the outer walls are skipped;
  `skip` boxes for anything else). Each ball must reach a drain, a kicker or lock, the shooter lane, or the bottom
  (y > 1450, and 40 below where it started) within `limit_s`; otherwise DROP FAIL with where it was last.
- **The report**: `build\<Rev>\suite\report.md` (shot | flipper | window | width | n/N made | ends where expected |
  result | fails, then every drop that failed), `report.json`, `aim_<shot>.png` (every try's path: green hit, blue early,
  red late; thick = the repeats), `drops.png`. Exit 1 on any failure. A repeat counts if it closed `made` in order and
  ended where `end` says. All of them: PASS. At least `min_rate`: "PASS, scatters", with the rate. Fewer: FAIL.
- **The install** (Gary, 2026-12-21: failures do not block an install; the install names the report it went out with):
  `Build-Table.ps1` writes `build-info.json` (spec and generator hashes; the harness file is left out).
  `Install-Cabinet.ps1` (through `scripts/Test-SuiteGate.ps1`) finds the newest suite report with the same two hashes, puts it
  and its known-bad list (failing shots, trap spots) in the setup log and the TEST-GUIDE row, and installs. It stops only
  when no AUTOTEST build of the same spec and generator has a suite report. `-SkipSuite -SkipSuiteReason '<why>'` overrides and puts the reason in the
  setup log. Tell Gary the known-bad list with every install.
- **A table without a shot list** (a first playable: no `suite.shots` in its spec) has no shot that could pass or fail. Its suite run starts, on
  copy 0, with the **basic check** (`templates/autotest-basic.vbs`), and then does the drop sweep. **All its items must pass, and the run must have no
  script errors; otherwise the install stops.** That is stricter than for a missed shot on purpose: with one of these broken nobody
  can play the table. Trap spots from the drop sweep stay a known-bad list.

  | Item | Passes when |
  |:--|:--|
  | trough | the game serves the first ball, it rests in the shooter lane and closes the lane switch |
  | plunger | the plunger (or the Launch button on a table without one) gets it onto the playfield, within 3 tries |
  | every flipper | its button, through the game's own code, raises the bat within 1 s, and it comes down again |
  | every drain | a ball let go above it ends in that drain, not in another one |
  | next ball | the game serves again after a drain |
  | auto plunger | the coil's handler, or the game itself, gets a ball onto the playfield |
  | ball count | trough, table and locks together hold as many balls as the machine has |

  As soon as the spec has one entry in `suite.shots`, the rule above for tables with shots applies and the basic check is no longer run.
- `suite.only` (prefix list, like `test.only`) trims the suite for a quick check of one shot; never install on that.
- Copies: `Suite-Test.ps1 -Copies 6` (default) runs `Play-Test.ps1 -Copies N -Machine auto -Suite`: free cabinet slots
  first, then SERVER's (3 each, all sessions counted), with the global slot claims, so windows never stack.
  Copy 0 only runs on the cabinet and has all the plunges: the plunger's timing needs the game's CPU at full speed.
  Copies split the items by name (a shot and all its tries on one copy) and quit when their list is done ("suite done"). Each name goes to
  the copy with the least work so far, by measured seconds (searched shot 250, fixed 95, plunge depth 80, drop 1.4): with 4 copies the longest
  then needs about 22 min; round robin took 26 (r170m611).
  `-Cabinet 3 -Server 1` instead of `-Copies` sets exactly how many run where; copy 0 is then always one of the cabinet's.
- **After a change of the flippers** every aim moves (up to 2.5 % on 2026-12-22), and a shot with a fixed `at` has no search to find it again. **Measure the aims before the suite, then one suite
  is enough** (`references/flippers.md`, "aims first"):
  1. `aim_scan.py <spec> --plan`, two rounds of short runs with a cabinet slot per flipper (11 to 17 min a round), `aim_scan.py <spec> <build>\<tag> ... --json titles/<id>/aims-next.json`.
  2. `suite_aims.py <spec> --start titles/<id>/aims-next.json --write` in the same commit, build, suite and proofs.
  3. Only if the suite then finds clearly better aims: `suite_aims.py <spec> <that build's folder> --write`. The spec's hash changes, so that needs a new build and suite.
  Trials: `suite.only` and a lower `repeat`, a few minutes on 2-3 copies.
- **Start spots**: for every failed shot, kicker that kept a ball and trap, the report gives the ball's place and speed just
  before it went wrong as `x,y vx,vy`, with the last switches, so the next fix is tested on exactly that scenario (Gary,
  2026-12-21) and not with another suite run. Also in `report.json` (`shots[].start`, `stuck[].start`).
- **Several right endings** (`scripts/shot_ways.py`, from `titles/<id>/rules.md`): a list inside `made` = any one of those
  switches; `ways` = several endings, each with `when`: `"coil 19": true` (the game had it on during the shot) or
  `"motor 1": "UP"` (where the toy stood when the ball got there). The right orbit goes round to 32 only when the game
  opened its gate, else into a top lane and the pops. `test.launch_ways` judges launches the same way in the ordinary report.
- `required: false` = players can make it but nobody has to (ramp backhands): shown, never a failure. `range` below 0 % = a
  backhand, the ball hit before it is level with the pivot (it lies in the cradle at about -16 %).
- `avoid` on a shot: switches that must not close after it (right loop: not the left inlane, 2).
- Script errors anywhere in a run's log (load time too) head the report as RUN BROKEN and fail it.
- A kicker that keeps its ball 10 s (a lock that never lets go) is a trap spot: the harness logs `STUCK <kicker>`, frees the
  ball and goes on, so one broken lock can't stop the suite (rs4-trial: the crypt).

### A build that should only look different: the short proof

Looks must not change play. So a looks build (new pictures, plates, ramps' faces) needs no full suite, but proof that nothing a ball
can meet has changed since the build that passed it. About 25 minutes (12 when no ball needs the second round): `scripts/Test-SamePlay.ps1`.

1. `Build-Table.ps1 -Rev <ref> -SpecOf <tested> -AutoTest` builds the tested build's own spec with today's test script and fixed
   randomness; `Build-Table.ps1 -Rev <new> -AutoTest` the new one the same way (both without `-RealRandom`).
2. `Test-SamePlay.ps1 -Title <set> -Tested <tested> -Ref <ref> -New <new>` (run_in_background):
   - **Offline** (`check_play_same.py --against <tested>`): every part, the table's own script and its settings are the same but for looks.
     This is the proof. A difference stops the test: then the full suite is due.
   - **Live** (`same_play.py`): real shots, plunges and drops of the tested build, each as a ball placed where it had left the bat, run on
     the reference twice and on the new build once, side by side. The balls the new build leaves first then run in three more runs of each
     build, and each ball is judged by itself: every way to deal the runs into two groups is tried, and the real one must be the most divided.
3. The collision picture of both builds (`Collider-Picture.ps1`), the frame times (`Measure-Speed.ps1`), and the load check of the install.

**Don't compare hit rates for this.** Ten shots a side can't tell 80 % from 60 %, and two runs of one table differ as much as two repeats in
one run: the flipper picks one of a few end points at random (r132e74: median 14 units apart at y 1050). A placed ball runs the same path
every time in a build with fixed randomness, 0 to 1 unit apart after half a second, when no other ball is loose (the names start with "solo").
**What it can see** (trials of 2026-12-22, M6.11 as the reference, 5 runs against 3 or 4, 29 balls in the second round):

| Build | Total of the first round | Ball by ball |
|:--|:--|:--|
| M6.11 built a second time (rs48-ref2) | same | same, 0 balls |
| M6.11 with one old wall corner, 2.2 units (rs48-bad) | same, p 0.17: missed | different, 3 balls, one of them at that corner |
| M7.1's spec with new points on the right orbit's plate (rs48-art) | - | different, 3 balls; the offline half names the part (`RightBankBlockTop`) |

So the ball by ball round is the one that counts. One ball alone can still be chance: with 5 against 4 runs a ball that is the same comes out
as most divided once in 126 times. Look at where it parts, and run that ball again before you call it a fault.
**The full suite is due anyway** when the offline half finds a difference, when the generator or a template changed what the real table's
script does, or when a new part can touch a ball.

## VPW physics (opt-in)

`"table": {"physics": "vpw"}` in the spec turns on VPW-standard physics; without it the pack is unchanged. Elvira has it
since build M6.8. The plan is `F:\Spike2\builder\elvira\manual\m7-physics-plan.md`, steps 2-3 (physics is milestone M6
here, whatever the file name says). It sets playfield friction 0.22, element scatter 2 (test builds keep 0) and slope 6.5
(override with `table.friction` / `default_scatter` / `slope`); flipper values for `table.era` (only `"90s+"` so far,
the default: strength 3250, ramp-up 2.5, EOS torque 0.375 over 6); adds `TriggerLF`/`TriggerRF` (27 units all round the
bat, the pivot too: lesson 90) and `CorTimer`; and
appends `templates/vpw-physics.vbs` (nFozzy FlipperPolarity, FlipperTricks/EOS, live catch, cradle collision, post and
sleeve dampeners, TargetBouncer; VPW's code verbatim from a pinned commit, changes marked `ADAPTED`). In F12 the table
option **VPW physics** (On/Off, starts On) is the A/B lever: Off restores EOS torque 0.75/6 and skips all the script corrections.
`"coil_rampup": 0|1|2` in the same block picks VPW's coil ramp-up (0 fast, the default; 2 slow, which VPW's comment ties to
tap passes): a feel choice for Gary, one line to compare.
`"stroke_elasticity": 0.6` there is the bat's bounce while it swings up; left out = VPW's own 0.88, at which it knocks the ball about 11 times on the way
and each knock throws it a little elsewhere. At 0.6 five equal shots leave 0.3 degrees apart instead of 1.5 (lessons 83, 90). It moves every aim
(measure them again: `suite_aims.py`) and lets the raised bat stand steeper before backhands fail.
Test flipper shots (`ATBat`) go through the same path as a player's press. Not yet in it: SlingshotCorrection, inlane
speed limits, dampener collections (each ring's own `_Hit` calls VPW's `dPosts_Hit` / `dSleeves_Hit`).

**Physics tests** (plan section 3; spec `test.physics`): `Build-Table -AutoTest -Physics` builds a test copy whose items
are only the `phys:` items (`templates/autotest-physics.vbs`) plus the flipper shots: bounce (COR) per part class at
4/6/16/30, empty-bat swing time, key-to-coil delay through the ROM, a ball down the inlane onto a held bat, cradle
bounces, live catch at bat-up offsets, tap passes, and every flipper shot's exit angle and speed. The generator picks
each bounce item's approach (no other part in the way) and stops if a part has none: that part may be walled in
(lesson 76). `Play-Test -Vpw on|off` forces the F12 option in every copy (`AT_VPW`), so one build gives both sides;
`scripts/physics_report.py <build> <tag on> <tag off>` writes `physics-report.md`, summary table first, and exits 1 on a
failed check. Run both sides on the cabinet (3 copies, about 7 minutes a side): on a busy SERVER game time runs ahead of the
physics, so key to coil read 41 ms against 2.8 and bats fired late (r93pp; the report leaves such shots out and counts them).
**One physics item on any test build**, the normal AUTOTEST one included: `Play-Test -Vpw on -Scenario 'phys:tap:L:70 x5',
'phys:catch:R:6 x5'`. The report ends with PASS or FAIL per item (`physics_report.py --items <build>/<tag>`): tap = went straight to the
other bat (`lane` = it got there by a lane, off a slingshot or too late, and is no pass; only the lengths in the spec's `suite.ready` are judged, others are measured), catch = stopped, inlane = went over the held bat to the other one, as on the real game, cradle = came to rest. Inlane balls start `slow` (top of the inlane),
`ramp` (off the ramp) or `g80` (let go 80 units before the bat). **The same real balls on two builds:** `test.physics.path`
(`name: [x, y, z, vx, vy, vz, roll]`, taken from the TR lines of suite logs) gives `phys:path:<name>` items: the ball is put down in that state and left alone, every knock is
logged with its speed before and after (`HIT`), and the way ends in one of `path_ends` (`[name, x0, y0, x1, y1]`) or after `path_seconds`. Several hundred balls take about 20 minutes. `:e66`, `:b60` or `:f30` after an item's name tries another
raised angle, bat bounce or bat friction for that item, without a rebuild. In a -Physics build, a rerun item's tag is joined to the full run's, later ones winning:
`physics_report.py <build> physon1+../<rN>pp/tapon1 physoff1+...`. Reports are kept in `titles/<set>/physics-report.md`.
```powershell
pwsh -File scripts/Build-Table.ps1 -Title ehoh -Rev <rN>ph -AutoTest -Physics
pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev <rN>ph -Copies 3 -Machine cabinet -Seconds 600 -Vpw on -Tag physon1
pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev <rN>ph -Copies 3 -Machine cabinet -Seconds 600 -Vpw off -Tag physoff1
python -X utf8 scripts/physics_report.py F:\Spike2\builder\elvira\build\<rN>ph physon1 physoff1
```

## Repeatable flipper shots

**Measured 2026-12-21** (raised bat 70 degrees, left bat; spread = sd where the ball crosses y 1400). The same test shot spreads by about
5 units at 73 % of the bat. It takes two things: the ball reaches the stroke about 0.1 units (0.3 ms of roll) different each time, and at
some spots on the bat the stroke turns that into 5 units or more. Elsewhere 1 ms of flip timing is worth about 1.2 units. The script's random
numbers and `Table1.Friction` play no part (lesson 83 has every number and what is still a guess).
- **Every test build** starts the script's random numbers from one fixed point, at load and again at every item (`ATSeed`), with
  difficulty and scatter 0. A **plain `flip:` shot** starts from a set ball state (`ATFlipPin`, from spec `flipper_shots.roll`); its repeats are
  0, 0.25, -0.25, 0.5 and -0.5 ms along the roll, the same in every run, and other loose balls are held in the air over the
  shooter lane (`ATKeepClear`; one lying there would move the shot by about 1 degree). This makes runs comparable, **not identical, and no script can**: the engine picks one of a few fixed end points at random
  (the same ones on both machines), within 0.05 units at a good spot, up to 14 apart at a bad one. So never judge a fix by one shot: fire x5 or
  more before and after, and compare which end points come up, not the average.
- **A placed ball** (`shot:` items) skips the stroke and repeats best: five left orbits stayed within 1 unit for 0.5 s (from the
  lane to the top middle), were 6 apart at 0.7 s and went their own ways in the pops (rp8 g2).
- **The suite keeps the natural roll**: it counts a hit rate over scattered repeats, which is what a player meets. Other balls it holds in the air too.
- **`Build-Table.ps1 -AutoTest -RealRandom`** keeps what Gary's build has: difficulty 0.2, the parts' scatter, `Randomize`, plunger
  random 0.3, natural roll. Use it for the last proof before an install. Real builds always have all of it (the switch refuses one).
- **To find out what a value does to the spread**, one build, any number of settings in turn, about 1.5 s a shot:
  `Play-Test.ps1 ... -Scenario 'phys:repeat:L:73:cradle:base+vpw0_st2200:20 x1'`, then `python -I scripts/repeat_report.py <run folder>`.
  Starts and settings: top of `templates/autotest-repeat.vbs`. One spot proves nothing about a value: scan the bat
  (`calc` with `pc2`), because a change often only moves the bad spots.
- **What a script can change while the table plays** (checked in the source): flipper strength, ramp-up, EOS torque, elasticity, friction and
  scatter: yes. `Table1.Friction`: stored, but the engine read it at load. `Table1.GlobalDifficulty`: readable only (`put_` does nothing in play).

## Rules

- **Never ask Gary to test something that hasn't passed** (Gary, 2026-12-21; lesson 82). Everything on his list has passed on the exact
  build he gets, with VPW physics on. A failing item is fixed first, or named as not working and left out of the questions.
- New file names only. Never overwrite a cabinet table, never edit the live Tables folder in place.
- **The spec is the only source.** Gary may tune a finished build with the `vpx-table-editor` skill ("flippers softer"; `../vpx-table-editor/references/tune-builder-table.md`).
  What he likes there also goes into `titles/<set>/spec.json`, with his words and the date in the part's `src` (a table value: a `_..._note` beside it), before the next build, or that
  build loses it. The page says which key; where it says "no key yet" (flipper strength, slingshot force), give the generator one first.
- Never point `-Convert`/`-Audit`/`-Play` at the cabinet: `Invoke-Vpx.ps1` refuses `Z:\`, `\\virtualpin\` and the
  OneDrive Tables path.
- Every VPX command line runs with a timeout and kill (`Invoke-Vpx.ps1`): a failed load or a script `MsgBox` is modal.
- Convert with the **pinned copy of the cabinet's deployed exe** (`F:\Spike2\builder\vpx-pinned`, SHA-256 checked
  against `Z:\Visual Pinball\VPinballX_BGFX64_BH.exe`), so the saved format is the one the cabinet loads.
  After a deploy-vpx, re-copy it and note the new hash.
- Stern's manual art, photos and ROMs stay on SERVER (`F:\Spike2\builder\<title>`), never in the repo, never
  published. Built tables are for Gary's cabinet only.
- AUTOTEST builds never go into the cabinet's Tables folder, launchers or TEST-GUIDE. They run there only as
  `Play-Test.ps1 -CabinetRuns` copies under `C:\Visual Pinball\Spike2\builder-tests\` (Gary's OK, 2026-12-21).
- Plugin ports (RemoteControl / Inspector) only in a separate test ini and only with Gary's OK (firewall is off).
- Back up and restore the game's `.nv` around any automated test that uses the cabinet's NVRAM.

## Cabinet rules (from spike-tables `references/cabinet.md`)

**No ask needed** for the two scripts that check and lock for themselves, on Gary's standing OK (2026-12-21): installs
(`Install-Cabinet.ps1`) and play-test copies (`Play-Test.ps1`, whenever he isn't playing, several at once).

Anything else that launches VPX there: take the lock with `../vpx-table-author/shared/scripts/Cabinet-Lock.ps1` (its DCOM
check refuses while VPX runs; lesson 40), ask Gary for hands-off time, message the main session (`server-vpxbh-main`) and any
linked session that uses the cabinet, and wait for an explicit "done" from whoever holds it (an idle process list is not
enough: another session's runner may be between launches, as on 2026-12-20 13:00); say when done. TEST-GUIDE numbers: read the highest in use right before adding
a row (another session may have just taken the next one). Launch through a
one-shot `schtasks /it` task; close VPX through CIM Terminate. Copy to the cabinet only finished, SHA-256-checked files.

## Cabinet test runs

SERVER runs two copies at once in real time (lesson 20). For more, add copies on the cabinet (i5-10400, 6 cores /
12 threads, RTX 3080):
```
pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev r76 -Copies 4 -Tag t1                     # auto: the first free slot on either machine
pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev r76 -Runs 2 -CabinetRuns 3 -Tag both1    # explicit: 5 copies, one sweep
pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev r76 -Runs 0 -CabinetRuns 3 -Tag cab1     # cabinet only
```
`-Copies N -On auto` (the default when neither `-Runs` nor `-CabinetRuns` is given): each copy takes the first slot that
comes free on either machine, the cabinet's when both are free (Gary works on SERVER). `-On server` / `-On cabinet` force one
host (`-Machine` is the same parameter). Copies start as slots come free; the report says which host and slot each one got.

**Slots** (`../vpx-table-author/shared/scripts/Test-Slots.ps1`, one mutex for all sessions). 3 on SERVER
(`-MaxServerCopies`), 3 on the cabinet (`-CabinetMax`), all sessions counted, so play tests of different sessions share the
cabinet. A copy takes one slot, not the machine:
- A claim file per running copy in `F:\Spike2\builder\slots\`: `slot<i>.json` (SERVER), `cab<i>.json` (cabinet). It names the
  Play-Test process (PID and start time), so a claim whose process is gone is free again (a cabinet one after the repair below).
- The slot places the playfield, LCD and caption at x = 20 + 380 x slot, so copies of different sessions tile side by side
  (Gary, 2026-12-21: three sessions' copy 0 stacked on one spot).
- No slot free: the copy takes a numbered ticket (`slots\queue\`). Only the first in line for a machine looks at it,
  every 5 s; the others read the ticket files, every 10 s, and start no process and no WMI query. First come, first served, on both
  machines. A run holds one ticket at a time, so a 6-copy run holds a one-copy check up for one turn at most.
- `Show-Slots.ps1` shows every slot with its run, who waits in line, and who has asked for the cabinet alone.

**The cabinet lock** (`Cabinet-Lock.ps1`) is shared by all play tests under one owner, `vpx-table-builder:play-tests`: the first
copy in takes it, later ones extend it, the last one out releases it. To everyone else it is an ordinary lock.
An exclusive user must not starve: `Cabinet-Lock.ps1 -Acquire -WaitMinutes N` posts a request, new play-test copies then hold
off (on `auto` they go to SERVER), the running ones finish, and it gets the cabinet. `Install-Cabinet.ps1` waits like this by
itself (`-WaitMinutes`, default 45). Tested live 2026-12-21 (build r93sc, tags cs3-cs9): a 2-copy and a 1-copy run side by
side at full speed (1.00), and a lock request made meanwhile got the cabinet 4 s after the last copy left.
A session on scripts from before this (no tickets) can still take a freed slot ahead of the line. Never start VPX on the
cabinet without the lock: play tests would take it for Gary's.

Cabinet copies are numbered after the SERVER runs and share the sweep (`AT_SHARDS` = all copies). Their logs come back
into `build\<Rev>\<Tag>\run<k>\at.log`, so one `plot_tracks.py` call reads both machines. `-Tag` gives each play test
its own folder; cabinet runs refuse to append to an existing `at.log`. `at.log` holds the whole run, also past the 5 MB where VPX
deletes `vpinball.log` and starts over (lesson 92); the run's last lines say how often that happened and whether anything was lost. What `scripts/Cabinet-PlayTest.ps1` does,
none of it optional:
- Joins the play tests' cabinet lock (above) per copy, after a DCOM check that Gary isn't playing. A run closes, cleans up and
  checks only its own copies, folder and junctions, and each copy gives its slot back as soon as it is done.
- Copies the table into a new folder `C:\Visual Pinball\Spike2\builder-tests\<title>-<Rev>-<Tag>-<stamp>\run<k>\`
  (SHA-256 checked). Gary asked for the whole harness inside the launchers' folder. It is not OneDrive-synced: the
  cabinet's only registered sync root is `D:\OneDrive` (checked 2026-12-21; `C:\Visual Pinball` carries the 0x80000
  "pinned" flag but no sync root covers it).
  Each copy gets its own pref folder, test ini and VPMU folder, so the live NVRAM is never used. The live `<rom>.nv`
  is still backed up first and hash-checked after: one backup for all play tests that overlap, taken when the first came in.
- The test ini is the SERVER one plus: sound off, V-Sync off (lesson 50), every output plugin off (DOF would fire the
  real contactors and shaker), and Gary's input devices marked known (lesson 49). Junctions (removed at the end)
  link the ROM set and Gary's `plugins` and `scripts` folders (lesson 48).
- Launches each copy with a one-shot `schtasks /it` task. PAExec is not on SERVER. The launcher on the cabinet closes
  its copy by itself at `-Seconds`+60, and SERVER closes it at `-Seconds`. A SERVER that dies mid-run leaves nothing running.
- Checks the cabinet's process list every 2 s. A VPX whose command line is not inside a `builder-tests` folder means Gary
  started a table: every run closes its own copies at once and gives its slots back; his process is never touched. A copy of
  another play test is not Gary. Copies that wait start again once he has stopped. Tested
  2026-12-21 with a stand-in process: the test copy was gone 4.1 s after it started, slot and lock given back.
- Shows a caption window under each cabinet copy, as on SERVER: copy number, item n of N, time run and left, the
  item's sentence, TRAPPED / NOT BACK / STALL notes. It runs in Gary's session from the same launcher, reads that copy's
  log on the cabinet, and is closed with its copy.
- Heals a run that was killed mid-way (`Repair-CabOrphans`, by the run that is first in line for the cabinet: when a dead run's claim is there, and every 3 min). Each
  run writes `owner.json` (SERVER PID and start time). Test processes whose run's Play-Test is gone are closed, their
  junctions removed and its slots freed; the shared lock goes only when no live run holds a slot. Tested 2026-12-21: a run killed with 2 copies up left 9
  processes and its lock; the next run cleared them all, then ran. `Repair-CabOrphans -DryRun` only reports.
- The live NVRAM cannot be left half-written. Test copies never use it. It is restored only if its hash changed while nothing
  but test copies ran (not after Gary played: his VPX runs, a run saw it, or his own `vpinball.log` was written), so an old
  backup never replaces his newer file. A restore copies beside it and renames over it in one step.
- Measures frame rate per copy with the cabinet's PresentMon (VPX logs no frame rate; one trace session per copy, so runs
  don't stop each other's recording; a copy that is done within a minute has none). A leftover default session, from a
  PresentMon killed by an older script, makes all others lose their frames: it is stopped before the first recording.
  Also CPU and GPU load through DCOM performance counters. Speed per copy, two ways (`Get-GameSpeed.ps1`): game speed = game seconds of the `AT`
  lines per wall-clock second, per minute (VPX's clock); and VPMU's emulated/wall ratio (the Stern CPU). A copy needs
  both at about 1.00.

SERVER cap (Gary, 2026-12-21): at most 3 VPX on SERVER at once, counted across all sessions (4 froze his RDP). The tables run at
normal priority, Play-Test and its helpers below normal. Below normal the tables starve whenever SERVER is full, and other
sessions' tool calls alone take about a third of it (each starts a `pwsh`, about 1 s of CPU). Measured 2026-12-21 with 3 copies at 100% CPU: Stern CPU 0.44-0.60
of real time below normal, 0.86-0.92 at normal. So 3 SERVER copies still don't hold real time while sessions work: run what
depends on shot timing on the cabinet. If Gary says SERVER is hard to use, go to 2.
`-MaxServerCopies` (default 3): a SERVER copy waits for a free slot, it never fails for it. It counts every VPX process on SERVER as well as the slot files, so copies started outside Play-Test count too.
Every kill in these scripts is by PID or by the run's own command line, never by process name.

**How many copies** (measured 2026-12-21, r76 Elvira M6.8 AUTOTEST, 180 s each, 60 fps cap, nothing else on the cabinet):

| Copies | fps per copy (1% of frames slower than) | Speed per copy (game and VPMU 1.00 unless shown) | CPU avg / max | GPU avg / max |
|:--|:--|:--|:--|:--|
| 1 | 60.0 (50.0) | 1.00 | 22% / 39% | 21% / 36% |
| 2 | 60.0, 60.0 (48.5-50.0) | 1.00, 1.00 | 42% / 67% | 29% / 38% |
| 3 | 60.0, 60.0, 60.0 (44.0-45.3) | 1.00 x3 | 69% / 85% | 46% / 58% |
| 4 | 59.6-59.7 (37.7-38.5) | game 1.00, VPMU 0.78-0.82 | 84% / 99% | 53% / 64% |

So the cabinet has **3 slots**: 3 copies hold 60 fps and real time. At 4 the frame rate still holds, but VPMU's CPU emulation
falls behind (0.80) while VPX's own game clock stays at 1.00: the ROM fires its coils late against the ball, so shot
timing stops being repeatable (lesson 20). With SERVER's 2 that makes 5
copies per play test. Re-measure after a VPX, VPMU or table change that adds load; the receipts are in
`build\r76\cab-measure-n<N>\` and (before the move) `Z:\Dumps\builder-tests\elvira-r76-cab-measure-n<N>-*`.

## Scripts

| Script | Does |
|:--|:--|
| `scripts/stern_sources.py` | A title's manuals, code cards and game-page photos at Stern, with bytes and pixel sizes; downloads nothing |
| `scripts/Get-DeviceList.ps1` | VPMU's device list of a set (every switch, coil, motor, lamp) and its cabinet numbers, offline |
| `scripts/Start-Title.ps1` | From a manual and a ROM set to a first build that has been played on SERVER, every step timed, with a report (`references/new-title-runbook.md`) |
| `scripts/manual_index.py` | A manual's figures by name with page and frame, its parts pages, and all its numbers checked against the device list; exit 1 on a difference. `--write-devices`: a device list out of the manual's own tables, when there is no ROM set. `--page switches=7`: a figure it didn't find |
| `scripts/new_title.py` | `new`: a spec skeleton with every number from the device list; `left`: the devices without a place, per milestone |
| `scripts/read_figures.py` | Part places from the manual's figures, drawings and pictures alike: switches, inserts, posts, bands, flippers, slings, walls, drains, spinners, holes with their coil, drop targets, gates, up-posts, ramp entries, each with a confidence and how it was found (`references/figures.md`). Uses `figure_lines.py` (the drawing's lines as shapes), `figure_trace.py` (the same out of a picture), `figure_labels.py` (the numbers), `figure_align.py` (pages lined up), `figure_parts.py` (what a shape can be), `figure_solid.py` (walls: where a ball can't go), `figure_floor.py` (what of them is only a drawn line), `figure_devices.py` (spinners, holes, drop targets, gates, posts, ramp entries; it also reads the list on "Playfield Assemblies, Top"). Also writes `pf_rubbers.png`, `pf_lights.png` and `pf_drivers.png`, lined up at 1 px per unit, beside the index |
| `scripts/draft_spec.py` | The first draft of a spec from those places, its lights file, and `look.html` with a picture of everything to look at |
| `scripts/check_floor.py` | Where a ball can go on a spec, without a build: parts it never gets to or can't touch, outlanes and return lanes closed from above, lanes with one end, places where it rests; exit 1 when a milestone 1 part is cut off or a ball rests. `--mend`: opens a draft's read walls |
| `scripts/check_figures.py` | How well the reading did against a finished spec: hit rate and distance per kind, walls by what a ball touches |
| `scripts/New-TestRom.ps1` | A title's own ROM folder for tests, with Stern's Guided Setup done, and a picture to check that |
| `scripts/Build-Table.ps1` | The whole offline build for one revision, with receipts |
| `scripts/gen_table.py` | spec.json -> VPZ folder pack (parts cloned from `src/assets/exampleTable.vpz`), script from `templates/` |
| `scripts/table_places.py` | Where a title has its flippers, shooter lane, outlanes, drains and display, worked out from the spec: fills the `%NAMES%` in `templates/autotest*.vbs`; the reports use the same places |
| `scripts/gen_sounds.py` | The mechanical sounds (spec `table.sounds` -> `titles/<id>/sounds.json` -> a set in `sound-sets/`): files, collections, one call per coil and flipper sub. `--coverage <title folder>` lists every part with its sound and what has none; `--patch` puts them into a copy of a built pack. Parts that move: name them under "moves" in `sounds.json` (`motor`, `motor_small`, `clunk`); what drives each one and where it is, the script looks up |
| `scripts/make_motor_sounds.py` | Makes the motors' hum (start, run, stop) and the clunk of a coil's lid by calculation into `sound-sets/made/`: our own work, no recording, so any title may use and share them. `sound-sets/made.json` adds them to every set that has none. Run it again after changing a voice; `--check` compares |
| `scripts/replay_sounds.py` | The sound script without VPX (cscript): `--check <pack>` runs fixed cases and times a tick; `--replay` plays a suite log's ball path and writes a WAV to listen to. Run `--check` after any change to `templates/spike2-sounds.vbs` or a set |
| `../vpx-table-author/shared/scripts/Invoke-Vpx.ps1` | (shared with the editor) One VPX command line (Convert / Audit / ExtractVBS / Play) with timeout, kill, stuck-dialog dump and log scan; `-PrefPath` gives a run its own log |
| `../vpx-table-author/shared/scripts/Test-VbsSyntax.ps1` | (shared) cscript compile check without running + top-level name clashes with core.vbs / controller.vbs / spike2.vbs + script-level names that hide a VBScript built-in |
| `scripts/overlay_spec.py` | Draw the spec over the playfield figure (review gate) |
| `scripts/Collider-Picture.ps1` (+ `collider_picture.py`) | The collision picture of a build: every collider VPX has, in red, over the manual's drawing, whole table or close-ups (step 4) |
| `scripts/looks_build.py` | **The way into the build for everything that is only looks.** The title's looks file (`table.looks_file`, e.g. `looks-ehoh.json`) lists what to add (plates, ramps, toys, figures, hardware), what a motor, coil, spinner or lamp moves or lights, which old blocks are hidden, raised or drawn as thin steel. None of it can touch a ball, and none is in the geometry checks |
| `scripts/check_play_same.py` | After every looks step: makes the table again without its looks and compares part by part, the script and the player's view. The backbox speaker lights in the script are set aside only when they are word for word what `backglass.py` writes. Exit 1 when play or the view would change. Offline, 20 s |
| `scripts/Looks-Step.ps1` | **One looks step in one command**: build, the three offline checks (play the same, inserts, known faults), a still with all lamps in the player's view, and how much it changed against an earlier step; one line per check. `references/looks-runbook.md` says when |
| `scripts/pose_stills.py` (+ `Grab-Windows.ps1`) | Does every moving part move the right way: stills with motors and coils held in place, or a real game with the way of a part written down (`trace`). `bot` plays toward one mode with real balls (Elvira: House Party, Attic Attack); `AT_GRAB` takes pictures of the cabinet copy's windows, named by the clock of its log |
| `scripts/looks_lint.py` | The looks faults we have had, found in a build without VPX: blank prints, missing files, zero normals, wires for light beams, steel over prints, clear parts that hide lamps (exit 1), and things to look at (mirror metal, template white, parts drawn again every frame) |
| `scripts/player_picture.py` | A build as the player sees it, drawn offline with its pictures. `--box` one spot, `--lit` the lamp faces, `--turn` moving parts |
| `scripts/looks_camera.py` | One photo's camera from the inserts, whose places the manual draws: turn, distance and lens, with the error per insert. `--write` puts it into the looks file |
| `scripts/playfield_image.py` (+ `continue_art.py`) | The playfield image from a photo laid flat: raised parts cut out by part, filled from a second photo, from the art beside them, or from "ground", the print's real layout drawn by outline and colour. Kept in the work folder until something it is made of changes |
| `scripts/ready.py` | **Ready-made files never change under a build.** Every set of files our scripts make (toys, hardware, pictures, photo views, backglass) lies in a folder named by a hash of its inputs; a build finds the folder of its own numbers or makes it. `keep`: a file made by hand gets its content into its name. `list`: the sets on disk and the builds that used them. Rule 4 in `references/looks-runbook.md` |
| `scripts/floor_views.py` | **The real print under and behind the parts, from all photos.** Draws a finished build's own parts from each photo's camera: free, behind clear plastic, hidden. `--register` lays a photo on the first one (0.1 to 0.5 units off); playfield_image.py ("views") takes the print from there, with the plastic's tint measured and taken out. `--share`: how much of the playfield the player sees is real photo |
| `scripts/check_looks.py` | The built playfield image against the drawing: every insert's place, the known points, every insert light's image. Exit 1 above the limit |
| `scripts/photo_cam.py` | Where the camera stood: several photos solved together with the points they share (plan from the manual's figure, heights free). Gives heights too. Data: the title's `looks-*.json` |
| `scripts/wire_look.py` | **Wire ramps** from the spec's own ramps (`ramp_type` 1 to 5): rails where a ball rolls on them, cross wires, uprights on what stands below, end ring; one still mesh for all of them, collision untouched. `--check`, `--side <png>` without VPX. `references/spec-format.md`, "A wire ramp" |
| `scripts/plates.py` | Toys made of flat printed faces: sizes in `looks-*.json` -> one `.glb` per moving part + a texture atlas cut from the photos; picture beside the photo from the same camera, corner errors, faces too close to a ball path. Results stay outside the repo |
| `scripts/find_corners.py` | Proposes a toy's corners and edges out of two or more photos with known cameras: numbered points on the photos for a yes or no, each with its error. `near`: a rough place in one photo -> the exact corner in all of them. `take` writes them into the title's `looks-*.json`. How to use it and how good it is: `references/looks-runbook.md`, section 3 |
| `scripts/toy_cam.py` | Cameras for **figures** (gargoyle, skull; method and traps in `references/toys-3d.md`): as `photo_cam.py`, plus one figure that stands in several copies, solved as one shape, so every photo of every copy counts |
| `scripts/toy_mesh.py` | A figure's shape from measured numbers: rounded bodies, limbs, cuts, sheets -> closed mesh, fewer triangles, texture layout with computed colours (no photo in it), and the `.glb` VPX reads; `toy_mesh.py <file.glb>` checks one |
| `scripts/toy_render.py` | The figure from the photo's own camera beside the photo, with both outlines and their distance in VPX units; seconds per picture, no graphics card |
| `scripts/toy_blender.py` | The last steps in Blender (headless): fewer triangles with more kept where it counts, soft-light pictures of the finished `.glb` |
| `scripts/place_models.py` | `titles/<set>/looks-models.json` -> mesh, image, material and one part per toy, never colliding (`looks_build.py` calls it, `"by": "models"`); `script_lines()` gives the VBScript for a toy that swings and slides with a motor (`hinge`). Meshes and images stay on SERVER |
| `scripts/blender_preview.py` | Lit picture of a finished toy from any side, moving parts turned as asked (Blender, headless): shows what the photo cameras cannot |
| `scripts/rectify_photo.py` | Map an overhead playfield photo onto VPX units (homography from point pairs) and blend it with the figure |
| `scripts/render_figure.py` | Render a manual figure at 1 px per VPX unit, plus a gridded copy for reading positions |
| `scripts/Play-Test.ps1` | The play test: `-Copies N` placed automatically (the first free slot on either machine), or `-Runs` SERVER copies plus `-CabinetRuns N` on the cabinet, screenshots (SERVER), load, frame rate (cabinet), real-time ratio, then `plot_tracks.py`. **`-Scenario '<name>: x,y vx,vy ...'`** runs only the situations you name, with no rebuild, and prints each path (step 5). `-Real`: a load check of the finished table itself, without the harness |
| `scripts/Show-Slots.ps1` | What every test slot on both machines is doing now, who waits in line, who has asked for the cabinet alone; read-only, `-Watch 30` refreshes |
| `scripts/Measure-Speed.ps1` (+ `speed_report.py`) | **Speed of a build on the cabinet at Gary's real settings, 4K** (looks steps, `titles/<set>/looks-speed.md`): graphics ms per frame, frame rate and late frames in attract mode, with all lamps lit and in a game. Copies only, all three cabinet slots held, his files hashed before and after; `-Set 'Player\|DynamicAO = 0'` tries one setting. Use it instead of `pm-audit.ps1`, which edits the live `.ini` and leaves the LCD's share out |
| `scripts/speed_pack.py` (+ `Measure-Speed.ps1 -Plan`, `speed_report.py --phases`) | **What each part of the picture costs:** a test copy of a build that lights all lamps, rolls one ball and switches one effect or group of parts off at a time. `-Plan` runs any test copies, with settings in the copy's own `.ini`, at most 5 min in one go; `-WaitMinutes` asks for the cabinet as an install does. Means hold to 0.02 ms |
| `scripts/still_diff.py` | What an effect does to the picture: stills with and without it (`-Plan`, `"still": true`), as Delta E |
| `scripts/apply_light.py` | The light plan (`looks-light.json`): `gen_table.py` puts it into the finished pack when the looks file names it (`"light"`). As a program: into a copy of a pack, to try other values |
| `scripts/insert_print.py` | Keeps the dark print on lit inserts dark, for 0 draw calls: the insert lights are drawn after GI, and the print gets more ink in the playfield picture. `looks_build.py` does it when the looks file has `"insert_print": {}`. As a program: what counts as print on each insert, and with `--still` how much brighter the ground is than the print, beside the photo |
| `scripts/light_model.py` | What VPX's light makes of the playfield art, calculated from its shaders without a run: lamps off, GI on, lit inserts, evenness, covered area; for a pack as it is and with `titles/<set>/looks-light.json` |
| `scripts/check_light.py` | The light test: reads `Play-Test -LampShow` stills (dark, GI, inserts, all), finds the playfield in them by itself and checks brightness, evenness, colours and inserts against `looks-light.json`; exit 1 on a miss. Judge the inserts on stills from the player's own view (`Measure-Speed.ps1 -Plan`, `"still": true`): another camera has other parts in front of them. Lit against unlit has two limits: the middle of all inserts, and a floor for each |
| `scripts/Suite-Test.ps1` | **The pre-install suite** (before every install): shot-map window search + repeats, drop sweep, over every free slot (`Play-Test.ps1 -Copies N -Machine auto -Suite`); writes `build\<Rev>\<Tag>\suite\report.md`; exit 1 on any failure |
| `scripts/Proof-Test.ps1` | **The runs after the suite**, side by side on the same build (`titles/<id>/proofs.json`): skill shots and flashes, locks with a second ball, tap pass and catch, VPW off; then writes the suite's report again, so its "Ready for" table counts them. 12 min on r206m72 (3 cabinet slots, 2 on a busy SERVER) |
| `scripts/aim_scan.py` | **Every shot's aim before the suite**: `--plan` prints the flipper items to run, then it reads those runs and gives the stretch of % that works for each shot, its middle, and what lies just outside; `--json` writes `aims-next.json` |
| `scripts/suite_aims.py` | **New aims after a flipper change**: from a suite's own tries it finds the % down the bat that makes each shot best and writes it into `suite.shots` (`--write`); `--start <json>` sets where the search begins. A fixed shot with `at_like` follows the shot it names. Changes the spec's hash: never between the tested build and its install |
| `scripts/Test-SuiteGate.ps1` | The install's suite check alone: the newest suite report with the build's spec and generator hashes, PASS or its known-bad list (`Install-Cabinet.ps1` runs it first; stops with no report, and for a table without a shot list also when its basic check failed) |
| `scripts/Test-SamePlay.ps1` (+ `check_play_same.py`, `same_play.py`) | **The short proof for a build that should only look different**: same colliders and script as the tested build (offline), then the same placed balls on both, side by side |
| `scripts/suite_report.py` | The suite's report and images from its logs (shot windows, n/N made, ends, drop failures); `report.json` carries the build's hashes for the install gate |
| `scripts/Review-RunLogs.ps1` | Every run log of a test (`at.log` / `pref\vpinball.log` + `dialogs.log`), grouped: one row per distinct problem with count, first time, class, runs; exit 1 on script errors or dialogs; small allowlist with reasons. Play-Test and Build-Table's load check call it |
| `scripts/Get-GameSpeed.ps1` | Game speed of one copy from its log: `AT` game seconds per wall-clock second, per minute |
| `scripts/Cabinet-PlayTest.ps1` | Cabinet copies for Play-Test (dot-sourced): slot and shared lock, new test folder, NVRAM backup and hash check, `/it` launch with a self-closing launcher, stop at once if Gary starts a table, PresentMon frame rate, junction cleanup |
| `scripts/plot_tracks.py` | Draw an AUTOTEST run's ball paths (shots, flipper shots) over the playfield photo and list each path's switches |
| `scripts/physics_report.py` | The physics tests' report (`Build-Table -Physics`): VPW on vs off per test, the bounce checks against VPX's formula and VPW's rubber curve, exit 1 on a failed check |
| `scripts/repeat_report.py` | How well one flipper shot repeats (`phys:repeat` items): spread per start and setting, how many different end points, where the paths part, and scans along the bat |
| `scripts/check_lamps.py` | Lamp check (Play-Test runs it): every light part lit by the ROM at least once (the harness's lamp watch logs each), at its lights-file place, with its colours (from the round-trip pack; what they must be comes from `apply_light.py` itself: the lights file's colours put through the light plan). Writes `build\<Rev>\<Tag>\lamps.txt` |
| `scripts/lamp_colors.py` | Close-up sheets of every lamp on the rectified photo, to read insert colours by eye (`color` = ring, `color2` = centre: one lamp can show two colours), and a swatch to review what the lights file holds |
| `scripts/video_ball.js` | Follow the real ball in a YouTube video, in the page: finds mode intros, draws time-slice and path pictures, measures the bats. **When sources disagree about a path** (`how-pinball-plays.md`, "Settle it on video"); one job at a time |
| `scripts/video_to_vpx.py` | Ball positions and flipper bats read off a video -> VPX units, speed, heading, bat angles, from 8 or more lamps |
| `scripts/find_circles.py` | Find circles (posts, rings, inserts) in a vector playfield figure page; writes a JSON list |
| `scripts/unfold_part.py` | Exact outlines of flat parts from an exploded view in the manual, laid flat; also from views that are not isometric (the holes' ellipses give the true shape). Needs `iso_face.py` and `trace_outline.py` |
| `scripts/tint_art.py` | One piece of artwork from two photos: fine lines from a sharp photo of another edition, colours from a small one of the right edition. The result stays outside the repo |
| `scripts/paint_wall.py` | Paints a brick wall with brush lettering, or prism film, for a side no usable photo shows. Tones, brick size and letter places are numbers in the looks JSON ("painted"), read off a reference; no pixel of it gets in |
| `scripts/backglass.py` | A `.directb2s` for B2S Server from a translite picture, with the backbox speaker LEDs as coloured spots, and the VBScript that feeds them from core.vbs' lamp levels. `preview` and `rate` play a ROM recording through it; `check` reads the file back. The result stays outside the repo (artwork) |
| `scripts/b2s_check.py` | Shows that `.directb2s` in a copy of the cabinet's own B2S program on SERVER, no table and no cabinet needed: every lamp picture compared with the file, ROM recordings at real speed with the processor share. Run it before a backglass goes to the cabinet |
| `scripts/backglass_speed.py` | What the backglass and its lights cost: a test copy that shows no backglass, still picture, lights and a second kind of lights in turn on one still scene, for `Measure-Speed.ps1 -Plan`, and the report with how sure each difference is |
| `scripts/flip_contact.py` | Where the ball met the bat in each flipper shot of a run (% from pivot to tip) and what it then hit: the numbers for Gary's shot sheets |
| `scripts/register_figure.py` | Align a raster manual figure (e.g. the rubber-location page) onto the reference figure: scale and offset from edge cross-correlation |
| `scripts/trace_outline.py` | A plate's exact outline from a manual figure: rough waypoints in, the drawn vector lines between them out, in VPX units |
| `scripts/plastics_image.py` | The plastics and the apron as table-wide images: `titles/<id>/looks-plastics.json` (outlines, heights, photo cameras) + the photos -> one sheet per level with each plate's print corrected for its height, and `plates.json` with the walls. `--check` = plates against the photos, lamps under plates, walls that stick through; `--compare` = pictures beside the photos (they show the photos: never in git) |
| `scripts/pack_view.py` | Any pack drawn from a photo's camera, beside the photo, without running VPX: the shapes VPX itself makes for every part plus the pack's .glb files. `--count` = draw calls and triangles, once or every frame |
| `scripts/hardware_look.py` (+ `hardware_mesh.py`, which Blender runs) | The small hardware (flippers, bumpers, slings, targets, posts, rubbers, steel guides, screws, domes): `titles/<id>/looks-hardware*.json` -> materials and images for VPX's own parts first, a small mesh only where they look wrong; sizes come from the spec, so guides and posts stand exactly where the ball hits (a build makes them anew by itself when the spec changed); `build`, `put` (into a test copy of a pack), `compare`; `script()` lets bumper rings and sling rubbers follow play |
| `scripts/Show-TestCaption.ps1` | The caption window Play-Test puts under each running copy: the current test item as a plain sentence (from `test-items.json`, which the build writes beside the pack), item number, time run and left, and any TRAPPED / NOT BACK / STALL as it happens |
| `scripts/Install-Cabinet.ps1` | Install a tested build on the cabinet in one go: waits for the cabinet lock (DCOM VPX check, `-WaitMinutes`), copy without overwriting + SHA-256, launcher, TEST-GUIDE row, load check with NVRAM backup and restore, setup-log entry. Every check fails loudly (lesson 40); `-SkipLoadCheck` while Gary is at the cabinet |
| `scripts/Check-Screens.ps1` (+ `Check-Screens-Cabinet.ps1`, `check_screens.py`) | **The last check after an install:** the installed table on the cabinet's real screens, played by real key presses (coins, Start, shooter), silent and without DOF. Pictures in attract mode, after Start and with a ball in play; exit 1 when another window lies on a screen, the LCD, speaker lights or playfield stand still, the ROM fires no new coil, the log has a script error, something stays after closing, or a file of Gary's is not as before (NVRAM put back by hash). `-DryRun`, `-Judge <folder>`. Closes at once when Gary starts a table |
| `scripts/parts_coverage.py` | Every ROM switch, coil and motor (device CSV) and every manual assembly (`titles/<id>/assemblies.json`) against the spec parts: covered, missing, unsure; writes `titles/<id>/parts-coverage.md` |
| `scripts/check_wall_steps.py` | Corners of one wall that stand slightly past the wall they join, where a ball rolls: each throws the ball off its line (lesson 91). With `at.log` files it counts the real balls turned at each place. Run it after changing walls |
| `scripts/check_gaps.py` | The openings between the parts, against the same openings on the manual's figures (lesson 107): ways through that the machine doesn't have, openings narrower than drawn, with a picture of each. With `at.log` files it counts the balls that went through. Needs `read_figures.py`'s `places.json`. Run it after placing or moving walls, posts or guides |
| `scripts/spec_fmt.py` | Write a spec in its house format (one part or shot per line), so a scripted edit is a small diff; use `dump_spec()` from edit scripts |
| `scripts/Save-ProcessWindows.ps1` | PNG of each window of a process, by handle (SERVER tests) |
| `scripts/table_view.py` (+ `table_view_blender.py`) | **The whole table as the player will see it**, beside the real machine's photo, before VPX runs: every looks part there is, brightness per part against the photo, what hides the ball on its real ways, hidden lamps, other view values to choose from. `--try` draws a proposal first. Data: `titles/<set>/looks-review.json` |
| `scripts/legacy_view.py` | What the player sees in VPX's Legacy view, without starting VPX: where a point lands on the screen, or a picture with the spec's blocks and the `.glb` parts. Before drawing detail: which part of a panel or toy is on the screen at all |
| `scripts/iso_face.py` | True outline, holes and lines of a flat part out of an isometric drawing in the manual, with a known part (a washer) as the scale |
| `scripts/flat_art.py` | The print of a flat face (back panel, cabinet side) put together from several photos: slides them onto each other, matches colours to a coarse colour chart, plain drawing where no photo looks, lit copies for lamps behind it. Its pictures feed `plates.py` |

| Template | Is |
|:--|:--|
| `templates/spike2-native.vbs` | Native VPMU start (VPMU README "Making a table"), keys, Table1_Init |
| `templates/autotest.vbs` | The test harness block (`--autotest` only): coin/START, switch sweep, shots, flipper shots (cradle, drop, refire after 40-420 ms), 20 ms ball paths, STALL, TRAPPED and NOT BACK checks, the suite's window search and drop sweep, `-Scenario` items |
| `templates/autotest-basic.vbs` | The basic check, in test builds of a table without a shot list: trough, plunger, flippers, drains, next ball, ball count (install gate) |
| `templates/vpw-physics.vbs` | VPW's flipper and dampener code, added when the spec has `"physics": "vpw"` (see "VPW physics") |
| `templates/spike2-sounds.vbs` | The sound script, added when the spec has `table.sounds`. Reads only; walls have no hit event on purpose (its header says why) |
| `templates/spike2-table.ini`, `spike2-lcd.nix` | Per-table ini (ScoreView, Nixie, Direct3D 12) and the LCD layout, at the size in `table.display` (1360 x 768 when absent) |

## References

| File | Read when |
|:--|:--|
| `references/next-titles.md` | Choosing a title: Gary picks from the list. Where it is, how it was checked, how to make it again, what our tools can't build yet |
| `references/new-title-runbook.md` | **Starting a title**: from its manual to a first milestone that plays, in one command; the checks, their limits, and what to do by hand after it |
| `references/assets.md` | Starting a title: every asset, its source, how to get it, where it goes, the one question |
| `references/looks-runbook.md` | **Starting the looks of a title (M7)**: what must be there, what to measure first, the steps with script, result and check, what runs at the same time, the traps, how long each step took |
| `references/toys-3d.md` | Making a 3D figure: what VPX takes, the way that worked, traps, which pictures show Elvira's gargoyles and skull, their measured sizes |
| `references/spec-format.md` | Writing a spec: what each part needs, the smallest table that plays, a third flipper, a magnet, what the tests work out from the spec |
| `references/flippers.md` | **Before a new title's flippers and plunger, and before any change to them**: which values are the same on every Stern, what to measure, with which short runs, and how to find the aims again |
| `references/how-pinball-plays.md` | **A ball does something wrong** (symptom table at the top), or before building or testing an element: what a real orbit, ramp, gate, pop, scoop does, real speeds and sizes in VPX units, a test per element, how to find the cause |
| `references/sources.md` | The numbered sources behind `how-pinball-plays.md`, and what each one gave |
| `references/sound-sources.md` | Before taking any sound file: where sounds come from, what each licence allows, and which set comes next |
| `titles/<set>/rules.md` | Before writing or judging any shot test of that title: expected switch order, returns, qualifiers, open disagreements |
| `references/story-deck.md` | Gary asks for the slides / presentation / "what have you done": a picture-led deck of the work so far, with how each thing was worked out, republished to the same artifact |
| `references/retro.md` | After each milestone (add a section); before a new title (the open fixes) |
| `../vpx-table-author/shared/references/craft.md` | (shared) Before physics (M6), looks (M7), ramps, inserts, targets: VPW standards, nFozzy/Roth/Fleep, materials, lighting, images, cited |
| `../vpx-table-author/shared/references/` | (shared) `pack-format.md`, `testing.md`, `gary-touchpoints.md`, `assets.md`; `scripts/Cabinet-Lock.ps1` for cabinet hand-off, `scripts/Test-Slots.ps1` for the test slots, tickets and the play tests' shared lock |
| `references/lessons.md` | Before changing the generator or debugging a build: every trap hit so far, with the fix |
| `titles/ehoh/README.md` | Working on Elvira: sources, results per build, what later proved wrong |
| `titles/munsters/README.md` | An example of a prepared title: downloads, numbers, coverage map, what is missing. Not chosen (Gary, 2026-12-22) |
| `../vpx-table-author/planning/` | The original research, plan and critique (builder-plan, critic, research-*) |
| `../spike-tables/` | Cards, ROM sets, cabinet plumbing, launchers, TEST-GUIDE |

## Milestones (from builder-plan, retargeted to Elvira; renumbered 2026-12-20: there was no M7)

| # | Milestone | State |
|:--|:--|:--|
| M1 | Flat table: flippers, slings, pops, lanes, trough, shooter, auto plunger | Done; Gary played it on the cabinet 2026-12-20 |
| M2 | Every playfield switch at its figure position; every insert as a light at its Light Reference number | Done on SERVER (r9/r10): 30 switches, 156 lights. On the cabinet as TEST-GUIDE #38; Gary played it 2026-12-20 ("seemed fine") |
| M3 | Flat geometry traced from the figure: orbits, lanes, guides | Done: M3.1 (r31) on the cabinet as #40; Gary played it 2026-12-20, "all looked good", after the shot sheet from position-fired flipper tests (r32) |
| M3.2 | Everything else at playfield level: every post and rubber (manual's rubber-location page), top-lane guides and lane dividers, wire rails and ball guides (top/bottom assembly pages), checked on the rectified photo (Gary 2026-12-20) | Elvira: done (r33), shipped inside M4.1 |
| M4 | Ramps, one at a time: **left ramp** (with its plastic return to the left inlane), **right ramp**, **house ramp**; placed-ball and flipper-shot tests before Gary | Elvira: done (r44 79/81; left, right, house ramps; cabinet #42); house lift, lock and diverter are M5 |
| M5 | Mechs: every coil- or motor-driven toy (crypt door, scoop and VUK; house diverter, house ramp lift, turret; trunk lock; garage up-down post; drop target; VUKs) | Elvira: M5.2 (garage lock, drop target, gargoyle targets, crypt opto; r51 86/90; cabinet #43), then the rest as the "M6" build (r59 46/49; cabinet #44): crypt door, crypt/trunk/house/cellar locks, stairs lift, manual plunger, every one driven by the ROM. Generator: `droptarget` parts; spec `mechs` (coil posts, drop resets and trips), `locks`, `motors` (Controller.GetMech), held coils (`SolOnAboveZero`), `plunger` parts and `plunge_tests`. Control gate (coil 19) and back door (47) came in M6.1. Open: see `titles/ehoh/README.md` |
| M6 | Physics: VPW standards (nFozzy flippers, rubber dampening, materials; craft.md), real bat size; Gary's feel verdicts | Elvira: started with build M6.8 (VPW walls and flippers, F12 switch to compare). **Build names run ahead of milestones here:** builds "Claude M6" to "M6.7" were the rest of M5 (mechs) plus geometry fixes; from M6.8 the build and milestone numbers agree again. M6.8: cabinet #49. M6.9: both orbits, garage and plunges (r125m69, 15 of 19 suite shots; #50). M6.10: raised flippers at the real angle (72), ramps and house stairs at measured heights (r155m610, 14 of 17 required shots; #51, 2026-12-22). M6.11: balls out of the pops reach the right flipper, locks count a resting ball once (r170m611, 15 of 17 required shots; #52, 2026-12-22). M7.1: both ramp returns and the left chute as measured. **M7.2: softer flippers at 73, closed outlanes, both end rings as drawn (r206m72, 16 of 16 required shots, all 19 pass; #54, 2026-12-22).** Gary: "Flippers feel good", "Outlanes feel fine". **M7.3: slingshots as thick as drawn (r216m73, 15 of 16 required shots, 18 of all 19; #55, 2026-12-22).** Open: the right bank's middle target, the shorter tap pass, and his verdict on M7.3. Results per shot: `titles/ehoh/README.md` |
| M7 | **Looks (required: Gary wants it as real and exact as possible)**: real playfield art, plastics, decals, toys (house, skull, For Sale sign), lighting, mechanical sounds | Elvira: lamps placed and coloured since M6.9 (#50); sounds from M6.11 on; **M7.1 (r194m71, 16 of 17 required shots; #53, 2026-12-22) has the art, plastics, ramps, house, crypt, trunk, signs, back panel, toys, small hardware and a backglass.** M7.2 (r206m72; #54, 2026-12-22): inserts keep their letters, real print and ramp steel from the photos, motor sounds, moving backglass lights. **M7.3 (r216m73; #55, 2026-12-22): lit inserts stand out (3.7 times an unlit one), the turret has the right picture at every stop, the third review's points done.** Plan: `titles/ehoh/m7-looks-plan.md`. Open: Gary's verdict, his choice of view, better sounds |
| M8 | Generalise: a second title reaches M1 from a new spec | **Gary picks the title from the list** (`references/next-titles.md`); none named yet (2026-12-22). The Munsters Pro was prepared and is not chosen (`titles/munsters/README.md`, an example now). **The way there was tried on Elvira as if she were new (2026-12-22): one command, no hand fix, a played build of M2's size in 23 min (`references/new-title-runbook.md`).** Since then the draft also has the spinners, holes, drop targets and gates that the figures show. The generator, the tests and the install gate no longer assume Elvira (one run with Munsters' real ROM on borrowed geometry: basic check 10 of 10) |

**Coverage rule:** before a title starts, map every page of the manual's parts section (every location drawing and every
playfield assembly; `manual_index.py` lists them) to a milestone, in ``titles/<set>/README.md``. Nothing on the real machine may be left without one
(2026-12-20: posts and rubbers and the right ramp had none until Gary noticed).
