# Testing an edit

Today's proven route is: offline round-trip checks (SKILL.md steps 4 and 9), the attract-mode load check, then Gary plays
and `Read-VpmuSwitches.ps1` reads what the game saw. Everything below is the planned automation from
`vpx-table-author/planning/research-control.md`, **not yet run on the cabinet**. Each item needs Gary's OK for its first run.

## Results without automation

- VPMU logs `Spike 2: switch closures: <sw>x<count> ...` and `solenoid pulses: ...` every few seconds
  (`[VPMU:PinMAME::OnLogMessage]` lines in `Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log`).
- `Debug.Print` in the table script lands in the same log as `Script.Print '...'` (on by default; skipped for locked tables).
- On 2026-12-20, after Gary's 4-minute game and a CIM `Terminate`, the log held only its last ~70 s: the table-load lines
  were gone. Read it straight after the run, and consider asking Gary to quit the table (ESC, Q) instead of killing VPX
  next time to see whether that keeps the whole log.
- A closure stands at least ~34 ms, so a spinner counts at most ~25 turns a second: judge it by "more than one per pass".

## Planned automation (unverified)

| Tool | State on the cabinet | Use | Open questions |
|:--|:--|:--|:--|
| RemoteControl plugin, `RunMode=2` (Player), UDP | deployed, disabled | press buttons: AddCredit 11, Start 13, LaunchBall 6, flippers 0/1 | 56-byte packet layout computed, not measured; keepalive ≤500 ms; sequence must increase |
| Inspector plugin, HTTP (default port 2113) | deployed, disabled | `POST /api/state?id=EEEE.RRRR.MMMM&value=1` closes a switch without a ball; `/api/states` reads lamps/coils | ids are **hex** (switch 37 = `0025`); whether mapping id = switch number, and whether VPMU lists Spike 2 switches, unverified |
| Test `.vbs` harness | — | a timer reads `C:\Dumps\harness\cmd.txt`: `place x y vx vy` moves the ball already in play (never create one: the Stern code counts the trough) | FileSystemObject in the table script unverified |

Rules for any automated run:
- Plugin settings only in a separate test ini passed with `-TableIni <file>`, never in `<Table> EDIT.ini` (firewall off).
  Whether the plugins' own keys are read through `-TableIni` is unverified; check `RunMode`/`Port` pickup in the log first.
- Back up `Tables\pinmame\nvram\<rom>.nv` first and restore it after: forced switches change audits and settings.
- Close VPX after each run (CIM `Terminate`), and say so to Gary and the linked sessions.
- Offline captures on SERVER (`-CaptureAttract`) need a stub script: a VPMU table's `CreateObject("VPMU.Controller")`
  failure ends in a script `MsgBox`, which blocks.
