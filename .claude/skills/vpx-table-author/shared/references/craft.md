# Authoring craft: how the best VPX authors build tables (researched 2026-12-20)

Purpose: build recreations and originals the way VPW (VPin Workshop) and other top authors do. Every number has a
source. Anything not confirmed is marked **UNVERIFIED**. Read `lessons.md` first: it holds the traps already hit by
the generator. This file does not repeat them.

## How to read the citations

| Key | Means |
|:--|:--|
| `[VPWS:n]` | VPW **ROM Example Table 1.7** `script.vbs`, line n. Extracted copy: github.com/jsm174/vpw-example-tables, commit `977143d` (2026-09-22), folder `ROM Example Table VPW 1.7/`. Original .vpx: vpuniverse.com/files/file/7787 |
| `[VPWD:file]` | A data file in that same folder (`gamedata.json`, `materials.json`, `collections.json`, `gameitems/<file>`) |
| `docs/...`, `src/...` | This repo (worktree root) |

The example table is VPW's own template ("Using Guns and Roses as it has most toys") [VPWS:73]. Its comments say
it is kept current, so prefer it over older tutorials.

**Field names.** The `[VPWD]` part files come from `vpxtool extract`. Our VPZ packs use nearly the same snake_case
keys but not all: e.g. `is_visible` there is `visible` in a VPZ part (`src/assets/exampleTable.vpz/parts/LeftFlipper.json`).
Map names by checking a VPZ part, not by copying keys.

**This build has two physics profiles.** VPX 10.9 adds a per-table Physics Profile (10.8 or 10.9). New tables use
10.9. All VPW and JP numbers below were tuned on 10.8 (`docs/Upgrading Table 10.9.0.md:61-65`). See section 4.

---

## 1. VPW standards and conventions

### 1.1 Editor layers (VPW layer key)

From [VPWS:53-68]. Use the same names so a VPW-trained reader finds things.

| Layer | Holds |
|:--|:--|
| Main Layer | Main physical layout |
| Physics | All critical physics objects the ball touches |
| Ramps 1 / Ramps 2 | VPX ramps, as many layers as needed so they don't overlap |
| Lights | All VPX light objects |
| Light Inserts | Insert primitives (an on and an off primitive per insert) |
| Light Blooms | Glow around playfield lights |
| Flashers-Playfield / Flashers-Flupper / Flashers-Blooms | Playfield flashers, Flupper domes, table-sized glow |
| Bumpers | Flupper pop bumpers and their lights |
| Shadows | Shadow primitives (flippers, balls) |
| Sling Animations | Objects for sling animation |
| GI | All GI lights |
| Playfield Mesh | The playfield mesh primitive with bevelled holes |

### 1.2 Collidable vs visual objects

What the example table actually does (counted from `[VPWD:gameitems/*.json]`):
- Collision parts are named `zCol_...` (45 parts) or `swNN` and carry a `zCol_*` **physics material**.
- Rubber bands collide as **Walls** with `zCol_RubberBands` (12 walls). The visible rubbers are **Rubber** parts with
  `is_collidable: false` (`LSling`, `RSling`, plus the animation frames `LSling1/2`, `RSling1/2`, hidden).
- Rubber posts collide as **Primitives** `zCol_Rubber_PostNNN` with `zCol_RubberPosts` (38 primitives), threshold 0.5,
  hit events on.
- Drop targets collide as **invisible Walls** (`sw33`, `sw33a`... height 44, `zCol_DropTarget`); the visible target is a
  separate primitive `sw33p` (section 1.7).
- Standups: an **invisible HitTarget** `sw17` (`is_visible: false`, `zCol_Targets`) plus a visible primitive `sw17p`.
- Ramps: all 15 are collidable VPX Ramps with `zCol_Ramp` (plastic, `flat`) or `zCol_MetalRamp` (wire ramps use
  `four_wire`).
- A primitive marked **Toy** gets no physics at all (`src/parts/primitive.cpp:192`). Mark every purely visual primitive
  (insert trays, screws, toys) as toy. The insert primitive `p57` is `is_toy: true`, `is_collidable: false`.

### 1.3 VPW physics materials (assign to every collidable part)

From `[VPWD:materials.json]`. Create these materials and set each collidable part's `physics_material`.

| Material | Elasticity | Falloff | Friction | Scatter | Use on |
|:--|:--|:--|:--|:--|:--|
| zCol_Playfield | 0.25 | 0 | 0.2 | 0 | playfield_mesh |
| zCol_RubberBands | 0.85 | 0.13 | 0.9 | 0 | rubber-band walls |
| zCol_RubberBands_Middles | 0.813 | 0.15 | 0.9 | 0 | band middles |
| zCol_RubberPosts | 0.9 | 0.1 | 0.9 | 1 | rubber posts |
| zCol_RubberPegs | 0.9 | 0.1 | 0.9 | 0 | pegs |
| zCol_Sleeves | 0.765 | 0.1 | 0.9 | 1 | sleeves |
| zCol_Slings | 0.85 | 0 | 0.8 | 1 | slingshot walls |
| zCol_Metal | 0.4 | 0 | 0.2 | 0 | metal walls, apron |
| zCol_MetalFO | 0.45 | 0.05 | 0.2 | 0 | metal with falloff |
| zCol_MetalRamp | 0.4 | 0 | 0.15 | 0 | wire ramps |
| zCol_Plastics | 0.42 | 0 | 0.3 | 0 | plastic walls |
| zCol_Ramp | 0.5 | 0.2 | 0.15 | 0 | plastic ramps |
| zCol_RampEndVinyl | 0.7 | 0.4 | 0.3 | 0 | ramp-end vinyl |
| zCol_RampEntryProtectors | 0.5 | 0.4 | 0.3 | 0 | ramp flaps/protectors |
| zCol_Wood | 0.4 | 0.1 | 0.3 | 0 | wood walls |
| zCol_Targets | 0.625 | 0 | 0.3 | 1 | standup targets |
| zCol_DropTarget | 0.625 | 0.05 | 0.3 | 1 | drop-target walls |

