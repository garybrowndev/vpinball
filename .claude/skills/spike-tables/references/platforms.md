# Adding a new emulator platform

Use when a game can't go through VPMU: a new Stern era, TMNT, or another runner. The route survey (what each route plays,
2026-12-19) is `references/research/missed-tables-analysis.md` §2; don't redo it, re-check only the rows you act on.

## General recipe (how SPIKE 1 was added, 2026-12-19/20)

1. **Find a runtime that already has the system.** Check, in order: VPX's own plugins (`C:\Visual Pinball\plugins\*\`:
   grep the DLL or the pinned PinMAME source for the driver), VPMU's supported list, VPinMAME COM, then separate runners.
2. **Confirm the ROM-set format** and get its builder.
3. **Find the system `.vbs`** the tables load (`C:\Visual Pinball\scripts\`).
4. **Switch the runtime on per table** in the table's `.ini`, so every other table is untouched.
5. **Write the display layout** (`.nix`).
6. **Prove it on one table** with Gary before doing more.
7. Write it into this skill: a row in `inventory.md`, a section here, and any new fix in `script-fixes.md`.

## SPIKE 1 (done)

- Runtime: VPX's own PinMAME plugin (inside the fork's builds) has `spike1.c` (`gbust_117h`, `kiss15_141h`, `got_137h`, …).
  The cabinet's VPinMAME COM does not. With `[Plugin.PinMAME] Enable = 1` in a table's `.ini`, the plugin takes over
  `VPinMAME.Controller` for that table only.
- ROM sets: Stern `.iso.zip` cards (EULA tick, Gary's OK) → `scripts/spike1-pipeline.ps1` → vpinball/pinmame's
  `scripts/spike1/Build-Spike1RomSet.ps1` (local copy `F:\Spike1\builder\`, with `Make-Spike1RomDef.ps1` for code versions
  PinMAME has no set for yet, and `Build ROM set.cmd` for a GUI). It reads the ext3 game partition straight from the
  `.iso.zip`, writes a stored zip, checks every CRC, and also handles `.spk` update packages.
- Table script: `cGameName = "<set>"` and `LoadVPMALT "", "spike1.vbs", …`.
- `.ini`: ScoreView 1, Nixie on, PinMAME on, `GfxBackend = Direct3D12`.
- `.nix`:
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
- Some MW Mods ship music: `C:\Visual Pinball\Music\<game>`.
- Direct flip has not been applied: these scripts are the authors' own, not patcher-generated, so `apply-directflip.ps1`'s
  patterns don't match (inferred; flip latency on SPIKE 1 tables was not measured yet).
- Titles in PinMAME's `spike1.c` (2026-12-19): Transformers, Avengers, Spider-Man (The Pin editions), WrestleMania LE,
  Whoa Nellie, Pabst Can Crusher, Primus, KISS LE, Game of Thrones LE, Ghostbusters LE, Supreme, Heavy Metal.
  Which VPX tables exist for the rest: unknown (vpforums wasn't readable).

## UnSpike / spike2-vpx (researched, not installed)

- **UnSpike** (`github.com/mGGk-fr/unspike-emulator`): its own runner and `UnSpike.Controller`; runs raw card images by MD5
  (no ROM-set build); tables need UnSpike's own maps. The only route found for **TMNT Pro** (`turtles_pro-1_59_0` card + the
  2.86d remix table). Adding it = a second SPIKE 2 stack beside VPMU: install, per-table controller, its maps.
  Unknown: how it coexists with VPMU and Popper. Prove it on TMNT alone first.
- **spike2-vpx** (`github.com/ajbergh/spike2-vpx`): uses UnSpike's engine and bundles vpmu-patcher plus PAD's TMNT maps.
  Unknown whether it turns `turtles_pro.vpxmap.json` into a VPMU table.
- Third option for TMNT: hand-write a `.shadow.json` map (vpmu-patcher `MAPS.md`).

## SPIKE 3 (2025 on): we don't build on it (read 2026-12-22)

The cards are encrypted with a key kept in the machine. One program, PAD (Pinball Asset Decryptor), has run SPIKE 3 games on a PC
since 2026-11-11 and in Visual Pinball since 2026-11-25, by its author's own word, and only with the key of a machine the user
owns. VPMU, UnSpike and PinMAME don't, and no announced plan was found. Stern's licence covers use on one machine and bars defeating its
protection, and VPUniverse's rules forbid SPIKE 3 emulation content. So no SPIKE 3 table is added or built here.
Sources and signs to watch: `F:\Spike2\builder\next-titles\spike3.md` on SERVER.

## No PC route found (2026-12-19)

Jersey Jack, Barrels of Fun, Pinball Brothers and Dutch Pinball code. Pinball FX/FX3/M, Zaccaria, Future Pinball and the
FarSight games have no modern Stern tables: worth it only for their own libraries.
Off this list since 2026-12-22: VPMU 1.3.0 runs four of Spooky Pinball's and two of American Pinball's games, on Windows
([release notes](https://github.com/VPMUnleashed/vpmu/releases/tag/v1.3.0)). Not installed or tried here.
