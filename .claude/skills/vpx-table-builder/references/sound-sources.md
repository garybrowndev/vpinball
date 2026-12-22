# Mechanical sounds: where they can come from, and what we may do with them

Read from the source pages on 2026-12-22. Nothing was downloaded. "Usable" means: in a table on Gary's own cabinet. "In git" means:
may the files be in this public repo. Sizes are the ones the page shows.

## The pick

1. **First version, in use now: the example table's own sounds** (`sound-sets/vpx-example.json`). They are already in this repo, so
   nothing waits and nothing is copied. Weak spots, measured: every file is mono, half of them at 22 kHz; the 14 rolling files are one
   recording (same decoded MD5); there is no ramp sound, no drop target, no motor, no rollover and no apron sound; one flipper-up sound.
2. **Next: our own set cut from BigSoundBank's Stern recordings** (CC0, so it can also go into git and be shared). It is the only set I
   found that has both a clear licence and a modern Stern machine: *The Lord of the Rings*, Stern 2003, recorded close up without the
   game's music. It needs Gary's yes to a download, then cutting: only the flipper file is separate hits, the others are whole games
   with several sounds at once. For Elvira: s3607 (flipper, 956 KB FLAC) and s3609 (game without the glass, 7.7 MB FLAC) first.
3. **Fleep's package sounds best on paper** (283 files in the VPW example table: nine takes per flipper, eight or ten per slingshot)
   and is what the VPW example table uses, but no page I could read says what its author allows. Ask him before using it outside
   Gary's cabinet; never into git.

**Motors and lids** (since 2026-12-22): no source above has a gear motor on its own, so `make_motor_sounds.py` calculates one: a 24 V gear motor, a 5 V mini gear motor and the clunk of
a coil's lid (`sound-sets/made/`, 8 files, our own work, in git). They join every set through `sound-sets/made.json`; a set with a real recording under the same kind wins.

A set is one JSON file (`sound-sets/<name>.json`): file names, loudness, pitch and licence per kind of sound. A title names its set in
`titles/<set>/sounds.json`, so changing the set changes one line.

## In this repo

| What | Licence | Usable | In git |
|:--|:--|:--|:--|
| `src/assets/exampleTable.vpz/sounds/`: 51 `.ogg`, 817,984 bytes | No note per file and none about sounds. `LICENSE` and `docs/license.txt` put everything without a note under the old MAME-like licence: copy and change freely, keep the notice, never sell. The table's script credits fuzzel, jimmyfingers, jpsalas, toxie, unclewilly, rothbauerw and others, but not who recorded what | **yes** | already there; we read them at build time and copy none |
| `docs/Nudge Test and Calibration.vpx`: 9 sounds inside | as above | not needed | already there |
| `tests/assets/ballrelease.ogg` | the same file as the example table's (same SHA-256) | not needed | already there |
| `src/ui/win/res/*.wav` (5) | the Ball History trainer's pass, fail and countdown sounds | no: not mechanical | already there |
| `apps/android/.../shutter.mp3` | camera click of the Android app | no | already there |
| `src/scripts/` | no sound files | - | - |

## Made for Visual Pinball

| Set | Published | Size shown | What the page allows | Usable | In git |
|:--|:--|:--|:--|:--|:--|
| **Fleep's Sound Package** 1.0 (2020-11-15), uploaded by rothbauerw: the common sounds from Fleep's *Theatre of Magic* table | <https://vpinball.com/VPBdownloads/fleeps-sound-package/> (login needed) | not shown | **Nothing is said**: no licence, permission or credit line | open: the right is not written down | **no** |
| The same sounds in the VPW ROM Example Table 1.7 (this is what `craft.md` 1.10 describes) | <https://github.com/jsm174/vpw-example-tables> | 283 files, 27,088,872 bytes (GitHub's file list) | The repo has no licence. Its README: the tables stay the property of their authors, terms on the VPUniverse page. The script's Fleep section (`script.vbs`, tag ZFLE) tells how to add the sounds to a table and names no condition | as above | **no** |
| VPW's own page | <https://vpuniverse.com/files/file/7787-vpin-workshop-example-resource-table/> | - | **Not read**: the site refuses automated reading (403). Gary can open it; look for "Permission to MOD" | - | - |
| Pinball Nirvana's threads on Fleep's sounds in Future Pinball | <https://pinballnirvana.com/forums/threads/fleep-mechanical-sounds-code-to-use-with-fp.21709/> | - | They say Fleep records real machines; nothing about rights | - | **no** |
| **Knorr's "Various Sound FX"** 3.3 (2021-03-05), own recordings, rolling loops without clicks | <https://vpinball.com/VPBdownloads/various-sound-fx/> (login needed) | not shown | **Nothing is said** | open | **no** |

