---
name: vpx-table-editor
description: Change an existing Visual Pinball X table, as close to one shot as possible - add or move a part (spinner, target, trigger, wall, ramp), rewire a switch to the real game code, fix a toy that never scores, stop leftover script that makes lights flash or costs frames - on an EDIT copy, never the original. Gathers the sources itself (manual, switch lists, a reference table), edits the unpacked .vpx from a recipe, rebuilds, proves each edit with a self-playing test of the real ROM on SERVER, and only then uses the cabinet for one load check and Gary's play. Use when Gary says a table is missing a part, a shot scores the wrong thing, a mode can't progress, inserts flash, a table runs under 144 fps, "add a spinner here", "wire this to switch N", or asks Claude to edit/fix/author an existing .vpx. Also tunes the feel of a table Claude built: "flippers softer", "slings weaker", "table faster", "brighter". Not for a table from scratch (vpx-table-builder) or adding downloaded tables to the cabinet (spike-tables).
---

# vpx-table-editor

Gary's goal (2026-12-20): one shot is the ideal, not the expectation. Planned checkpoints where his eye adds real
confidence are welcome (below); questions a tool can answer are not. Batch what you ask. First run: Godzilla LE 2.6, 70th B&W and NBC Pro
(`references/godzilla.md`): all fixed, passed by Gary, swapped in. NBC's first version
was live for two days with a script error on every tick (repaired 2026-12-22): it is why the 0-errors gate below exists.

