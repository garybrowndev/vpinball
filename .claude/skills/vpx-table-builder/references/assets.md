# Step 1: gather the assets (do all of it before asking Gary anything else)

Everything lands on SERVER under `F:\Spike2\builder\<work_folder>\` (the spec's `table.work_folder`), never in the repo:
Stern art, manuals, photos and ROMs are personal-use only.

| Folder | Holds |
|:--|:--|
| `source\` | Downloaded originals, untouched (manual PDF, photos, scans) |
| `manual\` | Text dump (`text.txt`), rendered figures (`pf_switches.png` + `_grid`, `pf_lights.png` + `_grid`), zooms |
| `build\rN\` | One folder per build revision (Build-Table.ps1) |
| `review\` | Overlays and images shown to Gary |
| `<set>.after-guided-setup.nv` | NVRAM with Stern's Guided Setup done (copied to the cabinet on first install) |

## What to get, where from, how

| Asset | Source (verified 2026-12-20 unless marked) | How | Needs Gary? |
|:--|:--|:--|:--|
| Game code card | sternpinball.com/support/sd-cards/ (`spike-tables` downloads.md) | Browser: click the model's entry, the EULA dialog opens; read the "DOWNLOAD GAME CODE" link's href; `spike2-pipeline.ps1` downloads, builds the VPMU set, copies to the cabinet | **Yes: the EULA tick, per card.** Ask together with the title (one question) |
| Which card / set name | VPMU's `Build-RomSet.ps1` (`Spike2Set { Set = ..., Folder = ..., Title = ... }`) and VPMU README's supported list | `Select-String` the builder for the title | No |
| Service manual | sternpinball.com/manuals/ (one PDF often covers several models: Elvira's LE/Premium/SE all point to `Elvira_LE_Pre_web.pdf`) | Browser `find` the title, read the href; download with **Python `urllib`** (curl and PowerShell fail TLS on wp.sternpinball.com) | No |
| Switch / coil / lamp numbers | The manual's Light, Switch and Driver Reference (PyMuPDF `get_text`), and VPMU's device list | `PINMAME_DEVICES=<folder>` + `vpmu_view <set> --seconds 25 --mute --background` -> `<set>.csv` | No |
| Playfield geometry | The manual's top-view figures: "Playfield switch locations" (vector on Elvira p17), "Playfield light locations" (raster on p22), "Playfield driver locations", parts pages (rubber ring locations p38) | `scripts/render_figure.py`; frame from the longest lines (`page.get_drawings()`) for vector figures, from pixel row/column sums for rasters; then fit rasters to the vector frame on shared features | No |
| Guided Setup NVRAM | `vpmu_view` on a scratch NVRAM folder | `--press <s>:-<interlock>:12000 --press <s>:<minus>:200 --press <s>:<select>:200`, timings from VPMU's spike2 README for the title | No |
| Playfield art scan/photo | **Not found yet.** Candidates to try (UNVERIFIED): the Stern game page gallery (rate-limited 429 on 2026-12-20), IPDB, vpuniverse / vpforums playfield or "resource" uploads (Gary's logins), Pinside (login) | M8. Browser; store under `source\` with its URL in a `source\SOURCES.md` | Only if a login or a purchase is needed |
| Cabinet / mech photos, assembly drawings | The manual's assembly pages (parts reference section) first; then the candidates above | As needed per mech milestone | Same |
| Existing VPX tables of the same game | spike-tables inventory, VPMU README ("has no table yet") | Check before choosing a title: a table that exists is a reference to diff against, not a reason to stop | No |

## Order (one batched question to Gary, then nothing until the review gate)

1. Look up the title in VPMU (set name, supported version) and the cabinet (`Tables\pinmame\roms`, existing tables).
2. Ask Gary **once**: the title (if not given), the EULA tick for its card, and an OK for local SERVER test runs
   (a VPX window opens on SERVER's screen for a few minutes).
3. Start the card download (`run_in_background`, hours); in parallel: manual, text dump, figures, device list.
4. When the ROM set exists: device list, Guided Setup NVRAM.
5. Spec + overlay -> review gate (Gary's second touchpoint).
