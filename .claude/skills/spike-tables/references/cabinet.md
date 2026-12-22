# Cabinet plumbing (from SERVER)

| Thing | How |
|:--|:--|
| Cabinet | host `virtualpin` |
| Cabinet C: | `Z:\` (mapped C$). Use `Z:\…`, not `\\virtualpin\c$`. Batch files that run *on* the cabinet use `C:\…` |
| Tables (OneDrive) | `\\virtualpin\d$\OneDrive\machine backups\virtualpin\Emulation\Visual Pinball\Tables` (cabinet-local `D:\OneDrive\…\Tables`) |
| Processes | `New-CimSession -ComputerName virtualpin -SessionOption (New-CimSessionOption -Protocol Dcom)`, then `Get-CimInstance … Win32_Process` / `Invoke-CimMethod … Terminate` |
| Registry | `StdRegProv` over that CIM session. Gary's SID `S-1-5-21-3754048970-1767160554-668052474-1001` |
| Windows event log | `Win32_NTLogEvent` over CIM |
| Log | `Z:\Users\Owner\AppData\Roaming\VPinballX\10.9\vpinball.log`. Every run is appended; VPX erases the file when it passes 5 MB, even in the middle of a game (`src/utils/Logger.cpp:161`), or at start if `ResetLogOnPlay` is on (off by default on Windows) |
| Notes | `Z:\Visual Pinball\Spike2\setup-log.md` (append-only), `TEST-GUIDE.md`, launchers `Play … .bat`, `retired\` |
| Scratch on cabinet | `Z:\Dumps` = `C:\Dumps` (launch `.cmd` files, PresentMon CSVs in `pm\`, screenshots in `shots\`) |
| PresentMon | `Z:\Tools\PresentMon\PresentMon.exe` (Intel, signed; installed 2026-12-19) |

## Launching something on Gary's screen

A process started through CIM runs in session 0 and has no desktop (it sees a 1024x768 "WinDisc" screen). PAExec is not on
SERVER. What works: a one-shot scheduled task in Gary's interactive session, run, then deleted:
```
schtasks /create /s virtualpin /tn ClaudeX /tr "C:\Dumps\x.cmd" /sc once /st 23:59 /ru Owner /it /f
schtasks /run    /s virtualpin /tn ClaudeX
schtasks /delete /s virtualpin /tn ClaudeX /f
```
Put the real command in a `.cmd` file (quoting through `/tr` breaks paths with spaces). The scripts in `scripts/` do this.
Also used this way: reloading the Windows cursors (`SystemParametersInfo(SPI_SETCURSORS)`) after Popper hid the pointer.

## Rules

- **Never launch or close VPX while Gary is playing, or while another session is testing on the cabinet.** Check
  `Win32_Process` for `VPinballX*`, ask Gary (AskUserQuestion: "can I have the cabinet for ~N minutes, hands off?"), and
  message any linked session that might use the cabinet. Say when you're done.
- **Close VPX before copying an exe or editing the global ini.** Per-table files can change while VPX runs another table.
- **Edit `VPinballX.ini` only with VPX closed, and back it up first.** Never glob-delete around it (a `Remove-Item *.ini.*`
  once destroyed the live ini).
- **Never touch Gary's classic-table setup** (other tables, VPinMAME, Popper's database, his own updater) from this skill.
- OneDrive on the cabinet restarts at sign-in; it was stopped on 2026-12-19 for big copies.
- If `Z:` dropped after a cabinet reboot: `net use Z: \\virtualpin\c$ /persistent:yes`.
- If the backglass lands on the playfield screen, a driver/Windows update renumbered displays: check `ScreenRes.txt` line 5
  (`@3840`, position-based).
