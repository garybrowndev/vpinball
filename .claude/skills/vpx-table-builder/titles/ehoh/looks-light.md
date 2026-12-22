# Elvira's light: what VPX can do, the proposal, the test (M7, L8)

Written 2026-12-22. **Nothing here is built.** The values are in `looks-light.json`, each with its reason. They can be judged only with the art in.
"Measured" = from a recording or a render. "Model" = calculated by `scripts/light_model.py` from VPX's own formulas. "Estimated" = neither.

## 1. What is wrong with today's light

- **GI does nothing on the open playfield.** White playfield in our own renders (r91lp, r97lp): 161 of 255 with the lamps off, 162 with all of them on
  (measured). The 38 bulbs sit at the edges and reach 110 units; 76 % of the open playfield gets no light from them (model).
- **The table's two scene lights light only the balls.** On this VPX (BGFX) their range is set for the ball shader alone (`Renderer.cpp:908`). Every other
  part has range 0, and that makes their light 0 (`material.sh` DoPointLight). Two white surfaces in the render confirm it. So `light_emission_scale` is a
  dead knob for the table, and brightness comes from the environment image and the lamps only. This is an engine fault; we work around it.
- **Toys and plastics never get GI.** A light brightens the playfield under it and nothing else.
- **Lit inserts can't be dim.** VPX shows "art + lamp" as soon as the level is above 0 (`fs_classic_light.sc`), so a faint lamp already gives the full art.

**The model against the renders:** white playfield 161.6 (render 161), white apron 173.4 (173), GI spots within 3 to 11 of 255.

## 2. What VPX offers without engine changes, and its cost

Measured costs are from `looks-speed.md` (this table, 4K, RTX 3080, mean per frame) and the settings audit (other tables).

