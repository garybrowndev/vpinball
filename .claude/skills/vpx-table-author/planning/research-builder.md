# Feasibility: Claude building a whole VPX table of a Stern machine (Godzilla) from a playfield picture and the manual

## Verdict

**The first milestone is very feasible.** A table that starts a real Godzilla game, flips, scores and drains should take a few days of build-and-test. Three things already exist that make this mostly a text-writing job:
- This repo's VPX can load and save a table as a folder of JSON files.
- VPMU runs a table written against the manual's own switch, coil and lamp numbers.
- Someone has already built a generator for flat, playable tables from Stern game data.

**A table that plays every shot under the real rules looks achievable** over weeks of iteration, with Gary playing to judge it. **A table that looks like community releases is not realistic for Claude alone.** That needs 3D toys and plastics, sculpted ramps and baked lighting.

## Facts checked in this session

**1. Tables can be written as JSON (VPZ packs), and the cabinet exe supports it.**
- `src/utils/JSONSerializer.h` describes the format: `manifest.json`, `table.json`, one JSON file per part in `parts/`, plus images, sounds and meshes in their normal file formats. A folder pack keeps a `.git` folder, so a table can live under version control.
- The command line (`src/core/AppCommands.cpp:740-752`) has `-Convert <src> <dst>` (between .vpx and a pack), `-Audit <table>`, `-Play`, and `-CaptureAttract <spec.json>`. The capture spec (`src/core/CaptureSpec.h`) supports a single still of the playfield with windows hidden.
- Reference material is in the repo: `src/assets/exampleTable.vpz/` has 367 parts (179 primitives, 50 walls, 36 lights, 35 rubbers, 18 ramps, 12 triggers, 2 flippers and more). Flippers, ramps with drag points and the other parts are plain, readable JSON (see `parts/LeftFlipper.json` and `parts/Ramp1.json`).
- I checked the deployed `Z:\Visual Pinball\VPinballX_BGFX64_BH.exe` (2026-12-19). It contains the strings "Convert a table between the .vpx and VPZ", "CaptureAttract" and "vpinball-pack".
- Table units come from `src/core/def.h:723` (`INCHESTOVPU = 50/1.0625`, so 47.06 units per inch). A 20.25 × 45 inch playfield would be about 953 × 2118 units. UNVERIFIED: that Stern's playfield is exactly 20.25 × 45 inches.

**2. A built table can talk to VPMU directly, with no patcher or map.**
- VPMU's README ("Making a table" section) and its `scripts/spike2/spike2.vbs` header say:
  - numbers are the factory manual's: switches by Switch Reference, coils by Driver Reference (1-32, others from 51 up), lamps by Light Reference (an RGB light is three lamps);
  - the table needs timers named `PinMAMETimer` and `PulseTimer`, and should set `Const UseVPMModSol = 2`;
  - the controller line is `Set Controller = CreateObject("VPMU.Controller") : Controller.GameName = cGameName`;
  - the node boards fire flippers, slings and pops themselves. GameOn is coil 33, and the lower flipper coils are `sLLFlipper` 48 and `sLRFlipper` 46.
- `vpmu_view <set> --devices <folder>`, or the `PINMAME_DEVICES` environment variable, writes a CSV of every switch, coil, mech and lamp with the numbers a table uses. So the manual is needed for *where* parts are, not for the numbers.
- vpmu-patcher's map route (`F:\Spike2\tools\vpmu-patcher\MAPS.md`, `F:\Spike2\maps\vpxshadow.py`) rewrites an existing scripted table. It is the wrong tool for a new build, though `retrofit_triggers` and `retrofit_items` are useful for adding parts to an existing table.
- Pitfall: map ids are not manual numbers. `godzilla_pro.shadow.json` has `"start": 1036`, while VPMU's README gives Godzilla's START as switch 73. Using the native route avoids mixing the two.

