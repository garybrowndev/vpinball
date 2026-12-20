---
name: vpx-table-editor
description: Change an existing Visual Pinball X table for Gary - add or move a part (spinner, target, trigger, wall, ramp), rewire a switch to the real game code, fix a toy that never scores - on an EDIT copy, never the original. Unpacks the .vpx to JSON with VPX's own -Convert, edits parts and the sidecar script from a recipe, rebuilds, proves the load offline, then puts the copy on the cabinet with a launcher and asks Gary to play it. Use when Gary says a table is missing a part, a shot scores the wrong thing, a mode can't progress, "add a spinner here", "this ramp scores as an orbit", "the magnet never works", "wire this to switch N", or asks Claude to edit/author a .vpx. Modern Stern tables run real code through VPMU (see spike-tables), so a fix is usually the right switch number on the right part. Not for building a table from nothing (vpx-table-builder) or for maintaining the modern-table set itself (spike-tables).
---

# vpx-table-editor

Edit a VPX table the way VPX itself reads and writes it: unpack to a JSON folder, change JSON and script, pack again.
First proven on Godzilla LE 2.6 VPMU (2026-12-20, `references/godzilla.md`).

## Hard rules

- **Never touch the original.** Output is always `<Table> EDIT.vpx/.vbs/.ini/.nix/.directb2s`. Never point `-Convert` at
  the live Tables folder: saving a table with a sidecar `.vbs` beside it rewrites that `.vbs` (`pintable.cpp:1464-1483`).
- **Work on SERVER's disk** (`F:\Spike2\editor\<job>\`), copy to the cabinet once, SHA-256 every copy.
- **Every VPX command-line run may be modal.** A bad command line or failed load shows a dialog and VPX waits forever
  (seen 2026-12-20: "Command Line Error"). Always go through `scripts/Invoke-Vpx.ps1` (timeout, prints the dialog text, kills).
- **Cabinet use needs Gary's OK** (AskUserQuestion) and a check that no VPX runs and no linked session is using it
  (`spike-tables/references/cabinet.md`). Say when you're done. A series of runs re-checks for **any** running VPX
  right before **each** launch and stops if one exists. On 2026-12-20 another session launched 13 s after this skill's
  first run: a start-only check would have killed its run on the next launch.
- **NVRAM:** EDIT copies share the original's `pinmame\nvram\<rom>.nv`. Back it up before any automated run and restore it
  after; Gary's own play keeps its result (tell him the backup exists).
- **Plugin ports** (RemoteControl UDP, Inspector HTTP) only in a separate test ini passed with `-TableIni`, never in
  `EDIT.ini`, and only with Gary's OK: the cabinet firewall is off.
- **Never run vpmu-patcher over an EDIT table**: it regenerates the script and drops the fixes. The recipe re-applies them.
- No push or PR without Gary's OK.

## Tools (all in `scripts/`)

| Script | Does |
|:--|:--|
| `Invoke-Vpx.ps1 -VpxArgs '-Convert',<src>,<dst>` | Runs VPX with a timeout; on a hang prints the dialog's text (`Get-ProcessWindows.ps1`) and kills it; lists problem log lines. Call it with `&` in PowerShell, not `pwsh -File` (that turns the array into one string). |
| `plot_pack.py <pack> <png> [--region x0 y0 x1 y1] [--highlight names] [--labels all]` | Top-down map over the playfield art: walls, rubbers, ramps (with direction), triggers, spinners/gates as bars, kickers, targets. How you find lanes and check placement. |
| `lane_width.py <pack> --y <y...> [--x x0 x1]` | Where collidable walls cross a horizontal line, and the gaps: lane widths for placing a part. |
| `apply_recipe.py <recipe.json> --pack <pack> --vbs-in <sidecar> --vbs-out <EDIT.vbs>` | Applies part clones/sets/deletes and exact-match script edits; refuses unknown keys and wrong match counts, so nothing half-applies. Edits both the pack's `script.vbs` and the sidecar. Script-only recipe: leave out `--pack`; the EDIT `.vpx` is then a byte copy of the original. Match strings carry the file's own line ends (`\r\n`). |
| `Read-VpmuSwitches.ps1 -Since '<table>.vbs' -Switches 37,51 -Coils 16` | Sums VPMU's `switch closures:` / `solenoid pulses:` lines for one table run, plus script errors. |
| `Get-ProcessWindows.ps1 -ProcessId N` | Text of a process's windows and dialog controls. |

The exe: a copy of the cabinet's deployed `VPinballX_BGFX64_BH.exe` plus its DLLs in `F:\Spike2\editor\bin\`, so the saved
format is the one the cabinet loads. Refresh it after every deploy (`deploy-vpx`). The first run on a fresh Windows
profile writes `%APPDATA%\VPinballX\10.9\VPinballX.ini`; that run is the one most likely to stall.