JP's 2026 material set is an alternative (section 4.4). Do not mix the two sets on one table without a reason.

### 1.4 Table-level physics (VPW)

"Recommended Table Physics Settings" [VPWS:2368-2387]:

| Setting | Value |
|:--|:--|
| Gravity Constant | 0.97 |
| Playfield Friction | 0.15-0.25 |
| Playfield Elasticity | 0.25 |
| Playfield Elasticity Falloff | 0 |
| Playfield Scatter | 0 |
| Default Element Scatter | 2 |
| Bumper Force / Hit Threshold / Scatter | 12-15 / 1.6-2 / 2 |
| Slingshot Hit Threshold / Force / Threshold | 2 / 3-5 / 2-3 |
| Slingshot Elasticity / Friction / Scatter | 0.85 / 0.8 / 1 |

The example table itself uses friction 0.22, slope 6.5 (min = max), default scatter 5, Global Difficulty 0.5
`[VPWD:gamedata.json]`. Its stored `gravity` 1.763 is 0.97 x `GRAVITYCONST` 1.81751 (`src/physics/physconst.h:45`).

Ball: `BallSize = 50` and `BallMass = 1` are required [VPWS:130-131, 2366]. Create trough balls with
`kicker.CreateSizedballWithMass(Ballsize/2, Ballmass)` and keep every ball in a global array `gBOT` [VPWS:230-251].

### 1.5 nFozzy flippers (FlipperPolarity + FlipperTricks)

Three parts are needed: flippers with set physics, one trigger per flipper, and script [VPWS:2398-2401].

**Flipper geometry** [VPWS:2408-2411]:
- A 3" flipper with rubber is about 3.125" = about **147 VPU**: base radius + length + end radius ~ 147.
  10.9 default: 20.6 / 114.6 / 11.8 (`docs/PhysicValues.txt:24`).
- Right flipper angles are **negative** (e.g. -122), never a large positive like 238.

**Flipper physics by era** [VPWS:2414-2425]:

| | EM | late 70s-mid 80s | mid 80s-early 90s | mid 90s+ |
|:--|:--|:--|:--|:--|
| Mass | 1 | 1 | 1 | 1 |
| Strength | 500-1000 (750) | 1400-1600 (1500) | 2000-2600 | 3200-3300 (3250) |
| Elasticity | 0.88 | 0.88 | 0.88 | 0.88 |
| Elasticity Falloff | 0.15 | 0.15 | 0.15 | 0.15 |
| Friction | 0.8-0.9 | 0.9 | 0.9 | 0.9 |
| Return Strength | 0.11 | 0.09 | 0.07 | 0.055 |
| Coil Ramp Up | 2.5 | 2.5 | 2.5 | 2.5 |
| Scatter | 0 | 0 | 0 | 0 |
| EOS Torque | 0.4 | 0.4 | 0.375 | 0.375 |
| EOS Torque Angle | 4 | 4 | 6 | 6 |

Note: the example table's own `LeftFlipper` uses strength 2750, return 0.09, ramp_up 2.0, EOS torque (`torque_damping`)
0.275, angle 6, base/end radius 20/12, length 115 `[VPWD:gameitems/Flipper.LeftFlipper.json]`. The table has more
flipper shapes to copy: `LeftFlipper_Williams3in`, `_Williams2p25in`, `_GottliebFat`, `_GottliebSkinny`,
`_WilliamsLightning`, `_WilliamsRidges`, `_Generic3in` (gameitems list).

**Triggers.** `TriggerLF` / `TriggerRF` sit **27 VPU** out from the flipper and sweep the end angle **+3 degrees**
[VPWS:2403-2404]. Bind them with `LF.SetObjects "LF", LeftFlipper, TriggerLF` [VPWS:2628-2630]; the class writes the
`_Hit` sub itself [VPWS:2688-2689].

**Polarity curves.** Pick the `InitPolarity` block for the era [VPWS:2442-2631]. "Early 90's and after" uses
`TimeDelay = 60`, Polarity points down to -5.5 near the base, Velocity 0.85 -> 1.0 -> 0.945 [VPWS:2584-2623].
Older eras use `TimeDelay = 80` and smaller polarity (-2.7 or -3.7) [VPWS:2442-2530].

**Script hooks (all required):**
- Flipper key subs call `FlipperActivate` / `FlipperDeactivate` [VPWS:581-612, 2957].
- The solenoid sub fires `LF.Fire` (not `RotateToEnd`) [VPWS:730-746].
- `LeftFlipper_Collide(parm)`: `CheckLiveCatch ActiveBall, LeftFlipper, LFCount, parm` then `LF.ReProcessBalls ActiveBall`
  [VPWS:785-795, 2406].
