# Settings audit: measured results (2026-12-19)

Method: PresentMon 2.6.1 on the cabinet, table in attract mode, one setting changed in the table's own .ini, everything else as the
cabinet's global ini. Playfield swapchain only. Budget at 144 Hz: 6.94 ms per frame.
"Anim err" = PresentMon MsAnimationError, 1st/99th percentile: how far each frame's ball-position sampling time is from an even cadence.
Raw CSVs: cabinet `C:\Dumps\pm\` (a-*, r-*, v-*, t*). Catalog of all settings: `catalog.md`.

## Graphics backend (D3D11 = cabinet default)

| Table | Backend | Run | Anim err p1/p99 | GPU busy p50/p99 |
|:--|:--|:--|:--|:--|
| Black Pyramid | D3D11 | 30 s / 60 s | ±0.5 / ±0.5 ms | 4.28 / 5.57 ms |
| Black Pyramid | D3D12 | 30 s / 60 s | ±1.8 / ±1.85 ms | 4.68 / 6.10 ms |
| Twilight Zone VPW | D3D11 | 30 s / 60 s | ±0.34 / ±0.32 ms | 3.55 / 5.77 ms |
| Twilight Zone VPW | D3D12 | 30 s / 60 s | ±1.7 / ±1.35 ms | 3.74 / 6.14 ms |
| Godzilla (LCD window) | D3D11 | 30 s | ±5.2 ms | — |
| Godzilla (LCD window) | D3D12 | 30 s | ±1.3 ms | — |
| Godzilla (LCD window) | Vulkan | 30 s | ±2.7 ms (Composed: Copy) | — |

Verdict: D3D11 for tables without a second VPX window; D3D12 for tables with one (Spike 2 LCD, ScoreView DMD).
Cause on D3D11: the second window's Present blocks the render thread ~6 ms (p90) on frames where it is drawn. Not fixed by
MaxPrerenderedFrames 2, windowed/composed LCD, or upstream 678840270.

## Anti-aliasing / resolution (no headroom)

| Table | Setting | GPU busy p50/p99 | Result |
|:--|:--|:--|:--|
| Black Pyramid | AAFactor 1.25 | 5.98 / 7.52 ms | missed frames (display p99 13.86 ms) |
| Black Pyramid | MSAA 4x | 5.35 / 6.68 ms | at the edge |
| Twilight Zone VPW | MSAA 4x | 6.49 / 9.40 ms | 120 fps |
| Twilight Zone VPW | D3D12 + MSAA 4x | 6.73 / 10.30 ms | 102 fps |

Verdict: keep AAFactor 1.0, MSAA off.

## Frame Pacing (SyncMode 3 vs 1)

| Table | SyncMode | Anim err (60 s) | Display p99 / max |
|:--|:--|:--|:--|
| Black Pyramid | 1 | ±0.5 ms | 7.03 / 13.92 ms |
| Black Pyramid | 3 | ±0.47 ms | 7.03 / 7.20 ms |
| Twilight Zone VPW | 1 | ±0.32 ms | 7.02 / 7.27 ms |
| Twilight Zone VPW | 3 | ±0.55 ms | 7.05 / 13.87 ms |

Verdict: no measurable difference in attract mode. Its point is lower input latency, which this method cannot measure.
Gary saw stutter with it before (memory `project_syncmode_framepacing_stutter`); attract mode may not reproduce that. Not changed.

## Not yet measured
Image-quality settings needing screenshot comparison: CompressTextures off, FXAA 6 vs 7, ForceMotionBlurOff, Windows HDR.
