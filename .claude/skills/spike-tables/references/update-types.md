# What can change, and what to redo

Every piece of the stack updates on its own. Find the row, do its steps (they point into `add-table.md`), then verify.

| # | What changed | How you'd hear | What to redo | Risk |
|:--|:--|:--|:--|:--|
| 1 | **Game code** (new Stern SD card, e.g. 1.17 → 1.18) | Stern's SD-card page | Wait until VPMU supports the version (new set name, e.g. `godzilla_118h`). Then: card → ROM set (step 2), re-patch every table of that game with `--set <new>` (steps 3-8). Old set stays until all its tables move. Saved settings/high scores (`nvram\<set>.nv`) don't carry over | Medium: blocked until VPMU adds it |
| 2 | **Same table, new version by its author** | Table page | Dry-run the map on the new `.vpx`; re-patch; re-apply fixes; keep `.ini`/`.nix`/backglass/ROM; retire the old build (step 9) | Medium: map may not fit |
| 3 | **Another build of a game Gary has** (other author) | vpuniverse / vpforums | Same as 2 plus its own launcher, TEST-GUIDE row, B2S entry if its B2ScGameName is new. Check the decision rules (VR-only, PuP bundles) | Medium |
| 4 | **Brand-new game** | VPMU release notes (new sets), new tables | Full recipe, steps 0-8 | High: every piece must exist |
| 5 | **VPMU plugin** | VPMU GitHub releases | Install (Gary runs the setup at the cabinet, or copy the release files; back up `VPinballX.ini` first). Then load-check **every** VPMU table and spot-test a few with Gary. It changes built-in system scripts and supported sets (the "script out of date" notice came from this). If its `rom-builder` changed, new ROM sets use the new one | Medium: all tables at once |
| 6 | **vpmu-patcher or a map** (bug fixes, Rush mechanisms, `.vpxmap` support for TMNT) | GitHub releases, PAD repo commits | Re-patch the affected tables (steps 3-8). A new patcher may make the local `no-rwb` map copies unnecessary: dry-run the original map first | Low-medium |
| 7 | **Backglass** | vpuniverse | Replace the `.directb2s` (back up). Keep the B2S entry. Gate 4: backglass on the LG screen, DMD hidden | Low |
| 8 | **VPX itself** (upstream, our fork) | `status-vpx` / `sync-vpx` | Normal sync round and `deploy-vpx`, then load-check all tables here. Check plugin compatibility (VPMU, Nixie) in the log. Re-measure Godzilla on D3D11 vs D3D12: upstream may fix the score-window stall, which would let these tables go back to D3D11 | Medium |
| 9 | **PinMAME** (SPIKE 1 and classic) | PinMAME releases | The plugin ships inside VPX builds (row 8). VPinMAME COM (classic tables) is Gary's other setup: out of scope. Load-check SPIKE 1 tables after a VPX deploy | Medium |
| 10 | **Shared scripts** (`core.vbs`, `VPMKeys.vbs`, `spike1.vbs`) | Come with VPX / VPMU releases | Load-check; converted tables depend on them | Low-medium |
| 11 | **Cabinet software**: B2S Server, dmd-extensions, NVIDIA driver, Windows | Vendors | Load-check, and a gate-4 spot test. A driver update renumbered displays once (backglass on the playfield: `ScreenRes.txt` → `@3840`). B2S Server needs `TableName` (2.1.6) | Low, surprising |
| 12 | **Another emulator becomes the better route** (UnSpike for TMNT, a VPMU-ready table) | GitHub releases | `references/platforms.md` | High |

**Rows 1, 2 and 6, and any other re-patch: does the table have a `vpx-table-editor` recipe?** `inventory.md` says so in its Route
column (Godzilla LE, 70th and NBC on 2026-12-22). A re-patch drops those fixes without a warning. Patch from the author's
original, never from the live file; apply the script fixes; then apply the recipe
(`../../vpx-table-editor/references/recipes/`) and test the result as that skill says. Read the recipe's `status` first if it has one.

After any row: append setup-log, update TEST-GUIDE, update `references/inventory.md`.

When several things changed at once, order: VPX (8) → VPMU (5) → patcher/maps (6) → game code (1) → tables (2-4) →
backglasses (7). Each later step depends on the earlier ones working.
