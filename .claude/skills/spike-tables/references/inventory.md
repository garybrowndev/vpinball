# Inventory: modern tables on the cabinet

Snapshot read from the cabinet on 2026-12-20 (sibling files scanned; map and source from `setup-log.md` / `TEST-GUIDE.md`).
Re-scan before relying on it, and update it after every change. Re-scan command (read-only) in "How to refresh" below.

Columns: **ROM** = ROM set the table runs. **Route** = how it was made (Native = already VPMU; Built-in / PAD = map source;
Swap = controller swapped; PinMAME = SPIKE 1). **Fixes** in the sibling `.vbs`: S = VPMU start line, T = tilt bob,
F = direct flip, A/B/C/D = hand fixes (`script-fixes.md`). **D3D12** = `GfxBackend = Direct3D12` in its `.ini`.
Every table below has `.ini`, `.nix` and `.directb2s`. Launchers are in `Z:\Visual Pinball\Spike2`.

## Table A: what each table is

| # | Table (base name, `… VPMU` / `… Spike1` omitted) | ROM | Route |
|:--|:--|:--|:--|
| 1 | Godzilla (Stern 2021) limited edition 2.6 | godzilla_117h | Built-in (vpxmap) + `vpx-table-editor` recipe (EDIT build swapped in 2026-12-20) |
| 2 | Godzilla (Stern 2021) masonm 70th B&W 1.0.0 | godzilla_117h | Built-in (vpxmap), assumed + `vpx-table-editor` recipe (EDIT build swapped in 2026-12-20) |
| 3 | Godzilla Pro (Stern 2021) Nightmare Before Christmas 1.0.2 | godzilla_117 | Built-in godzilla_pro + `vpx-table-editor` recipe (EDIT build swapped in 2026-12-20) |
| 4 | Star Wars LE (Stern 2017) v0.93 VR TFC MOD | swars_131h | Native |
| 5 | Star Wars Pro (Stern 2017) llyrric Stern layout 2025-07-13 | swars_131 | PAD star_wars_pro |
| 6 | Jurassic Park LE (Stern 2019) v1.2.1 Haz MOD | jpark_116h | Native |
| 7 | Jurassic Park LE (Stern 2019) v1.3 Haz MOD | jpark_116h | Native |
| 8 | Jurassic Park 30th LE (Stern 2023) RebelB 2.0 | jpark_116h | PAD jurassic_park_30th_le |
| 9 | Jurassic Park LE (Stern 2019) marty02 Pro Le 4.02 | jpark_116h | Built-in |
| 10 | Black Knight Sword of Rage LE (Stern 2019) 0.94 | bksor_119h | Built-in |
| 11 | Iron Maiden Legacy of the Beast LE (Stern 2018) VPW 1.0.12 | iron_118h | Community map (PAD iron_maiden_le, assumed) |
| 12 | James Bond 007 Pro (Stern 2022) BOND 4.3 | jb007_106 | Community map (PAD james_bond_pro, assumed) |
| 13 | James Bond 007 Pro (Stern 2022) Timblo 1.10 | jb007_106 | PAD james_bond_pro |
| 14 | Deadpool Pro (Stern 2018) Color Rush 1.0.0 | dpool_116 | Community map (deadpool_pro) |
| 15 | Deadpool (Stern 2018) jpsalas 7.0.2 | dpool_116 | Built-in deadpool_pro |
| 16 | JAWS LE (Stern 2024) 50th Anniversary 3.2 | jaws_102h | Community map (PAD jaws_le, assumed) |
| 17 | JAWS LE (Stern 2024) Ext2k 50th 3.2 | jaws_102h | unknown (JAWS map, assumed) |
| 18 | The Munsters Pro (Stern 2019) 1.05 | munsters_128 | Community map (PAD munsters_pro, assumed) |
| 19 | The Munsters Pro (Stern 2019) burger PRO MOD 1.0.0 | munsters_128 | PAD munsters_pro_mod |
| 20 | The Munsters Pro (Stern 2019) Ejse83 LED 1.05 | munsters_128 | unknown (Munsters map, assumed) |
| 21 | Aerosmith Pro (Stern 2017) 1.02 VR | aero_116 | PAD aerosmith |
| 22 | Guardians of the Galaxy LE (Stern 2017) 2.1.1 | gotg_115h | PAD guardians_le, no-rwb copy |
| 23 | Guardians of the Galaxy LE (Stern 2017) JoeShmoee Mod 1.1.0 | gotg_115h | PAD guardians_le, no-rwb copy |
| 24 | Rush LE (Stern 2022) drhotwing Tribute 2.0.2 | rush_119h | PAD rush_le, no-rwb copy |
| 25 | Medieval Madness Remake (Chicago Gaming 2015) VPW 1.0.1 | mmr_300 | Swap |
| 26 | Monster Bash Remake (Chicago Gaming 2018) VPWmod 1.0 | mbr_103 | Swap |
| 27 | Attack from Mars Remake (Chicago Gaming 2017) g5k 1.3.11 | afmr_100 | Swap |
| 28 | Ghostbusters LE (Stern 2016) CakeLancelot 1.3 | gbust_117h | PinMAME |
| 29 | Primus (Stern 2018) MW Mod 1.4 | primus_103 | PinMAME |
| 30 | The Pabst Can Crusher (Stern 2016) MW Mod 1.4 | pabst_101 | PinMAME |
| 31 | Whoa Nellie! Big Juicy Melons (Stern 2015) v2.1.4 | wnbjm_155 | PinMAME (VPU .dif) |
| 32 | Elvira's House of Horrors (Stern 2019) Claude M1 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #36) |
| 33 | Elvira's House of Horrors (Stern 2019) Claude M2 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #38) |
| 34 | Elvira's House of Horrors (Stern 2019) Claude M3 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #39) |
| 35 | Elvira's House of Horrors (Stern 2019) Claude M3.1 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #40) |
| 36 | Elvira's House of Horrors (Stern 2019) Claude M4.1 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #41) |
| 37 | Elvira's House of Horrors (Stern 2019) Claude M4 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #42) |
| 38 | Elvira's House of Horrors (Stern 2019) Claude M5.2 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #43) |
| 39 | Elvira's House of Horrors (Stern 2019) Claude M6 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #44) |
| 40 | Elvira's House of Horrors (Stern 2019) Claude M6.1 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #45) |
| 41 | Elvira's House of Horrors (Stern 2019) Claude M6.2 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #46) |
| 42 | Elvira's House of Horrors (Stern 2019) Claude M6.5 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #47) |
| 43 | Elvira's House of Horrors (Stern 2019) Claude M6.7 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #48) |
| 44 | Elvira's House of Horrors (Stern 2019) Claude M6.8 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #49) |
| 45 | Elvira's House of Horrors (Stern 2019) Claude M6.9 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #50) |
| 46 | Elvira's House of Horrors (Stern 2019) Claude M6.10 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #51) |
| 47 | Elvira's House of Horrors (Stern 2019) Claude M6.11 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #52) |
| 48 | Elvira's House of Horrors (Stern 2019) Claude M7.1 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #53), first with artwork and backglass |
| 49 | Elvira's House of Horrors (Stern 2019) Claude M7.2 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #54), softer flippers, first with a full suite pass |
| 50 | Elvira's House of Horrors (Stern 2019) Claude M7.3 | ehoh_113h | Native, built by Claude (vpx-table-builder; launcher #55), slingshots as thick as drawn, stronger lit inserts |

