# Which title next: Gary picks from the list

**No title is picked.** The Munsters, which Claude had proposed and prepared, is off: "I don't want the second table to be monsters" (Gary,
2026-12-22). He chooses the next one himself. Until he names a game: no download, no spec, no title folder for one. Asked "which one?", show him
the list and answer from it.

## The list

Stern's games on SPIKE 1, 2 and 3, all that the sources below name, made 2026-12-22 from pages read that day. It is on SERVER, not in the repo: `F:\Spike2\builder\next-titles\`.

| File | Holds |
|:--|:--|
| `games.md` | To read. Five groups: nobody has made one · tables exist, none with the real code · one with the real code exists · can't be built for another reason · SPIKE 3. Per game: which set runs, how hard the playfield is, tables by others, how many are on the cabinet, code, manual and photo with size and address |
| `games.json` | The same with exact bytes and every address, for a script |
| `spike3.md` | What runs SPIKE 3 and what stands against it. Short: we don't build on it (`spike-tables/references/platforms.md`) |
| `page\` | A page for choosing: `build.py` makes `index.html` from `games.json` and `template.html` |

**Everything in it is a reading of that day.** Cards, sets and tables change every week, so read the row again once he has named a game:

| Fact | Where |
|:--|:--|
| Does VPMU run it? | the sets in its README, `Z:\Visual Pinball\VPMU\README.md`; a newer release: `gh release view --repo VPMUnleashed/vpmu` |
| Is the set here? | `Get-ChildItem F:\Spike2\roms-*\*.zip` |
| Card, manual, photos, with sizes | `scripts/stern_sources.py "<title>" --game <slug>`. A home model's photos are not on a game page: addresses in `games.json` |
| Tables on the cabinet | the `.vpx` names in its Tables folder |
| Devices | `scripts/Get-DeviceList.ps1` (needs the set) |

## How it was checked for completeness

Two kinds of source were held against each other: lists of what Stern made (its card, manual and game pages, PinWiki, IPDB, Wikipedia,
Kineticist) and lists of code that exists (the sets of VPMU and of PinMAME's `spike1.c`). Every game in any of them had to become a row or be
explained as an older system. A table by game and source, and where the sources disagree, are in `games.md`, section 7.

**What it can't promise:** "nobody has made one" means none was found in the places of section 6. Discord, where unfinished tables are handed
round, was not searched. VPUniverse, VPForums and Pinside refuse automated reading; what the list says of them comes from the Virtual Pinball
Spreadsheet and from search results.

## How to make it again

There is no script: workers read the sources, one part each, and wrote `games.json`.

1. **The games.** Collect the names from the sources above into one table, game by source. A name in one source only is a question to answer, not a
   row to drop. One row per playfield or program: Pro, Premium and LE together; home models, Bond 60th and the remastered games on their own.
2. **What runs.** Hold the sets of VPMU's README and of `src/wpc/spike1.c` in vpinball/pinmame against the rows, both ways: every set needs a game,
   every SPIKE 1 and 2 game a set or a reason. Compare the card's version with the set's: Stern can be ahead of VPMU.
3. **Tables by others.** `db/vpsdb.json` in VirtualPinballSpreadsheet/vps-db on GitHub, then the project pages of the community maps, then a web
   search. "Real code" only when the table runs Stern's own program; a table that only shares the theme doesn't count.
4. **What it needs.** `stern_sources.py` per title. Open the photo before calling it straight down.
5. **Difficulty** last, next to Elvira, from the device notes in VPMU's `src/spike2/README.md` and IPDB. It is a judgement; say so.

Write the date on top, keep the old folder beside the new one, and compare the two: what moved is what Gary wants to hear.

## What the list doesn't say: how far our own tools are

Its "can build" means the code runs and there is something to measure from. For **this** skill add:

| Case | What it means here (2026-12-22) |
|:--|:--|
| **SPIKE 2, set here** | The shortest way: only the manual is missing, no licence tick. `new-title-runbook.md` starts it with one command |
| **SPIKE 2, set not here** | First the card: Gary's tick on Stern's licence box, then `spike-tables` builds the set |
| **SPIKE 1** | Not ready. Script start, display and tests are written for VPMU. SPIKE 1 runs in VPX's PinMAME plugin and starts another way (`spike-tables/references/platforms.md`), so the templates, `Get-DeviceList.ps1` and the test harness need a second kind first |
| **Home models, Bond 60th** | 800 x 480 display: `new_title.py` sets it, never played. The two Home Editions have no coin switches (the tests need free play) and one coil for both slings, not tried |
| **A toy the generator knows** | Third flipper, drop targets, locks, up posts, gates, spring flaps, magnets, motor toys, wire ramps (`spec-format.md`). Tuned on Elvira only; the magnet and the third flipper ran on borrowed geometry |
| **A toy it doesn't know** | A spinning disc and a captive ball have no part in `gen_table.py`. A second playfield with its own flippers was never tried |
| **Premium or LE** | More motor toys than the Pro: about Elvira's size or harder. The Pro is the easier first table where the set is for the Pro |
| **Chicago Gaming remakes** | `mmr_300`, `mbr_103` and `afmr_100` lie beside the Stern sets. Not SPIKE, outside this skill |

**Manuals already on SERVER**, from trying the figure reader (`figures.md`): Avengers Pro (`F:\Spike2\builder\manual-test\aiq\source\aiq_pro.pdf`) and
Ghostbusters Pro (`manual-test\gbpro\source\`). Any other game's manual is a download: file, source and size to Gary first.

"BOND 4.3" on the cabinet is called "Bond 60th" on VPUniverse. Its map is for the Bond Pro's code, so it doesn't play the 60th's.

## Once he has named one

1. Read the row again (table above). Look for a table on the real code that came out since.
2. One question to him with everything in it: the card's licence tick if the set isn't here, the manual and photos to download, the test runs on
   SERVER (`assets.md`, "Order").
3. `new-title-runbook.md`. [`../titles/munsters/README.md`](../titles/munsters/README.md) shows what a prepared title looks like: downloads, the game's numbers, every
   page of the parts section with its milestone, what is missing for the looks.

## Corrected 2026-12-22

The candidates' page this one replaces was written from fewer sources. Wrong in it:

| It said | It is |
|:--|:--|
| Bond 60th has no page and no photo at Stern | It has a page (`--game james-bond-007/anniversary-edition`) with `le_playfield.webp`, 1483 x 2500, slightly from the front |
| Bond 60th: no table | Three by others, all with home-made rules |
| The Home Editions have no photos | Both have one of the whole playfield: Jurassic Park's nearly straight down, Star Wars' at a slant |
| Foo Fighters, Turtles, The Beatles and Batman '66 "lose on both counts" | VPMU has a set for each. The sets are not here, and tables on the real code exist |
| Titles without a table on the cabinet are free | Seven of the thirteen named there have a table on the real code by others |
| The generator has no magnet | It has one (`spec-format.md`) |
