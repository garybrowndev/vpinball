---
name: spike-tables
description: Guided maintainer for Gary's modern pinball tables on the VPM cabinet - Stern SPIKE 2 tables run through the VPMU plugin, Chicago Gaming remakes, and Stern SPIKE 1 tables through VPX's PinMAME plugin. It asks what happened or what he wants, then walks him through everything end to end - checking for updates, downloading Stern cards and tables, building ROM sets, patching tables with vpmu-patcher and maps, applying the script fixes (start line, tilt, action button, direct flip, Direct3D 12), backglass/B2S/ScreenRes setup, copying to the cabinet, attract-mode load checks, PresentMon jitter measurements, and taking him through cabinet tests one question at a time. Use it whenever Gary mentions VPMU, Spike 2, Spike 1, Stern cards or SD cards, ROM sets for modern Stern games, vpmu-patcher, shadow maps, Chicago Gaming remakes, a new version of a Stern table or its game code, adding Rush/TMNT/Godzilla/Jurassic Park style tables, "check for updates" on these tables, "run the test session", "add a new emulator", or the Spike2 launchers/TEST-GUIDE - even if he doesn't name the skill. Not for his classic tables or his own classic-table updater, and not for building or deploying VPX itself (that's sync-vpx / deploy-vpx).
---

# spike-tables — maintain the modern tables on the cabinet

Gary's cabinet plays modern Stern machines by running their real game code: SPIKE 2 through the **VPMU** plugin, the
Chicago Gaming remakes through VPMU too, and SPIKE 1 through **VPX's own PinMAME plugin**. Each table is a stack of
pieces (card → ROM set → emulator → patched table → script fixes → display → backglass → launcher) that can each change on
its own. This skill keeps that stack working: it finds out what happened, does everything that doesn't need Gary, and
takes him through what does.

Everything was worked out on 2026-12-18/20 by hitting real symptoms on the cabinet. The references hold the why; follow
them rather than re-deriving.

## Scope