**3. Prior art: Pinball Asset Decryptor (PAD) already generates tables from Stern game data.**
- `davidvanderburgh/pinball-asset-decryptor`, `tools/spike2_emu/vpx/vpxgen.py` (last commit 2026-10-28: "ramps, orbits, guides and slings traced from the title's own drawing"):
  - builds a flat table from the game's own device positions and its service-menu playfield drawing;
  - places triggers, pops, targets, spinners, saucers, slings, flippers, plunger, drain and lights;
  - hand-traced wall and ramp outlines are in `vpxgen_geo/` (only `james_bond_le.json` so far).
- `tools/spike2_emu/devicexy.py` says the game program holds every switch, coil and LED with X/Y positions. For Godzilla Pro these land on a 313 × 710 drawing (`scaled_godzilla_pro_playfield.png`), so positions come from data, not from reading a photo.
- `vpxauthor.py` produces a per-title checklist plus a starter map. `vpxprobe.py` prints, live, which lamp, coil or switch the running game touches.
- UNVERIFIED: whether PAD's extraction runs on SERVER from our ROM set or card, and whether a `vpxgen` table runs under VPMU rather than PAD's own controller.

**4. Godzilla specifics** (VPMU `src/spike2/README.md`):
- The Pro (`godzilla_116`/`_117`) has **no** stepper board (no building), no shield motor, no bridge, no Mechagodzilla magnet and no VUK.
- The LE adds the building (mech 0, stepper steps) and the shield (mech 1).
- **The Pro is the right first target.**
- `godzilla_117.zip` and `godzilla_117h.zip` are in the cabinet's `Tables\pinmame\roms`. Only `godzilla_117h.nv` exists, so a Pro table starts from blank NVRAM and opens Stern's Guided Setup once. Leave it with the service keys 7/8/9/0 with the coin door open (End toggles the door).

**5. Other tools**
- francisdb/vpxtool (pushed 2026-12-18): `new`, `extract` to JSON, `assemble`, `convert` (vpx ↔ pack), `audit`, `verify`, `capture`, `export` (obj/gltf).
- francisdb/vpin, the Rust library behind it: reads and writes VPZ, and can generate meshes from drag points.
- VPin Workshop example table: `jsm174/vpw-example-tables` (pushed 2026-09-22), the standard source for modern physics and sounds.
- vbousquet/vpx_lightmapper (pushed 2026-10-17): Blender baked lighting, needed for good-looking tables.
- Visual Pinball Engine (VPE, Unity): reads and writes .vpx and has switch/coil managers, but it is still in development.

**6. Other attempts at AI-built tables**
- A VPUniverse listing (from a search snippet only; the page itself returned 403, so UNVERIFIED) describes an original table built by Claude Code coordinating agents, with Gemini art, Blender and vpxtool, on the VPW example table's physics.
- MPF group, "AI rebuilding Bally Eightball": the AI wrote the game rules, not a VPX table. The AI also edited the framework's core code, which had to be undone, and the rules were not checked against Bally's.
- I found no public tool that turns a photo plus a manual into a VPX table.

## Proposed first milestone: Godzilla Pro, a functional table

