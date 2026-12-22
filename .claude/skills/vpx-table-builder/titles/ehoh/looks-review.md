# Elvira's look, reviewed against the real LE

Three rounds, 2026-12-22. The third one counts; the others are kept below for their reasons and numbers.
Places are table units (x right, y toward the player, h up). "Photo" = Stern's overhead LE photo cf9b4a57. Brightness = ours against the photo in linear light, with the
middle of the playfield as 1.

## After M7.1: what is left

The real work from the second round below (its numbers), worst first. "File" = where it is done.

**In M7.1** (build v3num, `review\looks\round2\r189-beside-v3num.png`): 3; 4 and 2 as plain colours; 5 with the skull; 10; and toward the photo's brightness (1 = the photo) in 9 and 12:
garage cover 2.1 to 1.1, plate at the FOR SALE sign 3.5 to 2.0, sign 1.8 to 1.3, BEAST BOOSTER 2.1 to 1.5, kicker hood 2.0 to 1.5, right lane guide 3.2 to 2.7, posts 2.0 to 1.8. The flippers (7)
are yellow too, from looks-hardware.json. The table below doesn't name them again.

| # | What | File | To do |
|:--|:--|:--|:--|
| 1 | Lit inserts lose their letters under GI | looks-ehoh.json ("insert_print") | **Done for the version after M7.1** (builds ip2 and ip3, `review\looks\round2\insert-print-beside-photo.png`). Measured on stills at the cabinet's 3840 x 2160, medians of 62 inserts with print: letters 21 times darker than their plate with all lamps lit (before 8, the photo 36). Under GI alone 31 (before 22), lamps off 46 (before 32). The plates' colours are nearer the photo: Delta E 5 (before 11). No draw call more. How: insert_print.py. Weakest: L99 and L88 (8), L190 and L73 (11). The numbers of the second round below are from stills at 1350 x 2400, where every letter has fewer pixels |
| 4 | The real print under the clear ramps: pool with skull, hooks and white rims, WILD MARKET VALUE, HAND OF FATE ring and pot under the returns | looks-views.json, looks-ehoh.json (floor_views.py) | **Done for the version after M7.1** (builds pv0 before, pv3 after, `review\looks\print-pv3-beside-photo.jpg`; the numbers were measured on pv1). Seven of Stern's photos; the plastic keeps 0.75 to 0.87 of the light and adds 0.04 to 0.07 (measured, taken out). Of the playfield the player sees, 92.0 % is real photo now (86.1 before), in the upper half 88.3 % (78.8); without the shooter lane's plate, which has no print, 94.1 %. Left: under the clear cover the pool is 1.8 times as bright as in the Premium photo with all lamps lit, before and after alike: the cover's haze (looks-ramps.json, light) |
| 2 | Purple stones and wood rims round the four gargoyle brackets; a beige strip is left beside the right bank's slot, x 770-790, y 1090-1240 (photo: blue to purple) | the same | **Done for the version after M7.1** (the same builds): frames, rims, screw holes and the crypt's stones from the overhead photo itself (our masks were too wide), both banks' edges from two slanted photos. **Still drawn by us, a guess in detail:** the pool under the printed film (way of the ring, place of the hole and the strokes read off the bare playfield), wood under ramps and crypt, the red stairs and the lettering THE CELLAR, the dark plate in the shooter lane, the outermost edges. A strip 6 to 12 units wide in each orbit lane, under the clear ramp's wall, is blended from both sides: no photo sees it |
| 6 | Steel without shine or rivets: both ramp flaps, bowl, gate plate | looks-ramps.json (ramp_look.py) | **Done for the version after M7.1** (branch claude/elvira-models, build st5). Each steel part shows what Stern's camera saw there ("seen"); light against the photo: flaps, bowl and gate strap 0.4 to 0.9 before, brackets and guide 0.7 to 2.0, all of them 0.93 to 1.07 now. Also: the left ramp's floor and sides, its brackets, the right ramp's guide and brackets. The rivets were there, in the flap's own grey; their places at the flap's height: (145.5,579.5), (236.2,558.5), (583.6,613.5), (655,632.9) |
| 8 | Black hole above the trunk, x 20-70, y 920-985 | looks-hardware2.json (Hw2Plates) | **Done for the version after M7.1** (branch claude/elvira-plastics, build pm2). The plate lies under the return's floor: x 36 to 80, y 973 to 1021, height 118 (the place in the first column is where it appears on the flat playfield). Its corners are 0.2 to 5.0 units off in up to four photos, its two screws 0.7 to 2.6. The guide beside it: h 0 and 11 to 52.5, drawn on the spec's wall TrunkBackGuide, which stands 5 to 9 right of the real one |
| 11 | Dark blue rims over the pops | looks-ramps.json (ramp_look.py) | **Done for the version after M7.1** (the same build): cut edges are dark blue only where they face the player, light elsewhere; the bent rim of the U is white where the photo has it white |
| 12 | Right lane guide 2.7, clear plate at the FOR SALE sign 2.0, posts 1.8 times too bright | looks-hardware2.json, looks-plastics.json | Darker still |
| 9 | The green tombstone in the garage grey behind its cover | looks-hardware3.json, looks-plastics.json | The target's picture as bright as the prints |
| 13 | Many screws are grey buttons | looks-hardware2.json, looks-hardware.json, looks-ramps.json | **Done for the version after M7.1** (branch claude/elvira-plastics, build pm2). RampScrew.png was a grey button in the stills too. ramp_look.py (screw_top) draws one chrome head for all of them, in meshes with some light of their own. Still grey: two rivets on the control gate's plate |
| 14 | Lit domes flat orange | looks-hardware.json (HwDomeLit), looks-ramps.json ("lamps") | **Done for the version after M7.1** (branch claude/elvira-plastics, build pm2). Deep red with dark ribs and a yellow star. The flat orange came from the lamps' light discs at the domes' tops: they lie 0.6 above the plate now. The star is a little softer than in the photo |