- **In:** the tables in `references/inventory.md` and new ones of the same kinds; the shared files they use
  (`Tables\pinmame\roms`, `B2STableSettings.xml` entries for them, `ScreenRes.txt`, `Mapping.Lockbar`); the launchers, test
  guide and setup log in `Z:\Visual Pinball\Spike2\`.
- **Out:** Gary's classic tables and **his own updater for them**, VPinMAME COM, Popper's database (adding these tables to
  Popper is his open item; ask before touching it). Building or deploying VPX goes to `sync-vpx` / `deploy-vpx`.

## Start here: ask what happened

Open with AskUserQuestion. Gary answers in plain words ("Stern put out a new Godzilla card", "there's a new Rush table"),
so offer these as options and map free text onto them. Up to 4 options per question: ask the group first, then the item.

| Intent | What it means | Go to |
|:--|:--|:--|
| **Check for updates** | Compare everything installed with the latest | `references/check-updates.md` |
| **Game code updated** | New Stern card / CGC software for a game he has | `update-types.md` row 1 → `add-table.md` |
| **Table updated by its author** | New version of a table he has | row 2 → `add-table.md` |
| **Another build of a game I have** | Different author's table for the same game | row 3 → `add-table.md` |
| **Brand-new game** | A game he has no table for | row 4 → `add-table.md` |
| **VPMU / vpmu-patcher / map updated** | The emulator or the converter changed | rows 5-6 |
| **Backglass update** | New `.directb2s` | row 7 |
| **VPX / PinMAME / driver / B2S changed** | Something under the tables changed: retest | rows 8-11 |
| **Add a new emulator platform** | A game VPMU can't run (TMNT, a new Stern era) | `references/platforms.md` |
| **Run the test session** | Gary is at the cabinet and wants to test | `references/verification.md` §4 |
| **Fix something** | "X doesn't work on Y" | Symptom table below, then `script-fixes.md` |
| **Status / inventory / explain** | What's there, what's waiting, how it works | `inventory.md`, `architecture.md` |
| **Retire a table** | Remove a build | `add-table.md` §9 |

Before doing anything, read `references/inventory.md` and the tail of `Z:\Visual Pinball\Spike2\setup-log.md`: state may
have moved since the inventory was written (another session works on these tables too).

## How to run a job

1. **Plan in the task list.** Show the steps; mark which need Gary (downloads behind a login or EULA, the VPU DIF patcher,
   cabinet tests). Do everything else first so his time goes only to what needs him.
2. **Work on SERVER, then copy.** Download, build, patch and fix in `F:\Spike2\…` / `F:\Spike1\…`; copy to the cabinet only
   finished files, SHA-256 checked.
3. **Back up before every change** (`<file>.pre-<what>`), append `setup-log.md` with source, backup and undo, and keep
   `TEST-GUIDE.md` and `references/inventory.md` current. Nothing gets deleted: retire to `Spike2\retired\`.
4. **Verify in gates** (`references/verification.md`): file checks → attract-mode load check → (measurements if smoothness
   or latency is the question) → Gary's test. Report the receipt next to each claim (hash match, `scriptErrors=0`, his answer).
5. **Ask before using the cabinet.** Launching a table kills whatever VPX is running. Check for a running VPX, ask Gary for
   hands-off time, and tell other linked sessions. See `references/cabinet.md`.
6. **Long work runs under the harness** (`run_in_background`), never detached. Card downloads take hours.

## Things that need Gary (never work around them)

- Ticking Stern's EULA for a card download: only with his explicit OK, card by card.
- Signing in (vpforums, vpuniverse if signed out) and any browser permission prompt (MEGA). Never click Allow for him.
- The VP Universe DIF Patcher: GUI only, at the SERVER desktop.
- Anything on the cabinet's screen: tests, service menus, judging smoothness.
- Deploying a VPX build (that's `deploy-vpx`, with his OK).
Put each on the "Waiting on you" list in TEST-GUIDE and carry on with the rest.

## Symptom → cause (fast path for "fix something")

| Symptom | Cause | Fix |
|:--|:--|:--|
| "Script out of date / not supported soon" notice | old `LoadVPMALT "spike2.vbs"` start | Fix 1 / hand fix A |
| "Can't open VPMKeys.vbs" | table loads VPMKeys a second time | Fix 2 |
| Tilt bob does nothing | generated KeyDown ignores MechanicalTilt, or no `TiltSwitch` | Fix 3 / hand fix B |
| Action button does nothing | table maps it only to RightMagnaSave | Hand fix C (Lockbar → switch 100) |
| Flips feel late; log shows late flips "deferred, e.g. ROM solenoid" | emulated ROM's switch-to-coil delay | Fix 4, direct flip |
| No backglass, or backglass on the desktop | B2S started without `TableName`, or `B2SOn` already set | Hand fix A |
| Backglass on the playfield screen | displays renumbered (driver/Windows update) | `ScreenRes.txt` line 5 `@3840` |
| Backglass DMD covers the LCD | missing B2S entry | `HideB2SDMD=1` entry |
| No LCD / DMD window | Nixie off, ScoreView off, or `.nix` wrong (a `DMD` visual needs `Size`) | `.ini` block, `.nix` from `platforms.md` / `architecture.md` |
| Remake looks frozen, sound plays | first-boot service menu | one service-button press |
| Ball jitters while F11 says 144 | second VPX window on Direct3D 11 | `GfxBackend = Direct3D12` in the table's `.ini`; measure with `pm-audit.ps1` |
| "Variable is undefined: 'PuPlayer'" | mod dropped the Dim | Hand fix D |
| "Variable is undefined: 'K9'" (an object name) | table lacks objects the map needs | Retire the table |
| Patcher: "map does not fit: substring not found" | non-RGB lamp `rgb` order in the map | local `no-rwb` map copy |
| Mouse pointer gone after Popper | Popper hid the system cursor | reload cursors in Gary's session (`cabinet.md`) |

## Scripts (`scripts/`)

| Script | Does | Notes |
|:--|:--|:--|
| `spike2-pipeline.ps1` | Download Stern SPIKE 2 cards (resumable), build VPMU ROM sets, copy + SHA-256 to the cabinet | `-Builder` = VPMU's `rom-builder\Build-RomSet.ps1`; `-LocalOnly` skips the copy; max two lanes |
| `spike1-pipeline.ps1` | Download SPIKE 1 `.iso.zip` cards, build PinMAME sets | builder in `F:\Spike1\builder` |
| `Apply-Spike2Fixes.ps1` | Fixes 1-4 on a patcher script → sibling `.vbs` | **needs pwsh 7** (Latin-1); calls `apply-directflip.ps1` |
| `apply-directflip.ps1` | Direct flip only | idempotent, writes `.pre-directflip` |
| `dump_script.py` | Dump a `.vpx`'s embedded script | needs a vpmu-patcher source checkout; run Python with `-I` |
| `smoke-tables.ps1` | Attract-mode load check on the cabinet | kills VPX: ask first |
| `pm-audit.ps1` | One PresentMon A/B run with temporary `.ini` lines; restores the `.ini` | kills VPX: ask first |
| `pm-analyze.ps1` | Per-window summary of a PresentMon CSV | read-only |
| `shot-variant.ps1` + `shot.ps1` | Screenshot A/B of a setting | kills VPX: ask first |

All take parameters with today's paths as defaults (cabinet `virtualpin`, Tables on `\\virtualpin\d$\OneDrive\…`, `Z:\Dumps`).
Not in the repo: vpmu-patcher (download from its GitHub releases; a working copy is kept at `F:\Spike2\tools\vpmu-patcher\`), VPMU's rom-builder (in its release zip and on the cabinet
at `Z:\Visual Pinball\VPMU\rom-builder`), `Build-Spike1RomSet.ps1` (vpinball/pinmame `scripts/spike1/`, copy in
`F:\Spike1\builder`), PAD's `vpxshadow.py` (copy in `F:\Spike2\maps`; the current tables were converted with vpmu-patcher, not with it).

## References

| File | Read when |
|:--|:--|
| `references/architecture.md` | Explaining how it works; folder layout; who writes maps and why they break |
| `references/update-types.md` | Something changed: the 12 kinds of change and what each needs redone |
| `references/add-table.md` | Adding, updating or retiring a table: the full recipe and decision rules |
| `references/script-fixes.md` | Any script, `.ini` or backglass fix, with the symptom each cures |
| `references/downloads.md` | Getting cards, tables, backglasses, `.dif` patches |
| `references/verification.md` | Load checks, flip latency, PresentMon, the cabinet test checklist |
| `references/cabinet.md` | Reaching the cabinet from SERVER; launching on Gary's screen; cabinet rules |
| `references/check-updates.md` | The update check: where each version lives, which checks need the browser |
| `references/platforms.md` | A game VPMU can't run: SPIKE 1 (done), UnSpike / spike2-vpx (TMNT), SPIKE 3 (why we don't build on it), what has no PC route |
| `references/inventory.md` | What's on the cabinet, how each was made, what's tested, what's waiting |

Background research (copied from the git-ignored `_research/` on 2026-12-20, so it lives in the repo):
`references/research/missed-tables-analysis.md` (routes, have-vs-latest, Rush/TMNT),
`references/research/settings-audit/` (every VPX setting vs the cabinet, measured results),
`references/research/analysis-session-handoff.md` (the tables session's tools and decisions).

## Related skills

- `deploy-vpx`: ships a green VPX build to the cabinet (`_BH` exes). After a deploy, load-check these tables.
- `sync-vpx` / `status-vpx`: upstream VPX changes (update-type row 8).
- `debug-vpx`: a table crashes VPX or needs a debugger.
- `vpuniverse-downloader`: the browser download worker pattern used for tables and backglasses.