1. **Generator.** A Python script (`gen_table.py`) turns a small `table-spec.json` into a VPZ folder pack. It copies template parts from `exampleTable.vpz`: flippers, slingshot walls and rubbers, drain kicker, ball-release kicker, shooter-lane trigger, impulse plunger, the two required timers, and the outer walls. The playfield image starts as Gary's photo, straightened, or the game's 313 × 710 drawing.
2. **Script.** Native `spike2.vbs` start with `cGameName="godzilla_117"`, `cvpmTrough` on the trough switches, auto-plunger on its Driver Reference coil, flippers driven by the coils, and `SolCallback(GameOnSolenoid)="vpmNudge.SolGameOn"`. All numbers come from `vpmu_view godzilla_117 --devices` (UNVERIFIED that the tool ships in the cabinet's plugin folder).
3. **Build and check:** `VPinballX_BGFX64_BH.exe -Convert <pack> <out>.vpx`, then `-Audit`, then a hidden `-CaptureAttract` still to confirm the layout.
4. **Pass criteria** (cabinet, with Gary's OK, as a new file only):
   - one-time Guided Setup, then coin and START;
   - BALL 1 served to the shooter lane and launched;
   - flippers work, and a sling or outlane hit shows in `vpinball.log` and on the LCD score;
   - a drain serves ball 2.

## Staged path to a full table

1. **Every playfield switch** placed at its position from the game data: lane triggers, standups, spinners (including the right spinner Gary noted), pop, scoop saucer. **Every insert** as a light at its LED position. The attract-mode light show then checks the lamp mapping by eye. A scripted test mode (a key that places a ball at a given position and speed and logs `_Hit`, or Ball History's trainer) checks each shot without a person playing.
2. **Geometry** traced from the straightened photo: guides, orbits, flat ramps, then wire ramps. Heights come from the manual's assembly drawings and estimates (UNVERIFIED that these drawings are enough).
3. **Mechs:** upper-left flipper, the Godzilla magnet with its captive ball, shield targets. For the LE: the building stepper (mech 0) and the shield motor (mech 1).
4. **Physics** from the VPW example table: nFozzy flippers, rubber dampening.
5. **Looks (optional and the hardest):** plastics as textured walls, then primitives and toys. Without Blender modelling and VLM baking it stays at a functional look.

## The hard parts

- **3D heights and shapes** of ramps and toys cannot be read from a top-down photo or the manual's 2D drawings. Expect iteration on ramp entrances and exits. PAD's notes record a flat-to-wire ramp join throwing the ball back.
- **Turning the photo into a flat, to-scale image** needs reference points (flipper pivots, the game data's device positions) to correct the perspective.
- **Feel:** physics tuning, and judging whether a shot is right, needs Gary's play. Automated checks only prove that switches fire.
- **Mechs** have to be modelled in the table even though VPMU emulates them.
- **Art:** Stern's playfield art and any community meshes are for personal use only; never redistribute them.
- **One shared cabinet** for live testing. UNVERIFIED whether SERVER can run VPMU and play tables locally, which would allow a faster loop.
- **Gary's actual complaint** is about the existing Godzilla LE table (missing right spinner, left orbit that should be a ramp, magnet not working). Editing that table's JSON (`-Convert` to a pack, edit, convert back) is likely the faster win, alongside the from-scratch builder.

## Sources

- Repo: `src/utils/JSONSerializer.h`, `src/core/AppCommands.cpp:725-764`, `src/core/CaptureSpec.h`, `src/core/def.h:717-723`, `src/assets/exampleTable.vpz/`
- Local: `F:\Spike2\tools\vpmu-patcher\{README.md,MAPS.md,maps\godzilla_pro.shadow.json}`, `F:\Spike2\maps\vpxshadow.py`, `.claude\skills\spike-tables\references\{architecture.md,inventory.md}`
- [VPMU README](https://github.com/VPMUnleashed/vpmu), `scripts/spike2/spike2.vbs`, `src/spike2/README.md` (read with gh)
- [PAD vpx tools](https://github.com/davidvanderburgh/pinball-asset-decryptor/tree/main/tools/spike2_emu/vpx): `vpxgen.py`, `vpxauthor.py`, `vpxprobe.py`, `../devicexy.py`, `../switchxy.py`
- [vpxtool](https://github.com/francisdb/vpxtool), [vpin](https://github.com/francisdb/vpin), [vpw-example-tables](https://github.com/jsm174/vpw-example-tables), [vpx_lightmapper](https://github.com/vbousquet/vpx_lightmapper), [VPE](https://github.com/freezy/VisualPinball.Engine)
- [MPF "AI rebuilding Bally Eightball"](https://groups.google.com/g/mpf-users/c/xHj-w-82_3A), [VPUniverse listing (search result only)](https://vpuniverse.com/files/category/104-visual-pinball/), [Godzilla Premium/LE manual](https://cdn.shopify.com/s/files/1/0918/5506/1288/files/Stern-Godzilla-Pinball-Machine-Premium-Edition-Service-and-Operation-Manual.pdf), [Godzilla rulesheet](https://sternpinball.com/wp-content/uploads/2022/06/Godzilla-Rulesheet.pdf)