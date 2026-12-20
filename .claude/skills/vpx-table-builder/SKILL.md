---
name: vpx-table-builder
description: Build a new Visual Pinball X table from scratch for one of Gary's modern Stern SPIKE 2 games, running the machine's real code through VPMU - from the factory manual, its playfield drawings and the game's own device list, written as a spec, generated as a VPZ folder pack, packed with VPX's -Convert, and tested on SERVER with an automatic game before it goes near the cabinet. Use it when Gary asks Claude to "build a table", "make a VPX table for <game>", "author a table", "be a table author", "next milestone" of a Claude-built table (switches, ramps, mechs, physics, looks), or to change, rebuild or test the Elvira's House of Horrors build. Not for fixing or editing an existing community table (that is the vpx-table-editor work), not for adding a downloaded table to the cabinet (spike-tables), not for building VPX itself (sync-vpx / deploy-vpx).
---

# vpx-table-builder: Claude as a table author

Builds a table from a spec, one milestone at a time, against the real game code (VPMU) so the rules, scoring and
display are Stern's own. Claude writes the geometry and the script; Gary judges feel and looks.

**Where it stands (2026-12-20):** milestone 1 for **Elvira's House of Horrors** (`ehoh_113h`, no table existed anywhere)
plays a full game on SERVER: coins, START, ball served, launch, flippers, slings, pops, outlanes, drains, three
balls, game over, real scores on the LCD. Not yet run on the cabinet. Details and receipts: `titles/ehoh/README.md`.

## Honest verdict (updated with what M1 proved)

| Goal | Verdict | Evidence |
|:--|:--|:--|
| M1: a table that starts, flips, scores and drains | **Done on SERVER in one session** | r5/r6 runs: GAME ON, 3 balls, 2,311,560 on the LCD |
| Every switch at its place, flat geometry traced | **Very feasible**, days | The manual's switch figure is vector art: every switch number sits on a to-scale outline |
| Ramps, the crypt, house, turret, trunk, VUKs | **Weeks**, with Gary judging | 3D heights are not in any 2D source; VPMU moves the motor toys itself (mechs 0-3) |
| A community-quality look | **Not realistic for Claude alone** | Needs modelled toys, plastics and baked lighting |

## Workflow

1. **Gather** (needs Gary only for EULAs and choices)
   - The ROM set: `spike-tables` card pipeline (`scripts/spike2-pipeline.ps1`), Gary ticks Stern's EULA per card.
   - The manual: Stern's manuals page (`sternpinball.com/manuals/`). curl and PowerShell fail on its TLS; Python's
     `urllib` works.
   - Numbers: the manual's Switch / Driver / Light Reference tables (text-extractable with PyMuPDF), cross-checked
     against VPMU's own device list: `PINMAME_DEVICES=<folder>` + `vpmu_view <set> --seconds 25 ...` writes
     `<set>.csv` (the `--devices` flag in VPMU's README is not in 1.2.16's help; the variable works).
   - Geometry: `scripts/render_figure.py`-style render of the manual's top-view switch figure at **1 px = 1 VPX unit**
     (frame in PDF points goes in the spec), then read positions off zoomed, gridded crops.
2. **Spec** - `titles/<set>/spec.json`: parts in VPX units, `src` for where each value came from, `approx` for
   hand-read ones. Switch/coil numbers only from the manual + device CSV, never from vpmu-patcher maps.
3. **Review gate (Gary asked for it)** - `scripts/overlay_spec.py` draws the spec on the figure. Show Gary the
   overlay, the sources and the plan before the cabinet. Local SERVER builds and test runs may happen before the
   gate (they touch nothing of his); the cabinet never does.
4. **Build** - `pwsh -File scripts/Build-Table.ps1 -Title <set> -Rev rN [-AutoTest]`: generate pack, script syntax +
   name-clash check, `-Convert` with the pinned cabinet exe, round trip (no keys dropped), `-Audit`, sidecars
   (`.ini`, `.nix`). New folder per revision, never reused.
5. **Test on SERVER** (VPMU runs here: see `references/lessons.md`) - an `-AutoTest` build with
   `F:\Spike2\builder\test\server-test.ini` (`-Ini`, never the shared ini) and a PinMAME folder of its own
   (`F:\Spike2\builder\pinmame-test`: `roms` junction, `nvram` restored from the post-Guided-Setup copy before
   every run). The harness coins up, starts, flips, launches and moves the ball onto targets, logging
   `Script.Print 'AT ...'`; VPMU's `switch closures` / `solenoid pulses` lines are the game's side.
   `scripts/Save-ProcessWindows.ps1` saves the playfield and LCD windows by handle.
