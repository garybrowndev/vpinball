# Plan: `vpx-table-editor` skill

## 1. Goal

When Gary asks for a change to an existing table ("add a spinner here", "make this a ramp", "the magnet doesn't work"), the skill:
1. Makes the change on a **copy** of the table.
2. Wires the change to the real game code, using the manual's switch and coil numbers.
3. Rebuilds the table and proves it loads.
4. Tests that the ball reaches the new part and the game scores it.
5. Shows Gary a screenshot, then asks him to play it.

The first target is the three Godzilla LE 2.6 VPMU problems: the missing right spinner, the left orbit that scores as "Left Ramp", and the dead captive ball and magnet.

**Hard rules:**
- Never overwrite Gary's tables. The output is always a new file, `<Table> EDIT.vpx`, with its own `.vbs` beside it.
- Never use the cabinet without asking first, following the rules in `.claude/skills/spike-tables/references/cabinet.md`.
- Never push without Gary's OK.

## 2. Tooling route, and why

| Kind of change | Route | Why |
|:--|:--|:--|
| Script only (switch numbers, timers, CreateBall) | Edit a **copy of the sidecar `.vbs`** | VPX loads a `.vbs` beside the table in place of the embedded script (`src/parts/pintable.cpp:1569`). The Godzilla VPMU table already runs this way. The `.vpx` doesn't change, and deleting the file undoes the change. |
| Add or move parts (spinner, ramp, wall, kicker) | `-Convert` the `.vpx` to a JSON folder pack, edit the JSON files, then `-Convert` back to `.vpx` | VPX does this itself (`src/core/AppCommands.cpp:751`). The save step writes a fresh MAC, and every part is plain JSON. The format report found it in the cabinet's `_BH` exes. |
| Cross-check (optional) | `vpxtool verify --json`, `vpxtool convert` | A second, independent implementation of the same format. Not installed yet. |
| Not used | Binary OLE patching, or editing the vpmu-patcher map | Patching the binary breaks the MAC as soon as GameData changes. The map can only clone lights, triggers and timers, and **re-running the patcher regenerates the script and wipes our fixes**. |

- **Which exe runs `-Convert`:** the local `C:\code\Pinball\vpinball_ballhistory\development\build\Release\VPinballX_BGFX64.exe` on SERVER, so the cabinet isn't needed. The format report found it there; I did not re-check it here.
- **Testing:** the cabinet, with Gary's OK, using a test-only ini passed with `-TableIni`. That ini turns on the deployed RemoteControl plugin (UDP buttons) and Inspector plugin (HTTP switch read and write) just for the test copy.

## 3. Workflow, step by step

