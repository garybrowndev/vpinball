# Which title next: the candidates (measured 2026-12-22)

Everything in the tables is a dated reading. Read it again with: the ROM sets `Get-ChildItem F:\Spike2\roms-*\*.zip`; the games VPMU
runs, the table in its README (`Z:\Visual Pinball\VPMU\README.md`); manuals, cards and photos with sizes
`scripts/stern_sources.py "<title>" --game <slug>`; tables on the cabinet, the `.vpx` names in its Tables folder; devices
`scripts/Get-DeviceList.ps1`.

**The wish was:** code already here, manual online, no table on the cabinet, simpler than Elvira. **No title has all four.** Every set
that is here has at least one table on the cabinet, except Elvira. Every title without a table needs its card first, and with it
Gary's tick on Stern's licence box.

Elvira for comparison: 3 ramps, 4 toys moved by motors, a 3-ball and a 2-ball lock, 22 coils in the device list.

## A. The code is here (each has a table on the cabinet)

VPMU knows every one. Every manual is on Stern's page. "Devices" is the game's own list where it was made, else VPMU's notes per title.

| Set | Manual (bytes) | Tables of it | Devices: what makes the playfield easy or hard |
|:--|:--|--:|:--|
| **munsters_128** Munsters Pro | Munsters_Pro_web.pdf (7,643,528) | 3 | 2 ramps, 3 pops, 1 spinner, 1 eject, 1 kickback, 1 magnet, 1 up post, 1 trap door under the left ramp. No drop targets, no lock switches, no motors on the playfield |
| swars_131 Star Wars Pro | StarWars_Pro_web.pdf (6,805,992) | 1 (beta), and an LE table | 5-bank drop, 3 posts, gates, inner loop, right eject; no magnet, no motors |
| dpool_116 Deadpool Pro | Deadpool_Pro_web.pdf (6,882,152) | 9 | 3-bank drop, 4-ball lock on a post, 2 spinners, eject, gate; no motors |
| godzilla_117 Godzilla Pro | Godzilla_Pro_web.pdf (7,791,177) | 1, and 4 LE | Upper left flipper, 3 spinners, magnet, scoop, 1 pop; no motors |
| jb007_106 Bond Pro | JamesBond007_Pro_web.pdf (9,617,410) | 3 | Upper left flipper, 3-bank drop, VUK, eject, 3 ramp entrances, gate, up post |
| aero_116 Aerosmith Pro | Aerosmith_Pro_web.pdf (7,642,452) | 2 | Toy box with lid, magnet and 4 motor channels; 2 scoops, eject, 2 ramps |
| iron_118h Iron Maiden LE | IronMaiden_LE_Pre_web.pdf (8,487,613) | 1 | 4 flippers, moving ramp, motor lock and diverter, 3-bank drop, 2 up posts |
| bksor_119h Black Knight LE | BlackKnight_LE_Pre_web.pdf (9,383,699) | 5 | Upper playfield with flipper and 3-ball lock, 2 VUKs, shield, flail motor, magnet, 4 drops |
| gotg_115h, jpark_116h, rush_119h, jaws_102h, swars_131h, godzilla_117h | on the page | 1 to 6 each | LE models with several motor toys (VPMU's notes): harder than Elvira or about the same |
| mmr_300, mbr_103, afmr_100 | not Stern | - | Chicago Gaming remakes: not SPIKE 2, outside this skill |

Drop targets, locks and gates are parts the generator already builds; a magnet is not.

## B. No table on the cabinet (each needs its card)

VPMU knows every one (Star Wars and Jurassic Park Home Editions too). Card sizes from Stern's page, zip as downloaded.

| Set | Card (bytes) | Manual (bytes) | Playfield, from VPMU's notes and Stern's page |
|:--|--:|:--|:--|
| **jb60_111h** Bond 60th | 1,087,942,245 | JamesBond007_60th_web.pdf (8,351,608) | One level, no ramps, 2 flippers ([Kineticist](https://www.kineticist.com/news/stern-pinball-announces-james-bond-007-60th-anniversary-pinball), read through a search only: sources disagree on the number of flippers and drop targets). 800 x 480 display. **No game page at Stern, so no straight-down photo found** |
| lz_122 Led Zeppelin Pro | 4,332,866,239 | LedZeppelin_Pro_web.pdf (8,045,695) | Upper right flipper, 3 pops; no motors or magnet on the Pro; 3 ramps by a search of Stern's feature matrix. Photo 1476 x 2500 |
| stp_113 Stranger Things Pro | 3,382,637,230 | StrangerThings_Pro_web.pdf (7,935,812) | 2 flippers, a centre ramp moved by a motor, drop targets, 2 pops. Photo 2500 x 4233 |
| mando_145 Mandalorian Pro | 3,790,303,416 | Mandalorian_Pro_web.pdf (7,643,678) | Mini playfield with its own flipper and 6 targets, eject, 2 pops |
| aiq_112 Avengers Pro | 1,541,753,223 | AvengersInfinity_Pro_web.pdf (7,986,560) | Upper flipper, magnet tower, spinning disc, captive ball, 3 pops |
| jw_102 John Wick Pro | 8,134,312,487 | JohnWick_Pro_web.pdf (9,079,769) | 2 flippers, car hit by a coil; no motors on the Pro. Photo 2500 x 4262 |
| venom_107 Venom Pro | 4,443,806,003 | Venom_Pro_web.pdf (10,877,372) | Carnage captive ball with 4 optos, vertical locks |
| uxm_098 X-Men Pro | 3,315,756,444 | UncannyXMen_Pro_web.pdf (13,588,739) | Extra mini flipper, Sentinel jaw, magnet, diverter |
| kkong_101 King Kong Pro | 3,911,534,113 | KingKong_Pro_web.pdf (11,723,254) | 4 flippers |
| dnd_111 Dungeons & Dragons Pro | 6,539,349,504 | DungeonsAndDragons_Pro_web.pdf (12,567,955) | Upper right flipper; the rest not read |
| mtlr_105h Metallica Remastered | 10,524,517,244 | MetallicaRemastered_LE_Pre_web.pdf (14,364,224) | LE only, 4 more toys than the 2013 game (which has tables) |
| swars_110e, jpark_105e Home Editions | 3,142,099,555 and 1,030,585,123 | StarWars_Pin_web.pdf (1,984,263), JurassicPark_Pin_web.pdf (2,007,965) | One board, 9 coils: the simplest of all. But an 800 x 480 display, no coin switches, one coil for both slings, no page with photos, and a 2 MB manual that may lack the parts pages |

Not listed: Foo Fighters, Turtles, The Beatles and Batman 66 have tables on the cabinet and no code here, so they lose on both counts.

## The pick

1. **The Munsters Pro** (`munsters_128`). The only thing missing is a 7.6 MB manual: no card, no licence tick. It is the simplest playfield
   whose code is here, its photo page has a straight-down Pro picture, and the whole contents list of its manual could be read
   beforehand. Against it: three tables of it exist (all from one author's 2020 table). For a test of the skill that is a help, since our
   finished table can be compared with them; for Gary it adds less than a new game. It also shares Elvira's trough, shooter lane and
   main coil numbers, so it does not test the numbers fixed in the code (`spec-format.md`, last section).
2. **James Bond 60th** (`jb60_111h`). No table on the cabinet, no ramps, the smallest SPIKE 2 card but one. (One table there, "BOND 4.3", is called "Bond 60th" on VPUniverse, but its community map is for the Bond Pro's code, so it has the Pro's playfield.) It needs Gary's tick for the
   card, a display layout of another size, and photos from somewhere else.

If Gary would rather have a game he can't play yet: Bond 60th for the quickest, Led Zeppelin Pro or Stranger Things Pro for a full modern one.
