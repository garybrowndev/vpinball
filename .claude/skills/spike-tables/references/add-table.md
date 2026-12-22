# Add, update or retire a table (the full recipe)

Used by: brand-new game, new build of a game Gary has, author's new version of a table he has, new ROM set version.
Each intent in SKILL.md says which steps it needs. Steps are in order; each ends with a check.

## Contents
0. Decide (is it worth it, which route)
1. Get the pieces (card, table, backglass, map)
2. ROM set
3. Convert the table
4. Script fixes
5. Settings, layout, backglass
6. Copy to the cabinet
7. Launcher, TEST-GUIDE, setup-log
8. Load check, then Gary's test
9. Retire a table

## 0. Decide

Ask (AskUserQuestion) only what the files can't tell you. Decision rules used so far (Gary, 2026-12-19/20):
- **"All versions"** means every distinct table build of a game, but only the newest of each line, never older builds.
- **Skip VR-only builds** (the cabinet is not VR). A "with VR" build that also plays on desktop is fine (Aerosmith 1.02 VR).
- **Skip multi-GB PuP-pack bundles** when the table runs without them; tables that call PuP get `PadNoPuP` stubs.
- **Map type:** only `.shadow.json` maps go through `--map`. A game whose only maps are `.vpxmap.json` (TMNT) can't be
  converted this way: see `references/platforms.md` (UnSpike / spike2-vpx).
- **Platform:** VPMU must list the game and code version (its `src/spike2/README.md` supported-sets list). SPIKE 1 goes through
  PinMAME, not VPMU. SPIKE 3 (2025 on): don't add one, see `references/platforms.md`.
- **Anything needing Gary** (a site login, a EULA tick, the VPU DIF patcher, a desktop click): put it on the "Waiting on you"
  list in TEST-GUIDE and carry on with the rest. Don't guess around it.
- **Same-size file already on the cabinet:** compare SHA-256 before calling it a duplicate.

## 1. Get the pieces

