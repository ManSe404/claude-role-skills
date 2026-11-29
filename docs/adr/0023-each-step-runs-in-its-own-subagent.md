# 0023. Each step of a run works in its own subagent

Date: 2026-11-29, when Stefan decided how the runner carries out the steps of a plan.

## Status

Accepted

## Context

[0022](0022-one-runner-and-one-report-per-run.md) gives every approved plan to one runner, the skill `run`. An
architecture assessment has five to eight steps, and each reads a large part of the code. Run one after another in one
session, their reading fills the context before the last step, and the later steps work worse than the first. The steps
hand each other records, not prose ([0012](0012-step-records-in-a-run-folder.md)), so a step needs nothing from the
session except the records before it.

## Decision

- The runner starts every step in its own subagent with a clean context. The subagent gets the step's skill, its input
  and the paths of the records it reads, and it ends by writing its record into the run folder.
- The runner reads only the records, never a step's working context, so its own context stays small for the whole
  run, and the report is made from the records ([0014](0014-reports-are-rendered-from-records.md)).
- Steps that do not read each other's records run in parallel, as the template allows (`code-audit` and
  `dependency-audit` in an assessment). A step that reads another's record waits for it.
- No subagent decides anything: the plan is already approved, and what is unplanned goes back to the planner as
  [0015](0015-the-planner-starts-from-templates.md) says. An executor's subagent works on the run's branch in its
  worktree ([0013](0013-executor-skills-change-code-only-on-a-run-branch.md), [0019](0019-run-folder-and-worktree-layout.md)).
- Agents of the person's own that sit outside the catalogue are not steps.

## Consequences

- A long process keeps its quality to the last step, and the independent steps finish sooner.
- Each subagent loads its skill afresh, which costs more tokens per step; the cost line before a run counts it.
- A step must be able to work from its input and records alone, which the record schema has to make possible
  ([roadmap.md](../roadmap.md), phase 1 item 1).
- The runner and its subagents are built with the pilot, [roadmap.md](../roadmap.md) phase 2 item 0.
