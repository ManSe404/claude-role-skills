# 0029. The hand-back is checked at Stop

Date: 2026-12-02, decided by Stefan.

## Status

Accepted

## Context

In the final Claude Sonnet measurement on 2026-12-02, eight of sixteen process templates passed three runs out of
three. For seven of the other eight, the checked records and the work passed. Only the final reply failed.
Five replies omitted the fact that nothing had been pushed, opened as a pull request or merged. Two omitted the
path to the summary or report. In one of those runs the runner had never written the summary. The runner already
had an instruction to paste the checked reply, but sometimes shortened it.

## Decision

The workflows plugin checks the hand-back when the main session stops. It uses the last run folder named by a
`run_folder.py status`, `close` or `reply` call or by invocation of the run skill in that session's transcript.
It reads the final assistant text and calls the installed runner's `status` helper. Three checks use those records.

- The reply accounts for pushes, pull requests and merges.
- The reply gives a path to the run's summary or report. The hook also checks that `summary.md` exists.
- The reply identifies each blocking step or due approval point that needs the person's attention.

The check is deterministic and uses no model. For an omission it returns the missing lines from the runner's
Markdown reply. If the summary is absent it asks the runner to write it from the verdict with the Write tool
and give its path. A correction gets one turn. A Stop event with `stop_hook_active` set always passes.

## Consequences

A person can locate the result and see what action waits even when the runner shortens its answer.
The hook fails open on unreadable input, unavailable run state or its own errors. A session without an
identifiable run proceeds silently. Word and path checks can identify omissions; the checked records supply
the publication facts. This decision establishes an offline check. Its effect on the template pass rate awaits measurement.
