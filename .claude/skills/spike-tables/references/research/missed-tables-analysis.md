# What the VPX + VPMU route leaves out (researched 2026-12-19)

Dated snapshot. Table pages, Stern cards and emulator releases change weekly — recheck a row before acting on it.
Method: cabinet files read over `Z:\` / `\\virtualpin\d$` (read-only); GitHub facts from `gh api`; vpuniverse pages
read in a browser (it refuses scripted fetches). **vpforums.org showed a bot check every time, so nothing on
vpforums is verified here.** Nothing was downloaded, installed or changed.

## Short answer

1. **Rush LE can be added today** on the route you already use: VPMU has `rush_119h`, Stern offers the 1.19.0
   card, and PAD has a `rush_le.shadow.json` map written for the exact table (Rush LE Tribute 2.0.2). Expect some
   mechanisms not to work.
2. **TMNT can't go through vpmu-patcher yet.** Its only maps are `.vpxmap.json`, which vpmu-patcher 0.2.12 refuses.
   TMNT **Pro** runs today in **UnSpike** (a separate Spike 2 runner) with the 2.86d remix table.
3. **Everything you set up is current**, except Aerosmith: its page offers 1.02 with VR, and you run 1.01.
   VPMU 1.2.16 and vpmu-patcher 0.2.12 are the newest releases.
4. **New since your PinMAME install: Stern SPIKE 1** (Ghostbusters, KISS, Game of Thrones, Spider-Man and others).
   It is in PinMAME prerelease 3.7.0-1262; the cabinet runs 3.6.0-1227, which doesn't have it.
5. **No PC route found** for Jersey Jack, newer Spooky, American Pinball, Barrels of Fun, Pinball Brothers or Dutch
   Pinball code. Zen's and FarSight's products have no modern Stern tables.
   **SPIKE 3** (2025 onward) stood in this line too, as "nothing anywhere runs it". Corrected 2026-12-22: that was wrong
   already then. One program, PAD, had run it since 2026-11-11, only with the key of a machine the user owns. VPMU, UnSpike
   and PinMAME don't. Stern's licence and VPUniverse's rules stand against it, so we don't build on it (`../platforms.md`).

## 1. Rush (Stern 2022) and TMNT (Stern 2020)

### Rush

| Item | Finding | Source |
|:--|:--|:--|
| Platform | SPIKE 2 | [VPMU README](https://github.com/VPMUnleashed/vpmu) |
| VPMU sets | `rush_119h` (LE 1.19.0), `rush_119` (Pro 1.19.0). No Premium set. The Pro set has no mechs and its switch fix is marked "not done"; VPMU's Rush script targets the LE. | [VPMU spike2 README](https://github.com/VPMUnleashed/vpmu/blob/main/src/spike2/README.md) |
| Stern card | Pro, Premium and LE, all 1.19.0 (page gives no dates) | [Stern SD cards](https://sternpinball.com/support/sd-cards/) |
| VPX table | **Rush LE Tribute 2.0.2**, drhotwing, released Oct 25 (VPS dates it 2026-10-16). Scripted tribute, no ROM. | [vpuniverse 32514](https://vpuniverse.com/files/file/32514-rush-le-tribute-20/) |
| Older table | Rush LE Tribute 1.0.4, drhotwing, 2025-03-29. Scripted, no ROM. | [vpuniverse 24527](https://vpuniverse.com/files/file/24527-rush-le-tribute-v104/) |
| Not Rush | "Rush 2112" (Original 2020) is a music reskin of another table | VPS db; vpforums showfile=15222 (not opened) |
| Map | PAD `rush_le.shadow.json`, written for 2.0.2. vpmu-patcher has no built-in Rush map; its README says Rush maps "convert, but some mechanisms will not work". | [PAD vpx maps](https://github.com/davidvanderburgh/pinball-asset-decryptor/tree/main/tools/spike2_emu/vpx), [vpmu-patcher](https://github.com/stenou/vpmu-patcher) |
| UnSpike | LE card `rush_le-1_19_0` "Runs" with 2.0.2. No Pro entry. | [UnSpike](https://github.com/mGGk-fr/unspike-emulator) |
| VPMU-ready table | None found. A comment on the tribute page says a patch is still needed for the emulator. | vpuniverse 32514, comments p.5 |
| Backglasses | HauntFreaks Pro / Premium / LE with full DMD, all 1.0.0, 2025-04-02. masonm "Rush LE" 1.0.0, 2025-03-30, made for the tribute. | vpuniverse files 24724 (Pro), [24725](https://vpuniverse.com/files/file/24725-rush-stern-2022premium-b2s-full-dmd/) (Premium), 24726 (LE), [24678](https://vpuniverse.com/files/file/24678-rush-le/) |

Corrections to `_research/spike2/CATALOG.md` (2026-12-18): backglass 24725 is the **Premium** glass (LE is 24726).
The "one black-screen report" on the Rush table was not found — all 5 comment pages were searched.

**To add Rush LE** (same recipe as the 14 you have):
1. Download Stern's Rush **LE** 1.19.0 card and build `rush_119h` with VPMU's `Build-RomSet.ps1` on SERVER.
2. Get Rush LE Tribute 2.0.2 and PAD's `rush_le.shadow.json`.
3. `vpmu-patcher <vpx> --map rush_le.shadow.json --set rush_119h --rom rush_119h.zip -o "... VPMU.vpx"`.
4. Backglass: HauntFreaks LE (24726). Add the `.nix`, table `.ini` (ScoreView 1, Nixie on) and the B2S HideB2SDMD entry.
5. Test. Some mechanisms will not work (patcher README).

The card and table sizes were not checked today. The 2026-12-18 catalog listed the table as 3.05 GB.

### TMNT

| Item | Finding | Source |
|:--|:--|:--|
| Platform | SPIKE 2 | [VPMU README](https://github.com/VPMUnleashed/vpmu) |
| VPMU sets | `tmnt_159h` (LE 1.59.0), `tmnt_159` (Pro 1.59.0). VPMU's notes say its TMNT script fits the Pro "as is", and "No Pro table yet". | [VPMU spike2 README](https://github.com/VPMUnleashed/vpmu/blob/main/src/spike2/README.md) |
| Stern card | Pro, Premium and LE, all 1.59.0 | [Stern SD cards](https://sternpinball.com/support/sd-cards/) |
| VPX table | **TMNT (Stern / Data East remix) 2.86** (2.86d single screen, 2.86c cabinet), cheese3075 / Bigus / Pattyg234 / redbone, updated 2024-12-09. Runs the **Data East** ROM `tmnt_104` as shipped. | [vpuniverse 22296](https://vpuniverse.com/files/file/22296-teenage-mutant-ninja-turtles-stern-data-east-remix-v286-table/) |
| Other tables | TMNT2 1.0 (pattyg234, 2022-06-02), a hybrid on `tmnt_104`. All other VPX TMNT tables are the 1991 Data East game. VPS lists a Bigus MOD 2.0 on vpforums (not opened). VPS's Stern 2020 entry lists only Future Pinball tables. | [vpuniverse 10404](https://vpuniverse.com/files/file/10404-tmnt2-10/), [VPS db](https://github.com/VirtualPinballSpreadsheet/vps-db) |
| Maps | PAD `turtles_pro`, `turtles_le`, `turtles_le_glider`, all `.vpxmap.json`. No shadow map. vpmu-patcher's README says downloaded `.vpxmap.json` maps are not supported; no release note changes that. | [PAD vpx maps](https://github.com/davidvanderburgh/pinball-asset-decryptor/tree/main/tools/spike2_emu/vpx), [vpmu-patcher](https://github.com/stenou/vpmu-patcher) |
| UnSpike | Pro card `turtles_pro-1_59_0` "Runs" with 2.86d. LE card known but "not playable yet". | [UnSpike](https://github.com/mGGk-fr/unspike-emulator) |
| spike2-vpx | v0.9.0-beta2 (prerelease, 2026-12-17) bundles vpmu-patcher plus PAD's TMNT maps and says it adds VPMU playback. **Whether it can make a VPMU table from the TMNT .vpxmap: we don't know.** | [spike2-vpx](https://github.com/ajbergh/spike2-vpx) |
| Backglasses | HauntFreaks alt (Stern LE translight) and alt#2 (Stern Pro translight), 2024-10-02, wired to Data East lights. BurtMacklin backglass for pattyg234's table, 2022-06-04. | vpuniverse files 21828 and 21829, [10407](https://vpuniverse.com/files/file/10407-tmnt-reskin-of-data-east-table-backglass/) |

**To add TMNT Pro**, pick one:
- **UnSpike** (works today per its README): its own runner, its own `UnSpike.Controller`, the Pro card as-is.
  A second Spike 2 stack beside VPMU.
- **spike2-vpx beta**: try whether it converts `turtles_pro.vpxmap.json` into a VPMU table. Unknown until tried.
- **Hand-write a shadow map** for vpmu-patcher (the repo has a MAPS.md). Most work.
Backglass: HauntFreaks alt#2 (Pro art; lights follow the Data East layout).

## 2. Other routes on this machine

What each route plays that **VPX + VPMU** can't, and the reverse.

| Route | Plays that VPX+VPMU can't | Can't play that VPX+VPMU can | Cabinet fit | Cost / status | Sources |
|:--|:--|:--|:--|:--|:--|
| **VPX + VPMU 1.2.16** (baseline) | — | — | Native VPX plugin; online features not emulated | Free; 2026-12-18 | [VPMU releases](https://github.com/VPMUnleashed/vpmu/releases) |
| **VPX + PinMAME 3.7.0-1262** (prerelease) | **Stern SPIKE 1**, 12 titles (below) | All SPIKE 2, CGC, Pedretti | Same VPX cabinet | Free; prerelease 2026-12-07 | [spike1.c](https://github.com/vpinball/pinmame/blob/master/src/wpc/spike1.c), [PR #728](https://github.com/vpinball/pinmame/pull/728), [releases](https://github.com/vpinball/pinmame/releases) |
| **UnSpike** 1.2.0 stable / 1.3.0-beta.2 | TMNT **Pro** (2.86d table); runs raw card images by MD5, no ROM-set build | CGC, Pedretti; every game it lists is also in VPMU | Windows; own controller, so tables need its maps (19 titles); DOF yes | Free; beta 2026-12-18 | [UnSpike](https://github.com/mGGk-fr/unspike-emulator) |
| **spike2-vpx** 0.8.5 stable / 0.9.0-beta2 | Uses UnSpike's engine since 0.8.0; adds VR, LaunchBox export | 19 titles, a subset of VPMU's | Windows installer | Free; beta 2026-12-17 | [spike2-vpx](https://github.com/ajbergh/spike2-vpx) |
| **Pinball FX** (Zen) | 149 tables incl. 44 Williams/Bally recreations (Vol 11 on 2026-12-10). Zen code, not ROMs. | **No Stern tables at all** | Cabinet mode; Popper has a page; command-line launch reported flaky | Paid DLC | [Wikipedia list](https://en.wikipedia.org/wiki/List_of_Pinball_FX_tables), [Steam thread](https://steamcommunity.com/app/2328760/discussions/0/6169410373943258399), [Popper wiki](https://www.nailbuster.com/wikipinup/doku.php?id=start) |
| **Pinball FX3 → "FX Classic"** | Classic Williams/Bally (World Cup Soccer pulled 2026-04-30) | Stern | Cabinet mode; Popper page | Steam DLC still sold | [Zen update](https://zenstudios.com/news/important-pinball-updates/) |
| **Pinball M → "FX Midnight"** | Licensed horror originals (Chucky, The Thing, Duke Nukem, ...) | Stern, any real machine | Free cabinet mode with DMD/backglass | Free to play + DLC | [Zen cabinet post](https://zenstudios.com/news/pinball-m-launches-on-thursday-cabinet-mode/), [Steam](https://store.steampowered.com/app/2337640) |
| **Zaccaria Pinball** | 175+ Zaccaria recreations and originals | Stern, Williams, Bally | Store claims cabinet mode with backglass/DMD | Free to play; full release Oct 2025 | [Steam](https://store.steampowered.com/app/444930/Zaccaria_Pinball/) |
| **Future Pinball + BAM** | 478 FP originals, 630 recreations; still updated (Nov–Dec 2026) | All SPIKE | BAM cabinet view; core frozen since 2010 | Free | [Wikipedia](https://en.wikipedia.org/wiki/Future_Pinball), [Pinball Nirvana](https://pinballnirvana.com/forums/resources/) |
| **Stern Pinball Arcade** (FarSight) | FarSight builds of Ghostbusters, Star Trek 2013, Mustang, etc. | Every SPIKE 2 title (newest is 2016) | No cabinet mode mentioned | Steam | [Steam](https://store.steampowered.com/app/564010), [Wikipedia](https://en.wikipedia.org/wiki/Stern_Pinball_Arcade) |
| **The Pinball Arcade** (FarSight) | Older Stern / Gottlieb / Alvin G. packs (Williams/Bally delisted 2018) | All modern Stern | Cabinet via paid Arcooda unlock (2019 post; current sale not verified) | Free base + DLC | [Wikipedia](https://en.wikipedia.org/wiki/The_Pinball_Arcade), [Steam](https://store.steampowered.com/app/238260) |
| **Original VPX tables (no ROM)** | Fan originals and scripted tributes (e.g. Rush LE Tribute as shipped) | — (same VPX) | Native | Free; Pinball Nirvana's VP Originals: 318 entries | [PN VP Originals](https://pinballnirvana.com/forums/resources/categories/vp-original-tables.35/) |
| **P-ROC / MPF in VPX** | Fan game code (e.g. Cactus Canyon Continued), homebrew MPF games | — | Through VPX; VPX 10.8.0 lists PROC as broken | Free | [Popper "Other"](https://www.nailbuster.com/wikipinup/doku.php?id=emulator_other), [MPF docs](https://github.com/missionpinball/mpf-docs/blob/0.54/hardware/virtual/virtual_pinball_vpx.rst) |
| **Small Steam games** (Pro Pinball Ultra, Pinball Wicked, Demon's Tilt, ...) | One original table each | Everything else | Popper has launch entries | Paid, cheap | [Popper "Other"](https://www.nailbuster.com/wikipinup/doku.php?id=emulator_other) |

**Stern platform eras** (from [pinwiki](https://www.pinwiki.com/wiki/index.php/Stern_SPIKE%E2%84%A2_System_Repair)):
- **SPIKE 1** (2012–2018). PinMAME 3.7.0-1262's `spike1.c` covers: Transformers, Avengers, Spider-Man (The Pin
  editions), WrestleMania LE, Whoa Nellie, Pabst Can Crusher, Primus, KISS LE, Game of Thrones LE, Ghostbusters LE,
  Supreme, Heavy Metal. Pinwiki calls Heavy Metal SPIKE 2; the sources disagree.
  Verified: `spike1.c` exists at tag `v3.7.0-1262-22e78fd` and not at the cabinet's `v3.6.0-1227-ecd032e` (404).
  **Which VPX tables already use these new sets: we don't know.**
- **SPIKE 2** (Batman 66, 2016, through King Kong, 2025): VPMU's list has 27 SPIKE 2 titles. Pinwiki lists three it
  doesn't: Star Wars Pin (2019), Jurassic Park Pin (2021), Heavy Metal (2020).
- **SPIKE 3** (2025 onward: Star Wars Fall of the Empire, Walking Dead Remastered, Pokémon, Transformers 2025,
  Fallout, AC/DC Remastered, ...): **no route for us.** UnSpike's README says the cards are encrypted with a key
  kept inside the machine. (Corrected 2026-12-22, was "no route runs these": PAD does, with the user's own machine's key;
  see point 5 above.)
- **SAM** (2006–2014): PinMAME's `sam.c` has 407 game and clone definitions (AC/DC, Metallica, Star Trek, Mustang,
  Walking Dead, ...). Not compared against a full SAM title list.

**Other makers:** no official PC version and no community runner found for Jersey Jack, Barrels of Fun, Dutch
Pinball, American Pinball, Pinball Brothers or newer Spooky games. PinMAME does cover Spooky's PinHeck games
(America's Most Haunted, Domino's, Rob Zombie, Jetsons) per its [README](https://github.com/vpinball/pinmame).
Multimorphic P3 exists only as a developer SDK simulator ([Multimorphic](https://www.multimorphic.com/p3-pinball-platform/3rd-party-developers)).

## 3. Have vs. latest

### Tables and backglasses

| Game | Table: have | Table: latest (date) | Backglass page | Backglass newer? | Table source |
|:--|:--|:--|:--|:--|:--|
| Godzilla LE | 2.6 | 2.6 (2025-07-22) | [12334](https://vpuniverse.com/files/file/12334-godzilla-sega-stern-mash-up-b2s-with-full-dmd/) 2.0.0 | No | [8449](https://vpuniverse.com/files/file/8449-godzilla-limited-edition/) |
| Star Wars LE TFC | 0.93 | 0.93 (2026-12-18) | [5900](https://vpuniverse.com/files/file/5900-star-wars-pro-stern-2017/) 1.0.0 | No | [33760](https://vpuniverse.com/files/file/33760-star-wars-le-stern-2017-v09-vr-tfc-mod-pinmame-nfozzyvpx/) |
| Jurassic Park LE Haz | 1.2.1 | 1.2.1 (2026-12-19) | [12788](https://vpuniverse.com/files/file/12788-jurassic-park-le-stern-2019-static-backglass/) 1.0.0 | No | [33845](https://vpuniverse.com/files/file/33845-jurassic-park-le-stern-2019-v10-haz-mod/) |
| BK Sword of Rage | 0.94 | 0.94 (2026-11-29) | [33453](https://vpuniverse.com/files/file/33453-black-knight-sword-of-rage-stern-2019directb2s/) 1.0.0 | No | [32118](https://vpuniverse.com/files/file/32118-black-knight-sword-of-rage-stern-2019/) |
| Iron Maiden VPW | 1.0.12 | 1.0.12 (2023-03-11) | [32726](https://vpuniverse.com/files/file/32726-iron-maiden-legacy-of-the-beast-premium-stern-2018-b2s/) 1.0.0 | No | [12603](https://vpuniverse.com/files/file/12603-iron-maiden-legacy-of-the-beast-original-2022-vpw/) |
| Bond 60th | 4.3 | 4.3 (2022-12-24) | [30659](https://vpuniverse.com/files/file/30659-bond-60th-le/) 1.0.0 | No | [11827](https://vpuniverse.com/files/file/11827-bond-60-th/) |
| Deadpool Color Rush | 1.0.0 | 1.0.0 (2026-01-23) | [7045](https://vpuniverse.com/files/file/7045-deadpool-premium-stern-2018-b2s/) 1.0.0 | No | [28212](https://vpuniverse.com/files/file/28212-deadpool-v610-nfozzy-color-rush/) |
| JAWS 50th | 3.2 | 3.2 (2025-07-06) | [25958](https://vpuniverse.com/files/file/25958-jaws-premium/) 1.0.0 | No | [25943](https://vpuniverse.com/files/file/25943-jaws_50th_anniversary/) |
| Munsters | 1.05 | 1.05 (2022-05-03) | [5922](https://vpuniverse.com/files/file/5922-the-munsters-pro-stern-2019/) 1.0.0 | No | [10068](https://vpuniverse.com/files/file/10068-munsters-original-2020-105vpx/) |
| **Aerosmith Pro** | **1.01** | **1.02 with VR (2023-03-21)** | [13413](https://vpuniverse.com/files/file/13413-aerosmith-stern-2017flex-b2s-with-full-dmd/) v2.0 | No | [13403](https://vpuniverse.com/files/file/13403-aerosmith-pro-sterntribute-2017-v102zip-with-vr/) |
| Guardians | 2.1.1 | 2.1.1 (2022-11-06) | [33079](https://vpuniverse.com/files/file/33079-guardians-of-the-galaxy-pro-stern-2017-alt-b2s-full-dmd/) 1.1 | No | [6127](https://vpuniverse.com/files/file/6127-guardians-of-the-galaxy/) |
| Medieval Madness VPW | 1.0.1 | 1.0.1 (2025-10-13) | copied from your MM table | not checked | [26907](https://vpuniverse.com/files/file/26907-medieval-madness-williams-1997-vpw/) |
| Monster Bash VPWmod | 1.0 | 1.0 (2022-02-09) | copied from your MB table | not checked | [9091](https://vpuniverse.com/files/file/9091-monster-bash-williams-1998-vpwmod/) |
| Attack from Mars g5k | 1.3.11 | 1.3.11 (2023-10-01) | copied from your AFM table | not checked | [16113](https://vpuniverse.com/files/file/16113-attack-from-mars-bally-1995-g5k-1311vpx/) |
| Black Pyramid | "v600" (see below) | UnclePaulie 2.0.1 (2025-01-16) | not checked | — | [23065](https://vpuniverse.com/files/file/23065-black-pyramid-bally-1984/) |

- **Aerosmith 1.02** adds VR updates and a new apron image (its changelog). The 1.02 zip is already on
  `F:\Spike2\vpu\vpuniverse-downloads\`. Whether the Aerosmith map fits 1.02: we don't know.
- **Black Pyramid:** the Tables folder holds 13 `.vpx` builds of it, including `v600` (2025-08-18), UnclePaulie
  `v2.0.1` (already the newest on vpuniverse) and `[JP 2026-v7]` (2026-10-31). Which one Popper launches was not
  checked. The origin of "v600" and of "JP 2026-v7" could not be traced (vpforums blocked). ROM: `blakpyra`
  (its nvram was written 2026-12-19 12:26).

### ROM sets (Stern cards / CGC software)

| Game | Set on cabinet | Card / software offered now | Newest VPMU set | Newer? |
|:--|:--|:--|:--|:--|
| Godzilla LE | godzilla_117h | 1.17.0 | godzilla_117h | No |
| Star Wars LE | swars_131h | 1.31.0 | swars_131h | No |
| Jurassic Park LE | jpark_116h | 1.16.0 | jpark_116h | No |
| BK Sword of Rage LE | bksor_119h | 1.19.0 | bksor_119h | No |
| Iron Maiden LE | iron_118h | 1.18.0 | iron_118h | No |
| James Bond 007 Pro | jb007_106 | 1.06.0 | jb007_106 | No |
| Deadpool Pro | dpool_116 | 1.16.0 | dpool_116 | No |
| JAWS LE | jaws_102h | 1.02.0 | jaws_102h | No |
| Munsters Pro | munsters_128 | 1.28.0 | munsters_128 | No |
| Aerosmith Pro | aero_116 | 1.16.0 | aero_116 | No |
| Guardians LE | gotg_115h | 1.15.0 | gotg_115h | No |
| Medieval Madness Remake | mmr_300 | V3.0.0 | mmr_300 | No |
| Monster Bash Remake | mbr_103 | V1.0.3 | mbr_103 | No |
| Attack from Mars Remake | afmr_100 | V1.0.0 | afmr_100 | No |

Sources: [Stern SD cards](https://sternpinball.com/support/sd-cards/) (no dates shown),
[VPMU README](https://github.com/VPMUnleashed/vpmu), CGC update pages for
[MM](https://www.chicago-gaming.com/coinop/medieval-madness/update),
[MB](https://www.chicago-gaming.com/coinop/monster-bash/update),
[AFM](https://www.chicago-gaming.com/coinop/attack-from-mars/update) (no dates shown).
Set names on the cabinet: `Tables\pinmame\roms\*.zip`, listed 2026-12-19.
Stern also offers a **Bond 60th LE 1.11.0** card; VPMU has no set for it.

### Software

| Item | Have | Latest | Source |
|:--|:--|:--|:--|
| VPMU | 1.2.16 (`plugin.cfg`) | 1.2.16, 2026-12-18 | [releases](https://github.com/VPMUnleashed/vpmu/releases) |
| vpmu-patcher | 0.2.12 | 0.2.12, 2026-12-14 | [releases](https://github.com/stenou/vpmu-patcher/releases) |
| VPinMAME | 3.6.0-1227 (stable, 2025-01-29) | 3.7.0-1262 prerelease, 2026-12-07 (adds SPIKE 1) | [releases](https://github.com/vpinball/pinmame/releases) |

## 4. Worth adding next (ranked)

1. **Rush LE**: every piece exists (set, card, a map for the exact table, UnSpike confirms it runs). Same recipe
   as today's 14. Risk: some mechanisms won't work.
2. **Aerosmith 1.02**: already downloaded. Only worth it if the map still fits; check before replacing 1.01.
3. **SPIKE 1 through PinMAME 3.7.0** (Ghostbusters LE, KISS LE, Game of Thrones LE, Spider-Man, Transformers,
   Avengers, ...): a whole platform you can't play today. Blockers: it is a prerelease, no VPX system script ships
   in vpinball yet, and whether tables exist for these sets is unknown. Research the tables before touching the
   cabinet's PinMAME.
4. **TMNT Pro**: needs a second Spike 2 stack (UnSpike) or an untested spike2-vpx conversion.
5. **Other VPMU SPIKE 2 titles from the 2026-12-18 catalog** (not re-checked today): Foo Fighters (JP's table,
   built-in Pro map), Batman 66 1.1.0, John Wick (map 3.0 vs table 3.3: hold), Jurassic Park Pro Le 4.2
   (map 4.02: hold). See `_research/spike2/CATALOG.md`.

Not worth it for modern Stern: Pinball FX / FX3 / M, Zaccaria, Future Pinball, Stern Pinball Arcade, The Pinball
Arcade. None has a SPIKE 2 or later Stern table. They are worth it only for their own libraries.

## We don't know

- Anything on vpforums.org (bot check every time).
- Whether spike2-vpx can turn PAD's TMNT `.vpxmap.json` into a VPMU table.
- Which VPX tables use PinMAME's new SPIKE 1 sets.
- Whether the Aerosmith map fits table 1.02.
- Which Black Pyramid build Popper launches, and where "v600" / "JP 2026-v7" came from.
- Dates behind Stern card versions and CGC software versions (their pages show none).
- Whether Pinball FX's cabinet launch works with Popper today, and whether The Pinball Arcade's cabinet unlock is
  still sold.
- MAME's `spike.cpp` driver status (source page returned 403).
- Card and table download sizes for Rush and TMNT (not re-checked today).
- Full page addresses for vpuniverse files 24724, 24726, 21828 and 21829: the IDs were read, the address slugs
  were not recorded, and a bare `/files/file/<id>` address can 404 (seen for 12334). Search vpuniverse by ID.