The VPW script text (not the sounds) was read to see how it hooks its sounds. `templates/spike2-sounds.vbs` is written from scratch.

## Free sets with a clear licence

| Set | Page | Size shown | Licence in short | Usable | In git |
|:--|:--|:--|:--|:--|:--|
| **BigSoundBank, *The Lord of the Rings* (Stern 2003)**, no music, 48 kHz 24-bit stereo, Neumann KM184: s3607 six flipper hits without the glass (0:06, FLAC 956 KB); s3609 game without the glass (0:51, 7.7 MB); s3604 (0:55, 8.8 MB), s3605 (0:34, 5.5 MB), s3606 (1:48, 17.1 MB), s3608 (1:00, 8.9 MB) with the glass | <https://bigsoundbank.com/lord-of-the-rings-pinball-flipper-without-glass-6-hits-s3607.html>, <https://bigsoundbank.com/lord-of-the-rings-pinball-without-glass-gameplay-sounds-1-s3609.html>, terms <https://bigsoundbank.com/licenses.html> | as listed | CC0: any use, also commercial, no credit needed (they like one) | **yes** | **yes** |
| BigSoundBank, *Theater of Magic* (Bally 1995), same method: s3611 (0:28), s3612 (0:15), s3613 (3:57), s3614 and s3615 without the glass (0:23; 1:48, FLAC 16.6 MB) | <https://bigsoundbank.com/theater-of-magic-pinball-without-glass-gameplay-sounds-2-s3615.html> | as listed | CC0 (read on s3611 and s3615; the site's footer says it for all) | **yes** | **yes** |
| BigSoundBank s3610, electronic knocker (0:02) | <https://bigsoundbank.com/pinball-free-game-sound-electronic-knocker-s3610.html> | FLAC 117 KB | CC0 | not needed: the spec names no knocker coil | yes |
| Freesound, schafferdavid, 1977 Gottlieb *Bronco*, 96 kHz 24-bit: flipper hits 450270 (11 s), pop bumper hits 450265 (5 s), plunger launch 450267 (7 s), ball lost under the flippers 450266 (4 s) | <https://freesound.org/people/schafferdavid/packs/25508/> | 6.2, 2.7, 3.6, 2.0 MB | CC0, read on each of the four pages | yes, but it is an old electromechanical machine, not a Stern of today | yes |
| Freesound, erlingx, Williams *Time Fantasy* (1982), single effects, e.g. 33293 (flipper, 0.17 s) | <https://freesound.org/s/33293> | 14.3 KB | Sampling+ 1.0, a retired licence: the untouched file only non-commercially, with credit | yes | no |
| Freesound, relwin, 1958 to 1986 machines | <https://freesound.org/people/relwin/packs/10675/> | not shown | not on the pack page; I did not open each sound | open | no |
| OpenGameArt "Metal Impact Sounds", "Bowling Ball Rolling" | <https://opengameart.org/content/metal-impact-sounds> | - | **Not read** (403). A search result calls both CC0 | open | no |

Paid, or no longer free: Sonniss "Pinball Machines" (210 files from three old machines, about 380 MB, $40, free until 2026-07-22;
royalty-free in your own work, not to be passed on as sounds: second-hand, from a blog and a licence guide); theshaggyfreak "Classic
Pinball" (196 files, 1970s *Quick Draw*, 164 MB, $19.99 or a 13-file demo of 5.8 MB, no formal licence). Neither is needed.

## Not used, whatever they say

Sounds pulled out of other people's tables, and recordings from players' videos (Gary's rules for this table, 2026-12-22).