| # | Step | How | Done when |
|:--|:--|:--|:--|
| 1 | **Understand the request** | Map Gary's words to a spot on the table. Find the matching switch and coil numbers in the game's own list (VPMU's `vpmu_view <set> --devices`, the Stumblor `gamedata.txt`, the manual). | Every new part has a manual switch number, or a reason it needs none. |
| 2 | **Copy** | Copy `<Table>.vpx` and `<Table>.vbs` into the scratchpad as `orig.vpx` and `orig.vbs`. | The originals are untouched. Check with the hash before and after. |
| 3 | **Extract** | `-Convert orig.vpx <empty folder>\pack` (the folder must already exist), run with a timeout. | The exit code is 0 and `parts\*.json` exist. |
| 4 | **Baseline round trip** | Convert pack A to `.vpx`, then to pack B, then `git diff --no-index A B`. | Only `save_date` and `save_rev` differ. Anything else: stop and report that the format loses data on this table. |
| 5 | **Locate parts** | Read `parts\<name>.json` for the exact x/y, rotation and surface of the neighbouring objects. This fixes the "position unreliable" gaps for walls, ramps and targets. | Coordinates come from JSON, not from scanning bytes. |
| 6 | **Edit parts** | Clone a working part's JSON (for example `sw62.json` for a spinner), rename it, then set center, rotation, length, height and surface. Ramps use `dragpoints` plus height and width fields (template: `src/assets/exampleTable.vpz/parts/Ramp1.json`). | The edited JSON parses. |
| 7 | **Wire it** | Edit the copied `.vbs`: `Sub <New>_Spin`, `_Hit` or `_Unhit` sending the manual switch number, plus a `SolCallback` for coils. Remove duplicate senders. | A grep shows exactly one sender per switch number. |
| 8 | **Rebuild** | `-Convert pack edited.vpx`, then name the outputs `<Table> EDIT.vpx` and `<Table> EDIT.vbs`. | The `.vpx` exists. |
| 9 | **Validate the load** | (a) Re-extract `edited.vpx` and diff the new part's JSON: any missing key was silently ignored (`JSONSerializer.cpp`). (b) Run `-Audit` and `-ExtractVBS`, then grep `vpinball.log` for `Table hash mismatch`, `Errors while loading part` and `Unsupported part type`. | No ignored keys and no load errors. |
| 10 | **Rule test, no ball** | On the cabinet, with Gary's OK: Inspector `POST /api/state?id=…0005.<sw>&value=1`, hold about 50 ms, then release. | The VPMU `switch closures:` line in `vpinball.log` shows the switch, and the score or mode reacts. |
| 11 | **Ball test** | Coin and Start over the RemoteControl UDP plugin (bits 11 and 13), launch (bit 6). The test `.vbs` reads `C:\Dumps\harness\cmd.txt` and moves the ball already in play with `place x y vx vy` (it never creates one). Run 5 or more shots per part. | Most shots reach the part and the switch count goes up. Ball History's trainer is the fallback for a demo Gary can watch. |
| 12 | **Screenshot** | `-CaptureAttract <spec.json>` still, or `shot.ps1` during play. Send it with SendUserFile. | Gary sees the part where he expects it. |
| 13 | **Gary plays** | AskUserQuestion: works / wrong place / wrong feel / broken, plus a notes field. | He answers. |
| 14 | **Iterate or finish** | Wrong: go back to step 5 or 6 with his notes. Right: Gary decides whether `EDIT` replaces the live table, and he or Claude swaps it only after his yes. Record the change in the skill's per-table log. | Gary approves. |

## 4. The Godzilla edits

The numbers below were checked against the live sidecar `.vbs` on 2026-12-20. The table's `cGameName` is `godzilla_117h` (the LE).

### (a) Right-side spinner: Shield Ramp Spinner, switch 37

| Item | Now | Change |
|:--|:--|:--|
| `sw21` trigger at about (705,1115) | `.vbs:812` `Sub sw21_hit:vpmTimer.pulseSw 37` | Change it to `Sub sw21_hit : playsound "trigger" : End Sub`, or delete it, so switch 37 isn't counted twice. |
| New `ShieldSpinner` part | none | Clone `sw62.json` (the Top Spinner, which works) and place it across the lane at `sw21`'s spot. Copy `sw21.json`'s surface and the lane's angle. |
| New script | — | `Sub ShieldSpinner_Spin : vpmTimer.PulseSw 37 : PlaySound "fx_spinner" : End Sub` |
| Optional, phase 2 | `MechaMagnet` at (792,912) has no ramp leading to it | Add a short jump ramp from the spinner to `MechaMagnet`, and a wall that drops when the shield is open (`PadShield`, switches 41 and 42). |

**Done when:** the `switch closures:` line shows `37x<N>`, with N about the number of spinner turns, not 1 per pass.

### (b) Left orbit scores "Left Ramp"

| Item | Now | Change |
|:--|:--|:--|
| `sw47` at (163,387), Sega's left orbit | `.vbs:839` sends `Controller.Switch(62)=1` (L Ramp Made) | Send **58 Big Loop Enter** here instead, or 0. Which one depends on step 5's JSON for `Tflash`, which already sends 59. Verify the path first. |
| `sw26` at (220,606), Sega's Godzilla ramp | `.vbs:853` `PulseSw 0` | If the JSON shows `sw26` sits on the ramp that runs over the bridge (`pont`, at about (190,652)), make it `PulseSw 62`. |
| Big option | — | Only if no real ramp exists: a new Ramp part with a wire return to the left inlane, firing 62 at its end. Needs Gary to agree to the scope. |

**UNVERIFIED:** which path `sw26`, `sw47` and `pont` are on. Step 5 (ramp drag points in JSON) settles it, and is required before any edit.

**Done when:** an orbit shot logs 58 and 59 but not 62, and a ramp shot logs 62.

### (c) Captive ball and Magna Grab magnet: Godzilla Target 51, coil 16

| Item | Now | Change |
|:--|:--|:--|
| `sw33` (prim `sw33p` at (239,801)) | `.vbs:825` `PulseSw 27` (Maser) | `PulseSw 51`. The map had `"33": 76` meant for this target, but no object uses it. |
| `sw33_Timer` | `.vbs:826` resets `sw20p` (marty02's typo) | Reset `sw33p` instead. |
| Magnet | `.vbs:752-755` `mMagnaSave2`, `.Solenoid = 16` | Keep it. It is correct, but it fires only once the game sees 51. |
| Captive ball | `Kicker1` at (246,636). The patcher removed its CreateBall. | Add `Kicker1.CreateBall : Kicker1.Kick 0,1` back to `Table1_Init`, **only if** step 5 and a screenshot show it is the newton ball. If so, move `sw42` (`.vbs:833`, sends 53) off the captive ball's path. |
| Ball count | `.vbs:1118` `Const tnob = 7` | 1 captive ball fits. Restoring all 3 needs `tnob`, `BallShadow` and the ball-shadow loop raised to 9. |

**Done when:** a shot to the target logs `51x1`, a `solenoid pulses:` line shows coil 16, and Gary sees the magnet grab the ball.

### Flag to Gary, don't fix unasked
- `sw28` sends 63 (VUK Opto, `.vbs:854`) and `sw44` sends 64 (VUK Exit Opto, `.vbs:837`), but the table has no VUK.
- `sw46` is a spinner wired to 29 Skill Shot (`.vbs:860`).

## 5. Risks

| Risk | Mitigation |
|:--|:--|
| The `-Convert` round trip loses data on a large real table. Untested beyond the default table. | Step 4 baseline diff; stop on any unexpected difference. |
| Misspelt JSON keys are silently ignored. | Step 9a re-extract diff. |
| `-Convert` pops a modal dialog on bad input. UNVERIFIED. | Always run it with a timeout; check the process is gone. |
| Saving with the 10.9 exe upgrades the table to file version 1090, and first-save fixups change legacy fields. | Gary's cabinet runs 10.9 `_BH` exes. Note it in the change log. |
| Re-running vpmu-patcher wipes the fixes. | Fixes live in `EDIT` files. The skill log records every edit so it can be re-applied; never run the patcher over an `EDIT` table. |
| Ball placement fights the real game's trough counting. | Move the existing ball; never create one. This is an inference, so test it in milestone M2. |
| UDP packet offsets (56 bytes) were worked out from the header, not measured. | Check with one packet: ack plus a flipper move. |
| Inspector may not list VPMU switches, or may race on the web thread. UNVERIFIED. | Fall back to the script command file (`sw n 1`). |
| Firewall off on the cabinet: plugin ports are open to the whole LAN. | Enable the plugins only through the test `-TableIni`; close VPX after each run. |
| Ramp heights and feel can't be judged automatically. | Gary's play test (step 13) is the final gate. |
| Cabinet contention with Gary or other sessions. | `Win32_Process` check plus asking, per `cabinet.md`. |

## 6. Milestones

| M | Deliverable | Done criteria |
|:--|:--|:--|
| M0 | Format proven on Godzilla | Steps 2–4 on the LE 2.6 VPMU table: the round-trip diff shows only save fields. `-Audit` log has no load errors. |
| M1 | Script-only fix (c) | `sw33` sends 51 and `sw33_Timer` typo fixed in `Godzilla … 2.6 VPMU EDIT.vbs`. The rule test (Inspector 51 closure, or a play shot) shows coil 16 pulsing. Gary confirms the magnet works. |
| M2 | Test harness | Test ini plus `.vbs` harness block. One UDP packet acked; Inspector `/api/states` lists Spike 2 switches; `place` moves the ball; the log parser reports switch counts. Each UNVERIFIED item in section 5 is resolved or recorded. |
| M3 | New part (a) | `ShieldSpinner` added through the pack, switch 37 counted per spin, `sw21` no longer doubles it. Screenshot sent, Gary approves. |
| M4 | Left orbit (b) | Paths confirmed from JSON, switches re-wired. Orbit logs 58/59 only, ramp logs 62. Gary approves. |
| M5 | Captive ball | `Kicker1` restored if it is the newton ball; ball count consistent; no `BallShadow` out-of-range error in the log. |
| M6 | Skill packaged | `.claude/skills/vpx-table-editor/` with `SKILL.md`, `scripts/` (convert-roundtrip, part-clone, log-switch-diff, udp-send, inspector-close) and `references/` (part JSON cheat sheet, Godzilla change log). A second, non-Godzilla request runs end to end through it. |

## Sources checked for this plan

- `C:\code\Pinball\vpinball_ballhistory\development\src\core\AppCommands.cpp:743-752` (ExtractVBS, TableIni, Audit, Convert, CaptureAttract options)
- `C:\code\Pinball\vpinball_ballhistory\development\src\parts\pintable.cpp:1569` (sidecar `.vbs` loading)
- `\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\Godzilla (Stern 2021) limited edition 2.6 VPMU.vbs`, lines 9, 17, 752-755, 812, 821-826, 833-839, 853-854, 860-862, 1118
- `F:\Spike2\tools\vpmu-patcher\maps\godzilla_le.vpxmap.json`, lines 28-33 (`"20": 48`, `"21": 88`, `"33": 76`). These are map ids, not manual numbers; the translation between them is UNVERIFIED.
- `C:\code\Pinball\vpinball_ballhistory\development\.claude\skills\spike-tables\references\cabinet.md` (schtasks launch, never launch while Gary plays)
- Everything else comes from the four input reports and keeps their UNVERIFIED marks.