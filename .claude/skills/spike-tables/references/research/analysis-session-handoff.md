# Handoff from the "missed tables" session (2026-12-19 → 2026-12-20)

Written for the `spike-tables` skill. Everything here is what this session actually did or used.
**[unverified]** marks anything not checked end to end. Paths are as of 2026-12-20.

> ⚠️ **Most of the scripts below live in temporary scratchpads** (`C:\Users\Owner\AppData\Local\Temp\claude\s\…`).
> A reboot or temp cleanup deletes them. The skill should copy them into `.claude/skills/spike-tables/scripts/`.
> Two scratchpads are involved:
> - `S1 = C:\Users\Owner\AppData\Local\Temp\claude\s\365947820010\scratchpad` (this session)
> - `S2 = C:\Users\Owner\AppData\Local\Temp\claude\s\926334093183\scratchpad` (main session; I used its tools)

## 1. Tools and scripts

| Tool | Where | What it does | Parameters / usage |
|---|---|---|---|
| `spike2-build-local.ps1` | S1 | My copy of main's `spike2-pipeline.ps1` with the cabinet copy removed. Downloads Stern SPIKE 2 cards one at a time (resumable `curl -C -` loop, 60 tries), checks the zip holds one `.sdcard.raw`, builds the VPMU ROM set into `F:\Spike2\roms-<Lane>` | `pwsh -File spike2-build-local.ps1 -Lane D -ListFile laneD.txt`. List file = one path per line, relative to `https://f002.backblazeb2.com/file/gamecode/` (e.g. `rush_37_1.19.0_…/rush_le-1_19_0.Release.16G.sdcard.raw.zip`). Lane = a separate output folder, so parallel lanes never see each other's sets |
| VPMU `Build-RomSet.ps1` | `S2\vpmu-zip\VPMU-v1.2.16-windows-x64\rom-builder\Build-RomSet.ps1` | Ships with VPMU 1.2.16. Builds `<set>.zip` from a SPIKE 2 `.sdcard.raw.zip` and checks CRCs | Called by the pipeline with the card path and output dir |
| `spike1-pipeline.ps1` | S1 | Same download loop for SPIKE 1 `.iso.zip` cards into `F:\Spike1\cards`, then builds into `F:\Spike1\roms` | `-ListFile spike1-list.txt`. List = full URLs (e.g. `https://f002.backblazeb2.com/file/gamecode/WN-1_55.iso.zip`) |
| `Build-Spike1RomSet.ps1` | `F:\Spike1\builder\` (copied from vpinball/pinmame master `99c28a4ae`, `scripts/spike1/`; also `Make-Spike1RomDef.ps1`, `Build ROM set.cmd`) | Reads the ext3 game partition straight out of the `.iso.zip` (no temp copy), writes a **stored** `<set>.zip`, checks every CRC. Also handles `.spk` update packages | `-Image <card.iso.zip> -OutDir <dir>`. With no `-Image` it opens a window |
| `vpmu-patcher.exe` 0.2.12 | `S2\vpmu-patcher\x\vpmu-patcher\vpmu-patcher.exe` (source `S2\vpmu-patcher-src`) | Converts a table to VPMU, writing a copy | `table [-o OUT] [--set SET] [--map MAP] [--rom ROM.zip] [--modsol] [--link-dmd] [-n] [--script-out F] [-f]`. `-n` = dry run |
| `Apply-Spike2Fixes.ps1` | S1 | Standard post-conversion script fixes, read and written byte-exact as **Latin-1**. **Needs `pwsh` 7** (`[Text.Encoding]::Latin1`); Windows PowerShell 5 fails with "Value cannot be null. Parameter name: encoding" | `pwsh -File Apply-Spike2Fixes.ps1 -In <conv.vbs> -Out <final.vbs>`. Steps in §5 |
| `apply-directflip.ps1` | S2 | Main session's direct-flip patch. Called by Apply-Spike2Fixes | `-File <vbs>`. Writes `<vbs>.pre-directflip` |
| `dump_script.py` | S2, run with `S2\venv-vpmu\Scripts\python.exe -I` | Dumps a `.vpx`'s embedded script | `dump_script.py <table.vpx> <out.vbs>` |
| `trace_rush.py` | S1 | One-off: traced the Rush "map does not fit: substring not found" to `lamp_script` `order.index` on `rgb: "WRB"` | Debug only |
| VP Universe DIF Patcher | `F:\Spike1\tools\VP Universe DIF Patcher.exe` | Applies a VPU `.dif` to a base `.vpx` | GUI only. See §2.5 |

Local maps:
- `F:\Spike2\maps\pad\*.shadow.json`: PAD's community maps. They match PAD's GitHub by blob SHA; the source is in `SOURCE.txt`.
- `F:\Spike2\maps\guardians_le.no-rwb.shadow.json`, `rush_le.no-rwb.shadow.json`: local copies with the non-RGB `rgb` lamp orders removed (§4).
- `F:\Spike2\maps\vpxshadow.py`: from main **[unverified: I didn't use it]**.

## 2. Download routes

### 2.1 Stern cards (Backblaze)
- Direct from `https://f002.backblazeb2.com/file/gamecode/<path>` with `curl -L --fail -C -`.
- Stern's site shows a EULA tick. **I ticked it only with Gary's explicit OK, card by card.** Approved cards: Rush LE, GB LE 1.17, Primus 1.03, Pabst 1.01, WN 1.55, Godzilla Pro 1.17, Star Wars Pro 1.31.
- **At most 2 Stern card downloads at once** (Gary's rule). Other downloads can run in parallel.
- Measured 2026-12-19: SERVER's total ≈ 11 MB/s, but Backblaze slowed to 0.5–1.5 MB/s per connection. The Rush 1.19 card is 10.19 GB.
- Cards are kept: `F:\Spike2\cards`, `F:\Spike1\cards`, and (copied by main) `\\virtualpin\d$\Spike2\cards`.

### 2.2 vpuniverse
- Use Gary's signed-in Brave (Claude in Chrome) and the `vpuniverse-downloader` skill pattern. Worker notes: `F:\Spike2\vpu\VPUNIVERSE-WORKER.md`.
- Downloads go to `F:\Spike2\vpu\vpuniverse-downloads`. Manifests: `F:\Spike2\vpu\vpuniverse-manifest.csv`, `spike2-crawl.tsv`.
- Some authors link out to **Google Drive**. One 232 MB `.vpx` showed Drive's "can't scan for viruses" page; it's a data file, so I took it.

### 2.3 vpforums
- Gary must be **signed in** in Brave. Signed out, the file page shows "no permission".
- Flow: file page → green **Download** → disclaimer **Agree & Download** → per-file **Download** links → files land in `%USERPROFILE%\Downloads`.
- The page sits behind a Cloudflare "Just a moment…" check, which clears by itself in about 5 s.
- Example: JP's Deadpool 7.0.2 = `showfile=15967`.

### 2.4 MEGA
**I did not use MEGA.** No route or steps from this session.

### 2.5 VPU `.dif` patches (desktop-only step)
- VPU "remix" uploads are a `.dif` against a base table. Built with **VP Universe DIF Patcher** (GUI, no CLI found).
- Steps:
  1. Original table → Browse → base `.vpx`.
  2. Patch file → Browse → `.dif`.
  3. Output folder field (defaults to `mods`, relative).
  4. **Apply Patch**.
  5. Output name = the `.dif` name with `.vpx`.
- **Desktop-only:** it can't be run over Remote Control. Computer use has to be approved on SERVER (`request_access` with the running exe name `vp universe dif patcher.exe`; the display name doesn't resolve).
- Even approved, background clicks and typing were refused for minutes ("user is pressing keys"). Gary did the last two clicks.
- Workaround that helped: copy the `.dif` next to the base table, so the file dialog already shows it.
- Done 2026-12-20: Whoa Nellie 2.1.4 → `F:\Spike1\tables\x_wn\patched\…v2.1.4.vpx` (77,283,328 bytes; base 77,230,080).
- Skipped: BKSOR TFC and Deadpool Wolverine remixes. Same patcher; nobody was at the desk.

