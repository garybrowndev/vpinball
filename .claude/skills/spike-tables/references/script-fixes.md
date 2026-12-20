# Script and settings fixes (the per-table checklist)

Every one of these was found by Gary hitting a symptom on the cabinet on 2026-12-19/20. A re-patch (new table version, new
ROM set, new map) regenerates the script and **wipes them**, so re-apply after every patch.

## Ground rules

- **Edit only the sibling `<table>.vbs`**, never the `.vpx`. VPX runs a same-named `.vbs` beside the table instead of the
  embedded script; deleting the `.vbs` undoes everything.
- **Read and write byte-exact (Latin-1).** Saving a script as ASCII silently turns non-ASCII characters into `?` (Munsters
  1.05 lost 14 bytes that way). In PowerShell 7: `[IO.File]::ReadAllText($f, [Text.Encoding]::Latin1)` /
  `WriteAllText(..., Latin1)`. Windows PowerShell 5 has no `Latin1` property, so these scripts need `pwsh`.
  Check after any edit: the count of bytes > 127 must be unchanged against the backup.
- **Back up first** as `<file>.pre-<what>` (`.vbs.pre-directflip`, `.ini.pre-d3d12`, `.vbs.pre-pupfix`, `.vbs.oldstart.bak`).
  Log the backup name in setup-log.
- **One fix, one symptom.** Don't stack speculative changes.

## Automatic: `scripts/Apply-Spike2Fixes.ps1` (pwsh 7)

```
pwsh -File scripts/Apply-Spike2Fixes.ps1 -In "<out>\<Name> VPMU.conv.vbs" -Out "<out>\<Name> VPMU.vbs"
```
It prints one line per fix. Read them: a `SKIPPED` usually means a hand fix below is due.

| # | Fix | Symptom it cures | How |
|:--|:--|:--|:--|
| 1 | **VPMU start line** | VPMU's "script out of date / not supported soon" notice at load | `LoadVPMALT "", "spike2.vbs", 3.61` → `Set Controller = CreateObject("VPMU.Controller") : Controller.GameName = cGameName`. **Skipped** when the table defines its own `Sub LoadVPMALT` (see hand fix A) |
| 2 | **Duplicate VPMKeys load** | Popup "Can't open VPMKeys.vbs" (Iron Maiden, Guardians) | Comments out the table's own `ExecuteGlobal GetTextFile("VPMKeys.vbs")`: VPMU's system script already loads it |
| 3 | **Tilt bob** | Mechanical tilt does nothing | First line of the generated `Table1_KeyDown`: `If KeyCode = MechanicalTilt Then vpmNudge.DoMechTilt`. The patcher's handler never calls `vpmKeyDown`. Warns if the script has no `vpmNudge.TiltSwitch` (hand fix B) |
| 4 | **Direct flip** | Flips 10-16 ms late (Munsters: 17 of 210 late before, 0 of 174 after) | `scripts/apply-directflip.ps1`: while the ROM's GameOn solenoid is on, the lower flipper buttons fire the flippers directly and the ROM's lower flipper coils are ignored. Only when `SolCallback(GameOnSolenoid) = "vpmNudge.SolGameOn"` exists. Upper flippers stay ROM-driven |

## By hand, when needed

| | Fix | When | How |
|:--|:--|:--|:--|
| A | **Own-LoadVPMALT start** | Fix 1 skipped: the table defines its own `Sub LoadVPMALT` that also starts B2S (Black Knight, Munsters, Star Wars Pro llyrric). Replacing the call lost the backglass and key handling | Keep their structure; after the start line add the VPMU start plus an explicit B2S start: `If Not B2SOn Then Set B2SController = CreateObject("B2S.Server") : B2SController.B2SName = B2ScGameName : B2SController.TableName = ActiveTable.FileName : B2SController.Run() …`, and put `B2SController.TableName = ActiveTable.FileName` after every `B2SController.B2SName = B2ScGameName`. B2S Server 2.1.6 finds the table by `TableName`; without it, no backglass. Copy the block from Munsters 1.05's `.vbs` on the cabinet |
| B | **TiltSwitch** | Native tables with no `vpmNudge.TiltSwitch` (Star Wars LE TFC) | Add `vpmNudge.TiltSwitch = swTilt` after the `TiltObj` line. core.vbs defaults the tilt switch to 0, so the bob pulsed nothing |
| C | **Action button** | The table's action/fire button is only mapped to RightMagnaSave (Black Knight, Bond) | Add `If KeyCode = LockBarKey Then Controller.Switch(100) = True` (and `= False` in KeyUp) after the PlungerKey lines (100 = lockdown/action switch on these games; check the ROM's switch list for others). Globally, Gary's centre button (JoyToKey gamepad 2 button 12 → Right Ctrl) drives VPX's Lockbar via `VPinballX.ini` `Mapping.Lockbar = Key;226|Key;228`; never map it to PlungerKey (wrong button) |
| D | **PuPlayer** | "Variable is undefined: 'PuPlayer'" at startup (Guardians JoeShmoee Mod dropped its Dim) | `Dim PuPlayer : Set PuPlayer = New PadNoPuP` (the patcher supplies `PadNoPuP`) |
| E | **Missing objects** | "Variable is undefined: 'K9'" style errors for table objects | The table lacks objects the map needs. **Retire it**, don't patch around it |

## Per-table `.ini` (not in the script)

```ini
[ScoreView]
ScoreViewOutput = 1        ; LCD/DMD score window on the L156 (this table only; global stays 0)
[Plugin.Nixie]
Enable = 1                 ; Nixie draws the .nix layout (globally disabled)
[Plugin.PinMAME]
Enable = 1                 ; SPIKE 1 tables only
[Player]
GfxBackend = Direct3D12    ; every table that opens a second VPX window
```

Why Direct3D 12: on Direct3D 11 the second window's Present blocks VPX's render thread ~6 ms on frames where it is drawn,
so ball positions are sampled unevenly and the ball jitters while F11 still says 144. Measured with PresentMon 2026-12-19,
Godzilla, attract mode: animation error ±5.2 ms on D3D11, ±1.3 ms on D3D12 (LCD present p90 6 ms → 0.4 ms). Normal tables
stay on D3D11: D3D12 was **worse** there (Black Pyramid ±0.5 → ±1.85 ms). Settings that did **not** help: MaxPrerenderedFrames 2,
windowed/composed score window, upstream commit 678840270. Full numbers: `references/research/settings-audit/results.md`.

## Backglass setup

- `.directb2s` named like the table.
- `Tables\B2STableSettings.xml`: an entry named after the table's `B2ScGameName` (or cGameName if it has none) with
  `<HideB2SDMD>1</HideB2SDMD>`, cloned from the `godzilla` entry. Back up the xml first
  (`B2STableSettings.xml.pre-<batch>-<date>`). Reuse an existing entry if one has that name (Deadpool 7.0.2 → `jpsdeadpool`).
  Never add entries for the CGC remakes: their WPC names belong to Gary's original tables.
- `C:\Visual Pinball\B2SBackglassServer\ScreenRes.txt` line 5 is `@3840` (the screen at x=3840). If backglasses jump to the
  playfield after a driver or Windows update, check this first.
