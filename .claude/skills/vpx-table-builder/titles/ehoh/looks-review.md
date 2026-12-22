# Elvira's look, reviewed against the real LE (2026-12-22, build l6a; what is done since: build v1tops)

By `table_view.py looks-review.json` (pictures on SERVER only, `review\looks\view`) and the art worker's real VPX still `l6a.jpg`.
"Photo" = Stern's overhead LE photo cf9b4a57. Places are table units (x right, y toward the player, h up). Brightness = part against photo,
with the playfield as 1; a printed part normally comes out at 1.6 to 1.8 there, because only the playfield lies in the shade.
**Tried** = drawn with the change (`table_view.py --try`), so the effect is known. The rest is a proposal.

## The verdict

Playfield, house, crypt, trunk, signs, apron, slings and film strips stand where the photo has them, and they fit together. What still says
"not finished" is, in this order: steel blocks that lie over finished plastics, white hardware, dark steel, and the grey veil of the light.

**Done since (build v1tops, Gary's camera, lamps off: `review\looks\v1tops`): 1, 2, 7, 8, 9, 15, 16, 17, 18.** Still open: 3, 4, 5, 6, 10, 11, 12, 13, 14.

## What a player notices, worst first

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
