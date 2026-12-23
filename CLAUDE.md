# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Hard rule: what never goes into this repository

This repository is public, and a push can't be taken back: old commits stay readable. It is for the simulator and the
Ball History feature, nothing else. By the owner's order (2026-12-22) the following never goes in here. Not in a file, a
commit message, a branch name, a pull request or a release text, not "for now", and not on a side branch.

1. **Material for commercial pinball tables**: table files, ROMs, game code, artwork, photos, sounds, manuals, and tools,
   specs, notes or skills made for building, converting or running particular commercial tables. Naming a table as the
   test case for a change to the simulator is fine.
2. **Other people's work without a licence that allows it**: scripts, code from articles, pictures, sounds. Code from
   elsewhere needs its licence and its source next to it.
3. **Private details**: network addresses, computer names, shares, how to reach a machine, user names in paths, accounts,
   mail addresses, serial numbers, employers, security settings, where private files lie.

A branch that holds any of this is never pushed to `origin`, never gets a pull request here, and is never merged or
cherry-picked into `master`, `integration` or `development`. A new folder under `.claude/skills/` needs the owner's yes
first. The same goes for everything else that ends up in public: pull requests and issues at the original project, gists,
release files. Not sure whether something is allowed? Don't push it. Ask the owner.

**The automatic check** is `.github/scripts/public_guard.py`:
- A pre-push hook refuses the push. Install it once per clone (it covers all its worktrees), and again after the script changes:
  `python .github/scripts/public_guard.py install`
- After a refusal, don't delete the file in a new commit: the old commit would still be published. Start a new branch from
  `origin/integration` and bring over only what belongs here.
- `python .github/scripts/public_guard.py text <file>` checks the text of a pull request, a release or an issue. Do that
  before you send one.
- `.github/workflows/public-guard.yml` looks again on GitHub: at every push to a branch that contains it, at pull requests
  and releases, and once a day at all branches and tags. That is too late to stop anything, so treat a red run as an
  emergency.

Never use `--no-verify`, and never loosen a rule to get a push through: ask the owner. The check knows patterns, not
meaning. The rule decides, also where the check is silent.

## Project Overview

This is a fork of [Visual Pinball](https://github.com/vpinball/vpinball) (VPinballX) that adds the **Ball History** feature — a system for recording, replaying, and training with ball state history during gameplay. The fork is maintained at `garybrowndev/vpinball`. Only Windows x64 with DirectX is tested for Ball History development.

## Build Instructions (Windows / Visual Studio)

### Primary build: CMake + prebuilt deps (matches upstream CI)

Upstream builds Windows via **CMake** (`cmake -G "Visual Studio …" && cmake --build`). The old hand-maintained VS-solution path (`create_vs_solution.bat`) **broke after upstream's "import cleanup"** restructured `main.h` — see the deprecation note below. Use CMake going forward. VS**2022** is fine for the main build (only `external.sh` wants VS2026).

1. **Get matching prebuilt third-party deps — do NOT run `external.sh`.** Download the `dev-third-party-windows-x64` **Release** artifact from a CI run that matches your code. (There is no Debug variant: neither the fork's nor upstream's CI publishes one, and the CMake **Debug config does not link** against the Release libs — `bimg64.lib` is `MT_StaticRelease`, giving 42 × `LNK2038`. Build Release; it emits a full PDB, see "Debug vs Release PDBs" below.) **Best source: our own fork's run for the current commit** — it builds against the exact merged dep SHAs (after a Ball-History+upstream merge the upstream artifacts won't match). The artifact extracts to `build-libs/ include/ runtime-libs/ tools/ gamedefs/ memmaps/`; merge all six into `third-party/`. `tools/` holds `shaderc.exe` and the DX compiler DLLs: CMake now compiles BGFX shaders at build time, and configure fails with "shaderc not found under third-party/tools/" without it (seen 2026-12-18). `gamedefs/` and `memmaps/` are PinMAME machine data: `make/CMakeLists_plugin_PinMAME.txt` copies them into `plugins/pinmame/` only if they exist **at configure time**, so a missing one is silently left out of the plugin:
   ```powershell
   # gh must be on the personal account for fork access:  gh auth switch --user garybrowndev
   $RUN = <fork 'vpinball' workflow run id for the current commit>   # e.g. the development-branch run
   gh run download $RUN --repo garybrowndev/vpinball -n "VPinballX-<VER>-<sha>-dev-third-party-windows-x64-Release.zip" --dir $env:TEMP\vpx-deps
   robocopy "$env:TEMP\vpx-deps\build-libs"   third-party\build-libs   /E
   robocopy "$env:TEMP\vpx-deps\include"      third-party\include      /E
   robocopy "$env:TEMP\vpx-deps\runtime-libs" third-party\runtime-libs /E
   robocopy "$env:TEMP\vpx-deps\tools"        third-party\tools        /E   # shaderc for the BGFX shader build
   robocopy "$env:TEMP\vpx-deps\gamedefs"     third-party\gamedefs     /E   # PinMAME machine data (optional, shipped if present)
   robocopy "$env:TEMP\vpx-deps\memmaps"      third-party\memmaps      /E
   git checkout -- third-party/   # revert tracked-file changes; gitignored binaries keep the fresh versions
   ```
2. **Configure** (one-time per clean build dir; reconfigures automatically after that). Upstream now
   ships a **single tracked root `CMakeLists.txt`** selected by cache vars — there is **no template to
   copy** (the old `make/CMakeLists_<flavor>-<platform>-<arch>.txt` files were **removed upstream**; only
   the per-plugin `make/CMakeLists_plugin_*.txt` and `make/CMakeLists_sources.txt` remain):
   ```powershell
   cmake -G "Visual Studio 17 2022" -A x64 -B build -DRENDERER=BGFX -DPLATFORM=windows -DARCH=x64
   ```
   - `RENDERER` = `BGFX` (default) | `GL` | `DX9`. `PLATFORM`/`ARCH` auto-detect from the host, so on a
     Windows x64 box `cmake -G "Visual Studio 17 2022" -A x64 -B build` alone yields a BGFX build — but
     passing the vars explicitly is clearer and is **required** to select GL/DX9.
   - **On a machine with more than one VS 2022 install, pin the one that has ATL**:
     add `"-DCMAKE_GENERATOR_INSTANCE=C:/Program Files/Microsoft Visual Studio/2022/Community"`.
     On the build PC (2026-12-18) CMake picked VS 2022 Build Tools, which has no ATL, and the build died
     with `C1083: Cannot open include file: 'atlbase.h'`. The instance is fixed per build dir:
     delete `build/` to change it.
   - Switch renderer by configuring a **separate build dir** with a different `-DRENDERER` (e.g.
     `-B buildgl -DRENDERER=GL`) — no file copy, no repo-root mutation.
3. **Build** at full parallelism. Read the core count rather than hard-coding it:
   ```powershell
   $n = (Get-CimInstance Win32_Processor | Measure-Object NumberOfLogicalProcessors -Sum).Sum
   cmake --build build --config Release -- /m:$n /p:CL_MPCount=$n                       # full: vpx + all plugins
   cmake --build build --config Release --target vpinball -- /m:$n /p:CL_MPCount=$n      # just the exe (faster; skips plugin post-build DLL copies)
   ```
   On a machine you also use interactively (the old laptop), use 75% of `$n` instead: full parallelism pegged it and tripped `C1076` heap-limit errors.
   Output exe by renderer (CMake `RUNTIME_OUTPUT_NAME`): **BGFX → `build/Release/VPinballX_BGFX64.exe`**,
   GL → `VPinballX_GL64.exe`, DX9 → `VPinballX64.exe`; plugins land in `build/Release/plugins/`.

