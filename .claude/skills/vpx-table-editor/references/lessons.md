# Lessons: every trap hit editing Godzilla LE, 70th and NBC (2026-12-20), with the fix

Each one came from a run, not from reading. Shared lessons (pack, convert, cabinet, testing) live in
`../vpx-table-author/shared/references/`; the builder's own list is `../vpx-table-builder/references/lessons.md`.

| # | Symptom | Cause | Fix |
|:--|:--|:--|:--|
| 1 | First `-Convert` sat for 4 min, then was killed | `pwsh -File script.ps1 -Args 'a','b'` passes ONE string; VPX showed a modal "Command Line Error" | Call scripts with `&` in-process, or use the shared `Invoke-Vpx.ps1` (`-Command/-Source/-Dest`), which prints a stuck dialog's text |
| 2 | — (avoided) | Converting a table with its sidecar `.vbs` beside it rewrites that `.vbs` on save | Convert a copy named `orig.vpx`; the sidecar is the script that runs, edit `EDIT.vbs` |
| 3 | The embedded script differed from the sidecar | spike-tables' fixes live only in sidecars | Diff `packA\script.vbs` with the sidecar before editing; `apply_recipe.py` edits both |
| 4 | Positions copied from another build of the same game would be wrong | Table sizes differ (LE 2362, NBC 2228 tall) | Copy wiring and part settings from a reference table, never positions; place from this table's walls (`lane_width.py`) |
| 5 | Research said "no ramp leads to MechaMagnet" | An invisible `rampmecha` existed; byte-scanning can't see ramps | Plot the pack (`plot_pack.py`, invisible parts included) before believing a "missing part" |
| 6 | Research guessed `Kicker1` might be the newton ball | It sits 200 units above the magnet | Measure distances in the pack before restoring removed parts |
| 7 | After a 4-minute game the cabinet log held only its last ~70 s | Unknown (VPX was then terminated through CIM) | Read `Read-VpmuSwitches.ps1` before closing VPX; it falls back to the whole file with a warning. Next time, compare with letting Gary quit (ESC, Q) |
| 8 | Coil 16 seemed never to fire (LE run) | That log had lost its start (lesson 7) | The 70th run's full log showed 16 ×4. Don't call a coil dead from a partial log |
| 9 | NBC arrows flashed over the ROM's lamps | The converted table's own old game still ran `Insertupdate` every 13 ms | Converted tables carry their old game: find every loop the old init starts that writes `.State`, colours, materials or images, and stop it (SKILL.md) |
| 10 | NBC ran 120-136 fps | Old-game per-tick work: 17 `UpdateMaterial` and 230 bulb image writes every 13 ms; GPU only 2.3 ms busy | Measure first (`pm-audit.ps1`, attract, fps + GPU busy), A/B by swapping only the sidecar; write-on-change instead of every tick |
| 11 | My first fps series collided with the builder's load check | Both sessions checked "no VPX", messaged, and started 13 s apart | `Cabinet-Lock.ps1`: acquire, assert before **every** launch, release |
| 12 | Gary's answer came 90 min after the question | He was away | Don't hold the cabinet while waiting; re-check processes and the lock before acting on a late yes |
| 13 | TEST-GUIDE number clash (#36) | The builder added a row between my reads | Re-read the guide right before writing a row; take max+1 |
| 14 | `Set-Content` turned TEST-GUIDE's LF endings into CRLF | PowerShell default | Edit cabinet `.md` files with `[IO.File]::ReadAllText/WriteAllText` and UTF-8 without BOM |
| 15 | — (avoided) multi-line recipe matches would miss | The `.vbs` uses `\r\n` | Write `\r\n` in recipe `find` strings for multi-line matches; a dry run reports the count |
| 16 | Test log held the builder's Elvira run | Sessions share `%APPDATA%\VPinballX\10.9\vpinball.log` on SERVER | Every run gets its own `-PrefPath` folder (`Invoke-Vpx.ps1 -PrefPath`) |
| 17 | No `AT` trace lines in the log | `Debug.Print` is skipped for locked tables (`tablelocked: 1`) | The harness also appends its trace to a file (FileSystemObject) |
| 18 | A placement never reached its switch | It started in a side slot, not the lane | Pick placements with `lane_width.py`; a placement counts only when its trace line appears |
| 19 | After one placement, nothing else fired; magnet coil pulsed | The real game's toys (Godzilla's magnet) held the ball between placements | Judge each placement by its own trace; repeat rounds; open item: release game-held balls between placements |
