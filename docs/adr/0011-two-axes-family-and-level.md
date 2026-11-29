# 0011. Two axes: family and level, one skeleton per level

Date: 2026-11-29, when Stefan asked for definitions of when a problem is architectural, development or research work.

## Status

Accepted

## Context

"Process" was used for two different things: the kind of work (analysis, development, architecture, documentation)
and its size (a bug against a change to the whole system). Pull requests came up for everything, although only the
smallest work ends in a branch. A plan for an epic, an architectural problem or a research question needs a process
too, and none of them ends in a pull request. Without definitions nobody can say where a problem belongs, and the
planner ([0015](0015-the-planner-starts-from-templates.md)) cannot choose.

## Decision

- **Level** is the size of the work: architecture → epic → feature → task. **Research** (exploratory data analysis, a
  spike, a proof of concept) is a side path at any level. It opens when a decision lacks a fact, feeds the decision of
  the level that opened it, and its prototype never reaches the main branch.
- **Family** is the activity: assessment (research included), decision and plan, execution, documentation.
- A **process** is a family at a level: an architecture assessment, an epic plan, a bug fix (execution at the task
  level). A **step** is a skill. A role pack gives steps to several families.
- Every level has the same skeleton: assess → decide → plan the children → approval by the person. Code changes only
  at the task level, on a branch that ends in a pull request. A decision at one level creates the plans and documents
  of the level below; every child links to its parent, so status rolls up.
- A problem is **architectural** when any of these holds:
  - it crosses a service boundary or changes a contract between services;
  - it changes where data lives, who owns it, or how personal data is handled;
  - it changes the security model (authentication, a trust boundary, secrets);
  - it changes the platform, the way the system deploys, or the order of magnitude of its cost;
  - a revert does not undo it;
  - it touches more than one team or repository;
  - it chooses between technologies or patterns.
- A problem is **development** work when it stays inside one deployable, leaves contracts unchanged, follows existing
  decisions, and a revert undoes it. It is **research** when the decision lacks a fact.
- The planner records which rule decided the level; the person confirms it with the plan.
- The family is a field (`family`) in each process template. A script builds the list and the tree of families from
  those fields, so nothing moves when a family is renamed.

## Consequences

- A pull request is the output of the task level, not the general unit of work.
- The levels match the hierarchy of a work tracker (epic, feature, task), see
  [0016](0016-where-processes-run-and-where-work-items-live.md).
- The classification rules can be tested on examples, the way the selection check tests which skill fires.
- The matrix of families and levels shows which cells have no process yet.
