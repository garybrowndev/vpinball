# Testing a table edit or build

Order: offline checks -> SERVER self-playing test -> cabinet load check -> Gary plays. Everything a tool can prove is
proved on SERVER, so the cabinet and Gary see only a table that already works.

## 1. Offline (seconds, no game code)

- `-Convert` round trip: only save fields may differ, every key written must survive (`pack-format.md`).
- `Test-VbsSyntax.ps1`: compile check, name clashes with core.vbs / controller.vbs / spike2.vbs, and script-level names that hide a VBScript built-in (`Dim atN` hides `Atn`: names ignore case).
- `-Audit` through `Invoke-Vpx.ps1`: no `Errors while loading part` / `Unsupported part type`.
- Look at it: `vpx-table-editor/scripts/plot_pack.py` (top view over the art).

## 2. SERVER self-playing test (minutes, the real game code)

VPMU runs on SERVER inside the pinned VPX (`F:\Spike2\builder\vpx-pinned`, plugin in `plugins\vpmu`). A test copy
of the table plays itself; the game's own switch and coil counts are the result.

| Piece | Where |
|:--|:--|
| Exe | `F:\Spike2\builder\vpx-pinned\VPinballX_BGFX64_BH.exe` (copy of the cabinet's deployed exe) |
| Preferences folder | A new folder per run, holding the test ini as `VPinballX.ini`; pass it as `Invoke-Vpx.ps1 -PrefPath`. The run's `vpinball.log` lands there. Never share `%APPDATA%\VPinballX\10.9`: two sessions' runs overwrite each other's log (2026-12-20) |
| Test ini | `F:\Spike2\builder\test\server-test.ini` (builder) / `F:\Spike2\editor\test\server-test.ini` (editor): windowed, `StartupWizardVersion = 1`, `SetupDone = 1` (else the first-run wizard pauses play), `[Plugin.VPMU] PinMAMEPath` = a PinMAME folder of its own. No inline `;` comments (VPX blanks the value) |
| PinMAME folder | `roms` = junction to `F:\Spike2\roms-F` (SHA-256-checked copies of the cabinet's sets); `nvram` restored from a saved start `.nv` before every run (the cabinet's copy, or one after Stern's Guided Setup) |
| The test copy | Builder: `Build-Table.ps1 -AutoTest`. Editor: `make_edit_autotest.py <EDIT.vbs> <tests.json> <AUTOTEST.vbs>` beside a copy of the EDIT `.vpx` named `... AUTOTEST.vpx`. AUTOTEST copies never go to the cabinet |
| What the harness does | Coins (76 on Stern SPIKE 2), holds START (73), then moves the ball in play onto each placement every few seconds; coins up again after 20 s with no ball. The editor's version needs no timer part (it chains `vpmTimer.AddTimer`) and traces named Subs to a file (`Debug.Print` is skipped for locked tables) |
| Results | VPMU's `Spike 2: switch closures:` / `solenoid pulses:` lines in the run's log (`Read-VpmuSwitches.ps1 -Log <pref>\vpinball.log`), plus the harness trace file |
| Run | `Invoke-Vpx.ps1 -Command Play -Source <AUTOTEST.vpx> -PrefPath <folder> -TimeoutSec 150` (stopped at the timeout: that is the normal end). Run it with `run_in_background` |

Proved 2026-12-20 on the Godzilla LE EDIT: in one 150 s SERVER run the game counted 37 ×9 (new spinner), 62 ×1
(ramp), 51 ×1 (Magna Grab target) and fired the Godzilla magnet coil 16 ×1, the same three things Gary then confirmed
by hand on the cabinet.

Harmless lines in a SERVER run: `Unable to load file: ledcontrol.vbs` / `GlobalPlugIn.vbs` (cabinet-only helpers),
texture "not a multiple of 4x4" warnings.

## 3. Cabinet load check (one minute, with Gary's OK)

`Cabinet-Lock.ps1 -Acquire`, back up the game's `.nv`, `spike-tables/scripts/smoke-tables.ps1 -Tables '<stem>'`
(Direct3D 12, startup, ROM running, 0 script errors), restore the `.nv`. Before each launch: `Cabinet-Lock.ps1 -Assert`.

## 4. Gary plays (the only step that needs him)

One `AskUserQuestion` set per job: one question per change (works / wrong place / wrong feel / broken + notes) and
"can I close VPX?". Read `Read-VpmuSwitches.ps1` BEFORE closing VPX (a cabinet log once kept only its last ~70 s).
Release the lock.

## Measuring smoothness

`spike-tables/scripts/pm-audit.ps1 -Table <stem> -Label <name>`: 30 s in attract, PresentMon fps, frame p99, GPU busy.
For an A/B, swap only the sidecar `.vbs` between runs (example: `vpx-table-editor/references/nbc-ab-runner.example.ps1`).
GPU busy well under the 6.94 ms frame budget with low fps means script (CPU) cost, not rendering.

## Not used yet (needs Gary's OK: the cabinet firewall is off)

RemoteControl (UDP buttons) and Inspector (HTTP switch read/write) plugins, enabled only in a separate test ini.
The SERVER self-playing test made them unnecessary so far. Details: `../planning/research-control.md`.
