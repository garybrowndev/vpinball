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
| How the game plays | Stern's own readme in the ROM zip (`data/*README*.TXT`, its history of code changes; the Chicago Gaming sets have none), then a rulesheet, the feature matrix, two videos that show the playfield | Read the zip entry with Python `zipfile`; write `titles/<set>/rules.md` (`how-pinball-plays.md` section 9) | No |
| Playfield geometry | The manual's top-view figures: "Playfield switch locations" (vector on Elvira p17), "Playfield light locations" (raster on p22), "Playfield driver locations", parts pages (rubber ring locations p38) | `scripts/render_figure.py`; frame from the longest lines (`page.get_drawings()`) for vector figures, from pixel row/column sums for rasters; then fit rasters to the vector frame on shared features | No |
| Guided Setup NVRAM | `vpmu_view` on a scratch NVRAM folder | `--press <s>:-<interlock>:12000 --press <s>:<minus>:200 --press <s>:<select>:200`, timings from VPMU's spike2 README for the title | No |
| Overhead playfield photos | **The Stern game page** (sternpinball.com/game/<title>/): its tall images include straight-down playfield shots, one per model (Elvira: 4 at 2500x4233, verified 2026-12-20). Python `urllib` reads the page and its image URLs (plasmic CDN); pick by aspect ratio and look | Rectify onto the figure frame with a homography from >= 4 shared points (playfield corners + flipper pivots; `rect.py` approach, see retro M3), then blend with the switch figure. Playfield-level parts line up; raised parts (ramps, wires) are shifted by parallax | No |`n| Playfield art scan | The rectified overhead photo is a first stand-in. Better: IPDB, vpuniverse / vpforums resources (Gary's logins), Pinside (login) - UNVERIFIED | M7 | Only if a login or a purchase is needed |
| Cabinet / mech photos, assembly drawings | The manual's assembly pages (parts reference section) first; then the candidates above | As needed per mech milestone | Same |
| Images embedded in the manual | The manual PDF itself: photos and raster figures inside it (Elvira p22 light figure is one) | PyMuPDF `page.get_images()` + `doc.extract_image(xref)` saves each at full resolution into `manual\images\` | No |
| Mech and assembly diagrams | Every `ASSEMBLY` page of the manual's parts section (Elvira: left ramp p48, right ramp p48, ...): exploded views with part numbers and the part list | Render each page (`render_figure.py` or `get_pixmap`); list the assemblies with their pages in `titles/<set>/README.md`; one per mech, before that mech's milestone | No |
| Aftermarket parts photos | Mod and replacement-part shops' product pages: decals, plastics sets, toys, mods (shops UNVERIFIED until used; search `<title> pinball plastics`, `<title> decal`, `<title> mod`) | Browser or `urllib`; keep the URL beside each file in `source\SOURCES.md`; use for looks (M7), never for geometry | Only if a login or purchase is needed |
| VPX itself | This repo's `src/`: `src/parts/*.cpp` (what each part property does), `src/physics/` (collision, gates, kickers), `src/core/AppCommands.cpp` (command line); the pack format in `../vpx-table-author/shared/references/pack-format.md` | Grep the source before guessing how a part behaves (lessons 4, 14) | No |
| Authoring craft | How experienced authors build: `../../vpx-table-author/shared/references/craft.md` (VPW standards, physics, lighting, images; cited) | Read before M6 (physics) and M7 (looks) | No |
| Existing VPX tables of the same game | spike-tables inventory, VPMU README ("has no table yet") | Check before choosing a title: a table that exists is a reference to diff against, not a reason to stop | No |

## Order (one batched question to Gary, then nothing until the review gate)

1. Look up the title in VPMU (set name, supported version) and the cabinet (`Tables\pinmame\roms`, existing tables).
2. Ask Gary **once**: the title (if not given), the EULA tick for its card, and an OK for local SERVER test runs
   (a VPX window opens on SERVER's screen for a few minutes).
3. Start the card download (`run_in_background`, hours); in parallel: manual, text dump, figures, device list.
4. When the ROM set exists: device list, Guided Setup NVRAM.
5. Spec + overlay -> review gate (Gary's second touchpoint).

## Read everything, cross-check every part (Gary, 2026-12-20)

"Read all the documentation, mechs, diagrams, descriptions, images of the playfield, plastics, all that stuff, to put it
all together and make it look as real, realistic and exact as possible." So, for every title:

- Read **every** manual page, not only the switch figure: driver locations (which coil sits where), lamp locations,
  each assembly drawing (ramps, toys, lock, trunk, crypt...), rubber and post locations, plastics and parts lists.
- Read the rulesheet (pinballrulesheets.com / Tilt Forums) for shot names and how shots connect ("3 shots on the left
  (left orbit, left ramp, garage)").
- Rectify every overhead photo and blend it with the figure. A part goes in the spec only after its position agrees
  across the figure, the photo and the parts pages; record the sources in its `src`.
- Insert arrows point at their shot: the lamp table's ARROW lamps (with their positions) tell which lane is which.
- Drawn circles of a ball's diameter next to a switch label are the switch itself; the label box is often offset
  (Elvira: switch 83 sits at the circle, 150 units from where M2 put it by the label).
- Plastics, decals and toy art come from the same photos for the looks milestone; geometry from the figure.