Map sources: setup-log, TEST-GUIDE and the tables session's handoff. "assumed" = the notes name only "community map" or nothing; check the setup-log entry before re-patching.

## Table B: state and test status

| # | Fixes in .vbs | D3D12 | Load check | Gary tested |
|:--|:--|:--|:--|:--|
| 1 | S + editor recipe | yes | pass | pass (jitter fixed on D3D12; editor fixes passed 2026-12-20) |
| 2 | S + editor recipe | yes | pass | pass (2026-12-20, editor fixes) |
| 3 | S T F + action button + editor recipe (second version, 2026-12-22) | yes | pass (0 script errors, attract 143.9 fps, was 136.5) | pass (2026-12-22: arrows, GI and bones right) |
| 4 | S B | yes | Gary played | pass |
| 5 | S T F A | yes | pass | not yet |
| 6 | none (native start) | yes | Gary played | pass |
| 7 | none (native start) | yes | pass | not yet |
| 8 | S T F | yes | pass | not yet |
| 9 | S T F | yes | pass | not yet |
| 10 | S(A) T F C | yes | pass | pass (before direct flip) |
| 11 | S T F (VPMKeys) | yes | pass | pass (before direct flip) |
| 12 | S T F C | yes | pass | pass (before direct flip) |
| 13 | S T F C | yes | pass | not yet |
| 14 | S T F | yes | pass | pass (before direct flip) |
| 15 | S T F | yes | **not run** | not yet |
| 16 | S T F | yes | pass | pass (before direct flip) |
| 17 | S T F | yes | pass | not yet |
| 18 | S(A) T F | yes | pass (Gary played) | pass, 0/174 late flips |
| 19 | S(A) T F | yes | pass | not yet |
| 20 | S T F | yes | pass | not yet |
| 21 | S T F | yes | pass | not yet (1.01 passed) |
| 22 | S T F (VPMKeys) | yes | pass | pass (before direct flip) |
| 23 | S T F D | yes | pass after PuPlayer fix | not yet |
| 24 | S T F | yes | pass | not yet |
| 25 | none (no .vbs) | yes | Gary played | pass (DMD after .nix fix) |
| 26 | none (no .vbs) | yes | Gary played | pass |
| 27 | none (no .vbs) | yes | Gary played | partly: same setup as MM/MB, not confirmed separately |
| 28 | none (no .vbs) | yes | pass | not yet |
| 29 | none (no .vbs) | yes | pass | not yet |
| 30 | none (no .vbs) | yes | pass | not yet |
| 31 | none (no .vbs) | yes | pass | not yet; backglass DMD area unverified |
| 32 | none (script inside the .vpx) | yes | pass (2026-12-20 13:2x: D3D12, ROM running, 0 script errors) | pass (Gary, 2026-12-20: everything worked) |
| 33 | none (script inside the .vpx) | yes | pass (2026-12-20 ~2:50 PM) | Gary played it: "seemed fine" (2026-12-20) |
| 34 | none (script inside the .vpx) | yes | pass (2026-12-20 ~3:38 PM) | Gary played it: left orbit fine, right loop did not go up top (fixed in M3.1), ball hop at the inlane-to-flipper transfer |
| 35 | none (script inside the .vpx) | yes | pass (2026-12-20 ~6:41 PM) | Gary played it: "all looked good" (2026-12-20) |
| 36 | none (script inside the .vpx) | yes | pass (2026-12-20 ~10:02 PM) | not played yet |
| 37 | none (script inside the .vpx) | yes | pass (2026-12-20 ~11:24 PM) | not played yet |
| 38 | none (script inside the .vpx) | yes | pass (2026-12-21 ~1:04 AM) | not played yet |
| 45 | none (script inside the .vpx) | yes | pass (2026-12-21 ~8:31 PM) | not played yet |
| 46 | none (script inside the .vpx) | yes | pass (2026-12-22 ~12:35 AM) | not played yet |
| 47 | none (script inside the .vpx) | yes | pass (2026-12-22 ~1:40 AM, on the test build) | not played yet |
| 48 | none (script inside the .vpx) | yes | pass (2026-12-22 ~5:55 AM) | not played yet |
| 49 | none (script inside the .vpx) | yes | pass (2026-12-22 ~8:44 AM) | not played yet |