| Effect | How it works (source) | For Elvira | Cost per frame |
|:--|:--|:--|:--|
| Environment image | Light on every part, from all sides; `env_emission_scale` x `global_emission_scale` | The base level, dimmer than now | None of its own: part of every pixel |
| Lamps | Inserts show the playfield image, unlit ones are skipped (`light.cpp:605`). GI and flashers multiply what is under them | 5 fill lights added | **Measured:** all 138 lights 0.20 ms (64 bulbs 0.17, 74 inserts 0.05). Fills: about 0.2 ms more (estimated: 1.7 playfields at the bulbs' cost per area) |
| Light from below | Lit bulbs go into a small picture (a quarter of the size), blurred, added to clear parts (`RenderView.cpp:1174`, `fs_basic.sc:240`) | Clear plastics glow | **Measured:** 0.04 ms, in the lamps' cost already. The 15 clear parts themselves: 0.11 ms, they are drawn every frame |
| Playfield reflections | The table drawn again, mirrored. Solid still parts once and kept, moving and clear parts every frame (`RenderProbe.cpp:349`) | On, weaker (0.15) | **Measured:** 0.33 ms. 0.08 of it for moving and clear parts, and that part grows with them |
| Screen-space reflections | Full 4K pass, 12 texture reads a pixel, 44 where it reflects | On, at VPX's default | **Measured:** 0.34 ms |
| Ambient occlusion | Full 4K pass, 32 texture reads a pixel. `DynamicAO` 0 = kept in the still picture, free | On; for still parts only if the stills allow it | **Measured:** 0.76 ms |
| Bloom | Bright parts at a quarter of the size, two blurs | On, weaker (1.0) | **Measured:** 0.10 ms. The strength is free, only 0 saves it |
| Shadows | Only balls cast them, per light, worked out per pixel (`ball_shadows.sh`) | On for the 38 GI bulbs | **Measured:** 0.01 ms with one ball and all 64 bulbs |
| Falloff | `(1 - distance / falloff) ^ power` | Per kind, in the JSON | The covered area counts, not the curve |
| Tone mapper, colour table | One step at the end | Neutral, no table | The same for each mapper |
| Baked light (vpx_lightmapper) | Rendered in Blender | Not possible: no Blender here | - |
| Sharper picture | Render at 1.25x or MSAA 4x | No | **Measured** (Black Pyramid, median): +1.7 ms and +1.1 ms |

**The rule that decides the speed:** parts that neither move nor are clear are drawn once and kept. They cost next to nothing per frame, whatever their
detail. So the toys and plates must be `static_rendering`, and clear plastic is the expensive material.

## 3. The proposal in short

| What | Now | First version | Why |
|:--|:--|:--|:--|
| Base brightness (`global_emission_scale`) | 0.52 | 0.40 | Dimmer room, so lamps count |
| GI | 38 small glows | the same, weaker, plus 5 large fills on the same lamp numbers | Darkest 5 % of the playfield gets 0.7 of the median. Bigger bulbs instead would need 7 to 21 playfields of drawing |
| Tone mapper, colour table | Reinhard, contrast table | Neutral, none | Colour error 1.2 against 4.2 (model, 300 colours) |
| Playfield material | grey 180, sheen 150 | white, sheen 48 | The photo brings its own |
| Insert areas in the playfield image | as in the photo | 0.62 of the sRGB value | A white insert under GI: unlit 129, lit 251. Without: 212 and 253 |
| Inserts | strength 2.5 | 1.0 | GI brightens them again, and at 1.0 the letters stay readable |
| The five red domes | glow 140 wide, strength 5 | 30 wide, strength 3, yellow in the middle | On the LE photo only the dome glows (looks-review.md). A guess until a still shows it |
| Reflection, bloom, screen-space reflection | 0.29, 1.8, 1.0 | 0.08, 1.0, off | They lay grey over the art |
| Printed plates, plastics, toys | - | `disable_lighting_top` 0.25 | Stands in for the GI they can't get |

What the art becomes (model, GI on, middle of the playfield):

| Art | 188 grey | 128 grey | 60 grey | 200 30 30 | 40 70 160 | 120 50 140 |
|:--|:--|:--|:--|:--|:--|:--|
| With the proposal | 184 182 179 | 123 122 119 | 56 54 52 | 199 36 33 | 40 68 153 | 116 46 132 |
| Today | 124 | 87 | 46 | 140 28 28 | 34 50 112 | 84 39 97 |

**The weak spot:** when GI goes off, the playfield falls to 0.45 and the toys stay at 0.95. `disable_lighting_top` is the first value to judge by eye.

**On the real art** (M7.1 stills of the ramps session, SERVER, `check_light.py`; section 7 says what each build is):

| GI on | Limit | Old light (veil-base) | First plan (veil-plan2) | Plan with white fills (veil-lp) | Section 7's values (veil-end) | The same, fills +15 % (veil-e_fill) |
|:--|:--|--:|--:|--:|--:|--:|
| Brightness of the art, 1 = its own colour | 0.9 to 1.6 | **0.46** | 0.97 | 0.91 | **0.87** | 0.94 |
| Darkest 5 % against the median | 0.6 | 0.91 | 0.72 | 0.73 | 0.75 | 0.73 |
| Brightest 5 % against the median | 1.8 | **2.19** | 1.60 | 1.55 | 1.50 | 1.52 |
| Colours moved (Lab a or b) | 2 | **3.5** | **3.0** | 1.1 | 0.5 | 0.7 |
| Colour strength | 0.9 to 1.1 | **0.80** | **0.85** | 0.95 | 0.98 | 0.97 |
| Checks failed, of 18 | 0 | 10 | 4 | 0 | 2 | **0** |

**So: section 7's values, and the fills 25 % stronger with the single bulbs at 0.6** (0.8 before, so that their spots get no hotter). 15 % more fill gave 0.07 more brightness, so 25 % should end near 0.98. Not
seen yet.

**The colour check is a new one.** The old one, a mean colour error of at most 4, never passed and could not: with all lamps off, where no light can tint anything, the art scores 9.8, and with GI on 8.8. It
measured fine print and half a pixel of misalignment. Now it looks at what a light does: how far the colours move and how strong they stay, over 9 x 9 units.

## 4. How it stays under 6.1 ms

**The sum** (99 % of the frames, ms):

| | 99 % | From |
|:--|--:|:--|
| Today in play | 4.85 | measured, 88 s |
| Today, all lamps lit, one ball rolling | 4.81 | measured, 3646 frames |
| The light plan: five fills, ball shadows | +0.22 | measured with l1b |
| Clear plastics (L2, L3), about 20 more | +0.15 | estimated: 0.007 each |
| Lamp faces, more moving parts (L4, L5) | +0.1 | estimated |
| The playfield art and the inserts that show it (L1) | +0.17 | measured with l1b |
| Five more balls in multiball | +0.25 | estimated: 0.05 each |
| **With everything, nothing given up** | **about 5.7** | 0.4 left |
| **With steps 1 and 2 below** | **about 4.8** | 1.3 left. The two together saved 0.97 (measured with l1b) |
| **Measured with everything in (r187m71), in play** | **4.10** | 2.0 left, 12501 frames, none over 6.1 |
| **... and in the lamp show** | **5.02** | 1.1 left, 1202 frames, none over 6.1 |

**Steps 1 and 2 are taken, and that is enough.** They cost the least looks and bring the most time. The rest is a reserve, one step at a time:

| Step | Given up | Saves, ms |
|:--|:--|--:|
| 1 | Screen-space reflections | 0.34 |
| 2 | Ambient occlusion on moving and clear parts (still parts keep it) | 0.76 |
| 3 | Moving and clear parts in the playfield's reflection | 0.08 |
| 4 | The playfield's reflection altogether | 0.27 to 0.33 |
| 5 | The reflection shows still parts and balls only | 0.16 to 0.22: saves less than step 4 and looks worse, so skip it |
| 6 | Clear plastics that hide no lamp: solid | 0.007 a part |
| 7 | Five fills down to three | about 0.1 (estimated) |
| 8 | Bloom | 0.10 |

**Why no reflection beats half a reflection** (SERVER stills of r187m71, all lamps; the strength is only 20): without it the picture is hard to tell from the full one. With still parts only, things show up
in the reflection that clear or moving parts hide otherwise: mirrored lettering on the house's wall, a bright line beside the right ramp.

**Not worth touching:** ball shadows (0.01), the light from below (0.04), the inserts (0.05). **What costs and what doesn't for L2 to L7:** solid parts that stand still are free,
however detailed. A clear part costs 0.007, a full-screen effect 0.1 to 0.8.

If the art leaves more than 1.1 ms over after steps 1 and 2, MSAA 4x would fit (+1.1 on Black Pyramid, measured): smoother edges on ramps and toys. It can go into the
table's own ini. That is a question for Gary, not part of this plan.

## 5. The test, for the day the art is in

**What gen_table.py must do first:** read `looks-light.json` as its `_about` says. New parts: the five fills, added to `Lights(171)` to `Lights(174)`. `check_lamps.py`
must expect them. Everything else is a changed value.

1. **Pictures** (SERVER, 4 copies of about 40 s):
   ```powershell
   pwsh -File scripts/Play-Test.ps1 -Title ehoh -Rev <rNtest> -LampShow '0-0,171-174,1-137,1-999' -Tag light1
   python -X utf8 scripts/check_light.py --looks titles/ehoh/looks-light.json --pack F:\Spike2\builder\elvira\build\<rNtest>\pack --pics F:\Spike2\builder\elvira\build\<rNtest>\light1
   ```
   Look at each still too, and at `138-148` (windows) and `180-195` (flashers). The stills show Stern's photo: they stay on F:.
2. **Numbers that must pass** (`test.limits`): brightness of the art under GI 0.9 to 1.6 (1 = its own colour) · darkest 5 % at least 0.6 of the median, brightest at most
   1.8 · under 2 % of the points without light · colour error at most 4 · under 1 % clipped · at most 3 inserts weaker than 2.0 times dark or 3.0 times GI (section 9).
3. **Speed** (cabinet, about 6 min):
   ```powershell
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag light1
   ```
   Pass: 99 % at most 6.1 ms in every scene, no late frame. Add the row to `looks-speed.md`. Single effects are quicker with a switching copy
   (`speed_pack.py`, `Measure-Speed.ps1 -Plan`), and `still_diff.py` says what each one does to the picture.
4. **Gary's eye,** only after 1 to 3 pass: toys against the playfield with GI on and off; is it too dark with the lamps off; do lit inserts stand out.

**The check was tried on known cases:** today's real renders fail (brightness 0.48, 41 % of the points without light). Made-up stills with invented coloured art: the proposal
passes 17 of 17. Without the fills, with the old colour table, and with undimmed inserts it fails, each on its own line.

**r187m71 (all the art, this light), 2026-12-22: 19 of 19 pass,** on SERVER and in Gary's own view on the cabinet:

| | Limit | SERVER | Cabinet |
|:--|:--|--:|--:|
| Brightness of the art, GI / all lamps | 0.9 to 1.6 | 0.97 / 0.98 | 0.95 / 0.96 |
| Darkest 5 % against the median | at least 0.6 | 0.72 / 0.72 | 0.72 / 0.73 |
| Brightest 5 % against the median | at most 1.8 | 1.57 / 1.56 | 1.65 / 1.64 |
| Colours moved | at most 2 | 0.63 / 0.46 | 0.78 / 0.76 |
| Colour strength | 0.9 to 1.1 | 0.97 / 0.97 | 0.99 / 0.99 |
| Points without light, % | at most 2 | 0.00 / 0.16 | 0.49 / 0.49 |
| Weak inserts, against dark / against GI (by the old spot in the middle, limits 2.0 and 1.6) | at most 3 | 0 / 0 | 2 / 1 |

On SERVER it was 17 of 19 at first: 5 and 4 weak inserts. All of them (L11, L14, L99, L99_1, L132) lie under parts that cover them on the real machine too, so `test.hidden_inserts` takes them out of the
count. The two weak ones on the cabinet are L133 (1.3) and L37 (1.9).

## 6. Not known

- What steps 1 and 2 do to the picture. A first look: only the fronts of the flippers and outlines of clear parts change clearly (Delta E above 5 on 0.3 and 0.5 % of the table). Those stills were
  packed with loss, so smaller changes could not be told from the packing. VPX writes no other format, so `still_diff.py` now averages squares of 10 x 10 pixels first.
- Whether the photo's own shadows plus ambient occlusion are too much. The model leaves out ambient occlusion, reflections and everything standing on the playfield.
- Twelve GI bulbs stand inside steel walls and will show once those walls' tops are gone. The plan has room for them (model): 1.01 to 1.53 of the art's own colour at the bulb, only L172_2 (864, 1546) reaches
  1.68 beside it; the limit is 1.6.
- Black speckles at the FOR SALE sign (looks-review.md): in the cabinet stills of l1b (6 pixels), l5a and l6a (about 760) with all lamps lit. None in 20 SERVER stills of an M7.1 build with all lamps lit, and none in
  l1b with the light plan. With the lamps off l6a has none, so a lit lamp makes them;
  the scattered pattern looks as if screen-space reflections or ambient occlusion spread them. **At 4:13 AM they were gone:** none at the sign in four cabinet stills of r187m71 (the new light, screen-space
  reflections off), and none in four of the unchanged l6a either (all lamps, GI alone, flashers alone, ambient occlusion for still parts only). So they don't come with every take and the cause is not
  found. What is left there is one thin broken line, the edge of the clear right ramp seen end-on.
- The insert colours in the model are examples, not read from the photo.
- The colour limit (4) comes from invented art. If the real art misses it narrowly, look at the picture before changing a value.
- The lamp show runs only while the game boots, and booting alone costs 0.5 ms at 99 %. A show later in the game would give a cleaner worst case; that needs a change in `templates/autotest.vbs`.

## 7. The grey veil: what makes it, one change at a time (2026-12-22)

Build r181m71 (M7.1, light as before the plan). One value changed per copy, one still each on SERVER with all lamps lit, front view. 20 fixed open places of the art, 12 of them in the lower half, each the
same in the playfield image and in the LE photo (colour error 1.4). **Veil** = white that lies over the art, in % of full white (linear light; a line fitted through the 20 places x 3 colours).
**Art** = how much of the image's own brightness arrives. All measured.

| Copy | Veil, % | Art | Colour error (Lab) | Colour strength |
|:--|--:|--:|--:|--:|
| LE photo | 0.2 | 0.99 | 1.4 | 1.00 |
| **M7.1 as it was** | **4.28** | **0.30** | **10.3** | **0.65** |
| Neutral tone mapper instead of Reinhard | 2.17 | 0.34 | 8.4 | 0.77 |
| All bulb lamps away (GI, domes, floods) | 2.42 | 0.33 | 10.5 | 0.65 |
| Playfield material without sheen | 2.95 | 0.30 | 7.7 | 0.70 |
| No playfield reflection | 3.42 | 0.30 | 9.3 | 0.64 |
| No bloom | 3.61 | 0.30 | 9.2 | 0.67 |
| Playfield material white instead of grey 180 | 4.85 | 0.42 | 9.1 | 0.75 |
| Exposure 1.5 | 6.74 | 0.43 | 10.6 | 0.74 |
| No colour table | 5.44 | 0.29 | 14.1 | 0.60 |
| No ambient occlusion | 4.60 | 0.30 | 10.2 | 0.65 |
| No screen-space reflections | 4.29 | 0.29 | 10.4 | 0.65 |
| Clear parts not drawn | 4.31 | 0.30 | 10.4 | 0.65 |
| Clear parts without clearcoat | 4.32 | 0.31 | 10.4 | 0.65 |

**The cause is not one thing.** Five layers of grey (tone mapper, lamps that add instead of brighten, sheen, reflection, bloom) lie on art that arrives at 0.3 of its brightness, so the veil is an eighth of what one
sees. **Not the cause:** the clear plastics, screen-space reflections, ambient occlusion. No part with `Opacity80` is drawn any more. The milky look of the clear parts was mostly the white discs of the GI
bulbs, which hung 30 above the playfield, in front of them: in the still without clear parts the haze is still there.

With the plan GI is not equally strong everywhere, and that disturbs the fitted line. So here the veil is read directly: the light in the colour of which the image has none (less than 2 %), again in % of white.

| All lamps lit | Veil, % | Art | Veil against art | Colour error | Letters on lit inserts (0 = black, 1 = gone) |
|:--|--:|--:|--:|--:|--:|
| LE photo | 1.2 | 0.99 | 1.2 % | 1.4 | - |
| M7.1 as it was | 3.77 | 0.30 | 12.6 % | 10.3 | 0.55 |
| The light plan as merged (54c3e7052) | 2.49 | 0.81 | 3.1 % | 5.5 | 0.49 |
| **With the values below** | **1.99** | **0.81** | **2.5 %** | **5.2** | **0.41** |

GI alone, in the same order: 3.75, 2.43, 1.97.

**Set because of this:**

- `modulate_vs_add` of the GI lamps 1.0 (was 0.995) and `playfield_reflection_strength` 20 (was 38). Together, with the clear parts below, they take the veil from 2.49 to 1.96.
- Insert `intensity` 1.0 (was 1.6): the letters stay readable. 0.6 gives 0.33, 0.3 gives 0.31, but the colour gets weaker (64 and 57 against 72).
- Clear plastic: `clearcoat_color` grey 96 and `edge` 0.4 (`RampClear` in looks-ramps.json, `PlasticClear`, `PlasticClearEdge`, `PlasticTeal` here). White added over what is behind, light plan on, at six places
  (LE photo: 0.1 to 0.8 %):

  | | Left loop | Left cover | Right return | Left return | Right loop | U-turn |
  |:--|--:|--:|--:|--:|--:|--:|
  | before, % | 1.00 | 0.05 | 1.24 | 0.16 | 2.41 | 1.76 |
  | now, % | 0.35 | 0.01 | 1.18 | 0.00 | 1.53 | 1.16 |

- Ramp steel (looks-ramps.json): no longer a VPX metal, which only mirrored the dark sky. Left ramp's bowl under GI: 49 47 50 before, 84 89 92 now, photo 93 100 101. Film strips, prints, foam and steel of the
  ramps got `disable_lighting_top` 0.25 like the other plates.

**Steps 1 and 2 together** (screen-space reflections off, ambient occlusion for still parts only) change 39 % of the front view by more than Delta E 2.3, but only 1.2 % by more than 10; the mean is 2.3. The veil does
not change (3.58 both times). In the still they are hard to find side by side, so they stay taken.

**`check_light.py` on the result** (with the old colour check, see section 3)**:** 12 of 16 pass. Two things miss their limit, each with GI and with all lamps: brightness of the art 0.84 and 0.85 (limit 0.9), colour error 6.3 (limit 4). The plan as merged misses
the same two (0.88 and 7.2). Fills 15 % stronger bring 0.89 and a colour error of 7.3 there, so more lamp light is not the answer. No sheen, no bloom or a lower `edge` on the playfield changes the colour error by 0.1 at most.

Pictures (SERVER only, they show Stern's photo): `review\looks\veil-*.jpg`. Copies and stills: `build\veil-*`, each with `changes.txt`.

## 8. What the spare time could buy: smoother edges, contact shadows (2026-12-22)

**Pick: neither. M7.1's settings stay.** Frame times: looks-speed.md. Stills in Gary's own view at 4K (`msr194m71\speed-edges2\still *`), all lamps lit, three balls lying still:

| | Seen in the picture | Cost, mean | Fits under 6.1 |
|:--|:--|--:|:--|
| Smoother edges (MSAA 4x) | One place: the thin lines of the clear right ramp are solid instead of dashed (21 % weaker as spots). Flippers, balls and targets look the same, FXAA already smooths them | 1.1 to 1.2 | not in the lamp show (6.29) |
| Contact shadows (`DynamicAO = 1`) | Nothing: the art round the three balls gets 0.0, 0.3 and 1.2 of 100 darker | 0.8 | yes (5.85) |
| Both | as smoother edges | 2.0 to 2.1 | no (7.22) |

- **Why MSAA does so little:** VPX draws everything that stands still 128 times with tiny offsets and averages it (`bluenoise.h` STATIC_PRERENDER_ITERATIONS, `RenderView.cpp` RenderStatics). MSAA only reaches
  what is drawn every frame: moving and clear parts.
- **The dashed lines are mended in the parts, at no cost per frame** (`cut_rim` in looks-ramps.json, in M7.2). Hidden one at a time on SERVER: one line is `LookRampRightCoverEdge`, the other `LookRampRightClear` (looks-ramps.json). They are clear walls
  seen end-on, thinner than a pixel, and VPX makes clear material opaque there (`material.sh` GeometricOpacity). Now the cut edge has a top 1.2 units wide, at least 2 px at 4K, and the upright sheet stays
  only where it faces the player. Sampled offline at the cabinet's pixels: 46 gaps before, none now. The cabinet still of r206m72 shows them solid. A lower `edge_alpha` (0.5, 0.2) was not enough: about 10 % weaker.
- **Upright SERVER stills are drawn at 675 x 1200** and enlarged: the screen there is 1920 x 1200 and VPX shrinks the window to fit (vpinball.log, "Window #0"). Thin lines and dots in them can be false alarms.
  To get the cabinet's number of pixels: landscape, 1920 x 1080, rotation 270, `AAFactor = 2.0` (drawn at 3840 x 2160, then halved).
- In those upright stills the same lines are rows of black dots. They may be the "black speckles" of looks-review.md; not proven, those sat higher up at the sign.
- Seen in passing: a tiny black spot low on the ball on the open playfield, in some stills of every setting. Cause not looked for.

## 9. How much brighter a lit insert must be (2026-12-22, for question 37)

**The limit is 3.0 times** (`insert_lit_to_gi`; at most 3 inserts may be weaker). It was 1.6, a number without a source. r187m71 passes it: none of 68 weaker, middle 4.7. **r206m72 (M7.2) fails it: 62 of 68,
middle 2.3.** A lower limit has no reason on its side.

**Real machines.** Stern's own photos don't help: every insert is lit in them. Four frames of owners' videos show twins side by side, one lit and one not, with the general lighting on
(`source\web-ref`, SERVER only). Brightness on the screen, lit against unlit:

| Frame | Pair | Bright part of the face | Whole face |
|:--|:--|--:|--:|
| `sides\left-side_le_basement...384s` | White: 24 and 36 against the dial's 36 | 5.5, 5.5 | 7.3, 7.2 |
| `trunk\trunk_open_le_385s` | The same | 3.6, 3.6 | 5.1, 5.0 |
| `gargoyle\house-pair_from-high...39s` | Green: G against O | 3.7 | 4.7 |
| `signs\beast-booster_from-above...436s` | Red: HAND against OF | 25 | 20 |

- **The pairs are fair:** at 390 s the three white ones are all unlit, and within 3 % of each other.
- **They are lower bounds:** 40 to 70 % of each lit face is clipped in at least one colour. The other way round, a phone's contrast curve can add a little; with an assumed exponent of 1.2, 3.6 would be 2.9. So 3.0 is the safe floor.
- **Second reason, from our own stills:** unlit twins differ among themselves, because the general lighting isn't even: 1.2 times in the middle of 16 groups, 2.1 at the 90 % mark, 2.6 at most (the arrows). A lit insert that is
  less than that above its own unlit self can't be told from a twin without comparing.

**Why M7.2 lost it.** Until M7.1 the general lighting was drawn over the lit insert and multiplied it by about 3. That greyed the letters, so since M7.2 the insert is drawn last (`insert_print.py`), without that gain.

**More strength helps only in part, and costs the letters little** (test copies is2 and is4, SERVER stills; never install them):

| Strength | Middle of 68 | Weaker than 3.0 | Ground against letters, lit |
|:--|--:|--:|--:|
| Today (0.5) | 2.3 | 62 | 10.6 |
| 2 times | 2.7 | 45 | 10.1 |
| 4 times | 3.3 | 27 | 9.1 |

What the lamp adds grows only with about the 0.4th power of its strength. So strength alone doesn't bring every insert to 3.0. (The letters' numbers are for stills of 1080 x 1920; at 4K they are higher.)

**Covered in the player's view, so not counted** (`test.hidden_inserts`): L11, L14, L99, L99_1, L132, and new L13 (clear end of the right ramp). L129 and L105 are free there. Only the play test's cabinet camera has them behind
parts. **So judge inserts on stills from the player's view:** a plan for `Measure-Speed.ps1` with four runs, `"still": true`, lamps `0-0`, `171-174`, `1-137`, `1-999`; copy each `still.png` to `lamps_<range>.png` in one folder.

**What still fails on r206m72, in Gary's view,** weakest first. The last column is how many times today's strength each needs for 3.0, worked out from the three strengths above. * = beyond 4 times, a guess.

| Inserts | Lamps | Lit against unlit | Strength needed, times today's |
|:--|:--|:--|:--|
| 4X, 2X | L30, L29 | 1.6, 2.5 | 23*, 2.1 |
| FATE, HAND, OF | L57, L59, L58 | 1.8, 2.0, 2.0 | 30* or more, 13*, 7* |
| LEVEL 4, 3, 2, 1 | L23, L22, L21, L20 | 1.8, 1.8, 1.9, 2.0 | 8*, 8*, 7*, 4* |
| PHASE 3, 2, 1 | L27, L26, L25 | 1.9, 2.2, 2.4 | 17*, 7*, 3.2 |
| SHOOT AGAIN | L18 | 1.9 | 30* or more |
| blue, red, yellow, green, red jewel | L37, L36, L38, L39, L40 | 1.9, 2.2, 2.6, 2.9, 2.6 | 30* or more, 4*, 1.8, 1.1, 1.5 |
| DIRECTOR'S CUT | L17 | 2.0 | 6* |
| 100K, 250K, 1M, 500K | L52, L53, L55, L54 | 2.0, 2.0, 2.1, 2.1 | 6*, 5*, 3.9, 3.8 |
| EXTRA BALL, HOUSE PARTY, TRAILER TRASH | L94, L95, L96 | 2.1, 2.1, 2.2 | 7*, 6*, 3.2 |
| five skulls | L49, L48, L47, L46, L45 | 2.1, 2.1, 2.2, 2.3, 2.6 | 3.4, 3.5, 3.1, 2.5, 1.8 |
| five JACKPOTs | L93, L114, L65, L73, L124 | 2.1, 2.2, 2.3, 2.3, 2.4 | 6*, 4*, 3.3, 3.2, 2.5 |
| DOUBLE TROUBLE, left | L12 | 2.2 | 30* or more |
| ATTIC ATTACK, ADD-A-ZOMBIE, WILD WOMEN | L82, L83, L84 | 2.2, 2.2, 2.3 | 2.7, 2.4, 2.3 |
| DRIVE ME CRAZY, right and left | L133, L66 | 2.2, 2.6 | 2.6, 1.6 |
| G, O, L, I | L88, L89, L120, L119 | 2.3, 2.5, 2.8, 2.9 | 5*, 2.1, 1.3, 1.1 |
| SUPER HEAD SHOT | L125 | 2.3 | 5* |
| UNHAPPY HOUR | L115, L75 | 2.3, 2.5 | 4*, 2.8 |
| DEEP, END | L104, L105 | 2.4, 2.7 | 2.1, 1.6 |
| JUMPIN' TIME | L134, L67 | 2.5, 2.8 | 1.8, 1.3 |
| TRAILER BITS | L116, L76 | 2.5, 2.6 | 2.0, 1.5 |
| arrows | L70, L90, L111, L79, L129, L62, L121 | 2.7, 2.8, 2.8, 2.8, 2.9, 3.0, 3.1 | 1.5, 1.3, 1.3, 1.8, 1.2, -, - |
| JUNK IN THE TRUNK, GAR-GOILS | L74, L190 | 2.7, 2.9 | 2.0, 1.4 |
| trunk dial | L32, L34, L33 | 3.0, 3.1, 3.3 | -, -, - |
| GAPPA ANGRY | L189 | 3.4 | - |

19 need up to twice today's strength, 19 two to four times, 24 more than that. Changing the lamps is left to the builder (Claude M7.3).
The check itself changed with this: it now takes the mean over the whole face, as shown on the screen. The old spot of 7 x 7 pixels in the middle could sit on a letter.