- **Deploy convention**: `build/Release/VPinballX_BGFX64.exe` → `VPinballX_BGFX64_BH.exe` in the cabinet's VPX folder (rename adds `_BH`). **Close VPX on the cabinet first** or the copy fails with "file in use".
- **After an upstream merge**: re-download fresh `dev-third-party` deps (versions bump); CMake reconfigures itself from the tracked root `CMakeLists.txt` — no template copy, no `create_vs_solution.bat`. If a plugin post-build fails on a missing DLL (e.g. `libserialport64-0.dll`), your deps are stale → refresh them.
- **Never run `platforms/windows-x64/external.sh`** unless rebuilding all 12 deps from source: it needs **VS2026 + MSYS2 (`/c/msys64` UCRT64) + nasm**. The prebuilt-deps download replaces it.

### Build tips (CMake)
- **Header changes rebuild automatically** — CMake/MSBuild tracks header dependencies, so the old VS-solution "delete all `.obj`" ritual isn't needed. For a fully clean build, delete the `build/` dir and re-run the configure step.
- **Build just the exe** (faster; also dodges plugin post-build DLL-copy failures when deps are slightly stale): `cmake --build build --config Release --target vpinball -- /m:$n /p:CL_MPCount=$n`. The cabinet keeps its existing plugins.
- **Parallelism**: `/m:$n` sets project-level and `/p:CL_MPCount=$n` file-level parallelism (`$n` from step 3). If a build hits `C1076` (compiler heap limit), drop one step and retry.
- **GL/DX9 instead of BGFX**: configure a separate build dir with `-DRENDERER=GL` (or `DX9`), e.g. `cmake -G "Visual Studio 17 2022" -A x64 -B buildgl -DRENDERER=GL -DPLATFORM=windows -DARCH=x64`. Caveat: VS2022 builds **BGFX** cleanly, but **GL/DX9 may fail locally with DXGI header errors** — CI (VS2026 generator) builds them fine, so pull the GL/DX exes from a green CI run rather than fighting the local toolchain.
- **Fork vs upstream deps**: on pure `master` the `dev-third-party` zips from `vpinball/vpinball` match; on `integration`/`development` (Ball History + upstream merged) only **our fork's** run for that commit has matching dep SHAs — pull from `garybrowndev/vpinball` (CMake build, step 1).
- **gh account**: writes/artifact pulls on the fork need the personal account active — `gh auth switch --user garybrowndev`.

> _Legacy (deprecated VS-solution path only — see note below): `create_vs_solution.bat` regen after merges, `MSBuild …VisualPinball.sln -t:vpx -p:Configuration=Release_BGFX`, `-p:BuildProjectReferences=false`. These no longer build merged trees._

### ⚠️ Deprecated: VS-solution "Quick Build" (`create_vs_solution.bat`) — broken after upstream import-cleanup

The old flow (download deps → `make/create_vs_solution.bat` → open `.build/vsproject/VisualPinball.sln` in VS2022 → build `vpx`) **no longer compiles** on any tree that includes upstream's "Import cleanup" (the −210-line `main.h` rewrite, ~mid-2026). That path builds its precompiled header through `main.h`, which used to front-load every include; upstream moved them to point-of-use, so the PCH no longer supplies core types and the build dies in the part headers with a cascade (`FRect3D` undefined → `IScriptable`/`CWinApp` undefined, etc.). Restoring it means reconstructing the entire old `main.h` include order, which fights upstream — so we switched to CMake (above). The `make/*.vcxproj` / `vpx-core.vcxitems` files and `create_vs_solution.bat` are kept only for historical reference / non-merged branches.

### Running Tests
Build and run the `vpx-test` project in the VS solution (`.build/vsproject/vpx-test.vcxproj`). Test sources are in `tests/`.

### Running VPinball from CLI
```bash
# Always launch with the Example table pre-loaded for faster debugging (CMake output path):
start build\Release\VPinballX_BGFX64.exe "C:\code\Pinball\vpinball_ballhistory\Example.vpx"
```
Press F5 to play, ESC to return to editor, Q to quit from play mode.
When debugging Ball History, always launch with a table loaded — starting empty wastes time navigating menus.

## Android x86_64 emulator build (pioneer port — fork-local only)

A working x86_64 Android cross-compile path lives on branch `android-x86_64-discovery`. **Upstream has no x86_64 path** — CI is arm64-only — so this is fork-local. Never PR upstream; the changes are scoped to give Gary an emulator dev workflow on his Windows x86_64 box.

### Why this path exists

The Android emulator on a Windows/Linux **x86_64 host** can no longer run an arm64 system image: Google removed the `berberis` ARM-translation layer ~2026-04-22. After that removal the only AVD that boots on Gary's box is `VPinball_Pixel7_x86` (x86_64), and an APK only installs if its native libs match the AVD ABI — so `arm64-v8a` APKs are rejected. The **only** path to emulator-based dev is a full x86_64 cross-compile of VPinball + every third-party lib + BGFX.

The arm64 build path (`platforms/android-arm64-v8a/`) for the Samsung S21 is untouched and still primary.

### Build sequence (WSL Ubuntu — Windows is unsupported by the bash scripts)

```bash
export WINUSER=yourname   # your Windows user name
export ANDROID_NDK_HOME=/mnt/c/Users/$WINUSER/AppData/Local/Android/Sdk/ndk/28.2.13676358
export ANDROID_NDK=$ANDROID_NDK_HOME
export ANDROID_NDK_ROOT=$ANDROID_NDK_HOME

# 1. Build all 12 third-party libs for x86_64 (long — ~30-60 min)
BUILD_TYPE=Debug ./platforms/android-x86_64/external.sh

# 2. Apply BGFX emulator workaround patches (see Three Walls below)
python3 ./platforms/android-x86_64/_patch_bgfx_debugname.py
python3 ./platforms/android-x86_64/_patch_skip_swapchain_recreate.py

# 3. Rebuild BGFX in Release config with the patches, overlay onto third-party/
./platforms/android-x86_64/_rebuild_bgfx_release.sh

# 4. Cross-compile libvpinball.so for x86_64
./platforms/android-x86_64/_build_libvpinball.sh
```

