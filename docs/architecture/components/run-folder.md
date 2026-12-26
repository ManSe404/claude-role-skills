---
id: "run-folder"
name: "Run folder"
description: "Makes a run folder with run.json, checks and adds each step's record, records the person's approval (approve), says where the run stands, closes it and lists a repository's runs."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "record-check"
    what: "checks each record it adds, import"
---
# Run folder

## What it does

Makes a run folder with `run.json`, checks and adds each step's record, records the person's approval (`approve`), says where the run stands, closes it and lists a repository's runs; the planner and the runner use it.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/run_folder.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
