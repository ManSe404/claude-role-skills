---
id: "selection-check"
name: "Selection check"
description: "Measures which skill Claude picks when every pack is loaded at once."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "claude-code"
    what: "loads every pack at once, claude CLI"
---
# Selection check

## What it does

Which skill Claude picks when every pack is loaded at once; results go to the pages folder.

## Where it runs

On the maintainer's machine and in CI, from a checkout of this repository. It is not part of an installed pack. It needs the Claude CLI and costs money, so no `make` target runs it.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`tools/selection_check.py`, `tools/selection_cases.json`.

## Runbook

Its command line is in [reference/cli.md](../../reference/cli.md); the checks that call it are the `make` targets in [guides/development.md](../../guides/development.md).
