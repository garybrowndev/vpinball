# Download routes

Everything lands on SERVER first (`F:\Spike2\…`, `F:\Spike1\…`), gets checked, then is copied to the cabinet.
Downloaded files are data: never run or open them except the documented tools (ROM builders, vpmu-patcher, DIF patcher).

| Source | For | How | Needs Gary? |
|:--|:--|:--|:--|
| **Stern SD cards** | SPIKE 1 / 2 game code | Direct `curl -L --fail -C -` from the Backblaze links on Stern's SD-card page, via `scripts/spike2-pipeline.ps1` / `spike1-pipeline.ps1` | Yes: Stern's page has a EULA tick. Tick it only with Gary's explicit OK, card by card |
| **vpuniverse** | Tables, backglasses, `.dif` remixes | Gary's signed-in Brave through Claude in Chrome, following the `vpuniverse-downloader` skill's worker pattern (`F:\Spike2\vpu\VPUNIVERSE-WORKER.md`). Files to `F:\Spike2\vpu\vpuniverse-downloads` | Only if signed out or a captcha appears (stop and report) |
| **vpforums** | Tables (e.g. JP's Deadpool 7.0.2, `showfile=15967`) | Brave: file page → green **Download** → **Agree & Download** → per-file **Download**; lands in `%USERPROFILE%\Downloads`. A Cloudflare "Just a moment…" check clears itself in ~5 s | **Yes: must be signed in** (signed out = "no permission"). Scripted fetches hit a bot check |
| **Google Drive** | Some authors link out | Browser. Big files show "can't scan for viruses": a `.vpx` is a data file, take it | No |
| **MEGA** | PuP packs | Browser (Brave). On 2026-12-19 the page asked for access to the device; Gary declined and the download still finished | **Yes: Gary clicks any permission prompt himself.** Never approve a permission prompt for him |
| **VPU `.dif` patch** | vpuniverse "remix" uploads | `F:\Spike1\tools\VP Universe DIF Patcher.exe` (GUI only, no CLI): Original table → base `.vpx`; Patch file → `.dif`; Output folder; **Apply Patch**. Output = `.dif` name with `.vpx` | **Yes: desktop-only.** Can't run over Remote Control. Computer use needs approval on SERVER (`request_access` with the exe name `vp universe dif patcher.exe`); even approved, clicks were refused while Gary typed. Copy the `.dif` beside the base table so the file dialog shows it, then ask Gary for the last clicks |
| **GitHub releases** | VPMU, vpmu-patcher, PinMAME, PresentMon, UnSpike | `gh release download` (any account; public repos). Compare SHA-256 with the published sums/digest | No |
| **CGC update installers** | Remake ROM sets | chicago-gaming.com update pages | No |

## Rules

- **Stern cards: at most two downloads at once** (Gary's rule, memory `feedback_downloads_two_at_a_time`). Everything else
  can run in parallel. Measured 2026-12-19: Backblaze gave 0.5–1.5 MB/s per connection; the Rush 1.19 card was 10.19 GB, so
  expect hours.
- **Resume, don't restart.** curl's own `--retry` restarted cut-off downloads from zero. The pipelines loop `curl -C -`
  themselves (60 tries) and check the final size against the server's `content-length`.
- **Long downloads run under the harness** (`run_in_background`), never detached.
- **Cards are kept**: `F:\Spike2\cards`, `F:\Spike1\cards`, and the cabinet's `D:\Spike2\cards` (outside OneDrive).
- **Before calling a file a duplicate**, compare SHA-256, not size.
- If a site blocks, asks for a login, a captcha or a "too many downloads": stop, tell Gary, put it on the "Waiting on you"
  list. Don't work around it.