## Third round: the version after M7.1

Build ip5: the joined branches of 2026-12-22, 7:15 AM, with the real print from every photo (floor_views.py) and the fixes named here. Stills at the cabinet's 3840 x 2160, lamps off, GI and all
lamps (`review\looks\round2\k4-ip5-*.webp`); **`third-list.png` has the numbers below on the photo and on our still.** Brightness = table_view.py on the GI still, the photo is 1.

**The verdict:** side by side at this size the two pictures read as the same table. What is left is small or sits at the top, under the clear ramps and round the gargoyles.

| # | What a player notices, worst first | Where | What to do |
|:--|:--|:--|:--|
| 1 | The gargoyles' brackets are flat grey; the machine has bright chrome with a green gleam | the four brackets | **Done for the version after M7.2** (looks-steel.json, build hw15). The hoods show what the LE photo's camera saw in the real ones (ramp_look.py "bent" and "seen"): light 0.68 to 1.07, colour difference 11 to 7. The crypt's two brackets too: 1.17 to 0.97, 18 to 11. Their place, turn and size are the targets' own; the photo has them 1 to 4 degrees turned and up to 3 units off (measured), so the picture is laid on by that |
| 2 | The outer arcs are wide flat dark grey bands; in the photo a narrow wood-brown rim with a dark edge | top left x 20-60, y 80-300; top right x 760-930, y 0-130 (h 60) | **Done for the version after M7.2** (the same). The arcs show the photo's mirrored print, wood and screws: 0.44 to 0.93, 19 to 7. The bright line on them was not theirs: it was the cut edge of the plates BackLeft and BackRight, which end there. Those two are dark now ("PlasticEdgeDark", looks-plastics.json): 120 to 200 before, 52 to 97 now, the photo 30 to 100 |
| 3 | Cream cones under the pop caps, bright beside the dark art | the pops at the back | **Done** for the version after M7.2 (build ip10, `review\looks\round2\pops-screws-house.png`). They are white (manual p46) and stand in the pool's light, which VPX doesn't bounce: painted grey-green now ("popWhite"). Stern's two side photos (0109e8ae, cfec19ed) say 127,204,195 on the left skirt, but his overhead photo, the player's side, only 67,97,92 to 116,117,115 on the three bodies. Ours were 165 to 186 grey, now 88 to 116 red, 115 to 138 green, 111 to 134 blue |
| 4 | The pool's white lines shone through between the film frames | x 640-800, y 230-330 | **Done** for the version after M7.2: "whirl" with a greyer white and lighter darks. Under the tinted cover the brightest tenth is at 0.32 (was 0.41, the photo 0.24) |
| 5 | Too dark: the stairs 0.54, the end of the left ramp 0.39 | (420,300); (105,1290) | **Done for the version after M7.2.** Stairs 0.54 to 0.99: a tint on their print. Ramp end 0.37 to 0.88: its walls, bends and gleams come from the photo, the sheet between them stays clear (looks-ramps.json, "RampEndSeen"), and its walls run on to the cup now. A ball in it is never covered; once it has dropped 50 into the cup, 31 % of it lies behind the rim (both calculated) |
| 6 | Too bright: right lane guide 2.2, clear plate at the FOR SALE sign 2.0, coloured posts 1.9, the lock's floor 3.1 | | **Done** for the version after M7.2 (build ip8, `review\looks\round2\points-4-6-8.png`): guide 1.3, posts 0.8, floor 1.2. The cause was the same for posts, guide and the white lines at the plates' edges: "edge" 1.0, the default. An upright face seen from above then mirrors the sky like a wet road. With 0.1 to 0.3 the colours come through (Hw2Gloss, Hw2Clear, PlasticEdge, PlasticClearEdge). The posts' colours are deeper too. The plate at the sign is not to blame: through it one sees the house's wall, as bright there as beside it |
| 7 | The crypt's mouth is black until its motor has run once | (820,650) | **Done for the version after M7.2.** Until the game has started, about 23 s, GetMech gives exactly 0, and the script read that as open. 0 means shut now; in play the motor stops at 40 at the lowest |
| 8 | A pale smear on the print under the right return | (745,1360) | **Done** for the version after M7.2: the two pots are mirror images (872 - x, same y), so the brew comes from the left one; ring and DOUBLE TROUBLE likewise ("copies" with "ours" in looks-ehoh.json) |

