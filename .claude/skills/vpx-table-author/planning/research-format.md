# Reading, editing and writing a .vpx table safely

**Answer:** don't patch the binary OLE file. Use VPX's own `-Convert` command, which is built into our own BGFX and GL `_BH` exes, to unpack the table into a folder of JSON files. Edit the JSON and `script.vbs`, then run `-Convert` again to pack it back into a `.vpx`. The save step writes a fresh MAC, so the hash takes care of itself. For script-only changes, a sidecar `<table>.vbs` beside the table is even safer, because the `.vpx` itself never changes.

Nothing was launched or written. The only side effect was a per-command `git -c safe.directory=*`, which avoids the repo's dubious-ownership error without changing any config.

## 1. The .vpx container (from this repo's code)

**Outer format:** an OLE compound file. `IsTableFile` (`src/core/AppCommands.cpp:35-53`) checks for the signature `D0 CF 11 E0 A1 B1 1A E1`.

**Streams**, written by `PinTable::SaveToStorage` (`src/parts/pintable.cpp:878-988`):

| Stream | Content | In the MAC? |
|---|---|---|
| `GameStg/Version` | int32 file version. Current is `1090` (`src/core/vpversion.h:10`); 1090 means text is UTF-8 | yes |
| `TableInfo/*` | name, author and so on, as UTF-16 BIFF (`WriteInfoValue`, line 990) | yes |
| `GameStg/CustomInfoTags` | custom info tags | yes |
| `GameStg/GameData` | table properties, the item counts (`SEDT`/`SSND`/`SIMG`/`SFNT`/`SCOL`, lines 1454-1458) and the script as tag `CODE` (line 1483) | yes |
| `GameStg/GameItem{n}` | int32 `ItemTypeEnum`, then the part's BIFF records from `Save()` | no (file version 1000 and later) |
| `GameStg/Sound{n}`, `Image{n}`, `Font{n}` | assets | no |
| `GameStg/Collection{n}` | collections | yes |
| `GameStg/MAC` | 16-byte MD2 | — |

- **MAC:** an MD2 seeded with the key `"Visual Pinball"` (line 62). `src/utils/TableHash.h:11-13` confirms which streams it covers.
- **BIFF records** (`src/utils/BiffWriter.cpp`): each record is `int32 size`, then a 4-character tag `FID(XXXX)` (`src/utils/fileio.h:4`), then the payload. A part ends with an `ENDB` tag.
  - Strings are written as length plus bytes.
  - The script (`WriteScript`) is irregular: its tag is followed directly by length and text, and only the text goes into the hash.
- **Unknown tags are skipped on load** (`src/utils/BiffReader.cpp:278-291`).
- **Each part's `Load()` sets defaults first.** For example, `Spinner::Load` calls `SetDefaults(false)` (`src/parts/spinner.cpp:481`). The spinner tags are at lines 453-504: `VCEN ROTA HIGH LGTH AFRC SMAX SMIN SELA SVIS SSUP MATR IMGF SURF NAME REEN`.
- **What a hash mismatch does** (`pintable.cpp:1866-1898`): it sets `hr = APPX_E_BLOCK_HASH_INVALID`; a missing MAC stream gives `APPX_E_CORRUPT_CONTENT`. Every caller accepts both codes, so the table still loads:
  - `-Play`/`-Audit` (`TableBasedCommand::LoadTable`, `AppCommands.cpp:79-89`) ignore `hr` and only log `Table hash mismatch ... got X, file says Y`.
  - The Win32 editor shows a modal corrupt-file dialog, then opens the table anyway (`src/ui/win/WinEditor.cpp:985-987`). That dialog would block automation.
  - `-Convert`, the live editor and the frontend accept it (`AppCommands.cpp:300`, `:648`).
  - The `Editor.DisableHash` setting skips the check (`Settings_properties.inl:13`). Don't touch the cabinet ini for this.
