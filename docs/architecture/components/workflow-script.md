---
id: "workflow-script"
name: "Workflow script"
description: "The runner's steps as a Claude Code workflow script, one agent per step, with a stop at each approval point."
kind: ops
zone: "Process system"
status: partial
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "skill"
    what: "starts one agent per step"
---
# Workflow script

## What it does

Way 2: the runner's steps as a Claude Code workflow script, `/workflows:run-plan`, one agent per step, a parallel group at once, a stop at each approval point; it never plans or approves ([guides/running-a-process.md](../../guides/running-a-process.md)).

## Where it runs

As a Claude Code workflow script in the background of the person's session; it has no file access, so agents do the reading.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in. It is partial: it has run on real runs, but it leaves each step's tokens at 0 ([container view](../../diagrams/container.md#notes)).

## Code

`plugins/workflows/workflows/run-plan.js`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says. `tests/workflow_harness.mjs` runs it offline with node.
