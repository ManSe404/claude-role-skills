---
id: "gates"
name: "Gates"
description: "Runs the repository profile's gate commands, stops with what is missing, and counts consecutive failures in the run folder's gates.json."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "repository-profile"
    what: "takes the gate commands, import"
---
# Gates

## What it does

Runs the repository profile's gate commands, stops with what is missing, and counts consecutive failures in the run folder's `gates.json`; the runner calls it where a plan has gates.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/gates.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