- **Practical consequence:** byte-editing an existing `GameItem` stream leaves the MAC valid. Adding a part, changing the script or changing table properties all touch `GameData`, which breaks the MAC unless it is recomputed.

## 2. The JSON pack format (VPZ) is built into VPX

- **Origin:** upstream commit `1cfab21c0` (Vincent Bousquet, 2026-10-03, "Add VPZ file format"), and it is in our tree.
- **Spec:** `docs/VPZ File Format.md`. It is marked "preliminary … may change in backward incompatible ways".
- **Layout:** `manifest.json`, `table.json`, `script.vbs`, `parts/<name>.json` (one per part), plus `collections/`, `materials/`, `images/`, `sounds/`, `fonts/`, `meshes/*.glb`.
- **Field names** come from each part's own Save/Load, through the tag-to-JSON maps in `src/utils/JSONSerializer.cpp`. Part `$type` values are listed at lines 904-926 (`surface` is a wall, plus `spinner`, `ramp`, `kicker` and so on).
- **Examples to copy:** `src/assets/exampleTable.vpz/parts/Spinner.json`, `Ramp1.json` (ramp drag points use `position_z`/`smooth`) and `Kicker1.json`.
- **How the loader treats edits** (`pintable.cpp:2700-2731`, `2827-2860`):
  - A part's name is its file name.
  - Extra files in `parts/` load even if `table.json`'s `parts` list doesn't name them.
  - Missing fields get the part's defaults.
  - **Unknown or misspelt keys are silently ignored** (`JSONSerializer.cpp:1857-1864`).
  - The pack has no MAC.
- **Command line:** `-Convert <src> <dst>` (`AppCommands.cpp:751`, `1115-1144`).
  - The target must be a `.vpx` path, a `.vpz` path (written as a zip) or an **existing** folder (written as a folder pack). A folder that doesn't exist and has no `.vpz` extension is rejected.
  - The `main.cpp:271-273` comment says commands like this run headless with no display. UNVERIFIED for `-Convert`: that comment lists info, export, audit and tournament validation, but not convert. Also UNVERIFIED: whether a failed load (bad JSON) pops a modal dialog. Run it with a timeout.
- **Tests:** round-trip tests exist, but only on the default table (`tests/misc/test-table-io.cpp:664`, `1010-1091`). Round-trip fidelity on large real tables such as Godzilla is UNVERIFIED.
- **Which exes have it:** I searched the binaries for the `-Convert` help string and `vpinball-pack`. Both are present in `build\Release\VPinballX_BGFX64.exe` (local) and in the cabinet's `Z:\visual pinball\VPinballX_BGFX64_BH.exe` and `VPinballX_GL64_BH.exe`. I didn't check `VPinballX64_BH.exe` (the DX9 exe).

## 3. Existing tools (checked with `gh` on 2026-12-20)

| Tool | State | Write support / fidelity |
|---|---|---|
| **francisdb/vpxtool** | Active; latest release v0.40.6 (2026-12-18); Windows x64 zip about 7.7 MB. Not installed here. | Has `extract`/`assemble` (expanded JSON folder), `extractvbs`/`importvbs`, `convert` (to and from VPZ), `verify` (MAC check, `--json`), `audit`, `gameitems`, `diff` and more. A partial `extract --only` folder cannot be assembled back. |
| **francisdb/vpin** (Rust crate and npm WASM package) | Active; v0.43.1 (2026-12-15) | Reads and writes VPX. `write_gamedata` refreshes the MAC (`src/vpx/mod.rs:260-275`). `vpz::from_vpx`/`to_vpx` handle UTF-8 for file version 1090. Its README says the conversion is "byte for byte for a table vpinball last saved itself", and that mesh vertices can move by a float step the first time (claimed, not tested by me). |
| **freezy/VisualPinball.Engine** (VPE) | Active; Unity; preview tags only (latest seen v0.0.1-preview.297), no GitHub release | Imports .vpx into Unity. VPX write-back is UNVERIFIED; not a fit for this. |
| **vpdb/vpx-js** | Last release v1.3.4 from 2020-11-12 (repo pushed 2026-11-30) | Browser player. UNVERIFIED as a writer; stale. |
| **vpmu-patcher** (`F:\Spike2\tools\vpmu-patcher`) | Local | Writes a new `(VPMU).vpx` through Pinball Asset Decryptor's table writer. It does script and map conversion, not general part editing. |

