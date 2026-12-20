# How a modern table works on the cabinet

Read this when Gary asks "how does this work", when a step fails and you need to know which layer is wrong, or before
touching a layer you haven't touched this session.

## Contents
1. The pipeline (one Stern SPIKE 2 table, end to end)
2. The other platforms (Chicago Gaming remakes, SPIKE 1)
3. Where the files live (OneDrive vs cabinet C:)
4. Maps: who writes them and why they break

## 1. The pipeline

A real Stern SPIKE 2 machine is a Linux computer running the game from an SD card, talking to node boards that read
switches and fire coils and lights. Each layer below stands in for one part of that.

| # | Layer | What it is | Made by / with |
|:--|:--|:--|:--|
| 1 | **SD card** | Stern's published card image for one game and code version (`<game>-<ver>….sdcard.raw.zip`) | Stern's SD-card page, downloaded from its Backblaze links |
| 2 | **ROM set** | A zip of the card files the emulator needs, every CRC checked (e.g. `rush_119h.zip`; `h` = LE) | VPMU's `rom-builder\Build-RomSet.ps1` on SERVER (`scripts/spike2-pipeline.ps1`) |
| 3 | **Emulator** | VPMU, a VPX plugin that runs the real Stern code; acts as the machine's computer | `%APPDATA%\VPinballX\10.9\plugins\vpmu\` on the cabinet |
| 4 | **Table** | A VPX table for the game. Most are "tributes" with their own scripted rules, not the real code | vpuniverse / vpforums authors |
| 5 | **Map + patcher** | A JSON map says which table object is which switch/coil/light. `vpmu-patcher` rewrites the table so all of it talks to VPMU, and writes `<name> VPMU.vpx` plus a `.nix` | stenou's vpmu-patcher; maps from stenou, PAD, or hand-written (section 4) |
| 6 | **Script fixes** | A same-named `.vbs` beside the table: VPX runs it instead of the embedded script. Our fixes live there | `scripts/Apply-Spike2Fixes.ps1`, `references/script-fixes.md` |
| 7 | **Display** | VPMU produces the LCD picture; the Nixie plugin draws it in VPX's score window on the L156 screen. Per-table `.nix` layout + `.ini` (`ScoreViewOutput = 1`, `[Plugin.Nixie] Enable = 1`, `GfxBackend = Direct3D12`) | patcher writes the `.nix`; we write the `.ini` |
| 8 | **Backglass** | `.directb2s` beside the table, shown by B2S Server on the LG screen. `B2STableSettings.xml` entry with `HideB2SDMD=1` so B2S's own DMD doesn't cover the LCD. `ScreenRes.txt` says which screen (`@3840`, by position, since a driver update renumbered displays) | vpuniverse backglass authors |
| 9 | **Launcher** | `Play <Game> VPMU.bat` in `C:\Visual Pinball\Spike2`: same exe and arguments Popper uses | us |

A **native VPMU table** (Star Wars LE TFC, Jurassic Park Haz MOD) already calls VPMU: it skips layer 5 and needs only the
start-line check in layer 6.

## 2. The other platforms

- **Chicago Gaming remakes** (Medieval Madness, Monster Bash, Attack from Mars): VPMU emulates them too. ROM sets come
  from CGC's update installers (`mmr_300`, `mbr_103`, `afmr_100`), not Stern cards. The VPW tables only had their controller
  swapped to VPMU (no map). Display: `.nix` with a 1280x320 `Screen` from `ctrl://VPMU/display?id=0` (the remake's colour
  DMD is a video picture). No B2S entry: the WPC names (`mm_109b`, …) are shared with Gary's original tables. A new remake
  opens its service menu on first boot: leave it once with a service button, the setting sticks.
