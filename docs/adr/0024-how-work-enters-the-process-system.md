# 0024. Work enters the process system through one command, a prompt hook nudges toward it, and a check measures it

Date: 2026-11-29, when Stefan asked how he can know that "fix the bug" reaches a skill instead of the model working on
its own, and decided how work enters the system.

## Status

Accepted

## Context

Claude picks a skill from its name, its description and its `when_to_use` alone; whether it calls one is the model's
judgement. Fixing a bug, reviewing code or writing a document is what the model does by default, so a short request
such as "fix the bug" often never reaches a skill. With many skills installed they compete, and long descriptions are
cut. `tools/selection_check.py` measures which skill fires for 99 example requests, all in English and none as short
as people type them. A hook can add context to a request or block a tool, but it cannot make the model call a skill.

## Decision

- **One explicit entry.** The planner skill ([0015](0015-the-planner-starts-from-templates.md)) is the command that
  always takes work into the system: `/workflows:plan <task>`. Named, it always runs; nothing else is needed. Its
  name avoids Claude Code's own plan mode.
- **A prompt hook nudges.** The `workflows` pack ships a `UserPromptSubmit` hook. In a git repository, a request that
  reads as work for a process (a bug or a stack trace, a review of a change or of code, documentation, an incident,
  exploratory data analysis, a brief) gets a short note that tells Claude to propose the planner, with the command.
  Small edits (a typo, one line) stay with Claude. The hook adds context only; it never blocks.
- **The check measures it.** `selection_check` gets cases in Serbian and short requests ("popravi bug", "pogledaj
  kod", "dokumentuj ovo"), with the planner as the expected skill, so how often work reaches the system is a number.
- How to tell afterwards: a call `Skill(...)` in the transcript and the step's record in the run folder. Without
  them, the model worked on its own.

## Consequences

- Work typed as `/workflows:plan ...` always goes through a plan, the person's approval and the runner
  ([0022](0022-one-runner-and-one-report-per-run.md)).
- Work typed in plain words reaches the planner most of the time, and the selection check says how often.
- The hook's word lists are English and Serbian and live in the pack; a false nudge costs one sentence, never a
  blocked edit.
- The command, the hook and the cases belong to the pilot, [roadmap.md](../roadmap.md) phase 2 item 0.