- `OnBallBallCollision` calls `FlipperCradleCollision` [VPWS:2955, 2280].
- `RightFlipper.TimerInterval = 1`, enabled; its `_Timer` runs `FlipperTricks` and `FlipperNudge` for both flippers
  [VPWS:2959-2967].
- `CorTimer.Interval = 10` running `Cor.Update` (ball-speed tracking used by dampeners) [VPWS:190-192].

**FlipperTricks constants** [VPWS:3071-3100, 3163-3165]: coil ramp-up mode 0 (fast) = 2.5, 1 = 6, 2 = 8.5;
`EOSTnew = 1.2` (90s+; 1.5 for EM to late 80s); `EOSAnew = 1`; `LiveCatch = 16` ms window; `LiveElasticity = 0.45`;
`SOSEM = 0.815`; `EOSReturn` 0.055 (EM) / 0.045 / 0.035 / 0.025 (mid 90s+); live catch active 5-114 VPU from the base,
`BaseDampen = 0.55`. `FlipperCradleCollision` damps both balls by `FCCDamping = 0.4` when a held flipper cradles a hit
over 0.7 [VPWS:2999-3018]. Release with a ball on a raised flipper forces `vely >= -0.4` within 55 VPU [VPWS:3118-3127].

### 1.6 Rubber dampeners (nFozzy) and TargetBouncer

Put all posts and pins in collection **`dPosts`**, sleeves in **`dSleeves`**, both with "fire events" on and every
member with Has Hit Event [VPWS:3216-3232]. The example's collections: `dPosts` 34, `dSleeves` 8,
`NoTargetBouncer` 2 (lower sling posts) `[VPWD:collections.json]`.

```vbscript
Sub dPosts_Hit(idx) : RubbersD.dampen ActiveBall : TargetBouncer ActiveBall, 1 : End Sub
Sub dSleeves_Hit(idx) : SleevesD.Dampen ActiveBall : TargetBouncer ActiveBall, 0.7 : End Sub
```

Bounce curve (ball speed -> COR) [VPWS:3242-3246]: 0 -> 1.1, 3.77 -> 0.97, 5.76 -> 0.967, 15.84 -> 0.874, 56 -> 0.64.
Sleeves = rubber x 0.85 [VPWS:3253]. Flippers: 0 -> 1.1, 3.77 -> 0.99, 6 -> 0.99 [VPWS:3263-3265].
The comment says the curve is data mined but "dont take this as gospel" [VPWS:3244].

TargetBouncer adds a small random upward velocity on target and post hits below z 30: enabled 1, factor 0.9
(recommended 0.7-1.0) [VPWS:3899-3922]. Leave sling posts out of it (airballs) [VPWS:3222-3223].

**RubberizerZ:** I found no primary source under that name. The example's `Dampener.Dampenf` is commented
"Rubberizer is handle here" [VPWS:3302]. **UNVERIFIED** whether "RubberizerZ" is a separate script.

### 1.7 Roth drop targets and standup targets

**Drop targets** [VPWS:3394-3418, 3476-3501]:
- Per target: two invisible **walls** (primary `sw33`, secondary `sw33a`) and one visual **primitive** `sw33p`. No VPX
  target objects.
- Primitive pivot centered on x/y and at or just below playfield z. Orientation with `RotZ`, bend with `RotX`, drop with
  `TransZ`.
- `Set DT33 = (new DropTarget)(sw33, sw33a, sw33p, 33, 0, false)`, all in `DTArray`.
- Two targets sharing a switch number: add 100 (32, 132, 232).
- Constants: drop 80 ms, raise 40 ms, drop 44 VPU, raise overshoot 10 VPU, max bend 8 deg, drop delay 20 ms, raise delay
  40 ms, brick velocity 30 (bricking off by default), `DTMass = 0.1`. Sounds `DropTarget_Down` / `DropTarget_Up`.
- Make the primitive by exporting a VPX target as OBJ at x=0, y=0, orientation 0, deleting the playfield mesh in
  threejs.org/editor, then importing at scale 1 [VPWS:3404-3414].

**Standup targets** [VPWS:3400-3402, 3741-3796]: a VPX HitTarget (invisible) for the hit, a laid-back collidable
primitive behind it for high-speed hits (`sw11o` style, gives some z velocity), and a visual primitive animated with
`TransY`. `STAnimStep = 1.5`, `STMaxOffset = 9`, `STMass = 0.1`. Animate both kinds from the frame timer (`DoDTAnim`,
`DoSTAnim`) [VPWS:186-187].

### 1.8 Slingshots

- Slingshot walls: `zCol_Slings`, `slingshot_force` 50 on the example's three slings `[VPWD:gameitems/Wall.*Sling*.json]`.
- On `_Slingshot`: `RS.VelocityCorrect(ActiveBall)`, `vpmTimer.PulseSw n`, show `RSling1`, move the arm `TransY -20`,
  then a 10 ms timer steps to `RSling2` / `-10` / rest [VPWS:828-851].
- Sling correction needs two endpoint primitives per sling and the angle curve (position %, degrees): 0 -3, 0.30 -5,
  0.40 -30, 0.60 30, 0.70 5, 1.00 3, marked "best guesses" [VPWS:896-928].

### 1.9 Inlanes

Rollover switches in the inlanes call `leftInlaneSpeedLimit` / `rightInlaneSpeedLimit`: they cap spin and scale `vely`
by 0.8 above 5, 10 and 15, and clamp to 14-16 [VPWS:1072-1105]. Only on downward balls.

