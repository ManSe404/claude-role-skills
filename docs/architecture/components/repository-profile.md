---
id: "repository-profile"
name: "Repository profile"
description: "Merges a repository's profile from three layers and prints the layer that set each field."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Repository profile

## What it does

Merges a repository's profile from three layers and prints the layer that set each field; the planner records it in `run.json`.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/profile.py`, `shared/profile-default.toml`, `shared/profile-schema.json`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs. How to write a profile is in [guides/setup.md](../../guides/setup.md).