**Found while proving points 3, 4, 6 and 8, done for the version after M7.2 (build ip10, the same picture):**
- **Screws 2.6 times too bright** (the plates' and the ramps', 47 of them): wide white washers with a grey head, where the machine has dark heads with white glints and a thin rim. Mean light 0.42 to 0.27 on the plates (photo
  0.24) and 0.42 to 0.25 on the ramps (photo 0.34). The three slings' screws stand in full light and stay at 0.42 (photo 0.45).
- **The house's walls as bright as its roofs.** Wall against shingles, linear light: ours 0.61, the photos 0.19 and 0.20 in the game's light, 0.28 with the room light on. The artwork comes from a photo with its light in front.
  "shade" in looks-plates.json (plates.py) takes the walls down to 0.23, windows left out. Behind the FOR SALE plate, where point 6 saw it, the wall went from 2.5 to 1.3 times the photo. This corrects "left alone" in the rounds
  below: the owners' photos do show grey-white, but on the roofs.
- **The right pop's cap showed three pink balls with two eyes.** Stern's photos show only scraps of its print, so it is our own drawing, now after an owner's photo: three skulls with orange eyes in their places.

**The last two points, seen in ip11, done in ip12** (GI still against the LE photo; picture: `review\looks\round2\rings-launch.png`):

| # | What a player notices | Where | What was done |
|:--|:--|:--|:--|
| 9 | The steel rings round the lower slingshot posts are flat grey, on the machine bright chrome | (242,1624), (627,1624), h 48 | A chrome cell of their own ("ringSteel"): 101,110,116 to 140,175,185 on the left, the photo 142,182,194. On the right the photo has 245,251,252, a lamp of the photographer's: ours stays like the left one |
| 10 | The launch parts at the right edge are dark | the shooter lane's rail, x 924 to 949, its steel sleeve y 1640 to 1830 | Rail top 27,34,39 to 78,87,96 (photo 78,87,95). Sleeve behind the level 90,96,96 to 127,139,137 (photo 127,138,138); its front end 88,96,95 to 221,228,228 (photo 254, the same lamp). The sides had come out grey, the "edge" trap again (HwLane has 0.3 now): brown like the wood they stand by, 95,80,65 (photo 100,82,68) |

**Fixed in this round, all numbers in looks files:**
- **The beige strip left of the right bank, and a second Elvira face beside it.** The filled-in art came further out than the bank does. The photo shows the real print there, so it is taken as it
  is ("copies" in looks-ehoh.json, "all"). The same for OPEN THE TRUNK beside the left bank (it read "N THE TRUNK"), for the stripes of bare wood round both lane guides, and for the bare strip at the right outlane's edge.
