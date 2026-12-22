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

Measured costs are from `looks-speed.md` (this table, 4K, RTX 3080) and the settings audit (other tables). **No other effect here has a measured cost.**

| Effect | How it works (source) | For Elvira | Cost per frame |
|:--|:--|:--|:--|
| Environment image | Light on every part, from all sides; `env_emission_scale` x `global_emission_scale` | The base level, dimmer than now | None of its own: part of every pixel |
| Lamps | Inserts show the playfield image, unlit ones are skipped (`light.cpp:605`). GI and flashers multiply what is under them | 5 fill lights added | **Measured:** all 138 lights +0.1 ms median, +0.3 ms at 99 %. Fills: +0.2 to 0.4 ms (estimated from area, 1.2 to 2.9 playfields) |
| Light from below | Lit bulbs go into a small picture (a quarter of the size), blurred, added to clear parts (`RenderView.cpp:1174`, `fs_basic.sc:240`) | Clear plastics glow | In the lamps' cost already. The clear parts themselves cost: they are drawn every frame |
| Playfield reflections | The table drawn again, mirrored. Solid still parts once and kept, moving and clear parts every frame (`RenderProbe.cpp:349`) | On, weaker (0.15) | Not measured. Grows with moving and clear parts |
| Screen-space reflections | Full 4K pass, 12 texture reads a pixel, 44 where it reflects | On, at VPX's default | Not measured |
| Ambient occlusion | Full 4K pass, 32 texture reads a pixel. `DynamicAO` 0 = kept in the still picture, free | On; the first to be cut back | Not measured |
| Bloom | Bright parts at a quarter of the size, two blurs | On, weaker (1.0) | Not measured. The strength is free, only 0 saves it |
| Shadows | Only balls cast them, per light, worked out per pixel (`ball_shadows.sh`) | On for the 38 GI bulbs | Not measured: one step per ball for each pixel these lights cover |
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
| Inserts | strength 2.5 | 1.6 | GI brightens them again |
| Reflection, bloom, screen-space reflection | 0.29, 1.8, 1.0 | 0.15, 1.0, 0.5 | They lay grey over the art |
| Printed plates, plastics, toys | - | `disable_lighting_top` 0.25 | Stands in for the GI they can't get |

What the art becomes (model, GI on, middle of the playfield):

| Art | 188 grey | 128 grey | 60 grey | 200 30 30 | 40 70 160 | 120 50 140 |
|:--|:--|:--|:--|:--|:--|:--|
| With the proposal | 184 182 179 | 123 122 119 | 56 54 52 | 199 36 33 | 40 68 153 | 116 46 132 |
| Today | 124 | 87 | 46 | 140 28 28 | 34 50 112 | 84 39 97 |

**The weak spot:** when GI goes off, the playfield falls to 0.45 and the toys stay at 0.95. `disable_lighting_top` is the first value to judge by eye.

## 4. What to give up, in this order

Room today: 1.2 ms in play, about 0.9 with every lamp lit (estimated). The fills take 0.2 to 0.4 of it (estimated), so all the art has to fit in about 0.5 to 0.7 ms.
If the worst scene goes over 6.1 ms: one step, measure, stop when it passes. Details and reasons: `give_up_order` in the JSON.

1. Ambient occlusion for still parts only
2. Screen-space reflections
3. Moving and clear parts in the playfield's reflection
4. Second layers of clear plastic
5. Clear plastics that hide no lamp: solid
6. Ball shadows from GI
7. Five fills down to three
8. Bloom

Gary's own settings are not on the list. **The LCD is the biggest single item:** +1.3 ms on 42 % of the frames. It comes from new pictures on it, not from
drawing it, and sits in the engine (looks-speed.md).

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
   1.8 · under 2 % of the points without light · colour error at most 4 · under 1 % clipped · at most 3 inserts weaker than 2.0 times dark or 1.6 times GI.
3. **Speed** (cabinet, about 6 min, then 2.5 min for each setting):
   ```powershell
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag light1
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag ao0    -Only play -Set 'Player|DynamicAO = 0'
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag ssr0   -Only play -Set 'Player|SSRefl = 0'
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag refl3  -Only play -Set 'Player|PFReflection = 3'
   pwsh -File scripts/Measure-Speed.ps1 -Title ehoh -Rev <rN> -PlayRev <rNtest> -Tag bloom0 -Only play -Set 'Player|ForceBloomOff = 1'
   ```
   Pass: 99 % at most 6.1 ms in every scene, no late frame. The four extra runs give steps 1, 2, 3 and 8 their saving, also when the first run passes. Add the
   row to `looks-speed.md`.
4. **Gary's eye,** only after 1 to 3 pass: toys against the playfield with GI on and off; is it too dark with the lamps off; do lit inserts stand out.

**The check was tried on known cases:** today's real renders fail (brightness 0.48, 41 % of the points without light). Made-up stills with invented coloured art: the proposal
passes 17 of 17. Without the fills, with the old colour table, and with undimmed inserts it fails, each on its own line.

## 6. Not known

- The cost of every effect marked "not measured". The cause of the LCD's cost is read from the source, not proven.
- Whether the photo's own shadows plus ambient occlusion are too much. The model leaves out ambient occlusion, reflections and everything standing on the playfield.
- The insert colours in the model are examples, not read from the photo.
- The colour limit (4) comes from invented art. If the real art misses it narrowly, look at the picture before changing a value.
- The lamp show runs only while the game boots, and booting alone costs 0.5 ms at 99 %. A show later in the game would give a cleaner worst case; that needs a change in `templates/autotest.vbs`.
