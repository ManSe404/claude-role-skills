---
id: "handback-check"
name: "Hand-back check"
description: "Compares the final message to the last run named in the session and requests missing hand-back lines once."
kind: ops
zone: "Process system"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "run-folder"
    what: "reads the last run named in the session, files"
---
# Hand-back check

## What it does

Compares the final message to the last run named in the session and requests missing hand-back lines once ([crosscutting.md](../crosscutting.md)).

## Where it runs

As a `python3` Stop hook of the `workflows` pack, in the person's session.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/workflows/hooks/handback_check.py`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