- **Hard white lines at the garage cover and other clear plates:** their edges fainter and greyer (PlasticClearEdge in looks-plastics.json). Gone only with point 6.
- **The joined branches did not build:** the flat photos in `models\playfield-views` had been made anew with numbers that were not in the files yet. The merged numbers have a folder of their own
  now, `models\playfield-print` ("out" in looks-views.json). Whoever tries new numbers takes another folder.

**The ball on a lit insert** (`ball-on-lit-inserts.png`, four balls held on lit inserts, old light order above, new below): no light over the ball or through it. Its mirror image in the lit insert shows a little
more than before, because the light no longer burns it out. No moving ball was looked at.

## Second round: real VPX stills of r189m71

Gary's view, his picture settings, GI on; lit inserts from the all-lamps still. Pictures on SERVER only, `review\looks\round2`: **`second-list.png` has the numbers below on our still and on the photo.**

**The verdict:** it reads as Elvira now, at first glance and in the details of the lower half. What still says "not finished" sits in the upper half and in the light: lit inserts without
readable letters, bare wood where the machine has art or steel, a pale pool and pale lanes, and figures and steel that get no light.

| # | What a player notices, worst first | Where | Owner | What to do | M7.1 or later |
|:--|:--|:--|:--|:--|:--|
| 1 | **Lit inserts lose their letters.** Plate against letters: photo 36 to 1, ours unlit 15 to 1, lit 3.7 to 1 (28 inserts of lamps 20 to 60). Worst: the oil gauge's numbers, GAR-GOILS GONE WILD, DIRECTOR'S CUT, GAPPA ANGRY | all inserts with print | light (claude/nice-poitras-631d7e) | Not bloom (off: 4.0 to 1). The lamp alone is fine (11 to 1); GI on top makes the insert 4 times brighter, the plate stops at white and the letters go on rising (0.05 to 0.22). To try: lamp and plate so dark that both together just reach white; the letters in the playfield picture really black (now 0.007). Gary's screen draws more pixels than the still, which helps a little (2.6 at 675 across, 3.7 at 1350) | **Number**, a small gain: insert intensity 1.0 to 0.3 (looks-light.md measured it: letters 0.41 to 0.31, colour weaker, 72 to 57). The full cure: next version |
| 2 | **Bare beige wood where the machine has none**, about 12,000 of 2.07 million pixels, all above y 1240 | left edge x 0-14, y 227-361 and right edge x 910-952, y 298-686 (photo: nearly black); round the stairs' brackets x 315-343, y 342-434 and x 471-540, y 404-455 (photo: dark teal glitter, purple stones, only a rim 5 wide is wood); beside the house x 330-371, y 183-325 and x 450-490, y 173-282; above the trunk x 46-99, y 908-962 (photo: blue); the slots of the target banks x 118-135, y 1028-1200 and x 784-815, y 1091-1240 (photo: dark hole with a thin wood rim) | claude/elvira-looks (the plain fill of playfield_image.py) | Edges and slots dark. Glitter and stones are to be seen in 0109e8ae and cfec19ed; their cameras are in looks-crypt.json | **Number** for edges and slots: outlines with a dark colour in looks-ehoh.json, "ground". Glitter and stones: next version |
| 3 | **The shooter lane's upper half is pine; on the machine a smooth dark plate lies there** (steel by its shine): photo 92,80,82, ours 201,155,114. It is half of the largest plain area on the screen | lane from about y 640 down to a pointed cut-out, tip about (890,1175), right leg to about (917,1342) with a screw at (911,1318); read off two photos, +-10 | claude/elvira-plastics (shooter lane) | Flat in the playfield picture is enough: dark brown-grey, a soft streak of light along it. The wood below is right | **Number**: one outline with a colour in "ground" |
| 4 | **Wrong playfield under the clear ramps**: pale pool and pale lanes, pool 131,175,185 against 48,90,96; left lane 99,101,108 against 52,72,94; right lane 115,137,152 against 39,50,73 (Premium photo, less glare); a purple web smeared under the lower ends of the returns | pool x 540-620, y 300-480; lanes x 60-110, y 440-620 and x 860-900, y 500-700; web x 105-165 and x 690-790, y 1330-1420 | claude/elvira-looks | Lanes: dark slate blue with one lighter beam in front of each car. Pool: no marble. 0109e8ae and cfec19ed show the real print from y 330 on (dark green, skull, hooks, white rims) and WILD MARKET VALUE, which is a smear in ours. Under the returns the overhead photos show the HAND OF FATE ring, the pot and its insert through the clear plastic | **Number** for lanes and pool: "left lane, headlights" #9fb8c2 and "right lane, headlights" #8fb4c2 to about #34486a, the pool's "swirl" to a third of its light. The real print: next version |
| 5 | **Gargoyles nearly black, skull dull**: 63,54,57 on the screen at the house. Pewter is right (owners' photos), but there the forehead reads 165,142,142 beside white print | the four gargoyles, CryptSkull | claude/elvira-models | They get no light at all: `disable_lighting_top` 0, every other print has 0.25. Set 0.25 or more and compare with the owners' photo | **Done** for the gargoyles (`e5333b9c7`, newer than r189m71). Skull: **number**, "lit" 0.25 |
| 6 | **Steel is flat grey**: no shine, no rivets. Left flap 0.6, top left bowl's side 0.8, its cover 0.7; the gate plate top right is dark where the photo has a bright edge | flaps (225,690) and (612,650), bowl (90,60), plate (845,70) | claude/elvira-ramps-look-96873f; gate plate claude/elvira-models | VPX's sky is dark, so nothing shines by itself: paint the soft light-to-dark run of the photo into the steel pictures. Two rivets on each flap: (161,595), (245,576), (586,596), (651,613), +-5 | Next version |
| 7 | **Flippers olive**: 175,162,14 against 246,217,2, half as bright | both bats | claude/elvira-plastics (HwBat) | Olive is only dark yellow. VPX gives flippers no GI, and `base_color` (240,207,2) has nothing left to add. The full yellow needs a thin bat face (mesh without collision, light 0.25 or more) that follows the flipper's angle; looks_build.py's "follow" knows no flipper yet | Next version |
| 8 | **Black hole above the trunk** | x 20-70, y 920-985, end of the left clear ramp | claude/elvira-ramps-look-96873f | A brushed steel plate with two screws lies there, like the pair at the ramp's upper end. The guide beside it, from (75,960) to (105,905), shows its bright face in the photo | **Done** for the next version |
| 9 | **Garage front washed out**: its clear cover is 2.1 times too bright, the green tombstone behind it grey | (275,365), Pl_GarageCover58 | claude/elvira-plastics | Less white in the clear plate (as done for RampClear); the target's picture as bright as the other prints | **Number**, not tried: a clear material of its own for this plate and Pl_SaleSign52, with less white. Tombstone: next version |
| 10 | **Prints on the right ramp's cover too faint**: by eye the three film frames are half as strong as in the photo, and the two monster faces on the right can't be made out | x 650-900, y 180-340, RampCoverRight.png | claude/elvira-ramps-look-96873f | Opacity 0.80 and 0.63 now: 0.95 and 0.85. A darker pool (4) helps too | **Number**: "alpha" 0.8, 0.78, 0.78, 0.62 in looks-ramps.json |
| 11 | **Dark blue lines over the pops**: the rims of the clear cover. In the photo the curved rims are bright white; only the straight lips that face the player are blue | round (640,300) to (880,250) | claude/elvira-ramps-look-96873f | RampClear.png has the light tone already (214,212,232): use it for the curved rims | Next version |
| 12 | **A few prints too bright**: BEAST BOOSTER 2.1 (its letters vanish when lit), FOR SALE 1.8 and the clear plate before it 3.5, kicker hood 2.0, right lane guide 3.2, posts 2.0, the ramps' brackets 1.9 | (793,916), (515,352), Pl_SaleSign52, (850,1040), RightLaneGuide, Hw2Posts, LookRampMetalParts | claude/elvira-crypt3d-55aaf4; clear plate claude/elvira-plastics; guide and posts claude/elvira-house3d; brackets claude/elvira-ramps-look-96873f | Pictures or colours down by that factor (in linear light) | **Number**: "tint" in looks-crypt.json (then `plates.py build`), colours of the guide and the posts |
| 13 | **Many screws are grey buttons**, the photo has bright chrome | e.g. (105,1240), (785,1050), trunk, right bank | claude/elvira-house3d | Take RampScrew.png, which looks right | **Done** for the next version |
| 14 | **Lit domes are one flat orange-red**; the real ones are deep red with a yellow star in the middle | the five red domes | claude/elvira-plastics (HwDomes), light | A yellow middle in the lit picture | **Done** for the next version |

"Number" = a value in a looks file: nothing in play changes. What came of them: "After M7.1" above.

**The five things the coordinator saw:** ramp flaps: right (6). Garage: it is the pale cover, not a flap (9). Beige strips at both sides: right, there is no wood there (2). Bare shooter lane:
built since, only the dark plate is missing (3). Dark lines over the pops: right, wrong colour (11). Olive flippers: right (7).

**Left alone.** The crypt's mouth is a black rectangle only in these stills: the motor hasn't run yet. In a game the scoop rests closed (460 to 500 in the test
logs) and the green door shows; at 955 the skull looks out as in Stern's photo (both seen in stills, `r189-crypt-500.webp`, `-955.webp`). The house is greyer than in Stern's blue-lit photo; owners' photos show it grey-white. The back panel and the cabinet
sides were too bright: corrected in looks-backpanel.json ("tint") and built into models/backpanel. In a VPX still the panel went from 1.59 to 1.02, the left side from 1.23 to 0.98,
the right one from 1.61 to 1.28.

**Before `table_view.py --still`:** it uses the masks of the last `--only pictures` run in the "out" folder, whoever made them. Run that first with the pack of the still, in an "out" folder of your own.

**How to take such stills.** VPX draws a still at the size of its window, and the window is never larger than the screen: upright 675 x 1200 on SERVER, then enlarged. `AAFactor = 2.0` in the ini
doubles that. **The cabinet's real 3840 x 2160**: the window lying down, `PlayfieldWidth = 1920`, `PlayfieldHeight = 1080`, `AAFactor = 2.0`, Gary's own view values (rotation 270, FOV 30, scales 1.05 and 1.2), width 3840 and
height 2160 in the capture file; the table's top is then on the left (`review\looks\round2\view-4k.ini`). With `FXAA = 7`, `Sharpen = 2`, `SSRefl = 1` it has the cabinet's picture settings. Lamps: `AT_LAMPSHOW` 0-0 (off), 171-174 (GI), 1-999 (all).

    python -X utf8 scripts/table_view.py titles/ehoh/looks-review.json --only pictures --pack <build>/pack
    python -X utf8 scripts/table_view.py titles/ehoh/looks-review.json --still <still>        every part's brightness and colour, worst first

## First round (build l6a)

By `table_view.py looks-review.json` (pictures on SERVER only, `review\looks\view`) and the art worker's real VPX still `l6a.jpg`.
"Photo" = Stern's overhead LE photo cf9b4a57. Places are table units (x right, y toward the player, h up). Brightness = part against photo,
with the playfield as 1; a printed part normally comes out at 1.6 to 1.8 there, because only the playfield lies in the shade.
**Tried** = drawn with the change (`table_view.py --try`), so the effect is known. The rest is a proposal.

### The verdict

Playfield, house, crypt, trunk, signs, apron, slings and film strips stand where the photo has them, and they fit together. What still says
"not finished" is, in this order: steel blocks that lie over finished plastics, white hardware, dark steel, and the grey veil of the light.

**Done:** 1, 2, 5 to 10, 12, 14 to 18. 3, 4, 11 and 13 go on in the second round (its 7, 6, 9 and 4).

### What a player notices, worst first

| # | What | Where | Owner | What to do |
|:--|:--|:--|:--|:--|
| 1 | **Plain steel lies over finished plastics.** Collision walls with a flat top at h 60 cover prints at h 50 to 58: the red strip with the car, the faces and Elvira is gone, so are the skull corner top right and the crypt's right foot | TopLeftArc over LeftStripFaces 98 %, BackLeft 100 %, LeftPlanks 47 %; TopRightArc over BackRight 99 %; TrunkBackGuide over LeftPlanks 81 %; TrunkBlock over TrunkTargets 57 %; ShooterLaneWall over RightTargets23 55 %; LeftOrbitLowerGuide over LeftStrip24 92 %; LeftRampGuide over RightStrip16 76 %; RightBankBlockTop over RightEyes 89 %; RightOrbitGuide over LaneRight26 45 %; LeftOrbitDivider over InnerOrbit 56 %; CryptRightWall over CryptFootRight50 72 % | claude/elvira-looks | **Done.** Ten walls are drawn as thin steel (looks-hardware2.json, "parts"); ShooterLaneWall keeps its sides and loses its top ("no_top" in looks-ehoh.json). All eleven keep height, place and collision: check_play_same.py finds the same solid parts as in r185m71 |
| 2 | **White hit targets** in front of the gargoyles, 5 to 10 times too bright | sw45 (362,459), sw46 (495,446), sw74 (627,822), sw75 (745,864) | L10 (target faces: house worker) | **Done:** steel hoods (looks-hardware2.json) |
| 3 | **White flippers with red rubber** | (276,1776), (592,1776) | claude/elvira-plastics (L10) | Yellow bat, dark grey rubber: photo 223,196,31 |
| 4 | **All ramp steel is 3 times too dark**, the U-turn's bowl 5 times. In VPX (l6a.jpg) flaps and brackets are black | LookRampLeftSteel, LookRampMetalParts, the bowl at x 45 to 165, y 20 to 130 (bright brushed steel, in the player's top left corner) | claude/elvira-ramps-look-96873f | Material RampSteel is a mirror (type 1) and has only a dark sky to reflect. Try type 0 with the brushed picture brightened to the photo's 98,98,100, or some `disable_lighting_top` |
| 5 | **Grey veil over the upper half**, all prints lose contrast there | VPX still, under the clear covers and the house | light session | It is on this already (veil builds). Part of it is there with the lamps off: the crypt's upright front is grey with vertical streaks, the roof above it clean. Screen-space reflection 1.0 smears upright prints (looks-light.md), so 0.5 or off should show there first (not tested) |
| 6 | **Halos of the red domes** are as wide as the plastics, they redden the cabinet side | L184, L186, L188, L191, L195 (intensity 5, radius 140) | light session | Smaller and weaker; in the photo only the dome glows, with a yellow spot |
| 7 | **Black speckles** at the FOR SALE sign, only while lamps are lit | about (480,345), left edge of the sign and the floor below it: 39 pixels in l2a, 927 since the sign came in (l5a, l6a), none with the lamps off | light session | **Gone** since l7a: normals of length 0 in the meshes, mended by looks_build.py (mend_normals). Lit stills round the sign: 186 single black pixels in l6a, 0 in l7a and hw1 |
| 8 | **8 light beams and 5 helper spots of our own script drawn as wires**, some stand on the film strips and in front of the skull | sw34, sw35, sw39, sw40, sw41, sw43, sw71, sw76, CryptEnter, TrunkEnter, TrunkMouth, HouseTop, Backdoor | claude/elvira-looks | **Done:** in "hide". The sw parts are optos (the spec's own sources), the other five are spots of our own script and have no wire on the machine. The real rollovers (sw1, 2, 5, 6, 32, 63, 64, 83, 22) stay |
| 9 | **White posts and white rubbers** everywhere; the machine has black rubber on dark or steel posts | 18 posts, 17 rubbers; most seen: Post_TopLane* (629 to 811, 121 to 212), LOutlaneAdj (43,1325), ROutlaneAdj (834,1325), TrunkPlateBand (67,1302), RightBankTop (801,1056) | claude/elvira-plastics (L10) | **Done:** looks-hardware2.json |
| 10 | **Top lanes:** flat teal slabs on white posts | LaneHood1 to 3, x 600 to 811, y 120 to 215 | claude/elvira-plastics (L10) | Ribbed see-through teal guides with a screw at each end |
| 11 | **Garage front:** the door has its face now, the rest is missing: poster with four figures behind it, blue GARAGE tile left of it, steel bracket | tile about (239,393), poster about (271,325), read off the photo for h 50 and 60 | claude/elvira-plastics (L10) | Two small plates; the photo shows both |
| 12 | **Gate brackets** missing, the gates are thin wires in the air | TopRightGate (828,90), ControlGate (582,54) | claude/elvira-plastics (L10) | A steel plate with two screws; the top right one lies from (800,137) to (858,68), read off the photo for h 70 |
| 13 | **Plain fill in the playfield picture, seen through the clear ramps** | right ramp's U-turn: smeared teal with a grey-green fan, x 590 to 860, y 200 to 440 (45,900 px of the player's picture with the lane below it); right lane: flat teal with a hard edge to the wood at y 640 to 653, x 862 to 921 | claude/elvira-looks | Lawn green runs on to about y 330 in the photo; soften the edge at y 645. Low contrast is enough, it is all behind plastic |
| 14 | **Shooter lane:** no launch mechanism, no lane rail | x 885 to 950, y 1250 to 2000 | claude/elvira-plastics (L10) | Black rail, steel plate and yellow part at about (936,1712). Low: at the picture's edge |
| 15 | **BEAST BOOSTER frame** too light: against the photo 1.7 times as bright as the sign in it | (793,916) | claude/elvira-crypt3d-55aaf4 | **Done** (`0afeea7c4`) |
| 16 | **FOR SALE sign** too bright for its place, nearly 3 times the other prints | (530,350) | claude/elvira-crypt3d-55aaf4 | **Done** (`0afeea7c4`) |
| 17 | **Gargoyles and skull** not in the build yet; in the review picture they fit (1.8, as the prints) | | claude/elvira-looks | **Done** (l7a) |
| 18 | Gap under the back panel beside the house, thin strips of backdrop outside both cabinet sides | x 617 to 650, y 0; up to 24 px of 2160 near the player | claude/elvira-backpanel | **Done** in looks-backpanel.json: built again, in v1tops |