"pass (before direct flip)": Gary passed the table on 2026-12-19 before direct flip was added later that day; its load check
after the change passed, play-feel not yet confirmed. S(A) = own-LoadVPMALT start block by hand.
Hand-fix letters were taken from setup-log; the scan only detects S, T and F.

Retired (in `Spike2\retired\`): Aerosmith Pro 1.01 (replaced by 1.02 VR); Godzilla HauntFreaks 3.0 (no K9/K10 kickers); the pre-editor originals of #1-#3 (replaced by their `vpx-table-editor` builds 2026-12-20, recipes in `vpx-table-editor/references/recipes/`).

## Waiting on Gary (2026-12-20)

- BKSOR TFC and Deadpool Wolverine VPU remixes: need the DIF patcher at the SERVER desk.
- Optional: a real Godzilla Pro / NBC backglass (the Godzilla Pro B2S found is `.B2SPro`, unused).
- TMNT: needs UnSpike or spike2-vpx (`platforms.md`).

## How to refresh (read-only)

```powershell
$d = '\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables'
Get-ChildItem -LiteralPath $d -Filter *.vpx | ? Name -match 'VPMU|Spike1' | % {
   $b = $_.BaseName; $v = "$d\$b.vbs"; $t = if (Test-Path -LiteralPath $v) { [IO.File]::ReadAllText($v, [Text.Encoding]::Latin1) } else { '' }
   [pscustomobject]@{ Table = $b
      Rom = [regex]::Match($t, '(?im)^\s*Const\s+cGameName\s*=\s*"([^"]+)"').Groups[1].Value
      S = $t -match 'CreateObject\("VPMU.Controller"\)'; T = $t -match 'MechanicalTilt Then vpmNudge.DoMechTilt'; F = $t -match 'PadGameOnState'
      D3D12 = [bool](Select-String -LiteralPath "$d\$b.ini" -Pattern 'GfxBackend\s*=\s*Direct3D12' -Quiet -EA SilentlyContinue)
      Nix = Test-Path -LiteralPath "$d\$b.nix"; B2S = Test-Path -LiteralPath "$d\$b.directb2s" } }
```
Tables without a sibling `.vbs` show an empty ROM: read it from the table's embedded script (`scripts/dump_script.py`)
or the log's `Game found: name=…` line.
