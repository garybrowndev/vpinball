# Plan: `vpx-table-builder` skill

Proposed home: `C:\code\Pinball\vpinball_ballhistory\development\.claude\skills\vpx-table-builder\`. Nothing has been created. This is a plan only.

## 1. Honest feasibility verdict

| Goal | Verdict | Why |
|:--|:--|:--|
| **Milestone 1:** a flat table that starts a real Godzilla game, flips, scores and drains | **Very feasible**, a few days of build and test | VPX packs and unpacks tables as JSON (`-Convert`, `src/core/AppCommands.cpp:751`). VPMU runs a table written against the manual's own switch, coil and lamp numbers. Template parts already exist in `src/assets/exampleTable.vpz/parts/` (checked: `LeftFlipper.json`, `RightFlipper.json` and others). |
| Every shot wired and played under the real rules | **Achievable over weeks**, with Gary playing to judge feel | Switch positions can come from the game's own data (PAD's `devicexy.py`). Ramp heights and entrances need repeated trial and error. |
| Looks like a community release (3D toys, plastics, baked lighting) | **Not realistic for Claude alone** | Needs Blender modelling and VLM light baking. Claude can get to a clean "functional look", not a showpiece. |
| Fixing Gary's existing Godzilla LE table | **Faster win than a from-scratch build** | That job belongs to the sibling `vpx-table-editor` skill. This skill reuses the same JSON pack route. |

I found no public tool that turns a photo plus a manual into a VPX table. The closest prior art is PAD's `vpxgen.py` (`davidvanderburgh/pinball-asset-decryptor`, `tools/spike2_emu/vpx/`), which builds flat tables from Stern game data.

## 2. Inputs needed from Gary

| Input | Needed for | Required? |
|:--|:--|:--|
| Which machine and model: **Godzilla Pro** (`godzilla_117`) first, LE later | ROM set and which mechs exist | Yes. The Pro is recommended: per VPMU `src/spike2/README.md` it has no building stepper, shield motor, bridge, Mecha magnet or VUK. |
| The service manual PDF as a local file | Switch, coil and lamp references, assembly drawings, playfield parts map | Yes. The online copies are over 10 MB and the research agents could not read them. |
| A top-down playfield photo: as square-on as possible, high resolution, flippers and slings visible | Playfield image and traced geometry | Yes for the look. Optional for M1 if the game's 313 × 710 service drawing is usable. |
| OK for each cabinet test session (time slot) | Live load and play tests | Yes, per spike-tables `references/cabinet.md` |
| OK to turn on the RemoteControl and Inspector plugins **in a test-only ini** | Automated input and switch checks | Yes. The cabinet's firewall is off, so these ports would be open to the whole LAN. |
| Whether a Stern game-card image is available for PAD extraction | Exact switch and LED X/Y positions | Optional. Without it, positions are traced from the manual and photo. |
| Play-test verdicts ("this ramp feels wrong") | Physics and shot tuning | Yes, from milestone 2 on |

## 3. Pipeline

| # | Step | Tool or source | Output |
|:--|:--|:--|:--|
| 1 | **Numbers.** Get every switch, coil, mech and lamp number the table must use | `vpmu_view godzilla_117 --devices <folder>` or `PINMAME_DEVICES` (VPMU README), cross-checked against the manual | `devices.csv`. UNVERIFIED that `vpmu_view` ships on the cabinet or builds on SERVER. |
| 2 | **Positions.** Get X/Y for every switch, coil and LED | PAD `devicexy.py` from game data if it runs; otherwise trace from the manual's parts map and the photo | `positions.json` |
| 3 | **Playfield image.** Straighten the photo to scale | Perspective-correct using reference points (flipper pivots, data positions). Scale is 47.06 VPU per inch (`src/core/def.h:723`). | `playfield.png`. The 20.25 × 45 inch playfield size is UNVERIFIED. |
| 4 | **Spec.** Write one human-readable description of the table | Claude writes it | `table-spec.json`: parts, positions, heights, wiring |
| 5 | **Generate.** Turn the spec into a VPZ folder pack | `gen_table.py` (new). It clones template JSON from `exampleTable.vpz` and fills in positions. | `pack/` folder (`table.json`, `parts/*.json`, `script.vbs`, `images/`) kept under git |
| 6 | **Script.** Write a native VPMU script (no patcher, no map) | `Set Controller = CreateObject("VPMU.Controller")`, `cGameName="godzilla_117"`, `Const UseVPMModSol = 2`, timers `PinMAMETimer` and `PulseTimer`, `cvpmTrough`, `SolCallback(GameOnSolenoid)` (VPMU `scripts/spike2/spike2.vbs` header) | `script.vbs` inside the pack |
| 7 | **Pack and check offline** | `VPinballX_BGFX64.exe -Convert pack out.vpx`, then a round trip back to a pack and a diff to catch silently ignored keys (`JSONSerializer.cpp` drops unknown keys), then `-Audit`, then a `-CaptureAttract` still | `.vpx` plus audit log plus screenshot. UNVERIFIED that `-Convert` runs headless with no modal dialog, so run it with a timeout. |
| 8 | **Rule checks without physics** (cabinet, approved run) | Inspector `POST /api/state?id=…0005.<sw>&value=1`, held 50 ms, then read the coils, lamps and score | Pass or fail per switch. UNVERIFIED that VPMU switches show in Inspector. |
| 9 | **Ball checks** (cabinet, approved run) | RemoteControl UDP (Start, Launch, flips), plus a test-only sidecar `.vbs` that moves the ball in play to `x y vx vy`, plus the VPMU `switch closures` lines in `vpinball.log` | Per-shot "switch N fired". The UDP packet layout is UNVERIFIED until the first packet. |
| 10 | **Gary plays** | Gary on the cabinet | Feel and tuning notes, then back to step 4 |

Rule throughout: all builds are new files with new names, kept in a scratch folder and then a new table filename. Never overwrite an existing table, and never re-run vpmu-patcher on a built table.

## 4. What is automatic and what needs a human

| Task | Automatic (Claude) | Needs Gary |
|:--|:--|:--|
| Reading numbers from the manual or `vpmu_view` | Yes | Supply the PDF |
| Placing switches, inserts and lights | Yes, from data or traced | Spot-check one screenshot |
| Flat walls, guides, orbits | Mostly; traced from the photo | Confirm odd shapes |
| Ramp heights, entrances, wire ramps | First guess only | Play-test, several rounds |
| Script wiring (trough, flippers, slings, pops, magnets) | Yes | None |
| Pack, convert, audit, screenshot | Yes | None |
| Switch-level rule tests | Yes, once the harness is approved | Approve the test session and ports |
| Shot reachability (ball goes where it should) | Partly; ball placed by script and logged | Final judgement |
| Flipper and physics feel | Starts from the VPW example physics | Yes, only Gary can judge |
| 3D toys, plastics, lighting | No | Out of scope, or Gary sources community meshes |
| Stern Guided Setup on blank NVRAM (first boot of `godzilla_117`) | No | Once, using service keys 7/8/9/0 with the coin door open |

## 5. Milestone 1: minimal playable Godzilla Pro table

**Scope:** playfield image (photo or service drawing), outer walls, both flippers, two slings, the trough (drain plus ball release), shooter lane with auto-plunger, and the two VPMU timers. At least one scoring switch beyond the slings (for example an outlane). No ramps, mechs or toys.

**Done criteria.** Every item must be shown with a receipt, not claimed:

| # | Criterion | Receipt |
|:--|:--|:--|
| 1 | The pack converts to `.vpx` and back with only `save_date`/`save_rev` differing | `git diff --no-index` output |
| 2 | `-Audit` loads it with no `Errors while loading part` or `Unsupported part type` | `vpinball.log` grep |
| 3 | The `-CaptureAttract` still shows the layout lined up with the playfield image | PNG |
| 4 | On the cabinet: Guided Setup done once, then coin and START accepted | Screenshot plus `switch closures` line |
| 5 | Ball 1 served to the shooter lane and launched | Log plus screenshot |
| 6 | Flippers fire from the real buttons and from RemoteControl bits 0/1 | `solenoid pulses` line |
| 7 | A sling and an outlane hit score on the LCD | LCD screenshot plus switch-closure counts |
| 8 | A drain serves ball 2, and the game ends normally after ball 3 | Log |
| 9 | No existing cabinet table was modified | File list and hashes before and after |

## 6. Later milestones

| # | Milestone | Main work | Done when |
|:--|:--|:--|:--|
| M2 | **All playfield switches** | Every lane trigger, standup, spinner (all 3), pop and scoop at its data position. Every insert as a light at its LED position. | Each switch passes the Inspector close test. The attract light show matches inserts by eye. |
| M3 | **Flat geometry** | Guides, orbits, inlanes and outlanes traced from the straightened photo | Scripted ball placements reach every orbit and lane switch |
| M4 | **Ramps** | Left halfpipe and other ramps with drag-point heights from the manual drawings plus estimates, then wire returns | Ramp-made switches fire from placed balls, and Gary accepts the feel |
| M5 | **Mechs (Pro)** | Upper flipper, the Godzilla magnet with its captive ball (switch 51, coil 16) | The magnet grabs on coil 16 and the captive ball scores 51 |
| M6 | **Physics** | VPW example-table physics (nFozzy flippers, rubber dampening) from `jsm174/vpw-example-tables` | Gary signs off on the feel |
| M7 | **LE variant** | Building stepper (mech 0), shield motor (mech 1), bridge, Mecha magnet, VUK | Each mech moves on its coil and its optos report |
| M8 | **Looks (optional)** | Plastics as textured walls; community or Blender primitives; possibly VLM baking | Gary decides whether it's worth it |
| M9 | **Generalise** | Make the skill take any Spike 2 title: manual plus photo plus ROM name | A second title reaches the M1 criteria |

## 7. Risks

| Risk | Impact | Mitigation |
|:--|:--|:--|
| Ramp and toy 3D shapes can't be read from a top-down photo or 2D drawings | Many rounds on ramp entrances; PAD notes record a flat-to-wire join throwing the ball back | Start flat; one ramp at a time; ball-placement tests before asking Gary |
| Photo perspective and scale errors | Switches sit off their lanes | Correct against known points; overlay data positions on the screenshot |
| VPZ format marked "preliminary … may change" (`docs/VPZ File Format.md`); unknown keys silently dropped | Edits lost without warning after an upstream sync | Round-trip diff after every build; pin the exe used to build |
| Map IDs vs manual numbers (e.g. map `"start": 1036` vs manual START 73) | Wrong wiring | Native VPMU route only; take numbers from `vpmu_view`/the manual, never from patcher maps |
| UNVERIFIED pieces: `vpmu_view` availability, PAD extraction on our ROM set, Inspector exposing VPMU switches, UDP layout, `-Convert` headless | Pipeline steps 1, 2, 8 and 9 could fail | First approved cabinet run is a harness smoke test; fall back to manual tracing and script logging |
| One shared cabinet; SERVER's ability to run VPMU locally is UNVERIFIED | Slow test loop; clashes with Gary's play | Batch tests; check `Win32_Process` and ask first; investigate local VPMU on SERVER early |
| Plugin ports open to the LAN (firewall off) | Anyone on the network could drive the table | Enable only through a `-TableIni` test ini on the TEST copy; never in the global ini |
| Blank `godzilla_117` NVRAM opens Guided Setup | Blocks the first automated run | Gary does it once; keep the resulting `.nv` |
| Stern art and any community meshes are personal-use only | Legal | Never publish or redistribute built tables or their assets |
| Physics feel is subjective | "Plays" but feels wrong | VPW physics baseline; Gary's verdict is the gate from M4 on |
| Scope creep into a full art rebuild | Weeks spent with nothing playable | M1 through M5 are functional only; looks stay optional (M8) |

Sources: the repo files checked this session are `src/core/AppCommands.cpp:740-752`, `src/core/def.h:723` and `src/assets/exampleTable.vpz/parts/`. Everything else comes from the four research reports in this task, which cite VPMU README and `spike2.vbs`, PAD `tools/spike2_emu`, francisdb/vpxtool and `vpin`, and `jsm174/vpw-example-tables`. I did not recheck those external sources this session.