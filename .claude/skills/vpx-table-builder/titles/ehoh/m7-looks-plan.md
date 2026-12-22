# M7, how the table looks: plan

Written 2026-12-21. Paper only: nothing here is built. Today a player sees a grey line drawing with coloured dots for lights, white
blocks for toys, and house windows that float.

**The colour comes from Stern's website photos.** Gary allowed them on 2026-12-22, for his own cabinet only (section 3). The shapes come
from the manual.

## 1. What is missing, most important first

My order, by how much of the screen it covers and how often the eye is there. Photos are in `source\stern-site\` (first 8 characters
of the name), pages are the manual's.

| # | Missing | Best source we have | Still missing | How the generator builds it |
|:--|:--|:--|:--|:--|
| 1 | **Playfield art** | Overhead LE photo `cf9b4a57`, already lined up as `review\photo\le.png`: sharp, 1.2 px per VPX unit at the top, 2.0 at the bottom (a 4K screen shows about 1.8). `d0617d71` is the Premium from the same spot in other light | Art under the house and ramps (mostly hidden in play too). The photo's own light and glare are in it | `skins`: one playfield image from both photos, the darker pixel wins where one has glare. The inserts use the same image, so they light up with their text |
| 2 | **Plastics** | Same photos, outlines on p38 and p39 | Exact heights | Walls with a top image. VPX places that image by table position, so one "plastics sheet" serves them all |
| 3 | **Ramps** | Shapes are in the spec. Film strips and metal flaps are clear in `le.png`; p48, p49 | Look of the clear plastic | Clear material, own image per ramp for the strip, metal plates at the entries |
| 4 | **House** | Colour: `0109e8ae`. From the front, in another edition's colours: `b81c37e7`. Parts: p51 to p53. Window lamps 138-148 are placed | Left, right and back faces; sizes in numbers | `plates`: flat printed faces in 3D, folded into boxes. Stairs and turret follow their motors |
| 5 | **Apron** | `6210d175`, `69aa712f`, `le.png` | Glare on the cards | One flat plate over the wall that is there |
| 6 | **Crypt** | Colour: `cfec19ed`. Front: `c635fa5a` (other edition). p55, p56 | Back and right side | `plates`, the door follows its motor. The skull is a model (row 8) |
| 7 | **Trunk, signs** (For Sale, Beast Booster) | Trunk: `89847500` shut, `da023d5c` open. Signs: `0109e8ae`, `c635fa5a`; p54 | Little | `plates`, the lid follows coil 10 |
| 8 | **Gargoyles** (4 alike), skull | Two or three views in the same photos, `le.png` from above | Any shape data. The manual shows only a part number | `models`: our own `.glb`, made once, placed four times |
| 9 | **Cabinet sides** | Left, part in colour: `da023d5c`. Right, part: `c635fa5a` (other edition). `89847500` shows a model with plain black sides | Most of both sides | `plates` |
| 10 | **Back panel** | `b81c37e7` whole (other edition), `0109e8ae` left third in colour, p57 | Two thirds in colour | One plate; brings lamps 175, 193 and 194 |

## 2. One method for every title

- **Data, not code.** A `looks-<title>.json`, named in the spec like `lights_file`, with four lists: `photos` (file and known points), `skins`
  (image cut from a photo at a given height), `plates` (four corners in 3D and their photo corners), `models` (our own `.glb`).
  The images are made on SERVER at build time.
- **The camera from the photo.** A raised part looks shifted in a photo, so a flat fit is wrong for it. From the 24 flat points we already
  have I computed where the camera stood. Test: the four raised screws nobody had used are 39 to 60 px off if treated as flat, and 1 or 2 px
  off with a height of 0.8 to 1.3 inches (the notes say about 1 inch). It assumes the photo is not cropped off-centre; that can shift
  heights by about 20%, so the fit also needs two parts of known height.
- **What VPX does with it** (read in the source): a wall's top image goes by table position (`surface.cpp:491`), so does an insert's
  (`light.cpp:422`), and a mesh is a plain `.glb` file in the pack (`docs/VPZ File Format.md`).
- **Looks never touch play.** Every new part is a toy: no collision. The collision picture before and after must be the same.

## 3. What we may use

- **Fine:** the manual, our own drawings and models, photos Gary takes, the example table that ships with VPX.
- **Decided (Gary, 2026-12-22: "yes, only on my cabinet"):** Stern's website photos may be the table's art, on his own cabinet only.
  The photos and every image made from them (skins, crops, test pictures that show them) stay on `F:\Spike2\builder` and in the build on
  the cabinet. None of them goes into git, a PR or anything shared.
- **Unclear, so not used:**
  - Pictures and videos inside the game's own code card. It is Gary's copy, but under Stern's licence. This plan doesn't need them.
  - Frames from players' videos, and product photos from parts shops (`assets.md` lists shops as a source). This plan uses neither.
- **Never:** parts, images or models from other people's tables.
- **The repo is public:** it gets the JSON and our own models. Photos, and images cut from them, stay on SERVER.

## 4. Steps, one install each

**Two checks for every step.** *Picture:* render the table from the photo's own camera, lay the photo over it, and measure how far known corners
are apart. *Speed:* `pm-audit.ps1` on the cabinet at 4K. Pass = 99% of frames need the graphics card for 6.1 ms or less. A 144 Hz frame
lasts 6.9 ms; Black Pyramid was fine at 6.1 and "at the edge" at 6.7 (settings audit, 2026-12-19).

**Status 2026-12-22:** L1 to L8 are in test builds: l1b, l2b, l3b, l4a (house), l5a (crypt, trunk, signs), l6a (back panel, sides), l7a (gargoyles, skull),
l8d (light plan). Pictures: `F:\Spike2\builder\elvira\review\looks`. Play is proved the same for each by `check_play_same.py`. Pictures are compared in the
player's own view, not the photo's; l2a.jpg to l6a.jpg still have the wrong lens (lesson 99). Don't use l8c: its two signs are blank. Open: small hardware (L10), `looks-review.md`.

| Step | Adds | Passes when |
|:--|:--|:--|
| L0 | Nothing. Measure #50's speed (I found no 4K figure for Elvira). Try the photo's camera in VPX's editor, as `Collider-Picture.ps1` does from above | The speed is written down; the 24 known points are within 6 units |
| L1 | Playfield art, inserts with their text | 24 points and every insert outline within 6 units; no switch number visible; every lamp still passes `check_lamps.py` |
| L2 | Apron, plastics | Plastic corners within 8 units; no lamp hidden that the photo shows |
| L3 | Ramps: clear plastic, film strips, flaps | Strip edges within 8 units; the ball stays visible on the ramp in a test picture |
| L4 | House | Window lamps inside their windows, 11 of 11; stairs move with the ROM |
| L5 | Crypt, trunk, signs | Corners within 8 units; door and lid move with the ROM |
| L6 | Back panel, cabinet sides | Lamps 175, 193, 194 lit by the ROM and in place |
| L7 | Gargoyles, skull | Outline against two photos; Gary's eye |
| L8 | Light: brightness, shadows, reflections | Speed still passes; Gary's eye |
| L9 | Mechanical sounds: flippers, pops, slings, ball rolling, ramps, drop target, kickers, each positioned at the part that makes it. A first set is in the build since 2026-12-22 (`sounds.json`, made from the example table's own files). **Better source open:** `craft.md` 1.10 points to Fleep's sound set; read its licence before using any of it (`references/sound-sources.md`) | Every part in the list is heard, from its own place on the table; no missing-sound line in the log review; Gary's ear |
| L11 | Backglass: the LE's translite on the cabinet's backglass screen, which gets nothing from this table so far (seen in the logs of M1 to M6.11, 2026-12-22), with the backbox speaker lights (lamps 220 to 255) in a strip on each side. The LCD keeps its own screen. `backglass.json`, `scripts/backglass.py` | The artwork is upright and undistorted; the lights follow the ROM; frame time with it stays within 0.2 ms of the time without it (`Measure-Speed.ps1`, both ways); Gary's eye |

L1 alone changes the most. L4 needs the camera from L0. If a step fails on speed, it goes back before the next one starts.
The limits are my proposal: 6 units is how well the photo itself fits (5.8 at worst), raised parts get 8.

## 5. Questions for Gary

1. **Stern's website photos:** may they be the art on your own cabinet, never shared? **Answered 2026-12-22: "yes, only on my cabinet"**
   (section 3).
2. **A real Elvira LE:** can you get to one with your phone for about 40 photos? Most wanted: the inner sides, the back panel, the house from
   both sides, one gargoyle all around.
3. **Gargoyles and the skull:** simple models of our own for now, or leave them out until they look right?
4. **If it gets too much for 144 frames a second,** what should go first: clear plastics and reflections, or detail on the toys?

## 6. What it took (measured, 2026-12-22)

Clock times from branches and commits. The runbook for the next title (`references/looks-runbook.md`) has the same as durations, with what to do better.

| Step | Started | First usable | In the build | Last repair |
|:--|:--|:--|:--|:--|
| L0 view, baseline of the speed | - | 00:35, 00:52 | - | stills' lens right at 03:11 |
| L1 playfield | 00:05 | 01:21 (l1b) | 01:21 | raised parts out 01:39, real layout 02:29, garage road 03:42 |
| L2 plastics, apron | 00:13 | 01:25, 01:29 | 01:53 (l2b) | 02:41, 03:25 |
| L3 ramps | not known | 01:27 | 02:15 (l3a) | steel 03:33 |
| L4 house | 00:12 | 00:48, finished 02:22 | 02:44 (l4a) | none |
| L5 crypt, trunk, signs | 00:31 | 01:36 | 02:54 (l5a) | signs 03:28 |
| L6 back panel, sides | 00:13 | 01:48, finished 02:22 | 03:00 (l6a) | gaps 03:11 |
| L7 gargoyles, skull | 00:12 | 02:16 | 03:11 (l7a) | paint 03:34 |
| L8 light | 00:31 | 01:12 on paper | 03:15 (l8d) | 03:38 |
| L9 sounds | 00:14 | 00:50 | 01:11 | - |
| L10 hardware | not known | 02:11 domes, 03:04 rails and posts | 03:17 | 03:52 |
| L11 backglass | first file 02:57 | 03:21 | - | - |
| Review beside the real machine | - | 03:11 | - | - |

First full build: r187m71, 03:51. Until then 16 looks builds: l1a to l8e and r187m71 (l8b failed: two versions of `place_models.py`; l8c had two blank signs).

**Read by hand:** 235 points in 27 outlines of what hides the playfield, 22 areas of the layout under the parts, 208 corners in five photos of the house, 94 in ten photos of crypt, trunk, signs and hood.
**Described in numbers:** 37 plates (892 outline points, most of them traced by script), 69 ramp items, 64 hardware items, 53 parts of the spec hidden.

**`looks_lint.py` on the old builds:** l3b 6 meshes with zero normals; l3b and l6a the 13 wires; l6a all 11 blocks over prints that `looks-review.md` lists (point 1); l8c the two blank signs, l8d
none; r187m71 and lstep2 no fault. `lstep2` is the trial of `Looks-Step.ps1` (`builder-next` of 04:27, picture `review\looks\lstep2.jpg`): every check passed.