### 1.10 Fleep sounds

Setup [VPWS:1575-1594]:
- Collections with "Fire events" on: `Metals`, `Apron`, `Walls`, `Rollovers`, `Targets`, `Gates`, `GatesWire`, `Rubbers`.
  Every member needs Has Hit Event (not gates and triggers). Save, close and restart VPX after.
  (The ROM example names them `Rubbers`, `Gates`, `Targets`, `MetalsThin`, `MetalsMedium`, `apron`, `rollovers`
  `[VPWD:collections.json]`.)
- Sound calls go in: key subs (nudge, plunger, coin, start), flipper solenoid and collide subs, bumpers, slings, drain,
  release, knocker, spinner, saucers, and the ball rolling sub.
- Use the `RandomSound...` helpers with the target object for position, e.g. `RandomSoundSlingshotRight zCol_Rubber_Post044`
  [VPWS:836]. Volume constants are at [VPWS:1606-1668].
- Tutorial videos by apophis are linked at [VPWS:1596-1599].

### 1.11 Ball rolling and ramp rolling sounds

- `RollingUpdate` from the frame timer: per ball, loop `BallRoll_<n>` while speed > 1 and z < 30; drop sounds when
  `VelZ < -1` and 27 < z < 55 [VPWS:1308-1350].
- Ramps: import `RampLoop<n>` (plastic) and `WireLoop<n>` (wire) per ball; triggers on the ramp call
  `WireRampOn True` (plastic) / `WireRampOn False` (wire) going up and `WireRampOff` at the exit [VPWS:1363-1392,
  1511-1550]. The ball is dropped from tracking below z 30.
- At a ramp exit trigger the example also resets spin: `AngMomZ = -abs(AngMomZ) * 3`, capped at 50 above 70
  [VPWS:1528-1538].

### 1.12 Timers and table skeleton

- `FrameTimer.Interval = -1` (every frame) for visuals: shadows, ball brightness, rolling sounds, target animations
  [VPWS:171-188].
- `CorTimer.Interval = 10` for physics bookkeeping [VPWS:190-192].
- Prefer each part's `_Animate` event over timers to sync visuals (VPX 10.8+) (`docs/Upgrading Table 10.8.md:99-136`).
- Script sections are tagged `ZVAR`, `ZTIM`, `ZINI`, `ZOPT`, ... `ZSHA` for search [VPWS:17-46]. Keep the same tags.
- Player options go through `Table1_OptionEvent` and `Table1.Option(name, min, max, step, default, unit, labels)`
  [VPWS:305-346].

---

## 2. Geometry and layout craft

### 2.1 Units and scale

- 1 VPU = 0.53975 mm (`docs/PhysicsPM5.txt:28`); 50 VPU = 1.0625" ball (`src/core/def.h:723`, `INCHESTOVPU`).
- The VPW example playfield is 1081 x 2162 VPU (`left/right/top/bottom` in `[VPWD:gamedata.json]`).

### 2.2 Tracing and walls

- Trace collision from a straightened, to-scale image of the playfield (section 3). Visual shape and collision are
  separate parts (1.2).
- Wall heights seen in the example: metal guides 50, apron 55, plastics 50, drop-target walls 44, rubber-band walls 50
  `[VPWD:gameitems/Wall.*.json]`. Invisible helper walls carry the height in the name (`_10h`, `_120h`, `_200h`) and
  are non-collidable: they are surfaces other parts sit on.
- Ramp entry walls get `zCol_RampEntryProtectors`; ramp-floor helpers use `zCol_Ramp` (e.g. `Wall37Floor`).

### 2.3 Ramps

- VPX ramp types: Flat 0, 4-wire 1, 2-wire 2, 3-wire left 3, 3-wire right 4, 1-wire 5
  (`src/core/generated/vpinball_script_api.inc:253-258`).
- Example plastic ramp `RampG1`: bottom 0, top 90, width 105 -> 85, collision wall height 100 each side with visible
  wall 20, `zCol_Ramp`, no hit event `[VPWD:gameitems/Ramp.RampG1.json]`. Wire defaults there: wire diameter 8,
  distance x 38, y 88.
- Long ramps are chained segments (`RampG1`..`RampG6`, `RampR1`..`R3`) with matching heights at the joins.
- Plastic ramps drawn as primitives with self-overlap: turn off **depth masking** and enable backfaces
  (`docs/Upgrading Table 10.8.md:164-181`).
- **UNVERIFIED** as a general VPW rule: invisible collidable VPX ramps under wire-ramp primitives. The example shows
  visible collidable VPX wire ramps, not that pattern.
- Gates on 10.9: the axle must clear the ball; default height is now 56 VPU (was 50). Low gates catch balls on their
  bracket plates (`docs/Upgrading Table 10.9.0.md:162-166`).

### 2.4 Playfield mesh

- A primitive named exactly `playfield_mesh` becomes the playfield (`src/parts/primitive.h:269`). Give it bevelled holes
  so balls drop into kickers and scoops realistically [VPWS:68].
- Since 10.8 it needs no "Active" material, supports alpha-blended transparency and cutouts, and may be static
  (`docs/Upgrading Table 10.8.md:46-60`). Set image alpha mask to 1 (same, line 49).
- Example settings: collidable, `static_rendering: true`, reflection on, `zCol_Playfield`
  `[VPWD:gameitems/Primitive.playfield_mesh.json]`.
