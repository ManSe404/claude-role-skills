---
id: "prompt-nudge"
name: "Prompt nudge"
description: "A UserPromptSubmit hook that adds one line pointing a request that reads as process work to /workflows:plan."
kind: ops
zone: "Process system"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "planner"
    what: "points a request that reads as process work to /workflows:plan"
---
# Prompt nudge

## What it does

A `UserPromptSubmit` hook that adds one line pointing a request that reads as process work to `/workflows:plan`; never blocks.

## Where it runs

As a `UserPromptSubmit` hook of the `workflows` pack, in the person's session.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/workflows/hooks/`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
