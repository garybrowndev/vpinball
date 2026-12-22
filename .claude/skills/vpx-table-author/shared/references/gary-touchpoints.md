# What had to be asked of Gary, and how to stop asking it

Gary's rule for the authoring skills (2026-12-20, clarified the same day): one shot is the ideal, not the expectation.
Planned checkpoints at key design points are welcome where his eye adds real confidence (the editor's C1-C3 in its
SKILL.md); cut every question a tool can answer, and batch the rest. This is the record from the first runs.

## Who Gary is, and how to use him (Gary, 2026-12-20)

Gary is a very skilled pinball player and a very skilled software engineer, engineer and scientist. **Claude is the
table's author; Gary advises and reviews.**

- **Ask him for real expertise:** feel, shot geometry, physics judgement, engineering review. Not for anything a source,
  a tool or a SERVER test can answer.
- **He is expensive:** ask at the right moment (after the tests pass, with evidence attached), batched, and specific:
  "the left orbit shot from a 330 ms refire reaches 32 (path attached); on the real machine is it a backhand or a
  direct shot?" beats "does the orbit feel right?".
- **Know enough to take his advice and to push back with evidence when it is wrong.** Check his advice against the
  sources (manual, photos, VPX source, `craft.md`) and the measurements. If they disagree, say so with the receipts
  and a recommendation; don't just defer, and don't just argue. He is a scientist: evidence settles it.
- **Bring a recommendation, not a menu.** Every question to him carries what you would do and why.

| Asked (2026-12-20) | Why it was asked | Next time |
|:--|:--|:--|
| "Can I have the cabinet for N minutes?" (editor: 4 times; builder: several) | Every launch on the cabinet needs his OK | Test on SERVER first (VPMU runs there), so the cabinet is needed once per job: one ask covering the load check **and** his play, with the minutes it will take. Hold `Cabinet-Lock.ps1` for that window only |
| "Does the spinner / orbit / target work?" (one question per fix) | Only a person can judge feel and looks | Keep it, but only after SERVER tests proved each part fires its switch. Ask all fixes in one `AskUserQuestion` (up to 4 questions) during one play session |
| "Can I close VPX?" | Closing while he plays ends his game | Fold into the play-test question set (done since the first run) |
| "Run the load check on the 70th copy?" | The copy existed but had never been checked | Load-check every copy you make in the same cabinet window; don't leave copies untested |
| "Swap the EDIT tables in for the originals?" | Retiring an original is his call | Ask once at the end of a job, with a recommendation, for all copies together |
| "Push, PR and merge?" (editor: once per branch, 4 PRs in two days) | No standing OK for the editor (the builder has one). He asked back: "what are we pushing? what changes?" | One ask per job, together with the swap. Say what is in it: which files, and whether VPX code or a live table changes |
| "Is anything else broken?" (NBC, 2026-12-20: "Smooth, all fine", while the script failed on every tick) | Used his impression as the proof | Read the log for script errors first; ask him only about look and feel |
| Waited 90 min for an answer while holding the plan | He was away | Never hold the cabinet or a lock while waiting. Do all offline work before asking |
| Stern EULA tick per code card; vpforums login; VPU DIF patcher clicks (builder, spike-tables) | Licence, login, desktop app | Batch them into one "Waiting on you" list early in the job, carry on with everything else |

## Never ask Gary

- Positions or sizes: read them from the table's JSON pack (`plot_pack.py`, `lane_width.py`) or the manual's to-scale figures.
- Switch or coil numbers: manual tables, VPMU's device CSV.
- "Does part X fire switch N?": a SERVER self-playing test (`make_edit_autotest.py` / builder `--autotest`) plus VPMU's
  `switch closures` lines answers it.
- "Is it smooth?": `pm-audit.ps1` measures fps and frame times; ask only for feel after the numbers are good.
- Which of two sessions gets the cabinet: the lock file decides; message the main session only to inform.
