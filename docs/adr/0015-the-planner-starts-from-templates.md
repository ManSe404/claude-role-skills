# 0015. The planner starts from templates

Date: 2026-11-29, when Stefan asked that a workflow plan its steps for each task while keeping one structure.

## Status

Accepted

## Context

Tasks differ: a bug in a data pipeline needs other steps than a bug in an API, and a change near authentication needs
a security step. A fixed chain is too rigid for that. Composing every process from scratch is the opposite failure:
each run differs, no eval can measure it, and the standard drifts. `solution-brief` already frames a brief into
specialist calls without running them, an `eng-brief` for engineering was planned, and `tools/selection_check.py`
already measures whether the right skill is chosen.

## Decision

- The planner is one skill in the `workflows` pack. It reads the task, sets the level by the rules of
  [0011](0011-two-axes-family-and-level.md), picks a process template from the catalogue and fills its phases with
  skills from the catalogue. It writes the plan as a record and never runs a step. Whatever carries the plan out never
  plans.
- It starts from a template. It may add, drop or swap a step; each deviation is written in the plan with its reason.
  When no template fits, it says so and proposes a new one, which enters the catalogue once the person approves it and
  its eval passes ([0017](0017-gates-approvals-and-evals.md)).
- It chooses by rules first (a stack trace → bug fix, an alert → incident, a diff → change, a brief across areas →
  new solution) and asks the model only when the rules do not decide. The same task gives the same plan, measured the
  way the selection check measures skills.
- A script checks the plan before the person sees it: every phase of the skeleton present, only catalogue skills,
  the gates in place.
- Planning the children exists at every level from the start. Choosing which process to run comes once the catalogue
  holds at least three processes; until then a process is started by name.
- When something unplanned comes up (a step blocked, a gate failed three times, a new problem found), the planner
  either proposes a new plan or inserts a skill or a whole workflow. An inserted analysis step needs no approval and is
  recorded with its reason; anything that changes code or widens the scope waits for the person.
- A workflow may call a workflow two levels deep by default; the depth is a setting.
- `solution-brief` and the planned `eng-brief` become the planning steps for their areas.

## Consequences

- The quality of a plan is testable, and the templates are the main lever on it.
- A new kind of work starts as a proposed template, not as an improvised run.
- Nesting multiplies cost; the depth limit and the cost line in every record keep it visible.
- The planner and its rules are planned, not built.