- Clean the mesh in Blender: select all, remove doubles, keep the top face intact
  (vpinball.com/forums/topic/creating-a-playfield-mesh-with-holes-tutorial-basic, per search snippet; **UNVERIFIED**
  beyond the snippet).

### 2.5 3D inserts (iaakki's method)

Prerequisites [VPWS:3934-3938]: cut every insert out of the playfield image to alpha; set the playfield material's
Opacity Active; put insert text/art over the insert in its own alpha image (often re-made from the original font).

Per insert [VPWS:3940-3982] and `[VPWD:gameitems]`:

| Part | Settings seen in the example (lamp 57) |
|:--|:--|
| `p57` on-primitive | toy, non-collidable, `disable_lighting_below` 1, `depth_bias` 1100, insert image `Insert_..._on`, material per colour (e.g. `InsertOrangeOnTri`) |
| `p57off` off-primitive | same tray, off image |
| `l57` light | bulb light, intensity 2, falloff 50, power 8, fader none, `timer_interval` 57 (= lamp number), halo height 1 |
| `l57a` bloom light | bulb, intensity 20, falloff 80, power 4, height 4, transmit 0.5, depth bias 50 |

- Name by lamp number: `p57`, `p57off`, `l57` [VPWS:3949-3950].
- Drive brightness from the light: `Sub l57_animate: p57.BlendDisableLighting = 200 * (l57.GetInPlayIntensity / l57.Intensity): End Sub`
  [VPWS:3991-4057]. Tune the peak per colour; 165 and 300 are the tutorial's examples [VPWS:3961-3967].
  Note: `docs/CommandReference.txt:766` documents `BlendDisableLighting` as 0..1; VPW uses values in the hundreds.
- Ball reflection and glow come from the bulb light under the tray: halo height about -3, falloff ~100, falloff power
  2-2.5, intensity 10, scale mesh 10, transmit 5 as starting points [VPWS:3973-3982]. Transmit can light nearby plastics;
  set it to 0 or raise their Disable Lighting From Below.
- Copy trays and the `Insert*` images and materials from the example table rather than modelling them [VPWS:3941-3945].

### 2.6 GI, lamps and flashers

- Lamps: `Const UseLamps = 1`, put every insert light in collection `AllLamps`, set each light's `TimerInterval` to its
  ROM lamp number, call `vpmMapLights AllLamps` in `Table1_Init` [VPWS:100, 141, 217-218]. `vpmMapLights` reads
  `obj.TimerInterval` (`src/scripts/core.vbs:2958-2970`). VPW removed Lampz in favour of this [VPWS:102].
- `Const UseVPMModSol = 2` gives PWM levels for flashers, inserts and GI; every light's fader must be "LED (None)"
  [VPWS:158-163]. Without PWM support use the Incandescent fader. Supported systems listed: S9, S11, Data East, WPC,
  Capcom, Whitestar, SAM [VPWS:161].
- Fader modes: Incandescent (physical bulb model), None, Linear (`docs/Lights.md:16-20`). Use None if you fade in script.
- GI: all GI lights in collection `GI`; `SolModCallback(n) = "SetRelayGI"` sets `bulb.State = aLvl` for each
  [VPWS:628, 4086-4111]. Per-string GI uses `GICallback2` [VPWS:4117-4154].
- Flashers: `SolModCallback(25) = "SolFlash25"` sets `f125.State = level` and `pf125.BlendDisableLighting = 200 * level`
  [VPWS:633-654]. Flupper domes: import `domebasemat` and `Flashermaterial0-20`, one material per flasher, keep
  `flasherflash` RotX -45, don't set Bloom Strength high [VPWS:4171-4212].
- Ball shadows: per-light "Raytraced Ball Shadows"; softness from Light Radius (`docs/Lights.md:22-29`).
  Ball reflections of a light: its reflection checkbox (`docs/Lights.md:31-33`).
- Custom lightmaps: a flasher or primitive whose `lightmap` property names a light fades with it (`docs/Lights.md:13-14`).
- Fully baked looks (bakemaps and lightmaps rendered in Blender) use vbousquet's **vpx_lightmapper** add-on
  (github.com/vbousquet/vpx_lightmapper README). It is pre-alpha by its own README.

### 2.7 Plastics, decals, toys

- Plastics in the example are textured Walls with `zCol_Plastics` (`plastic1`..`plastic5`, height 50)
  `[VPWD:gameitems/Wall.plastic*.json]`.
- Primitives for toys: toy flag on, non-collidable, and add separate simple zCol collision if the ball touches it.
- Shadow primitives must have "hide parts behind" (depth mask) off [VPWS:106; `docs/Upgrading Table 10.8.md:169-171`].
- **UNVERIFIED:** a VPW standard for decals as images on primitives. No primary source found.

---

## 3. Images