## Workflow

1. **Understand the request.** Map Gary's words to switch and coil numbers from the game's own list
   (Stumblor `GameData/<game>/gamedata.txt`, the manual, VPMU's spike2 README). For Stern tables, look for another table
   of the same game on the cabinet that already wires the part (Godzilla: the NBC Pro table) and copy its wiring.
2. **Copy** `<Table>.vpx` and every sibling to `F:\Spike2\editor\<job>\src\` (SHA-256). Copy the `.vpx` again as
   `work\orig.vpx`: a name with no `.vbs` beside it, so `-Convert` never finds a sidecar.
3. **Unpack:** `& Invoke-Vpx.ps1 -VpxArgs '-Convert',"$W\orig.vpx","$W\packA"` (the folder must exist).
4. **Baseline round trip:** `packA -> rt.vpx -> packB`, `git diff --no-index --stat packA packB`. Only `date_saved` and
   `save_rev` may differ (Godzilla LE and 70th: exactly that). Anything else: stop and report.
5. **Which script is real?** Diff `packA\script.vbs` with the sidecar `.vbs`. If a sidecar exists it is what runs
   (`Loading script:` in the log); spike-tables' fixes live there.
6. **Locate:** `plot_pack.py` the area, read the neighbours' JSON (`parts\<name>.json`), measure lane widths from wall
   dragpoints (`references/pack-format.md`). Coordinates differ between table builds of the same game: never copy
   positions from another table, only wiring and part settings.
7. **Write a recipe** in `references/recipes/<table>.json`: one entry per change with a `why`. Clone a working part of
   the same table (keeps its material and look), set position/rotation/length.
8. **Apply:** copy `packA` to `packEdit`, run `apply_recipe.py` (dry run first with `--dry-run`).
9. **Rebuild and re-extract:** `packEdit -> edited.vpx -> packCheck`; diff `packEdit` vs `packCheck`: only save fields
   may differ, and every key you wrote must survive (VPX silently drops unknown keys). Plot `packCheck` to eyeball it.
10. **Ship the copy set:** `out\<Table> EDIT.*` (vpx from step 9, vbs from the recipe, ini/nix/directb2s copied), robocopy
    `/J` to Tables, SHA-256. Launcher `Z:\Visual Pinball\Spike2\Play <Game> EDIT.bat` (copy the original's, change the
    path), TEST-GUIDE row (next free number, never reuse), setup-log entry with undo, inventory rows in
    `spike-tables/references/inventory.md`. Edit those `.md` files byte-safely (they are LF; keep it).
11. **Cabinet check, with Gary's OK:** back up NVRAM, attract-mode load check
    (`spike-tables/scripts/smoke-tables.ps1 -Tables '<Table> EDIT'`): Direct3D, startup, ROM running, 0 script errors.
    Restore NVRAM.
12. **Gary plays** (launch via the launcher through `schtasks`, `cabinet.md`). AskUserQuestion per fix:
    works / wrong place / wrong feel / broken + notes. Then `Read-VpmuSwitches.ps1` for the run: each new switch must
    show up (a spinner: more than one count per pass, not one count per turn).
13. **Iterate or finish.** Wrong: back to 6 with his notes, bump the recipe. Right: Gary decides whether EDIT replaces
    the original; swap only on his yes (retire the old one per `spike-tables/references/add-table.md` section 9).

## Converted tables that carry their own game

Many VPMU tables were original-rules tables (their author wrote a whole game in VBScript) that a map converted to the real
ROM. The converter calls the table's `Table1_Init_orig`, so the old game's timers, attract show and light engine still
run beside the ROM. Symptoms: inserts flash or flicker (the old code writes light states between the ROM's updates),
lost frame time (the old code's per-tick work), sounds or animations that react to nothing. Check every `*_Timer` the
old init starts, and every loop that writes `.State`, `.image`, `UpdateMaterial` or colours. Fix by stopping the old
writer, not by fighting it. Measure frame time before and after with `spike-tables/scripts/pm-audit.ps1`
(attract mode, fps + GPU busy), swapping only the EDIT sidecar `.vbs` between runs. NBC Godzilla Pro is the worked example
(`references/godzilla.md`).

## References

- `references/pack-format.md`: the JSON pack, part fields, what VPX ignores, geometry conventions, the sidecar trap.
- `references/testing.md`: automated testing options (RemoteControl UDP, Inspector HTTP, script harness), all unverified
  on the cabinet until Gary approves a run.
- `references/godzilla.md`: the Godzilla LE work - causes, evidence, what was changed, what was left and why.
- `references/recipes/*.json`: one recipe per edited table; re-run to rebuild an EDIT from a new original.
- Planning record: `.claude/skills/vpx-table-author/planning/` (research reports, the plan, the critique).