Then from PowerShell (WSL gradle hits build-tools/35.0.0 corruption from Gary's duplicate SDK dir):

```powershell
cd standalone\android
$env:ABI = "x86_64"
.\gradlew assembleMobileDebug
```

The `ABI` env var (default `arm64-v8a`) drives `build.gradle.kts`'s jniLibs path, build dir, and `abiFilters`. Omit it for the S21 build; set `x86_64` for emulator. **Never re-introduce the literal hardcode** — both archs share this file.

Also: `make/CMakeLists_bgfx_lib.txt:21` is `set(CMAKE_ANDROID_ARCH_ABI ${ARCH})`. With the arm64 external.sh passing `-DARCH=arm64-v8a` (multiple call sites), this reduces to the original hardcode. Provably no-op for arm64.

### The three emulator graphics walls and their fixes

The Android emulator's `gfxstream` + `vulkan.ranchu.so` drivers implement *just enough* Vulkan/GLES for typical Android apps. BGFX exercises paths the emulator hasn't validated. Three distinct crashes hit during the pioneer work:

| Wall | Symptom | Root cause | Fix |
|---|---|---|---|
| **GL backend** | `bgfx::gl::GlContext::create+8317` SIGABRT under `-gpu host` and `-gpu swiftshader_indirect` | Emulator GLES rejects the EGL config BGFX wants | Don't use GL — set `GfxBackend = Vulkan` in `VPinballX.ini` |
| **Vulkan + debug-utils** | `vk_common_SetDebugUtilsObjectNameEXT+35` SIGABRT in `vulkan.ranchu.so` | BGFX's `setDebugObjectName` template (gated by `BGFX_CONFIG_DEBUG_OBJECT_NAME`, defaults on with `BGFX_CONFIG_DEBUG`) hits a debug-helper extension the emulator's Vulkan driver doesn't implement properly. Building BGFX in `Release` does NOT fully skip the calls | `_patch_bgfx_debugname.py` rewrites the template body to `BX_UNUSED(...)` — full no-op even in Release |
| **Vulkan swapchain recreate** | `bgfx::vk::SwapChainVK::createSwapChain+1156` → `libvulkan.so CreateSwapchainKHR+2184` SIGSEGV during the first-frame resolution update | `vulkan.ranchu.so` returns null swapchain handle when BGFX recreates the swapchain on resolution-change | `_patch_skip_swapchain_recreate.py` short-circuits `recreateSurface = false; recreateSwapchain = false` in `SwapChainVK::update`. **Plus** `~/.android/advancedFeatures.ini` flips `VulkanNativeSwapchain = on` to route Vulkan via ANGLE → host NVIDIA driver, bypassing `vulkan.ranchu.so` entirely |

### Required emulator host flags (`~/.android/advancedFeatures.ini`)

```ini
Vulkan = on
GLDirectMem = on
VulkanSnapshots = off
VulkanNativeSwapchain = on
```

`VulkanNativeSwapchain = on` is the load-bearing one. Without it the host GPU isn't reachable via ANGLE and walls 2/3 re-emerge.

### Run sequence

```powershell
# AVD launch
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
& "$env:ANDROID_HOME\emulator\emulator.exe" -avd VPinball_Pixel7_x86 -gpu host -no-snapshot

# Install + run
adb install -r standalone\android\app\build\outputs\apk\mobile\debug\VPinballX_BGFX-*-mobile-debug.apk
adb shell am start -n org.vpinball.vpinball_bgfx/org.vpinball.app.VPinballActivity
```

In-app, set Vulkan + 1080×2400 + FullScreen in `VPinballX.ini` before running the table. The ralph loop in `_research/android-x86_64/_ralph_iteration.sh` documents the full sequence end-to-end.

### Troubleshooting: emulator gets slow after a long session

After ~1 hour of use — especially if there were any native crashes (SIGSEGV/SIGABRT/SIGFPE) — frame times degrade dramatically (16ms → 200-2700ms per `dumpsys gfxinfo`). Cause: emulator state accumulates leaked GPU resources, surface/swapchain refcount imbalances, fragmented heap, and stuck tombstone-collection threads. Stopping gradle daemons and shutting down WSL does **not** help (Windows reallocates immediately). The fix:

1. Kill QEMU/emulator: `& adb emu kill; Stop-Process -Name qemu*,emulator* -Force`
2. Relaunch fresh (`-no-snapshot`, ~30 sec to boot)
3. **Do NOT `adb install -r` the APK** — this wipes BGFX's compiled-shader cache and you'll pay for re-JIT on first encounter. Just relaunch the existing install with `am start`.

If slowness persists after a clean restart with cache preserved, then suspect host pressure or BGFX/Vulkan path issues. Otherwise, restarting on this loop is normal hygiene during long debug sessions.

### Research/debug helpers (local-only, not committed)

`_research/android-x86_64/` (gitignored) holds:
- `_ralph_iteration.sh` — the deterministic build → install → drive UI → screenshot loop used to fix bugs without manual taps
- `_switch_gpu.ps1` — kill emulator, relaunch with a different `-gpu` mode, wait for boot
- `_drive_app.sh`, `_dump_manifest.sh`, `_apk_check.sh`, `_arch_check.sh`, `_set_backend.sh`, `_set_vulkan.sh` — assorted runtime/debug helpers
- `seed/` (tables.json + blankTable.vpx pre-seeded into app data) and `ralph_out/` (per-iteration screenshots/logcat) — research artifacts

Don't promote any of these to `platforms/android-x86_64/` — the rule is: **only files the build pipeline strictly needs go there.** Everything else stays research-local.

## Branch Strategy & Update Workflow

- `master` — tracks upstream `vpinball/vpinball` plus a short list of fork-local patches (see "Master's fork-local patches" below); check with `git log upstream/master..master --oneline --no-merges`.
- `integration` — `master` + Ball History changes merged together. This is the build/test branch **and the canonical deploy-to-cabinet source**: the standing `_BH` builds on the VPM come from a green `integration` CI run. Finished WIP graduates here via the ship PR (below) before it becomes the cabinet's real build.
- `development` — active Ball History development work. **Test/debug only** — development builds may be deployed to the cabinet during an iteration loop (play-test gate), but development is never the standing cabinet build. Real gameplay runs `integration`.
- Remotes: `origin` = `garybrowndev/vpinball`, `upstream` = `vpinball/vpinball`

### Master's fork-local patches

Check the live set with `git log upstream/master..master --oneline --no-merges`. While it prints anything,
updating master is a **rebase + force-push**, not a fast-forward (see below). Matched by subject, since SHAs
change on every rebase:

| Patch (subject) | Why | Drop it when |
|---|---|---|
| "CI: install Ninja for the 32-bit Windows dependency build" (added 2026-12-19) | MSYS2's `mingw-w64-i686-cmake` now resolves to `cmake-bootstrap`, which brings no Ninja. A **cold** x86 external-cache build then dies in libdof's hidapi step ("unable to find a build program corresponding to Ninja"). Upstream's warm cache hides it; the fork's cache is cold after every dep change, so its three Legacy x86 jobs failed. | Upstream adds `mingw-w64-i686-ninja` (or equivalent) to `vpinball.yml`. Gary chose fork-only for now, no upstream PR yet. |

From 2026-12-08 to 2026-12-19 master carried no patches at all.

### B2S stub dropped 2026-12-08

**B2S compat stub — dropped.** "Restore B2SBackglassServer discovery under modern -Play path" made a hidden
`Visual Pinball - <table>` window so B2SBackglassServer could find the table by window title (upstream
rejected it, PR vpinball/vpinball#2529). After the cabinet moved to **B2S server 2.1.6** (2026-12-06), which
takes the table from `ActiveTable.FileName` via COM, upstream's own stub-free exe (`ac00473ec`) showed the
backglass on two B2S tables through PinUp-Popper (2026-12-08). The patch was dropped from
master that day (force-push `1ddab32d0` → `a3f854d6a`) and its code removed from `integration` in the
2026-12-18 merge. **If backglasses stop loading on tables launched from Popper**, check the B2S server version
and registration first; `1ddab32d0` is still in history.

### Tilt patch landed upstream 2026-08-23 — no longer fork-local

"Fix spurious tilt on first nudge with an event-driven accelerometer" (draft PR
vpinball/vpinball#3802) was **merged upstream** as `63f31bdd9 "Nudge: fix spurious tilt on
first nudge with an event-driven accelerometer"`. During that round's rebase git reported
`skipped previously applied commit 520f055a8`; the upstream commit's added/removed lines are
byte-identical to ours, so nothing was lost. Master dropped from two patches to one.

Still worth knowing *why* it existed: `MotionKalmanAxis` files its first-ever sample as bias,
but SDL only emits joystick events on *change* — so a still cabinet sends nothing and the
first sample is the player's nudge, tripping a false tilt for ~5s. Guarded in
`CabinetNudgeSensor::UpdateAxisSensor`. If that symptom ever returns, upstream's version of
this guard is the place to look.

### Two patches dropped 2026-08-21 — both had gone vestigial

Both were written months earlier against upstream code that has since been rewritten, and both kept replaying through rebases unexamined. **A patch that applies cleanly is not evidence that it is still needed** — re-test the original symptom periodically rather than assuming.

**"Fix Debug builds hanging when loading VPinMAME tables with .NET COM servers" (#24)** set `StackReserveSize` 0 → 1048576 in `make/vpx-core.vcxitems`. That file belongs to the **deprecated VS-solution build**, which CMake never reads, and the config names it patched (`Debug_GL`, `Debug_BGFX`) don't exist under CMake at all. Verified against CI artifacts: the CMake Release **and Debug** exes already report `100000` stack reserve / `1000` commit — MSVC's defaults — so the hang cannot occur on the build we use.

**"Fix InputManager crash when multiple devices share a settings ID"** removed two asserts in `RegisterDevice`/`UnregisterDevice`. Upstream commit `a7c29b1be` deleted `GetJoySettingId` (which the patch's own comment cited) and replaced the settings-id scheme with one that appends a per-GUID ordinal — `SDLInputHandler.h:226-242` — so identical devices no longer collide. Verified empirically: a Debug build with the patch reverted, three identical DragonRise encoders connected, registered all four devices cleanly and reached `Player::Player@832 Startup done` with no assert. The original crash was at exactly that point.

Both were dropped from **master only**. `integration` retains the changed file content, inherited through an earlier merge — a dropped commit does not propagate through a 3-way merge. That residue is deliberate: both files also carry Ball History changes (`vpx-core.vcxitems` has `__BALLHISTORY_WIN32__`; `InputManager.cpp` has the V/R key action registration), so restoring either wholesale from upstream would destroy them. The residue is inert — dead build file in one case, unreachable collision handling in the other.

With no local patches, updating master is a fast-forward and a plain (non-force) push:

```bash
git fetch upstream
git checkout master
git merge --ff-only upstream/master
git push origin master
```

Only if master carries local patches again does `--ff-only` fail; then use one of:

```bash
# Rebase (preferred — keeps the local patches as a clean, reviewable tail)
git fetch upstream
git checkout master
git rebase upstream/master       # replays both patches on top of the new upstream tip
git push --force-with-lease origin master

# Or merge-commit (preserves history, accumulates merge commits)
git checkout master
git merge upstream/master
git push origin master
```

**After any rebase, verify both survived** — `git log upstream/master..master --oneline --no-merges` should list all of them, and comparing each patch's added/removed lines against the pre-rebase version catches a mis-replay that a bare commit count would miss.

If any of these lands upstream or is superseded, drop it and update this table plus `get_stack_bullets()` in `.claude/skills/status-vpx/scripts/status.sh`.

### Sync workflow (upstream -> development)
1. `git fetch upstream`
2. Checkout `master`, **rebase** onto `upstream/master` (not ff-only — see above), force-push to origin
3. Checkout `integration`, merge `master` — resolve conflicts here (upstream vs Ball History)
4. **Download fresh third-party deps** if upstream added new plugins/libraries
5. **Re-run `make/create_vs_solution.bat`** to regenerate VS project files (required after every branch switch between master and integration — different `make/vpx-core.vcxitems` templates)
6. Build and test integration
7. Merge `integration` into `development`

### Ship workflow (development -> integration)
1. Create PR from `development` to `integration` on GitHub
2. Merge PR after local build verification

### Upstream merge strategy for Ball History conflicts
When upstream changes conflict with Ball History integration points:
1. Accept upstream version for all conflicts in the merge commit
2. Re-apply Ball History changes in separate commits (reviewable)
3. Key files that always need re-integration: `player.h/cpp`, `LiveUI.cpp`, `InputManager.cpp`, build files

**Not every fork patch deserves re-applying.** When upstream lands its own solution to the
same problem a fork patch solves, take upstream's and drop ours — but say so in the merge
commit, or the next session re-adds it. Precedent (2026-08-23): integration carried
`43772a7e1 "InGameUIPage: enforce min widget width on narrow viewports"`, which clamped
`maxLabelWidth` so the widget column kept a floor of `max(40% of content, 12em)`. Upstream's
"liveui: stack widgets below labels on narrow displays" solves it better — below a 12em gap
it stacks the widget *under* the label at full row width — and its `stackFields` /
`labelMaxWidth` / `rowStartScreenX` are threaded through the whole render loop (11/6/5
references). Our four locals were confined to the conflict hunk. Re-layering ours on top
would be actively wrong: our clamp feeds `labelEndScreenX`, which is the input to upstream's
stacking decision, so keeping it would suppress stacking on screens that want it.

⚠️ **Do not confuse this with camera/viewport work.** "Narrow viewport" here means the F12
settings-menu row layout, nothing to do with autofit, POV, or `ViewSetup.cpp`.

## Configuration

- **VPinball settings**: `C:\Users\<user>\AppData\Roaming\VPinballX\10.8\VPinballX.ini`
- **Ball History settings**: `<exe folder>/BallHistory/` (per-table .ini files)
- **In-game settings UI**: Press F12 while playing (replaces old Video Options dialog)
- **Ball History debug log**: `<exe folder>/BallHistory/ballhistory_debug.log` (Debug builds only)

### Cabinet ini recovery recipe (read from the live cabinet ini 2026-12-18)

**The live file is the truth:** the cabinet's own `%APPDATA%\VPinballX\10.9\VPinballX.ini` (the `10.8`
folder stopped being used 2026-12-04). The block below is a dated snapshot of the settings that matter, for
recovering a working cabinet from a blank ini; everything else can stay at code defaults. Re-read the live
file before relying on any value here. Edit it only while VPX is closed, and back it up first.

```ini
[Player]
; --- View set ---
BGSet                = 1                  ; Cabinet view set
CabinetAutofitMode   = 0                  ; Off: Gary's deliberate Legacy-view setup since 2026-07-04
PlayfieldFullScreen  = 1                  ; NOT "FullScreen": the code stopped reading that key (Settings_properties.inl)

; --- Display target ---
PlayfieldDisplay     = <display name>     ; matched by name
PlayfieldWidth       = 3840
PlayfieldHeight      = 2160
PlayfieldRefreshRate = 143.990005         ; NOT "RefreshRate" (unread). Exact value the cabinet ini holds
GfxBackend           = Direct3D11
SyncMode             = 1                  ; Hardware V-Sync. NOT 3 — Frame Pacing stutters.
MaxFramerate         = -1.0               ; Uncapped; V-Sync drives cadence
MaxPrerenderedFrames = 1                  ; Minimum queue, lowest latency

; --- Physical cabinet geometry (autofit math reads these) ---
ScreenWidth          = 95.889999          ; cm — measured TV display area
ScreenHeight         = 53.939999
ScreenInclination    = 0.0
ScreenPlayerX        = 0.0
ScreenPlayerY        = 0.0
ScreenPlayerZ        = 70.0               ; cm eye height above playfield bottom edge

; --- Anti-stretch + quality ---
BallAntiStretch      = 1
AAFactor             = 1.0                ; 100% (no supersample); 1.5 was too soft, 2.0 broke 144Hz
MSAASamples          = 0                  ; Off. A June perf CSV showed 4-5 ms GPU vs a 6.94 ms budget;
                                          ; add 4x (=1) only if F11 stays under 6.9 ms on the heaviest table
FXAA                 = 7                  ; Quality FAAA — max
Sharpen              = 2                  ; Bilateral CAS — max
SSRefl               = 1                  ; Additive screen-space reflection — max

[TableOverride]
ViewCabMode          = 0                  ; Legacy view (autofit off)
ViewCabRotation      = 270.0              ; Legacy view on this landscape cabinet
```

The rotation history below (0 vs 90) is about **Window mode with autofit**, which the cabinet no longer uses
globally. Two tables still have per-table inis that set autofit 2 and Window mode.
`PlumbDamping` is 2.0 (the top of its range; upstream default 0.2) and Gary chose to keep it (2026-12-18).

> **`ViewCabWindowTopScale` is gone** — the feature was reverted on 2026-07-04 (see below).
> Do not put it in an ini; nothing reads it.

Other quality knobs (`PFReflection`, `AlphaRampAccuracy`, `MaxTexDimension`, `DynamicAO`, `ForceAnisotropicFiltering`) are already at max in their **code defaults** — no ini override needed.

### ~~`ViewCabWindowTopScale`~~ — REVERTED 2026-07-04, not in the source

**This feature does not exist in any branch.** It was removed by `b06cb773a "Revert: Cabinet
autofit: walk-down glass-height calibration + Scale/Cap knobs + Custom/Standard toggle"`
(Gary, 2026-07-04), which reverted `5073bb068`. Verified 2026-08-23: `ViewCabWindowTopScale`
appears in **no** source file on `master`, `integration`, or `development` — only in this
document. The prose below described it as live for seven weeks after it was gone.

**If you are here because a doc/memory/ini mentions this knob: it is stale. Ignore it.**
`WindowTopZOfs` in `ViewSetup.cpp` is upstream's own variable and is unrelated to the
removed multiplier — do not mistake grep hits on it for this feature surviving.

<details><summary>What it did, for anyone considering restoring it (<code>5073bb068</code> is still in history)</summary>

Multiplier applied to autofit-computed `WindowTopZOfs` so the top-glass-plane bias on Gary's cabinet could be trimmed **proportionally across all tables**. Default `1.0` = no-op. `0.7` trimmed every table's top by 30%, preserving per-table variation (short tables get small trim, tall tables get large trim — what a flat offset can't do). Gary ran ~0.7.

- Property defs in `src/core/Settings_properties.inl` (DT/FSS/Cab triple).
- Multiplier applied in `src/renderer/ViewSetup.cpp` `ApplyTableOverrideSettings`.
- F12 → Point Of View slider in `src/ui/live/ingameui/PointOfViewSettingsPage.cpp` (visible only in autofit modes; setter applied incremental ratio `mWindowTopZOfs *= (v/prev)` — deliberately **not** `SetWindowAutofit`, which clobbers every other slider's transient state).
- Page's `SaveMode` was upgraded from `Table` to `Both`.

Line numbers from the original notes are not reproduced here — they refer to a tree that no
longer matches. Read `5073bb068` directly instead.
</details>

### Cabinet rotation: post-Vincent regime change (April 29, 2026)

**Current rule**: `ViewCabRotation = 0.0` in `[TableOverride]` is correct for Gary's landscape cabinet under post-Vincent-fix builds.

Upstream commit `89a84494c "Fix cabinet autofit on landscape display"` (Vincent, April 29) changed `SetWindowAutofit` to derive landscape rotation itself — removing the `mViewportRotation = GetRotation(1080*aspect, 1080)` line and replacing with `mViewportRotation = 0.f`. Plus an axis-swap in the vertical-offset dichotomy search (`-bottomFlipper.x` for landscape vs `bottomFlipper.y` for portrait).

**Symptom of getting this wrong**: with `ViewCabRotation = 90` (the old empirically-verified value) on a post-fix build, the table renders **sideways**. Rollback to a pre-fix build OR change ini to `0.0` — both fix it.

**Historical context** (pre-Vincent regime, kept for reference only — no longer the current rule):

> `ViewCabRotation = 90.000000` was the universal cabinet-orientation fix, empirically verified across many tables. Produced the correct landscape orientation for both Legacy-mode tables (ROTF=270 baked in `.vpx`) and Window-mode tables with the broken-author bug (ROTF=0 baked). Worked because Window mode's `GetRotation` auto-adds 270° for landscape viewports: `(270 + 90) % 360 = 0` effective — no rotation, table fills landscape directly.

**Practical implication**: when triaging a "wrong orientation" report, first check whether the build is pre- or post-Vincent. If post-Vincent, use 0. If pre-Vincent, use 90. Per-table sidecar `.ini` files are only needed for genuine outliers.

**Limitation**: only verified on Gary's landscape cabinet (4K landscape physical, BGSet=1, ScreenWidth=95.9 / Height=53.9 cm). Different cabinet geometries (portrait monitor, head-tracking, VR) may need different values.

**Diagnosing future "wrong orientation" reports**: extract `GameStg/GameData` stream from the `.vpx` (it's an OLE compound document — 7-Zip lists/extracts streams directly) and binary-grep for the 4-byte tags. The full set is in `src/parts/pintable.cpp:1225-1227`, but the ones to check first are:

| Tag (Cabinet view setup) | Meaning | Type |
|---|---|---|
| `VSM1` | Cabinet view layout mode (0=LEGACY, 1=CAMERA, 2=WINDOW) | int32 |
| `ROTF` | Cabinet viewport rotation in degrees | float |
| `SCFX/SCFY/SCFZ` | Cabinet scene scale | float |
| `XLFX/XLFY/XLFZ` | Cabinet camera position | float |
| `LAYF` | Cabinet layback | float |
| `FOVF` | Cabinet field of view | float |

## Architecture

### Source Layout (`src/`)

| Directory | Purpose |
|-----------|---------|
| `core/` | Application core: main entry point, player loop, settings, pin table, undo, and **Ball History** |
| `physics/` | Physics engine, collision detection, quad trees, ball/flipper/plunger hit objects |
| `renderer/` | Rendering abstraction (DirectX/OpenGL/bgfx), shaders, textures, render targets, VR |
| `parts/` | Pinball table elements (Ball, Bumper, Flipper, Gate, Kicker, Light, Ramp, Rubber, Spinner, Surface, Trigger, etc.) |
| `ui/` | Editor UI, debugger, live UI, resource files, dialog properties |
| `input/` | Input handling (InputManager with SDL, replaces old PinInput/DirectInput) |
| `math/` | Vectors, matrices, mesh math, bounding boxes |
| `audio/` | Audio playback (miniaudio, replaces old SDL_mixer) |
| `utils/` | Crash handling, logging, file I/O, memory utilities, timers |
| `assets/` | Bundled assets including example tables |
| `shaders/` | HLSL/GLSL shader source |
| `plugins/` | Plugin interface implementation |

### Ball History Feature (`src/core/ballhistory.h` / `.cpp`)

This is the primary area of active development (~10,800 lines combined). Key concepts:

- **`BallHistory` struct** — central controller integrated into the `Player` game loop. Has two operational modes:
  - **Normal mode** (`NormalOptions`) — record/replay ball positions, manage auto-control vertices, recall previous ball states
  - **Trainer mode** (`TrainerOptions`) — configurable training sessions with ball start/pass/fail locations, corridors, physics variance, difficulty settings, run tracking with results
- **`BallHistoryState`** — snapshot of a single ball's physics state (position, velocity, angular momentum, orientation)
- **`BallHistoryRecord`** — timestamped collection of `BallHistoryState` for all tracked balls
- **Platform guard** — `#ifdef __BALLHISTORY_WIN32__` wraps the full implementation; non-Windows platforms get a no-op stub
- **`EnumAssignKeys` enum** — defined in `ballhistory.h` (was previously in `pininput.h` which upstream removed). Ball History is the sole consumer.
- **UI** — rendered via ImGui overlay (`PrintScreenRecord` handles on-screen text/menus). Uses default ImGui font (custom fonts crash in ImGui 1.92+ due to atlas rebuild). Activated in-game by pressing "V". (Originally C, moved to V because C collides with `Manual Ball Control` in some table scripts — `Example.vpx` toggles its ball-control flag on `keycode = 46` which is C; see commit history.)
- **Input** — V (menu) and R (recall) keys registered as InputManager actions (`InputManager.cpp`). Flipper/plunger keys dispatched via ImGui in `LiveUI.cpp`.
- **Settings persistence** — trainer configurations saved/loaded via `CSimpleIni` (.ini files)
- **Rendering** — draws fake balls, intersection circles, lines using the VPinball parts system (`CComObject<Ball>`, `CComObject<Light>`, `CComObject<Rubber>`)

### Key Integration Points

- `Player` class (`src/core/player.h`) — owns the `BallHistory` instance; constructor inits, destructor uninits, `ApplyPlayingState` resets trainer timing
- `LiveUI` (`src/ui/live/LiveUI.cpp`) — calls `BallHistory::Process`, `ProcessKeys`, `ProcessMouse` each frame during `RenderUI`
- `InputManager` (`src/input/InputManager.cpp`) — registers V (menu) and R (recall) key actions that call `BallHistory::ProcessKeys`
- `HitBall` (`src/physics/hitball.h`) — the physics ball object whose state gets captured. Has `friend struct BallHistory` for `m_oldpos` access.
- `PinTable` (`src/parts/pintable.h`) — provides table metadata, part management (`AddPart`/`RemovePart`), and element access via `GetParts()`

### Upstream API Changes (important for Ball History maintenance)

These upstream changes affect Ball History and must be maintained during merges:

| Old API | New API | Ball History impact |
|---------|---------|-------------------|
| `m_vhitables.push_back()` | `m_ptable->AddPart()` / `RemovePart()` | Parts need `m_wzName` set. `RenderRelease()` before `RemovePart()`. `AddPart` only once. |
| `PinInput` / `pininput.h` | `InputManager` / `InputManager.h` | Register key actions via `AddAction()`. `EnumAssignKeys` moved to `ballhistory.h`. |
| `Ball::Init(table, ...)` | `Ball::Init(x, y, false, true)` | No PinTable parameter. Set `m_ptable` via `AddPart`. |
| `m_vedit` (public) | `GetParts()` | Use public accessor. |
| `m_BG_current_set` | `GetViewSetup()` | Use accessor method. |
| `m_filename` (string) | `m_filename` (filesystem::path) | Use `.string().c_str()` for C APIs. |
| `m_vball` (`vector<HitBall*>`) | `m_vball` (`vector<Ball*>`) | Access HitBall via `ball->m_hitBall`. |
| `ImGui::PushFont(font)` | Works but fonts must be added BEFORE atlas build | `PrintScreenRecord::UnInit` must NOT null font pointers. Use default font. |
| `GetFocusHWnd()` | `m_playfieldWnd->GetNativeHWND()` | For mouse/cursor operations. |
| `DEBUG_REFCOUNT_TRIGGER` | Remove from preprocessor defines | Causes assertion dialogs. Fix in `vpx-core.vcxitems`. |

### Rendering Object Lifecycle (Ball History)

When Ball History creates visual objects (balls, lines, circles):
1. `CComObject<T>::CreateInstance(&obj)` + `AddRef()`
2. `obj->Init(...)` 
3. `obj->m_wzName = L"uniqueName"` (required by `AddPart`)
4. `m_ptable->AddPart(obj)` (sets `m_ptable`, calls `AddRef`)
5. **Anything touching drag points** — `ClearForOverwrite()`, `AddDragPoint()` (MUST be after `AddPart`)
6. `obj->RenderSetup(renderDevice)` (MUST be after `AddPart`)

⚠️ **Step 5 is not optional ordering — it is a crash.** `DragPointCurve::ClearPointsForOverwrite`
(`dragpoint.cpp`) dereferences `GetPTable()` once per point with no null guard, and a part that
hasn't been `AddPart`'ed still has `m_ptable == nullptr`. Both `Rubber::Init` and
`Light::Init`→`InitShape` **seed 8 default drag points**, so the loop always runs and the fault
always fires. Upstream is safe here only because editor-created parts are always attached first.
This bit us on 2026-09-20. The general rule: **a detached VPX part is a
half-initialized part; attach it before calling anything that reaches for the table.**

When destroying:
1. `obj->RenderRelease()` (MUST be before `RemovePart`)
2. `m_ptable->RemovePart(obj)` (calls `Release`)
3. Clear from map

After `UnInit`, call `m_renderer->m_renderDevice->SubmitRenderFrame()` to flush pending GPU resources.

### Cupped Inserts (`src/physics/CuppedInserts.h` / `.cpp`) — fork feature, not Ball History

Simulates worn playfield inserts that sit slightly below the wood: the ball drops a little onto an insert and knocks against the rim on the way out (speed loss plus a small hop). Off by default. F12 → **Playfield Wear**:
- on/off toggle and physics depth slider (0–3 mm, 0.05 mm steps, default 0.5 mm);
- **Profile** (`Player.CuppedInsertsProfile`, registered in `CuppedInserts.cpp` like the size): Dish (smooth, default) / Bowl / Cone / Worn edge / Sunken. The depth is the deepest point. Sloped profiles are deepest at the center and rise to the edge (`ProfileDepth(t)`, t = distance from the centroid over the outline's distance in that direction); Dish is (1−t²)², with no crease at the center or the edge. Sunken is the original flat floor with a sharp step. Gary's verdict (2026-10-14): a real cupped insert is sloped; the flat drop is "sinking", not "cupping". For sloped profiles the floor collider finds the point the ball rests on by a 1D search along the line from the cup center through the ball center (exact for circles, close for ovals), then reports distance and normal from it; the rim collider is unchanged;
- **Insert shapes**: Circles (default) / Circles + Ovals / All. Each insert outline is compared to the ellipse with the same area moments (`ClassifyShape`): within 12% of it everywhere is round, then aspect ≤ 1.15 is a circle, else an oval; arrows, triangles, stars fall outside. Inserts filtered out play as the flat playfield;
- **Look**: Off / Shading / 3D Dip / 3D Dip + Shading (default), and **Visual depth** 1×–5× of the physics depth (drawing only);
- **Cup size**: 50–100% of the light's outline (default 100%). Tables often draw a light larger than the painted insert (it doubles as the glow area; on Black Pyramid the outline sits well outside the artwork), so the rim lands on bare playfield. Shrinking (about the centroid) moves physics, visuals and markers together; tune it with the markers on and save per table. Setting `Player.CuppedInsertsSize` is registered in `CuppedInserts.cpp` (`SizePropId`), **not** in `Settings_properties.inl`, because that file is in the precompiled header — the same runtime `Register` pattern `player.cpp` uses. Cups only shrink inside their full outline, so the lookup grid and collider bounds (built from `fullOutline`/`fullBounds`) never need rebuilding while the physics thread runs;
- **Show cupped inserts**: green outline on every insert currently cupped (ImGui overlay in `LiveUI::RenderUI`);
- rim-hit log switch.

The page saves per table or globally (`SaveMode::Both`). Settings `Player.CuppedInserts`, `CuppedInsertsDepth`, `CuppedInsertsShapes`, `CuppedInsertsLook`, `CuppedInsertsVisualScale`, `CuppedInsertsMarkers`, `CuppedInsertsLog`.

**Drawing** (`CuppedInsertsVisual.h/.cpp`): runtime-only table parts and materials (`CuppedInsertRim*`, `CuppedInsertWear*`), added during physics setup and removed in `Player::~Player` before the final frame flush.
- *3D Dip*, two ways. The log says per insert which applies (`... look: hole in ..., N insert parts, ...`).
  - **3D inserts**: where the insert is seen through a hole in the playfield (no flat playfield-mesh triangle under its center, or playfield image alpha < 128 there) **and** the table has 3D parts over it (primitives centered in the insert, about its size, top within −5…+3 mm of the playfield). Those parts are moved down by the visual depth and a wall mesh (built 1 unit deep, scaled to the depth) fills the gap. Static parts force a static-prepass redraw when moved.
  - **Painted inserts** (artwork on a solid playfield, e.g. Black Pyramid v600: no holes, no insert parts): a *recess overlay* just above the playfield, computed for the play camera (`OnFrame`, from `LiveUI::RenderUI` each frame; rebuilt when the camera moves > 2 VPU or the depth changes). The floor shows the artwork where the camera ray meets the sunken floor (UVs interpolated from the playfield mesh's own triangles), the far side shows the visible wall. Convex outlines only; others get shading only. For sloped profiles the overlay is a polar grid over the outline (`AddSlopedRecess`): each point is textured where the camera ray meets the sloped surface and carries that surface's normal, so the normal lighting shades the slopes; there is no wall. 3D inserts only dip with Sunken (parts move as a whole, they can't bend). The overlay must **not write depth**: light glow decals draw at 0.1 VPU, below the overlay, and a depth-writing overlay hid them (lit inserts rendered dark, 2026-10-13).
- *Shading*: three overlapping transparent bands fading inward from the outline, pure black drawn unlit (a lit dark color renders *lighter* than a black playfield — seen on Black Pyramid 2026-10-13), darker with depth.
- Meshes rebuild (between frames, `AddEndOfFrameCmd`) when the shape filter changes the set of cupped inserts (and the recess on depth/camera changes); 3D-insert depth and look changes are transforms.
- **Linking**: the Release link uses whole-program optimization and on a laptop it can starve the machine. Link single-threaded at low priority, with progress output: `$env:_LINK_ = '/CGTHREADS:1 /LTCG:STATUS'` with `/m:1` and the shell at `BelowNormal` (measured 2026-10-13: ~36 min and ~1,700 s of CPU in "Generating code" after an incremental compile). Without `/LTCG:STATUS` the linker prints nothing between "Generating code" and "Finished generating code".
- Measured on Black Pyramid v600 (2026-10-13): 64 inserts, 45 circles, 0 ovals, 19 other shapes; markers align through the cabinet's landscape rotation; normal exit with the visuals active, no debugger exceptions.

- **Detection** (`CuppedInserts::Build`, at physics setup): every light on the playfield (empty surface) whose outline is insert sized (8–90 mm). It skips `gi*` names, outlines overlapping a kicker or bumper (a sunken floor would close a hole), and duplicate outlines of one insert (it keeps the largest). Bulb lights count: modern tables draw inserts as primitives with *bulb* lights underneath, and the bulb light's outline is still the insert's shape. Every keep/skip decision goes to `vpinball.log` as `Cupped inserts: …`.
- **Physics**: each insert is two colliders (`HitCuppedInsert`), a floor sunk by the depth and a rim edge at playfield height. They are separate so a ball in the corner gets both contacts. While a ball's center is over an insert, the playfield surface colliders are bypassed in `DoHitTest` (`m_isPlayfieldSurface`). That covers both the implicit `HitPlane` and an explicit `playfield_mesh`, whose flat (z≈0) triangles, edges and vertices are tagged. Hole walls keep colliding.
- **Stalled ball release**: any lip steeper than the playfield slope traps a ball that stops dead against it (true of a real machine too; vibration frees it there). A cup holding a ball slower than 0.5 VPU/VPT for 1 s flattens until the ball leaves (`StepOneMillisecond`), logged as `freed a ball resting in insert`.
- **Safety log**: `ball below the floor of insert` (warning) would mean a break-through; none in testing. Balls centered below z=0 (subways) are ignored by the cups.
- `CuppedInserts.h` is deliberately **not** included from `PhysicsEngine.h` (which is in the precompiled header): editing it recompiles four files instead of everything.
- Measured on Black Pyramid v600 (2026-10-12, 1 mm depth, unattended play): 64 inserts from 92 lights, 1348 playfield-mesh colliders tagged, 50 rim hits, exit knocks costing about 9–15% of ball speed, no crashes, 144 FPS held.

### Other Key Directories

- `make/` — Visual Studio solution/project templates, CMake files per platform, build scripts
- `platforms/` — per-platform external dependency build scripts
- `plugins/` — runtime plugin implementations (PinMAME, DMD, DOF, B2S, etc.)
- `standalone/` — standalone builds for iOS, Android, macOS (not Ball History target)
- `third-party/` — precompiled external dependencies (gitignored, must be downloaded)
- `scripts/` — VBScript files for various pinball machine ROM emulation
- `tables/` — sample pinball table files

## Debugging

- **Crash handler** produces resolved x64 stack traces in `crash.txt` (fixed `IMAGE_FILE_MACHINE_AMD64` in `StackTrace.cpp`, rewrote `WriteCallStack` in `CrashHandler.cpp`). Always check `crash.txt` first.
- **Ball History debug logger** (`BHLog` class in `ballhistory.h`): writes to `<exe-folder>/BallHistory/logs/ballhistory_debug.log` in Debug builds. Call `BHLOG(fmt, ...)`. Each call auto-flushes; there is NO `BHLOG_FLUSH` macro.
- **Canonical log filenames** are declared as `static constexpr const char*` members on `BHLog` (e.g., `BHLog::LogFile_Debug`). Add new log filenames there, never hardcode paths.
- **Log folder auto-create**: `BHLog::SetLogFolder()` creates the `logs/` subfolder. Called from `BallHistory::Init` after `GetSettingsFolderPath()`.
- **Direct file writes for transient diagnostics** should also use `<exe-folder>/BallHistory/logs/` via `BHLog::GetLogPath("name.log")` — do NOT hardcode paths.

### Interactive debugging with Visual Studio (preferred when `crash.txt` is missing or stack is unresolved)

`crash.txt` comes from our SEH-based crash handler, which **does not catch** `_purecall` (pure-virtual call), `abort()`, CRT assertion dialogs, or any native dialog that doesn't go through an unhandled SEH exception. Release builds also ship without PDBs, so even when we DO get a stack, symbols may be raw hex. Attach Visual Studio in those cases — the payoff on today's ClearDraws UAF was huge.

**Attach the pre-built exe under VS (no sln needed):**

```bash
# From Git Bash. The DOUBLE slash on //DebugExe is REQUIRED — Git Bash MSYS
# rewrites single-slash args starting with `/` to Unix paths (the crash we
# hit: VS tried to open "C:/Program Files/Git/DebugExe"). The double slash
# escapes the rewrite.
cmd //c start "" "C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\devenv.exe" //DebugExe "C:\path\to\VPinballX_GL64.exe"
```

VS opens with the exe as a solution-less debug target. Press **F5** to run; VS breaks on any access violation or assert with a full resolved stack.

**Set conditional breakpoints for teardown-only bugs.** A breakpoint in `ClearDraws` hits every frame during gameplay. But `BallHistory::UnInit` is called **only** from `Player::~Player()` (`player.cpp:980`) — breakpoint at `ballhistory.cpp:930` (the `ClearDraws(player)` inside UnInit) fires exclusively during teardown. Apply the same pattern for any function reachable from both normal path and teardown: find a caller that's teardown-exclusive and put the breakpoint there, then **F11** (Step Into).

**Inspect refcount and pointer identity at the breakpoint.**
- Watch `drawnBall.second->m_dwRef` to see COM refcount each step
- `0xDDDDDDDD` (= signed -572662307) is MSVC Debug CRT's **dead-land** fill — confirms object was deleted
- `0xFD`, `0xFE`, `0xCD`, `0xFEEEFEEE` are other MSVC poison patterns; know the list
- Expanding `this->m_DrawnBalls` in Locals shows all entries — lets you compare the crashing entry against its siblings

**Debug vs Release PDBs.** Under CMake, **Release emits a full PDB** next to the exe (`build/Release/VPinballX_BGFX64.pdb`, `GenerateDebugInformation = DebugFull`), and cdb resolves our frames to `file:line` with it (verified 2026-10-12: `Player::MultithreadedGameLoop+0x80 [player.cpp @ 1928]`). Deploy the exe and PDB together. The old "only Debug emits PDBs" applied to the deprecated VS-solution build. The cost of Release is `/O2`: some locals show as optimized away. The CMake Debug config can't be used anyway with CI deps (see build step 1).

### TODO: WinDBG-driven debugging for fully automated captures

Better than VS when the agent (not the user) drives the debugger: user launches the app + reproduces the crash, agent scripts breakpoints and logs stacks to a file. Requires installing Debugging Tools for Windows (cdb.exe/windbg.exe) — NOT currently installed on Gary's machine (only `vsjitdebugger.exe` is present). Set up before the next teardown-bug session.

## Debugging Lessons Learned (expensive mistakes to not repeat)

### 1. Specific numeric values in a symptom point at VBScript, not physics

When debugging "trainer ball freezes on first run," I saw the ball's velocity getting set to **exactly `-0.01`** every physics step. I spent many hours assuming it was a contact-solver friction bug, a physics-thread race, or a timing issue, and wrote hundreds of lines of deferred-state / gravity-kick machinery that all turned out to be unnecessary.

**The actual cause**: `Example.vpx`'s embedded VBScript has a "Manual Ball Control" feature bound to keycode 46 (C). Pressing C toggles its `EnableBallControl` flag. A table timer then sets `ball.velx = 0; ball.vely = BCyveloffset (= -0.01)` every tick. My Ball History menu key was ALSO C, so opening the menu silently enabled the script's control — ball froze.

**The fix was one line**: `SDL_SCANCODE_C` → `SDL_SCANCODE_V` in `InputManager.cpp`.

**Lesson: if a physics symptom's value is a specific literal (like `-0.01`), grep the table's script/config for that constant FIRST.** If the table script uses it, the problem is interaction with the script — not the physics engine. This single check would have saved the entire multi-session debugging saga.

### 2. Win32 `PlaySound` with `SND_SYNC` blocks the main thread

VPinball's `BallHistory::PlaySound(UINT, bool async = false)` wraps `::PlaySound` with `SND_RESOURCE | (async ? SND_ASYNC : SND_SYNC)`. The default is sync, which **blocks rendering until the sound finishes** (often ~500ms). All trainer end-of-run pass/fail sounds were sync → rendering froze → visuals changes (e.g., the trainer ball-teleport to next start) happened during the frozen window, so users saw "sound then suddenly both ball-teleport and visuals appear." Pass `true` (async) for end-of-run sounds.

### 3. Win32 `PlaySound` with `SND_ASYNC` has only ONE sound slot

A new `PlaySound` call cancels whatever is currently playing. If pass-sound fires async and the next frame's countdown-beep fires async, **pass-sound gets cut off after ~16ms**. Solution: delay the subsequent sound. We use a **result-hold period** (`m_ResultDisplayEndTimeMs`, ~1.5s) where the trainer sits on the pass/fail frame — no next-countdown kicks in yet, so no competing sound. See `ProcessModeTrainer` top-of-function handler.

### 4. Ball locks need tracking vectors so they can be undone on interruption

`m_lockedInKicker = true` freezes a ball. Multiple trainer phases (countdown ball hold, result-hold) use this. But `m_ControlVBalls` is **filtered to non-locked balls** — once we lock a ball, it's no longer in `m_ControlVBalls`, so we've lost the reference.

If the user opens the menu (interrupts trainer) mid-lock, nothing ever unlocks the ball → it stays stuck forever. Fix: track all balls we lock in `m_TrainerLockedBalls` vector. On `SetControl(true)` (menu opens), iterate the vector and unlock.

### 5. `MenuStateType_Trainer_Results` is misleadingly named

Despite the name, this state spans **both** the active run AND the post-run results screen. Two guards in `Process()` and `ResetTrainerRunStartTime()` check `m_MenuState == Trainer_Results` to prevent external events (ball changed, focus lost) from calling `Init()` mid-trainer. See comments in the code. Rename candidate: `Trainer_Active` or `Trainer_RunningOrResults`.

### 6. `m_WasControlled` one-time restore path

`Process()` at the end of the branch runs a "one-time restore" when `m_Control` flips from true → false AND `m_WasControlled` was true. The restore calls `UpdateBallState` which warps the ball to the last-viewed history record. This is wrong for a freshly-started trainer run, so the trainer start/resume paths set `m_WasControlled = false` immediately after `ToggleControl()`. Arguably cleaner to move this check into the restore block itself.

### 7. Don't misdiagnose — trust boundary evidence before writing fix code

I wrote two "Fix Trainer ball freeze" commits before finding the actual C-key cause. Both commits contained a mix of:
- **Real bug fixes** (kept): `Init()` removal from trainer setup (countdown loop), `ResetTrainerRunStartTime` guard, ball-lock during countdown, use of `player.m_vball` instead of filtered `m_ControlVBalls`
- **Misdiagnosis code** (reverted): `m_trainerApplyState` deferred-state machinery, 100-step gravity kick in `HitBall::UpdateVelocities`, `ClearDraws` at wrong place causing corridor flicker

Use `git rebase -i` to drop misdiagnosis commits and re-apply only the real fixes as one clean commit. The trainer-debug-wip branch preserved the misdiagnosis work before nuking it from main history.

### 8. Debug instrumentation should go on a side branch

When adding extensive debug logging, file writes, trace counters, etc., commit them to a `-wip` branch before reverting from main. That way if the diagnosis turns out wrong, the code is discoverable for next time.

## Code Style

- `.clang-format` is present: WebKit-based style, Allman braces, 3-space indent, 190-column limit, tabs=3 spaces
- Member variables use `m_` prefix (e.g., `m_Position`, `m_BallHistoryRecords`)
- Enums use `TypeName_Value` naming (e.g., `ModeStateType_Config`, `MenuStateType_Root_SelectMode`)
- Static constants defined as `static const` class members
- COM objects used for rendered elements (`CComObject<Ball>`, `CComObject<Light>`, `CComObject<Rubber>`)

## Known Issues

- **RenderDevice pending buffer assertion**: Debug-only assertion on exit after Ball History use (`m_pendingSharedIndexBuffers.empty()`). Mitigated by `SubmitRenderFrame()` in destructor but may still fire in some exit paths.
- **Trainer key collision with table scripts**: The V key is now the default for the Ball History menu (was C until the Example.vpx Manual Ball Control script collision was diagnosed). Other tables MAY still use V — audit table scripts if a new collision is suspected. Signal for a collision: specific ball velocity values keep getting written every physics step. Grep the table script for the value.

## Trainer phase timeline (for quick reference)

A trainer run flows through these phases in `ProcessModeTrainer`:

1. **Result hold** (top-of-function): if `m_ResultDisplayEndTimeMs != 0` and we're inside the window, draw visuals + lock balls via `m_TrainerLockedBalls`, return early. Skips all phase logic while pass/fail sound plays and visuals are shown at the result location.
2. **Phase 1 — countdown**: `runElapsedTimeMs < countdown`. Draw trainer visuals, lock balls at start position, play countdown beeps. Track locked balls in `m_TrainerLockedBalls`.
3. **Phase 2 — active run**: transition fires `m_SetupBallStarts` block once — clears visuals, unlocks balls, sets pos/vel/angmom from `RunRecord`, clears `m_TrainerLockedBalls`. Physics runs. Pass/fail detection ongoing.
4. **Pass/fail/timeout**: sets `m_ResultDisplayEndTimeMs = currentTimeMs + ResultDisplayDurationMs`, plays async sound, advances `m_CurrentRunRecord`. Next frame goes back to phase 1 (result hold).

All pass/fail/timeout sites use **async** (`PlaySound(id, true)`) — never sync — because sync blocks rendering.
