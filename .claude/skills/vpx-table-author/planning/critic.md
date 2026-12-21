# Critique of the `vpx-table-editor` and `vpx-table-builder` plans

This was a read-only review. Nothing was launched or written. I read repo code, cabinet files over the `\\virtualpin\d$` share and `Z:\`, and the VPMU README through `gh`.

## A. Wrong or unverified claims

1. **`-Convert` with a sidecar `.vbs` (editor steps 2, 3 and 7; format research "wire it in script.vbs").**
   - On load, a matching `<name>.vbs` replaces the script (`src/parts/pintable.cpp:1568-1579`). It is also found in `user\` and `scripts\` subfolders and the exe folder (`src/core/FileLocator.cpp:414-431`).
   - On save, VPX writes the override text back into that `.vbs` and saves `m_original_table_script`, the old embedded script, as the table's script (`pintable.cpp:1464-1483`). A VPZ pack gets the same path, so the pack's `script.vbs` is the embedded script, not the VPMU sidecar (`src/utils/JSONSerializer.cpp:1576`).
   - Result: editing the pack's `script.vbs` does nothing while `EDIT.vbs` exists. Running `-Convert` against the live Tables path would rewrite Gary's live `.vbs`, possibly re-encoding it as UTF-8 (`pintable.cpp:1469-1472`).
   - UNVERIFIED: whether the 2.6 VPMU `.vpx`'s embedded script matches its sidecar.
2. **"`-Convert` is headless, a dialog is only possible."** `main.cpp:252` installs `win32DialogSink` for the whole process. Convert failures call `ShowMessage(Error)` (`AppCommands.cpp:650` and `:664`), which goes to that sink. A modal dialog on failure is likely (inferred from the code, not tested), so a timeout plus kill is required, not optional.
3. **Offline `-CaptureAttract` or test runs on SERVER (builder step 7, editor step 12).**
   - Both forms exist: `<frames> <fps> <table> [noloop]` or `<spec.json>` (`AppCommands.cpp:752`).
   - A VPMU table's script runs `CreateObject("VPMU.Controller")`. If that fails it shows `MsgBox "Can't start "...` (2.6 VPMU `.vbs:679`), which would block. Spec mode only silences VPX's own messages (`AppCommands.cpp:539`), not script `MsgBox`.
   - VPMU on SERVER is UNVERIFIED. Capturing on SERVER needs a stub-script copy.
4. **Builder premise: "Godzilla Pro first, nothing comparable exists" is wrong for this cabinet.**
   - `Godzilla Pro (Stern 2021) Nightmare Before Christmas 1.0.2 VPMU.vpx` (258 MB) is already in Tables, with `cGameName = "godzilla_117"` (`.vbs:175`).
   - It already wires the spinners and the Godzilla target:
     - `Spinner001_Spin : vpmTimer.PulseSw 37` (right / Shield Ramp spinner, `.vbs:13228`)
     - `Spinner002` sends 60 and `Spinner003` sends 28
     - `Target007_Hit : vpmTimer.PulseSw 51` (`.vbs:13235`)
   - So builder M1 would duplicate a working table, and the editor has a ground-truth reference for fixes (a) and (c) that neither plan uses.
5. **Editor scope misses a second broken table.** `Godzilla (Stern 2021) masonm 70th B&W 1.0.0 VPMU.vbs` is the same marty02 script: same `sw46`/`sw62`/`sw63` lines 860-862, same `godzilla_117h`. It almost certainly has the same three bugs.
6. **"Done when 37×N ≈ spinner turns" will fail.** The VPMU spike2 README (around line 606-610) says a closure stands at least 34 ms, and "a fast spinner is counted up to ~25 turns a second". Use "37 counts more than once per pass" instead, and compare with the NBC table.
7. **Inspector ids.** The `EEEE.RRRR.MMMM` parts are hex, so switch 37 is `0025`. That the mapping id equals the switch number is UNVERIFIED. The plans write `…0005.<sw>` as if decimal.
8. **Turning on plugins through `-TableIni`.**
   - Plausible from the code: the table settings override is set before plugins load (`player.cpp:139`), and Enable is read from `m_ptable->GetSettings()` (`player.cpp:233`).
   - UNVERIFIED: whether the plugins' own keys (RemoteControl `RunMode`/`Port`, Inspector `port`) are read through that override.
   - Defaults: RemoteControl `RunMode` defaults to 1 (Controller) and `Port` to 0 (`RemoteControl.cpp:266-267`). Inspector `port` defaults to 2113 (`InspectorPlugin.cpp:41`).
9. **Checked and correct:**
   - UDP layout: `StateMsg{u16,u32,VPXInputState}`; the nested struct holds u64 fields, so it is 8-aligned and 56 bytes total (computed, not measured).
   - `Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log` exists.
   - `godzilla_117h` is the LE ("GODZILLA PRE/LE", VPMU README around line 1386-1395).
   - The Pro lacks the shield motor (12, optos 41/42, target 39), the bridge (13), the Mecha magnet (17) and the VUK (18).
   - Only `godzilla_117h.nv` exists in `Tables\pinmame\nvram`.
   - The local `build\Release\VPinballX_BGFX64.exe` exists.

## B. Missing steps

- **Full sidecar set.** Each VPMU table has `.vpx`, `.vbs`, `.ini`, `.directb2s` and `.nix` (folder listing). EDIT copies need all five renamed. Without them there is no backglass, no per-table settings, and probably no score display. What `.nix` is is UNVERIFIED; it is likely Nixie plugin config (`Settings_properties.inl:1484`).
- **Where files are built.** Build on SERVER's local disk and copy once. spike-tables `add-table.md:42` says never straight onto the cabinet share ("that once hung"). The Tables folder is OneDrive, so every iteration syncs about 68 MB.
- **Launcher and records.** Add a `Play … EDIT.bat` with the same `-minimized -play` arguments Popper uses, plus TEST-GUIDE and inventory rows (`add-table.md:106-114`).
- **Builder M1 display.** M1 criterion 7 ("score on the LCD") has no step for the display, backglass or sound wiring.
- **Which exe converts.** Pin `-Convert` to a copy of the cabinet's deployed `_BH` exe, so the saved format is the one the cabinet loads, not whatever `development` builds next.

## C. Risks to the cabinet and Gary's tables

- **NVRAM.** EDIT and test copies share `godzilla_117h.nv` with the live 2.6 and masonm tables. Automated games and Inspector-forced switches would change Gary's audits, high scores and settings. Back it up before and restore after every test session. The same applies to `godzilla_117.nv` once the NBC table has run.
- **Live script.** Running `-Convert` on a path in the live Tables folder rewrites the live `.vbs` (A1).
- **Open ports.** If the plugin settings go into `EDIT.ini`, which loads automatically beside the table, every normal launch of EDIT opens UDP and HTTP on a LAN with the firewall off. Keep them only in a separate test ini passed with `-TableIni`.
- **Naming clash.** `<Table> TEST.vpx` collides with spike-tables' existing "TEST … launchers" (flipper/jitter experiments, `add-table.md:110`). Use EDIT only.
- **Blocking dialogs.** A modal dialog from `-Convert`, `-Audit` or a script `MsgBox` would hang automation, and on the cabinet it would hang Gary's screen.

## D. The 5 most important corrections

1. **Use the NBC Godzilla Pro VPMU table as the reference.** The editor copies its `Spinner001` (37) and `Target007` (51) geometry and wiring. The builder retargets M1 to a title with no existing table, or frames Godzilla Pro as "rebuild, then diff against NBC".
2. **Avoid the sidecar trap.** Convert with no `.vbs` beside the source. Keep exactly one script source: either the sidecar (edit `EDIT.vbs` only) or the pack's `script.vbs` with no sidecar shipped. Never point `-Convert` at the live Tables folder.
3. **Back up and restore `godzilla_117h.nv`** (and `_117.nv`) around every automated or Inspector test. Apply the editor's fixes to the masonm 70th table too, or flag it to Gary.
4. **Ship a complete, documented copy set.** `.vpx/.vbs/.ini/.directb2s/.nix` named `… EDIT`, built locally and copied once, with a launcher `.bat` and TEST-GUIDE/inventory rows. Plugin ports go only in a separate `-TableIni` test ini, never `EDIT.ini`.
5. **Treat every VPX command-line run as possibly modal.** Use a timeout plus kill. Capture on SERVER only with a stub script. On the first approved cabinet run, check `RunMode`/`Port` pickup, hex Inspector ids and the 56-byte UDP packet. Replace the "37 count = turns" criterion with "more than once per pass".