## 3. ROM sets built (all CRCs matched; all on the cabinet in `Tables\pinmame\roms`)

| Set | Game | Platform | Size |
|---|---|---|---|
| rush_119h | Rush LE 1.19 | SPIKE 2 / VPMU | 10,667 MB |
| godzilla_117 | Godzilla Pro 1.17 | SPIKE 2 | 5,972 MB |
| swars_131 | Star Wars Pro 1.31 | SPIKE 2 | 4,528 MB |
| gbust_117h | Ghostbusters LE 1.17 | SPIKE 1 | 1,148 MB |
| primus_103 | Primus 1.03 | SPIKE 1 | 676 MB |
| pabst_101 | Pabst Can Crusher 1.01 | SPIKE 1 | 925 MB |
| wnbjm_155 | Whoa Nellie 1.55 | SPIKE 1 | 267 MB |

Copies to the cabinet were checked by SHA-256. ROM lookup checks the `pinmame\roms` folder beside the tables first.

## 4. Map selection and the patcher

1. **Native VPMU table** (it already calls VPMU): no conversion, just the §5 start-line check.
2. **Built-in map**: the patcher picks it by itself (e.g. `deadpool_pro.shadow.json` was chosen for Deadpool 7.0.2). A **dry run** first is mandatory:
   ```
   vpmu-patcher.exe -n --rom "<Tables>\pinmame\roms\dpool_116.zip" "<table>.vpx"
   ```
   Switch-*name* warnings (map wording ≠ ROM wording) are harmless when the numbers match. "The table has no light named X" = that light won't light.
