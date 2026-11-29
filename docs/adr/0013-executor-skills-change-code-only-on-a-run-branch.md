# 0013. Executor skills change code only on a run branch

Date: 2026-11-29, when Stefan decided that processes must do the work, not only report on it.

## Status

Accepted. Narrows where [0004](0004-a-guard-hook-enforces-the-never-rules.md) applies.

## Context

Every skill is an analysis skill: it finds, proposes, and writes code only "after the yes" in the same skill. The
guard of 0004 asks before every change during the skill's turn, and in `claude -p` asking means no. So a process that
runs without a person in the loop, in a Workflow script or in Mission Control, cannot change a single file, and a
process that only reports cannot fix a bug. Asking per change is also the wrong place for the safety: the person
cannot judge one edit out of fifty.

## Decision

- There are two kinds of skills:
  - **Analysis skills** read and write records. The guard of 0004 stays on them.
  - **Executor skills** change code, tests and documents. They carry no guard. Planned: `fix`, `implement`,
    `write-tests`, `write-docs`, `upgrade-deps`, `iac-change`.
- An executor may change only the run's branch, in a git worktree made for the run outside the folder that holds the
  repositories. The person's working copy is never touched, and several runs can work in parallel.
- Claude does all git: it makes the branch and the worktree, commits, pushes and opens the pull request. Merging stays
  with the person; Claude never merges.
- An executor starts only after the person approved the plan
  ([0017](0017-gates-approvals-and-evals.md)). It reads the plan record and writes a record with `work` filled.
- The "after the yes" parts of existing skills (the fix in `bug-hunt`, the tests in `test-gap`, writing the draft in
  `docs-draft`) move into executors when those skills join a process.

## Consequences

- Safety moves from a question per change to three places: the branch, the gates and the merge. The gates must run
  for real and the merge must be reviewed for real.
- An executor can write anything on its branch; nothing reaches the main branch without the person.
- The worktree folder needs a setting and a cleanup rule.
- Git flows differ between repositories (target branch, squash, commit message rules); they come from the repository
  profile in [0016](0016-where-processes-run-and-where-work-items-live.md).
- No executor skill exists yet.