Shared with vpx-table-builder (read `../vpx-table-author/README.md`): `Invoke-Vpx.ps1`, `Test-VbsSyntax.ps1`,
`Cabinet-Lock.ps1`, `Get-ProcessWindows.ps1`, and `references/` `pack-format.md`, `vpx-source-map.md`, `testing.md`, `assets.md`,
`gary-touchpoints.md` in `../vpx-table-author/shared/`. This skill's own trap list: `references/lessons.md`. The
builder's, `../vpx-table-builder/references/lessons.md`, is longer and mostly applies here too. Read at least: 3-5 (test ini,
trigger outlines), 7 and 52 (script names that clash), 11 (light outlines), 15 and 32-33 (placing a ball), 36 (held coils),
40 (safety checks that can't run), 58 (read the logs), 60 (light colours), 65 (test one situation), 69 and 81 (placed ball vs real shot).

**Gary wants a table Claude built to feel, sound or shine differently** ("flippers softer", "pops stronger", "table faster")? Read
`references/tune-builder-table.md` instead of the workflow below: his words, the value behind them, its range, what else it changes, the proof, and what he
can do himself in F12. One recipe and `scripts/Tune-Table.ps1` make the copy; no new build. The hard rules below hold there too.

## Hard rules

- **Never touch the original** until Gary says swap. Work output is `<Table> EDIT.vpx/.vbs/.ini/.nix/.directb2s`.
  Never point VPX at the live Tables folder (`Invoke-Vpx.ps1` refuses cabinet paths; a sidecar beside a converted table
  gets rewritten).
- **A table our builder made has a source.** A change he likes also goes into `../vpx-table-builder/titles/<set>/spec.json`, or the next build loses it: tell the
  builder session, with his words. (On other tables the recipe is the source.)
- **Work on SERVER's disk** (`F:\Spike2\editor\<job>\`), copy to the cabinet once, SHA-256 every copy.
- **Every VPX command line through `Invoke-Vpx.ps1`** (timeout, prints a stuck modal dialog, kills). Call scripts with
  `&`, never `pwsh -File` with an array (it becomes one string and VPX shows a modal error).
- **Every SERVER run gets its own `-PrefPath` folder**: sessions share `%APPDATA%\VPinballX\10.9\vpinball.log` otherwise.
- **SERVER's test slots are shared by all sessions.** `Invoke-Vpx.ps1 -Command Play` doesn't queue: look at
  `../vpx-table-builder/scripts/Show-Slots.ps1` first and start only when a SERVER slot is free and nobody waits in line.
- **0 script errors, for every build, script-only ones too**: in the SERVER run, in the cabinet load check, and in the log
  after Gary's play. An fps run doesn't report errors, and Gary's "all fine" doesn't rule them out (lessons 20-21).
- **Cabinet**: Gary's OK (one ask per job, covering the load check and his play), then `Cabinet-Lock.ps1 -Acquire`;
  `-Assert` right before **every** launch; `-Release` after. Inform the main session (`server-vpxbh-main`).
  `smoke-tables.ps1` and `pm-audit.ps1` close every VPX on the cabinet when they end; in your own scripts close only the process you started.
- **NVRAM**: back up `Tables\pinmame\nvram\<rom>.nv` before automated cabinet runs, restore after; Gary's own play
  keeps its result (say a backup exists).
- **Plugin ports** (RemoteControl/Inspector) only in a separate test ini and only with Gary's OK (firewall off).
- **Never run vpmu-patcher over an edited table**: the recipe re-applies the fixes to a new original. After the swap the name
  no longer says EDIT: look for `EDIT <date>` in the `.vbs` and the recipe note in spike-tables' `inventory.md`.
- Stern's manuals, art and ROMs stay on SERVER; never in the repo. No push or PR without Gary's OK; say in the ask
  what is in it (files, and whether VPX code or a live table changes). Branch from and merge into: see
  `../vpx-table-author/README.md`, "Where to commit".

## Planned checkpoints with Gary

**Roles.** Claude is the author of the edit; Gary advises and reviews. He is a very skilled player (feel, shots, flow)
and a very skilled engineer and scientist, and his time is expensive. So:
- Ask him for real expertise only: how a shot or part should feel, whether a design matches the machine, a physics
  judgement, an engineering review of an approach. Never for something a tool can answer.
- Ask at the planned points below, batched, and specific: show the evidence (plot, numbers, the source) and ask a
  question he can answer in one pass ("spinner at the lane's foot, as on the real LE: go, or move it under the shield?"),
  not "does this look OK?".
- Take his advice, and push back with evidence when it conflicts with the sources or measurements: say what you found
  (manual page, VPMU switch counts, pm-audit numbers, the VPX source line), what it implies, and what you recommend.
  Don't silently defer, and don't silently override: he decides once both are on the table. Being able to argue a point
  well is part of authoring; learn the craft (`craft.md`) and the source (`vpx-source-map.md`) well enough to do it.
- The shared version of this, for both skills: "Who Gary is, and how to use him" in
  `../vpx-table-author/shared/references/gary-touchpoints.md` (written by vpx-table-builder).

Three checkpoints, each one `AskUserQuestion` set, each with what you will do if he doesn't answer soon (carry on with offline work,
never hold the cabinet while waiting):

| # | When | Only if | What he sees | Why it's worth his time |
|:--|:--|:--|:--|:--|
| C1 | After step 5 (recipe written), before building | The edit adds or moves geometry, or picks between designs (a new part, a moved part, a ramp, a mech); skip for pure rewiring, which the SERVER test proves | `plot_pack.py` of the area with the new/moved parts highlighted, plus one line per change: what, where, which switch, source | Placement and "is this what you meant" are judgement; a wrong guess costs a whole build-test-cabinet loop |
| C2 | Step 9 | Always | He plays it; one question per change + "close VPX?" | Feel and looks can't be measured |
| C3 | Step 10 | Always | One question for all EDIT copies: swap in, with your recommendation | Retiring his tables is his call |

Anything else he could be asked is in `../vpx-table-author/shared/references/gary-touchpoints.md` under "Never ask
Gary": answer it with a tool instead. If the request itself is ambiguous (two plausible readings), fold that into C1,
or ask at step 1 when there is no geometry to show.

## The workflow

Run it end to end, stopping only at the checkpoints above.

1. **Read the request into checkable claims.** For each complaint write: the part, the switch/coil it must fire
   (manual or VPMU device list, never a patcher map), and how a test will show it ("37 more than once per pass",
   "62 on a ramp shot, not an orbit shot", "51 then coil 16", "144 fps"). Batch anything only Gary can answer
   (a licence, a login) into ONE question now and carry on; a design choice waits for C1, where he can see it.
