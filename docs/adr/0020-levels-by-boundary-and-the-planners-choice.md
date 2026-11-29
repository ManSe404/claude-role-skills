# 0020. Levels are set by the boundary a change crosses; when the rules do not decide, the person chooses

Date: 2026-11-29, when Stefan decided how the planner sets a level and what it does when its rules do not pick a
template.

## Status

Accepted. Replaces the model's choice in [0015](0015-the-planner-starts-from-templates.md) when the rules do not
decide.

## Context

[0011](0011-two-axes-family-and-level.md) defines the levels and when a problem is architectural, but gives no rule
that tells an epic from a feature or a feature from a task. [0015](0015-the-planner-starts-from-templates.md) lets the
planner choose a template by rules first and asks the model when the rules do not decide, and leaves the rules
themselves open. Three things shape the answer:

- the level is written into the work item with the rule that set it
  ([0016](0016-where-processes-run-and-where-work-items-live.md)), so the rule must be one a reader can check;
- a rule based on estimated time breaks whenever the estimate is wrong, which is often;
- a choice the model makes alone cannot be repeated or measured, and the same task should give the same plan.

## Decision

- The level is set by the boundary the change crosses, checked in the code and its contracts:
  - **architecture**: any rule of [0011](0011-two-axes-family-and-level.md) holds, among them a new deployable, a new
    outside system, a changed boundary, or a choice that deserves an ADR;
  - **epic**: several features, or work across several deployables;
  - **feature**: one capability a user sees, or a new contract (an API, a message, a schema);
  - **task**: one pull request in one deployable, with no new contract.
- The highest level that matches wins. The plan and the work item record the rule that set it, and the person
  confirms it with the plan.
- The planner picks a template by rules first, from the kind of input and the level:
  - a pull request or a diff;
  - a stack trace or an alert;
  - a brief;
  - a repository with no earlier run;
  - a work item.
- When no rule matches, or two do, the planner proposes two templates, each with its reason and its cost, and waits
  for the person to choose. The model never chooses alone.
- The person's choice is recorded in the plan, so the next task of the same kind can become a rule.

## Consequences

- Every level and every choice of template can be traced to a written rule or to the person.
- The rules are tested on examples, the way the selection check tests which skill fires; an example that needs the
  person is a candidate for a new rule.
- A run that matches no rule costs one question instead of a guess.
- The rules and their tests are planned with the planner, [roadmap.md](../roadmap.md) phase 4.
