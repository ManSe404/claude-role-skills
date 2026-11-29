# 0019. The run folder and the worktree: one folder per run, one worktree per run, both from settings

Date: 2026-11-29, when Stefan decided the layout of runs and worktrees that
[0012](0012-step-records-in-a-run-folder.md) and [0013](0013-executor-skills-change-code-only-on-a-run-branch.md)
left open.

## Status

Accepted

## Context

[0012](0012-step-records-in-a-run-folder.md) puts the records of a run in a folder under the pages folder and leaves
the name of a run and its files open. [0013](0013-executor-skills-change-code-only-on-a-run-branch.md) gives every run
a worktree outside the folder that holds the repositories and says it needs a setting and a cleanup rule. Four
constraints shape the answer:

- a person reading a report should find the records it was made from beside it, so the report's sources resolve;
- a person who works for an employer and on personal projects keeps the two apart: the runs of one must never land
  with the other;
- a setting that differs per machine never goes into a repository
  ([0018](0018-the-repository-profile.md));
- the page index (`render_page.py --index`) lists only page JSON that carries `skill` and `sections`, so it would not
  show a run.

## Decision

- A run is one folder: `$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`, where the run id is
  `<YYYY-MM-DD-HHMM>-<process>`. It holds:
  - `run.json`: the process, the profile it ran with and its status;
  - `records/NN-<skill>.json`: one record per step, numbered in the order the steps ran;
  - `report.md` and `report.html`: the report rendered from the records
    ([0014](0014-reports-are-rendered-from-records.md)).
- The person's machine sets `CLAUDE_PAGES_DIR`. It may set it per side, one folder for work and one for personal
  projects, chosen when a session starts, so a run over a work repository never lands among personal runs and the
  reverse. A run over a repository of the other side sets it for that run.
- The worktree is `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/`, on the branch `run/<run-id>`. The default is a location a
  tool defines the same way everywhere (`~/.local/share/claude-worktrees`), never the folder that holds the
  repositories. The machine may set it per side, as with the pages.
- The worktree is removed when the run closes; the run folder and its records stay.
- The page index learns runs: a folder with a `run.json` is listed as one run, with its process, status and a link to
  its `report.html`. `run.json` and the records are not listed as pages.

## Consequences

- A report and its records travel together, and a runner that continues a run needs only its folder.
- The separation of work and personal runs is a setting of the machine; this repository carries no names of either.
- Two variables, both read in one place in `shared/`; nothing else reads the environment for them.
- Retention of old runs, and access to a run from a second machine, stay open as in 0012.
- The run folder, the worktree helper and the index change are planned in [roadmap.md](../roadmap.md), phase 1
  items 2, 3 and 5.
