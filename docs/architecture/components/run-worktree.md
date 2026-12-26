---
id: "run-worktree"
name: "Run worktree"
description: "Makes, inspects and removes the git worktree and branch of a run."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Run worktree

## What it does

Makes, inspects and removes the git worktree and branch of a run; the one shared script that changes git state; the runners make it before the first executor step of a plan, and each executor checks it.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/worktree.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
