# Getting the source material for a table edit or build

Both skills need the same things: what the real machine has (switches, coils, lamps, mechs), where it sits, how it is
shaped, and what the rules expect. Fetch them yourself. Gary is needed only for a click-through licence (Stern's EULA on
a code card), a site login, or something paid. Everything downloaded stays on SERVER (`F:\Spike2\<skill>\<title>\assets\`),
never in the repo and never published: manuals, art and ROMs are Stern's.

## What to get, where, and how

| Need | Best source | How (measured 2026-12-20) |
|:--|:--|:--|
| Switch / driver (coil) / lamp numbers | The factory manual's Switch, Driver and Light Reference tables | `sternpinball.com/manuals/` (Premium/LE and Pro differ). curl and `Invoke-WebRequest` fail on the site's TLS (Schannel `SEC_E_ILLEGAL_MESSAGE`); Python `urllib` works. Tables are text: PyMuPDF `page.get_text()` |
| The same numbers, from the code itself | VPMU's device list | `PINMAME_DEVICES=<folder>` while `vpmu_view <set> --seconds 25` runs writes `<set>.csv` (the `--devices` flag in the README is not in 1.2.16's help). Cross-check the manual against it |
| A quick community cross-check | Stumblor `firmware-updates/GameData/<game>/gamedata.txt` (GitHub) | Agreed with VPMU and the patched scripts for Godzilla |
| Where parts sit on the playfield | The manual's top-view switch/lamp figures: vector art drawn to scale | Render at 1 px = 1 VPX unit (builder `scripts/render_figure.py`), read positions off gridded crops. Fit raster figures on two shared features, check on a third (builder lesson 12) |
| Mech shapes and sizes (shield bank, captive ball/newton target, VUK, ramps) | The manual's assembly drawings (exploded views with part numbers), then playfield photos | Manuals over ~10 MB can't be read by web fetch: download the PDF and read it locally with the Read tool (`pages`) or PyMuPDF; render the needed page at 300 dpi |
| Pictures inside the manual (photos of assemblies, exploded views, playfield shots) | The manual PDF itself | PyMuPDF (1.28 on SERVER): `page.get_images()` + `doc.extract_image(xref)` saves each embedded picture at its stored resolution; vector figures need `page.get_pixmap(dpi=300)` instead. Name files `p<page>-<n>.<ext>` so the recipe can cite them |
| The real look of a part: decals, plastics, toys, insert colours | Aftermarket and parts shops' product photos (Stern parts store, Pinball Life, Marco Specialties, Mezel Mods, Cointaker), collectors' pages | Straight-on photos of one part are the easiest to trace or texture from; record the URL; for personal cabinet use only |
| What it looks like from the player's eye | Pinside machine gallery, IPDB (ipdb.org), Stern's product page, gameplay videos | Use as reference only; note the URL in the recipe's `why` |
| Rules: what a shot should score, mode requirements | The ROM's own release notes (`data/<game>_*-README.TXT` inside the set's zip), Tilt Forums rulesheet | The README confirmed Godzilla's three spinners, Mecha side lane and captive ball |
| How another table wired the same game | Other tables of the same game on the cabinet, vpuniverse/vpforums | Godzilla: the NBC Pro table wired 37 and 51 correctly; its wiring and part settings transferred, its positions did not (different table size) |

## For an edit specifically

- Before building any part the original table never had (Godzilla's shield bank, captive ball, VUK), get its assembly
  drawing and two photos: one top-down (position, footprint) and one from the side (heights). Put them beside the
  C1 checkpoint plot so Gary checks the design against the real machine, not against a guess.
- Read the existing table's own images too (`images/` in the pack): the author may already have the playfield scan,
  plastics and decals you need at the right scale.
- How to use VPX's own source for part and format questions: `vpx-source-map.md`.

## Rules

- Record every value's source in the recipe (`why`) or spec (`src`). Values read by eye are marked approximate.
- Switch and coil numbers come from the manual or VPMU's device list, never from a vpmu-patcher map (map ids are not
  manual numbers: Godzilla's `"20": 48` turned Sega's switch 20 into Stern's 48).
- Download in parallel, except Stern code cards: at most two at once (Gary's rule, spike-tables).
- If a needed source sits behind a login or licence, list it under "Waiting on Gary" with the exact link and carry on
  with everything else. Don't guess around it.