- **SPIKE 1** (Ghostbusters LE, Primus, Pabst Can Crusher, Whoa Nellie): VPMU is not involved. VPX's own PinMAME plugin
  (shipped inside the fork's builds) already has `spike1.c`; the cabinet's VPinMAME COM does not. Each table switches the
  plugin on in its own `.ini` (`[Plugin.PinMAME] Enable = 1`), so classic tables keep VPinMAME. ROM sets are built from
  Stern's `.iso.zip` cards with vpinball/pinmame's `Build-Spike1RomSet.ps1`. Display: `.nix` with a 128x32 `DMD` from
  `ctrl://default/display`. The table script uses `cGameName = "<set>"` and `LoadVPMALT "", "spike1.vbs", …`
  (`C:\Visual Pinball\scripts\spike1.vbs` is on the cabinet). See `references/platforms.md`.

## 3. Where the files live

Godzilla as the example (every table has the same shape). Measured 2026-12-20.

```
D:\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables\      ← OneDrive (from SERVER: \\virtualpin\d$\OneDrive\...\Tables)
├── <Name> VPMU.vpx            the patched table (patcher output)
├── <Name> VPMU.vbs            sibling script VPX runs instead of the embedded one (our fixes)
├── <Name> VPMU.ini            per-table settings: ScoreView, Nixie, Direct3D 12 (Spike 1: + PinMAME plugin)
├── <Name> VPMU.nix            score-window layout (LCD / DMD)
├── <Name> VPMU.directb2s      backglass
├── <Name> VPMU.*.pre-*        our backups (safe to delete once a table is confirmed)
├── B2STableSettings.xml       shared: per-game B2S options (HideB2SDMD for VPMU tables)
├── cache\<table name>\        VPX texture cache (rebuilt automatically)
└── pinmame\
    ├── roms\<set>.zip         ROM sets (SPIKE 2 sets measured 4.5-10.7 GB; shared by every build of a game)
    ├── nvram\<set>.nv         saved machine state: settings, high scores, audits
    └── cfg\

Cabinet C: (not OneDrive)
C:\Visual Pinball\                              (from SERVER: Z:\Visual Pinball\)
├── VPinballX_BGFX64_BH.exe (+ GL, DX9)         the player, deployed from CI by deploy-vpx
├── plugins\ (nixie, pinmame, b2s, …)           plugins shipped with VPX
├── scripts\ (core.vbs, VPMKeys.vbs, spike1.vbs, …)
├── B2SBackglassServer\ScreenRes.txt            backglass screen (@3840)
├── Music\<game>\                               music for some MW Mods (Primus, Pabst)
└── Spike2\  Play … .bat, TEST-GUIDE.md, setup-log.md, retired\
C:\Users\Owner\AppData\Roaming\VPinballX\10.9\   (Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\)
├── VPinballX.ini                               global settings (Direct3D 11, keys incl. Mapping.Lockbar, screens)
├── plugins\vpmu\ (plugin.cfg holds its version)
└── vpinball.log
D:\Spike2\cards\                                Stern cards archived on the cabinet (outside OneDrive)

SERVER working folders
F:\Spike2\  cards, roms-<lane>, maps\pad (PAD maps + SOURCE.txt), maps\*.no-rwb.shadow.json, tables\<job>\out, vpu\ (vpuniverse manifests + downloads), cgc\, presentmon\
F:\Spike1\  cards, roms, builder\ (Build-Spike1RomSet.ps1 …), tables\, tools\VP Universe DIF Patcher.exe
```

Two consequences worth telling Gary:
- Extra builds of a game cost only the `.vpx` and small files: the ROM set is shared (Nightmare Before Christmas is the
  exception: it runs the Godzilla **Pro** set `godzilla_117`).
- Backing up only OneDrive is not enough to play again: VPX, VPMU and the global ini live on C:.

## 4. Maps

A map is a JSON file: "this trigger is switch 42, this kicker is that coil, this light is that LED". It is written against
**one table's object names**. Three sources:

1. **stenou** (vpmu-patcher's author) ships built-in maps in the patcher's `maps\` folder. Checked 2026-12-19: Deadpool Pro,
   Foo Fighters Pro, Godzilla LE (a `.vpxmap.json`), Godzilla Pro, John Wick Pro, Jurassic Park LE, Star Wars LE, Sword of
   Rage LE. The patcher picks a built-in map by itself from the table's `detect` words.
2. **David Vanderburgh's PAD repo** (`github.com/davidvanderburgh/pinball-asset-decryptor`, `tools/spike2_emu/vpx`): the
   larger community set, local copy in `F:\Spike2\maps\pad\` with `SOURCE.txt`. Pass with `--map`.
3. **Hand-written**, following vpmu-patcher's `MAPS.md`: list the machine's switches/coils/lamps from the ROM set, then match
   each to an object name in the VPX editor. Most work; start with "start a game and serve a ball".

Why a map breaks: the table author renames or removes an object the map names (HauntFreaks Godzilla 3.0 had no right
scoop kicker `K9`, so the Godzilla map could not fit). So any new table version or other author's build needs a dry run.

Patcher limits learned (vpmu-patcher 0.2.12, 2026-12-19):
- Only `.shadow.json` maps via `--map`; it refuses `.vpxmap.json` (TMNT's only maps) and SPIKE 1 maps.
- It crashes with "map does not fit: substring not found" on lamp `rgb` orders that aren't a permutation of `RGB`
  (`RWB`, `WRB`). Workaround: a local map copy without those `rgb` fields (`F:\Spike2\maps\*.no-rwb.shadow.json`); cost: that
  GI stays one colour (Guardians, Rush).
- Switch-name warnings are harmless when the numbers match; "the table has no light named X" means that light stays dark.