| Topic | Practice | Source |
|:--|:--|:--|
| Playfield aspect | Match the playfield's exact ratio; ~4K pixels on the long side is "ideal", larger is fine | TerryRed, vpinball.com/?p=200630 (2020-09-22) |
| Working size | Work at real size, e.g. 20.25" x 42" at 150 dpi, then scale for export | bord, same thread (2020-09-16) |
| Power of two | Not required: the image is stretched to the playfield | bord, same thread |
| Generator need | Multiples of 4 (audit warning otherwise) | `lessons.md` #2 |
| Inserts | Cut insert areas to alpha in the playfield image; alpha mask 1 | [VPWS:3935-3936]; `docs/Upgrading Table 10.8.md:49` |
| Insert art | Separate alpha image for text/art on each insert | [VPWS:3937-3938] |
| Ball image | Equirectangular map is view dependent (better in VR/headtracking); sphere map is legacy | `docs/Upgrading Table 10.8.md:35-43` |
| Environment | Lat/long (equirectangular) format; tune environment light and table lights separately | `docs/Changelog.txt:1925-1928` |
| Example assets | `env_image` `shinyenvironment3blur4` (.hdr), `ball_image` `ball_MRBallDark`, `ball_image_front` `Scratches` | `[VPWD:gamedata.json]`, `images.json` |
| Normal maps | Primitives take a tangent-space `NormalMap`; object-space maps match Blender's +X +Y +Z bake | `docs/CommandReference.txt:734`; `docs/Changelog.txt:1322-1323, 1743` |

Sourcing scans (vpinball.com/?p=88218, 2018):
- Use a CIS scanner, not CCD: CCD scans differ slightly from pass to pass (Clark Kent).
- Ask for large overlaps between partial scans (bord).
- Stitch with PTGui (Clark Kent) or Photoshop Photomerge, "auto re-align", vignette and distortion removal off (alistaircg).
- Scans at 1200 dpi were stitched (HauntFreaks).
- Cross-polarised lighting removes reflections in photos (RustyCardores).

Our own route from a photo is `scripts/rectify_photo.py` (fit on known points). Rendering a manual figure is in
`lessons.md` #12.

---

## 4. Physics setup

### 4.1 Values side by side

| Setting | VPW (nFozzy/Roth) | JP's 2026 SS / EM | VPX docs |
|:--|:--|:--|:--|
| Gravity | 0.97 | 0.9 / 0.9 | 0.97-1.0; 1 = Earth at standard units; new tables 0.97 |
| Playfield friction | 0.15-0.25 (example 0.22) | 0.25 | 0.075+ ; "0.08-0.10" |
| Playfield elasticity / falloff | 0.25 / 0 | 0.25 / 0.1 | 0.25 |
| Playfield scatter / default element scatter | 0 / 2 (example 5) | 5 / 10 | elements 5, Game Difficulty 10-20% |
| Slope | example 6.5 | 6 / 5 (older EM 4 or less) | ~6 modern DMD, lower for older |
| Flipper strength | era table, 750-3250 | 3600 | 1200-1800 EM, 2200-2800 modern |
| Flipper elasticity / falloff | 0.88 / 0.15 | 0.8 / 0.1 | 0.8-0.88 / 0.1-0.15 |
| Flipper friction | 0.9 | 0.9 | 0.9 |
| Flipper return | 0.11 -> 0.055 by era | 0.04 / 0.02 | 0.04-0.09 |
| Coil ramp up | 2.5 | 0 | 0-3 |
| EOS torque / angle | 0.375-0.4 / 4-6 (example part 0.275 / 6) | 0.6 / 10 | 0.6-0.75 over 6-10 without scripts |

Sources: VPW [VPWS:2368-2425], `[VPWD:gamedata.json]`; JP `docs/JP's VPX Physics 2026 SS Table physics.vpp`,
`docs/JP's VPX Physics 2026 EM Table physics.vpp`, `docs/JP's VPX Physics 2026.pdf` p.2; VPX
`docs/PhysicValues.txt:2-33`, `docs/PhysicsPM5.txt:3-36`.

Rule of thumb: the low EOS torque values (0.275-0.4) only work with the FlipperTricks script; without it use 0.6-0.75,
or the held flipper is springy (`docs/PhysicValues.txt:32`).

### 4.2 Physics profile 10.9 (this build)

- Profile is per table. Old tables load as 10.8; new ones are 10.9 (`docs/Upgrading Table 10.9.0.md:61-65`).
- 10.9 models flipper inertia from its shape: k = 0.88 for the default 20.6/11.8/114.6 flipper. Keep the 10.8 feel with
  Mass / k, so **Mass 1.14** for VPW-tuned flippers (same, 120-143; `docs/PhysicValues.txt:10-12, 25`).
- New 10.9 defaults already follow VPW: flipper mass 1.14, elasticity 0.88, falloff 0.15, friction 0.9, return 0.055;
  rubbers 0.9 / 0.17 / 0.9 (`docs/Upgrading Table 10.9.0.md:140-143`).
- 10.9 changes to re-test: wall contact friction (orbits, ramps that barely made it), flipper grip (cradles, catches),
  ball-ball restitution 0.9, gate brackets, kickers on raised surfaces, trigger timing (same, 69-104, 172-182).
- The 10.8 -> 10.9 wizard flags nFozzy/Roth and JP physics routines for manual checks (same, 113). **UNVERIFIED:**
  whether VPW's script curves need retuning on 10.9; nothing published says so.
- A script that writes `Flipper.Mass` must divide by k too (same, 134).

### 4.3 Other physics rules

- VP9-era helper scripts (BMPR, light-tap, ramp speed helpers) should not be used; plungers, slings and bumpers
  typically need +20-40% force compared to VP9 (`docs/PhysicsPM5.txt:6-7`).
- Physics runs at 1000 Hz with a fixed step (`docs/PhysicsPM5.txt:13-14`).
- Return Strength: smaller = slower return and easier light taps (`docs/PhysicsPM5.txt:75-81`). Coil Ramp Up 3 = about
  30 ms to full force (same, 83-93). Flipper Scatter is not used (same, 95).
