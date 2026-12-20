# Remote control and automated testing of VPX on the cabinet: options and a recommended harness

The best route needs no new code. Two plugins are already deployed and disabled on the cabinet: RemoteControl and Inspector. If a test run turns them on, SERVER can press buttons over UDP and read or close switches over HTTP. A ball can be placed by a test-only script beside a copy of the table. Results come from VPMU's switch and coil summaries in `vpinball.log` plus the script's own log lines.

Everything here was read-only: nothing was launched or written. The cabinet's Windows Firewall is off on all three profiles (`MSFT_NetFirewallProfile` Enabled=0), so ports on the cabinet are reachable from SERVER. That also means anything I turn on is open to the whole LAN with no password. No VPX or Popper process was running when I checked.

## 1. Sending key presses

### A. RemoteControl plugin in "Player" mode (recommended, works today)
- **What's deployed:** `Z:\Visual Pinball\plugins\remote-control\plugin-remote-control64.dll` (12/18). `vpinball.log` shows "Plugin RemoteControl was found but is disabled".
- **How it works:** in Player mode (`RunMode=2`) it listens on a UDP port (`plugins/remote-control/RemoteControl.cpp:397-457`). Each packet it accepts is applied through `vpxApi->SetInputState` on the next physics update (`:332-342`).
  - Any UDP sender can drive it, for example a PowerShell `UdpClient` on SERVER. A second VPX is not needed.
  - The plugin replies with a 1-byte ack.
- **Packet layout** (`StateMsg`, `RemoteControl.cpp:239-244` and `plugins/plugins/VPXPlugin.h:250-261`). These offsets are worked out from the header for MSVC x64, not measured; check with one packet first.

  | Offset | Field | Type |
  |:--|:--|:--|
  | 0 | version = 1 | u16 |
  | 4 | sequence | u32 |
  | 8 | actionMask | u64 |
  | 16 | actionState | u64 |
  | 24 | stateMask | u16 |
  | 28 | plungerPosition | f32 |
  | 32 | plungerVelocity | f32 |
  | 36–48 | nudge accel X/Y, nudge displacement X/Y | 4 × f32 |

  Total size is 56 bytes, and the plugin drops any packet that isn't exactly `sizeof(StateMsg)`.
- **Action bit numbers** (`VPXPlugin.h:214-241`): LeftFlipper 0, RightFlipper 1, StagedL 2, StagedR 3, LeftMagna 4, RightMagna 5, LaunchBall 6, nudges 7-9, Tilt 10, AddCredit 11, AddCredit2 12, StartGame 13, Lockbar 14, PerfOverlay 16, OpenInGameUI 17, ExitGame 18.
  - Bits 15 and 19 aren't mapped (`src/core/VPXPluginAPIImpl.cpp:560-584`).
  - Put only mapped bits in `actionMask`, or each unmapped bit logs an error (`:184`).
- **Plunger:** `stateMask` bits 0-1 override the plunger (0 = rest, 1 = fully pulled). Bit 2 overrides nudge (`VPXPlugin.h:281-286`).
- **Rules the sender must follow:**
  - Sequence numbers must keep increasing; repeats and older ones are dropped (`:425`). A time-based sequence survives a sender restart.
  - Send a keepalive at least every 500 ms while holding a button. After 5 silent receive windows in a row (about 2.5 s), the plugin releases everything (`:282-294`, `:445`). That's a safe failure.
  - Only the newest packet is applied per physics update, so hold each press for at least about 30 ms.
- **Physical controls still work:** injected presses are OR'ed with the real buttons (`src/input/InputAction.cpp:306-307`).
- **It also drives the Ball History menu.** The menu reads the flipper and plunger actions through `IsPressed` (`src/ui/live/LiveUI.cpp:1144-1159`). The V (menu) and R (recall) keys are not plugin actions (`src/input/InputManager.cpp:1179-1194`), so they can't be sent this way.

