---
id: "record-check"
name: "Record check"
description: "Checks a step record, a plan or a run.json against shared/record-schema.json."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Record check

## What it does

Checks a step record, a plan or a `run.json` against `shared/record-schema.json`; the planner writes the plan, and every step of the architecture assessment (`codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`, `test-gap`, `data-review`, `cloud-review`, `ai-review`, `security-audit`, `threat-model`), of the model build (the five `ds-` skills) and every skill of the data-engineer pack, the steps of the data incident and the platform month among them, writes its step record, as do `ai-pattern`, `ai-stack`, `ai-architecture`, `data-platform`, `data-model`, `data-map` and the rest of the software-architect and cloud-architect packs.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/record_check.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
