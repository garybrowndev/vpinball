# vpx-table-author: Claude as a Visual Pinball table author

This folder is not a skill. It holds what the two authoring skills share, plus the planning record they came from.

| Skill | Job | State (2026-12-20) |
|:--|:--|:--|
| `vpx-table-editor` | Change an existing table: add or move parts, rewire switches, stop leftover script that fights the ROM | Godzilla LE, 70th B&W and NBC Pro edited and passed by Gary on the cabinet; NBC has a known script error (`vpx-table-editor/references/godzilla.md`) |
| `vpx-table-builder` | Build a table from scratch from the manual and the real ROM | Elvira M1 played on the cabinet; M2 on SERVER |

Gary's goal for both (2026-12-20): a skill does the whole job as close to one shot as possible. Gary checks the result;
he is not asked anything a tool can verify. So both skills test on SERVER first (VPMU runs there) and use the cabinet
only for the final load check and Gary's play.

## Shared (`shared/`)

| File | Use |
|:--|:--|
| `scripts/Invoke-Vpx.ps1` | Every VPX command line (`-Convert`, `-Audit`, `-ExtractVBS`, `-Play`) with a timeout; prints a stuck dialog's text; refuses cabinet paths. Exe: the pinned copy of the cabinet's deployed exe, `F:\Spike2\builder\vpx-pinned` (has the VPMU plugin; re-copy after each deploy-vpx) |
| `scripts/Test-VbsSyntax.ps1` | Compile-check a table script without running it, plus name clashes with core.vbs / controller.vbs / spike2.vbs and script-level names that hide a VBScript built-in |
| `scripts/Get-ProcessWindows.ps1` | Text of a process's windows and dialog controls |
| `scripts/Cabinet-Lock.ps1` | The cabinet lock between sessions: acquire before cabinet work, assert before **every** launch, release after |
| `references/pack-format.md` | The VPX JSON pack: layout, fields, what VPX silently drops, the sidecar `.vbs` trap |
| `references/testing.md` | Testing on SERVER (VPMU, test ini, PinMAME folder, self-playing scripts) and on the cabinet |
| `references/assets.md` | Where manuals, numbers, figures, mech drawings, images inside manual PDFs, aftermarket-part photos and rules come from, and how to fetch them |
| `references/vpx-source-map.md` | Which file in the repo's VPX source answers a part/format/script question; image and mesh work in a pack |
| `references/gary-touchpoints.md` | What had to be asked of Gary so far, and how each skill avoids asking it next time |

Each skill keeps its own trap list (`vpx-table-builder/references/lessons.md`, `vpx-table-editor/references/lessons.md`);
a lesson that applies to both moves here.

## Where to commit

- Branch from `origin/integration` and open the PR against `integration`: it is the fork's default branch, new worktrees start
  from it, and both skills are merged there (since the builder's PR #57, 2026-12-21; earlier ones went to `development`). Check
  with `gh pr list --repo garybrowndev/vpinball --state merged` before you start.
- A checkout can be old enough to lack these skills. If `vpx-table-editor` or `vpx-table-builder` isn't in your skill list, compare
  with `git ls-tree --name-only origin/integration .claude/skills/` after a `git fetch`, and work in a new worktree.
- The files under `shared/` belong to both skills: fetch first, and tell the other session which one you are changing.

## Planning record (`planning/`)

The read-only research and plans of 2026-12-20 that started both skills: `research-format`, `research-control`,
`research-godzilla`, `research-builder`, `editor-plan`, `builder-plan`, `critic`. Historical: where the skills and these
plans disagree, the skills are right (they were tested). Notable corrections since: `-Convert` with a garbled argument
list shows a modal dialog (critic A2, confirmed); VPMU runs on SERVER (the plans assumed cabinet-only testing); the
"37 counts = spinner turns" criterion was replaced by "more than one count per pass" (critic A6).