### B. SendInput from a scheduled task (fallback only)
- **Why it can work:** VPX reads the keyboard through SDL window messages; raw keyboard input is commented out (`src/core/player.cpp:156`). Key events only count when they target the playfield window (`player.cpp:1625`).
- **What it needs:** the playfield window in front, an unlocked desktop, and one `schtasks` create/run/delete per burst, which adds about 1 s or more.
- **Use it only for** V/R or the menu keys. Don't use it for timed flips.
- **Not tested:** that synthetic key presses actually reach VPX on the cabinet (UNVERIFIED).

### C. AutoStart
The table setting `Player.Autostart` presses Start by itself after a delay (`InputManager.cpp:552-554`, `:1806-1850`). It only works while no ball has ever existed on the table.

## 2. Reading and closing switches: the Inspector plugin (deployed, disabled)

- **What's deployed:** `Z:\Visual Pinball\plugins\inspector\` (dll plus assets). It's an HTTP server on `0.0.0.0`, default port 2113 (setting `port`, `InspectorPlugin.cpp:41`).
- **Endpoints** (`plugins/inspector/WebServer.cpp:107-122`):
  - `GET /api/tree` lists every state source.
  - `GET /api/states` returns the live values of every state.
  - `GET|POST /api/state?id=EEEE.RRRR.MMMM&value=1|0` sets a writable switch (`:213-276`). The id parts are endpoint, group and mapping, in hex (`InspectorPlugin.cpp:135`).
  - `/ws/display?id=<mapping>` streams DMD/LCD frames as RGB24 with a 12-byte header (`:164-189`). That's a way to see the Stern LCD without a screen grab.