Looked at and left alone: the house is paler than in the photo (blue light falls on it there; owners' photos show grey-white). The clear ramps
let through what the photo shows, within 20 %. Apron, cards, slings, trunk, crypt, kicker hood, wings: no fault found.

## The play side

Real ball paths out of the suite of r170m611, 1605 places, seen from the player's eye.

| Way | Half the ball or more hidden | By what |
|:--|:--|:--|
| plunge, left orbit, right loop | 12 %, 22 %, 21 % of the places | house, film strips, crypt, pop caps, domes, apron |
| left ramp, right ramp | 0 % (9 % and 22 % seen through clear plastic) | |
| house | 79 % | the house itself: the ball is upstairs, behind it |
| garage | 51 % | the left ramp over the lock lane |
| crypt, trunk, FOR SALE | 0 % | |

**These parts stand on the machine too, at the same places in the photo.** I found no stretch where ours hides a ball and the real
machine doesn't. (The wires of point 8 crossed a ball at 5 places; they are gone.) The back panel hides at most a fifth of a ball right at the back wall.

**Lamps.** Hidden inserts: L11, L14, L99, L132; the photo can't see them either (looks-ehoh.json, "hidden"). House lamps 138 to 148 glow in their
windows now. Twelve GI bulbs stand inside solid walls: L173, L173_1 to _4, L172_2, L172_3, L174_5 to L174_8, L174_13; most of them come free with point 1.

## The camera of the stills, and Gary's choice

Gary sees the Legacy view of the cabinet's ini on a 3840 x 2160 screen, turned 270. Checked against the cabinet's own still of this table: 71 inserts,
0.1 px rms. A portrait still shows the same picture only with **ViewCabRotation 0, ViewCabFOV 50.942, ViewCabScaleX 1.2, ViewCabScaleY 1.05** (the lens
counts along the picture's height, and the scales along the screen). `server-cabview.ini` had only the rotation changed: up to 307 px off. The corrected values are proven in VPX: `l6a-gary-view-lamps-off.jpg`, 69 inserts,
no shift measurable.
With rotation 270, PlayerX moves the picture up and down, PlayerY sideways.

M7.1 keeps today's view. After he has seen it, Gary may choose (pictures: `view-*.png`, all three in `views.png`):

| | Values | House on the screen | Table | Lower end |
|:--|:--|:--|:--|:--|
| today | as in his ini | 85 %, turret 75 %; the top 247 px are cut | as now | last 96 px cut |
| whole-house-5 | ViewCabScaleX 1.00, ViewCabPlayerX 83 | all | 5 % shorter, same width | last 144 px cut |
| whole-house-10 | ViewCabScaleX 0.95, ViewCabPlayerX 24 | all | 9.5 % shorter, same width | all of it shows, with a strip of 56 px of backdrop below it |

Shifting alone (PlayerX 142) shows the whole house too, but pushes the apron off the screen.

## Again after a change

    python -X utf8 scripts/table_view.py titles/ehoh/looks-review.json [--try] [--only pictures|ball|views] [--pack <folder>]

About 4 minutes for pictures and ball. Limits: its light is the environment picture alone (no lamps, no bloom), clear plastic is only close to VPX's.
For light, veil and halos look at a real still.