## 4. Recommended route

**Script changes:**
- Edit a sidecar `<table>.vbs` beside the table. VPX loads it in place of the embedded script (`pintable.cpp:1568-1579`); spike-tables `references/script-fixes.md` already works this way. Deleting the file undoes the change.
- To bake the script into the table afterwards: `vpxtool importvbs table.vpx`. It rewrites GameData and the MAC.

**Adding or changing parts (spinner, ramp, kicker, wall):** work on a copy, in a scratch folder.

```powershell
$vpx  = 'C:\code\Pinball\vpinball_ballhistory\development\build\Release\VPinballX_BGFX64.exe'
$work = 'C:\Users\Owner\AppData\Local\Temp\claude\s\845872242630\scratchpad\godzilla'
New-Item -ItemType Directory -Force "$work\pack" | Out-Null        # must exist and be empty for folder mode
Copy-Item '<source table>.vpx' "$work\orig.vpx"                     # never edit the cabinet original
$p = Start-Process $vpx -ArgumentList '-Convert',"`"$work\orig.vpx`"","`"$work\pack`"" -Wait -PassThru; $p.ExitCode
# Edit: copy an existing spinner JSON as a template to $work\pack\parts\<NewName>.json
#   ("$type":"spinner", center x/y, rotation, height, length, surface, material...);
#   ramps: "dragpoints":[{center,position_z,smooth}], height_bottom/top, width_bottom/top;
#   add the name to table.json "parts" (optional, keeps order); wire it in script.vbs (Sub <NewName>_Spin ...)
$p = Start-Process $vpx -ArgumentList '-Convert',"`"$work\pack`"","`"$work\edited.vpx`"" -Wait -PassThru; $p.ExitCode
```

The second convert writes a fresh MAC. `vpxtool convert` is an independent second implementation of the same format, useful for cross-checking.

**Validation, in order:**
1. **Baseline before editing anything:** convert `orig.vpx` to pack A, back to a `.vpx`, then to pack B, and run `git diff --no-index packA packB`. Only `save_date` and `save_rev` should differ. Anything else means the format loses data for this table.
2. **Catch silently ignored keys:** convert `edited.vpx` to a new pack and diff your edited `parts/<NewName>.json` against the re-written one. Any key you wrote that is missing was ignored.
3. **MAC check:** `vpxtool verify --json edited.vpx`, plus a search of `vpinball.log` for `Table hash mismatch`, `Errors while loading part` and `Unsupported part type`.
   - The log is in VPX's Preferences folder (`Logger.cpp:160`). That this is `%APPDATA%\VPinballX\10.9\vpinball.log`, next to the ini, is UNVERIFIED.
4. **Load and audit:** `Start-Process $vpx -ArgumentList '-Audit',"`"$work\edited.vpx`"" -Wait`, then read the log (`AuditTable` logs its report, `pintable.cpp:5384-5395`). For a load check, use `-ExtractVBS <file>`.
5. **Visual check:** `-CaptureAttract <frames> <fps> <table>` (`AppCommands.cpp:752`) for screenshots, then a real play test. The cabinet steps need Gary's OK, per spike-tables `references/cabinet.md`.

**Pitfalls:**
- Saving with the 10.9 exe upgrades the table to file version 1090. An older exe warns that the file is newer than it supports.
- `ApplyLoadedVersionFixups` changes legacy fields on load, so the first save of an old table is not byte-identical to the original.
- If someone else's table has a bad MAC, it is "corrupt" only in the Win32 editor (the modal dialog). Play still works.