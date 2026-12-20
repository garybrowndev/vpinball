# Check for updates

Goal: a short table for Gary of what is newer than what's installed, so he picks what to update. Read-only.
Never write a version here as "current": read both sides every time.

## Installed side (read from the cabinet)

| Item | Where the installed version is |
|:--|:--|
| VPMU | `Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\plugins\vpmu\plugin.cfg` → `version = "…"` |
| vpmu-patcher | `vpmu-patcher.exe --version` wherever the durable copy lives (see add-table.md step 3) |
| ROM sets | `Tables\pinmame\roms\*.zip` names (e.g. `jaws_102h` = JAWS LE 1.02); the inventory lists which tables use which |
| Tables | `references/inventory.md` (version is in the table name) |
| Backglasses | `.directb2s` per table; source page in `references/research/missed-tables-analysis.md` §3 |
| VPX build | `vpinball.log` → `Starting VPX - v… (Rev. N (<sha>)…)`; `deploy-vpx` `-Verify` for the deployed run |
| PinMAME plugin (SPIKE 1) | ships with the VPX build; its set list is in `src/wpc/spike1.c` of the PinMAME version VPX pins |
| PresentMon, UnSpike | only if installed |

## Latest side

| Item | Source | Scriptable? |
|:--|:--|:--|
| VPMU + its supported sets | `gh release list --repo VPMUnleashed/vpmu`; supported sets in `src/spike2/README.md` | Yes (`gh`) |
| vpmu-patcher + built-in maps | `gh release list --repo stenou/vpmu-patcher`; `maps/` folder | Yes |
| PAD maps | `gh api repos/davidvanderburgh/pinball-asset-decryptor/commits?path=tools/spike2_emu/vpx` (compare with `F:\Spike2\maps\pad\SOURCE.txt`) | Yes |
| Stern code versions | `https://sternpinball.com/support/sd-cards/` (no dates shown) | Browser recommended |
| CGC remake software | chicago-gaming.com `/coinop/<game>/update` pages | Browser |
| Table / backglass versions | vpuniverse file pages (IDs in `references/research/missed-tables-analysis.md` §3 and in setup-log) | **Browser only**: vpuniverse refuses scripted fetches. Gary's signed-in Brave via Claude in Chrome |
| vpforums tables | vpforums file pages | **Browser, Gary signed in**: bot check otherwise. If blocked, say "not checked" |
| PinMAME | `gh release list --repo vpinball/pinmame` | Yes |
| UnSpike / spike2-vpx | `gh release list --repo mGGk-fr/unspike-emulator`, `ajbergh/spike2-vpx` | Yes |
| Upstream VPX | `status-vpx` skill | Yes |

## Procedure

1. Read the installed side.
2. Run the scriptable checks (one batch of `gh` calls).
3. Ask Gary (AskUserQuestion) whether to also do the browser checks now (tables/backglasses on vpuniverse, vpforums,
   Stern page). They take a while and use his browser.
4. Report one table, newest first, rows only where something is newer or unknown:
   `Item · Have · Latest (date) · What updating means (row # in update-types.md) · Risk`.
   Say plainly what was not checked and why.
5. Ask which to update; route each to `references/update-types.md`.

Also worth flagging: a VPMU release that adds a set for a game Gary has no table for (row 4), and a table page that says
"VPMU" or "VPMU-ready" (no map needed).
