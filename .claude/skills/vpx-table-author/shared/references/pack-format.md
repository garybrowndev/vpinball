# The VPX JSON pack ("VPZ" folder) and how to edit it

Source: upstream commit `1cfab21c0` "Add VPZ file format" (in our tree), `docs/VPZ File Format.md` (marked preliminary),
`src/utils/JSONSerializer.cpp`, `src/parts/pintable.cpp`. Facts marked *measured* were seen on Godzilla LE 2.6 on
2026-12-20 with the cabinet's exe 10.9.0.7637 (61876de96).

## Command line

`VPinballX_BGFX64_BH.exe -Convert <src> <dst>` (`AppCommands.cpp:751`, `1115-1144`).
- `<dst>` must be a `.vpx`, a `.vpz` (zip) or an **existing** folder (folder pack).
- Unpack of a 68 MB table: 3 s; 258 MB: 7 s; pack: 2-5 s (*measured*).
- A wrong command line or failed load shows a modal dialog and the process never exits (*measured*). Use the shared `scripts/Invoke-Vpx.ps1`.
- It writes to the normal VPX log (`%APPDATA%\VPinballX\10.9\vpinball.log` on the machine that runs it) and may truncate it.

## Layout

`manifest.json`, `table.json`, `script.vbs`, `parts/<name>.json` (one per part; the file name is the part's name),
`collections/`, `materials/`, `images/`, `sounds/`, `meshes/*.glb`, `renderprobes/`.
- `table.json` `"parts"` is the ordered list of part names. Extra files in `parts/` load anyway; `vpx-table-editor/scripts/apply_recipe.py` inserts
  a clone right after its source to keep the order sensible.
- `table.json` `"image"` names the playfield image in `images/`; `left/top/right/bottom` give the table size in VPX units.
- The pack has no MAC; packing writes a fresh one.

## What the loader does with your edits (`pintable.cpp:2700-2860`, `JSONSerializer.cpp:1857-1864`)

- Missing fields get the part's defaults.
- **Unknown or misspelt keys are silently ignored.** `vpx-table-editor/scripts/apply_recipe.py` refuses keys that the part doesn't already have
  (prefix `+` to add one on purpose), and step 9 re-extracts to prove every key survived.
- Round trip on an unedited table changes only `date_saved` and `save_rev` (*measured*, Godzilla LE and 70th). Saving
  upgrades the file to version 1090 and `ApplyLoadedVersionFixups` may change legacy fields on the first save of an old table.

## The sidecar script trap

- On load, `<table>.vbs` beside the table (or in `user\`, `scripts\`, the exe folder) replaces the embedded script
  (`pintable.cpp:1568-1579`, `FileLocator.cpp:414-431`). The log says `Loading script: <path>`.
- On save, VPX writes the override text back to that `.vbs` and keeps the old embedded script in the table
  (`pintable.cpp:1464-1483`). So converting a table that has a sidecar beside it would rewrite the sidecar.
- Hence: convert a copy named `orig.vpx` (no sidecar can match), keep the sidecar as the script that runs, and let
  `vpx-table-editor/scripts/apply_recipe.py` make the same edits to the pack's `script.vbs` so the embedded fallback matches.
- VPMU tables on the cabinet run from sidecars; spike-tables' fixes (VPMU start line etc.) are only there (*measured*:
  Godzilla 2.6's embedded script still has the old `LoadVPMALT` line).

## Part fields used so far

| Part (`$type`) | Position | Shape and size | Notes |
|:--|:--|:--|:--|
| `spinner` | `center` | `rotation` (deg), `length`, `height` (bar height above its `surface`) | rotation 0 spans the x axis, the ball passes along y; perpendicular to a lane = lane tilt. `_Spin` event per turn |
| `gate` | `center` | `rotation`, `length`, `two_way` | `_Hit` event |
| `trigger` | `center` + `dragpoints` | `shape` (2 = wire), `radius`, `rotation` | `_Hit`/`_Unhit` |
| `surface` (wall) | `dragpoints` | `height_bottom/top`, `collidable`, `visible`, `hitEvent` | an invisible wall with `hitEvent` is how many tables fake a target (`sw33` on Godzilla) |
| `ramp` | `dragpoints` (`center`, `position_z`, `smooth`) | `height_bottom/top`, `width_bottom/top`, `type` (0 flat, 2/5 wire forms) | path runs from first to last dragpoint; a visible ramp is often paired with an invisible collidable twin (`RampG`/`RampG001`) |
| `kicker` | `center` | `radius`, `enabled` | `CreateBall`/`Kick` from script |
| `hittarget` / `primitive` | `position` (x,y,z) | `size`, rotations | primitives are often the visible half of a scripted wall/target |

Geometry: coordinates are VPX units, y grows towards the player. Different builds of the same game have different table
sizes (Godzilla LE 2362 tall, NBC Pro 2228), so positions never transfer between tables.
Lane width at a height y: `vpx-table-editor/scripts/lane_width.py <pack> --y 1100 1115 --x 600 860` lists where collidable
`surface`/`rubber` outlines cross that line and the gaps between them. A ball is 50 units across.
