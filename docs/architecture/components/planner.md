---
id: "planner"
name: "Planner"
description: "Sets the level and picks the template by written rules, writes the plan as the run's first record and waits for the person's yes."
kind: service
zone: "Process system"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "process-templates"
    what: "lists the templates and drafts the plan, python3"
  - to: "run-folder"
    what: "writes the plan as the run's first record, python3"
  - to: "repository-profile"
    what: "records the profile in run.json, python3"
---
# Planner

## What it does

`/workflows:plan <task>`: sets the level and picks the template by written rules, writes the plan as the run's first record and waits for the person's yes.

## Where it runs

In the Claude Code session of the person who installed the pack, on their machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/workflows/skills/plan/`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
