---
id: "runner"
name: "Runner"
description: "Carries out an approved plan, each step in its own subagent with the records it reads, with gates and approvals, and ends in a summary and the report."
kind: service
zone: "Process system"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "skill"
    what: "runs each step in its own subagent"
  - to: "run-folder"
    what: "adds records, approvals and closes the run, python3"
  - to: "gates"
    what: "runs the plan's gates, python3"
  - to: "run-worktree"
    what: "makes the run's worktree before the first executor step, python3"
  - to: "report-renderer"
    what: "renders the report at the end, python3"
---
# Runner

## What it does

Carries out an approved plan, each step in its own subagent with the records it reads, with gates and approvals, and ends in a summary and the report.

## Where it runs

In the Claude Code session of the person who installed the pack, on their machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/workflows/skills/run/`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