3. **PAD community map**: `--map F:\Spike2\maps\pad\<game>.shadow.json`.
4. Real run:
   ```
   vpmu-patcher.exe [--map M] --rom <set.zip> -o "<out>\<Name> VPMU.vpx" --script-out "<out>\<Name> VPMU.conv.vbs" "<table>.vpx"
   ```
   It also writes `<Name> VPMU.nix` (the LCD ScoreView layout). Then run Apply-Spike2Fixes on `.conv.vbs` → `<Name> VPMU.vbs` (a sibling `.vbs` overrides the table's script).

Rules learned:
- The patcher **refuses `.vpxmap.json`** maps and **SPIKE 1** maps. Only `.shadow.json` maps work.
- The patcher **crashes** on lamp `rgb` orders that aren't a permutation of "RGB" ("WRB", "RWB"; error "map does not fit: substring not found"). Fix: a local map copy with those `rgb` fields removed. Cost: the GI stays one colour (Guardians, Rush).
- A map made for version N usually fits N+0.0.1 of the same table (Deadpool 7.0.1 map → 7.0.2), but **always dry-run**.

## 5. Script fixes applied to every map-converted table (Apply-Spike2Fixes.ps1)

1. Replace `LoadVPMALT "", "spike2.vbs", 3.61` with
   `Set Controller = CreateObject("VPMU.Controller") : Controller.GameName = cGameName ' 2026-12-19: …`.
   - Avoids the "script out of date" notice.
   - **Skipped** when the table defines its own `Sub LoadVPMALT` (Munsters, Star Wars Pro llyrric). Those got the Munsters 1.05 block by hand instead: the VPMU start, an explicit `B2S.Server` start, and `B2SController.TableName = ActiveTable.FileName` after each `B2SController.B2SName = B2ScGameName`.
2. Comment out a second `ExecuteGlobal GetTextFile("VPMKeys.vbs")`. VPMU's system script already loads it, and a second load raises "Can't open VPMKeys.vbs".
3. Add `If KeyCode = MechanicalTilt Then vpmNudge.DoMechTilt` as the first line of the generated `Table1_KeyDown`, which never calls `vpmKeyDown`. It warns if there's no `vpmNudge.TiltSwitch`.
4. Direct flip (`apply-directflip.ps1`), only when `SolCallback(GameOnSolenoid) = "vpmNudge.SolGameOn"` is present.

Exceptions:
- Built-in **vpxmap** Godzilla conversions use the core KeyDownHandler, so they need only fix 1.
- Bond tables also need `If KeyCode = LockBarKey Then Controller.Switch(100) = True/False` after the PlungerKey lines (lockbar = action button).
- Hand fixes after main's attract-mode check:
  - Guardians JoeShmoee Mod had dropped `Dim PuPlayer`. Added `Dim PuPlayer : Set PuPlayer = New PadNoPuP` (backup `.vbs.pre-pupfix`).

Always write `.vbs` as **Latin-1**: saving as ASCII silently turns non-ASCII characters into "?".

## 6. SPIKE 1 tables ("add a new emulator platform", worked example)

**Finding:**
- VPX's **own PinMAME plugin** (`Z:\Visual Pinball\plugins\pinmame\pinmame64.dll`) already contains `spike1.c` (gbust_117h, kiss15_141h, got_137h, …).
- The cabinet's VPinMAME COM 3.6.0.1227 does **not**.
- So SPIKE 1 runs by switching that plugin on **per table**. When on, it takes over `VPinMAME.Controller`.

Per table, next to the `.vpx` (all named like the table):

- **`.ini`**:
  ```ini
  [ScoreView]
  ScoreViewOutput = 1
  [Plugin.Nixie]
  Enable = 1
  [Plugin.PinMAME]
  Enable = 1

  [Player]
  GfxBackend = Direct3D12
  ```
  `GfxBackend = Direct3D12` was added later from main's jitter finding. The backup without it is `.ini.pre-d3d12`.
- **`.nix`** (ScoreView layout, 128x32 DMD):
  ```
  # <set>: Stern SPIKE 1 128x32 DMD, drawn by VPX's PinMAME plugin

  - ScoreView
  	Width: 1280
  	Height: 320
  	Fit: Contain

  	Visuals:
  		- DMD:
  			Src: ctrl://default/display
  			Rect: [0,0,1280,320]
  			Style: Neon Plasma
  			Size: [128, 32]
  ```
  128x32 is verified for GB, Primus and Pabst. **[unverified for Whoa Nellie]**: same layout copied, not yet seen on screen.
- **`.directb2s`**.
- The table script must use `cGameName = "<set>"` and `LoadVPMALT "", "spike1.vbs", …`. The system script `Z:\Visual Pinball\scripts\spike1.vbs` is already on the cabinet.
- Music for the MW Mods goes in `Z:\Visual Pinball\Music\primus` and `\pabst`.

Tables done:
- GB LE CakeLancelot 1.3.
- Primus MW Mod 1.4.
- Pabst MW Mod 1.4.
- Whoa Nellie 2.1.4 via `.dif` (2026-12-20).

Known: GB music and speech can be quiet. Slimer calibration sometimes says ERROR, and a second run passes. **[from reports, not seen by me]**

General recipe for a new platform:
1. Find which runtime already has the system: the VPX plugin DLLs, VPinMAME, a separate runner.
2. Confirm the ROM-set format and get its builder.
3. Find the system `.vbs`.
4. Switch the plugin on per table in its `.ini`, so other tables are untouched.
5. Write a display layout (`.nix`).
6. Prove it on one table before doing more.

### UnSpike / spike2-vpx (researched, **not installed or tried**)
Details and links are in `_research/missed-tables-analysis.md` §1–2.
- **UnSpike** (github `mGGk-fr/unspike-emulator`, 1.2.0 stable / 1.3.0-beta.2 on 2026-12-18):
  - It has its own runner and its own `UnSpike.Controller`. It runs **raw card images by MD5** (no ROM-set build).
  - Tables need UnSpike's own maps (19 titles).
  - It's the only route today for **TMNT Pro** (`turtles_pro-1_59_0` + the 2.86d table). Rush LE `rush_le-1_19_0` "Runs" per its README.
  - Adding it would mean a second SPIKE 2 stack beside VPMU: install, a per-table controller, its maps.
  - **[unverified]**: how it coexists with VPMU and Popper.
- **spike2-vpx** (github `ajbergh/spike2-vpx`, 0.8.5 stable / 0.9.0-beta2 prerelease 2026-12-17):
  - It uses UnSpike's engine since 0.8.0 and bundles vpmu-patcher plus PAD's TMNT maps.
  - **[unknown]**: whether it can turn `turtles_pro.vpxmap.json` into a VPMU table.
- **SPIKE 3: not for us** (UnSpike's README says the cards are encrypted). Corrected 2026-12-22, was "runs nowhere": one program, PAD,
  has run it since 2026-11-11, only with the key of a machine the user owns. VPMU, UnSpike and PinMAME don't. Why we don't build on it: `../platforms.md`.

## 7. B2S entries I added (`Tables\B2STableSettings.xml`)

- Added `rush_le`, `JP30LE`, `godzillabwpup`, `nightmarebc`. Each is a clone of the `godzilla` entry, which has `HideB2SDMD=1` so the backglass DMD doesn't cover the LCD.
- Backup: `B2STableSettings.xml.pre-tables-session-20261219`. Verified additions only (51 lines).
- Deadpool 7.0.2 reuses the existing `jpsdeadpool` entry.
- Rule: the entry name = the table's `B2ScGameName`.

## 8. Launchers (`Z:\Visual Pinball\Spike2\Play <Game> [VPMU|Spike1].bat`)

```bat
@echo off
rem <platform>: <table + version + source>. Same exe and arguments Popper uses.
cd /d "C:\Visual Pinball"
start "" VPinballX_BGFX64_BH.exe "C:\Visual Pinball" -minimized -play "D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\<name>.vpx"
```

- Write them ASCII.
- Paths are cabinet-local (`C:`/`D:`). From SERVER the Tables folder is `\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables`.
- `TEST …` launchers in that folder belong to main's flipper and jitter tests, not to tables.
- Popper is untouched; none of these tables are in Popper.

## 9. TEST-GUIDE.md and setup-log.md (`Z:\Visual Pinball\Spike2\`)

**TEST-GUIDE:**
- One row per launcher: # · Launcher · Game code · What it is · Watch for.
- Numbers are never reused. A retired table keeps its row, marked **Retired** with the reason (#21).
- Batches get their own section with a date.
- SPIKE 1 has its own table.
- Anything that needs Gary goes in a "Waiting on you" list, removed when done.
- Check after editing: every `*.bat` (except `TEST …`) appears in the guide, and every launcher's `-play` path exists. I ran this on 2026-12-20: 32/32.

**setup-log:**
- Append-only, a dated heading per batch.
- Lists every file added or changed, the source, each backup name, how it was verified (SHA-256), and how to undo it.

## 10. Attract-mode check (run by **main**, not me)

- Main launched each new table, waited for attract mode, and read startup errors and `vpinball.log`.
- Batch 2: all 15 started on D3D12 with their ROMs running. Two errors: Guardians JoeShmoee `PuPlayer` (fixed, §5) and HauntFreaks Godzilla `K9` (retired).
- Whoa Nellie Spike1 (07:05) and Deadpool jpsalas 7.0.2 (07:24) passed on 2026-12-20: D3D12, ROM running, 0 script errors.
- Rule: **don't launch anything on the cabinet while another session is testing there.** Ask first.

## 11. Retiring a table

- Move the `.vpx` and its siblings (`.vbs/.ini/.nix/.directb2s/.ini.pre-*`) **and** its launcher to `Z:\Visual Pinball\Spike2\retired\`.
- Never delete.
- Mark the TEST-GUIDE row Retired with the reason, and log it in setup-log.
- An upgrade (Aerosmith 1.01 → 1.02 VR) retires the old build the same way.
- Before moving anything, check whether another session has just changed that table's files. I wrongly moved JP 1.2.1 while main had set its `.ini` to D3D12, then restored it.

## 12. Decision rules I used

- **"All versions" (Gary):** every distinct table build per game, but only the newest of each line, never older builds of the same line.
- **Skip VR-only builds** (Ahr1man Godzilla 3.1, Munsters VR). The cabinet is not VR. A "with VR" build that also plays on desktop (Aerosmith 1.02) is fine.
- **Skip large PuP bundles** (Godzilla Dual PuP 7.7 GB, JAWS GtecArcade 3.4 GB). PuP-only extras are big and the table runs without them. Tables that call PuP get `PadNoPuP` stubs.
- **`.vpxmap.json` vs `.shadow.json`:** only shadow maps go through vpmu-patcher. vpxmap tables (built-in Godzilla) are handled by the patcher's own built-in map path.
- **A table whose script references objects it doesn't have** (HauntFreaks `K9`): retire it, don't patch around it.
- **A table needing the VPU patcher, a login, or a EULA:** put it on the "Waiting on you" list. Don't guess around it.
- **Same-size file already on the cabinet:** compare SHA-256 before calling it a duplicate. Deadpool `[JP 2026-v7]_.vpx` was the same size as 7.0.2, but a different hash.

## 13. Open items

- Whoa Nellie backglass: does it have a DMD area covering the display? **[unverified]**
- Optional: a real Godzilla Pro / NBC backglass. The Godzilla Pro B2S is in `.B2SPro` format, unused.
- BKSOR TFC and Deadpool Wolverine VPU remixes: need the DIF patcher at the desk.
- Copy the S1/S2 scripts out of temp into the skill before they're cleaned up.