6. **Cabinet** (Gary's OK first, every time) - see "Cabinet rules". Copy set: `<stem>.vpx`, `.ini`, `.nix`
   (no `.vbs`: the pack's script is the only script source), launcher `Play <stem>.bat`, TEST-GUIDE row,
   setup-log entry, spike-tables inventory row. First boot of a set with no NVRAM opens Stern's Guided Setup: copy
   the SERVER post-setup `.nv` instead (with Gary's OK) or let Gary do it once.

## Rules

- New file names only. Never overwrite a cabinet table, never edit the live Tables folder in place.
- Never point `-Convert`/`-Audit`/`-Play` at the cabinet: `Invoke-Vpx.ps1` refuses `Z:\`, `\\virtualpin\` and the
  OneDrive Tables path.
- Every VPX command line runs with a timeout and kill (`Invoke-Vpx.ps1`): a failed load or a script `MsgBox` is modal.
- Convert with the **pinned copy of the cabinet's deployed exe** (`F:\Spike2\builder\vpx-pinned`, SHA-256 checked
  against `Z:\Visual Pinball\VPinballX_BGFX64_BH.exe`), so the saved format is the one the cabinet loads.
  After a deploy-vpx, re-copy it and note the new hash.
- Stern's manual art, photos and ROMs stay on SERVER (`F:\Spike2\builder\<title>`), never in the repo, never
  published. Built tables are for Gary's cabinet only.
- AUTOTEST builds never go to the cabinet.
- Plugin ports (RemoteControl / Inspector) only in a separate test ini and only with Gary's OK (firewall is off).
- Back up and restore the game's `.nv` around any automated test that uses the cabinet's NVRAM.

## Cabinet rules (from spike-tables `references/cabinet.md`)

Check `Win32_Process` for `VPinballX*`, ask Gary for hands-off time, message the main session (`server-vpxbh-main`)
and any linked session that uses the cabinet (the table editor) before launching; say when done. Launch through a
one-shot `schtasks /it` task; close VPX through CIM Terminate. Copy to the cabinet only finished, SHA-256-checked files.

## Scripts

| Script | Does |
|:--|:--|
| `scripts/Build-Table.ps1` | The whole offline build for one revision, with receipts |
| `scripts/gen_table.py` | spec.json -> VPZ folder pack (parts cloned from `src/assets/exampleTable.vpz`), script from `templates/` |
| `scripts/Invoke-Vpx.ps1` | One VPX command line (Convert / Audit / ExtractVBS / Play) with timeout, kill and log scan |
| `scripts/Test-VbsSyntax.ps1` | cscript compile check without running + top-level name clashes with core.vbs / controller.vbs / spike2.vbs |
| `scripts/overlay_spec.py` | Draw the spec over the playfield figure (review gate) |
| `scripts/render_figure.py` | Render a manual figure at 1 px per VPX unit, plus a gridded copy for reading positions |
| `scripts/Save-ProcessWindows.ps1` | PNG of each window of a process, by handle (SERVER tests) |

| Template | Is |
|:--|:--|
| `templates/spike2-native.vbs` | Native VPMU start (VPMU README "Making a table"), keys, Table1_Init |
| `templates/autotest.vbs` | The test harness block (`--autotest` only) |
| `templates/spike2-table.ini`, `spike2-lcd.nix` | Per-table ini (ScoreView, Nixie, Direct3D 12) and the 1360x768 LCD layout |

## References

| File | Read when |
|:--|:--|
| `references/lessons.md` | Before changing the generator or debugging a build: every trap hit so far, with the fix |
| `titles/ehoh/README.md` | Working on Elvira: sources, receipts, what's next |
| `../vpx-table-author/planning/` | The original research, plan and critique (builder-plan, critic, research-*) |
| `../spike-tables/` | Cards, ROM sets, cabinet plumbing, launchers, TEST-GUIDE |

## Milestones (from builder-plan, retargeted to Elvira)

| # | Milestone | State |
|:--|:--|:--|
| M1 | Flat table: flippers, slings, pops, lanes, trough, shooter, auto plunger | Done; Gary played it on the cabinet 2026-12-20 |
| M2 | Every playfield switch at its figure position; every insert as a light at its Light Reference number | Done on SERVER (r9/r10): 30 switches, 156 lights; cabinet test pending |
| M3 | Flat geometry traced from the figure: orbits, lanes, guides | |
| M4 | Ramps (left ramp, house ramp), one at a time, placed-ball tests before Gary | |
| M5 | Mechs: crypt (mech 0), house diverter / ramp / turret (mechs 1-3, VPMU closes their switches), trunk, VUKs, drop target | |
| M6 | Physics baseline from the VPW example table; Gary's feel verdicts | |
| M8 | Looks (optional): real playfield art, plastics | |
| M9 | Generalise: a second title reaches M1 from a new spec | |