- Elasticity Falloff 1.0 halves elasticity at 1 m/s impact (same, 65).
- Plunger: tune strength with **Momentum Xfer** (multiplies strength, not animation; 0.5 = half), and set Release Speed
  and Mech Strength equal for keyboard and analog plungers to match (`docs/New Plunger Documentation.pdf` p.6-7).
- VPW impulse plunger: `cvpmImpulseP` with power 65, time 0.6, random 0.3 [VPWS:811-818].
- JP caps ball speed (`maxvel` EM 20-35, SS 35-50; 48 in his code) and damps spin `AngMomZ * 0.95` each roll tick
  (`docs/JP's VPX Physics 2026.pdf` p.4, p.6-7). JP's EOS script switches EOS torque 0.9 when held, 0.2 while moving
  (same, p.3). Use JP's or VPW's flipper script, not both. **UNVERIFIED** combination behaviour.

### 4.4 JP's 2026 physics materials (alternative to zCol)

Decoded from `docs/JP's VPX Physics 2026 SS Materials.mat` (format: `src/ui/win/dialogs/MaterialDialog.cpp:423-440`).
Import with F4 -> Import; table set with "Import physics Set" (`docs/JP's VPX Physics 2026.pdf` p.1-2).

| Material | Elast. | Falloff | Friction | Scatter |
|:--|:--|:--|:--|:--|
| _Ball Guides | 0.40 | 0.15 | 0.15 | 5 |
| _Droptargets | 0.45 | 0.25 | 0.30 | 10 |
| _Metals | 0.50 | 0.05 | 0.40 | 5 |
| _Plastics | 0.45 | 0.10 | 0.30 | 5 |
| _Playfield | 0.25 | 0.15 | 0.20 | 5 |
| _Ramps / _Ramps Down | 0.30 | 0.15 | 0.15 / 0.40 | 5 |
| _Rubber Posts | 0.90 | 0.15 | 0.90 | 5 |
| _Rubber Pins / Pegs | 0.90 | 0.325 / 0.35 | 0.90 | 5 |
| _Rubber Short / Medium / Long Bands | 0.90 | 0.25 / 0.35 / 0.45 | 0.90 | 5 / 15 / 15 |
| _Rubber Dampener | 0.90 | 0.85 | 0.90 | 5 |
| _Slingshots | 0.80 | 0.35 | 0.90 | 15 |
| _Targets | 0.45 | 0.20 | 0.30 | 10 |
| _Woods | 0.40 | 0.15 | 0.15 | 5 |

The EM set uses rubber elasticity 1.13 and Rubber Posts falloff 0.10; its `_Woods` entry is all zeros (EM .mat file).

On 10.9, rubbers with friction 0.9 lose more speed on shallow hits than on 10.8; lowering post friction to match other
rubbers is the documented simple fix (`docs/Upgrading Table 10.9.0.md:145-158`).

---

## 5. Workflow

### 5.1 Build order

VPW's own example was built in this order (change log [VPWS:73-78]): layout + physics + Roth targets + magnets + VUKs +
physical trough + playfield mesh + Fleep + ramp rolling; then inserts, flashers, bumpers; then shadows and sling
animations; then GI fading. A practical order for our generator, following that:

1. Playfield image straightened and to scale; table size; slope, gravity, friction (4.1).
2. Collision layout: walls, posts (zCol primitives), slings, flippers at 147 VPU with era physics, trough as real
   kickers holding real balls [VPWS:229-243], drain, plunger.
3. Switches and coils wired to the ROM; test with the harness before any visuals.
4. nFozzy flippers, dampeners, sling correction, Roth targets (section 1).
5. Ramps and the playfield mesh with holes.
6. Lamps (`vpmMapLights`), inserts, GI, flashers.
7. Sounds (Fleep), rolling sounds.
8. Visual primitives, toys, shadows, baked lighting (optional).

Steps 2-3 before 4 and 1-7 as a sequence are our plan derived from the change log, not a published VPW rule.

### 5.2 Testing habits found in the sources

- Classes have `DebugOn` flags that print to the debugger or a `TBPout` textbox (FlipperPolarity, Dampener,
  SlingshotCorrection) [VPWS:2592, 3237-3238, 989-999].
- Tune live: start with F6, press D to open the debugger, set a value (e.g. `p57.BlendDisableLighting = 300`), then copy
  it into the script [VPWS:3961-3967].
- Bord's video series "Adding nFozzy roth physics" pt1-3 (rubbers, flippers, other elements) and apophis's "Adding Fleep"
  pt1-3 are linked in the script [VPWS:2362-2364, 1597-1599].
- The flipper physics test table on vpinball.com lets authors compare flipper settings (search snippet only,
  **UNVERIFIED** link).

### 5.3 Common mistakes named in the sources