See `references/downloads.md` for each route (Stern cards, vpuniverse, vpforums, MEGA, Google Drive, VPU `.dif`).
- **Card** (only if the ROM set isn't on the cabinet yet: check `Tables\pinmame\roms\<set>.zip`).
- **Table**: newest of its line. Unzip into `F:\Spike2\tables\<job>\` (SPIKE 1: `F:\Spike1\tables\x_<game>\`).
- **Backglass**: the table page usually links one; vpuniverse backglass pages otherwise. Prefer one made for that table.
- **Map**: built-in (patcher picks it) → PAD `F:\Spike2\maps\pad\<game>.shadow.json` → hand-written. Native VPMU tables need none.

## 2. ROM set

SPIKE 2 (VPMU), on SERVER's local disk, never straight onto the cabinet share (that once hung):
```
pwsh -File scripts/spike2-pipeline.ps1 -Lane D -ListFile laneD.txt -Builder "<VPMU zip>\rom-builder\Build-RomSet.ps1" [-LocalOnly]
```
- List file: one card path per line, relative to the Backblaze base the Stern links point to.
- Use the `rom-builder` from the **same VPMU version** the cabinet runs (`plugin.cfg`); the cabinet copy is
  `Z:\Visual Pinball\VPMU\rom-builder\Build-RomSet.ps1`.
- Without `-LocalOnly` it copies the set to `Tables\pinmame\roms` and the card to `\\virtualpin\d$\Spike2\cards`, both SHA-256 checked.
- Run with `run_in_background`; at most two Stern downloads at once (two lanes).
- Check: the builder reports every CRC matched; "sha256 match: True" for both copies.

SPIKE 1: `pwsh -File scripts/spike1-pipeline.ps1 -ListFile spike1-list.txt` (full `.iso.zip` URLs), builder
`F:\Spike1\builder\Build-Spike1RomSet.ps1` (from vpinball/pinmame `scripts/spike1/`). Copy the set yourself and SHA-256 it.

CGC remakes: ROM sets come from CGC's own update installers (`F:\Spike2\cgc\`), built as VPMU documents for CGC.

## 3. Convert the table

vpmu-patcher (stenou). Keep the exe somewhere durable (e.g. a new `F:\Spike2\tools\vpmu-patcher\`), not a scratchpad: on 2026-12-20 the only
copy was in a session scratchpad (`…\Temp\claude\s\926334093183\scratchpad\vpmu-patcher\x\vpmu-patcher\`). Download from its
GitHub releases and compare the zip's SHA-256 with GitHub's digest.

1. **Dry run first, always** (a map made for version N usually fits N+0.0.1, but not always):
   ```
   vpmu-patcher.exe -n [--map <map>] --rom "<Tables>\pinmame\roms\<set>.zip" "<table>.vpx"
   ```
   Harmless: switch-*name* warnings when the numbers match. Means a dark light: "the table has no light named X".
   Fatal: "map does not fit". If it says `substring not found`, the map has a non-RGB lamp `rgb` order: make
   `F:\Spike2\maps\<game>.no-rwb.shadow.json` without those `rgb` fields (that GI goes one colour) and tell Gary.
2. **Real run**, writing the script out for the fixes:
   ```
   vpmu-patcher.exe [--map <map>] --rom <set.zip> -o "<out>\<Name> VPMU.vpx" --script-out "<out>\<Name> VPMU.conv.vbs" "<table>.vpx"
   ```
   It also writes `<Name> VPMU.nix`. The original table is untouched. `--set` defaults from the table or map.
   Write the script to a `.conv.vbs` name: the patcher refused `--script-out` as the sibling `<Name> VPMU.vbs` itself.
3. **Naming**: `<Game> (Stern <year>) <author/version> VPMU` (SPIKE 1: `… Spike1`). The `.vpx` and all siblings share it.
4. Native VPMU tables: skip conversion; dump the script with `scripts/dump_script.py` and only apply fix 1.

## 4. Script fixes

`pwsh -File scripts/Apply-Spike2Fixes.ps1 -In "<Name> VPMU.conv.vbs" -Out "<Name> VPMU.vbs"`, then the hand fixes its
output asks for. All details: `references/script-fixes.md`.

## 5. Settings, layout, backglass

- `.ini`: start from the table author's `[TableOverride]` view if the table shipped an `.ini`; add the block from
  `references/script-fixes.md` (ScoreView, Nixie, D3D12; SPIKE 1 also PinMAME).
- `.nix`: keep the patcher's. CGC remakes: 1280x320 `Screen`. SPIKE 1: 128x32 `DMD` from `ctrl://default/display`
  (examples in `references/platforms.md`). A `- DMD` visual needs `Size`.
- `.directb2s` + `B2STableSettings.xml` entry (HideB2SDMD=1) as in `references/script-fixes.md`.
- Music folders some MW Mods ship: `C:\Visual Pinball\Music\<game>`.

## 6. Copy to the cabinet

To `\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\` (and ROM sets to `pinmame\roms`).
Use `robocopy /J` for big files. **SHA-256 every copy** against the SERVER file. Before overwriting anything, check whether
another session changed it recently (LastWriteTime, setup-log): one session once moved a table whose `.ini` the other had
just changed.

## 7. Launcher, TEST-GUIDE, setup-log

Launcher `Z:\Visual Pinball\Spike2\Play <Game> [VPMU|Spike1].bat`, ASCII, cabinet-local paths:
```bat
@echo off
rem <platform>: <table + version + source>. Same exe and arguments Popper uses.
cd /d "C:\Visual Pinball"
start "" VPinballX_BGFX64_BH.exe "C:\Visual Pinball" -minimized -play "D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\<name>.vpx"
```
`TEST …` launchers in that folder belong to flipper/jitter experiments, not tables. Popper is untouched: none of these
tables are in Popper (that integration is Gary's own open item).

`TEST-GUIDE.md` (`Z:\Visual Pinball\Spike2\`): one row per launcher (# · Launcher · Game code · What it is · Watch for).
Never reuse a number; retired tables keep their row marked **Retired** with the reason. New batches get a dated section;
SPIKE 1 has its own table; anything waiting on Gary goes in "Waiting on you". After editing, check that every non-TEST `.bat`
is in the guide and every launcher's `-play` path exists.

`setup-log.md`: append-only, dated heading per batch. For every file added or changed: source, backup name, how it was
verified (SHA-256), and how to undo it. Also update `references/inventory.md` in this skill.

## 8. Load check, then Gary's test

1. Attract-mode load check (`scripts/smoke-tables.ps1`, `references/verification.md`): Direct3D 12, startup, ROM running,
   still alive, 0 script errors. Only when nobody is using the cabinet.
2. Gary's test at the cabinet through AskUserQuestion, one table at a time (`references/verification.md` checklist).
3. Fix what he reports, re-check, log.

## 9. Retire a table

Move the `.vpx`, every sibling (`.vbs/.ini/.nix/.directb2s/.pre-*`) **and** its launcher to `Z:\Visual Pinball\Spike2\retired\`.
Never delete. Mark the TEST-GUIDE row **Retired** with the reason, log it in setup-log, update the inventory. An upgrade
(Aerosmith 1.01 → 1.02 VR) retires the old build the same way. The ROM set stays (other builds share it).
