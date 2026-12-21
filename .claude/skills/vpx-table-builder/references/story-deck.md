# Story deck: the builder's work as a picture-led presentation

Gary asks for this whenever he wants to catch up ("give me the slides", "presentation", "what have you done", "the story
so far"). He wants to see what happened **and how each thing was worked out**, so he can critique the reasoning, not only
the result.

## What it is

- One slide per idea, led by one big real image (or a before/after pair), with one or two short plain lines under it.
- In time order: what was built, what broke, how it was found, what changed.
- A **"How I worked it out"** line on every finding slide: the evidence used (manual page, ROM log, test run, Gary's
  words), what was ruled out, and any guess still in it. Plain language: no internal names (no `SolOnAboveZero`, no
  "r56", no "lesson 39") unless the slide explains them in the same breath.
- Honest about mistakes: a slide for each thing Gary had to find himself, with why the tests missed it.

## How to make it

1. Run it as a subagent (it reads a lot). Give it these sources:
   - the conversation transcripts for this project (`C:\Users\Default\.claude\projects\...vpinball-ballhistory...\*.jsonl`),
     streamed with a script, never loaded whole;
   - `SKILL.md` (milestones), `references/lessons.md`, `references/retro.md`, `titles/<id>/README.md`,
     `titles/<id>/parts-coverage.md`;
   - `git log -- .claude/skills/vpx-table-builder` and the merged PRs;
   - images: `<work>/<title>/review/**` overlays, the `build/r*/` ball-path plots, manual renders, in-game screenshots
     (check they aren't black: some runs only saved 2 KB blanks);
   - the newest notes (`<work>/<title>/manual/*-notes.md`, `*-rom-probe.md`).
2. Slides since the last deck first if one exists; keep earlier slides, shorten them.
3. Output: `<work>/<title>/presentation/index.html` + `images/` (JPG/PNG, <= 1400 px wide, < 15 MB in all), self-contained,
   swipe or arrow keys, readable on a phone in landscape. Check every image path exists.
4. Publish it as the **same artifact** each time (republish with its slug, so Gary's link keeps working):
   Elvira: slug `f27b3256-ea9a-4d71-b6e5-e00adf602919`. A new title gets a new artifact; note its slug here.
5. Before publishing, read the captions as Gary would. Each line must say what happened in plain words, and a
   number must be explained (e.g. not "150 -> 125" but "the right ramp was built too tall, so balls stalled at the top;
   lowering it fixed that").

## Slide types that worked (Elvira deck, 2026-12-21) and what didn't

- Worked: milestone timeline strip with scores and cabinet numbers; before/after ball-path plots; manual overlays;
  quotes from Gary with what each changed.
- Didn't land (Gary: "not really understanding"): a grid of lesson cards with shorthand ("sw 22", "Z = 25"); a coil
  chart with "255 / 16 of 255" and no plain sentence. Say what the player would have seen, then why, then the fix.
