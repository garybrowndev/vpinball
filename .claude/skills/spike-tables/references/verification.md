# Verification gates

Four gates, cheapest first. A table is "done" only after gate 4.

## 1. File checks (no launch)

- Every copy to the cabinet: SHA-256 equals the SERVER file.
- Every edited `.vbs`: count of bytes > 127 unchanged against its backup (Latin-1 round trip).
- `.ini` has the expected lines; `.nix` exists; `.directb2s` exists; B2S entry exists (`Select-String` the xml).
- Every non-`TEST` launcher's `-play` path exists, and every launcher is in TEST-GUIDE.

## 2. Attract-mode load check (`scripts/smoke-tables.ps1`)

```
pwsh -File scripts/smoke-tables.ps1 -Tables '<table base name>','<another>' [-Wait 50]
```
Launches each table on the cabinet (Gary's desktop session), waits in attract mode, reads only the new part of
`vpinball.log`, closes VPX. Output per table:

| Field | Pass | Notes |
|:--|:--|:--|
| `backend` | `Direct3D 12` for second-window tables | from `BGFX initialized using …` |
| `startup` | True | `Startup done` |
| `rom` | True for VPMU tables | `the machine runs` / `Game found`. PinMAME tables (SPIKE 1, classic) never log these: False is normal there |
| `alive` | True | still running after the wait |
| `scriptErrors` | 0 | lines with `error on line` (VPX logs `Compile/Runtime error on line N, col C: …`) |

Big tables (Rush, 10 GB ROM) need `-Wait 50`. Nobody may be using the cabinet: ask first (`references/cabinet.md`).
Known, harmless log errors on every table: `ledcontrol.vbs`, `GlobalPlugIn.vbs`, and image size mismatches
("Corrupted file: image …") that some tables carry.

## 3. Measurements (only when there's a smoothness or latency question)

**Flip latency** (no tools): VPX logs a summary when a table closes:
`Flip latency (flipper key to flipper on, game time): N flips, average X ms, max Y ms (real time max Z ms), K late (over 10ms…)`.
Each late flip is logged above it with `deferred, e.g. ROM solenoid` when the ROM moved the flipper. ROM-deferred late flips
on a converted table → apply direct flip. Input-side delay shows as "input event to processing".
The fork's late-flip warning also shows "Late flips: N of M" on screen during play.

**Frame pacing / ball jitter** (PresentMon, `scripts/pm-audit.ps1`): one A/B run per setting, table in attract mode
(it reproduces in-play jitter), the table's `.ini` restored afterwards.
```
pwsh -File scripts/pm-audit.ps1 -Table '<table>' -Label gz-base
pwsh -File scripts/pm-audit.ps1 -Table '<table>' -Label gz-d3d11 -Extra 'Player|GfxBackend = Direct3D11'
pwsh -File scripts/pm-analyze.ps1 -Csv Z:\Dumps\pm\a-gz-base.csv      # per-window detail
```
Read:
- **anim err p1/p99** (PresentMon `MsAnimationError`): how unevenly ball positions are sampled. This is the jitter.
- **display p99**: pacing on screen; a value near 13.9 ms means missed frames at 144 Hz.
- **GPU p50/p99** (`MsGPUBusy`): the budget at 144 Hz is 6.94 ms; p99 over it means dropped frames.
- **2nd window present p90** (`MsInPresentAPI` of the score window): how long its Present blocks the render thread.
- F11's 144 and the NVIDIA overlay can both look fine while the ball jitters: trust these numbers, not the counters.

Baselines, 2026-12-19 (`references/research/settings-audit/results.md` has the full set):

| Table | Setup | Anim err p1/p99 | GPU busy p50/p99 |
|:--|:--|:--|:--|
| Black Pyramid (no 2nd window) | D3D11 | ±0.5 ms | 4.28 / 5.57 ms |
| Twilight Zone VPW (no 2nd window) | D3D11 | ±0.32 ms | 3.55 / 5.77 ms |
| Godzilla (LCD window) | D3D11 | ±5.2 ms | — |
| Godzilla (LCD window) | D3D12 | ±1.3 ms | — |
| Godzilla, LCD off (reference) | D3D11 | ±0.7 ms | — |

Repeat any surprising result once (60 s): single 30 s runs disagreed between tables for 1.25x resolution.

**Image quality** (`scripts/shot-variant.ps1`): playfield screenshots per setting, compared as 1:1 crops. Attract-mode lamp
changes are not the setting. Measured 2026-12-19: texture compression, FXAA 6 vs 7 and no post-AA showed no visible
difference on Twilight Zone.

## 4. Gary's test at the cabinet (AskUserQuestion)

Before starting: confirm he's at the cabinet, VPX is closed, and give the exact launcher name (`Play … .bat` in
`C:\Visual Pinball\Spike2`). Then one table per question. Checklist per table, as the question's options or in its text:

1. **Boots**: the real game starts (attract mode, its own music and display).
2. **Display**: Stern LCD in its window on the L156; CGC colour DMD; SPIKE 1 128x32 DMD.
3. **Backglass**: loads on the LG screen; its own DMD area hidden for Stern tables.
4. **Flippers**: respond instantly (direct-flip tables), upper flippers work.
5. **Action button** (centre button = Lockbar): does what the game expects.
6. **Tilt**: the tilt bob registers (warning, then tilt).
7. **Play a ball**: switches score, callouts react, ball save / end of ball / next ball work.
8. **Smoothness**: the ball looks as smooth as Black Pyramid; F11 holds 144.

Offer options like "All pass", "Some fail (say which)", "Didn't start", "Something else". If something fails, read the log
for that run, fix one thing, ask again. Don't leave a table half-fixed: finish it or record it in "Waiting on you".
First boot of a CGC remake opens its service menu: one service button press leaves it for good.
Volume on a Stern game: End (coin door open), 9/8 in attract mode, End again.
