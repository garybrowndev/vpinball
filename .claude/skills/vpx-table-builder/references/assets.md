# Step 1: gather the assets (do all of it before asking Gary anything else)

Everything lands on SERVER under `F:\Spike2\builder\<work_folder>\` (the spec's `table.work_folder`), never in the repo:
Stern art, manuals, photos and ROMs are personal-use only.

| Folder | Holds |
|:--|:--|
| `source\` | Downloaded originals, untouched (manual PDF, photos, scans) |
| `manual\` | Text dump and index (`text.txt`, `index.json`: `manual_index.py`), rendered figures (`pf_switches.png` + `_grid`, `pf_rubbers.png`, `pf_lights.png` + `_grid`), zooms |
| `build\rN\` | One folder per build revision (Build-Table.ps1) |
| `review\` | Overlays and images shown to Gary; `review\photo\playfield.png` = the rectified overhead photo (Elvira: `le.png`) |
| `devices\` | VPMU's device list `<set>.csv` and `<set>.cabinet.txt` (`Get-DeviceList.ps1`) |
| `pinmame-test\` | The ROM set linked in and an NVRAM with Guided Setup done, for test games (`New-TestRom.ps1`) |
| `<set>.after-guided-setup.nv` | NVRAM with Stern's Guided Setup done (copied to the cabinet on first install) |

## What to get, where from, how

| Asset | Source (verified 2026-12-20 unless marked) | How | Needs Gary? |
|:--|:--|:--|:--|
| Game code card | sternpinball.com/support/sd-cards/ (`spike-tables` downloads.md) | `stern_sources.py "<title>"` lists the card with its size (nothing is downloaded or accepted). After Gary's tick `spike2-pipeline.ps1` downloads, builds the VPMU set, copies to the cabinet | **Yes: the EULA tick, per card.** Ask together with the title (one question) |
| Which card / set name | VPMU's `Build-RomSet.ps1` (`Spike2Set { Set = ..., Folder = ..., Title = ... }`) and VPMU README's supported list | `Select-String` the builder for the title | No |
| Service manual | sternpinball.com/manuals/ (one PDF often covers several models: Elvira's LE/Premium/SE all point to `Elvira_LE_Pre_web.pdf`) | `stern_sources.py "<title>"` gives address and size; download with **Python `urllib`** (curl and PowerShell fail TLS on wp.sternpinball.com). ManualsLib had The Munsters Pro's as text pages (2026-12-22): its contents list and number tables were read there before the download | No |
| Switch / coil / lamp numbers | The manual's Light, Switch and Driver Reference (PyMuPDF `get_text`), and VPMU's device list | `Get-DeviceList.ps1` -> `<set>.csv`; `manual_index.py --devices` compares every number | No |
| How the game plays | Stern's own readme in the ROM zip (`data/*README*.TXT`, its history of code changes; the Chicago Gaming sets have none), then a rulesheet, the feature matrix, two videos that show the playfield | Read the zip entry with Python `zipfile`; write `titles/<set>/rules.md` (`how-pinball-plays.md` section 9) | No |
| Playfield geometry | The manual's top-view figures: "Playfield switch locations", "Playfield light locations", "Playfield driver locations", rubber ring locations. The pages differ per manual; on Elvira the switch figure is vector and the others are pictures | `manual_index.py` finds the pages and the vector figure's frame; `render_figure.py` renders it; `register_figure.py` lines a picture up with it. A second check on features both show (flipper pivots) before use | No |
| Guided Setup NVRAM | `New-TestRom.ps1` | Door open, Minus, Select in VPMU's viewer; **look at the picture it writes**: only that shows whether the setup was saved | No |
| Overhead playfield photos | **The Stern game page** (sternpinball.com/game/<title>/): its tall images include straight-down playfield shots, one per model (Elvira: three at 2500x4233 and one at 1476x2500, read 2026-12-22). `stern_sources.py --game <slug>` lists them by name and pixel size ("Pro Playfield.webp"). Some titles have no page (Bond 60th, the Home Editions) | Rectify onto the figure frame with a homography from >= 4 shared points (playfield corners + flipper pivots; `rect.py` approach, see retro M3), then blend with the switch figure. Playfield-level parts line up; raised parts (ramps, wires) are shifted by parallax | No |
| Playfield art scan | The rectified overhead photo is a first stand-in. Better: IPDB, vpuniverse / vpforums resources (Gary's logins), Pinside (login) - UNVERIFIED | M7 | Only if a login or a purchase is needed |
| Cabinet / mech photos, assembly drawings | The manual's assembly pages (parts reference section) first; then the candidates above | As needed per mech milestone | Same |
| Images embedded in the manual | The manual PDF itself: photos and raster figures inside it (Elvira p22 light figure is one) | PyMuPDF `page.get_images()` + `doc.extract_image(xref)` saves each at full resolution into `manual\images\` | No |
| Mech and assembly diagrams | Every `ASSEMBLY` page of the manual's parts section (Elvira: left ramp p48, right ramp p48, ...): exploded views with part numbers and the part list | Render each page (`render_figure.py` or `get_pixmap`); list the assemblies with their pages in `titles/<set>/README.md`; one per mech, before that mech's milestone | No |
| Aftermarket parts photos | Mod and replacement-part shops' product pages: decals, plastics sets, toys, mods (shops UNVERIFIED until used; search `<title> pinball plastics`, `<title> decal`, `<title> mod`) | Browser or `urllib`; keep the URL beside each file in `source\SOURCES.md`; use for looks (M7), never for geometry | Only if a login or purchase is needed |
| VPX itself | This repo's `src/`: `src/parts/*.cpp` (what each part property does), `src/physics/` (collision, gates, kickers), `src/core/AppCommands.cpp` (command line); the pack format in `../vpx-table-author/shared/references/pack-format.md` | Grep the source before guessing how a part behaves (lessons 5, 14) | No |
| Authoring craft | How experienced authors build: `../../vpx-table-author/shared/references/craft.md` (VPW standards, physics, lighting, images; cited) | Read before M6 (physics) and M7 (looks) | No |
| Existing VPX tables of the same game | spike-tables inventory, VPMU README ("has no table yet") | Check before choosing a title: a table that exists is a reference to diff against, not a reason to stop | No |

## Order (one batched question to Gary, then nothing until the review gate)

1. Look up the title in VPMU (set name, supported version) and the cabinet (`Tables\pinmame\roms`, existing tables): `next-titles.md`.
   **When the ROM set is already here, no licence tick is needed** and steps 2 to 4 shrink to the title and the manual.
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
