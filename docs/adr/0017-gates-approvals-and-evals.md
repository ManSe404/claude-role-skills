# 0017. Gates, approvals and evals

Date: 2026-11-29, when Stefan decided where the person approves, what a gate is, and when a process may be chosen by
the planner.

## Status

Accepted

## Context

Once executor skills change code without a question per change
([0013](0013-executor-skills-change-code-only-on-a-run-branch.md)), something else must decide that a change is good
enough. A model's own judgement is not that. The seven workflow skills have no eval, so nothing shows that a chain
finds what its steps alone would miss. A process that loops on a failing test can run for a long time unless something
stops it.

## Decision

- The person approves twice: the plan, before any change, and the merge, at the end. Between the two the process runs
  alone.
- Gates are scripts, not opinions:
  - `make lint typecheck test`, one command per verb;
  - the verdict of `change-review`;
  - data checks where the work touches data.
- A repository without those `make` targets stops the process: it says what is missing and proposes adding the targets
  in a separate pull request.
- At most three rounds of fix → gate. After the third, the step writes `blocked` with the reason, and the process stops
  and asks.
- Cost is recorded in every record and in the report. There is no cost limit; that was Stefan's choice.
- A process enters the catalogue, where the planner may choose it, only after its eval: a fixture with a problem that
  only the chain finds, three runs, all passing. Before that it is a draft, started only by name.
- The pilot is the **architecture assessment**, rebuilt from `take-over`:
  - sections: services, development, security, and data, cloud or AI when the repository has them;
  - security comes from the existing skills (`dependency-audit` and the security findings of `code-audit`), and the
    report names what they do not cover;
  - terrain: a fixture, plus one personal and one work repository, read only;
  - one process end to end.

  It proves the record schema, the report templates and the eval gate before any executor skill is built.

## Consequences

- "Done" is decided by checks that run outside the model.
- Every process costs an eval before it is trusted, paid in money and time.
- Without a cost limit, a run that inserts workflows two levels deep can be expensive; the report shows what it cost.
- The pilot needs a fixture whose problems span several steps; the current fixtures cover single skills.