| Mistake | Fix | Source |
|:--|:--|:--|
| Flipper too long or short | base radius + length + end radius ~ 147 VPU | [VPWS:2408-2410] |
| Right flipper angle like 238 | use the negative (e.g. -122) | [VPWS:2410-2411] |
| `ReProcessBalls` missing in `_Collide` | add it to both flipper collide subs | [VPWS:2406, 2644] |
| Dampener collections not firing | "Fire events" on the collection and Has Hit Event on members | [VPWS:3216, 1585-1586] |
| Sling posts in the TargetBouncer set (airballs) | put them in `NoTargetBouncer` | [VPWS:3222-3226] |
| Lights fading wrong with PWM | fader "LED (None)" | [VPWS:162] |
| Shared drop-target switch numbers | +100 per duplicate | [VPWS:3416-3418] |
| Low EOS torque without the script | 0.6-0.75 | `docs/PhysicValues.txt:32` |
| Gates too low on 10.9 | height 56 | `docs/Upgrading Table 10.9.0.md:164` |
| Flupper v1 and v2 flasher scripts mixed | delete v1 parts and code first | [VPWS:4210-4212] |

---

## 6. Stern SPIKE tables (VPMU)

From the VPMU README (github.com/VPMUnleashed/vpmu, sections "Making a table" and "SPIKE 2"); see also
`research-builder.md` and the `spike-tables` skill.

- Script start: `Const cGameName = "<set>"`, `Const UseVPMModSol = 2`, load `controller.vbs`, then
  `Set Controller = CreateObject("VPMU.Controller") : Controller.GameName = cGameName`, which adds `spike2.vbs`.
- Required timers: `PinMAMETimer` (runs the emulation; without it SPIKE 2 stops 10 ms in) and `PulseTimer` (without
  it every `vpmTimer.PulseSw` is lost).
- Do not declare cabinet switches (`swCoin1`, `swStartButton`): `spike2.vbs` sets them from `cGameName`.
- Numbers are the manual's: switches by Switch Reference (CPU-board inputs 101-132), coils by Driver Reference 1-32
  (others 51+), lamps by Light Reference. An RGB LED is three lamps; GI strings and flashers are lamps too, read from
  `ChangedLamps`, which can be Empty (check `IsArray`).
- The node boards fire flippers, slings and pops. The table moves flippers from the flipper coils (`sLLFlipper` 48,
  `sLRFlipper` 46). GameOn is coil 33: `SolCallback(GameOnSolenoid) = "vpmNudge.SolGameOn"`.
- Flipper EOS switches follow the flipper angle. Motors and steppers are mechs (`Controller.GetMech`).
- Set the trough switches again once the machine runs. A blank NVRAM opens Stern's Guided Setup.
- Displays: a flasher's link or the table's display layout names `ctrl://VPMU/display?id=0` (`id=1` for a second one);
  VPX reads a layout only from `<table>.nix`.
- Staged flipper cabinets: `Spike2StagedFlippers = True`.
- With VPW inserts: a VPMU lamp level drives the light, and the light's `_animate` drives the insert primitive (2.5).
  **UNVERIFIED** end to end with VPMU's RGB lamp triples; map each colour channel deliberately.
- SPIKE 1 through VPX's PinMAME plugin: **UNVERIFIED** here; see the `spike-tables` skill.

---

## What could not be verified

- RubberizerZ as a named VPW script (1.6).
- A VPW rule for invisible collidable ramps under wire-ramp primitives, and for decals on primitives (2.3, 2.7).
- Whether VPW's flipper and dampener curves need retuning on the 10.9 profile (4.2).
- Original nFozzy/Roth tutorial posts on vpinball.com: search results say they were taken down; their content survives
  in the example script, which is cited instead.
- vpuniverse.com forum pages returned HTTP 403 to fetches (topic 8260). vpinball.com category pages returned no
  article list.
- `BlendDisableLighting` range: docs say 0..1, VPW uses ~165-300 (2.5). Both are recorded; test on our build.

## Sources

- VPW ROM Example Table 1.7, extracted: https://github.com/jsm174/vpw-example-tables (commit 977143d, 2026-09-22),
  `ROM Example Table VPW 1.7/script.vbs`, `gamedata.json`, `materials.json`, `collections.json`, `images.json`,
  `gameitems/`
- VPW Example Resource Table (original .vpx): https://vpuniverse.com/files/file/7787-vpin-workshop-example-resource-table/
- vpx_lightmapper README: https://github.com/vbousquet/vpx_lightmapper
- VPMU README: https://github.com/VPMUnleashed/vpmu
- Playfield resolution thread (bord, TerryRed, 2020): https://vpinball.com/?p=200630
- Stitching playfield scans thread (2018): https://vpinball.com/?p=88218
- Playfield mesh with holes (search snippet only): https://vpinball.com/forums/topic/creating-a-playfield-mesh-with-holes-tutorial-basic/
- Repo docs: `docs/PhysicValues.txt`, `docs/PhysicsPM5.txt`, `docs/JP's VPX Physics 2026.pdf`,
  `docs/JP's VPX Physics 2026 {SS,EM} Table physics.vpp`, `docs/JP's VPX Physics 2026 {SS,EM} Materials.mat`,
  `docs/Lights.md`, `docs/Upgrading Table 10.8.md`, `docs/Upgrading Table 10.9.0.md`, `docs/New Plunger Documentation.pdf`,
  `docs/VPZ File Format.md`, `docs/CommandReference.txt`, `docs/Changelog.txt`
- Repo source: `src/parts/primitive.cpp:192`, `src/parts/primitive.h:269`, `src/parts/Material.h:26-35`,
  `src/ui/win/dialogs/MaterialDialog.cpp:423-440`, `src/physics/physconst.h:45`, `src/core/def.h:723`,
  `src/core/generated/vpinball_script_api.inc:253-258`, `src/scripts/core.vbs:2958-2970`