- **What VPMU publishes:** VPMU's libpinmame registers groups by number: Switches = 5 (Playfield and Cabinet, writable), solenoids 1/8, lamps 3/10, GI 2/9, DIP 6, and "Game States" from memory maps = 7. Source: `src/libpinmame/libpinmame.cpp` in VPMUnleashed/vpmu, the `addDevice(PMPI_GROUP_SWITCH … SetSwitchState…)` call, read with `gh api`; group numbers from `third-party/include/pinmame/PinMAMEPlugin.h:76-86`.
  - Spike 2 goes through the same core switch matrix (`core_setSw`, per VPMU's `src/spike2/README.md`).
  - **Not seen live yet:** that a running Spike 2 table actually lists its switches in `/api/states` (UNVERIFIED).
- **Caveats:**
  - `SetSwitchState` runs on the web thread, not the main thread. That's upstream's design and could race.
  - Hold a closed switch at least about 50 ms. VPMU's README says some Spike 2 inputs need a 34 ms closure before the game sees it.

## 3. Placing a ball with a position and velocity

### A. Table script (recommended)
- VPX's ball object has writable `X`, `Y`, `Z`, `VelX`, `VelY`, `VelZ` (`src/core/vpinball.idl:2305-2318`). The table has `GetBalls` (`:756`), and kickers have `CreateBall` / `CreateSizedBall` (`:1510-1512`).
- **Where the script lives:** a `.vbs` beside a test copy of the table. VPX runs it instead of the embedded script, the same mechanism the fork's script fixes use ("Loading script: …VPMU.vbs" in the log).
- **What the test script adds:** the fix script plus a harness block, either:
  - a timer that reads `C:\Dumps\harness\cmd.txt` through FileSystemObject and runs commands like `place x y vx vy`, `sw n 1`; or
  - VBScript `Execute` of a command line.
- **Rule for VPMU games:** move the ball already in play (`GetBalls`) rather than creating one. The real Stern code counts balls through the trough switches. This is my inference, not tested.

### B. Ball History trainer
- The trainer settings (`ballhistory.cpp:1356-1600`) hold a ball start position and velocity, angle and velocity sweeps, pass/fail positions and corridors.
- The settings file is `<exe folder>\BallHistory\` plus a name made from the MD5 of the `.vpx` (`ballhistory.cpp:1279`, `:1342`).
- **Downsides for automation:**
  - Starting a run needs V, then menu navigation (flippers can be sent through RemoteControl, V can't).
  - Results only appear on screen; I found no file output (no `ofstream`/`fopen` in `ballhistory.cpp`).
  - It's good for Gary-visible demos and a poor source of automated results unless a fork patch adds a results line to the log.

## 4. Reading results
1. **VPMU summary lines in `vpinball.log`.** Lines like `[VPMU:PinMAME::OnLogMessage] Spike 2: switch closures: 15x7 16x6 …` (switch × count), `solenoid pulses: …`, and "N frames run" appear every few seconds (seen in the current log). This is the cheapest proof that a shot's switch fired. The same README notes that magnet-board switches 84-86 show only in these lines.
2. **Inspector `/api/states`:** live switch, coil, lamp and game-state values, polled from SERVER.
3. **`Debug.Print` in the script** goes to `vpinball.log` as `Script.Print '…'` (`src/core/ScriptInterpreter.cpp:717-745`).
   - It needs `Global.EnableLog` and `LogScriptOutput`, both default true and blank in the cabinet ini (so they're on).
   - It's skipped for locked tables. Use it for ball position traces and events.
4. **Existing:** CopyFromScreen shots (`shot.ps1`), the flip-latency summary when a table closes, and smoke-test log parsing (`smoke-tables.ps1`).

## 5. Recommended harness design

- **Isolation:**
  - Work on a copy, `<Table> TEST.vpx` plus a sibling `.vbs`, with a test-only ini passed by `-TableIni <file>` (`src/core/AppCommands.cpp:744-746`). That ini is a copy of the table's ini plus:
    ```
    [Plugin.RemoteControl]
    Enable = 1
    RunMode = 2
    Port = 8888
    [Plugin.Inspector]
    Enable = 1
    port = 2113
    ```
  - Gary's normal tables never open these ports; this matters because the firewall is off.
- **Lifecycle:** check `Win32_Process` and ask Gary for the cabinet (the rules in `cabinet.md`), launch with the existing `schtasks /it` `.cmd`, poll `GET http://virtualpin:2113/info` until it's up, then run the test steps, then close VPX through CIM Terminate.
- **One step** (all from SERVER, nothing long-running on the cabinet):
  1. Credit and Start: UDP bits 11 and 13 as a 100 ms pulse, then LaunchBall bit 6 or the plunger override.
  2. Wait for the ball in play: a script trace or a trough switch in `/api/states`.
  3. Write `place x y vx vy` to the command file; the script moves the ball.
  4. Optionally flip (UDP bit 0/1 with a hold time).
  5. Note the log offset, wait N seconds, then compare: the new `switch closures` / `solenoid pulses` lines, Inspector state differences, `Script.Print` traces, and one screenshot.
- **Rule checks without physics:** close the switch directly with `POST /api/state?id=…0005.<sw>&value=1`, hold 50 ms, release. Then check the coils, lamps or game state. This tests "does the game score the new spinner" separately from "does the ball reach it".
- **Later fork plugin** (small, built from RemoteControl plus Inspector's mongoose server):
  - `POST /script` runs VBScript through `vpxApi->RunScript` (`VPXPlugin.h:314`; `VPXPluginAPIImpl.cpp:345-359`, which must be called on the main thread, so queue it with `msgApi->RunOnMainThread`).
  - `POST /input` and `GET /balls` return positions straight away.
  - This removes the command-file polling and the custom `.vbs` block, and could add a "BallHistoryMenu" action so V works too.
- **Without VPX:** VPMU ships a standalone Spike 2 runner (`spike2boot`) with `--switch s:name:ms`, `--balls`, `--keeper` and `--outputs`, per VPMU's `src/spike2/README.md`. It runs the real game code alone, for checking rules. It is not built on SERVER (UNVERIFIED).

## Not verified yet (needs one approved cabinet run)
- The UDP packet offsets and size; the first packet will confirm them.
- That VPMU's switches show up in Inspector and can be written.
- That FileSystemObject works in the test `.vbs`.
- That SendInput reaches VPX.
- The `-CaptureAttract` output format (`AppCommands.cpp:752`), as a possible screenshot route from inside VPX.