2. **Gather sources yourself** (`assets.md`): switch/driver/lamp tables, the manual's figures and mech drawings for
   any part you build (shield bank, captive ball, VUK...), the rules README in the ROM zip, and every other table of
   the same game on the cabinet as a wiring reference.
3. **Copy and unpack** (every unpack into a new, empty folder: leftover part files load too): all siblings to `src\`
   (SHA-256), the `.vpx` again as `work\orig.vpx` (no sidecar can match),
   `& Invoke-Vpx.ps1 -Command Convert -Source orig.vpx -Dest packA`, round trip to `packB` and diff (only save fields).
   Diff `packA\script.vbs` against the sidecar: the sidecar is what runs.
4. **Diagnose from the pack and the script, not from memory.** `plot_pack.py` the area (invisible parts included),
   `lane_width.py` for gaps, read neighbour parts' JSON, grep the script for every sender of the switch in question.
   For flashing lights or lost frames on a converted table, see "Converted tables carry their own game" below.
5. **Write the recipe** (`references/recipes/<table>.json`, one entry per change, each with a `why`): clone a working
   part of the same table (keeps its look), set position/rotation/size; script edits as exact finds with counts.
   A cloned trigger or light keeps its old drag-point outline: rebuild the outline around the new spot (builder lessons 5, 11).
   For script edits: wrap a light's `.Color`/`.ColorFull` in `CLng()` before comparing or calculating, and check what runs after a call you add to
   an old timer.
   **Checkpoint C1** if the recipe adds or moves geometry: show the plot and the change list, then continue offline while waiting.
6. **Apply and rebuild**: `apply_recipe.py --dry-run`, then for real; `packEdit -> edited.vpx -> packCheck`, diff
   (every written key survives); `Test-VbsSyntax.ps1` on `EDIT.vbs`; plot `packCheck`.
   Script-only recipes skip the pack: the EDIT `.vpx` is a byte copy. They do **not** skip steps 7-8.
7. **Prove it on SERVER** (`testing.md` section 2): `references/recipes/<table>.tests.json` with one placement per
   change (ball position, height on its surface, velocity) and the handlers to trace; `make_edit_autotest.py` makes
   the AUTOTEST copy; run with its own `-PrefPath`; check VPMU's counts and `script errors: 0` with
   `Read-VpmuSwitches.ps1 -Log`. Iterate steps 4-7 until every claim from step 1 holds. A placed ball proves the wiring, not
   that the shot can be made (lesson 27). For frame time, measure before and after (`pm-audit.ps1` needs the
   cabinet: do it in step 8's window).
8. **Ship the copy set and check it on the cabinet** (one window, one ask): copy `out\<Table> EDIT.*`, launcher,
   TEST-GUIDE row (re-read the guide, take max+1), setup-log entry with undo, inventory row; lock, NVRAM backup,
   load check (`smoke-tables.ps1`) of **every** EDIT build, any `pm-audit` runs, restore NVRAM.
9. **Gary plays**, in the same window: one `AskUserQuestion` set, a question per change plus "close VPX?". Read the
   switch counts and the script-error count before closing VPX, or right after if he quit it himself. Errors = not passed,
   whatever the answers were. Release the lock.
10. **Swap on his yes** (ask with a recommendation, all tables at once), with none of these tables open on the
    cabinet (read the running VPX's command line; renaming needs no lock, launching does): originals and their `.pre-*` siblings and the
    EDIT launchers to `Spike2\retired\`, rename `EDIT.*` to the original names (existing launchers, backglass and NVRAM
    keep working), hash-check, update TEST-GUIDE, setup-log, inventory. Never delete.

## Craft when editing

The authoring craft (VPW conventions, nFozzy/Fleep/Roth, lighting, physics) is in
`../vpx-table-author/shared/references/craft.md` (written by vpx-table-builder). What an edit needs from it:

| Edit | Read |
|:--|:--|
| Adding a spinner, target, gate, rubber, wall | 1.2 collidable vs visual, 1.3 physics materials, 1.6 dampeners / TargetBouncer, 1.7 Roth targets, 1.8 slingshots |
| A new or changed ramp | 2.3 ramps (and 1.11 ramp rolling sounds) |
| Lights, inserts, GI | 2.5 3D inserts, 2.6 GI/lamps/flashers (`vpmMapLights`) |
| Swapping or adding art | 3 images, 2.7 plastics/decals/toys, plus `vpx-source-map.md` for the pack's image rules |
| Anything that touches feel | 4 physics, 5.3 common mistakes |

Editing-only rule: **match the table's own conventions**, don't impose new ones. Clone a part of the same table (its
material, physics material, sound calls, layer), and use the table's existing flipper/rubber/target scripts. Change
table-wide physics or swap in nFozzy/Fleep only when Gary asks for it: it changes how every shot feels, which is
a different job from fixing one part.

## Converted tables carry their own game

Many VPMU tables were original-rules tables that a map converted to the real ROM. The converter calls
`Table1_Init_orig`, so the old game's timers, attract show and light engine keep running beside the ROM. Symptoms:
inserts flash (the old code writes light states between the ROM's updates; the converter re-asserts only every
500 ms), lost frames (old per-tick work), animations reacting to nothing. Find every `*_Timer` the old init starts and
every loop writing `.State`, colours, `UpdateMaterial` or `.image`; stop the writer, don't fight it; write on change
instead of every tick. Measure: `pm-audit.ps1`, fps and GPU busy, on a build whose log has 0 errors.
NBC Godzilla: 136.5 -> 143.9 fps.

## Scripts (this skill)

| Script | Does |
|:--|:--|
| `plot_pack.py <pack> <png> [--region x0 y0 x1 y1] [--highlight names] [--labels all]` | Top-down map over the playfield art: walls (dashed = not collidable), rubbers, ramps with direction, triggers, spinners/gates as bars, kickers, targets |
| `lane_width.py <pack> --y <y...> [--x x0 x1]` | Where collidable walls cross a line, and the gaps: lane widths |
| `Tune-Table.ps1 -Build <folder> -Recipe <recipe> -Suffix <name> -Tag <tag>` | A table our builder made: the edited copy and its test twin from one recipe, read back value by value (`references/tune-builder-table.md`) |
| `apply_recipe.py <recipe> [--pack <pack>] --vbs-in <sidecar> --vbs-out <EDIT.vbs> [--dry-run]` | Part clone/set/move/delete, table values (`table_set`), pieces of shared meshes (`drawn`) + exact script edits; refuses unknown keys and wrong match counts. Without `--pack`: script only. Multi-line finds carry the file's `\r\n`. `--test` adds the `test_script` lines, for a test copy |
| `apply_recipe.py <recipe> --pack <edited> --orig <untouched> --back <unpacked from the new .vpx>` | The read-back: each value as it was, as written and as the finished table has it, and that nothing else changed |
| `make_edit_autotest.py <EDIT.vbs> <tests.json> <AUTOTEST.vbs>` | The self-playing test copy: coin, start, place the ball on each change, trace handlers to a file |
| `Read-VpmuSwitches.ps1 [-Log <file>] [-Since <text>] -Switches 37,51 -Coils 16` | Sums VPMU's switch closures and coil pulses for one table run, plus script errors |

Shared scripts: `../vpx-table-author/shared/scripts/` (table in the README there).

## References

- `references/tune-builder-table.md`: changing the feel of a table our builder made, one page.
- `references/godzilla.md`: the first run end to end, with measurements.
- `references/lessons.md`: every trap this skill hit, with the fix.
- `references/recipes/*.json` (+ `*.tests.json`): one recipe per edited table; re-run to rebuild an EDIT from a new original.
- `references/nbc-ab-runner.example.ps1`: an A/B fps series swapping only the sidecar.
- Planning record: `../vpx-table-author/planning/` (historical; the skills win where they disagree).
